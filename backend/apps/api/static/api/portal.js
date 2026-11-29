(() => {
  const root = document.documentElement;
  const theme = document.querySelector('#theme-toggle');
  function syncTheme() {
    const dark = root.dataset.theme === 'dark';
    if(theme) { theme.textContent = dark ? 'Claro' : 'Oscuro'; theme.setAttribute('aria-label', `Cambiar a modo ${dark ? 'claro' : 'oscuro'}`); }
    document.querySelector('#theme-color')?.setAttribute('content', dark ? '#0b0a0f' : '#faf8f5');
  }
  syncTheme();
  theme?.addEventListener('click', () => {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('radar-theme', root.dataset.theme); } catch {}
    syncTheme();
  });
  document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
    const source = document.getElementById(button.dataset.copy);
    if(!source) return;
    try { await navigator.clipboard.writeText(source.textContent); document.querySelector('#copy-status').textContent = 'Comando copiado'; }
    catch { const range = document.createRange(); range.selectNodeContents(source); const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range); source.focus(); document.querySelector('#copy-status').textContent = 'No se pudo copiar. El comando está seleccionado: cópialo manualmente.'; }
  }));
  const tryButton = document.querySelector('#try-public');
  tryButton?.addEventListener('click', async () => {
    const status = document.querySelector('#try-status');
    const result = document.querySelector('#try-result');
    tryButton.disabled = true; result.hidden = true; status.textContent = 'Consultando el catálogo público…';
    const controller = new AbortController(); const timeout = setTimeout(() => controller.abort(),10000);
    try {
      const response = await fetch(tryButton.dataset.url, {headers:{Accept:'application/json'},credentials:'omit',signal:controller.signal});
      if(!response.headers.get('content-type')?.includes('json')) throw new Error('not-json');
      const body = await response.json();
      document.querySelector('#public-response').textContent = JSON.stringify(body,null,2).slice(0,24000);
      result.hidden = false; result.open = true;
      status.textContent = response.ok ? `HTTP ${response.status} · Consulta completada. La respuesta puede estar vacía.` : `HTTP ${response.status} · Revisa el mensaje de la respuesta antes de reintentar.`;
    } catch {status.textContent = 'No se pudo consultar. Comprueba la conexión y vuelve a probar.';}
    finally {clearTimeout(timeout);tryButton.disabled = false;}
  });
  const anchors = document.querySelectorAll('.docs-nav a');
  if(anchors.length) {
    const articles = [...document.querySelectorAll('.docs-content article')];
    let docsFrame = 0;
    function updateDocLocation() {
      docsFrame = 0;
      const readingLine = Math.max((document.querySelector('.site-header')?.getBoundingClientRect().bottom || 96) + 40, innerHeight * 0.4);
      let current = null;
      articles.forEach(article=>{if(article.getBoundingClientRect().top <= readingLine) current = article;});
      anchors.forEach(anchor=>{if(current && anchor.hash===`#${current.id}`) anchor.setAttribute('aria-current','location');else anchor.removeAttribute('aria-current');});
    }
    function queueDocLocation() {if(!docsFrame) docsFrame = requestAnimationFrame(updateDocLocation);}
    window.addEventListener('scroll',queueDocLocation,{passive:true});
    window.addEventListener('resize',queueDocLocation);
    void document.fonts.ready.then(queueDocLocation);
    queueDocLocation();
  }
  const data = document.querySelector('#event-graph');
  if (!data) return;
  const graph = JSON.parse(data.textContent);
  const diagram = document.querySelector('#diagram');
  const svg = document.querySelector('#edges');
  const status = document.querySelector('#flow-status');
  const start = document.querySelector('#simulate');
  const stop = document.querySelector('#stop');
  const flowSelect = document.querySelector('#flow');
  const motion = document.querySelector('#motion-enabled');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const ns = 'http://www.w3.org/2000/svg';
  let frame = null;
  let runId = 0;
  const paths = new Map();
  let selectedId = 'event';
  function select(id) {
    selectedId = id;
    svg.querySelectorAll('[data-from]').forEach(e => e.classList.toggle('related', e.dataset.from === id || e.dataset.to === id));
    const node = graph.nodes.find(n => n.id === id);
    document.querySelector('#model-title').textContent = node.title;
    document.querySelector('#model-description').textContent = node.description;
    document.querySelector('#model-fields').replaceChildren(...node.fields.map(field => {
      const row = document.createElement('div');
      const title = document.createElement('dt');
      const value = document.createElement('dd');
      title.textContent = field.name; value.textContent = field.type;
      row.append(title, value); return row;
    }));
    document.querySelectorAll('[data-node]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.node === id)));
  }
  document.querySelectorAll('[data-node],[data-inspect]').forEach(button => button.addEventListener('click', () => select(button.dataset.node || button.dataset.inspect)));
  function cancel(message) {
    runId++;
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    svg.querySelectorAll('circle').forEach(circle => circle.remove());
    paths.forEach(path => path.classList.remove('active'));
    start.disabled = false; stop.disabled = true;
    if (message) status.textContent = message;
  }
  function draw() {
    cancel(); svg.replaceChildren(); paths.clear();
    const bounds = diagram.getBoundingClientRect();
    svg.setAttribute('viewBox', `0 0 ${bounds.width} ${bounds.height}`);
    graph.edges.forEach(edge => {
      const a = document.querySelector(`#node-${edge.from}`).getBoundingClientRect();
      const b = document.querySelector(`#node-${edge.to}`).getBoundingClientRect();
      let x1 = a.left + a.width / 2 - bounds.left, y1 = a.top + a.height / 2 - bounds.top;
      let x2 = b.left + b.width / 2 - bounds.left, y2 = b.top + b.height / 2 - bounds.top;
      if (Math.abs(x2-x1) > 150) { x1 += Math.sign(x2-x1)*a.width/2; x2 -= Math.sign(x2-x1)*b.width/2; }
      else { y1 += Math.sign(y2-y1)*a.height/2; y2 -= Math.sign(y2-y1)*b.height/2; }
      const path = document.createElementNS(ns, 'path');
      path.setAttribute('d', `M ${x1} ${y1} C ${(x1+x2)/2} ${y1}, ${(x1+x2)/2} ${y2}, ${x2} ${y2}`);
      path.style.stroke = `var(--${edge.flow})`;
      path.dataset.from = edge.from; path.dataset.to = edge.to;
      path.classList.toggle('related', edge.from === selectedId || edge.to === selectedId);
      svg.append(path); paths.set(`${edge.from}:${edge.to}`, path);
      const text = document.createElementNS(ns, 'text');
      const p = path.getPointAtLength(path.getTotalLength()/2);
      text.setAttribute('x', p.x); text.setAttribute('y', p.y-7); text.setAttribute('text-anchor','middle');
      text.textContent = edge.label;
      text.dataset.from = edge.from; text.dataset.to = edge.to;
      text.classList.toggle('related', edge.from === selectedId || edge.to === selectedId);
      svg.append(text);
    });
  }
  const routes = {
    upload: {steps: [['place:event', false], ['event:schedule', false], ['event:schema', false]], message: 'Lugar y datos del evento → programa → revisión editorial → publicación Schema.org. El envío de un borrador nunca publica por sí solo.'},
    download: {steps: [['event:schema', true], ['place:event', true]], message: 'Un cliente consulta la representación pública y recibe la función con su sede y entradas. Borradores y retirados no se incluyen.'},
    identity: {steps: [['wikidata:identity', false], ['identity:place', false], ['place:event', false], ['event:schema', false]], message: 'Candidato Wikidata → confirmación humana de identidad → referencia del lugar → datos públicos. No se escribe en Wikidata.'}
  };
  start.addEventListener('click', () => {
    cancel(); const route = routes[flowSelect.value];
    status.textContent = route.message;
    if (reduced.matches || !motion.checked) {
      route.steps.forEach(([key]) => paths.get(key)?.classList.add('active'));
      stop.disabled = false; return;
    }
    start.disabled = true; stop.disabled = false;
    const token = runId;
    const circles = route.steps.map(([key]) => {
      const dot = document.createElementNS(ns, 'circle');dot.setAttribute('r', '5');
      dot.style.fill = paths.get(key).style.stroke;dot.style.opacity = '0';svg.append(dot);return dot;
    });
    const began = performance.now();
    function tick(now) {
      if (token !== runId) return;
      const elapsed = now-began;
      route.steps.forEach(([key, reverse], index) => {
        const progress = (elapsed-index*1100)/1000;
        const path = paths.get(key);const dot = circles[index];
        path.classList.toggle('active', progress >= 0 && progress <= 1);
        dot.style.opacity = progress >= 0 && progress <= 1 ? '1' : '0';
        const p = path.getPointAtLength(path.getTotalLength() * Math.max(0,Math.min(1,reverse ? 1-progress : progress)));
        dot.style.transform = `translate(${p.x}px,${p.y}px)`;
      });
      if (elapsed > route.steps.length*1100) {cancel(); status.textContent = `Simulación terminada. ${route.message}`;}
      else frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  });
  stop.addEventListener('click', () => cancel('Simulación detenida. Puedes elegir otro recorrido.'));
  flowSelect.addEventListener('change', () => cancel('Recorrido seleccionado. Inicia la simulación cuando quieras.'));
  motion.addEventListener('change', () => cancel('Se actualizó la animación del recorrido.'));
  reduced.addEventListener('change', () => cancel('Se actualizó la preferencia de movimiento.'));
  document.addEventListener('visibilitychange', () => {if(document.hidden) cancel('Simulación detenida al salir de la vista.');});
  new ResizeObserver(draw).observe(diagram);
  void document.fonts.ready.then(draw);
  select('event');
})();
