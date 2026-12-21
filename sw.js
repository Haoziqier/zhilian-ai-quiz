// Build substitutes a version and an exact, public-only list of assets.
const root = self.registration.scope
const prefix = 'zhilian:' + root + ':'
const version = prefix + '03597fb0130d293a'
const files = ["LICENSE.txt", "app.js", "apple-touch-icon.png", "book.svg", "cmaps-LICENSE.txt", "cmaps.json", "engine.js", "icon-192.png", "icon-512.png", "index.html", "manifest.webmanifest", "mark.svg", "maskable.png", "online.css", "online.js", "parse.js", "pdf.mjs", "pdf.worker.mjs", "pdfjs-LICENSE.txt", "sample.json", "styles.css"]
const paths = new Set(files.map(file => new URL(file,root).href))
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(version)
    await cache.addAll([...paths].map(url=>new Request(url,{cache:'reload',credentials:'omit'})))
  })())
})
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(prefix) && key !== version) await caches.delete(key)
    }
    await self.clients.claim()
  })())
})
self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET') return
  const url = new URL(event.request.url)
  if (!url.href.startsWith(root)) return
  if (event.request.mode === 'navigate' && url.pathname === new URL(root).pathname) {
    url.pathname += 'index.html'
    url.search = ''
  }
  if (!paths.has(url.href)) return
  event.respondWith((async () => {
    const cache = await caches.open(version)
    return (await cache.match(url.href)) || fetch(event.request)
  })())
})
