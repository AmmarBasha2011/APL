// المختبر بلا نت: الصفحة بتتخزّن مع ملفات المفسّر وقت التثبيت، وأول زيارة
// بتحمّل Pyodide من الـCDN فبتتخزّن كمان، فالزيارة اللي بعدها بتشتغل من غير نت.
const VERSION = 'apl-playground-v1';
const SHELL = [
  './',
  './index.html',
  './manifest.json',
  './app.webmanifest',
  '../assets/icons/apl/128.png',
  '../assets/icons/apl/256.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== VERSION).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  event.respondWith((async () => {
    const cache = await caches.open(VERSION);
    const hit = await cache.match(request);
    if (hit) return hit;
    try {
      const response = await fetch(request);
      if (response && (response.ok || response.type === 'opaque')) {
        await cache.put(request, response.clone());
      }
      return response;
    } catch (error) {
      if (request.mode === 'navigate') {
        const shell = await cache.match('./index.html');
        if (shell) return shell;
      }
      throw error;
    }
  })());
});
