const CACHE = "har-kitaab";
const SHELL = ["./", "app.js", "manifest.webmanifest", "icon-192.png", "icon-512.png"];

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

// The saved copy comes first, so a slow network never holds up a page. A new copy is
// fetched behind it for next time. Sound files never change under the same name.
async function answer(event) {
  const cache = await caches.open(CACHE);
  const address = event.request.url.split(/[?#]/)[0];
  const saved = await cache.match(address);
  if (saved && address.endsWith(".mp3")) return part(event.request, saved);
  if (!saved) return fetch(event.request);
  event.waitUntil(
    fetch(address)
      .then((fresh) => fresh.ok && !fresh.redirected && cache.put(address, fresh))
      .catch(() => {}), // Offline: the saved copy stays.
  );
  return saved;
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
