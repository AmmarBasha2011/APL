// Runs the playground service worker in node against a fake CacheStorage and a
// network we can switch off, then asks for the page with the network down.
// Usage: node tests/playground_sw_node.js <playground folder>
const fs = require('fs');
const path = require('path');

const dir = process.argv[2];
const code = fs.readFileSync(path.join(dir, 'sw.js'), 'utf8');
const base = 'https://example.test/APL/playground/';
const store = new Map();
const opened = [];
let online = true;

function fileFor(url) {
  // The page lives at /APL/playground/, so anything the worker asks for maps
  // back onto the repo: /APL/playground/x -> dir/x, /APL/assets/x -> dir/../assets/x.
  const rest = new URL(url, base).pathname.replace(/^\/APL\//, '');
  if (rest === '' || rest.endsWith('/')) return path.join(dir, '..', rest, 'index.html');
  return path.join(dir, '..', rest);
}

const cache = {
  async addAll(urls) {
    for (const url of urls) {
      const file = fileFor(url);
      if (!fs.existsSync(file)) throw new Error('missing in the page folder: ' + url);
      store.set(new URL(url, base).href, fs.readFileSync(file, 'utf8'));
    }
  },
  async put(request, response) { store.set(request.url, response.body); },
  async match(request) {
    const url = typeof request === 'string' ? new URL(request, base).href : request.url;
    return store.has(url) ? { ok: true, body: store.get(url), type: 'basic', clone() { return this; } } : undefined;
  },
};
global.caches = {
  async open(name) { if (!opened.includes(name)) opened.push(name); return cache; },
  async keys() { return opened.slice(); },
  async delete(name) { return true; },
};
global.fetch = async (request) => {
  if (!online) throw new Error('offline');
  return { ok: true, type: 'basic', body: 'network:' + request.url, clone() { return this; } };
};

const listeners = {};
const scope = {
  addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
  skipWaiting: async () => {},
  clients: { claim: async () => {} },
};
global.self = scope;

new Function(code)();

function fire(type, event) {
  return Promise.all((listeners[type] || []).map((fn) => fn(event)));
}

(async () => {
  await fire('install', { waitUntil: (promise) => promise });
  await fire('activate', { waitUntil: (promise) => promise });

  const cached = [...store.keys()].map((url) => url.replace(base, ''));
  online = false;

  const asked = [];
  const handler = listeners.fetch[0];
  await handler({
    request: { url: new URL('index.html', base).href, method: 'GET', mode: 'navigate' },
    respondWith: (promise) => asked.push(promise),
  });
  const offlinePage = asked.length ? await asked[0] : null;

  const unknown = [];
  await handler({
    request: { url: new URL('missing.js', base).href, method: 'GET', mode: 'no-cors' },
    respondWith: (promise) => unknown.push(promise),
  });
  let unknownFailed = false;
  try { await unknown[0]; } catch (error) { unknownFailed = true; }

  // With the network back, a page that changed on the server must win over the
  // stale cached copy, or visitors would never see an update.
  online = true;
  const fresh = [];
  await handler({
    request: { url: new URL('index.html', base).href, method: 'GET', mode: 'navigate' },
    respondWith: (promise) => fresh.push(promise),
  });
  const onlinePage = await fresh[0];
  const updatesWhenOnline = String(onlinePage.body).startsWith('network:');

  console.log(JSON.stringify({
    updatesWhenOnline,
    cached,
    offlinePageHasPlayground: Boolean(offlinePage && /مختبر/.test(offlinePage.body)),
    unknownFailsOffline: unknownFailed,
  }));
})().catch((error) => { console.error('ERR', error); process.exit(1); });
