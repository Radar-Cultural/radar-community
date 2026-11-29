const MAX_BYTES = 80 * 1024 * 1024;
const encoder = new TextEncoder();
const headers = { 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' };
const json = (body, status = 200) => Response.json(body, { status, headers });
const backupPath = /^\/backups\/(\d{4}-\d{2}-\d{2})\/(manual|scheduled)$/;
const restorePath = /^\/restore\/(backups\/\d{4}-\d{2}-\d{2}\/(manual|scheduled)\.rcb)$/;

async function equalSecret(received, expected) {
  if (!expected || !received || received.length > 256) return false;
  const [a, b] = await Promise.all([received, expected].map(value => crypto.subtle.digest('SHA-256', encoder.encode(value))));
  const left = new Uint8Array(a), right = new Uint8Array(b);
  let difference = 0;
  for (let i = 0; i < left.length; i++) difference |= left[i] ^ right[i];
  return difference === 0;
}

function metadata(object) {
  return { key: object.key, sha256: object.customMetadata?.sha256, source_sha256: object.customMetadata?.source_sha256, size: object.size };
}

async function readState(state, key, fallback) {
  const value = await state.get(key);
  return value === null ? fallback : JSON.parse(value);
}

export async function handle(request, env, now = new Date()) {
  const path = new URL(request.url).pathname;
  const upload = backupPath.exec(path), restore = restorePath.exec(path);
  const isRead = ['/status', '/notification-test', '/check'].includes(path) || restore;
  if (!upload && !restore && !['/heartbeat', '/status', '/notification-test', '/check'].includes(path)) return json({ error: 'not_found' }, 404);
  const token = request.headers.get('Authorization')?.replace(/^Bearer /, '');
  if (!await equalSecret(token, isRead ? env.RESTORE_TOKEN : env.UPLOAD_TOKEN)) return json({ error: 'unauthorized' }, 401);
  if (upload) {
    if (request.method !== 'PUT') return json({ error: 'method_not_allowed' }, 405);
    if (env.BACKUP_ENABLED !== 'true' || !env.BACKUPS) return json({ error: 'backup_pending_activation' }, 503);
    if (upload[1] !== now.toISOString().slice(0, 10)) return json({ error: 'use_current_utc_date' }, 400);
    const length = Number(request.headers.get('Content-Length'));
    if (!Number.isSafeInteger(length) || length < 32 || length > MAX_BYTES) return json({ error: 'invalid_size' }, 413);
    const digest = request.headers.get('X-Backup-SHA256') || '';
    const source = request.headers.get('X-Source-SHA256') || '';
    if (!/^[a-f0-9]{64}$/.test(digest) || !/^[a-f0-9]{64}$/.test(source)) return json({ error: 'invalid_digest' }, 400);
    const key = path.slice(1) + '.rcb';
    const existing = await env.BACKUPS.head(key);
    if (existing) return json({ ...metadata(existing), existing: true }, 409);
    const object = await env.BACKUPS.put(key, request.body, {
      onlyIf: { etagDoesNotMatch: '*' },
      sha256: Uint8Array.from(digest.match(/../g), byte => parseInt(byte, 16)),
      customMetadata: { sha256: digest, source_sha256: source, created_at: now.toISOString() },
      httpMetadata: { contentType: 'application/octet-stream' },
    });
    if (!object) return json({ error: 'already_exists' }, 409);
    return json(metadata(object), 201);
  }
  if (path === '/heartbeat') {
    if (request.method !== 'POST') return json({ error: 'method_not_allowed' }, 405);
    const length = Number(request.headers.get('Content-Length'));
    if (!Number.isSafeInteger(length) || length < 2 || length > 4096) return json({ error: 'invalid_size' }, 413);
    const bytes = await request.arrayBuffer();
    if (bytes.byteLength > 4096) return json({ error: 'invalid_size' }, 413);
    let input;
    try { input = JSON.parse(new TextDecoder().decode(bytes)); } catch { return json({ error: 'invalid_json' }, 400); }
    if (typeof input.ok !== 'boolean' || (input.backup_ok !== undefined && typeof input.backup_ok !== 'boolean')) return json({ error: 'invalid_health' }, 400);
    await env.STATE.put('state/heartbeat.json', JSON.stringify({ ok: input.ok, backup_ok: input.backup_ok ?? true, received_at: now.toISOString() }));
    return json({ received: true });
  }
  if (path === '/check') {
    if (request.method !== 'POST') return json({ error: 'method_not_allowed' }, 405);
    const previous = await readState(env.STATE, 'state/manual-check.json', null);
    if (previous && now - new Date(previous.at) < 60 * 1000) return json({ error: 'check_rate_limited' }, 429);
    await env.STATE.put('state/manual-check.json', JSON.stringify({ at: now.toISOString() }));
    return json(await monitor(env, now));
  }
  if (path === '/notification-test') {
    if (request.method !== 'POST') return json({ error: 'method_not_allowed' }, 405);
    const previous = await readState(env.STATE, 'state/notification-test.json', null);
    if (previous && now - new Date(previous.at) < 3600 * 1000) return json({ error: 'test_rate_limited' }, 429);
    await env.EMAIL.send({ from: env.ALERT_FROM, to: env.ALERT_TO, subject: 'Radar Cultural: prueba del monitor externo', text: `Prueba solicitada del monitor exclusivo de Radar Cultural.\nFecha UTC: ${now.toISOString()}\nEste mensaje confirma el canal de envío del Worker; no indica una caída. No contiene credenciales ni datos de eventos.` });
    await env.STATE.put('state/notification-test.json', JSON.stringify({ at: now.toISOString() }));
    return json({ accepted: true });
  }
  if (request.method !== 'GET') return json({ error: 'method_not_allowed' }, 405);
  if (restore) {
    if (env.BACKUP_ENABLED !== 'true' || !env.BACKUPS) return json({ error: 'backup_pending_activation' }, 503);
    const object = await env.BACKUPS.get(restore[1]);
    return object ? new Response(object.body, { headers: { ...headers, 'Content-Type': 'application/octet-stream' } }) : json({ error: 'not_found' }, 404);
  }
  return json(await readState(env.STATE, 'state/monitor.json', { status: 'not_checked' }));
}

export async function monitor(env, now = new Date(), fetcher = fetch) {
  const failures = [];
  const apiChecks = {};
  for (const host of ['radarcultural.mx', 'test.radarcultural.mx']) {
    try {
      const response = await fetcher(`https://${host}/backend/api/v1/events/?page_size=1`, { headers: { 'User-Agent': 'RadarCulturalMonitor/1.0' }, signal: AbortSignal.timeout(8000), redirect: 'error' });
      apiChecks[host] = { http_status: response.status };
      if (response.status !== 200) throw new Error('unexpected_http_status');
      if (!Number.isInteger((await response.json()).count)) throw new Error('invalid_response_format');
    } catch (error) {
      apiChecks[host] = { ...apiChecks[host], error: String(error.message).slice(0, 160) };
      failures.push(`api:${host}`);
    }
  }
  const heartbeat = await readState(env.STATE, 'state/heartbeat.json', null);
  if (!heartbeat || now - new Date(heartbeat.received_at) > 10 * 60 * 1000 || !heartbeat.ok) failures.push('raspberry:heartbeat');
  const backupEnabled = env.BACKUP_ENABLED === 'true';
  if (backupEnabled) {
    if (heartbeat?.backup_ok === false) failures.push('backup:upload_failed');
    try {
      const objects = await env.BACKUPS.list({ prefix: 'backups/', limit: 1000 });
      const lastBackup = Math.max(0, ...objects.objects.map(object => new Date(object.uploaded).getTime()));
      if (now.getTime() - lastBackup > 36 * 3600 * 1000) failures.push('backup:stale');
    } catch { failures.push('backup:unavailable'); }
  }
  const previous = await readState(env.STATE, 'state/monitor.json', {});
  const fingerprint = failures.sort().join(',');
  const count = fingerprint && fingerprint === previous.fingerprint ? (previous.consecutive || 0) + 1 : fingerprint ? 1 : 0;
  const alert = count >= 2 && (!previous.notified || fingerprint !== previous.notified || now - new Date(previous.sent_at) >= 6 * 3600 * 1000);
  const recovered = !fingerprint && Boolean(previous.notified);
  const state = { checked_at: now.toISOString(), api_checks: apiChecks, fingerprint, consecutive: count, notified: previous.notified || '', sent_at: previous.sent_at || null, status: fingerprint ? 'degraded' : 'healthy', backup_status: backupEnabled ? 'monitored' : 'pending_activation' };
  if (alert || recovered) {
    await env.EMAIL.send({
      from: env.ALERT_FROM, to: env.ALERT_TO,
      subject: recovered ? 'Radar Cultural: servicio recuperado' : 'Radar Cultural: incidencia detectada',
      text: `Monitor exclusivo de Radar Cultural.\nFecha UTC: ${now.toISOString()}\n${recovered ? 'Las comprobaciones vuelven a responder.' : failures.join('\n')}\nNo se incluyen credenciales ni datos personales.`,
    });
    state.notified = fingerprint;
    state.sent_at = now.toISOString();
  }
  await env.STATE.put('state/monitor.json', JSON.stringify(state));
  return state;
}

export default { fetch: (request, env) => handle(request, env), scheduled: (_event, env, ctx) => ctx.waitUntil(monitor(env)) };
