/* Pacote B (Guia): editor da planta de um andar, em /equipe/plantas/<prédio>/<andar>.
   - SVG em metros, sobre o contorno do prédio no OpenStreetMap (o quadro já vem girado e georreferenciado).
   - Mouse, toque (um dedo desenha ou arrasta; dois dedos dão zoom) e teclado (cursor com as setas, Enter desenha).
   - Encaixe nos cantos, nas paredes e na grade; desfazer e refazer; lista de itens para escolher pelo teclado.
   - Salva o rascunho em JSON com o token CSRF; guarda uma cópia no aparelho até o servidor confirmar.
   Nada aqui é publicado: a coordenação aprova a versão na página do prédio. */
(function () {
  'use strict';
  var raiz = document.getElementById('planta-editor');
  var bruto = document.getElementById('planta-dados');
  var svg = document.getElementById('ed-svg');
  if (!raiz || !bruto || !svg) { return; }
  var D = JSON.parse(bruto.textContent);
  raiz.hidden = false;

  var NS = 'http://www.w3.org/2000/svg';
  var W = Math.max(D.georef.largura, 4), H = Math.max(D.georef.altura, 4);
  var FOLGA = 20;                                  // o servidor aceita até 20 m fora da caixa do contorno
  var MAX_EL = 800, MAX_SALA = 100, MAX_CORREDOR = 200;
  var PREFIXO = { sala: 's', corredor: 'c', porta: 'p', entrada: 'e', escada: 'es', rampa: 'ra', elevador: 'el', banheiro: 'b', qr: 'q' };
  var PONTUAIS = { porta: 1, entrada: 1, escada: 1, rampa: 1, elevador: 1, banheiro: 1, qr: 1 };
  var VERTICAIS = { escada: 'Escada', rampa: 'Rampa', elevador: 'Elevador' };
  var ORDEM = ['entrada', 'corredor', 'sala', 'porta', 'escada', 'rampa', 'elevador', 'banheiro', 'qr'];
  var TECLAS = { v: 'selecionar', r: 'sala', g: 'poligono', c: 'corredor', p: 'porta', e: 'entrada', s: 'escada', a: 'rampa', l: 'elevador',
    b: 'banheiro', q: 'qr' };
  var DICAS = {
    selecionar: 'Toque num item para escolher e arraste para mover. Arraste o fundo para andar pela planta.',
    sala: 'Arraste de um canto ao outro da sala (ou toque nos dois cantos).',
    poligono: 'Toque em cada canto da sala. Feche tocando no primeiro canto.',
    corredor: 'Toque em cada curva do corredor. Termine tocando de novo no último ponto ou em Concluir.',
    porta: 'Toque na parede da sala, do lado do corredor.',
    entrada: 'Toque na porta de entrada do prédio, no contorno.',
    escada: 'Toque onde a escada começa. Use o mesmo nome nos dois andares.',
    rampa: 'Toque onde a rampa começa. Use o mesmo nome nos dois andares.',
    elevador: 'Toque na porta do elevador. Use o mesmo nome em todos os andares.',
    banheiro: 'Toque na porta do banheiro.',
    qr: 'Toque no ponto da parede onde a placa do QR code está colada.'
  };
  var CHAVE_LOCAL = 'planta-rascunho:' + D.local + ':' + D.andar;
  var $ = function (id) { return document.getElementById(id); };
  var salasCadastro = {};
  (D.salas || []).forEach(function (s) { salasCadastro[s.chave] = s; });

  var E = {
    els: copia(D.elementos || []), sel: null, ferr: 'selecionar', desenho: null, cursor: [r2(W / 2), r2(H / 2)], teclado: false,
    hist: [], refazer: [], sujo: false, vista: null, grade: 0.25, encaixar: true, arrasto: null, toques: {}, pinca: null,
    avisos: D.avisos || [], atualizado: D.atualizado_em || '', salvando: false, ultimaTecla: 0, campoMarcado: false,
    fundo: D.fundo ? prepararFundo(D.fundo) : null, fantasma: !!D.fantasma, encaixeTipo: ''
  };
  window.PlantaEditor = E;                       // para os testes no navegador

  // ------------------------------------------------------------------------------------------- utilidades
  function copia(x) { return JSON.parse(JSON.stringify(x)); }
  function r2(v) { return Math.round(v * 100) / 100; }
  function fmt(v) { return (Math.round(v * 10) / 10).toFixed(1).replace('.', ','); }
  function dist(a, b) { return Math.hypot(b[0] - a[0], b[1] - a[1]); }
  function limitar(p) {
    return [r2(Math.max(-FOLGA, Math.min(W + FOLGA, p[0]))), r2(Math.max(-FOLGA, Math.min(H + FOLGA, p[1])))];
  }
  function projetar(p, a, b) {
    var dx = b[0] - a[0], dy = b[1] - a[1], c2 = dx * dx + dy * dy;
    var t = c2 === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / c2));
    var q = [a[0] + t * dx, a[1] + t * dy];
    return { d: dist(p, q), q: q };
  }
  function area(pts) {
    var s = 0;
    for (var i = 0; i < pts.length; i++) { var a = pts[i], b = pts[(i + 1) % pts.length]; s += a[0] * b[1] - b[0] * a[1]; }
    return Math.abs(s) / 2;
  }
  function comprimento(pts) { var s = 0; for (var i = 1; i < pts.length; i++) { s += dist(pts[i - 1], pts[i]); } return s; }
  function centro(pts) {
    var x = 0, y = 0;
    pts.forEach(function (p) { x += p[0]; y += p[1]; });
    return [x / pts.length, y / pts.length];
  }
  function caixa(e) {
    var pts = e.pontos || [e.ponto];
    var xs = pts.map(function (p) { return p[0]; }), ys = pts.map(function (p) { return p[1]; });
    return { x0: Math.min.apply(null, xs), y0: Math.min.apply(null, ys), x1: Math.max.apply(null, xs), y1: Math.max.apply(null, ys) };
  }
  function no(tag, attrs, pai) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { if (attrs[k] !== null && attrs[k] !== undefined) { n.setAttribute(k, attrs[k]); } });
    if (pai) { pai.appendChild(n); }
    return n;
  }
  function limpar(n) { while (n.firstChild) { n.removeChild(n.firstChild); } }
  function pts(lista) { return lista.map(function (p) { return p[0].toFixed(2) + ',' + p[1].toFixed(2); }).join(' '); }
  function porId(id) { for (var i = 0; i < E.els.length; i++) { if (E.els[i].id === id) { return E.els[i]; } } return null; }
  function nomeTipo(t) { return (D.tipos && D.tipos[t]) || t; }
  function nomeItem(e) {
    if (!e) { return ''; }
    var s = e.tipo === 'sala' && e.sala ? salasCadastro[e.sala] : null;
    var rot = e.rotulo || (s ? s.nome : '') || e.grupo || (e.tipo === 'qr' && e.codigo ? 'QR ' + e.codigo : '');
    return (rot ? rot + ' · ' : nomeTipo(e.tipo) + ' ') + e.id;
  }
  function anunciar(t) { var a = $('ed-anuncio'); if (a) { a.textContent = ''; setTimeout(function () { a.textContent = t; }, 30); } }
  function prepararFundo(f) {
    var a = f.ajuste || {};
    var largura = typeof a.largura === 'number' ? a.largura : W;
    return { id: f.id, url: f.url, px: [f.largura_px || 0, f.altura_px || 0],
      ajuste: { x: typeof a.x === 'number' ? a.x : 0, y: typeof a.y === 'number' ? a.y : 0, largura: largura,
        rotacao: typeof a.rotacao === 'number' ? a.rotacao : 0, opacidade: typeof a.opacidade === 'number' ? a.opacidade : 0.5,
        visivel: a.visivel !== false } };
  }

  // ------------------------------------------------------------------------------------------- camadas do SVG
  svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
  var gFixa = no('g', { 'class': 'ed-fixa' }, svg);
  var gFundo = no('g', { 'class': 'ed-camada-fundo' }, svg);
  var gFantasma = no('g', { 'class': 'ed-fantasma' }, svg);
  var gEls = no('g', { 'class': 'ed-elementos' }, svg);
  var gAvisos = no('g', {}, svg);
  var gSel = no('g', {}, svg);
  var gPrevia = no('g', {}, svg);
  var gCursor = no('g', {}, svg);

  function desenharFixa() {
    limpar(gFixa);
    var x0 = Math.floor(-2), y0 = Math.floor(-2), x1 = Math.ceil(W + 2), y1 = Math.ceil(H + 2);
    for (var x = x0; x <= x1; x++) { no('line', { x1: x, y1: y0, x2: x, y2: y1, 'class': x % 5 === 0 ? 'grade-grossa' : 'grade-fina' }, gFixa); }
    for (var y = y0; y <= y1; y++) { no('line', { x1: x0, y1: y, x2: x1, y2: y, 'class': y % 5 === 0 ? 'grade-grossa' : 'grade-fina' }, gFixa); }
    (D.contorno || []).forEach(function (anel) { no('polygon', { points: pts(anel), 'class': 'ed-contorno' }, gFixa); });
  }

  function desenharFundo() {
    limpar(gFundo);
    if (!E.fundo || !E.fundo.ajuste.visivel) { return; }
    var a = E.fundo.ajuste;
    var alt = E.fundo.px[0] ? a.largura * E.fundo.px[1] / E.fundo.px[0] : H;
    no('image', { href: E.fundo.url, x: a.x, y: a.y, width: a.largura, height: alt, preserveAspectRatio: 'none', opacity: a.opacidade,
      transform: 'rotate(' + a.rotacao + ' ' + (a.x + a.largura / 2) + ' ' + (a.y + alt / 2) + ')', 'class': 'ed-fundo' }, gFundo);
  }

  function desenharFantasma() {
    limpar(gFantasma);
    if (!D.fantasma || !E.fantasma) { return; }
    D.fantasma.elementos.forEach(function (e) {
      if (e.tipo === 'sala') { no('polygon', { points: pts(e.pontos) }, gFantasma); }
      else if (e.tipo === 'corredor') { no('polyline', { points: pts(e.pontos) }, gFantasma); }
      else if (e.ponto) {
        var c = no('circle', { cx: e.ponto[0], cy: e.ponto[1], r: VERTICAIS[e.tipo] ? 0.7 : 0.3 }, gFantasma);
        if (VERTICAIS[e.tipo]) { no('title', {}, c).textContent = (e.grupo || nomeTipo(e.tipo)) + ' (' + D.fantasma.nome + ')'; }
      }
    });
  }

  function mpp() {
    var r = svg.getBoundingClientRect();
    if (!r.width || !r.height || !E.vista) { return 0.05; }
    return Math.max(E.vista.w / r.width, E.vista.h / r.height);
  }

  function desenharElementos() {
    limpar(gEls);
    var tamPonto = Math.max(0.45, Math.min(1.1, W / 60));
    var ordem = { sala: 0, corredor: 1 };
    var lista = E.els.slice().sort(function (a, b) { return (ordem[a.tipo] === undefined ? 2 : ordem[a.tipo]) - (ordem[b.tipo] === undefined ? 2 : ordem[b.tipo]); });
    lista.forEach(function (e) {
      var g = no('g', { 'data-id': e.id, 'class': 'ed-el' }, gEls);
      var sel = e.id === E.sel;
      if (e.tipo === 'sala') {
        var usoE = USO_OK ? usoDaSala(e) : '';
        var poli = no('polygon', { points: pts(e.pontos), 'class': 'ed-sala' + (sel ? ' is-sel' : ''), 'data-uso': usoE }, g);
        if (USO_COR && USO_COR[usoE]) { poli.style.fill = USO_COR[usoE]; }      // cor do uso (CSSOM: a CSP não deixa style=)
        var c = centro(e.pontos), cx = caixa(e);
        var rot = e.rotulo || (e.sala && salasCadastro[e.sala] ? salasCadastro[e.sala].curto || salasCadastro[e.sala].nome : '') || e.id;
        var fs = Math.max(0.3, Math.min(1.0, 0.9 * (cx.x1 - cx.x0) / (0.56 * Math.max(rot.length, 3)), 0.4 * (cx.y1 - cx.y0)));
        var t = no('text', { x: c[0].toFixed(2), y: (c[1] + fs * 0.35).toFixed(2), 'font-size': fs.toFixed(2),
          'class': 'ed-rotulo' + (e.rotulo || e.sala ? '' : ' is-sem-nome') }, g);
        t.textContent = rot;
      } else if (e.tipo === 'corredor') {
        no('polyline', { points: pts(e.pontos), 'class': 'ed-corredor' + (e.degrau ? ' is-degrau' : '') + (sel ? ' is-sel' : '') }, g);
        no('polyline', { points: pts(e.pontos), 'class': 'ed-corredor-eixo' }, g);
      } else {
        var r = e.tipo === 'porta' ? tamPonto * 0.42 : tamPonto * 0.75;
        no('circle', { cx: e.ponto[0], cy: e.ponto[1], r: r.toFixed(2), 'class': 'ed-ponto ed-ponto-' + e.tipo + (sel ? ' is-sel' : '') +
          ((e.tipo === 'entrada' || e.tipo === 'banheiro') && e.acessivel === true ? ' is-acessivel' : '') }, g);
        if (e.tipo !== 'porta') {
          var lado = r * 1.25;
          no('use', { href: '#guia-sym-' + e.tipo, x: (e.ponto[0] - lado / 2).toFixed(2), y: (e.ponto[1] - lado / 2).toFixed(2),
            width: lado.toFixed(2), height: lado.toFixed(2), 'class': 'ed-simbolo ed-simbolo-' + e.tipo }, g);
        }
        if (e.tipo === 'qr' && e.codigo) {
          no('text', { x: e.ponto[0].toFixed(2), y: (e.ponto[1] + r + 0.55).toFixed(2), 'font-size': '0.5', 'class': 'ed-rotulo' }, g).textContent = e.codigo;
        }
      }
      no('title', {}, g).textContent = nomeItem(e);
    });
  }

  function desenharAvisosNaPlanta() {
    limpar(gAvisos);
    avisosVisiveis().forEach(function (a) {
      var e = a.elem ? porId(a.elem) : null;
      if (!e) { return; }
      var c = caixa(e);
      no('rect', { x: (c.x0 - 0.5).toFixed(2), y: (c.y0 - 0.5).toFixed(2), width: (c.x1 - c.x0 + 1).toFixed(2), height: (c.y1 - c.y0 + 1).toFixed(2),
        rx: '0.4', 'class': 'ed-aviso' }, gAvisos);
    });
  }

  function desenharSelecao() {
    limpar(gSel);
    var e = porId(E.sel);
    if (!e || !e.pontos || !D.pode_editar) { return; }
    var r = Math.max(0.12, 7 * mpp());
    var ret = e.tipo === 'sala' && eRetangulo(e);
    if (!ret) {
      e.pontos.forEach(function (p, i) {
        no('circle', { cx: p[0], cy: p[1], r: r.toFixed(3), 'class': 'ed-alca', 'data-vert': i }, gSel);
      });
    }
    if (e.tipo !== 'sala') { return; }
    // rodada 6: alças nos cantos e no meio das bordas (arrastar muda a largura e o comprimento)
    var c = caixa(e), mx = (c.x0 + c.x1) / 2, my = (c.y0 + c.y1) / 2, l = r * 1.7;
    if (!ret) { no('rect', { x: c.x0, y: c.y0, width: (c.x1 - c.x0).toFixed(3), height: (c.y1 - c.y0).toFixed(3), 'class': 'ed-caixa-sel' }, gSel); }
    [['nw', c.x0, c.y0], ['n', mx, c.y0], ['ne', c.x1, c.y0], ['e', c.x1, my], ['se', c.x1, c.y1], ['s', mx, c.y1], ['sw', c.x0, c.y1], ['w', c.x0, my]]
      .forEach(function (h) {
        no('rect', { x: (h[1] - l / 2).toFixed(3), y: (h[2] - l / 2).toFixed(3), width: l.toFixed(3), height: l.toFixed(3),
          'class': 'ed-alca ed-borda ed-borda-' + h[0], 'data-borda': h[0] }, gSel);
      });
  }

  function desenharPrevia(atual) {
    limpar(gPrevia);
    var d = E.desenho;
    if (!d) { return; }
    var fim = atual || d.atual;
    if (d.tipo === 'sala' && d.inicio) {
      var b = fim || d.inicio;
      no('polygon', { points: pts([d.inicio, [b[0], d.inicio[1]], b, [d.inicio[0], b[1]]]), 'class': 'ed-previa' }, gPrevia);
      no('circle', { cx: d.inicio[0], cy: d.inicio[1], r: (5 * mpp()).toFixed(3), 'class': 'ed-alca is-sel' }, gPrevia);
    } else if (d.pontos && d.pontos.length) {
      var lista = d.pontos.concat(fim ? [fim] : []);
      no(d.tipo === 'poligono' && lista.length >= 3 ? 'polygon' : 'polyline', { points: pts(lista), 'class': d.tipo === 'poligono' ? 'ed-previa' : 'ed-previa-linha' }, gPrevia);
      d.pontos.forEach(function (p, i) {
        no('circle', { cx: p[0], cy: p[1], r: ((i === 0 ? 7 : 5) * mpp()).toFixed(3), 'class': 'ed-alca' + (i === 0 ? ' is-sel' : '') }, gPrevia);
      });
    }
  }

  function desenharCursor() {
    limpar(gCursor);
    if (!E.teclado || document.activeElement !== svg) { return; }
    var c = E.cursor, t = Math.max(0.6, 14 * mpp());
    no('path', { d: 'M' + (c[0] - t) + ' ' + c[1] + 'H' + (c[0] + t) + 'M' + c[0] + ' ' + (c[1] - t) + 'V' + (c[1] + t), 'class': 'ed-cursor' }, gCursor);
    no('circle', { cx: c[0], cy: c[1], r: (t / 3).toFixed(3), 'class': 'ed-cursor' }, gCursor);
  }

  function redesenhar() {
    atualizarVivos();
    desenharElementos();
    desenharAvisosNaPlanta();
    desenharSelecao();
    desenharPrevia();
    desenharCursor();
  }

  // ------------------------------------------------------------------------------------------- vista (zoom e arrastar)
  function aplicarVista() { svg.setAttribute('viewBox', [E.vista.x, E.vista.y, E.vista.w, E.vista.h].map(function (v) { return v.toFixed(3); }).join(' ')); }
  function ajustarAltura() {
    // prédio comprido e estreito: a área de desenho fica na proporção dele (sem faixa vazia), entre 320 px e 72% da tela
    var largura = svg.getBoundingClientRect().width;
    if (!largura) { return; }
    var alvo = largura * (H + 3) / (W + 3);
    svg.style.height = Math.round(Math.max(320, Math.min(window.innerHeight * 0.72, alvo))) + 'px';
  }
  function ajustar() { E.vista = { x: -1.5, y: -1.5, w: W + 3, h: H + 3 }; aplicarVista(); redesenhar(); }
  function zoom(fator, centroZoom) {
    var c = centroZoom || [E.vista.x + E.vista.w / 2, E.vista.y + E.vista.h / 2];
    var w = Math.max(3, Math.min((W + 2 * FOLGA) * 1.5, E.vista.w * fator));
    var f = w / E.vista.w;
    E.vista = { x: c[0] - (c[0] - E.vista.x) * f, y: c[1] - (c[1] - E.vista.y) * f, w: w, h: E.vista.h * f };
    aplicarVista();
    redesenhar();
  }
  function noPlano(clienteX, clienteY) {
    var m = svg.getScreenCTM();
    if (!m) { return [0, 0]; }
    var p = svg.createSVGPoint();
    p.x = clienteX; p.y = clienteY;
    var q = p.matrixTransform(m.inverse());
    return [q.x, q.y];
  }
  function mostrarNaVista(e) {
    var c = caixa(e);
    if (c.x1 < E.vista.x || c.x0 > E.vista.x + E.vista.w || c.y1 < E.vista.y || c.y0 > E.vista.y + E.vista.h) {
      E.vista.x = (c.x0 + c.x1) / 2 - E.vista.w / 2;
      E.vista.y = (c.y0 + c.y1) / 2 - E.vista.h / 2;
      aplicarVista();
    }
  }

  // ------------------------------------------------------------------------------------------- encaixe
  function pontosDeEncaixe(ignorar) {
    var saida = [];
    E.els.forEach(function (e) {
      if (e.id === ignorar) { return; }
      if (e.pontos) { e.pontos.forEach(function (p) { saida.push(p); }); } else if (e.ponto) { saida.push(e.ponto); }
    });
    (D.contorno || []).forEach(function (anel) { anel.forEach(function (p) { saida.push(p); }); });
    if (E.desenho && E.desenho.pontos) { E.desenho.pontos.forEach(function (p) { saida.push(p); }); }
    return saida;
  }
  // rodada 6 (D2.6c): a alça da sala encaixa na beira do corredor (a faixa desenhada tem 1,2 m), não no eixo dele
  var MEIO_CORREDOR = 0.6;
  function ladosDoCorredor(a, b) {
    var dx = b[0] - a[0], dy = b[1] - a[1], c = Math.hypot(dx, dy);
    if (!c) { return []; }
    var nx = -dy / c * MEIO_CORREDOR, ny = dx / c * MEIO_CORREDOR;
    return [[[a[0] + nx, a[1] + ny], [b[0] + nx, b[1] + ny]], [[a[0] - nx, a[1] - ny], [b[0] - nx, b[1] - ny]]];
  }
  function segmentosDeEncaixe(ignorar, beiras) {
    var saida = [];
    E.els.forEach(function (e) {
      if (e.id === ignorar || !e.pontos) { return; }
      for (var i = 0; i < e.pontos.length - 1; i++) {
        if (beiras && e.tipo === 'corredor') {
          ladosDoCorredor(e.pontos[i], e.pontos[i + 1]).forEach(function (s) { s.tipo = 'corredor'; saida.push(s); });
        } else {
          saida.push([e.pontos[i], e.pontos[i + 1]]);
        }
      }
      if (e.tipo === 'sala') { saida.push([e.pontos[e.pontos.length - 1], e.pontos[0]]); }
    });
    (D.contorno || []).forEach(function (anel) { for (var i = 0; i < anel.length; i++) { saida.push([anel[i], anel[(i + 1) % anel.length]]); } });
    return saida;
  }
  function encaixar(p, ev, ignorar, beiras) {
    E.encaixeTipo = '';
    if ((ev && ev.altKey) || !E.encaixar) { return limitar(p); }
    // raio de encaixe: 9 px na tela, entre 15 cm e 75 cm (no celular com o prédio inteiro na tela, 9 px passam de 2 m)
    var raio = Math.max(0.15, Math.min(0.75, 9 * mpp())), melhor = null;
    pontosDeEncaixe(ignorar).forEach(function (q) {
      var d = dist(p, q);
      if (d <= raio && (!melhor || d < melhor.d)) { melhor = { d: d, p: q, tipo: 'canto' }; }
    });
    if (!melhor) {
      segmentosDeEncaixe(ignorar, beiras).forEach(function (s) {
        var pr = projetar(p, s[0], s[1]);
        if (pr.d <= raio * 0.7 && (!melhor || pr.d < melhor.d)) { melhor = { d: pr.d, p: pr.q, tipo: s.tipo || 'parede' }; }
      });
    }
    if (melhor) { E.encaixeTipo = melhor.tipo; return limitar(melhor.p); }
    E.encaixeTipo = 'grade';
    return limitar([Math.round(p[0] / E.grade) * E.grade, Math.round(p[1] / E.grade) * E.grade]);
  }

  // ------------------------------------------------------------------------------------------- medidas (rodada 6, D2)
  // Largura, comprimento e posição em metros, alças nos cantos e bordas e as três regras das medidas, ao vivo. As regras
  // são as mesmas do servidor (interior.conferir_medidas), que roda de novo a cada salvamento.
  var MEDIDA_MIN = 0.3, TOL_CONTORNO = 0.3, SOBREPOSICAO_MIN = 0.05, PORTA_PAREDE = 0.75, LIGACAO_PORTA = 3.0;
  var NAO_DESTINO = {}, USO_OK = {}, USO_COR = {}, USO_ROTULO = {};
  (D.usos || []).forEach(function (u) {
    USO_OK[u.chave] = true; USO_COR[u.chave] = u.cor; USO_ROTULO[u.chave] = u.rotulo;
    if (!u.destino) { NAO_DESTINO[u.chave] = true; }
  });
  function fmt2(v) { return (Math.round(v * 100) / 100).toFixed(2).replace('.', ','); }
  function eRetangulo(e) {
    if (!e.pontos || e.pontos.length !== 4) { return false; }
    var c = caixa(e);
    return e.pontos.every(function (p) {
      return (Math.abs(p[0] - c.x0) < 0.005 || Math.abs(p[0] - c.x1) < 0.005) && (Math.abs(p[1] - c.y0) < 0.005 || Math.abs(p[1] - c.y1) < 0.005);
    }) && c.x1 - c.x0 > 0 && c.y1 - c.y0 > 0;
  }
  function redimensionar(e, x0, y0, x1, y1, base) {
    var orig = base || e, c = caixa(orig), w = c.x1 - c.x0 || 1, h = c.y1 - c.y0 || 1;
    if (x1 - x0 < MEDIDA_MIN) { x1 = x0 + MEDIDA_MIN; }
    if (y1 - y0 < MEDIDA_MIN) { y1 = y0 + MEDIDA_MIN; }
    e.pontos = orig.pontos.map(function (p) {
      return limitar([x0 + (p[0] - c.x0) * (x1 - x0) / w, y0 + (p[1] - c.y0) * (y1 - y0) / h]);
    });
  }
  function puxarBorda(e, original, borda, p) {
    var c = caixa(original), x0 = c.x0, y0 = c.y0, x1 = c.x1, y1 = c.y1;
    if (borda.indexOf('w') >= 0) { x0 = Math.min(p[0], c.x1 - MEDIDA_MIN); }
    if (borda.indexOf('e') >= 0) { x1 = Math.max(p[0], c.x0 + MEDIDA_MIN); }
    if (borda.indexOf('n') >= 0) { y0 = Math.min(p[1], c.y1 - MEDIDA_MIN); }
    if (borda.indexOf('s') >= 0) { y1 = Math.max(p[1], c.y0 + MEDIDA_MIN); }
    redimensionar(e, x0, y0, x1, y1, original);
  }
  function mudarMedida(e, qual, valor) {
    var v = parseFloat(String(valor).replace(',', '.'));
    if (isNaN(v) || !e.pontos) { return; }
    v = Math.max(MEDIDA_MIN, Math.min(W + 2 * FOLGA, v));
    var c = caixa(e);
    if (qual === 'largura') { redimensionar(e, c.x0, c.y0, c.x0 + v, c.y1); } else { redimensionar(e, c.x0, c.y0, c.x1, c.y0 + v); }
  }
  function girarSala() {                          // 90 graus em volta do meio da sala
    var e = porId(E.sel);
    if (!e || e.tipo !== 'sala' || !e.pontos || !D.pode_editar) { return; }
    marcar();
    var c = caixa(e), cx = (c.x0 + c.x1) / 2, cy = (c.y0 + c.y1) / 2;
    e.pontos = e.pontos.map(function (p) { return limitar([cx - (p[1] - cy), cy + (p[0] - cx)]); });
    mudou();
    mostrarItem();
    anunciar(nomeItem(e) + ' girada 90 graus: ' + textoMedidas(e) + '.');
  }
  function duplicarSala() {                       // cópia encostada à direita, sem a ligação com o cadastro
    var e = porId(E.sel);
    if (!e || e.tipo !== 'sala' || !e.pontos || !podeCriar()) { return; }
    var c = caixa(e), nova = copia(e);
    delete nova.id;
    delete nova.sugerido;
    nova.sala = '';
    nova.rotulo = e.rotulo ? (e.rotulo + ' (cópia)').slice(0, 60) : '';
    nova.pontos = e.pontos.map(function (p) { return limitar([p[0] + (c.x1 - c.x0), p[1]]); });
    criar(nova);
  }
  function dividirSala() {                        // ao meio, na direção mais comprida; as alças ajustam depois
    var e = porId(E.sel);
    if (!e || e.tipo !== 'sala' || !e.pontos || !D.pode_editar) { return; }
    if (!eRetangulo(e)) { anunciar('Só dá para dividir uma sala retangular.'); return; }
    if (!podeCriar()) { return; }
    var c = caixa(e), deitada = c.x1 - c.x0 >= c.y1 - c.y0, meio = r2(deitada ? (c.x0 + c.x1) / 2 : (c.y0 + c.y1) / 2);
    marcar();
    var nova = copia(e);
    delete nova.sugerido;
    nova.sala = '';
    nova.rotulo = e.rotulo ? (e.rotulo + ' (parte 2)').slice(0, 60) : '';
    if (deitada) {
      e.pontos = retangulo([c.x0, c.y0], [meio, c.y1]); nova.pontos = retangulo([meio, c.y0], [c.x1, c.y1]);
    } else {
      e.pontos = retangulo([c.x0, c.y0], [c.x1, meio]); nova.pontos = retangulo([c.x0, meio], [c.x1, c.y1]);
    }
    nova.id = novoId('sala');
    E.els.push(nova);
    E.sel = nova.id;
    mudou();
    mostrarItem();
    anunciar(nomeItem(e) + ' dividida em duas: ' + textoMedidas(e) + ' e ' + textoMedidas(nova) + '.');
  }
  function juntarSala() {                         // com a vizinha que forma um retângulo junto (a mais perto)
    var e = porId(E.sel);
    if (!e || e.tipo !== 'sala' || !e.pontos || !D.pode_editar) { return; }
    var melhor = null, c = caixa(e), ce = centro(e.pontos);
    if (eRetangulo(e)) {
      E.els.forEach(function (o) {
        if (o === e || o.tipo !== 'sala' || !eRetangulo(o)) { return; }
        var co = caixa(o), u = { x0: Math.min(c.x0, co.x0), y0: Math.min(c.y0, co.y0), x1: Math.max(c.x1, co.x1), y1: Math.max(c.y1, co.y1) };
        if (Math.abs((u.x1 - u.x0) * (u.y1 - u.y0) - area(e.pontos) - area(o.pontos)) > 0.05) { return; }
        if (areaSobreposta(e.pontos, o.pontos) >= SOBREPOSICAO_MIN) { return; }
        var d = dist(ce, centro(o.pontos));
        if (!melhor || d < melhor.d) { melhor = { o: o, u: u, d: d }; }
      });
    }
    if (!melhor) { anunciar('Nenhuma sala vizinha forma um retângulo com esta.'); textoSalvo('Nenhuma sala vizinha forma um retângulo com esta.'); return; }
    marcar();
    e.pontos = retangulo([melhor.u.x0, melhor.u.y0], [melhor.u.x1, melhor.u.y1]);
    if (!e.sala && melhor.o.sala) { e.sala = melhor.o.sala; }
    E.els = E.els.filter(function (x) { return x !== melhor.o; });
    mudou();
    mostrarItem();
    anunciar(nomeItem(e) + ' juntada com ' + nomeItem(melhor.o) + ': ' + textoMedidas(e) + '.');
  }
  function textoMedidas(e) {
    var c = caixa(e);
    return fmt2(c.x1 - c.x0) + ' por ' + fmt2(c.y1 - c.y0) + ' m, ' + fmt2(area(e.pontos)) + ' m²';
  }
  function semAcento(t) { return String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function usoDaSala(e) {
    if (e.uso && USO_OK[e.uso]) { return e.uso; }
    if (!e.sala) {
      var t = ' ' + semAcento(e.rotulo).replace(/[^a-z0-9]+/g, ' ').trim() + ' ';
      if (/ (deposito|almoxarifado|arquivo morto) /.test(t)) { return 'deposito'; }
      if (/ (banheiro|sanitario|vestiario) /.test(t)) { return 'banheiro'; }
    }
    return D.uso_padrao || 'aula';
  }
  function nomeSala(e) {
    var s = e.sala ? salasCadastro[e.sala] : null;
    return e.rotulo || (s ? (s.simples || s.nome) : '') || ('Sala ' + e.id);
  }
  function distContorno(p, poli) {
    var d = Infinity;
    for (var i = 0; i < poli.length; i++) { d = Math.min(d, projetar(p, poli[i], poli[(i + 1) % poli.length]).d); }
    return d;
  }
  function distLinha(p, pts) {
    var d = Infinity;
    for (var i = 0; i < pts.length - 1; i++) { d = Math.min(d, projetar(p, pts[i], pts[i + 1]).d); }
    return d;
  }
  function dentroContorno(p) {
    var n = 0, perto = false;
    (D.contorno || []).forEach(function (anel) {
      if (anel.length >= 3 && dentro(p, anel)) { n++; }
      if (anel.length >= 2 && distContorno(p, anel) <= TOL_CONTORNO) { perto = true; }
    });
    return n % 2 === 1 || perto;
  }
  function convexo(poli) {
    var sinal = 0;
    for (var i = 0; i < poli.length; i++) {
      var a = poli[i], b = poli[(i + 1) % poli.length], c = poli[(i + 2) % poli.length];
      var z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
      if (Math.abs(z) > 1e-9) { var s = z > 0 ? 1 : -1; if (sinal && s !== sinal) { return false; } sinal = s; }
    }
    return true;
  }
  function recortar(sujeito, recorte) {             // Sutherland-Hodgman, recorte convexo
    var n = recorte.length, soma = 0, i, j;
    for (i = 0; i < n; i++) { soma += recorte[i][0] * recorte[(i + 1) % n][1] - recorte[(i + 1) % n][0] * recorte[i][1]; }
    var sentido = soma > 0 ? 1 : -1, saida = sujeito.slice();
    for (i = 0; i < n && saida.length; i++) {
      var a = recorte[i], b = recorte[(i + 1) % n], entrada = saida;
      saida = [];
      var lado = function (p) { return sentido * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) >= -1e-9; };
      var corte = function (p, q) {
        var den = (p[0] - q[0]) * (a[1] - b[1]) - (p[1] - q[1]) * (a[0] - b[0]);
        if (Math.abs(den) < 1e-12) { return q; }
        var t = ((p[0] - a[0]) * (a[1] - b[1]) - (p[1] - a[1]) * (a[0] - b[0])) / den;
        return [p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])];
      };
      for (j = 0; j < entrada.length; j++) {
        var p = entrada[(j + entrada.length - 1) % entrada.length], q = entrada[j];
        if (lado(q)) { if (!lado(p)) { saida.push(corte(p, q)); } saida.push(q); } else if (lado(p)) { saida.push(corte(p, q)); }
      }
    }
    return saida;
  }
  function areaSobreposta(a, b) {
    var ca = caixa({ pontos: a }), cb = caixa({ pontos: b });
    var x0 = Math.max(ca.x0, cb.x0), x1 = Math.min(ca.x1, cb.x1), y0 = Math.max(ca.y0, cb.y0), y1 = Math.min(ca.y1, cb.y1);
    if (x1 - x0 <= 1e-6 || y1 - y0 <= 1e-6) { return 0; }
    if (convexo(b)) { var r1 = recortar(a, b); return r1.length >= 3 ? area(r1) : 0; }
    if (convexo(a)) { var r2_ = recortar(b, a); return r2_.length >= 3 ? area(r2_) : 0; }
    var passo = Math.max(0.1, Math.sqrt((x1 - x0) * (y1 - y0) / 20000)), n = 0;
    for (var y = y0 + passo / 2; y < y1; y += passo) {
      for (var x = x0 + passo / 2; x < x1; x += passo) { if (dentro([x, y], a) && dentro([x, y], b)) { n++; } }
    }
    return n * passo * passo;
  }
  function conferirMedidas() {
    var saida = [], i, j;
    var salas = E.els.filter(function (e) { return e.tipo === 'sala' && e.pontos && e.pontos.length >= 3; });
    if (D.contorno && D.contorno.length) {
      salas.forEach(function (e) {
        var fora = e.pontos.filter(function (p) { return !dentroContorno(p); });
        if (fora.length) {
          saida.push({ elem: e.id, regra: 'contorno', texto: nomeSala(e) + ' sai do contorno do prédio (canto em x ' + fmt(fora[0][0]) + ' m, y ' + fmt(fora[0][1]) + ' m).' });
        }
      });
    }
    for (i = 0; i < salas.length; i++) {
      for (j = i + 1; j < salas.length; j++) {
        var comum = areaSobreposta(salas[i].pontos, salas[j].pontos);
        if (comum >= SOBREPOSICAO_MIN) {
          saida.push({ elem: salas[i].id, regra: 'sobreposicao', outro: salas[j].id, texto: nomeSala(salas[i]) + ' e ' + nomeSala(salas[j]) + ' se sobrepõem (' + fmt(comum) + ' m²).' });
        }
      }
    }
    var corredores = E.els.filter(function (e) { return e.tipo === 'corredor' && e.pontos && e.pontos.length >= 2; }).map(function (e) { return e.pontos; });
    var portas = E.els.filter(function (e) { return (e.tipo === 'porta' || e.tipo === 'entrada') && e.ponto; }).map(function (e) { return e.ponto; });
    if (corredores.length) {
      salas.forEach(function (e) {
        if (NAO_DESTINO[usoDaSala(e)]) { return; }
        var naParede = portas.filter(function (p) { return distContorno(p, e.pontos) <= PORTA_PAREDE; });
        if (!naParede.length) { return; }
        var perto = Infinity, encosta = false;
        naParede.forEach(function (p) { corredores.forEach(function (c) { perto = Math.min(perto, distLinha(p, c)); }); });
        if (perto <= LIGACAO_PORTA) { return; }
        corredores.forEach(function (c) {
          e.pontos.forEach(function (p) { if (distLinha(p, c) <= LIGACAO_PORTA) { encosta = true; } });
          c.forEach(function (q) { if (distContorno(q, e.pontos) <= LIGACAO_PORTA) { encosta = true; } });
        });
        saida.push({ elem: e.id, regra: 'porta_corredor', texto: encosta ? nomeSala(e) + ': a porta não fica na parede do corredor (está a ' + fmt(perto) + ' m dele).'
          : nomeSala(e) + ' não encosta em nenhum corredor: a porta precisa dar para um corredor.' });
      });
    }
    return saida;
  }
  // avisos mostrados: os do servidor (última conferência) sem as regras das medidas, que vêm daqui, sempre atuais
  function avisosVisiveis() { return E.avisos.filter(function (a) { return !a.regra; }).concat(E.vivos || []); }
  function atualizarVivos() {
    var novos = conferirMedidas(), chave = JSON.stringify(novos);
    E.vivos = novos;
    if (chave !== E.chaveVivos) { E.chaveVivos = chave; desenharAvisos(); }
  }
  window.plantaEditorMedidas = { conferir: conferirMedidas, areaSobreposta: areaSobreposta };   // para os testes no navegador

  // ------------------------------------------------------------------------------------------- histórico
  function marcar() {
    E.hist.push(JSON.stringify(E.els));
    if (E.hist.length > 120) { E.hist.shift(); }
    E.refazer = [];
    atualizarBotoesHistorico();
  }
  function mudou() {
    E.sujo = true;
    guardarNoAparelho();
    redesenhar();
    desenharLista();
    textoSalvo('Mudanças ainda não salvas no servidor.');
  }
  function desfazer() {
    if (!E.hist.length) { return; }
    E.refazer.push(JSON.stringify(E.els));
    E.els = JSON.parse(E.hist.pop());
    if (E.sel && !porId(E.sel)) { E.sel = null; }
    mudou(); mostrarItem(); atualizarBotoesHistorico();
    anunciar('Desfeito.');
  }
  function refazerAcao() {
    if (!E.refazer.length) { return; }
    E.hist.push(JSON.stringify(E.els));
    E.els = JSON.parse(E.refazer.pop());
    if (E.sel && !porId(E.sel)) { E.sel = null; }
    mudou(); mostrarItem(); atualizarBotoesHistorico();
    anunciar('Refeito.');
  }
  function atualizarBotoesHistorico() {
    var d = raiz.querySelector('[data-acao="desfazer"]'), r = raiz.querySelector('[data-acao="refazer"]');
    if (d) { d.disabled = !E.hist.length || !D.pode_editar; }
    if (r) { r.disabled = !E.refazer.length || !D.pode_editar; }
  }

  // ------------------------------------------------------------------------------------------- criar, mover e apagar
  function novoId(tipo) {
    var pre = PREFIXO[tipo], maior = 0, re = new RegExp('^' + pre + '(\\d+)$');
    E.els.forEach(function (e) { var m = re.exec(e.id); if (m) { maior = Math.max(maior, parseInt(m[1], 10)); } });
    return pre + (maior + 1);
  }
  function podeCriar() {
    if (!D.pode_editar) { return false; }
    if (E.els.length >= MAX_EL) { anunciar('Limite de ' + MAX_EL + ' itens por andar.'); textoSalvo('Limite de ' + MAX_EL + ' itens por andar.'); return false; }
    return true;
  }
  function grupoPadrao(tipo) {
    var nomes = {};
    (D.verticais || []).forEach(function (v) { if (v.tipo === tipo && v.grupo) { nomes[v.grupo] = true; } });
    E.els.forEach(function (e) { if (e.tipo === tipo && e.grupo) { delete nomes[e.grupo]; } });
    var livres = Object.keys(nomes);
    if (livres.length === 1) { return livres[0]; }              // o mesmo nome do outro andar: liga os andares
    var n = E.els.filter(function (e) { return e.tipo === tipo; }).length + 1;
    return VERTICAIS[tipo] + ' ' + n;
  }
  function criar(e) {
    marcar();
    e.id = novoId(e.tipo);
    E.els.push(e);
    E.sel = e.id;
    mudou();
    mostrarItem();
    anunciar(nomeTipo(e.tipo) + ' ' + e.id + ' criada. ' + (e.ponto ? 'Em x ' + fmt(e.ponto[0]) + ' m, y ' + fmt(e.ponto[1]) + ' m.' : ''));
    return e;
  }
  function criarPonto(tipo, p) {
    if (!podeCriar()) { return; }
    var e = { tipo: tipo, ponto: p };
    if (tipo === 'entrada') {
      var n = E.els.filter(function (x) { return x.tipo === 'entrada'; }).length;
      e.rotulo = n ? 'Entrada ' + (n + 1) : 'Entrada principal';
      e.principal = !n;
      e.acessivel = null;
    } else if (tipo === 'banheiro') {
      e.rotulo = 'Banheiro'; e.acessivel = null;
    } else if (VERTICAIS[tipo]) {
      e.grupo = grupoPadrao(tipo);
    } else if (tipo === 'qr') {
      e.codigo = '';
    }
    criar(e);
  }
  function criarSala(pontos) {
    if (!podeCriar()) { return; }
    if (pontos.length < 3 || area(pontos) < 0.2) { anunciar('Sala pequena demais: desenhe de novo.'); return; }
    criar({ tipo: 'sala', pontos: pontos.slice(0, MAX_SALA), rotulo: '', sala: '' });
  }
  function criarCorredor(pontos) {
    if (!podeCriar()) { return; }
    if (pontos.length < 2 || comprimento(pontos) < 0.3) { anunciar('Corredor curto demais.'); return; }
    criar({ tipo: 'corredor', pontos: pontos.slice(0, MAX_CORREDOR), degrau: false });
  }
  function retangulo(a, b) { return [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]]; }

  function moverElemento(e, dx, dy) {
    if (e.pontos) { e.pontos = e.pontos.map(function (p) { return limitar([p[0] + dx, p[1] + dy]); }); } else { e.ponto = limitar([e.ponto[0] + dx, e.ponto[1] + dy]); }
  }
  function apagar() {
    var e = porId(E.sel);
    if (!e || !D.pode_editar) { return; }
    marcar();
    E.els = E.els.filter(function (x) { return x.id !== e.id; });
    E.sel = null;
    mudou();
    mostrarItem();
    anunciar(nomeTipo(e.tipo) + ' ' + e.id + ' apagada.');
  }
  function selecionar(id, centralizar) {
    E.sel = id;
    var e = porId(id);
    if (e && centralizar) { mostrarNaVista(e); }
    redesenhar();
    desenharLista();
    mostrarItem();
    if (e) { anunciar('Escolhido: ' + nomeItem(e) + '.'); }
  }
  function itemPerto(p, raio) {
    var melhor = null;
    E.els.forEach(function (e) {
      var d;
      if (e.ponto) { d = dist(p, e.ponto); } else if (e.tipo === 'sala' && dentro(p, e.pontos)) { d = 0.5; } else {
        d = Infinity;
        for (var i = 0; i < e.pontos.length - 1; i++) { d = Math.min(d, projetar(p, e.pontos[i], e.pontos[i + 1]).d); }
      }
      if (d <= raio && (!melhor || d < melhor[0])) { melhor = [d, e.id]; }
    });
    return melhor ? melhor[1] : null;
  }
  function dentro(p, poli) {
    var r = false;
    for (var i = 0, j = poli.length - 1; i < poli.length; j = i++) {
      var a = poli[i], b = poli[j];
      if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) { r = !r; }
    }
    return r;
  }

  // ------------------------------------------------------------------------------------------- desenho em andamento
  function acaoNoPonto(p) {
    var f = E.ferr, d = E.desenho;
    if (PONTUAIS[f]) { criarPonto(f, p); return; }
    if (f === 'sala') {
      if (d && d.tipo === 'sala' && !d.arrastando) {
        E.desenho = null;
        criarSala(retangulo(d.inicio, p));
        barraDesenho();
        return;
      }
      E.desenho = { tipo: 'sala', inicio: p, atual: p, arrastando: false };
      barraDesenho();
      desenharPrevia();
      anunciar('Primeiro canto em x ' + fmt(p[0]) + ', y ' + fmt(p[1]) + '. Leve o cursor ao canto oposto e aperte Enter.');
      return;
    }
    if (f === 'poligono' || f === 'corredor') {
      if (!d || d.tipo !== f) { d = E.desenho = { tipo: f, pontos: [] }; }
      var ult = d.pontos[d.pontos.length - 1];
      if (f === 'poligono' && d.pontos.length >= 3 && dist(p, d.pontos[0]) < Math.max(0.2, 10 * mpp())) { concluir(); return; }
      if (ult && dist(p, ult) < 0.05) { if (d.pontos.length >= (f === 'corredor' ? 2 : 3)) { concluir(); } return; }
      d.pontos.push(p);
      if (d.pontos.length >= (f === 'corredor' ? MAX_CORREDOR : MAX_SALA)) { concluir(); return; }
      barraDesenho();
      desenharPrevia();
      anunciar('Ponto ' + d.pontos.length + ' em x ' + fmt(p[0]) + ', y ' + fmt(p[1]) + '.');
    }
  }
  function concluir() {
    var d = E.desenho;
    E.desenho = null;
    if (d && d.tipo === 'poligono') { criarSala(d.pontos); } else if (d && d.tipo === 'corredor') { criarCorredor(d.pontos); }
    barraDesenho();
    desenharPrevia();
  }
  function cancelar() { E.desenho = null; barraDesenho(); desenharPrevia(); anunciar('Desenho cancelado.'); }
  function barraDesenho() {
    var barra = $('ed-barra-desenho'), txt = $('ed-barra-texto'), d = E.desenho;
    if (!barra) { return; }
    var mostrar = d && (d.pontos ? d.pontos.length > 0 : d.tipo === 'sala' && !d.arrastando);
    barra.hidden = !mostrar;
    if (!mostrar) { return; }
    if (d.tipo === 'sala') { txt.textContent = 'Sala: agora o canto oposto.'; } else {
      txt.textContent = (d.tipo === 'corredor' ? 'Corredor' : 'Sala') + ': ' + d.pontos.length + ' ponto(s).' +
        (d.tipo === 'corredor' ? ' Toque de novo no último ponto ou em Concluir.' : ' Feche no primeiro canto ou em Concluir.');
    }
    var botao = barra.querySelector('[data-acao="concluir"]');
    if (botao) { botao.disabled = d.tipo === 'sala' || d.pontos.length < (d.tipo === 'corredor' ? 2 : 3); }
  }

  // ------------------------------------------------------------------------------------------- ferramentas
  function escolherFerramenta(f) {
    if (!D.pode_editar && f !== 'selecionar') { return; }
    if (E.desenho) { concluir(); }
    E.ferr = f;
    raiz.querySelectorAll('[data-ferramenta]').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-ferramenta') === f ? 'true' : 'false'); });
    svg.classList.toggle('is-selecao', f === 'selecionar');
    var dica = $('ed-dica');
    if (dica) {
      dica.textContent = DICAS[f] || '';
      clearTimeout(E.esperaDica);                   // a dica some depois de alguns segundos (no celular ela cobre a planta)
      E.esperaDica = setTimeout(function () { dica.textContent = ''; }, 7000);
    }
    anunciar('Ferramenta: ' + (raiz.querySelector('[data-ferramenta="' + f + '"] span:nth-child(2)') || {}).textContent + '.');
  }

  // ------------------------------------------------------------------------------------------- ponteiro (mouse, toque, caneta)
  function coordenadas(p) {
    var c = $('ed-coordenadas');
    var onde = { canto: 'no canto', parede: 'na parede', corredor: 'na beira do corredor', grade: 'na grade' }[E.encaixeTipo];
    if (c) { c.textContent = 'x ' + fmt(p[0]) + ' m · y ' + fmt(p[1]) + ' m' + (onde ? ' · ' + onde : ''); }
  }
  svg.addEventListener('pointerdown', function (ev) {
    if (ev.pointerType === 'mouse' && ev.button !== 0) { return; }
    E.toques[ev.pointerId] = [ev.clientX, ev.clientY];
    if (Object.keys(E.toques).length === 2) {           // dois dedos: zoom, e o que estava começando para
      var ids = Object.keys(E.toques), a = E.toques[ids[0]], b = E.toques[ids[1]];
      E.pinca = { d: Math.hypot(b[0] - a[0], b[1] - a[1]), vista: copia(E.vista) };
      if (E.arrasto && E.arrasto.marcou) { desfazer(); E.refazer = []; atualizarBotoesHistorico(); }
      E.arrasto = null;
      if (E.desenho && E.desenho.arrastando) { E.desenho = null; desenharPrevia(); }
      return;
    }
    E.teclado = false;
    try { svg.focus({ preventScroll: true }); } catch (e) { svg.focus(); }
    try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* sem captura */ }
    var bruto = noPlano(ev.clientX, ev.clientY);
    var alvo = ev.target.closest ? ev.target.closest('[data-id], [data-vert], [data-borda]') : null;
    if (E.ferr === 'selecionar') {
      if (alvo && alvo.hasAttribute('data-borda') && D.pode_editar && E.sel) {
        E.arrasto = { tipo: 'borda', id: E.sel, borda: alvo.getAttribute('data-borda'), original: copia(porId(E.sel)), marcou: false };
      } else if (alvo && alvo.hasAttribute('data-vert') && D.pode_editar && E.sel) {
        E.arrasto = { tipo: 'vertice', id: E.sel, i: parseInt(alvo.getAttribute('data-vert'), 10), marcou: false };
      } else if (alvo && alvo.hasAttribute('data-id')) {
        var id = alvo.getAttribute('data-id');
        if (id !== E.sel) { selecionar(id); }
        if (D.pode_editar) { E.arrasto = { tipo: 'mover', id: id, inicio: bruto, original: copia(porId(id)), marcou: false }; }
      } else {
        if (E.sel) { selecionar(null); }
        E.arrasto = { tipo: 'pan', cliente: [ev.clientX, ev.clientY], vista: copia(E.vista), escala: mpp() };
      }
      return;
    }
    var p = encaixar(bruto, ev);
    if (E.ferr === 'sala' && !(E.desenho && E.desenho.tipo === 'sala' && !E.desenho.arrastando)) {
      E.desenho = { tipo: 'sala', inicio: p, atual: p, arrastando: true };
      desenharPrevia();
      return;
    }
    acaoNoPonto(p);
  });
  svg.addEventListener('pointermove', function (ev) {
    if (E.toques[ev.pointerId]) { E.toques[ev.pointerId] = [ev.clientX, ev.clientY]; }
    if (E.pinca && Object.keys(E.toques).length === 2) {
      var ids = Object.keys(E.toques), a = E.toques[ids[0]], b = E.toques[ids[1]];
      var d = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (d > 10) {
        var meio = noPlano((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        E.vista = copia(E.pinca.vista);
        aplicarVista();
        zoom(E.pinca.d / d, meio);
      }
      return;
    }
    var bruto = noPlano(ev.clientX, ev.clientY), x = E.arrasto;
    if (x && x.tipo === 'pan') {
      E.vista.x = x.vista.x - (ev.clientX - x.cliente[0]) * x.escala;
      E.vista.y = x.vista.y - (ev.clientY - x.cliente[1]) * x.escala;
      aplicarVista();
      return;
    }
    if (x && (x.tipo === 'mover' || x.tipo === 'vertice' || x.tipo === 'borda')) {
      var e = porId(x.id);
      if (!e) { E.arrasto = null; return; }
      if (!x.marcou) {
        if (x.tipo === 'mover' && dist(bruto, x.inicio) < 2.5 * mpp()) { return; }      // toque parado não move
        E.hist.push(JSON.stringify(E.els)); E.refazer = []; x.marcou = true; atualizarBotoesHistorico();
      }
      if (x.tipo === 'borda') {
        puxarBorda(e, x.original, x.borda, encaixar(bruto, ev, e.id, true));
        mostrarItem();
      } else if (x.tipo === 'vertice') {
        e.pontos[x.i] = encaixar(bruto, ev, e.id);
      } else if (e.ponto) {
        e.ponto = encaixar([x.original.ponto[0] + bruto[0] - x.inicio[0], x.original.ponto[1] + bruto[1] - x.inicio[1]], ev, e.id);
      } else {
        var dx = bruto[0] - x.inicio[0], dy = bruto[1] - x.inicio[1];
        if (E.encaixar && !ev.altKey) { dx = Math.round(dx / E.grade) * E.grade; dy = Math.round(dy / E.grade) * E.grade; }
        e.pontos = x.original.pontos.map(function (p) { return limitar([p[0] + dx, p[1] + dy]); });
      }
      coordenadas(e.ponto || e.pontos[x.i || 0]);
      redesenhar();
      return;
    }
    var p = E.ferr === 'selecionar' ? limitar(bruto) : encaixar(bruto, ev);
    coordenadas(p);
    if (E.desenho) {
      E.desenho.atual = p;
      desenharPrevia(p);
    }
  });
  function soltar(ev) {
    delete E.toques[ev.pointerId];
    if (E.pinca) { if (Object.keys(E.toques).length < 2) { E.pinca = null; } return; }
    var x = E.arrasto;
    E.arrasto = null;
    if (x && x.marcou) {
      var e = porId(x.id);
      mudou();
      mostrarItem();
      if (e) { anunciar(nomeItem(e) + (x.tipo === 'borda' ? ': ' + textoMedidas(e) + '.' : ' movida.')); }
    }
    var d = E.desenho;
    if (d && d.tipo === 'sala' && d.arrastando) {
      var fim = d.atual || d.inicio;
      if (Math.abs(fim[0] - d.inicio[0]) >= 0.3 && Math.abs(fim[1] - d.inicio[1]) >= 0.3) {
        E.desenho = null;
        criarSala(retangulo(d.inicio, fim));
      } else {
        d.arrastando = false;                      // toque sem arrastar: espera o segundo canto
      }
      barraDesenho();
      desenharPrevia();
    }
  }
  svg.addEventListener('pointerup', soltar);
  svg.addEventListener('pointercancel', soltar);
  svg.addEventListener('dblclick', function (ev) {
    if (E.desenho && E.desenho.pontos) { ev.preventDefault(); concluir(); }
  });
  svg.addEventListener('wheel', function (ev) {
    ev.preventDefault();
    zoom(ev.deltaY > 0 ? 1.15 : 1 / 1.15, noPlano(ev.clientX, ev.clientY));
  }, { passive: false });
  svg.addEventListener('focus', function () { desenharCursor(); });
  svg.addEventListener('blur', function () { limpar(gCursor); });

  // ------------------------------------------------------------------------------------------- teclado
  var SETAS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  function campoDeTexto(alvo) { return alvo && /^(INPUT|SELECT|TEXTAREA)$/.test(alvo.tagName); }
  raiz.addEventListener('keydown', function (ev) {
    var k = ev.key, noSvg = ev.target === svg;
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey) {
      var kl = k.toLowerCase();
      if (kl === 's') { ev.preventDefault(); salvar(); return; }
      if (campoDeTexto(ev.target)) { return; }
      if (kl === 'z') { ev.preventDefault(); if (ev.shiftKey) { refazerAcao(); } else { desfazer(); } return; }
      if (kl === 'y') { ev.preventDefault(); refazerAcao(); return; }
      return;
    }
    if (campoDeTexto(ev.target) || ev.altKey) { return; }
    if (noSvg && SETAS[k]) {
      ev.preventDefault();
      var e = porId(E.sel), comItem = E.ferr === 'selecionar' && e && D.pode_editar;
      // rodada 6: o item escolhido anda 10 cm (Shift: 1 m); o cursor, 50 cm (Shift: 10 cm)
      var passo = comItem ? (ev.shiftKey ? 1 : 0.1) : (ev.shiftKey ? 0.1 : 0.5), dx = SETAS[k][0] * passo, dy = SETAS[k][1] * passo;
      E.teclado = true;
      if (E.ferr === 'selecionar' && e && D.pode_editar) {
        if (Date.now() - E.ultimaTecla > 800) { marcar(); }
        E.ultimaTecla = Date.now();
        moverElemento(e, dx, dy);
        E.sujo = true;
        guardarNoAparelho();
        redesenhar();
        mostrarItem();
        var c = caixa(e);
        coordenadas([c.x0, c.y0]);
        clearTimeout(E.anuncioMover);
        E.anuncioMover = setTimeout(function () { anunciar(nomeItem(e) + ' em x ' + fmt(c.x0) + ' m, y ' + fmt(c.y0) + ' m.'); }, 400);
      } else {
        E.cursor = limitar([E.cursor[0] + dx, E.cursor[1] + dy]);
        if (E.cursor[0] < E.vista.x || E.cursor[0] > E.vista.x + E.vista.w || E.cursor[1] < E.vista.y || E.cursor[1] > E.vista.y + E.vista.h) {
          E.vista.x = E.cursor[0] - E.vista.w / 2; E.vista.y = E.cursor[1] - E.vista.h / 2; aplicarVista();
        }
        coordenadas(E.cursor);
        if (E.desenho) { E.desenho.atual = encaixar(E.cursor); desenharPrevia(E.desenho.atual); }
        desenharCursor();
        clearTimeout(E.anuncioCursor);
        E.anuncioCursor = setTimeout(function () {
          var perto = itemPerto(E.cursor, 0.6);
          anunciar('Cursor em x ' + fmt(E.cursor[0]) + ', y ' + fmt(E.cursor[1]) + (perto ? '. Perto de ' + nomeItem(porId(perto)) : '') + '.');
        }, 350);
      }
      return;
    }
    if (noSvg && k === 'Enter') {
      ev.preventDefault();
      E.teclado = true;
      if (ev.shiftKey) { concluir(); return; }
      if (E.ferr === 'selecionar') {
        var id = itemPerto(E.cursor, 1.0);
        selecionar(id);
        if (!id) { anunciar('Nenhum item no cursor.'); }
        return;
      }
      acaoNoPonto(encaixar(E.cursor));
      desenharCursor();
      return;
    }
    if (k === 'Escape') {
      if (E.desenho) { cancelar(); } else if (E.sel) { selecionar(null); }
      return;
    }
    if ((k === 'Delete' || k === 'Backspace') && noSvg) {
      ev.preventDefault();
      if (E.desenho && E.desenho.pontos && E.desenho.pontos.length) { E.desenho.pontos.pop(); barraDesenho(); desenharPrevia(); anunciar('Último ponto tirado.'); } else if (E.sel) { apagar(); }
      return;
    }
    if (noSvg && (k === '+' || k === '=')) { zoom(0.8); return; }
    if (noSvg && k === '-') { zoom(1.25); return; }
    if (noSvg && k === '0') { ajustar(); return; }
    var f = TECLAS[k.toLowerCase()];
    if (f && !ev.shiftKey && (noSvg || ev.target.closest('.guia-ferramentas'))) { ev.preventDefault(); escolherFerramenta(f); }
  });

  // ------------------------------------------------------------------------------------------- painel do item
  var campos = {
    rotulo: $('ed-rotulo'), sala: $('ed-sala'), grupo: $('ed-grupo'), acessivel: $('ed-acessivel'), principal: $('ed-principal'),
    degrau: $('ed-degrau'), codigo: $('ed-codigo'), x: $('ed-x'), y: $('ed-y'), largura: $('ed-largura'), comprimento: $('ed-comprimento'),
    numero: $('ed-numero'), capacidade: $('ed-capacidade')
  };
  var USA = {
    sala: ['rotulo', 'uso', 'classe', 'sala', 'acessivel', 'xy', 'medidas'], corredor: ['degrau', 'xy'], porta: ['xy'], entrada: ['rotulo', 'acessivel', 'principal', 'xy'],
    escada: ['grupo', 'xy'], rampa: ['grupo', 'xy'], elevador: ['grupo', 'xy'], banheiro: ['rotulo', 'acessivel', 'xy'], qr: ['codigo', 'xy']
  };
  function mostrarItem() {
    var e = porId(E.sel), vazio = $('ed-item-vazio'), caixaCampos = $('ed-item-campos');
    vazio.hidden = !!e;
    caixaCampos.hidden = !e;
    if (!e) { return; }
    var usa = USA[e.tipo] || [];
    raiz.querySelectorAll('#ed-item-campos [data-campo]').forEach(function (c) { c.hidden = usa.indexOf(c.getAttribute('data-campo')) < 0; });
    var resumo = nomeTipo(e.tipo) + ' ' + e.id;
    if (e.tipo === 'sala') { resumo += ' · ' + fmt(area(e.pontos)) + ' m²'; } else if (e.tipo === 'corredor') { resumo += ' · ' + fmt(comprimento(e.pontos)) + ' m'; }
    $('ed-item-resumo').textContent = resumo;
    if (document.activeElement !== campos.rotulo) { campos.rotulo.value = e.rotulo || ''; }
    campos.rotulo.placeholder = e.tipo === 'sala' && e.sala && salasCadastro[e.sala] ? salasCadastro[e.sala].nome : '';
    campos.sala.value = e.sala || '';
    if (document.activeElement !== campos.grupo) { campos.grupo.value = e.grupo || ''; }
    campos.acessivel.value = e.acessivel === true ? 'sim' : e.acessivel === false ? 'nao' : '';
    campos.principal.checked = !!e.principal;
    campos.degrau.checked = !!e.degrau;
    campos.codigo.value = e.codigo || '';
    if (e.tipo === 'sala') {
      var usoAtual = usoDaSala(e);
      raiz.querySelectorAll('input[name="ed-uso"]').forEach(function (r) { r.checked = r.value === usoAtual; r.disabled = !D.pode_editar; });
      if ($('ed-uso-atual')) { $('ed-uso-atual').textContent = USO_ROTULO[usoAtual] || usoAtual; }
      if (campos.numero && document.activeElement !== campos.numero) { campos.numero.value = e.numero || ''; }
      if (campos.capacidade && document.activeElement !== campos.capacidade) { campos.capacidade.value = e.capacidade === undefined || e.capacidade === null ? '' : String(e.capacidade); }
    }
    var c = e.ponto ? { x0: e.ponto[0], y0: e.ponto[1] } : caixa(e);
    if (document.activeElement !== campos.x) { campos.x.value = c.x0.toFixed(2); }
    if (document.activeElement !== campos.y) { campos.y.value = c.y0.toFixed(2); }
    if (e.tipo === 'sala') {
      if (document.activeElement !== campos.largura) { campos.largura.value = (c.x1 - c.x0).toFixed(2); }
      if (document.activeElement !== campos.comprimento) { campos.comprimento.value = (c.y1 - c.y0).toFixed(2); }
      $('ed-area').textContent = 'Área: ' + fmt2(area(e.pontos)) + ' m²';
    }
    Object.keys(campos).forEach(function (k) { if (campos[k]) { campos[k].disabled = !D.pode_editar; } });
  }
  function aoMudarCampo(nome, fazer) {
    var c = campos[nome];
    if (!c) { return; }
    c.addEventListener('focus', function () { E.campoMarcado = false; });
    var evento = (c.tagName === 'INPUT' && (c.type === 'text' || c.type === 'search' || !c.type || c.type === 'number')) ? 'input' : 'change';
    c.addEventListener(evento, function () {
      var e = porId(E.sel);
      if (!e || !D.pode_editar) { return; }
      if (!E.campoMarcado) { marcar(); E.campoMarcado = true; }
      fazer(e, c);
      if (nome === 'x' || nome === 'y' || nome === 'largura' || nome === 'comprimento') { mostrarItem(); }
      E.sujo = true;
      guardarNoAparelho();
      redesenhar();
      desenharLista();
      textoSalvo('Mudanças ainda não salvas no servidor.');
    });
    c.addEventListener('change', function () { E.campoMarcado = false; mostrarItem(); });
  }
  aoMudarCampo('rotulo', function (e, c) { e.rotulo = c.value.slice(0, 60); });
  aoMudarCampo('sala', function (e, c) { e.sala = c.value; });
  aoMudarCampo('grupo', function (e, c) { e.grupo = c.value.slice(0, 30); });
  aoMudarCampo('acessivel', function (e, c) { e.acessivel = c.value === 'sim' ? true : c.value === 'nao' ? false : null; });
  aoMudarCampo('principal', function (e, c) {
    e.principal = c.checked;
    if (c.checked) { E.els.forEach(function (x) { if (x.tipo === 'entrada' && x.id !== e.id) { x.principal = false; } }); }
  });
  aoMudarCampo('degrau', function (e, c) { e.degrau = c.checked; });
  aoMudarCampo('codigo', function (e, c) { e.codigo = c.value; });
  // rodada 6 (D3, classificar): número, capacidade e uso da sala
  aoMudarCampo('numero', function (e, c) { var v = c.value.trim().slice(0, 12); if (v) { e.numero = v; } else { delete e.numero; } });
  aoMudarCampo('capacidade', function (e, c) {
    var v = parseInt(c.value, 10);
    if (isNaN(v) || v < 0) { delete e.capacidade; } else { e.capacidade = Math.min(5000, v); }
  });
  var caixaUso = $('ed-uso');
  if (caixaUso) {
    caixaUso.addEventListener('change', function (ev) {
      var r = ev.target, e = porId(E.sel);
      if (!r || r.name !== 'ed-uso' || !e || e.tipo !== 'sala' || !D.pode_editar) { return; }
      marcar();
      e.uso = r.value;
      mudou();
      mostrarItem();
      anunciar('Uso: ' + (USO_ROTULO[r.value] || r.value) + '.');
    });
  }

  // ------------------------------------------------------------------------------------------- classificar várias (D3)
  function desenharVarias() {
    var ul = $('ed-varias-lista');
    if (!ul) { return; }
    E.varias = E.varias || {};
    Object.keys(E.varias).forEach(function (id) { var e = porId(id); if (!e || e.tipo !== 'sala') { delete E.varias[id]; } });
    limpar(ul);
    E.els.filter(function (e) { return e.tipo === 'sala'; }).sort(function (a, b) {
      return nomeSala(a).localeCompare(nomeSala(b), 'pt-BR', { numeric: true });
    }).forEach(function (e) {
      var li = document.createElement('li'), l = document.createElement('label'), cb = document.createElement('input'), s = document.createElement('span');
      l.className = 'check';
      cb.type = 'checkbox';
      cb.value = e.id;
      cb.checked = !!E.varias[e.id];
      cb.setAttribute('data-varias', e.id);
      s.textContent = nomeSala(e) + ' · ' + (USO_ROTULO[usoDaSala(e)] || usoDaSala(e));
      l.appendChild(cb);
      l.appendChild(document.createTextNode(' '));
      l.appendChild(s);
      li.appendChild(l);
      ul.appendChild(li);
    });
    contarVarias();
  }
  function contarVarias() {
    var n = Object.keys(E.varias || {}).length, b = $('ed-varias-aplicar'), t = $('ed-varias-texto');
    if (t) { t.textContent = 'Aplicar a ' + n + (n === 1 ? ' sala' : ' salas'); }
    if (b) { b.disabled = !n || !D.pode_editar; }
  }
  function aplicarVarias() {
    var ids = Object.keys(E.varias || {}).filter(porId);
    if (!ids.length || !D.pode_editar) { return; }
    var r = raiz.querySelector('input[name="ed-varias-uso"]:checked'), uso = r ? r.value : '';
    var ac = $('ed-varias-acessivel') ? $('ed-varias-acessivel').value : 'manter';
    if (!uso && ac === 'manter') { anunciar('Escolha um uso ou o acessível.'); return; }
    marcar();
    ids.forEach(function (id) {
      var e = porId(id);
      if (uso) { e.uso = uso; }
      if (ac !== 'manter') { e.acessivel = ac === 'sim' ? true : ac === 'nao' ? false : null; }
    });
    mudou();
    mostrarItem();
    anunciar((uso ? 'Uso ' + (USO_ROTULO[uso] || uso) : 'Acessível') + ' aplicado a ' + ids.length + (ids.length === 1 ? ' sala.' : ' salas.'));
  }
  var caixaVarias = $('ed-varias');
  if (caixaVarias) {
    caixaVarias.addEventListener('change', function (ev) {
      var cb = ev.target.closest('input[data-varias]');
      if (!cb) { return; }
      E.varias = E.varias || {};
      if (cb.checked) { E.varias[cb.value] = true; } else { delete E.varias[cb.value]; }
      contarVarias();
    });
    caixaVarias.addEventListener('click', function (ev) {
      var b = ev.target.closest('button[data-acao]');
      if (!b) { return; }
      var a = b.getAttribute('data-acao');
      if (a === 'varias-todas') {
        E.varias = {};
        E.els.forEach(function (e) { if (e.tipo === 'sala') { E.varias[e.id] = true; } });
        desenharVarias();
      } else if (a === 'varias-nenhuma') { E.varias = {}; desenharVarias(); } else if (a === 'varias-aplicar') { aplicarVarias(); }
    });
  }
  function moverPara(e, eixo, valor) {
    var v = parseFloat(String(valor).replace(',', '.'));
    if (isNaN(v)) { return; }
    var c = e.ponto ? { x0: e.ponto[0], y0: e.ponto[1] } : caixa(e);
    moverElemento(e, eixo === 'x' ? v - c.x0 : 0, eixo === 'y' ? v - c.y0 : 0);
  }
  aoMudarCampo('x', function (e, c) { moverPara(e, 'x', c.value); });
  aoMudarCampo('y', function (e, c) { moverPara(e, 'y', c.value); });
  aoMudarCampo('largura', function (e, c) { mudarMedida(e, 'largura', c.value); });
  aoMudarCampo('comprimento', function (e, c) { mudarMedida(e, 'comprimento', c.value); });

  // ------------------------------------------------------------------------------------------- listas
  function desenharLista() {
    var ul = $('ed-lista');
    if (!ul) { return; }
    limpar(ul);
    var lista = E.els.slice().sort(function (a, b) {
      return ORDEM.indexOf(a.tipo) - ORDEM.indexOf(b.tipo) || a.id.localeCompare(b.id, 'pt-BR', { numeric: true });
    });
    lista.forEach(function (e) {
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('data-id', e.id);
      if (e.id === E.sel) { b.setAttribute('aria-current', 'true'); }
      b.textContent = nomeItem(e);
      li.appendChild(b);
      ul.appendChild(li);
    });
    var total = $('ed-total');
    if (total) { total.textContent = E.els.length ? String(E.els.length) : 'nenhum ainda'; }
    desenharVarias();
    if (E.previa) { E.previa(); }               // D4: a prévia do andar acompanha o rascunho
  }
  $('ed-lista').addEventListener('click', function (ev) {
    var b = ev.target.closest('button[data-id]');
    if (!b) { return; }
    if (E.ferr !== 'selecionar') { escolherFerramenta('selecionar'); }      // escolher um item é para mexer nele
    selecionar(b.getAttribute('data-id'), true);
  });
  function desenharAvisos() {
    var ul = $('ed-avisos');
    limpar(ul);
    var lista = avisosVisiveis();
    if (!lista.length) {
      var li = document.createElement('li');
      li.className = 'small muted';
      li.textContent = E.els.length ? 'Nenhum aviso na última conferência.' : 'Comece pelos corredores e pela entrada.';
      ul.appendChild(li);
    }
    lista.forEach(function (a) {
      var li = document.createElement('li');
      if (a.regra) { li.className = 'is-medida'; li.setAttribute('data-regra', a.regra); }
      // decisão da coordenação (rodada 6): fora do contorno e sobreposição impedem publicar; a porta é só aviso
      if (a.regra === 'contorno' || a.regra === 'sobreposicao') {
        li.className += ' is-impede';
        var tag = document.createElement('span');
        tag.className = 'guia-tag-impede';
        tag.textContent = 'Impede publicar';
        li.appendChild(tag);
      }
      li.appendChild(document.createTextNode(a.texto + ' '));
      if (a.elem && porId(a.elem)) {
        var b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('data-id', a.elem);
        b.textContent = 'mostrar ' + a.elem;
        li.appendChild(b);
      }
      ul.appendChild(li);
    });
    desenharAvisosNaPlanta();
  }
  $('ed-avisos').addEventListener('click', function (ev) {
    var b = ev.target.closest('button[data-id]');
    if (!b) { return; }
    if (E.ferr !== 'selecionar') { escolherFerramenta('selecionar'); }
    selecionar(b.getAttribute('data-id'), true);
    svg.focus();
  });

  // ------------------------------------------------------------------------------------------- salvar e cópia no aparelho
  function textoSalvo(t) { var s = $('ed-salvo'); if (s && s.textContent !== t) { s.textContent = t; } }
  var esperaLocal = null;
  function guardarNoAparelho() {
    clearTimeout(esperaLocal);
    esperaLocal = setTimeout(function () {
      try { localStorage.setItem(CHAVE_LOCAL, JSON.stringify({ base: E.atualizado, quando: Date.now(), elementos: E.els })); } catch (e) { /* sem espaço */ }
    }, 400);
  }
  function esquecerNoAparelho() { clearTimeout(esperaLocal); try { localStorage.removeItem(CHAVE_LOCAL); } catch (e) { /* nada */ } }
  function salvar() {
    var botao = raiz.querySelector('[data-acao="salvar"]');
    if (!D.pode_editar || E.salvando) { return; }
    if (E.desenho) { concluir(); }
    E.salvando = true;
    if (botao) { botao.disabled = true; }
    textoSalvo('Salvando...');
    var corpo = { elementos: E.els, nota: $('ed-nota').value, fonte: $('ed-fonte').value, esperado: E.atualizado || '' };
    if (E.fundo) { corpo.fundo = { id: E.fundo.id, ajuste: E.fundo.ajuste }; }
    fetch(D.urls.salvar, {
      method: 'POST', credentials: 'same-origin', body: JSON.stringify(corpo),
      headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRF-Token': raiz.getAttribute('data-csrf') }
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) { return { ok: r.ok, status: r.status, d: d }; });
    }).then(function (res) {
      if (res.ok && res.d.ok) {
        E.atualizado = res.d.atualizado_em;
        E.sujo = false;
        E.avisos = res.d.avisos || [];
        esquecerNoAparelho();
        desenharAvisos();
        var sit = $('ed-situacao');
        if (sit) { sit.textContent = 'v' + res.d.versao + ' rascunho'; sit.className = 'badge badge-outline'; }
        textoSalvo('Salvo às ' + res.d.hora + ': versão ' + res.d.versao + ', rascunho. ' + (E.avisos.length ? E.avisos.length + ' aviso(s) na conferência.' : 'Nenhum aviso.'));
        anunciar('Rascunho salvo.');
      } else if (res.status === 400 && res.d.erro === undefined) {
        textoSalvo('O formulário expirou. Recarregue a página (o desenho fica guardado neste aparelho) e salve de novo.');
      } else if (res.status === 403) {
        textoSalvo('Sua sessão terminou ou sua conta não pode editar. Entre de novo em outra aba e salve aqui de novo (o desenho fica guardado neste aparelho).');
      } else {
        textoSalvo((res.d && res.d.erro) || ('Não deu para salvar (código ' + res.status + ').'));
      }
    }).catch(function () {
      textoSalvo('Sem conexão. O desenho continua guardado neste aparelho; tente salvar de novo quando o sinal voltar.');
    }).then(function () {
      E.salvando = false;
      if (botao) { botao.disabled = false; }
    });
  }
  function verCopiaNoAparelho() {
    var aviso = $('ed-recuperar');
    if (!aviso || !D.pode_editar) { return; }
    var guardado = null;
    try { guardado = JSON.parse(localStorage.getItem(CHAVE_LOCAL) || 'null'); } catch (e) { guardado = null; }
    if (!guardado || !guardado.elementos) { return; }
    if (guardado.base !== (D.atualizado_em || '') || JSON.stringify(guardado.elementos) === JSON.stringify(D.elementos || [])) {
      if (guardado.base !== (D.atualizado_em || '')) { esquecerNoAparelho(); }       // o servidor mudou depois da cópia: vale o servidor
      return;
    }
    aviso.hidden = false;
    aviso.querySelector('[data-acao="recuperar"]').addEventListener('click', function () {
      marcar();
      E.els = guardado.elementos;
      E.sel = null;
      mudou(); mostrarItem();
      aviso.hidden = true;
      anunciar('Desenho do aparelho recuperado. Salve para mandar ao servidor.');
    });
    aviso.querySelector('[data-acao="esquecer"]').addEventListener('click', function () { esquecerNoAparelho(); aviso.hidden = true; });
  }

  // ------------------------------------------------------------------------------------------- camadas (fundo e andar de baixo)
  function ligarFundo() {
    if (!E.fundo) { return; }
    var a = E.fundo.ajuste;
    var mapa = { 'ed-fundo-x': 'x', 'ed-fundo-y': 'y', 'ed-fundo-largura': 'largura', 'ed-fundo-rotacao': 'rotacao', 'ed-fundo-opacidade': 'opacidade' };
    Object.keys(mapa).forEach(function (id) {
      var c = $(id);
      if (!c) { return; }
      c.value = a[mapa[id]];
      c.disabled = !D.pode_editar;
      c.addEventListener('input', function () {
        var v = parseFloat(String(c.value).replace(',', '.'));
        if (isNaN(v)) { return; }
        a[mapa[id]] = v;
        E.sujo = true;
        desenharFundo();
        textoSalvo('Ajuste do fundo ainda não salvo.');
      });
    });
    var vis = $('ed-fundo-visivel');
    if (vis) {
      vis.checked = a.visivel;
      vis.addEventListener('change', function () { a.visivel = vis.checked; E.sujo = true; desenharFundo(); });
    }
  }
  var fantasma = $('ed-fantasma');
  if (fantasma) { fantasma.addEventListener('change', function () { E.fantasma = fantasma.checked; desenharFantasma(); }); }

  // ------------------------------------------------------------------------------------------- botões
  raiz.addEventListener('click', function (ev) {
    var b = ev.target.closest('button');
    if (!b || !raiz.contains(b)) { return; }
    if (b.hasAttribute('data-ferramenta')) { escolherFerramenta(b.getAttribute('data-ferramenta')); svg.focus(); return; }
    var z = b.getAttribute('data-zoom');
    if (z) { if (z === 'mais') { zoom(0.8); } else if (z === 'menos') { zoom(1.25); } else { ajustar(); } return; }
    var acao = b.getAttribute('data-acao');
    if (acao === 'desfazer') { desfazer(); } else if (acao === 'refazer') { refazerAcao(); } else if (acao === 'salvar') { salvar(); } else if (acao === 'apagar') { apagar(); svg.focus(); } else if (acao === 'girar') { girarSala(); } else if (acao === 'duplicar') { duplicarSala(); } else if (acao === 'dividir') { dividirSala(); } else if (acao === 'juntar') { juntarSala(); } else if (acao === 'concluir') { concluir(); svg.focus(); } else if (acao === 'cancelar') { cancelar(); svg.focus(); } else if (acao === 'fechar-item') { selecionar(null); svg.focus(); }  // D6: fecha a folha do item no celular
  });
  $('ed-encaixar').addEventListener('change', function (ev) { E.encaixar = ev.target.checked; });
  $('ed-grade-passo').addEventListener('change', function (ev) { E.grade = parseFloat(ev.target.value) || 0.25; });
  window.addEventListener('beforeunload', function (ev) { if (E.sujo) { ev.preventDefault(); ev.returnValue = ''; } });
  window.addEventListener('resize', function () { ajustarAltura(); redesenhar(); });

  // ------------------------------------------------------------------------------------------- prévia do andar (D4)
  // A prévia 3D usa montarAndar do maquete.js (parte M). O módulo (e o three.js) só entra na página quando a pessoa abre
  // "Ver o andar em 3D"; cada mudança do rascunho refaz a prévia (com uma espera curta). Sem WebGL: prévia 2D em SVG.
  var caixaPrevia = $('ed-previa-caixa');
  var PV = { vista: null, carregando: false, espera: null, sem3d: false };
  function andarDoRascunho() {
    return { elementos: JSON.parse(JSON.stringify(E.els)), contorno: D.contorno && D.contorno.length ? D.contorno : null };
  }
  function contarPrevia() { caixaPrevia.setAttribute('data-atualizacoes', String(parseInt(caixaPrevia.getAttribute('data-atualizacoes'), 10) + 1)); }
  function previa2d(texto) {
    var s = $('ed-previa-2d'), t = $('ed-previa-estado');
    if (texto && t) { t.textContent = texto; }
    $('ed-previa-canvas').hidden = true;
    s.hidden = false;
    caixaPrevia.setAttribute('data-modo', '2d');
    limpar(s);
    var b = [Infinity, Infinity, -Infinity, -Infinity];
    function cobrir(p) { b[0] = Math.min(b[0], p[0]); b[1] = Math.min(b[1], p[1]); b[2] = Math.max(b[2], p[0]); b[3] = Math.max(b[3], p[1]); }
    (D.contorno || []).forEach(function (anel) { anel.forEach(cobrir); });
    E.els.forEach(function (e) { (e.pontos || []).forEach(cobrir); });
    if (!isFinite(b[0])) { contarPrevia(); return; }
    s.setAttribute('viewBox', [b[0] - 1, b[1] - 1, b[2] - b[0] + 2, b[3] - b[1] + 2].map(function (n) { return n.toFixed(2); }).join(' '));
    (D.contorno || []).forEach(function (anel) { no('polygon', { points: pts(anel), fill: '#ffffff', stroke: '#4a4a68', 'stroke-width': '0.2' }, s); });
    E.els.forEach(function (e) {
      if (e.tipo === 'corredor' && e.pontos) { no('polyline', { points: pts(e.pontos), fill: 'none', stroke: '#c9c9d6', 'stroke-width': '1.2' }, s); }
    });
    E.els.forEach(function (e) {
      if (e.tipo === 'sala' && e.pontos) { no('polygon', { points: pts(e.pontos), fill: USO_COR[usoDaSala(e)] || '#eceef2', stroke: '#4a4a68', 'stroke-width': '0.12', 'data-uso': usoDaSala(e) }, s); }
    });
    contarPrevia();
  }
  function mostrar3d() {
    $('ed-previa-2d').hidden = true;
    $('ed-previa-canvas').hidden = false;
    caixaPrevia.setAttribute('data-modo', '3d');
    $('ed-previa-estado').textContent = 'Arraste para girar. A prévia acompanha o rascunho.';
  }
  E.previa = function () {
    if (!caixaPrevia || !caixaPrevia.open) { return; }
    clearTimeout(PV.espera);
    PV.espera = setTimeout(function () {
      if (PV.vista) { PV.vista.atualizar(andarDoRascunho()); contarPrevia(); } else if (PV.sem3d) { previa2d(); }
    }, 250);
  };
  function semTresD(texto) { PV.carregando = false; PV.sem3d = true; previa2d(texto); }
  function montarPrevia() {
    if (PV.vista || PV.sem3d || !window.plantaPrevia) { return; }
    PV.carregando = false;
    var canvas = $('ed-previa-canvas'), v = null;
    canvas.hidden = false;                                   // o canvas precisa de tamanho na hora de montar
    try { v = window.plantaPrevia.montarAndar(canvas, andarDoRascunho(), { usos: D.usos }); } catch (err) { v = null; }
    if (!v) { semTresD('Este navegador não mostra 3D: prévia em 2D.'); return; }
    PV.vista = v;
    mostrar3d();
    contarPrevia();
  }
  function abrirPrevia() {
    if (PV.vista || PV.sem3d) { E.previa(); return; }
    if (PV.carregando) { return; }
    if (window.plantaPrevia) { montarPrevia(); return; }
    PV.carregando = true;
    $('ed-previa-estado').textContent = 'Carregando a prévia 3D...';
    document.addEventListener('planta-previa:pronta', montarPrevia, { once: true });
    var sc = document.createElement('script');
    sc.type = 'module';
    sc.src = caixaPrevia.getAttribute('data-modulo');
    sc.addEventListener('error', function () { semTresD('A prévia 3D não carregou: prévia em 2D.'); });
    document.head.appendChild(sc);
    setTimeout(function () { if (PV.carregando) { semTresD('A prévia 3D demorou: prévia em 2D.'); } }, 15000);
  }
  if (caixaPrevia) {
    caixaPrevia.addEventListener('toggle', function () { if (caixaPrevia.open) { abrirPrevia(); } });
  }

  // ------------------------------------------------------------------------------------------- começo
  E.salvar = salvar;
  E.escolherFerramenta = escolherFerramenta;
  ajustarAltura();
  desenharFixa();
  desenharFundo();
  desenharFantasma();
  ajustar();
  desenharLista();
  desenharAvisos();
  mostrarItem();
  ligarFundo();
  escolherFerramenta(D.pode_editar && !E.els.length ? 'corredor' : 'selecionar');
  atualizarBotoesHistorico();
  verCopiaNoAparelho();
  textoSalvo(D.atualizado_em ? 'Rascunho carregado (salvo em ' + D.atualizado_em.slice(8, 10) + '/' + D.atualizado_em.slice(5, 7) + ' às ' +
    D.atualizado_em.slice(11, 16).replace(':', 'h') + ').' : (D.versao ? 'Mostrando a versão publicada. Salvar cria um rascunho novo.' : 'Andar vazio: comece pelos corredores.'));
})();
