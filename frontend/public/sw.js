/* Only the offline notice is cached. Never cache catalog, private HTML, API or map tiles. */
const cacheName = 'radar-offline-v2'
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(cacheName)
      .then((cache) => cache.addAll(['/offline.html', '/icons/icon-192.png']))
      .then(() => self.skipWaiting()),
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
      )
      .then(() => self.clients.claim()),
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

self.addEventListener('push', (event) => {
  let data = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch {
    /* Show a generic visible notification. */
  }
  const path =
    typeof data.url === 'string' && /^\/(eventos\/[^/]+\/|cuenta\/)$/.test(data.url)
      ? data.url
      : '/cuenta/'
  event.waitUntil(
    self.registration.showNotification(String(data.title || 'Radar Cultural').slice(0, 100), {
      body: String(data.body || 'Tienes un aviso en Radar Cultural').slice(0, 250),
      icon: '/icons/icon-192.png',
      badge: '/icons/icon-192.png',
      tag: String(data.tag || 'radar-notice').slice(0, 100),
      data: { url: path },
    }),
  )
})
self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = new URL(event.notification.data?.url || '/cuenta/', self.location.origin)
  if (url.origin !== self.location.origin) return
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(async (clients) => {
      const client = clients.find((c) => new URL(c.url).origin === url.origin)
      if (client) {
        await client.navigate(url.href)
        return client.focus()
      }
      return self.clients.openWindow(url.href)
    }),
  )
})
