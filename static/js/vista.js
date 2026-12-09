/* Mapa do Campus, pacote A: vista do campus com MapLibre GL JS 5 (build CSP em static/vendor/maplibre).
   Só os dados do campus (/api/vista.json): sem tiles de fora, sem fontes remotas (rótulos são botões HTML).
   Modos "Vista aérea" (de cima) e "Maquete 3D" (prédios com altura). Clique ou teclado num prédio: painel ao lado.
   A mesma informação em texto fica em /vista/lista. */
(function () {
  'use strict';

  var raiz = document.querySelector('[data-vista]');
  if (!raiz) { return; }
  var caixa = raiz.parentElement;
  var painel = document.querySelector('[data-vista-painel]');
  var painelInicial = painel ? painel.innerHTML : '';
  var carregando = caixa.querySelector('[data-vista-carregando]');
  var semWebgl = caixa.querySelector('[data-vista-sem-webgl]');
  var foco = raiz.getAttribute('data-foco') || '';
  var modo = raiz.getAttribute('data-modo') === 'aerea' ? 'aerea' : '3d';
  var destaques = raiz.hasAttribute('data-destaques') ? (raiz.getAttribute('data-destaques') || '').split(' ').filter(Boolean) : null;
  var filtroGrupo = raiz.getAttribute('data-grupo') || '';
  var filtroTipo = raiz.getAttribute('data-tipo') || '';
  var urlVista = raiz.getAttribute('data-url-vista') || '/vista';
  var semMovimento = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var CORES_GRUPO = { servicos: '#d99a1e', alimentacao: '#e06a3b', mobilidade: '#3d6fd1', acessibilidade: '#7b4fc4',
    convivencia: '#8a7a52', esporte: '#4c9a3c', ensino: '#787bf5', saude: '#cf4b7f', natureza: '#2f7d4f', outros: '#7d7d8a' };
  var LOCALE = {
    'Map.Title': 'Mapa do campus', 'NavigationControl.ResetBearing': 'Voltar para o norte', 'NavigationControl.ZoomIn': 'Aproximar',
    'NavigationControl.ZoomOut': 'Afastar', 'AttributionControl.ToggleAttribution': 'Mostrar as fontes do mapa',
    'AttributionControl.MapFeedback': 'Corrigir o mapa', 'FullscreenControl.Enter': 'Tela cheia', 'FullscreenControl.Exit': 'Sair da tela cheia',
    'ScaleControl.Meters': 'm', 'ScaleControl.Kilometers': 'km', 'CooperativeGesturesHandler.WindowsHelpText': 'Use Ctrl e a rolagem para aproximar',
    'CooperativeGesturesHandler.MacHelpText': 'Use ⌘ e a rolagem para aproximar', 'CooperativeGesturesHandler.MobileHelpText': 'Use dois dedos para mover o mapa'
  };

  function temWebgl() {
    try {
      var c = document.createElement('canvas');
      return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
    } catch (e) { return false; }
  }
  function falhar(texto) {
    if (carregando) { carregando.hidden = true; }
    if (semWebgl) {
      if (texto) { semWebgl.querySelector('strong').textContent = texto; }
      semWebgl.hidden = false;
    }
  }
  if (!window.maplibregl || !temWebgl()) { falhar(); return; }
  var ml = window.maplibregl;
  ml.setWorkerUrl(raiz.getAttribute('data-worker'));
  if (carregando) { carregando.hidden = false; }

  fetch(raiz.getAttribute('data-api'), { headers: { Accept: 'application/json' } })
    .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.json(); })
    .then(iniciar)
    .catch(function () { falhar('Não deu para carregar o mapa agora.'); });

  /* ---------------- cores ---------------- */
  function clarear(hex, t) {
    var n = parseInt(hex.slice(1), 16);
    var r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    function m(c) { return Math.round(c + (255 - c) * t); }
    return 'rgb(' + m(r) + ',' + m(g) + ',' + m(b) + ')';
  }
  function corCategoria(d, clara) {
    var e = ['match', ['get', 'categoria']];
    d.categorias.forEach(function (c) { e.push(c.chave, clara ? clarear(c.cor, 0.5) : c.cor); });
    e.push('#a5a5b2');
    return e;
  }
  function corPredio(d) {
    var e = ['case', ['boolean', ['get', 'estimada'], false], corCategoria(d, true), corCategoria(d, false)];
    if (destaques) { e = ['case', ['in', ['get', 'chave'], ['literal', destaques]], ['case', ['boolean', ['get', 'estimada'], false], corCategoria(d, true), corCategoria(d, false)], '#d6d7df']; }
    return e;
  }
  function corGrupo() {
    var e = ['match', ['get', 'grupo']];
    Object.keys(CORES_GRUPO).forEach(function (k) { e.push(k, CORES_GRUPO[k]); });
    e.push('#7d7d8a');
    return e;
  }

  /* ---------------- estilo: só fontes GeoJSON locais ---------------- */
  function estilo(d) {
    var c = d.camadas;
    var fontes = {};
    Object.keys(c).forEach(function (k) { fontes[k] = { type: 'geojson', data: c[k] }; });
    if (d.ortofoto) {
      fontes.ortofoto = { type: 'raster', tiles: [d.ortofoto.url], tileSize: 256, maxzoom: 21, attribution: d.ortofoto.atribuicao };
    }
    var largura = function (a, b) { return ['interpolate', ['linear'], ['zoom'], 15, a, 19, b]; };
    var camadas = [
      { id: 'fundo', type: 'background', paint: { 'background-color': '#e4e6ee' } },
      { id: 'campus', type: 'fill', source: 'campus', paint: { 'fill-color': '#f1f3ec' } }
    ];
    if (d.ortofoto) { camadas.push({ id: 'ortofoto', type: 'raster', source: 'ortofoto', layout: { visibility: 'none' } }); }
    camadas = camadas.concat([
      { id: 'mata', type: 'fill', source: 'mata', paint: { 'fill-color': '#b3d1a4' } },
      { id: 'verde', type: 'fill', source: 'verde', paint: { 'fill-color': '#d2e7c6' } },
      { id: 'esporte', type: 'fill', source: 'esporte', paint: { 'fill-color': '#c3dfb1', 'fill-outline-color': '#8bbd77' } },
      { id: 'agua', type: 'fill', source: 'agua', paint: { 'fill-color': '#b7d4ec' } },
      { id: 'pedestres', type: 'fill', source: 'pedestres', paint: { 'fill-color': '#ebe6da' } },
      { id: 'obra', type: 'fill', source: 'obra', paint: { 'fill-color': '#eadfce' } },
      { id: 'estac', type: 'fill', source: 'estacionamentos', paint: { 'fill-color': foco === 'estacionamentos' ? '#cfdaf5' : '#dcdde7', 'fill-outline-color': foco === 'estacionamentos' ? '#3d6fd1' : '#a6a8bb' } },
      { id: 'vias-borda', type: 'line', source: 'vias', filter: ['!=', ['get', 'tipo'], 'caminho'], layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': '#c6c9d6', 'line-width': largura(4, 14) } },
      { id: 'vias', type: 'line', source: 'vias', filter: ['!=', ['get', 'tipo'], 'caminho'], layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': '#ffffff', 'line-width': largura(2.5, 11) } },
      { id: 'caminhos', type: 'line', source: 'vias', filter: ['==', ['get', 'tipo'], 'caminho'], layout: { 'line-cap': 'round' },
        paint: { 'line-color': '#9a8e76', 'line-width': largura(1.2, 3), 'line-dasharray': [2, 1.5] } },
      { id: 'fileiras', type: 'line', source: 'fileiras', paint: { 'line-color': '#6ea25f', 'line-width': largura(2, 6), 'line-dasharray': [0.5, 1.2] } },
      { id: 'arvores', type: 'circle', source: 'arvores', paint: { 'circle-color': '#6aa35c', 'circle-opacity': 0.85, 'circle-radius': largura(2, 7),
        'circle-stroke-color': '#4f8443', 'circle-stroke-width': 0.6 } },
      { id: 'mascara', type: 'fill', source: 'mascara', paint: { 'fill-color': '#e4e6ee' } },
      { id: 'contorno', type: 'line', source: 'campus', paint: { 'line-color': '#a9abd0', 'line-width': 2 } },
      { id: 'predios-plano', type: 'fill', source: 'predios', paint: { 'fill-color': corPredio(d), 'fill-opacity': 0.95 } },
      { id: 'predios-borda', type: 'line', source: 'predios', paint: { 'line-color': 'rgba(30,30,50,0.45)', 'line-width': 0.8 } },
      { id: 'corredores-plano', type: 'fill', source: 'corredores', paint: { 'fill-color': '#c9caf2', 'fill-outline-color': '#8f91e6' } },
      { id: 'sel-linha', type: 'line', source: 'predios', filter: ['==', ['get', 'chave'], '__nada__'], paint: { 'line-color': '#2b2d8f', 'line-width': 3.5 } },
      { id: 'corredores-3d', type: 'fill-extrusion', source: 'corredores', paint: { 'fill-extrusion-color': '#c3c5f1',
        'fill-extrusion-height': ['get', 'altura'], 'fill-extrusion-base': ['get', 'base'], 'fill-extrusion-opacity': 0.9 } },
      { id: 'predios-3d', type: 'fill-extrusion', source: 'predios', paint: { 'fill-extrusion-color': corPredio(d),
        'fill-extrusion-height': ['get', 'altura'], 'fill-extrusion-base': ['get', 'base'], 'fill-extrusion-opacity': 0.96,
        'fill-extrusion-vertical-gradient': true } },
      { id: 'sel-3d', type: 'fill-extrusion', source: 'predios', filter: ['==', ['get', 'chave'], '__nada__'], paint: { 'fill-extrusion-color': '#3d3fa6',
        'fill-extrusion-height': ['+', ['get', 'altura'], 0.4], 'fill-extrusion-base': ['get', 'base'], 'fill-extrusion-opacity': 0.96 } },
      { id: 'pontos', type: 'circle', source: 'pontos', paint: { 'circle-color': corGrupo(),
        'circle-radius': ['interpolate', ['linear'], ['zoom'],
          15, ['case', ['boolean', ['get', 'miudo'], false], 1.5, foco === 'pontos' ? 4.5 : 3.5],
          19, ['case', ['boolean', ['get', 'miudo'], false], 4.5, foco === 'pontos' ? 9 : 7]],
        'circle-stroke-color': '#ffffff', 'circle-stroke-width': 1.5 } }
    ]);
    return { version: 8, sources: fontes, layers: camadas };
  }

  /* ---------------- vista ---------------- */
  function iniciar(d) {
    var limites = d.limites;
    var folga = 0.004;
    var mapa;
    try {
      mapa = new ml.Map({
        container: raiz, style: estilo(d), bounds: limites, fitBoundsOptions: { padding: 24 },
        maxBounds: [[limites[0][0] - folga, limites[0][1] - folga], [limites[1][0] + folga, limites[1][1] + folga]],
        minZoom: 14, maxZoom: 19.5, maxPitch: 70, attributionControl: false, locale: LOCALE, dragRotate: true,
        fadeDuration: 0, cooperativeGestures: raiz.getAttribute('data-embutida') === '1'
      });
    } catch (e) { falhar(); return; }
    var largo = window.matchMedia('(min-width: 901px)').matches;
    mapa.addControl(new ml.NavigationControl({ visualizePitch: true, showCompass: true, showZoom: true }), 'top-right');
    mapa.addControl(new ml.ScaleControl({ maxWidth: 110, unit: 'metric' }), 'bottom-left');
    mapa.addControl(new ml.AttributionControl({ compact: !largo,
      customAttribution: '<a href="https://www.openstreetmap.org/copyright" rel="noopener">© colaboradores do OpenStreetMap</a>' }), 'bottom-right');

    var sel = '';
    var ativas = d.categorias.map(function (c) { return c.chave; });
    var rotulos = [];
    var marcasEstac = [];
    var porChave = {};
    var limitesPorChave = {};
    d.rotulos.forEach(function (r) { porChave[r.chave] = r; });
    d.camadas.predios.features.forEach(function (f) {
      var k = f.properties.chave;
      if (!k) { return; }
      var b = limitesPorChave[k] || [Infinity, Infinity, -Infinity, -Infinity];
      var polis = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
      polis.forEach(function (p) { p[0].forEach(function (c) {
        b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]); b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]);
      }); });
      limitesPorChave[k] = b;
    });

    function dur(ms) { return semMovimento ? 0 : ms; }
    function mover(alvo) { alvo.duration = dur(alvo.duration || 900); alvo.essential = false; mapa.easeTo(alvo); }
    function vis(ids, ligado) {
      ids.forEach(function (id) { if (mapa.getLayer(id)) { mapa.setLayoutProperty(id, 'visibility', ligado ? 'visible' : 'none'); } });
    }
    function filtroCategorias() {
      var f = ['any', ['in', ['get', 'categoria'], ['literal', ativas]], ['==', ['get', 'chave'], sel || '__nada__']];
      ['predios-3d', 'predios-plano', 'predios-borda'].forEach(function (id) { mapa.setFilter(id, f); });
      if (typeof avisar === 'function') { avisar('filtro', { ativas: ativas.slice(), sel: sel }); }
    }
    function filtroPontos() {
      var f = ['all'];
      if (filtroGrupo) { f.push(['==', ['get', 'grupo'], filtroGrupo]); }
      if (filtroTipo) { f.push(['==', ['get', 'tipo'], filtroTipo]); }
      mapa.setFilter('pontos', f.length > 1 ? f : null);
    }
    function camera3d() { return { pitch: 52, bearing: mapa.getBearing() || -18 }; }

    /* mapa 3D em camadas (07/12/2026): static/js/mapa3d.js ouve estes eventos para desenhar os andares e as salas */
    function avisar(nome, detalhe) {
      try { document.dispatchEvent(new CustomEvent('vista:' + nome, { detail: detalhe })); } catch (e) { /* navegador antigo */ }
    }
    function aplicarModo(novo, animar) {
      modo = novo;
      var tres = modo === '3d';
      vis(['predios-3d', 'corredores-3d', 'sel-3d'], tres);
      vis(['predios-plano', 'predios-borda', 'corredores-plano', 'sel-linha'], !tres);
      // só os botões: o contêiner do mapa também tem data-modo (aria-pressed nele era o "aria-allowed-attr" do axe)
      document.querySelectorAll('button[data-modo]').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-modo') === modo ? 'true' : 'false'); });
      if (animar !== false) { mover(tres ? camera3d() : { pitch: 0, bearing: 0 }); } else if (tres) { mapa.jumpTo(camera3d()); }
      avisar('modo', { modo: modo });
    }

    /* rótulos: botões HTML (teclado e leitor de tela), com os que se sobrepõem escondidos.
       08/12/2026: as marcas dos estacionamentos também se escondem quando batem num rótulo ou noutra marca, e rótulo ou
       marca que fica embaixo dos controles do mapa, da barra de abas do celular ou fora da tela sai até a próxima
       arrumação (alvos de 24 px sem nada por cima: o axe apontava "target-size" na vista e nos estacionamentos). */
    function bateEm(r, lista) { return lista.some(function (o) { return !(r[2] < o[0] || r[0] > o[2] || r[3] < o[1] || r[1] > o[3]); }); }
    /* rodada 6 (desempenho, 08/12/2026): só ficam no mapa os rótulos que aparecem na tela (dentro da tela, sem bater
       noutro, no máximo MAX_ROTULOS); os outros saem do DOM (o MapLibre move cada marcador a cada quadro). O caminho
       pelo teclado continua na lista ao lado e no "Ir para". */
    var MAX_ROTULOS = 30;
    function ligarMarca(x, ligar) {
      if (ligar && !x.vivo) { x.m.addTo(mapa); x.vivo = true; } else if (!ligar && x.vivo) { x.m.remove(); x.vivo = false; }
    }
    function naTela(p, w, h) {
      var c = mapa.getCanvas();
      return p.x + w / 2 > 0 && p.x - w / 2 < c.clientWidth && p.y + h / 2 > 0 && p.y - h / 2 < c.clientHeight;
    }
    function arrumarRotulos() {
      var longe = mapa.getZoom() < 15.6;
      caixa.classList.toggle('vista-longe', longe);
      var ocupados = [];
      var visiveis = [];
      var vivos = 0;
      var comRotulos = !longe && !caixa.classList.contains('vista-sem-rotulos');
      rotulos.forEach(function (x) {
        var eSel = x.r.chave === sel;
        if (!eSel && (!comRotulos || ativas.indexOf(x.r.categoria) < 0)) { x.el.classList.add('is-oculto'); ligarMarca(x, false); return; }
        if (x.vivo && x.el.offsetWidth) { x.w = x.el.offsetWidth; x.h = x.el.offsetHeight; }
        var p = mapa.project(x.r.lonlat);
        var w = x.w || 40, h = x.h || 20;
        var r = [p.x - w / 2 - 3, p.y - h / 2 - 2, p.x + w / 2 + 3, p.y + h / 2 + 2];
        if (!eSel && (vivos >= MAX_ROTULOS || !naTela(p, w, h) || bateEm(r, ocupados))) { x.el.classList.add('is-oculto'); ligarMarca(x, false); return; }
        x.el.classList.remove('is-oculto');
        ligarMarca(x, true);
        ocupados.push(r);
        if (!eSel) { vivos += 1; visiveis.push(x.el); }
      });
      marcasEstac.forEach(function (x) {
        x.el.classList.remove('is-oculto');
        var p = mapa.project(x.e.lonlat);
        ligarMarca(x, naTela(p, 28, 28));
        if (!x.vivo) { return; }
        var r = [p.x - 14, p.y - 14, p.x + 14, p.y + 14];      // 24 px e a borda, com folga
        if (bateEm(r, ocupados)) { x.el.classList.add('is-oculto'); } else { ocupados.push(r); visiveis.push(x.el); }
      });
      // o que ficou embaixo dos controles do mapa, da barra de abas do celular ou fora da tela também se esconde
      visiveis.forEach(function (el) { if (coberto(el)) { el.classList.add('is-oculto'); } });
    }
    function coberto(el) {
      var c = el.getBoundingClientRect();
      if (!c.width || !c.height) { return false; }
      var dx = Math.min(4, c.width / 4), dy = Math.min(4, c.height / 4);
      return [[c.left + dx, c.top + dy], [c.right - dx, c.top + dy], [c.left + dx, c.bottom - dy], [c.right - dx, c.bottom - dy]].some(function (p) {
        var e = document.elementFromPoint(p[0], p[1]);
        // os marcadores das camadas do mapa 3D (banheiros, salas, ocorrências) ficam de fora: o mapa3d.js arruma os dele
        return !e || (e !== el && !el.contains(e) && !e.closest('.maplibregl-marker'));
      });
    }
    // marcadores que outras camadas põem ou tiram depois (mapa 3D), a página que rola e a tela que muda de tamanho:
    // arruma de novo no quadro seguinte
    var arrumarDepois = null;
    function arrumarNoQuadro() {
      if (arrumarDepois) { return; }
      arrumarDepois = requestAnimationFrame(function () { arrumarDepois = null; arrumarRotulos(); });
    }
    if (window.MutationObserver) { new MutationObserver(arrumarNoQuadro).observe(mapa.getCanvasContainer(), { childList: true }); }
    window.addEventListener('scroll', arrumarNoQuadro, { passive: true });
    window.addEventListener('resize', arrumarNoQuadro);
    if (document.fonts && document.fonts.ready) { document.fonts.ready.then(arrumarNoQuadro); }   // a largura dos rótulos muda com a fonte
    function criarRotulos() {
      d.rotulos.forEach(function (r) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'vista-rotulo cat-' + r.categoria;
        b.textContent = r.texto;
        b.title = r.nome;
        b.setAttribute('aria-label', (r.codigo ? 'Bloco ' + r.codigo + ', ' : '') + r.nome);
        b.addEventListener('click', function (ev) { ev.stopPropagation(); selecionar(r.chave, true); });
        // entra no mapa uma vez (a largura do rótulo fica guardada) e sai na primeira arrumação se não couber
        rotulos.push({ r: r, el: b, m: new ml.Marker({ element: b, anchor: 'center' }).setLngLat(r.lonlat).addTo(mapa), vivo: true });
      });
      rotulos.sort(function (a, b) { return (a.r.codigo ? 0 : 1) - (b.r.codigo ? 0 : 1); });
      (d.estacionamentos || []).forEach(function (e) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'vista-estac-marca';
        b.textContent = 'P';
        b.setAttribute('aria-label', e.nome);
        b.title = e.nome;
        b.addEventListener('click', function (ev) { ev.stopPropagation(); abrirEstacionamento(e.osm, true); });
        marcasEstac.push({ e: e, el: b, m: new ml.Marker({ element: b, anchor: 'center' }).setLngLat(e.lonlat).addTo(mapa), vivo: true });
      });
    }

    /* painel ao lado (na /vista) ou a lista da própria página (mapas embutidos) */
    function abrirPainel(consulta, alvoLista, alternativa) {
      if (!painel) {
        var el = alvoLista ? document.getElementById(alvoLista) : null;
        if (el) {
          el.scrollIntoView({ behavior: semMovimento ? 'auto' : 'smooth', block: 'center' });
          if (history.replaceState) { history.replaceState(null, '', '#' + alvoLista); }
          el.classList.add('is-alvo');
        } else if (alternativa) {
          window.location.href = urlVista + '#' + alternativa;
        }
        return;
      }
      painel.setAttribute('aria-busy', 'true');
      fetch(raiz.getAttribute('data-painel') + '?' + consulta, { headers: { Accept: 'text/html' } })
        .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.text(); })
        .then(function (html) {
          painel.innerHTML = html;
          painel.removeAttribute('aria-busy');
          // passada de interface: no celular o painel é uma folha por baixo do mapa (interface.css), sem rolar a página
          painel.classList.add('painel-aberto');
          var t = painel.querySelector('[data-painel-titulo]');
          if (t) { t.focus({ preventScroll: true }); }
          if (!largo) {
            var topoMapa = raiz.getBoundingClientRect().top;
            if (topoMapa < 0 || topoMapa > window.innerHeight * 0.3) {
              raiz.scrollIntoView({ block: 'start', behavior: semMovimento ? 'auto' : 'smooth' });
            }
          }
        })
        .catch(function () {
          painel.removeAttribute('aria-busy');
          painel.innerHTML = '<p class="notice notice-warn">Não deu para abrir os detalhes agora.</p>';
        });
    }
    function marcarHash(valor) {
      if (!painel || !history.replaceState) { return; }
      history.replaceState(null, '', valor ? '#' + valor : window.location.pathname + window.location.search);
    }
    function limparSelecao() {
      sel = '';
      mapa.setFilter('sel-3d', ['==', ['get', 'chave'], '__nada__']);
      mapa.setFilter('sel-linha', ['==', ['get', 'chave'], '__nada__']);
      rotulos.forEach(function (x) { x.el.classList.remove('is-sel'); });
      filtroCategorias();
      avisar('selecao', { chave: '' });
    }
    function enquadrar(b, zoomMax) {
      var cam = mapa.cameraForBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 120, maxZoom: zoomMax || 17.6, bearing: mapa.getBearing() });
      if (cam) { mover({ center: cam.center, zoom: cam.zoom, pitch: modo === '3d' ? 55 : 0 }); }
    }
    function selecionar(chave, voar) {
      if (!chave) { return; }
      sel = chave;
      mapa.setFilter('sel-3d', ['==', ['get', 'chave'], chave]);
      mapa.setFilter('sel-linha', ['==', ['get', 'chave'], chave]);
      rotulos.forEach(function (x) { x.el.classList.toggle('is-sel', x.r.chave === chave); });
      filtroCategorias();
      if (voar && limitesPorChave[chave]) { enquadrar(limitesPorChave[chave]); }
      abrirPainel('predio=' + encodeURIComponent(chave), 'g-' + chave, 'predio=' + chave);
      marcarHash('predio=' + chave);
      arrumarRotulos();
      avisar('selecao', { chave: chave });
    }
    function abrirEstacionamento(osm, voar) {
      var e = (d.estacionamentos || []).filter(function (x) { return x.osm === osm; })[0];
      if (voar && e) { mover({ center: e.lonlat, zoom: Math.max(mapa.getZoom(), 17.6) }); }
      limparSelecao();
      abrirPainel('estacionamento=' + encodeURIComponent(osm), 'e-' + osm.replace('/', '-'), 'estacionamento=' + osm);
      marcarHash('estacionamento=' + osm);
    }
    function abrirPonto(id, lonlat) {
      if (lonlat) { mover({ center: lonlat, zoom: Math.max(mapa.getZoom(), 18) }); }
      limparSelecao();
      abrirPainel('ponto=' + encodeURIComponent(id), id.replace(/[:/]/g, '-'), 'ponto=' + id);
      marcarHash('ponto=' + id);
    }
    function lerHash() {
      var h = decodeURIComponent((window.location.hash || '').slice(1));
      var m = /^(predio|estacionamento|ponto)=(.+)$/.exec(h);
      if (!m) { return; }
      if (m[1] === 'predio') { selecionar(m[2], true); }
      if (m[1] === 'estacionamento') { abrirEstacionamento(m[2], true); }
      if (m[1] === 'ponto') {
        var f = d.camadas.pontos.features.filter(function (x) { return x.properties.id === m[2]; })[0];
        abrirPonto(m[2], f ? f.geometry.coordinates : null);
      }
    }

    /* clique e passagem do mouse */
    var interativas = ['pontos', 'sel-3d', 'predios-3d', 'predios-plano', 'estac'];
    var dica = document.createElement('div');
    dica.className = 'vista-hover';
    dica.hidden = true;
    caixa.appendChild(dica);
    function primeira(ponto) {
      var camadas = interativas.filter(function (id) { return mapa.getLayer(id) && mapa.getLayoutProperty(id, 'visibility') !== 'none'; });
      var achados = mapa.queryRenderedFeatures(ponto, { layers: camadas });
      return achados[0] || null;
    }
    mapa.on('click', function (ev) {
      var f = primeira(ev.point);
      if (!f) { return; }
      var p = f.properties;
      if (f.layer.id === 'pontos') { abrirPonto(p.id, f.geometry.coordinates); }
      else if (f.layer.id === 'estac') { abrirEstacionamento(p.osm, false); }
      else if (p.chave) { selecionar(p.chave, false); }
      else if (painel) {
        limparSelecao();
        painel.innerHTML = '<div class="vista-painel-topo"><div><span class="vista-eyebrow">Prédio</span><h2 tabindex="-1" data-painel-titulo>Sem nome no OSM</h2></div></div>' +
          '<p class="small">Este contorno ainda não tem nome. <a href="https://www.openstreetmap.org/' + encodeURI(p.osm) + '" rel="noopener">Ver no OpenStreetMap</a>.</p>';
      }
    });
    mapa.on('mousemove', function (ev) {
      var f = primeira(ev.point);
      mapa.getCanvas().style.cursor = f ? 'pointer' : '';
      if (!f || !largo) { dica.hidden = true; return; }
      var p = f.properties;
      dica.textContent = p.nome || (f.layer.id === 'estac' ? 'Estacionamento' : 'Prédio sem nome');
      dica.style.left = (ev.point.x + 14) + 'px';
      dica.style.top = (ev.point.y + 10) + 'px';
      dica.hidden = false;
    });
    mapa.on('mouseout', function () { dica.hidden = true; });

    /* controles da página */
    function ligarControles() {
      // só os botões: um clique em qualquer ponto do mapa (que também tem data-modo) refazia o modo e mexia na câmera
      document.querySelectorAll('button[data-modo]').forEach(function (b) {
        b.addEventListener('click', function () { aplicarModo(b.getAttribute('data-modo')); });
      });
      document.querySelectorAll('[data-categoria]').forEach(function (b) {
        b.addEventListener('click', function () {
          var k = b.getAttribute('data-categoria');
          var i = ativas.indexOf(k);
          if (i >= 0) { ativas.splice(i, 1); } else { ativas.push(k); }
          b.setAttribute('aria-pressed', i >= 0 ? 'false' : 'true');
          filtroCategorias();
          arrumarRotulos();
        });
      });
      var GRUPOS_CAMADA = { verde: ['mata', 'verde', 'esporte'], agua: ['agua'], vias: ['vias-borda', 'vias', 'caminhos', 'pedestres'],
        estacionamentos: ['estac'], pontos: ['pontos'], arvores: ['arvores', 'fileiras'], ortofoto: ['ortofoto'] };
      document.querySelectorAll('[data-camada]').forEach(function (b) {
        b.addEventListener('click', function () {
          var ligado = b.getAttribute('aria-pressed') !== 'true';
          var k = b.getAttribute('data-camada');
          b.setAttribute('aria-pressed', ligado ? 'true' : 'false');
          if (k === 'rotulos') { caixa.classList.toggle('vista-sem-rotulos', !ligado); arrumarRotulos(); return; }
          if (k === 'estacionamentos') { caixa.classList.toggle('vista-sem-estac', !ligado); }
          vis(GRUPOS_CAMADA[k] || [], ligado);
        });
      });
      var presets = caixa.querySelector('[data-vista-presets]');
      if (presets) {
        presets.hidden = false;
        var entrada = (d.presets || []).filter(function (p) { return p.id === 'entrada'; })[0];
        var botaoEntrada = presets.querySelector('[data-preset="entrada"]');
        if (entrada && botaoEntrada) { botaoEntrada.hidden = false; botaoEntrada.title = entrada.fonte; }
        presets.addEventListener('click', function (ev) {
          var b = ev.target.closest('[data-preset]');
          if (!b) { return; }
          if (b.getAttribute('data-preset') === 'geral') {
            limparSelecao();
            if (painel) { painel.innerHTML = painelInicial; painel.classList.remove('painel-aberto'); }
            marcarHash('');
            var cam = mapa.cameraForBounds(limites, { padding: 30, bearing: modo === '3d' ? -18 : 0 });
            mover({ center: cam.center, zoom: cam.zoom, bearing: modo === '3d' ? -18 : 0, pitch: modo === '3d' ? 50 : 0 });
          } else if (entrada) {
            mover({ center: entrada.centro, zoom: entrada.zoom, bearing: entrada.bearing, pitch: modo === '3d' ? 62 : 0, duration: 1400 });
          }
        });
        var ir = presets.querySelector('[data-vista-ir]');
        if (ir) {
          d.rotulos.forEach(function (r) {
            var o = document.createElement('option');
            o.value = r.chave;
            o.textContent = (r.codigo ? r.codigo + ' · ' : '') + r.nome;
            ir.appendChild(o);
          });
          ir.addEventListener('change', function () { if (ir.value) { selecionar(ir.value, true); } });
        }
      }
      if (painel) {
        painel.addEventListener('click', function (ev) {
          if (ev.target.closest('[data-painel-fechar]')) {
            limparSelecao();
            painel.classList.remove('painel-aberto');
            painel.innerHTML = painelInicial;
            marcarHash('');
            raiz.querySelector('canvas') && raiz.querySelector('canvas').focus();
          }
        });
      }
      window.addEventListener('hashchange', lerHash);
    }

    var pronto = false;
    var espera = setTimeout(function () { if (!pronto) { falhar('O mapa demorou para abrir neste aparelho.'); } }, 20000);
    mapa.on('load', function () {
      pronto = true;
      clearTimeout(espera);
      if (carregando) { carregando.hidden = true; }
      criarRotulos();
      ligarControles();
      if (foco) { caixa.classList.add('vista-foco-' + foco); }
      if (foco === 'pontos') { filtroPontos(); vis(['arvores'], filtroGrupo === 'natureza' || filtroTipo === 'arvore'); }
      if (foco === 'estacionamentos' || foco === 'pesquisa') { vis(['pontos', 'arvores', 'fileiras'], false); }
      if (destaques && destaques.length) {
        // enquadra os prédios em destaque (ex.: os que têm laboratório)
        var bb = [Infinity, Infinity, -Infinity, -Infinity];
        destaques.forEach(function (k) {
          var b = limitesPorChave[k];
          if (b) { bb = [Math.min(bb[0], b[0]), Math.min(bb[1], b[1]), Math.max(bb[2], b[2]), Math.max(bb[3], b[3])]; }
        });
        if (isFinite(bb[0])) {
          var camD = mapa.cameraForBounds([[bb[0], bb[1]], [bb[2], bb[3]]], { padding: 40 });
          if (camD) { mapa.jumpTo({ center: camD.center, zoom: camD.zoom }); }
        }
      }
      if (d.nucleo && !foco && !window.location.hash) {
        // primeira vista: os blocos centrais, perto o bastante para ver nomes e alturas
        var cam = mapa.cameraForBounds(d.nucleo, { padding: largo ? 40 : 10 });
        if (cam) { mapa.jumpTo({ center: cam.center, zoom: Math.max(cam.zoom, 16.2) }); }
      }
      aplicarModo(modo, false);
      filtroCategorias();
      arrumarRotulos();
      avisar('pronta', { mapa: mapa, dados: d, caixa: caixa, raiz: raiz, painel: painel, selecionar: selecionar, limparSelecao: limparSelecao,
        abrirPainel: abrirPainel, marcarHash: marcarHash, mover: mover, vis: vis, arrumarRotulos: arrumarRotulos,
        modo: function () { return modo; }, ativas: function () { return ativas.slice(); }, sel: function () { return sel; },
        semMovimento: semMovimento, largo: largo });
      lerHash();
    });
    mapa.on('moveend', arrumarRotulos);
    mapa.on('error', function (ev) { if (window.console && ev && ev.error) { console.warn('vista:', ev.error.message || ev.error); } });
  }
})();
