const CACHE = "ahnen-netz-mobile:" + self.registration.scope + "__BUILD_ID__";
const ASSETS = __ASSETS__;

self.addEventListener("install", event => {
    const freshAssets = ASSETS.map(url => new Request(url, { cache: "reload" }));
    event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(freshAssets)));
});

self.addEventListener("message", event => {
    if (event.data === "activate-update") event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", event => {
    const prefix = "ahnen-netz-mobile:" + self.registration.scope;
    event.waitUntil((async () => {
        for (const key of await caches.keys()) {
            if (key.startsWith(prefix) && key !== CACHE) await caches.delete(key);
        }
        await self.clients.claim();
    })());
});

self.addEventListener("fetch", event => {
    const request = event.request;
    if (request.method !== "GET" || !request.url.startsWith(self.registration.scope)) return;
    event.respondWith((async () => {
        const cache = await caches.open(CACHE);
        if (request.mode === "navigate") return (await cache.match("./")) ?? fetch(request);
        return (await cache.match(request)) ?? fetch(request);
    })());
});
