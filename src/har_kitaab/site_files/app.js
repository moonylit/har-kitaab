// Keeps every opened page, and its voice once it is switched on, for use offline.
if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
  const worker = new URL("sw.js", document.currentScript.src);
  const keep = async (addresses) => {
    await navigator.serviceWorker.ready;
    const cache = await caches.open("har-kitaab");
    await cache.addAll(addresses);
  };
  // Without a saved copy the page still works online, so a failure only gets logged.
  const failed = (error) => console.warn("Not saved for offline use:", error);

  navigator.serviceWorker.register(worker).catch(failed);
  keep([location.pathname]).catch(failed);
  document.getElementById("voice")?.addEventListener("click", () => {
    keep([...new Set(Object.values(AUDIO))]).catch(failed);
  });
}
