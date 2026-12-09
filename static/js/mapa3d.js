/* Mapa do Campus: mapa 3D em camadas (pedido da equipe LASI, 07/12/2026).
   Roda por cima da vista (vista.js): quando o mapa abre (evento "vista:pronta"), lê /api/mapa3d.json e desenha cada
   prédio por andar, a pilha de andares (tirar o telhado, ver um andar, separar os andares), as salas das plantas
   publicadas com nome e ícone, banheiros, acessibilidade, pesquisa, ocorrências, a vista aérea (CBERS-4A, INPE) e o
   mini mapa. Paleta "pergaminho" ou moderna. Celular: o painel vira folha embaixo. Aparelho lento: modo leve.
   CSP estrita: nada inline; posição e cor só por element.style.setProperty. */
(function () {
  'use strict';

  var raiz = document.querySelector('[data-mapa3d]');
  if (!raiz) { return; }
  var controles = document.querySelector('[data-m3-controles]');
  var semMovimento = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var GAP = 9;                   // metros entre os andares na vista separada
  var PLACA = 0.35;              // espessura do andar quando as salas aparecem
  var guardar = {
    ler: function (k, padrao) { try { var v = window.localStorage.getItem('mapa3d:' + k); return v === null ? padrao : JSON.parse(v); } catch (e) { return padrao; } },
    gravar: function (k, v) { try { window.localStorage.setItem('mapa3d:' + k, JSON.stringify(v)); } catch (e) { /* modo privado */ } }
  };
  var CAMADAS_PADRAO = { predios: true, andares: true, salas: true, banheiros: true, acessibilidade: true, estacionamentos: true,
    pesquisa: false, servicos: true, verde: true, ocorrencias: true, rotas: true, aerea: false, nomes: true };
  var st = {
    v: null, mapa: null, d: null, m3: null, sel: '', andar: null, separar: false, gap: 0, estilo: guardar.ler('estilo', 'moderno'),
    camadas: Object.assign({}, CAMADAS_PADRAO, guardar.ler('camadas', {})), leve: false, leveForcado: false,
    marcas: { salas: [], banheiros: [], acess: [], pesquisa: [], ocorrencias: [] }, ocorr: null, h: {}, raf: 0
  };

  /* ---------------- ícones (Lucide, ISC) ---------------- */
  var ICONES = {
    bath: ['M9 6 6.5 3.5a1.5 1.5 0 0 0-1-.5C4.683 3 4 3.683 4 4.5V17a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5', 'M10 5 8 7', 'M2 12h20', 'M7 19v2', 'M17 19v2'],
    acess: ['M16 4a1 1 0 1 0 0-.01', 'm18 19 1-7-6 1', 'm5 8 3-3 5.5 3-2.36 3.5', 'M4.24 14.5a5 5 0 0 0 6.88 6', 'M13.76 17.5a5 5 0 0 0-6.88-6'],
    flask: ['M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2', 'M6.453 15h11.094', 'M8.5 2h7'],
    porta: ['M10 21H2', 'M10 3H7a2 2 0 0 0-2 2v16', 'M14 12h.01', 'M19 21V5a2 2 0 0 0-1.675-1.974l-6.163-1.013A1 1 0 0 0 10 3v18a1 1 0 0 0 1.124.992z', 'M22 21h-3'],
    aula: ['M2 3h20', 'M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3', 'm7 21 5-5 5 5'],
    pessoas: ['M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2', 'M9 7a4 4 0 1 0 0-.01', 'M22 21v-2a4 4 0 0 0-3-3.87', 'M16 3.13a4 4 0 0 1 0 7.75'],
    pasta: ['M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16', 'M4 6h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z'],
    apoio: ['M19 9V6a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v3', 'M3 16a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5a2 2 0 0 0-4 0v1.5a.5.5 0 0 1-.5.5h-9a.5.5 0 0 1-.5-.5V11a2 2 0 0 0-4 0z', 'M5 18v2', 'M19 18v2'],
    elevador: ['M5 3h14v18H5z', 'm9 9 3-3 3 3', 'm9 15 3 3 3-3'],
    escada: ['M4 19h4v-4h4v-4h4V7h4'],
    rampa: ['M3 19 21 7', 'M3 19h18'],
    entrada: ['M5 12h11', 'm12 7 5 5-5 5', 'M19 4v16'],
    gota: ['M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z'],
    obra: ['M2 6h20v8H2z', 'M17 14v7', 'M7 14v7', 'M17 3v3', 'M7 3v3', 'M10 14 2.3 6.3', 'm14 6 7.7 7.7', 'm8 6 8 8'],
    luz: ['M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5', 'M9 18h6', 'M10 22h4'],
    raio: ['M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z'],
    vento: ['M12.8 19.6A2 2 0 1 0 14 16H2', 'M17.5 8a2.5 2.5 0 1 1 2 4H2', 'M9.8 4.4A2 2 0 1 1 11 8H2'],
    brilho: ['M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z'],
    escudo: ['M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z', 'M12 8v4', 'M12 16h.01'],
    olho: ['M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0', 'M12 9a3 3 0 1 0 0 6 3 3 0 1 0 0-6'],
    lua: ['M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z'],
    bandeira: ['M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528'],
    x: ['M18 6 6 18', 'm6 6 12 12']
  };
  var ICONE_LUCIDE = { 'droplet': 'gota', 'construction': 'obra', 'lightbulb': 'luz', 'zap': 'raio', 'door-open': 'porta', 'accessibility': 'acess',
    'bath': 'bath', 'sparkles': 'brilho', 'wind': 'vento', 'shield-alert': 'escudo', 'eye': 'olho', 'moon': 'lua', 'flag': 'bandeira' };
  var ICONE_ETIQUETA = { aula: 'aula', laboratorio: 'flask', pesquisa: 'flask', atendimento: 'pessoas', administrativo: 'pasta', apoio: 'apoio' };
  var ICONE_TIPO = { sala_aula: 'aula', laboratorio: 'flask', pesquisa: 'flask', auditorio: 'aula', setor: 'pasta', servico: 'porta' };
  function svg(nome) {
    var ns = 'http://www.w3.org/2000/svg';
    var s = document.createElementNS(ns, 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('aria-hidden', 'true');
    s.setAttribute('focusable', 'false');
    s.setAttribute('class', 'm3-ic');
    (ICONES[nome] || ICONES.porta).forEach(function (d) {
      var p = document.createElementNS(ns, 'path');
      p.setAttribute('d', d);
      s.appendChild(p);
    });
    return s;
  }

  /* ---------------- cores e paletas ---------------- */
  function misturar(hex, alvo, t) {
    var a = parseInt(hex.slice(1), 16), b = parseInt(alvo.slice(1), 16);
    function c(x, y) { return Math.round(x + (y - x) * t); }
    return 'rgb(' + c(a >> 16 & 255, b >> 16 & 255) + ',' + c(a >> 8 & 255, b >> 8 & 255) + ',' + c(a & 255, b & 255) + ')';
  }
  var PALETAS = {
    moderno: { fundo: '#e4e6ee', campus: '#f1f3ec', mata: '#b3d1a4', verde: '#d2e7c6', esporte: '#c3dfb1', agua: '#b7d4ec', pedestres: '#ebe6da',
      viaBorda: '#c6c9d6', via: '#ffffff', caminho: '#9a8e76', contorno: '#a9abd0', mascara: '#e4e6ee', tinta: null, junta: 'rgba(30,30,50,0.5)' },
    pergaminho: { fundo: '#e9dcbc', campus: '#f4e8cc', mata: '#c9c08f', verde: '#dcd3a4', esporte: '#d4cb98', agua: '#a8c2bf', pedestres: '#eadcb8',
      viaBorda: '#b89c6c', via: '#f7edd4', caminho: '#7a5a32', contorno: '#8a6a3c', mascara: '#e9dcbc', tinta: '#a9875a', junta: 'rgba(80,50,20,0.55)' }
  };
  function paleta() { return PALETAS[st.estilo] || PALETAS.moderno; }
  function corCategoriaExpr(clara) {
    var p = paleta();
    var e = ['match', ['get', 'categoria']];
    st.d.categorias.forEach(function (c) {
      var cor = c.cor;
      if (p.tinta) { cor = misturar(cor, p.tinta, 0.55); }
      e.push(c.chave, clara ? misturar(cor.charAt(0) === '#' ? cor : rgbHex(cor), '#ffffff', 0.45) : cor);
    });
    e.push(p.tinta ? '#c4b08a' : '#a5a5b2');
    return e;
  }
  function rgbHex(rgb) {
    var m = /rgb\((\d+),(\d+),(\d+)\)/.exec(rgb);
    if (!m) { return '#a5a5b2'; }
    return '#' + [m[1], m[2], m[3]].map(function (x) { var h = (+x).toString(16); return h.length < 2 ? '0' + h : h; }).join('');
  }
  function corAndares() {
    var base = ['case', ['boolean', ['get', 'estimada'], false], corCategoriaExpr(true), corCategoriaExpr(false)];
    var selecionado = ['case', ['==', ['%', ['get', 'andar'], 2], 0], st.estilo === 'pergaminho' ? '#7a4e2a' : '#4f51c4',
      st.estilo === 'pergaminho' ? '#9a6a3e' : '#7577e6'];
    if (!st.sel) { return base; }
    var apagado = st.estilo === 'pergaminho' ? '#d9cba7' : '#d9dae3';
    return ['case', ['==', ['get', 'chave'], st.sel], selecionado, (st.andar !== null || st.separar) ? apagado : base];
  }

  /* ---------------- conta da altura dos andares ---------------- */
  function alvoSeparado() {
    if (!st.separar) { return false; }
    return st.sel ? ['==', ['get', 'chave'], st.sel] : ['>', ['get', 'n'], 1];
  }
  function exprBase() {
    var alvo = alvoSeparado();
    if (!alvo || st.gap === 0) { return ['get', 'base']; }
    return ['case', alvo, ['+', ['get', 'base'], ['*', ['get', 'andar'], st.gap]], ['get', 'base']];
  }
  function exprTopo() {
    var alvo = alvoSeparado();
    var base = exprBase();
    var regras = ['case'];
    if (st.sel && st.andar !== null && !st.separar) {
      // "tirar o telhado": o andar escolhido vira uma placa fina e as salas aparecem em cima dela
      regras.push(['all', ['==', ['get', 'chave'], st.sel], ['==', ['get', 'andar'], st.andar]], ['+', base, PLACA]);
    }
    if (alvo) {
      // andares separados: cada andar afina de h até PLACA enquanto sobe (a mesma conta na animação)
      var k = Math.min(1, st.gap / GAP);
      regras.push(alvo, ['+', base, ['-', ['-', ['get', 'h'], 0.18], ['*', ['-', ['-', ['get', 'h'], 0.18], PLACA], k]]]);
    }
    if (regras.length === 1) { return ['get', 'topo']; }
    regras.push(['get', 'topo']);
    return regras;
  }
  function filtroAndares() {
    var f = ['all', ['any', ['in', ['get', 'categoria'], ['literal', st.v.ativas()]], ['==', ['get', 'chave'], st.sel || '__nada__']]];
    if (st.sel && st.andar !== null && !st.separar) {
      f.push(['!', ['all', ['==', ['get', 'chave'], st.sel], ['>', ['get', 'andar'], st.andar]]]);
    }
    return f;
  }
  /* rodada 6 (desempenho, 08/12/2026): salas e nomes de sala só do prédio escolhido (o andar aberto ou os andares
     separados), nunca do campus todo; "Separar andares" sem prédio escolhido só afasta as lajes. */
  function filtroSalas() {
    if (!st.sel) { return ['==', ['get', 'predio'], '__nada__']; }
    if (st.separar) { return ['==', ['get', 'predio'], st.sel]; }
    if (st.andar !== null) { return ['all', ['==', ['get', 'predio'], st.sel], ['==', ['get', 'andar'], st.andar]]; }
    return ['==', ['get', 'predio'], '__nada__'];
  }
  function salaVisivel(p) {
    if (!st.camadas.salas || !st.camadas.predios || !st.sel || p.predio !== st.sel) { return false; }
    if (st.separar) { return tres(); }
    return st.andar !== null && p.andar === st.andar;
  }
  function baseSala(p) { return (p.andar * (st.h[p.predio] || 3)) + ((st.separar && p.predio === st.sel) ? p.andar * st.gap : 0); }

  /* salas, corredores e pontos de cada prédio: pedidos ao escolher o prédio e guardados (/api/mapa3d/predio/<chave>.json) */
  var VAZIO = { type: 'FeatureCollection', features: [] };
  var doPredio = {};
  function salasDoSel() { var x = st.sel && doPredio[st.sel]; return x && x.salas ? x.salas.features : []; }
  function porSalas() {
    var fonte = st.mapa && st.mapa.getSource('m3-salas');
    var x = st.sel && doPredio[st.sel];
    if (fonte) { fonte.setData(x && x.salas ? x.salas : VAZIO); }
  }
  function carregarPredio(chave) {
    var pr = chave && st.m3.predios[chave];
    if (!pr || doPredio[chave]) { return; }
    if (!pr.plantas.length || !st.m3.url_predio) { doPredio[chave] = { salas: VAZIO }; return; }
    doPredio[chave] = { carregando: true };
    fetch(st.m3.url_predio.replace('__chave__', encodeURIComponent(chave)), { headers: { Accept: 'application/json' } })
      .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.json(); })
      .then(function (x) {
        x.salas = x.salas || VAZIO;
        x.salas.features.forEach(function (f) { f.properties.hp = st.h[f.properties.predio] || 3; });
        doPredio[chave] = x;
        if (st.sel !== chave) { return; }
        porSalas();
        aplicarAndares();
        if (st.andar !== null) { avisarAndar(); }
      })
      .catch(function () { delete doPredio[chave]; });
  }

  /* ---------------- aplicar o estado ao mapa ---------------- */
  function temCamada(id) { return st.mapa && st.mapa.getLayer(id); }
  function vis(ids, ligado) {
    ids.forEach(function (id) { if (temCamada(id)) { st.mapa.setLayoutProperty(id, 'visibility', ligado ? 'visible' : 'none'); } });
  }
  function tres() { return st.v.modo() === '3d'; }
  function aplicarAndares(refazerRotulos) {
    if (!temCamada('m3-andares')) { return; }
    var porAndar = st.camadas.predios && st.camadas.andares && tres();
    vis(['m3-andares'], porAndar);
    vis(['predios-3d', 'sel-3d'], st.camadas.predios && !st.camadas.andares && tres());
    vis(['predios-plano', 'predios-borda', 'sel-linha'], st.camadas.predios && !tres());
    vis(['corredores-3d'], st.camadas.predios && tres());
    st.mapa.setFilter('m3-andares', filtroAndares());
    st.mapa.setPaintProperty('m3-andares', 'fill-extrusion-color', corAndares());
    st.mapa.setPaintProperty('m3-andares', 'fill-extrusion-base', exprBase());
    st.mapa.setPaintProperty('m3-andares', 'fill-extrusion-height', exprTopo());
    if (temCamada('m3-salas')) {
      vis(['m3-salas'], porAndar && st.camadas.salas);
      vis(['m3-salas-plano', 'm3-salas-linha'], st.camadas.predios && st.camadas.salas && !tres());
      ['m3-salas', 'm3-salas-plano', 'm3-salas-linha'].forEach(function (id) { st.mapa.setFilter(id, filtroSalas()); });
      var base = ['+', ['*', ['get', 'andar'], ['coalesce', ['get', 'hp'], 3]], 0.04];
      if (st.separar && st.gap) {
        base = ['case', st.sel ? ['==', ['get', 'predio'], st.sel] : true, ['+', base, ['*', ['get', 'andar'], st.gap]], base];
      }
      st.mapa.setPaintProperty('m3-salas', 'fill-extrusion-base', ['+', base, PLACA]);
      st.mapa.setPaintProperty('m3-salas', 'fill-extrusion-height', ['+', base, PLACA + 0.25, ['*', ['coalesce', ['get', 'peso'], 2], 0.3]]);
    }
    atualizarMarcas(refazerRotulos !== false);
  }

  function animarGap(destino, depois) {
    if (st.raf) { cancelAnimationFrame(st.raf); st.raf = 0; }
    var inicio = st.gap, t0 = null, dur = semMovimento ? 0 : 650;
    if (!dur) { st.gap = destino; aplicarAndares(); if (depois) { depois(); } return; }
    function passo(t) {
      if (t0 === null) { t0 = t; }
      var k = Math.min(1, (t - t0) / dur);
      var e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      st.gap = inicio + (destino - inicio) * e;
      aplicarAndares(k >= 1 || t0 === t);
      if (k < 1) { st.raf = requestAnimationFrame(passo); } else { st.raf = 0; if (depois) { depois(); } }
    }
    st.raf = requestAnimationFrame(passo);
  }

  /* ---------------- marcadores HTML (rótulos que olham para a câmera) ---------------- */
  function pxPorMetro(lat) {
    return 512 * Math.pow(2, st.mapa.getZoom()) / (40075016.686 * Math.cos(lat * Math.PI / 180));
  }
  function alturaPx(alt, lat) {
    if (!alt || !tres()) { return 0; }
    return alt * pxPorMetro(lat) * Math.sin(st.mapa.getPitch() * Math.PI / 180);
  }
  function erguer(m) {
    var dy = alturaPx(typeof m.alt === 'function' ? m.alt() : m.alt, m.lonlat[1]);
    m.marca.setOffset([0, -Math.round(dy)]);
  }
  /* rodada 6 (desempenho, 08/12/2026, "está lagando, um monte de tag de sala e lab na tela"): cada camada monta uma
     lista de candidatos; no mapa ficam só os que caem dentro da tela, no máximo MAX_MARCAS ao mesmo tempo (os nomes
     dos prédios têm outros 30, vista.js), e os nomes de sala que batem num nome mais importante saem. Banheiros e
     acessibilidade: os do prédio escolhido ou, sem ele, só do zoom ZOOM_PERTO para perto ("Banheiro perto" continua). */
  var MAX_MARCAS = 30;
  var ZOOM_PERTO = 18;
  var ORDEM = ['salas', 'banheiros', 'acess', 'ocorrencias', 'pesquisa'];
  var TETO = { salas: 24, banheiros: 10, acess: 8, ocorrencias: 12, pesquisa: 10 };
  var cand = { salas: [], banheiros: [], acess: [], pesquisa: [], ocorrencias: [] };
  var vivos = {};
  function candidato(grupo, chave, lonlat, alt, criar, extra) {
    cand[grupo].push(Object.assign({ grupo: grupo, chave: grupo + ':' + chave, lonlat: lonlat, alt: alt || 0, criar: criar, prio: 0, largura: 0 }, extra || {}));
  }
  function limparMarcas(grupo) { cand[grupo] = []; }
  function criarMarca(x) {
    var el = x.criar();
    var marca = new window.maplibregl.Marker({ element: el, anchor: x.ancora || 'center' }).setLngLat(x.lonlat).addTo(st.mapa);
    return { marca: marca, el: el, lonlat: x.lonlat, alt: x.alt, dados: x.dados || {}, chave: x.chave };
  }
  var ultimaEscolha = 0;
  function escolherMarcas() {
    ultimaEscolha = performance.now();
    if (!st.m3 || !st.mapa) { return; }
    var c = st.mapa.getCanvas(), w = c.clientWidth, h = c.clientHeight, folga = 24;
    var perto = st.mapa.getZoom() >= ZOOM_PERTO;
    var novos = {}, ocupados = [], total = 0;
    ORDEM.forEach(function (g) {
      var lista = [];
      cand[g].forEach(function (x) {
        if ((g === 'banheiros' || g === 'acess') && !(st.sel && x.predio === st.sel) && !perto) { return; }
        var p = st.mapa.project(x.lonlat);
        p.y -= alturaPx(typeof x.alt === 'function' ? x.alt() : x.alt, x.lonlat[1]);
        if (p.x < -folga || p.y < -folga || p.x > w + folga || p.y > h + folga) { return; }
        lista.push({ x: x, p: p, d: (p.x - w / 2) * (p.x - w / 2) + (p.y - h / 2) * (p.y - h / 2) });
      });
      // mais importante primeiro (peso da sala, prédio escolhido), depois o mais perto do meio da tela
      lista.sort(function (a, b) { return (b.x.prio - a.x.prio) || (a.d - b.d); });
      var n = 0;
      lista.forEach(function (o) {
        if (total >= MAX_MARCAS || n >= TETO[g]) { return; }
        if (o.x.largura) {
          var r = [o.p.x - o.x.largura / 2, o.p.y - 13, o.p.x + o.x.largura / 2, o.p.y + 13];
          if (ocupados.some(function (q) { return !(r[2] < q[0] || r[0] > q[2] || r[3] < q[1] || r[1] > q[3]); })) { return; }
          ocupados.push(r);
        }
        novos[o.x.chave] = o.x;
        n += 1;
        total += 1;
      });
    });
    Object.keys(vivos).forEach(function (k) { if (!novos[k]) { vivos[k].marca.remove(); delete vivos[k]; } });
    Object.keys(st.marcas).forEach(function (g) { st.marcas[g] = []; });
    Object.keys(novos).forEach(function (k) {
      var x = novos[k];
      var m = vivos[k] || (vivos[k] = criarMarca(x));
      m.alt = x.alt;
      st.marcas[x.grupo].push(m);
      erguer(m);
    });
    pedirSeparar();
  }
  /* 08/12/2026: marcadores das camadas que caem um em cima do outro (ocorrências no mesmo lugar, banheiro e rampa juntos)
     ficam escondidos até aproximar; o primeiro de cada lugar fica (ocorrências, banheiros, acessibilidade, pesquisa,
     nesta ordem). Alvos de toque inteiros, sem nada por cima (WCAG 2.5.8; o axe apontava "target-size"). */
  var separarDepois = 0;
  function separarMarcas() {
    separarDepois = 0;
    var ocupados = [];
    // os nomes dos prédios ficam por cima dos ícones (mapa3d.css): ícone embaixo de um nome visível também sai
    st.v.caixa.querySelectorAll('.vista-rotulo:not(.is-oculto)').forEach(function (l) {
      var c = l.getBoundingClientRect();
      if (c.width && c.height) { ocupados.push([c.left, c.top, c.right, c.bottom]); }
    });
    ['ocorrencias', 'banheiros', 'acess', 'pesquisa'].forEach(function (g) {
      (st.marcas[g] || []).forEach(function (m) {
        m.el.classList.remove('m3-sobreposta');
        var c = m.el.getBoundingClientRect();
        if (!c.width || !c.height) { return; }
        var r = [c.left - 2, c.top - 2, c.right + 2, c.bottom + 2];
        if (ocupados.some(function (o) { return !(r[2] < o[0] || r[0] > o[2] || r[3] < o[1] || r[1] > o[3]); })) { m.el.classList.add('m3-sobreposta'); return; }
        ocupados.push(r);
        // embaixo de um controle do mapa, da barra de abas, do nome de uma sala ou fora da tela: também sai
        var dx = Math.min(4, c.width / 4), dy = Math.min(4, c.height / 4);
        var coberto = [[c.left + dx, c.top + dy], [c.right - dx, c.top + dy], [c.left + dx, c.bottom - dy], [c.right - dx, c.bottom - dy]].some(function (p) {
          var e = document.elementFromPoint(p[0], p[1]);
          return !e || (e !== m.el && !m.el.contains(e));
        });
        if (coberto) { m.el.classList.add('m3-sobreposta'); }
      });
    });
  }
  function pedirSeparar() { if (!separarDepois) { separarDepois = requestAnimationFrame(separarMarcas); } }
  function atualizarMarcas(refazer) {
    if (!st.m3) { return; }
    if (refazer) { montarRotulosSalas(true); montarBanheiros(true); montarAcessibilidade(true); escolherMarcas(); }
    Object.keys(st.marcas).forEach(function (g) { st.marcas[g].forEach(erguer); });
    pedirSeparar();
    raiz.classList.toggle('m3-longe', st.mapa.getZoom() < 16.2);
  }
  function botao(classe, rotulo, icone, texto) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = classe;
    b.setAttribute('aria-label', rotulo);
    b.title = rotulo;
    if (icone) { b.appendChild(svg(icone)); }
    if (texto) { var s = document.createElement('span'); s.textContent = texto; b.appendChild(s); }
    return b;
  }
  function montarRotulosSalas(adiar) {
    limparMarcas('salas');
    if (st.camadas.nomes) {
      salasDoSel().forEach(function (f) {
        var p = f.properties;
        if (!salaVisivel(p)) { return; }
        var etq = (p.etiquetas || '').split(',')[0];
        var icone = ICONE_ETIQUETA[etq] || ICONE_TIPO[p.tipo] || 'porta';
        var altura = function () { return baseSala(p) + PLACA + 1.2; };
        var nome = p.restrita ? 'Restrito' : (p.rotulo || 'Sala sem nome');
        candidato('salas', p.predio + ':' + p.andar + ':' + p.id, p.centro, altura, function () {
          if (p.restrita) {
            var r = document.createElement('span');
            r.className = 'm3-sala m3-sala-restrita';
            r.textContent = 'Restrito';
            return r;
          }
          var b = botao('m3-sala m3-peso-' + (p.peso || 2) + (etq ? ' m3-etq-' + etq : ''), nome + (p.sala ? ', abrir o cartão da sala' : ''), icone, nome);
          if (p.sala) {
            b.addEventListener('click', function (ev) { ev.stopPropagation(); abrirSala(p.sala, p.centro); });
          } else if (destinoSugerido(p)) {
            b.setAttribute('aria-label', nome + ', abrir "Ir até aqui"');
            b.addEventListener('click', function (ev) { ev.stopPropagation(); abrirSalaSugerida(p); });
          } else {
            b.disabled = true;
          }
          return b;
        }, { dados: p, prio: p.restrita ? 0 : (p.peso || 2), largura: Math.min(190, 34 + nome.length * 6.4) });
      });
    }
    if (!adiar) { escolherMarcas(); }
  }
  function doAndarVisivel(predio, andar) {
    // com um andar aberto, o prédio escolhido mostra só os marcadores daquele andar
    return !(st.sel && predio === st.sel && st.andar !== null && !st.separar && andar !== st.andar);
  }
  function montarBanheiros(adiar) {
    limparMarcas('banheiros');
    if (st.camadas.banheiros) {
      (st.m3.banheiros || []).forEach(function (x, i) {
        if (!doAndarVisivel(x.local, x.andar)) { return; }
        candidato('banheiros', (x.origem || '') + ':' + (x.id || i) + ':' + x.local + ':' + x.andar, x.lonlat, x.andar * (st.h[x.local] || 3) + 1.5, function () {
          var rot = x.nome + ', ' + nomeAndar(x.andar) + ', ' + x.predio + (x.tipos.length ? ' (' + x.tipos.map(function (t) { return st.m3.tipos_banheiro[t]; }).join(', ') + ')' : '');
          var b = botao('m3-marca m3-banheiro' + (x.acessivel ? ' is-acessivel' : ''), rot, 'bath');
          if (x.acessivel) { b.appendChild(svg('acess')); }
          b.addEventListener('click', function (ev) { ev.stopPropagation(); mostrarBanheiro(x); });
          return b;
        }, { dados: x, predio: x.local, prio: x.local === st.sel ? 1 : 0 });
      });
    }
    if (!adiar) { escolherMarcas(); }
  }
  function montarAcessibilidade(adiar) {
    limparMarcas('acess');
    var nomes = { rampa: 'Rampa', elevador: 'Elevador', entrada: 'Entrada acessível', escada: 'Escada' };
    if (st.camadas.acessibilidade) {
      st.m3.pontos.features.forEach(function (f, i) {
        var p = f.properties;
        if (!(p.tipo === 'rampa' || p.tipo === 'elevador' || (p.tipo === 'entrada' && p.acessivel))) { return; }
        if (!doAndarVisivel(p.predio, p.andar)) { return; }
        candidato('acess', p.predio + ':' + p.andar + ':' + p.tipo + ':' + i, f.geometry.coordinates, p.andar * (st.h[p.predio] || 3) + 1.2, function () {
          var b = botao('m3-marca m3-acess', (nomes[p.tipo] || p.tipo) + ', ' + nomeAndar(p.andar), p.tipo === 'entrada' ? 'acess' : p.tipo);
          b.addEventListener('click', function (ev) { ev.stopPropagation(); st.v.selecionar(p.predio, true); });
          return b;
        }, { dados: p, predio: p.predio, prio: p.predio === st.sel ? 1 : 0 });
      });
    }
    if (!adiar) { escolherMarcas(); }
  }
  function montarPesquisa() {
    limparMarcas('pesquisa');
    if (st.camadas.pesquisa) {
      Object.keys(st.m3.pesquisa || {}).forEach(function (chave) {
        var pr = st.m3.predios[chave];
        if (!pr) { return; }
        var n = st.m3.pesquisa[chave];
        candidato('pesquisa', chave, pr.centro, pr.andares * 3 + 3, function () {
          var b = botao('m3-marca m3-pesquisa', n + (n === 1 ? ' laboratório ou sala de pesquisa' : ' laboratórios e salas de pesquisa') + ' em ' + pr.nome, 'flask', String(n));
          b.addEventListener('click', function (ev) { ev.stopPropagation(); st.v.selecionar(chave, true); });
          return b;
        }, { dados: { chave: chave } });
      });
    }
    escolherMarcas();
  }
  function nomeAndar(a) { return a === 0 ? 'térreo' : (a < 0 ? 'subsolo' : a + 'º andar'); }

  /* ---------------- ocorrências (camada pública) ---------------- */
  function carregarOcorrencias() {
    var url = raiz.getAttribute('data-ocorrencias');
    if (!url) { return; }
    fetch(url, { headers: { Accept: 'application/json' } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (o) {
      if (!o) { return; }
      st.ocorr = o;
      var fonte = st.mapa.getSource('m3-oc-areas');
      if (fonte) { fonte.setData(o.areas); }
      montarOcorrencias();
    }).catch(function () { /* a camada fica vazia */ });
  }
  function montarOcorrencias() {
    limparMarcas('ocorrencias');
    vis(['m3-oc-areas', 'm3-oc-areas-borda'], st.camadas.ocorrencias);
    if (st.camadas.ocorrencias && st.ocorr) {
      st.ocorr.pontos.features.forEach(function (f, i) {
        var p = f.properties;
        candidato('ocorrencias', 'p' + i + ':' + (p.url || p.nome), f.geometry.coordinates, 0, function () {
          var b = botao('m3-marca m3-ocorrencia grp-' + p.grupo, p.nome + ', ' + p.lugar + ', ' + p.idade + (p.confirmacoes ? ', ' + p.confirmacoes + ' também viram' : ''),
            ICONE_LUCIDE[p.icone] || 'bandeira', p.confirmacoes ? '+' + p.confirmacoes : '');
          b.addEventListener('click', function (ev) { ev.stopPropagation(); mostrarOcorrencia(p, f.geometry.coordinates); });
          return b;
        }, { dados: p, ancora: 'bottom' });
      });
      st.ocorr.areas.features.forEach(function (f, i) {
        var p = f.properties;
        candidato('ocorrencias', 'a' + i + ':' + p.nome, p.centro, 0, function () {
          var b = botao('m3-marca m3-ocorrencia grp-seguranca', 'Área aproximada: ' + p.nome + (p.n > 1 ? ', ' + p.n + ' relatos' : ''), ICONE_LUCIDE[p.icone] || 'escudo',
            p.n > 1 ? String(p.n) : '');
          b.addEventListener('click', function (ev) { ev.stopPropagation(); mostrarArea(p); });
          return b;
        }, { dados: p });
      });
    }
    escolherMarcas();
  }

  /* ---------------- painel (folha no celular) ---------------- */
  function painel() { return st.v.painel; }
  function abrirFolha(html) {
    var pn = painel();
    if (!pn) { return; }
    pn.innerHTML = '';
    pn.appendChild(html);
    pn.classList.add('painel-aberto');
    var t = pn.querySelector('[data-painel-titulo]');
    if (t) { t.focus({ preventScroll: true }); }
  }
  function topo(eyebrow, titulo) {
    var f = document.createDocumentFragment();
    var cab = document.createElement('div');
    cab.className = 'vista-painel-topo';
    var dv = document.createElement('div');
    var e = document.createElement('span');
    e.className = 'vista-eyebrow';
    e.textContent = eyebrow;
    var h = document.createElement('h2');
    h.tabIndex = -1;
    h.setAttribute('data-painel-titulo', '');
    h.textContent = titulo;
    dv.appendChild(e);
    dv.appendChild(h);
    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'vista-fechar';
    x.setAttribute('data-painel-fechar', '');
    x.setAttribute('aria-label', 'Fechar o painel');
    x.appendChild(svg('x'));
    cab.appendChild(dv);
    cab.appendChild(x);
    f.appendChild(cab);
    return f;
  }
  function paragrafo(texto, classe) {
    var p = document.createElement('p');
    p.className = classe || 'small';
    p.textContent = texto;
    return p;
  }
  function link(href, texto, classe) {
    var a = document.createElement('a');
    a.href = href;
    a.className = classe || 'btn btn-secondary btn-sm';
    a.textContent = texto;
    return a;
  }
  // rodada 5 (agente Salas): sala da planta sugerida, sem cadastro ("Sala 12", "Laboratório 2"), abre um cartão curto
  // com "Ir até aqui" (o passo a passo do /ir). Rodada 6: o campo "destino" vem da tabela comum interior.USOS
  // (depósito, banheiro, escada e elevador não são destino daqui); sem ele, a regra antiga.
  function destinoSugerido(p) {
    if (p.sala || p.restrita || !p.rotulo) return false;
    if (p.destino === true || p.destino === false) return p.destino;
    return ['banheiro', 'circulacao', 'deposito'].indexOf(p.uso) < 0;
  }
  function urlIr(p) {
    var base = (raiz.getAttribute('data-sala') || '/vista/sala').replace(/\/vista\/sala$/, '');
    return base + '/ir/' + (p.sala ? 'sala:' + encodeURIComponent(p.sala) : 'planta:' + encodeURIComponent(p.predio) + ':' + p.andar + ':' + encodeURIComponent(p.id));
  }
  function abrirSalaSugerida(p) {
    if (p.centro) { voar({ center: p.centro, zoom: Math.max(st.mapa.getZoom(), 18.6) }); }
    var predio = (st.m3.predios && st.m3.predios[p.predio]) || {};
    var f = topo((p.andar === 0 ? 'Térreo' : p.andar + 'º andar') + (predio.nome ? ' · ' + predio.nome : ''), p.rotulo);
    f.appendChild(paragrafo('Planta sugerida: a equipe confere no levantamento.', 'small muted'));
    var acoes = document.createElement('div');
    acoes.className = 'vista-acoes';
    acoes.appendChild(link(urlIr(p), 'Ir até aqui', 'btn btn-primary btn-sm'));
    f.appendChild(acoes);
    abrirFolha(f);
  }
  function abrirSala(chave, centro) {
    if (centro) { voar({ center: centro, zoom: Math.max(st.mapa.getZoom(), 18.6) }); }
    var pn = painel();
    if (!pn) { return; }
    pn.setAttribute('aria-busy', 'true');
    fetch(raiz.getAttribute('data-sala') + '?chave=' + encodeURIComponent(chave), { headers: { Accept: 'text/html' } })
      .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.text(); })
      .then(function (html) {
        pn.removeAttribute('aria-busy');
        pn.innerHTML = html;
        pn.classList.add('painel-aberto');
        var t = pn.querySelector('[data-painel-titulo]');
        if (t) { t.focus({ preventScroll: true }); }
        st.v.marcarHash('sala=' + chave);
      })
      .catch(function () { pn.removeAttribute('aria-busy'); abrirFolha(paragrafo('Não deu para abrir a sala agora.', 'notice notice-warn')); });
  }
  function mostrarBanheiro(x) {
    voar({ center: x.lonlat, zoom: Math.max(st.mapa.getZoom(), 18.4) });
    var f = topo('Banheiro · ' + nomeAndar(x.andar), x.nome);
    var fatos = document.createElement('div');
    fatos.className = 'vista-fatos';
    (x.tipos.length ? x.tipos : ['sem_tipo']).forEach(function (t) {
      var s = document.createElement('span');
      s.className = 'vista-fato';
      s.textContent = st.m3.tipos_banheiro[t] || 'Tipo não informado';
      fatos.appendChild(s);
    });
    f.appendChild(fatos);
    f.appendChild(paragrafo(x.predio + '. Fonte: ' + (x.fonte || 'cadastro da equipe') + (x.ponto_exato ? '.' : ' (ponto no centro do prédio).')));
    var acoes = document.createElement('div');
    acoes.className = 'vista-acoes';
    acoes.appendChild(link('/rota?para=local:' + encodeURIComponent(x.local), 'Como chegar', 'btn btn-primary btn-sm'));
    acoes.appendChild(link(raiz.getAttribute('data-nova') + '?categoria=banheiro&local=' + encodeURIComponent(x.local) + '&andar=' + x.andar, 'Reportar problema'));
    f.appendChild(acoes);
    abrirFolha(f);
  }
  function mostrarOcorrencia(p, lonlat) {
    voar({ center: lonlat, zoom: Math.max(st.mapa.getZoom(), 18) });
    var f = topo('Ocorrência · ' + p.situacao, p.nome);
    f.appendChild(paragrafo(p.lugar + ' · ' + p.idade + (p.confirmacoes ? ' · ' + p.confirmacoes + ' pessoa(s) também viram' : '')));
    var acoes = document.createElement('div');
    acoes.className = 'vista-acoes';
    acoes.appendChild(link(p.url, 'Ver e confirmar', 'btn btn-primary btn-sm'));
    f.appendChild(acoes);
    abrirFolha(f);
  }
  function mostrarArea(p) {
    voar({ center: p.centro, zoom: Math.max(st.mapa.getZoom(), 17.2) });
    var f = topo('Segurança · área aproximada', p.nome);
    f.appendChild(paragrafo((p.n > 1 ? p.n + ' relatos' : 'Um relato') + ' nesta área, há ' + (p.idade || 'algumas horas') + '. O ponto exato fica só com a equipe.'));
    f.appendChild(paragrafo('Em perigo agora? Ligue 190 (Polícia Militar). O mapa não chama ninguém.', 'notice notice-warn'));
    abrirFolha(f);
  }

  /* ---------------- pilha de andares ---------------- */
  var pilha = document.querySelector('[data-m3-pilha]');
  var pilhaNome = document.querySelector('[data-m3-pilha-nome]');
  var botaoSeparar = document.querySelector('[data-m3-separar]');
  function montarPilha() {
    if (!pilha) { return; }
    pilha.innerHTML = '';
    var pr = st.sel ? st.m3.predios[st.sel] : null;
    if (!pr) {
      pilhaNome.textContent = 'Andares';
      var dica = document.createElement('p');
      dica.className = 'm3-pilha-dica';
      dica.textContent = 'Toque num prédio';
      pilha.appendChild(dica);
      return;
    }
    pilhaNome.textContent = pr.codigo ? 'Bloco ' + pr.codigo : 'Andares';
    var todos = document.createElement('button');
    todos.type = 'button';
    todos.className = 'm3-andar';
    todos.setAttribute('aria-pressed', st.andar === null ? 'true' : 'false');
    todos.textContent = 'Prédio inteiro';
    todos.addEventListener('click', function () { focarAndar(null); });
    pilha.appendChild(todos);
    for (var k = pr.andares - 1; k >= 0; k--) {
      (function (k) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'm3-andar' + (pr.plantas.indexOf(k) >= 0 ? ' com-planta' : '');
        b.setAttribute('aria-pressed', st.andar === k ? 'true' : 'false');
        b.setAttribute('data-m3-andar-botao', String(k));
        var t = document.createElement('span');
        t.textContent = k === 0 ? 'Térreo' : k + 'º andar';
        var s = document.createElement('span');
        s.className = 'm3-andar-estado';
        s.textContent = pr.plantas.indexOf(k) >= 0 ? 'planta' : 'sem planta';
        b.appendChild(t);
        b.appendChild(s);
        b.title = pr.plantas.indexOf(k) >= 0 ? 'Planta publicada' : 'Planta não levantada';
        b.addEventListener('click', function () { focarAndar(k); });
        pilha.appendChild(b);
      })(k);
    }
    if (pr.estimado) {
      var est = document.createElement('p');
      est.className = 'm3-pilha-dica';
      est.textContent = 'Andares estimados';
      pilha.appendChild(est);
    }
  }
  function enquadrarSel(pitch, zoomMin) {
    var pr = st.sel ? st.m3.predios[st.sel] : null;
    if (!pr) { return; }
    voar({ center: pr.centro, zoom: Math.max(st.mapa.getZoom(), zoomMin || 17.9), pitch: tres() ? pitch : 0 });
  }
  function focarAndar(k) {
    if (!st.sel) { return; }
    var tinhaFoco = pilha && pilha.contains(document.activeElement);
    if (!tres()) { var b3 = document.querySelector('button[data-modo="3d"]'); if (b3) { b3.click(); } }
    st.andar = k;
    montarPilha();
    if (tinhaFoco) {
      var novo = pilha.querySelector('[aria-pressed="true"]');
      if (novo) { novo.focus({ preventScroll: true }); }
    }
    raiz.classList.toggle('m3-andar-aberto', k !== null || st.separar);
    aplicarAndares();
    enquadrarSel(k === null ? 52 : 48, k === null ? 17.6 : 18.3);
    avisarAndar();
  }
  function avisarAndar() {
    var pr = st.sel ? st.m3.predios[st.sel] : null;
    var vivo = document.querySelector('[data-m3-vivo]');
    if (!vivo || !pr) { return; }
    if (st.andar === null) { vivo.textContent = 'Prédio inteiro: ' + pr.nome; return; }
    var salas = salasDoSel().filter(function (f) { return f.properties.andar === st.andar; }).length;
    vivo.textContent = (st.andar === 0 ? 'Térreo' : st.andar + 'º andar') + ': ' + (pr.plantas.indexOf(st.andar) >= 0 ? salas + ' espaço(s) na planta' : 'planta não levantada');
  }
  function alternarSeparar() {
    st.separar = !st.separar;
    if (botaoSeparar) { botaoSeparar.setAttribute('aria-pressed', st.separar ? 'true' : 'false'); }
    if (st.separar && !tres()) { var b = document.querySelector('button[data-modo="3d"]'); if (b) { b.click(); } }
    st.andar = null;                 // separados, todos os andares aparecem com as salas
    montarPilha();
    raiz.classList.toggle('m3-andar-aberto', st.separar);
    animarGap(st.separar ? GAP : 0);
    if (st.separar) { enquadrarSel(62, 18.4); }
    var vivo = document.querySelector('[data-m3-vivo]');
    if (vivo) {
      vivo.textContent = !st.separar ? 'Andares juntos.' : (st.sel ? 'Andares separados: cada andar com as suas salas.' : 'Andares separados. Escolha um prédio para ver as salas.');
    }
  }

  /* ---------------- camadas e paleta ---------------- */
  var GRUPOS = {
    estacionamentos: ['estac'], servicos: ['pontos'], verde: ['mata', 'verde', 'esporte', 'agua', 'arvores', 'fileiras'],
    rotas: ['vias-borda', 'vias', 'caminhos', 'pedestres'], aerea: ['m3-aerea', 'm3-aerea-credito']
  };
  function aplicarCamada(k) {
    var lig = !!st.camadas[k];
    if (k === 'verde') {
      vis(['esporte', 'agua'], lig);
      vis(['mata', 'verde'], lig && !st.camadas.aerea);
      vis(['arvores', 'fileiras'], lig && !st.leve);
    } else if (GRUPOS[k]) {
      vis(GRUPOS[k], lig);
    }
    if (k === 'estacionamentos') { st.v.caixa.classList.toggle('vista-sem-estac', !lig); }
    if (k === 'nomes') { st.v.caixa.classList.toggle('vista-sem-rotulos', !lig); st.v.arrumarRotulos(); montarRotulosSalas(); }
    if (k === 'predios' || k === 'andares' || k === 'salas') { aplicarAndares(); }
    if (k === 'banheiros') { montarBanheiros(); }
    if (k === 'acessibilidade') { montarAcessibilidade(); }
    if (k === 'pesquisa') { montarPesquisa(); }
    if (k === 'ocorrencias') { montarOcorrencias(); }
    if (k === 'aerea') {
      raiz.classList.toggle('m3-com-aerea', lig);
      vis(['mata', 'verde'], st.camadas.verde && !lig);
      marcarFundo();
    }
    document.querySelectorAll('[data-m3-camada="' + k + '"]').forEach(function (b) { b.setAttribute('aria-pressed', lig ? 'true' : 'false'); });
  }
  // troca do fundo (rodada 5): satélite vale mais que o pergaminho, se os dois ficaram gravados de antes
  function marcarFundo() {
    var op = st.camadas.aerea ? 'satelite' : (st.estilo === 'pergaminho' ? 'pergaminho' : 'mapa');
    document.querySelectorAll('[data-m3-fundo-op]').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-m3-fundo-op') === op ? 'true' : 'false');
    });
  }
  function aplicarPaleta() {
    var p = paleta();
    var m = st.mapa;
    function cor(id, prop, valor) { if (temCamada(id)) { m.setPaintProperty(id, prop, valor); } }
    cor('fundo', 'background-color', p.fundo);
    cor('campus', 'fill-color', p.campus);
    cor('mata', 'fill-color', p.mata);
    cor('verde', 'fill-color', p.verde);
    cor('esporte', 'fill-color', p.esporte);
    cor('agua', 'fill-color', p.agua);
    cor('pedestres', 'fill-color', p.pedestres);
    cor('vias-borda', 'line-color', p.viaBorda);
    cor('vias', 'line-color', p.via);
    cor('caminhos', 'line-color', p.caminho);
    cor('contorno', 'line-color', p.contorno);
    cor('mascara', 'fill-color', p.mascara);
    cor('predios-3d', 'fill-extrusion-color', ['case', ['boolean', ['get', 'estimada'], false], corCategoriaExpr(true), corCategoriaExpr(false)]);
    cor('predios-plano', 'fill-color', ['case', ['boolean', ['get', 'estimada'], false], corCategoriaExpr(true), corCategoriaExpr(false)]);
    cor('corredores-3d', 'fill-extrusion-color', st.estilo === 'pergaminho' ? '#cdb98f' : '#c3c5f1');
    cor('corredores-plano', 'fill-color', st.estilo === 'pergaminho' ? '#d8c7a0' : '#c9caf2');
    cor('m3-aerea', 'raster-saturation', st.estilo === 'pergaminho' ? -0.55 : 0);
    cor('m3-aerea', 'raster-contrast', st.estilo === 'pergaminho' ? -0.1 : 0.05);
    raiz.classList.toggle('m3-pergaminho', st.estilo === 'pergaminho');
    st.v.caixa.classList.toggle('m3-pergaminho', st.estilo === 'pergaminho');
    var b = document.querySelector('[data-m3-estilo]');
    if (b) {
      b.setAttribute('aria-pressed', st.estilo === 'pergaminho' ? 'true' : 'false');
      b.querySelector('span').textContent = st.estilo === 'pergaminho' ? 'Moderno' : 'Pergaminho';
      b.setAttribute('aria-label', st.estilo === 'pergaminho' ? 'Trocar para o estilo moderno' : 'Trocar para o estilo pergaminho');
    }
    aplicarAndares();
    desenharMini();
    marcarFundo();
  }

  /* ---------------- mini mapa (com o norte) ---------------- */
  var mini = document.querySelector('[data-m3-mini]');
  var miniSvg = null, miniVista = null, miniNorte = null, miniConta = null;
  function montarMini() {
    if (!mini) { return; }
    var ns = 'http://www.w3.org/2000/svg';
    var L = st.d.limites;
    var lat0 = (L[0][1] + L[1][1]) / 2;
    var kx = Math.cos(lat0 * Math.PI / 180);
    var larg = (L[1][0] - L[0][0]) * kx, alt = (L[1][1] - L[0][1]);
    var W = 132, H = Math.round(W * alt / larg);
    if (H > 150) { H = 150; W = Math.round(H * larg / alt); }
    miniConta = function (c) { return [((c[0] - L[0][0]) * kx / larg) * W, ((L[1][1] - c[1]) / alt) * H]; };
    miniSvg = document.createElementNS(ns, 'svg');
    miniSvg.setAttribute('viewBox', '-6 -6 ' + (W + 12) + ' ' + (H + 12));
    miniSvg.setAttribute('class', 'm3-mini-svg');
    function caminho(polis, classe) {
      var d = '';
      polis.forEach(function (p) { p.forEach(function (anel) { anel.forEach(function (c, i) { var q = miniConta(c); d += (i ? 'L' : 'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1); }); d += 'Z'; }); });
      var el = document.createElementNS(ns, 'path');
      el.setAttribute('d', d);
      el.setAttribute('class', classe);
      miniSvg.appendChild(el);
    }
    var campus = [];
    st.d.camadas.campus.features.forEach(function (f) { campus = campus.concat(f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates); });
    caminho(campus, 'm3-mini-campus');
    var predios = [];
    st.d.camadas.predios.features.forEach(function (f) { predios = predios.concat(f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates); });
    caminho(predios, 'm3-mini-predios');
    miniVista = document.createElementNS(ns, 'path');
    miniVista.setAttribute('class', 'm3-mini-vista');
    miniSvg.appendChild(miniVista);
    miniNorte = document.createElementNS(ns, 'g');
    miniNorte.setAttribute('class', 'm3-mini-norte');
    var seta = document.createElementNS(ns, 'path');
    seta.setAttribute('d', 'M0 -9 L4 4 L0 1.5 L-4 4 Z');
    var n = document.createElementNS(ns, 'text');
    n.setAttribute('x', '0');
    n.setAttribute('y', '-11');
    n.setAttribute('text-anchor', 'middle');
    n.textContent = 'N';
    miniNorte.appendChild(seta);
    miniNorte.appendChild(n);
    miniSvg.appendChild(miniNorte);
    mini.appendChild(miniSvg);
    mini.addEventListener('click', function (ev) {
      var r = miniSvg.getBoundingClientRect();
      var vb = miniSvg.viewBox.baseVal;
      var x = (ev.clientX - r.left) / r.width * vb.width + vb.x, y = (ev.clientY - r.top) / r.height * vb.height + vb.y;
      var lon = L[0][0] + (x / W) * larg / kx, lat = L[1][1] - (y / H) * alt;
      voar({ center: [lon, lat] });
    });
    mini.setAttribute('data-larg', String(W));
    desenharMini();
  }
  var miniPendente = false;
  function desenharMini() {
    if (!miniSvg || miniPendente) { return; }
    miniPendente = true;
    requestAnimationFrame(function () {
      miniPendente = false;
      var c = st.mapa.getCanvas();
      var w = c.clientWidth, h = c.clientHeight;
      var cantos = [[0, 0], [w, 0], [w, h], [0, h]].map(function (p) { var ll = st.mapa.unproject(p); return miniConta([ll.lng, ll.lat]); });
      miniVista.setAttribute('d', 'M' + cantos.map(function (q) { return q[0].toFixed(1) + ' ' + q[1].toFixed(1); }).join('L') + 'Z');
      var W = +mini.getAttribute('data-larg');
      miniNorte.setAttribute('transform', 'translate(' + (W - 4) + ' 12) rotate(' + (-st.mapa.getBearing()).toFixed(1) + ')');
    });
  }

  /* ---------------- câmera ---------------- */
  function voar(alvo) {
    alvo.duration = semMovimento ? 0 : (alvo.duration || 1200);
    alvo.essential = false;
    if (semMovimento) { st.mapa.jumpTo(alvo); } else { st.mapa.flyTo(Object.assign({ curve: 1.3, speed: 1.1 }, alvo)); }
  }

  /* ---------------- desempenho: modo leve ---------------- */
  var amostra = { t0: 0, quadros: 0, rodando: false };
  function medir(t) {
    if (!amostra.rodando) { return; }
    amostra.quadros += 1;
    requestAnimationFrame(medir);
    void t;
  }
  function inicioMovimento() {
    if (st.leve || st.leveForcado === 'nao') { return; }
    amostra = { t0: performance.now(), quadros: 0, rodando: true };
    requestAnimationFrame(medir);
  }
  function fimMovimento() {
    if (!amostra.rodando) { return; }
    amostra.rodando = false;
    var seg = (performance.now() - amostra.t0) / 1000;
    if (seg < 1.2) { return; }
    var fps = amostra.quadros / seg;
    raiz.setAttribute('data-m3-fps', String(Math.round(fps)));
    if (fps < 24) { ligarLeve(true); }
  }
  function ligarLeve(ligar) {
    st.leve = ligar;
    var aviso = document.querySelector('[data-m3-leve]');
    if (aviso) { aviso.hidden = !ligar; }
    raiz.classList.toggle('m3-modo-leve', ligar);
    vis(['arvores', 'fileiras'], !ligar && st.camadas.verde);
    try { st.mapa.setPixelRatio(ligar ? 1 : Math.min(window.devicePixelRatio || 1, 2)); } catch (e) { /* versão antiga */ }
  }

  /* ---------------- imagem da maquete (PNG) ---------------- */
  function exportar() {
    var m = st.mapa;
    var antes = (window.devicePixelRatio || 1);
    var botaoExp = document.querySelector('[data-m3-exportar]');
    if (botaoExp) { botaoExp.setAttribute('aria-busy', 'true'); }
    try { m.setPixelRatio(Math.min(3, Math.max(2, antes * 2))); } catch (e) { /* segue com a resolução da tela */ }
    m.once('idle', function () {
      m.once('render', function () {
        var c = m.getCanvas();
        var saida = document.createElement('canvas');
        saida.width = c.width;
        saida.height = c.height + Math.round(c.height * 0.09);
        var g = saida.getContext('2d');
        g.fillStyle = st.estilo === 'pergaminho' ? '#efe2c2' : '#f4f5fa';
        g.fillRect(0, 0, saida.width, saida.height);
        g.drawImage(c, 0, 0);
        var faixa = saida.height - c.height;
        g.fillStyle = st.estilo === 'pergaminho' ? '#5b3d1e' : '#26284f';
        g.font = '600 ' + Math.round(faixa * 0.34) + 'px Georgia, "Times New Roman", serif';
        g.textBaseline = 'middle';
        g.fillText('Campus Rio Branco da UFAC · Mapa do Campus (LASI)', Math.round(faixa * 0.4), c.height + faixa * 0.38);
        g.font = Math.round(faixa * 0.2) + 'px system-ui, sans-serif';
        var fonte = '© colaboradores do OpenStreetMap (ODbL)' + (st.camadas.aerea ? ' · ' + st.m3.aerea.atribuicao : '') + ' · gerado em ' +
          new Date().toLocaleDateString('pt-BR');
        g.fillText(fonte, Math.round(faixa * 0.4), c.height + faixa * 0.75);
        saida.toBlob(function (blob) {
          try { m.setPixelRatio(Math.min(antes, 2)); } catch (e) { /* ok */ }
          if (botaoExp) { botaoExp.removeAttribute('aria-busy'); }
          if (!blob) { return; }
          var a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = 'maquete-campus-ufac-' + new Date().toISOString().slice(0, 10) + '.png';
          document.body.appendChild(a);
          a.click();
          setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
          raiz.setAttribute('data-m3-exportado', String(blob.size));
        }, 'image/png');
      });
      m.triggerRepaint();
    });
    m.triggerRepaint();
  }

  /* ---------------- banheiro mais perto ---------------- */
  function banheiroPerto() {
    var url = raiz.getAttribute('data-perto');
    var salaAberta = painel() && painel().querySelector('[data-sala-chave]');
    function pedir(q) {
      fetch(url + '?' + q, { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }).then(function (j) {
        var f = topo('Banheiro mais perto', j.resultados.length ? j.resultados[0].nome : 'Nenhum banheiro cadastrado perto');
        var ul = document.createElement('ul');
        ul.className = 'vista-linhas';
        j.resultados.forEach(function (x) {
          var li = document.createElement('li');
          var b = document.createElement('button');
          b.type = 'button';
          b.className = 'm3-link';
          b.textContent = x.nome + ' · ' + x.descricao + (x.acessivel ? ' · acessível' : '');
          b.addEventListener('click', function () { voar({ center: x.lonlat, zoom: 18.6 }); });
          li.appendChild(b);
          ul.appendChild(li);
        });
        f.appendChild(ul);
        f.appendChild(paragrafo(j.aviso || j.erro || ''));
        if (!j.resultados.length) { f.appendChild(link('/banheiros', 'Ver a lista de banheiros')); }
        abrirFolha(f);
      }).catch(function () { abrirFolha(paragrafo('Não deu para procurar agora.', 'notice notice-warn')); });
    }
    if (salaAberta) { pedir('sala=' + encodeURIComponent(salaAberta.getAttribute('data-sala-chave'))); return; }
    var c = st.mapa.getCenter();
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(function (pos) {
        pedir('lon=' + pos.coords.longitude.toFixed(6) + '&lat=' + pos.coords.latitude.toFixed(6));
      }, function () { pedir('lon=' + c.lng.toFixed(6) + '&lat=' + c.lat.toFixed(6)); }, { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 });
    } else {
      pedir('lon=' + c.lng.toFixed(6) + '&lat=' + c.lat.toFixed(6));
    }
  }

  /* ---------------- montagem ---------------- */
  function acrescentarCamadas() {
    var m = st.mapa;
    var a = st.m3.aerea;
    st.m3.andares.features.forEach(function (f) { if (f.properties.andar === 0 && f.properties.chave) { st.h[f.properties.chave] = f.properties.h || 3; } });
    m.addSource('m3-andares', { type: 'geojson', data: st.m3.andares });
    m.addSource('m3-salas', { type: 'geojson', data: VAZIO });     // só as salas do prédio escolhido (porSalas)
    m.addSource('m3-oc-areas', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
    if (a && a.url) {
      m.addSource('m3-aerea', { type: 'image', url: a.url, coordinates: a.cantos });
      m.addLayer({ id: 'm3-aerea', type: 'raster', source: 'm3-aerea', layout: { visibility: 'none' },
        paint: { 'raster-opacity': 0.96, 'raster-fade-duration': 0 } }, temCamada('vias-borda') ? 'vias-borda' : undefined);
      // 08/12/2026: crédito do INPE (CC BY 4.0) no canto do mapa, junto do OSM, só com a vista aérea ligada. A fonte "image"
      // do MapLibre não aceita "attribution"; uma fonte GeoJSON vazia leva o crédito e a camada dela liga junto (GRUPOS.aerea)
      m.addSource('m3-aerea-credito', { type: 'geojson', data: { type: 'FeatureCollection', features: [] }, attribution: a.atribuicao || '' });
      m.addLayer({ id: 'm3-aerea-credito', type: 'fill', source: 'm3-aerea-credito', layout: { visibility: 'none' }, paint: { 'fill-opacity': 0 } });
    }
    m.addLayer({ id: 'm3-oc-areas', type: 'fill', source: 'm3-oc-areas', paint: { 'fill-color': '#9f1239', 'fill-opacity': 0.08 } },
      temCamada('mascara') ? 'mascara' : undefined);
    m.addLayer({ id: 'm3-oc-areas-borda', type: 'line', source: 'm3-oc-areas', paint: { 'line-color': '#9f1239', 'line-width': 1.2, 'line-opacity': 0.6, 'line-dasharray': [2, 2] } },
      temCamada('mascara') ? 'mascara' : undefined);
    m.addLayer({ id: 'm3-andares', type: 'fill-extrusion', source: 'm3-andares', paint: {
      'fill-extrusion-color': corAndares(), 'fill-extrusion-base': ['get', 'base'], 'fill-extrusion-height': ['get', 'topo'],
      'fill-extrusion-opacity': 0.97, 'fill-extrusion-vertical-gradient': true } }, temCamada('sel-3d') ? 'sel-3d' : undefined);
    m.addLayer({ id: 'm3-salas', type: 'fill-extrusion', source: 'm3-salas', filter: ['==', ['get', 'predio'], '__nada__'], paint: {
      'fill-extrusion-color': ['get', 'cor'], 'fill-extrusion-base': 0, 'fill-extrusion-height': 1, 'fill-extrusion-opacity': 0.98 } });
    // no modo plano (2D), o andar escolhido aparece como planta baixa por cima do prédio
    m.addLayer({ id: 'm3-salas-plano', type: 'fill', source: 'm3-salas', filter: ['==', ['get', 'predio'], '__nada__'],
      layout: { visibility: 'none' }, paint: { 'fill-color': ['get', 'cor'], 'fill-opacity': 0.92 } }, temCamada('sel-linha') ? 'sel-linha' : undefined);
    m.addLayer({ id: 'm3-salas-linha', type: 'line', source: 'm3-salas', filter: ['==', ['get', 'predio'], '__nada__'],
      layout: { visibility: 'none' }, paint: { 'line-color': 'rgba(20,20,40,0.55)', 'line-width': 1 } }, temCamada('sel-linha') ? 'sel-linha' : undefined);
  }
  function ligarEventos() {
    var m = st.mapa;
    document.addEventListener('vista:modo', function () { aplicarAndares(); });
    document.addEventListener('vista:filtro', function () { aplicarAndares(); });
    document.addEventListener('vista:selecao', function (ev) {
      var chave = (ev.detail && ev.detail.chave) || '';
      if (chave === st.sel) { return; }
      st.sel = chave;
      st.andar = null;
      carregarPredio(chave);
      porSalas();
      raiz.classList.toggle('m3-andar-aberto', st.separar);
      montarPilha();
      aplicarAndares();
    });
    m.on('click', 'm3-salas', function (ev) {
      var f = ev.features && ev.features[0];
      if (f && f.properties.sala) { abrirSala(f.properties.sala, null); } else if (f && destinoSugerido(f.properties)) { abrirSalaSugerida(f.properties); }
    });
    m.on('click', 'm3-andares', function (ev) {
      var outros = m.queryRenderedFeatures(ev.point, { layers: ['pontos', 'estac', 'm3-salas'].filter(function (id) { return temCamada(id) && m.getLayoutProperty(id, 'visibility') !== 'none'; }) });
      if (outros.length) { return; }
      var f = ev.features && ev.features[0];
      if (f && f.properties.chave) { st.v.selecionar(f.properties.chave, false); }
    });
    m.on('mousemove', 'm3-andares', function () { m.getCanvas().style.setProperty('cursor', 'pointer'); });
    m.on('mouseleave', 'm3-andares', function () { m.getCanvas().style.removeProperty('cursor'); });
    var pendente = false;
    m.on('move', function () {
      desenharMini();
      if (pendente) { return; }
      pendente = true;
      requestAnimationFrame(function () {
        pendente = false;
        // durante o movimento: a cada 300 ms troca os marcadores que entram e saem da tela; nos outros quadros só ergue
        if (performance.now() - ultimaEscolha > 300) { escolherMarcas(); return; }
        Object.keys(st.marcas).forEach(function (g) { st.marcas[g].forEach(erguer); });
      });
    });
    m.on('movestart', inicioMovimento);
    m.on('moveend', function () { fimMovimento(); raiz.classList.toggle('m3-longe', m.getZoom() < 16.2); escolherMarcas(); });
    document.querySelectorAll('[data-m3-camada]').forEach(function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-m3-camada');
        st.camadas[k] = !st.camadas[k];
        guardar.gravar('camadas', st.camadas);
        aplicarCamada(k);
      });
    });
    var est = document.querySelector('[data-m3-estilo]');
    if (est) {
      est.addEventListener('click', function () {
        st.estilo = st.estilo === 'pergaminho' ? 'moderno' : 'pergaminho';
        guardar.gravar('estilo', st.estilo);
        aplicarPaleta();
      });
    }
    // rodada 5 (08/12/2026, agente Descoberta, D5): "Mapa | Satélite | Pergaminho" numa troca só, à vista
    document.querySelectorAll('[data-m3-fundo-op]').forEach(function (b) {
      b.addEventListener('click', function () {
        var op = b.getAttribute('data-m3-fundo-op');
        var estilo = op === 'pergaminho' ? 'pergaminho' : 'moderno';
        var aerea = op === 'satelite';
        if (st.estilo !== estilo) { st.estilo = estilo; guardar.gravar('estilo', st.estilo); aplicarPaleta(); }
        if (!!st.camadas.aerea !== aerea) { st.camadas.aerea = aerea; guardar.gravar('camadas', st.camadas); aplicarCamada('aerea'); }
        marcarFundo();
      });
    });
    marcarFundo();
    if (botaoSeparar) { botaoSeparar.addEventListener('click', alternarSeparar); }
    var bb = document.querySelector('[data-m3-banheiro]');
    if (bb) { bb.addEventListener('click', banheiroPerto); }
    var ex = document.querySelector('[data-m3-exportar]');
    if (ex) { ex.addEventListener('click', exportar); }
    var leve = document.querySelector('[data-m3-leve-desligar]');
    if (leve) { leve.addEventListener('click', function () { st.leveForcado = 'nao'; ligarLeve(false); }); }
    // botões "ver este andar" no painel do prédio (templates/mapa3d_painel_andares.html)
    document.addEventListener('click', function (ev) {
      var b = ev.target.closest && ev.target.closest('[data-m3-andar]');
      if (!b) { return; }
      var k = b.getAttribute('data-m3-andar');
      focarAndar(k === '' ? null : parseInt(k, 10));
    });
    window.addEventListener('hashchange', lerHashSala);
  }
  function lerHashSala() {
    var h = decodeURIComponent((window.location.hash || '').slice(1));
    // rodada 5: #andar=<prédio>:<andar> (o "Ver em 3D" do /ir) abre o prédio com o andar do destino
    var a = /^andar=([^:]+):(-?\d+)$/.exec(h);
    if (a) {
      st.v.selecionar(a[1], true);
      st.andar = parseInt(a[2], 10);
      montarPilha();
      aplicarAndares();
      return;
    }
    var r = /^sala=(.+)$/.exec(h);
    if (r) {
      // rodada 6: o índice das salas com cadastro vem no primeiro JSON; as salas do prédio chegam depois (carregarPredio)
      var f = (st.m3.salas_cadastro || {})[r[1]];
      if (f) {
        st.v.selecionar(f.predio, false);
        st.andar = f.andar;
        montarPilha();
        aplicarAndares();
      }
      abrirSala(r[1], f ? f.centro : null);
    }
  }
  function numeros() {
    var r = st.m3.resumo || {};
    document.querySelectorAll('[data-m3-num]').forEach(function (el) {
      var k = el.getAttribute('data-m3-num');
      if (r[k] !== undefined) { el.textContent = String(r[k]); }
    });
  }

  document.addEventListener('vista:pronta', function (ev) {
    st.v = ev.detail;
    st.mapa = ev.detail.mapa;
    st.d = ev.detail.dados;
    fetch(raiz.getAttribute('data-api'), { headers: { Accept: 'application/json' } })
      .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.json(); })
      .then(function (m3) {
        st.m3 = m3;
        acrescentarCamadas();
        if (controles) { controles.hidden = false; }
        var vivo = document.createElement('p');
        vivo.className = 'sr-only';
        vivo.setAttribute('aria-live', 'polite');
        vivo.setAttribute('data-m3-vivo', '');
        raiz.appendChild(vivo);
        try { st.mapa.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2)); } catch (e) { /* ok */ }
        ligarEventos();
        montarMini();
        montarPilha();
        Object.keys(st.camadas).forEach(aplicarCamada);
        aplicarPaleta();
        carregarOcorrencias();
        numeros();
        // rodada 5: /vista?fundo=satelite (ou pergaminho, mapa) abre com esse fundo (links do tour, do "O que ver" e do site)
        var pedido = (new URLSearchParams(window.location.search).get('fundo') || '').replace(/[^a-z]/g, '');
        var botaoFundo = pedido && document.querySelector('[data-m3-fundo-op="' + pedido + '"]');
        if (botaoFundo) { botaoFundo.click(); }
        raiz.setAttribute('data-m3-pronto', '1');
        if (st.v.sel()) { st.sel = st.v.sel(); carregarPredio(st.sel); porSalas(); montarPilha(); aplicarAndares(); }
        lerHashSala();
        // leitura do estado para os testes no navegador (tests/test_mapa3d_e2e.py); não muda nada
        window.LasiMapa3D = {
          estado: function () {
            return { sel: st.sel, andar: st.andar, separar: st.separar, gap: st.gap, estilo: st.estilo, leve: st.leve,
              camadas: Object.assign({}, st.camadas), rotulosSalas: st.marcas.salas.length, banheiros: st.marcas.banheiros.length,
              marcas: Object.keys(vivos).length, maxMarcas: MAX_MARCAS, salasCarregadas: Object.keys(doPredio).filter(function (k) { return doPredio[k].salas; }) };
          },
          contar: function (camada, chave, andar) {
            if (!temCamada(camada)) { return -1; }
            return st.mapa.queryRenderedFeatures({ layers: [camada] }).filter(function (f) {
              var p = f.properties;
              return (!chave || p.chave === chave || p.predio === chave) && (andar === undefined || andar === null || p.andar === andar);
            }).length;
          },
          visivel: function (camada) { return temCamada(camada) ? st.mapa.getLayoutProperty(camada, 'visibility') !== 'none' : false; }
        };
      })
      .catch(function (e) { if (window.console) { console.warn('mapa3d:', e.message || e); } });
  });
})();
