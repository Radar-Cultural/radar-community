/* Only the offline notice is cached. Never cache catalog, private HTML, API or map tiles. */
const cacheName = 'radar-offline-v1'
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(cacheName).then((cache) => cache.addAll(['/offline.html', '/icons/icon-192.png'])),
  )
})
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith('radar-offline-') && key !== cacheName)
            .map((key) => caches.delete(key)),
        ),
      ),
  )
})
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (
    url.origin === self.location.origin &&
    url.pathname === '/icons/icon-192.png' &&
    event.request.method === 'GET'
  ) {
    event.respondWith(caches.match(event.request).then((cached) => cached || fetch(event.request)))
    return
  }
  if (
    event.request.mode !== 'navigate' ||
    url.origin !== self.location.origin ||
    !['/', '/agenda/', '/mapa/', '/colaborar/', '/widgets/'].includes(url.pathname)
  )
    return
  event.respondWith(fetch(event.request).catch(() => caches.match('/offline.html')))
})
