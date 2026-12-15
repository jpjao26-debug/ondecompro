/* Contador de visitas: Google Analytics 4 com o modo de consentimento do Google (LGPD).
   Enquanto a pessoa não aceita os cookies (aviso do anuncios.js), o Analytics roda sem cookies e só manda
   contagens anônimas; se ela aceitar, passa a medir normalmente; se recusar, continua sem cookies.
   Para ligar: coloque o ID da propriedade (começa com G-) em GA_ID. Vazio = não faz nada. */
(function () {
  const GA_ID = "";
  if (!GA_ID) return;
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  window.gtag = gtag;
  let escolha = null;
  try { escolha = localStorage.getItem("oc-cookies"); } catch (e) {}
  const ok = escolha === "sim" ? "granted" : "denied";
  gtag("consent", "default", { analytics_storage: ok, ad_storage: ok, ad_user_data: ok, ad_personalization: ok,
    wait_for_update: 500 });
  gtag("js", new Date());
  gtag("config", GA_ID);
  const s = document.createElement("script");
  s.async = true;
  s.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(GA_ID);
  document.head.appendChild(s);
  // o aviso de cookies (anuncios.js) avisa quando a pessoa escolhe
  document.addEventListener("oc-cookies", (ev) => {
    const v = ev.detail === "sim" ? "granted" : "denied";
    gtag("consent", "update", { analytics_storage: v, ad_storage: v, ad_user_data: v, ad_personalization: v });
  });
  // o app troca de tela sem recarregar: conta cada tela como uma página vista
  let ultima = location.href;
  const contar = () => {
    if (location.href === ultima) return;
    ultima = location.href;
    gtag("event", "page_view", { page_location: location.href, page_title: document.title });
  };
  window.addEventListener("popstate", contar);
  window.addEventListener("hashchange", contar);
})();
