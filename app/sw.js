// Offline cache for 刷题训练场. VERSION changes whenever the page changes.
const VERSION = 'algo-41229e5c5b';
const CORE = ['./', './index.html', './manifest.webmanifest', './icon-180.png', './icon-192.png', './icon-512.png'].concat(["./katex/fonts/KaTeX_AMS-Regular.woff2", "./katex/fonts/KaTeX_Caligraphic-Bold.woff2", "./katex/fonts/KaTeX_Caligraphic-Regular.woff2", "./katex/fonts/KaTeX_Fraktur-Bold.woff2", "./katex/fonts/KaTeX_Fraktur-Regular.woff2", "./katex/fonts/KaTeX_Main-Bold.woff2", "./katex/fonts/KaTeX_Main-BoldItalic.woff2", "./katex/fonts/KaTeX_Main-Italic.woff2", "./katex/fonts/KaTeX_Main-Regular.woff2", "./katex/fonts/KaTeX_Math-BoldItalic.woff2", "./katex/fonts/KaTeX_Math-Italic.woff2", "./katex/fonts/KaTeX_SansSerif-Bold.woff2", "./katex/fonts/KaTeX_SansSerif-Italic.woff2", "./katex/fonts/KaTeX_SansSerif-Regular.woff2", "./katex/fonts/KaTeX_Script-Regular.woff2", "./katex/fonts/KaTeX_Size1-Regular.woff2", "./katex/fonts/KaTeX_Size2-Regular.woff2", "./katex/fonts/KaTeX_Size3-Regular.woff2", "./katex/fonts/KaTeX_Size4-Regular.woff2", "./katex/fonts/KaTeX_Typewriter-Regular.woff2", "./katex/katex.min.css", "./katex/katex.min.js"]);
// cache: 'reload' skips the browser HTTP cache, so a new VERSION never stores an old page.
self.addEventListener('install', e => { e.waitUntil(caches.open(VERSION).then(c => c.addAll(CORE.map(u => new Request(u, {cache: 'reload'})))).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  const font = url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com';
  if (url.origin !== location.origin && !font) return;
  // The page itself: network first (fresh when online), cache when offline.
  if (e.request.mode === 'navigate' || url.pathname.endsWith('/index.html')) {
    e.respondWith(fetch(e.request, {cache: 'no-cache'}).then(res => {
      if (res && res.ok) { const c = res.clone(); caches.open(VERSION).then(x => x.put(e.request, c)); }
      return res;
    }).catch(() => caches.match(e.request).then(hit => hit || caches.match('./index.html'))));
    return;
  }
  e.respondWith(caches.match(e.request).then(hit => {
    const net = fetch(e.request).then(res => { if (res && (res.ok || res.type === 'opaque')) { const c = res.clone(); caches.open(VERSION).then(x => x.put(e.request, c)); } return res; }).catch(() => hit);
    return hit || net;
  }));
});
