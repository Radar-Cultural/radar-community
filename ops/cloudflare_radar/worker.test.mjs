import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash, webcrypto } from 'node:crypto';
import worker, { handle, monitor } from './worker.mjs';

if (!globalThis.crypto) globalThis.crypto = webcrypto;
class Bucket {
  data = new Map();
  async put(key, body, options = {}) {
    if (options.onlyIf && this.data.has(key)) return null;
    const bytes = new Uint8Array(await new Response(body).arrayBuffer());
    if (options.sha256) assert.equal(Buffer.from(options.sha256).toString('hex'), createHash('sha256').update(bytes).digest('hex'));
    const entry = { key, bytes, size: bytes.length, customMetadata: options.customMetadata, uploaded: new Date('2026-11-29T10:00:00Z') };
    this.data.set(key, entry);
    return entry;
  }
  async head(key) { return this.data.get(key) || null; }
  async get(key) {
    const entry = this.data.get(key);
    return entry ? { ...entry, body: entry.bytes, json: async () => JSON.parse(new TextDecoder().decode(entry.bytes)) } : null;
  }
  async list({ prefix }) { return { objects: [...this.data.values()].filter(x => x.key.startsWith(prefix)) }; }
}
class State {
  data = new Map();
  async put(key, value) { this.data.set(key, value); }
  async get(key) { return this.data.get(key) ?? null; }
}
function environment() {
  const messages = [];
  return { STATE: new State(), BACKUP_ENABLED: 'true', BACKUPS: new Bucket(), UPLOAD_TOKEN: 'upload-private-test', RESTORE_TOKEN: 'restore-private-test', ALERT_FROM: 'ops@example.test', ALERT_TO: 'owner@example.test', EMAIL: { send: async message => messages.push(message) }, messages };
}
function request(path, { token = 'upload-private-test', method = 'GET', body, headers = {} } = {}) {
  return new Request('https://ops.example.test' + path, { method, body, headers: { Authorization: 'Bearer ' + token, ...(body ? { 'Content-Length': String(new TextEncoder().encode(body).length) } : {}), ...headers } });
}
const now = new Date('2026-11-29T10:00:00Z');
const healthy = async () => Response.json({ count: 12 });

test('unauthenticated and wrong-capability requests cannot read or write backups', async () => {
  const env = environment();
  assert.equal((await handle(request('/status'), env, now)).status, 401);
  assert.equal((await handle(request('/heartbeat', { token: 'restore-private-test', method: 'POST', body: '{"ok":true}' }), env, now)).status, 401);
  assert.equal((await handle(request('/not-a-route'), env, now)).status, 404);
  assert.equal((await handle(request('/restore/backups/2026-11-29/manual.rcb'), env, now)).status, 401);
});
test('backup is checksum-verified, immutable and available only with restore token', async () => {
  const env = environment(), body = 'encrypted-test-archive'.repeat(4);
  const digest = createHash('sha256').update(body).digest('hex');
  const args = { method: 'PUT', body, headers: { 'X-Backup-SHA256': digest, 'X-Source-SHA256': 'a'.repeat(64) } };
  assert.equal((await handle(request('/backups/2026-11-29/manual', args), env, now)).status, 201);
  assert.equal((await handle(request('/backups/2026-11-29/manual', args), env, now)).status, 409);
  assert.equal(env.BACKUPS.data.size, 1);
  const response = await handle(request('/restore/backups/2026-11-29/manual.rcb', { token: 'restore-private-test' }), env, now);
  assert.equal(await response.text(), body);
  assert.equal((await handle(request('/backups/2026-11-28/manual', args), env, now)).status, 400);
  assert.equal((await handle(request('/backups/2026-11-29/third-slot', args), env, now)).status, 404);
  assert.equal((await handle(request('/backups/2026-11-29/scheduled', { ...args, headers: { ...args.headers, 'Content-Length': String(81 * 1024 * 1024) } }), env, now)).status, 413);
});
test('heartbeat validates body and trusts reception time rather than caller clock', async () => {
  const env = environment();
  assert.equal((await handle(request('/heartbeat', { method: 'POST', body: '{"ok":"true"}' }), env, now)).status, 400);
  assert.equal((await handle(request('/heartbeat', { method: 'POST', body: '{"ok":true,"received_at":"2099-01-01"}' }), env, now)).status, 200);
  assert.equal(JSON.parse(await env.STATE.get('state/heartbeat.json')).received_at, now.toISOString());
});
test('monitor confirms failures, avoids repeated mail and sends recovery', async () => {
  const env = environment();
  await env.STATE.put('state/heartbeat.json', JSON.stringify({ ok: true, received_at: now.toISOString() }));
  await env.BACKUPS.put('backups/2026-11-29/scheduled.rcb', 'ciphertext');
  assert.equal((await monitor(env, now, healthy)).status, 'healthy');
  const failing = async () => new Response('unavailable', { status: 503 });
  await monitor(env, now, failing);
  assert.equal(env.messages.length, 0);
  await monitor(env, now, failing);
  assert.equal(env.messages.length, 1);
  await monitor(env, now, failing);
  assert.equal(env.messages.length, 1);
  await monitor(env, now, healthy);
  assert.equal(env.messages.length, 2);
  assert.match(env.messages[1].subject, /recuperado/);
});
test('stale heartbeat and missing backup alert even when API is healthy', async () => {
  const env = environment();
  await monitor(env, now, healthy);
  await monitor(env, now, healthy);
  assert.match(env.messages[0].text, /backup:stale/);
  assert.match(env.messages[0].text, /raspberry:heartbeat/);
});
test('deployed fetch wrapper does not confuse execution context with the clock', async () => {
  const env = environment();
  const response = await worker.fetch(request('/status', { token: 'restore-private-test' }), env, { waitUntil() {} });
  assert.equal(response.status, 200);
});

test('availability monitoring works while R2 activation is explicitly pending', async () => {
  const env = environment();
  env.BACKUP_ENABLED = 'false';
  delete env.BACKUPS;
  await handle(request('/heartbeat', { method: 'POST', body: '{"ok":true,"backup_ok":false}' }), env, now);
  const result = await monitor(env, now, healthy);
  assert.equal(result.status, 'healthy');
  assert.equal(result.backup_status, 'pending_activation');
  assert.equal((await handle(request('/backups/2026-11-29/manual', { method: 'PUT', body: 'x'.repeat(40) }), env, now)).status, 503);
  assert.equal((await handle(request('/restore/backups/2026-11-29/manual.rcb', { token: 'restore-private-test' }), env, now)).status, 503);
});
test('notification test requires owner capability, uses fixed recipient and limits repeats', async () => {
  const env = environment();
  assert.equal((await handle(request('/notification-test', { method: 'POST' }), env, now)).status, 401);
  assert.equal((await handle(request('/notification-test', { method: 'POST', token: 'restore-private-test' }), env, now)).status, 200);
  assert.equal(env.messages[0].to, env.ALERT_TO);
  assert.equal((await handle(request('/notification-test', { method: 'POST', token: 'restore-private-test' }), env, now)).status, 429);
  assert.equal(env.messages.length, 1);
});
