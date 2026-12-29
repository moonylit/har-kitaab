const CACHE = "sumjho";
const LONGEST_WAIT_MS = 2000;
const SHELL = ["./", "app.js", "language.js", "manifest.webmanifest", "icon-192.png", "icon-512.png", "site.css", "scan.jpg",
  ...["devanagari", "bengali", "tamil", "telugu", "latin"].map((name) => `fonts/${name}.woff2`)];

self.addEventListener("install", (event) => {
  self.skipWaiting();
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
});
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const { method, url } = event.request;
  if (method === "GET" && new URL(url).origin === location.origin) {
    event.respondWith(answer(event));
  }
});

// The new page comes first, or an update would only be seen the second time. The saved copy
// answers without a network or on a slow one. Sound files never change under the same name.
async function answer(event) {
  const cache = await caches.open(CACHE);
  const address = event.request.url.split(/[?#]/)[0];
  const saved = await cache.match(address);
  if (saved && address.endsWith(".mp3")) return part(event.request, saved);
  if (!saved) return fetch(event.request);
  const isNew = (fresh) => fresh.ok && !fresh.redirected;
  const asked = fetch(address, { cache: "no-cache" });
  const kept = asked.then((fresh) => isNew(fresh) && cache.put(address, fresh.clone()));
  event.waitUntil(kept.catch(() => {})); // Offline: the saved copy stays.
  return Promise.race([
    asked.then((fresh) => (isNew(fresh) ? fresh : saved), () => saved),
    new Promise((done) => setTimeout(() => done(saved), LONGEST_WAIT_MS)),
  ]);
}

// Players ask for a piece of a sound file, and some refuse the whole file instead.
async function part(request, saved) {
  const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.get("Range") ?? "");
  if (!range) return saved;
  const sound = await saved.blob();
  const start = Number(range[1]);
  const end = range[2] ? Math.min(Number(range[2]), sound.size - 1) : sound.size - 1;
  return new Response(sound.slice(start, end + 1), {
    status: 206,
    headers: {
      "Content-Type": "audio/mpeg",
      "Content-Range": `bytes ${start}-${end}/${sound.size}`,
    },
  });
}
