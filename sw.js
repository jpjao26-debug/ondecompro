/* Service worker: abre rápido e funciona sem internet com os últimos preços baixados. */
const VERSAO = "oc-v12";
const BASE = ["./", "index.html", "estilo.css?v=11", "app.js?v=11", "analitica.js?v=1", "anuncios.js?v=3", "manifest.webmanifest", "icones/icone-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSAO).then((c) => c.addAll(BASE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    // só apaga caches antigos deste app ("oc-"); o de Maringá ("ocm-") fica (mesmo endereço base)
    caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("oc-") && k !== VERSAO).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return; // fotos dos mercados: direto da internet
  // a página do app, as páginas de texto, o patrocínio e o QR do Pix: tenta a internet primeiro (sem rede, usa a última cópia)
  if (e.request.mode === "navigate" || /\.(html|xml|txt)$/.test(url.pathname) || /\/(patrocinio\.json|pix\.svg)$/.test(url.pathname)) {
    e.respondWith(
      fetch(e.request).then((r) => {
        const copia = r.clone();
        caches.open(VERSAO).then((c) => c.put(e.request, copia));
        return r;
      }).catch(() => caches.match(e.request))
    );
    return;
  }
  if (url.pathname.includes("/dados/")) {
    // preços: tenta a internet primeiro; sem rede, usa a última cópia
    e.respondWith(
      fetch(e.request).then((r) => {
        const copia = r.clone();
        caches.open(VERSAO).then((c) => c.put(e.request.url.split("?")[0], copia));
        return r;
      }).catch(() => caches.match(e.request.url.split("?")[0]))
    );
    return;
  }
  e.respondWith(
    caches.match(e.request).then((r) => r || fetch(e.request).then((resp) => {
      const copia = resp.clone();
      caches.open(VERSAO).then((c) => c.put(e.request, copia));
      return resp;
    }))
  );
});
