/* Mapa do Campus: service worker do PWA (doc 10: app instalável que funciona com sinal fraco).
   - Arquivos do site (CSS, JS, Leaflet, fontes): do cache, atualizados em segundo plano.
   - Páginas públicas e o extrato do mapa (/api/mapa.json): da rede; sem rede, a última cópia guardada.
   - Área da equipe, login, APIs de escrita e /saude: nunca passam pelo cache.
   - Ocorrências (08/12/2026): tudo abaixo de /ocorrencias/ fica fora do cache: as fotos de quem reportou, o formulário
     com o envio das fotos, a tela de recebida (com o código de acompanhamento), as ocorrências da pessoa e os links de
     uso único. A página /ocorrencias (sem a barra) e a camada pública /api/ocorrencias.json não têm dado pessoal.
   Os tiles do OpenStreetMap são de outro endereço e não passam por aqui. */
'use strict';
var VERSAO = '__VERSAO__';
var CACHE = 'mapa-campus-' + VERSAO;
var BASICOS = ['/offline', '/static/css/lasi.css', '/static/css/app.css', '/static/js/app.js', '/static/js/mapa.js',
  '/static/vendor/leaflet/leaflet.js', '/static/vendor/leaflet/leaflet.css', '/static/favicon.svg', '/api/mapa.json', '/'];
var NUNCA = /^\/(equipe|entrar|sair|redefinir-senha|api\/ocupacao|saude|sw\.js|q\/|ocorrencias\/)/;

self.addEventListener('install', function (ev) {
  ev.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(BASICOS); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (ev) {
  ev.waitUntil(caches.keys().then(function (nomes) {
    return Promise.all(nomes.filter(function (n) { return n.indexOf('mapa-campus-') === 0 && n !== CACHE; }).map(function (n) { return caches.delete(n); }));
  }).then(tirarDoCache).then(function () { return self.clients.claim(); }));
});

/* cópias que uma versão anterior deste arquivo guardou e que agora ficam fora do cache (ex.: /ocorrencias/...) */
function tirarDoCache() {
  return caches.open(CACHE).then(function (c) {
    return c.keys().then(function (pedidos) {
      return Promise.all(pedidos.filter(function (p) { return NUNCA.test(new URL(p.url).pathname); }).map(function (p) { return c.delete(p); }));
    });
  });
}

/* pacote C (Acervo): gravações e fotos das histórias não vão para o cache (uma autorização revogada sai do ar na hora;
   o áudio usa pedidos parciais). Este ouvinte vem antes do outro e o impede de responder: o navegador busca direto. */
self.addEventListener('fetch', function (ev) {
  if (/^\/historia\/\d+\/midia\//.test(new URL(ev.request.url).pathname)) { ev.stopImmediatePropagation(); }
});
/* holograma (07/12/2026): o vídeo de pessoa do guia 3D também fica fora do cache (revogação na hora, pedidos parciais). */
self.addEventListener('fetch', function (ev) {
  if (/^\/holograma\/video\//.test(new URL(ev.request.url).pathname)) { ev.stopImmediatePropagation(); }
});

function daRede(pedido) {
  return fetch(pedido).then(function (resp) {
    if (resp && resp.ok && resp.type === 'basic') {
      var copia = resp.clone();
      caches.open(CACHE).then(function (c) { c.put(pedido, copia); });
    }
    return resp;
  });
}

self.addEventListener('fetch', function (ev) {
  var pedido = ev.request;
  if (pedido.method !== 'GET') { return; }
  var url = new URL(pedido.url);
  if (url.origin !== self.location.origin || NUNCA.test(url.pathname)) { return; }
  if (url.pathname.indexOf('/static/') === 0) {
    ev.respondWith(caches.match(pedido).then(function (guardado) {
      var rede = daRede(pedido).catch(function () { return guardado; });
      return guardado || rede;
    }));
    return;
  }
  ev.respondWith(daRede(pedido).catch(function () {
    return caches.match(pedido).then(function (guardado) {
      if (guardado) { return guardado; }
      if (pedido.mode === 'navigate') { return caches.match('/offline'); }
      return new Response('', { status: 503, statusText: 'sem conexão' });
    });
  }));
});
