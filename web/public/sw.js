/* Minimal Hoarfrost service worker (F7): app shell + last /tonight response with explicit stale marker. */
const SHELL_CACHE = "hoarfrost-shell-v2";
const TONIGHT_CACHE = "hoarfrost-tonight-v1";
const SHELL_URLS = [
  "/",
  "/tonight/",
  "/analytics/",
  "/farms/",
  "/advisor/",
  "/architecture/",
  "/login/",
  "/signup/",
  "/theme-init.js",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(SHELL_CACHE)
      .then((cache) => cache.addAll(SHELL_URLS))
      .catch(() => undefined)
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys.filter((k) => k !== SHELL_CACHE && k !== TONIGHT_CACHE).map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

function matchApiCacheKind(request) {
  if (request.method !== "GET") return null;
  try {
    const url = new URL(request.url);
    // Never intercept localhost Ollama (FR-7).
    if (url.port === "11434") return null;
    if (/\/tonight\/[^/]+$/.test(url.pathname)) return "tonight";
    if (/\/households\/[^/]+$/.test(url.pathname)) return "household";
    return null;
  } catch {
    return null;
  }
}

async function handleApiGet(request, kind) {
  const cache = await caches.open(TONIGHT_CACHE);
  try {
    const network = await fetch(request);
    if (network.ok) {
      const body = await network.clone().text();
      const headers = new Headers(network.headers);
      headers.set("x-hoarfrost-cached-at", new Date().toISOString());
      await cache.put(
        request,
        new Response(body, { status: network.status, statusText: network.statusText, headers })
      );
    }
    return network;
  } catch {
    const cached = await cache.match(request);
    if (!cached) {
      return new Response(
        JSON.stringify({
          error: {
            code: "offline",
            message: "You are offline and no saved tonight assessment is available yet.",
            request_id: "offline",
          },
        }),
        {
          status: 503,
          headers: { "content-type": "application/json" },
        }
      );
    }
    const staleBody = await cached.text();
    const staleHeaders = new Headers(cached.headers);
    if (kind === "tonight") {
      staleHeaders.set("x-hoarfrost-offline-stale", "true");
      if (!staleHeaders.has("x-hoarfrost-cached-at")) {
        staleHeaders.set("x-hoarfrost-cached-at", new Date().toISOString());
      }
    }
    return new Response(staleBody, {
      status: 200,
      headers: staleHeaders,
    });
  }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const apiKind = matchApiCacheKind(req);
  if (apiKind) {
    event.respondWith(handleApiGet(req, apiKind));
    return;
  }
  let url;
  try {
    url = new URL(req.url);
  } catch {
    return;
  }
  if (url.origin !== self.location.origin) return;

  // Network-first for same-origin app shell assets with cache fallback when offline.
  event.respondWith(
    fetch(req)
      .then((resp) => {
        if (resp.ok) {
          const copy = resp.clone();
          caches
            .open(SHELL_CACHE)
            .then((cache) => cache.put(req, copy))
            .catch(() => undefined);
        }
        return resp;
      })
      .catch(async () => {
        const hit = await caches.match(req, { ignoreSearch: req.mode === "navigate" });
        if (hit) return hit;
        if (req.mode === "navigate") {
          const root = await caches.match("/");
          if (root) return root;
        }
        return new Response("Offline", { status: 503 });
      })
  );
});
