/* Pacote B (Guia), refeito na rodada 5 (08/12/2026, agente Salas): plantas fáceis de ler em qualquer tela.
   - Visor de cada planta (.guia-planta-caixa): botões + e − e "Ampliar a planta" (tela cheia, com pinça, arrastar, roda
     do mouse e teclado: + − setas 0 Esc). O desenho "em pé" (prédio comprido girado) aparece no celular pelo CSS.
   - Rótulos: o que ficaria com menos de 13 px some e volta no zoom; o destino fica sempre legível. Ícones com pelo
     menos 24 px (entrada, escada, elevador, rampa, banheiro, QR) e número dos passos com pelo menos 22 px.
   - Na vista /interior/<prédio>: abas dos andares sem recarregar, cartão do passo a passo (setas do teclado também) e,
     no celular, o desenho começa recortado na rota (ou no destino, ou no "você está aqui").
   - window.GuiaPlanta: focar(caixa, retângulo largo, retângulo em pé), inteiro(caixa) e ajustar(caixa) para o ir.js.
   Sem JavaScript a planta aparece inteira, com todos os rótulos. */
(function () {
  'use strict';
  var MIN_ROTULO_PX = 13, MIN_ICONE_PX = 26, MIN_NUMERO_PX = 22;
  var reduzir = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.documentElement.classList.add('js-guia');

  function num(v) { return parseFloat(v); }
  function vbDe(svg) { return (svg.getAttribute('viewBox') || '0 0 1 1').split(/[\s,]+/).map(num); }
  function vbInicial(svg) {
    if (!svg.__vb0) { svg.__vb0 = [0, 0, num(svg.getAttribute('data-vb-w')) || vbDe(svg)[2], num(svg.getAttribute('data-vb-h')) || vbDe(svg)[3]]; }
    return svg.__vb0;
  }
  function visivel(el) { return !!(el && el.getClientRects().length); }
  function ativo(caixa) {
    var svgs = caixa.querySelectorAll('svg.guia-planta');
    for (var i = 0; i < svgs.length; i++) { if (visivel(svgs[i])) { return svgs[i]; } }
    return svgs[0] || null;
  }
  function escala(svg) {
    var vb = vbDe(svg), r = svg.getBoundingClientRect();
    if (!r.width || !vb[2]) { return 0; }
    return Math.min(r.width / vb[2], (r.height || r.width) / vb[3]);
  }

  // ------------------------------------------------------------------------------------- legibilidade
  // Tudo o que é marca (rótulo, ícone, seta, número do passo, alfinete, "você está aqui", norte e escala) fica com o
  // mesmo tamanho na tela em qualquer zoom; as salas e os corredores crescem com o zoom.
  var TAMANHOS_ROTULO = [16, 14, MIN_ROTULO_PX];
  function fixar(g, f) {
    // transform do servidor (translate/rotate) guardado em data-base + scale(f)
    var base = g.getAttribute('data-base');
    if (base === null) { base = g.getAttribute('transform') || ''; g.setAttribute('data-base', base); }
    g.setAttribute('transform', (base + ' scale(' + f.toFixed(4) + ')').trim());
  }
  function ajustarRotulo(t, k) {
    var destino = t.classList.contains('is-destino');
    var cx = num(t.getAttribute('data-cx')), cy = num(t.getAttribute('data-cy'));
    var w = num(t.getAttribute('data-w')), h = num(t.getAttribute('data-h')), n = num(t.getAttribute('data-n')) || 4;
    if (isNaN(cx) || isNaN(w)) {                       // desenho sem os dados novos: só esconde o que fica miúdo
      t.classList.toggle('is-miuda', !destino && (num(t.getAttribute('data-fs')) || 1) * k < MIN_ROTULO_PX - 0.5);
      return;
    }
    var spans = t.querySelectorAll('tspan'), linhas = spans.length || 1, f = null;
    for (var i = 0; i < TAMANHOS_ROTULO.length && f === null; i++) {
      var c = TAMANHOS_ROTULO[i] / k;
      if (0.56 * n * c <= 0.95 * w && (1.24 * linhas + 0.15) * c <= 0.92 * h) { f = c; }
    }
    if (f === null && destino) { f = 15 / k; }
    t.classList.toggle('is-miuda', f === null);
    if (f === null) { return; }
    t.setAttribute('font-size', f.toFixed(3));
    var y0 = destino ? cy + f * 1.5 : cy - (linhas - 1) * f * 0.62 + f * 0.35;     // destino: o nome logo abaixo do alfinete
    for (var j = 0; j < spans.length; j++) {
      spans[j].setAttribute('x', cx.toFixed(2));
      spans[j].setAttribute('y', (y0 + j * f * 1.24).toFixed(3));
    }
  }
  function area(svg, k) {
    // parte do desenho que aparece na caixa (o preserveAspectRatio "meet" pode mostrar além do viewBox)
    var vb = vbDe(svg), r = svg.getBoundingClientRect();
    var W = r.width / k, H = r.height / k;
    return [vb[0] + vb[2] / 2 - W / 2, vb[1] + vb[3] / 2 - H / 2, W, H];
  }
  function ajustarIcones(svg, k) {
    var icones = Array.prototype.slice.call(svg.querySelectorAll('.guia-ponto[data-x]'));
    function prioridade(g) { var p = num(g.getAttribute('data-p')); return isNaN(p) ? 9 : p; }
    icones.sort(function (a, b) { return prioridade(a) - prioridade(b); });
    var postos = [], raio = 15 / k;                  // círculo de 30 px na tela
    icones.forEach(function (g) {
      var x = num(g.getAttribute('data-x')), y = num(g.getAttribute('data-y'));
      var livre = postos.every(function (p) { return Math.hypot(p[0] - x, p[1] - y) >= raio * 1.85; });
      g.classList.toggle('is-escondido', !livre);
      if (livre) { postos.push([x, y]); }
      var ic = g.querySelector('.guia-icone');
      if (ic) { ic.setAttribute('transform', 'scale(' + (30 / (1.24 * (num(ic.getAttribute('data-tam')) || 1) * k)).toFixed(4) + ')'); }
    });
  }
  function ajustarSvg(svg) {
    var k = escala(svg);
    if (!k) { return; }
    svg.querySelectorAll('text.guia-rotulo').forEach(function (t) { ajustarRotulo(t, k); });
    svg.querySelectorAll('text.ir-campus-codigo').forEach(function (t) {
      var destino = t.classList.contains('is-destino');
      t.setAttribute('font-size', ((destino ? 17 : 13) / k).toFixed(3));
    });
    ajustarIcones(svg, k);
    svg.querySelectorAll('.guia-rota-seta').forEach(function (s) { fixar(s, 13 / ((num(s.getAttribute('data-tam')) || 1) * k)); });
    svg.querySelectorAll('.guia-passo-num').forEach(function (g) {
      var c = g.querySelector('circle');
      fixar(g, Math.max(MIN_NUMERO_PX, 24) / (2 * (c ? num(c.getAttribute('r')) : 1) * k));
    });
    svg.querySelectorAll('.guia-alfinete').forEach(function (g) { fixar(g, 38 / ((num(g.getAttribute('data-tam')) || 1) * k)); });
    svg.querySelectorAll('.guia-aqui, .guia-rota-inicio, .guia-rota-fim').forEach(function (g) {
      if (g.hasAttribute('data-tam')) { fixar(g, 18 / (num(g.getAttribute('data-tam')) * k)); }
    });
    var vis = area(svg, k);
    var norte = svg.querySelector('.guia-norte');
    if (norte && norte.hasAttribute('data-tam')) {      // rosa do norte no canto de cima, à direita, com 56 px
      norte.setAttribute('transform', 'translate(' + (vis[0] + vis[2] - 42 / k).toFixed(2) + ' ' + (vis[1] + 42 / k).toFixed(2) + ') scale(' +
        (56 / (num(norte.getAttribute('data-tam')) * k)).toFixed(4) + ')');
    }
    var escalaG = svg.querySelector('.guia-escala');
    if (escalaG) {
      var metros = [1, 2, 5, 10, 20, 50, 100, 200, 500].filter(function (m) { return m * k >= 44 && m * k <= 130; })[0] || 10;
      var x = vis[0] + 12 / k, y = vis[1] + vis[3] - 12 / k;
      var linha = escalaG.querySelector('path'), rot = escalaG.querySelector('text');
      if (linha) { linha.setAttribute('d', 'M' + x.toFixed(2) + ' ' + y.toFixed(2) + ' h' + metros); }
      if (rot) {
        rot.setAttribute('x', (x + metros / 2).toFixed(2));
        rot.setAttribute('y', (y - 6 / k).toFixed(2));
        rot.setAttribute('font-size', (13 / k).toFixed(3));
        rot.textContent = metros + ' m';
      }
    }
  }
  function ajustar(caixa) { caixa.querySelectorAll('svg.guia-planta').forEach(ajustarSvg); }

  // ------------------------------------------------------------------------------------- viewBox
  function aplicar(svg, vb, animar) {
    var vb0 = vbInicial(svg);
    var w = Math.max(4, Math.min(vb[2], vb0[2] * 1.5)), h = Math.max(4, Math.min(vb[3], vb0[3] * 1.5));
    var x = Math.max(vb0[0] - w * 0.25, Math.min(vb[0], vb0[0] + vb0[2] - w * 0.75));
    var y = Math.max(vb0[1] - h * 0.25, Math.min(vb[1], vb0[1] + vb0[3] - h * 0.75));
    var final = [x, y, w, h];
    if (!animar || reduzir || !window.requestAnimationFrame) {
      svg.setAttribute('viewBox', final.map(function (v) { return v.toFixed(2); }).join(' '));
      ajustarSvg(svg);
      return;
    }
    var de = vbDe(svg), t0 = null;
    function passo(t) {
      if (t0 === null) { t0 = t; }
      var f = Math.min(1, (t - t0) / 280), e = 1 - Math.pow(1 - f, 3);
      svg.setAttribute('viewBox', de.map(function (v, i) { return (v + (final[i] - v) * e).toFixed(2); }).join(' '));
      if (f < 1) { requestAnimationFrame(passo); } else { ajustarSvg(svg); }
    }
    requestAnimationFrame(passo);
  }
  function encaixar(svg, ret) {
    // o retângulo pedido, aumentado para a proporção da caixa (preserveAspectRatio meet)
    var r = svg.getBoundingClientRect();
    var prop = r.width && r.height ? r.width / r.height : 1.4;
    var w = ret[2], h = ret[3];
    if (w / h < prop) { w = h * prop; } else { h = w / prop; }
    return [ret[0] - (w - ret[2]) / 2, ret[1] - (h - ret[3]) / 2, w, h];
  }
  function focar(caixa, ret, retEmPe, animar) {
    caixa.querySelectorAll('svg.guia-planta').forEach(function (svg) {
      var r = svg.classList.contains('guia-planta-em-pe') ? retEmPe : ret;
      if (r) { aplicar(svg, encaixar(svg, r), animar !== false && visivel(svg)); } else { inteiro1(svg); }
    });
  }
  function inteiro1(svg) { svg.setAttribute('viewBox', vbInicial(svg).join(' ')); ajustarSvg(svg); }
  function inteiro(caixa) { caixa.querySelectorAll('svg.guia-planta').forEach(inteiro1); }
  function zoom(caixa, fator, cx, cy) {
    var svg = ativo(caixa);
    if (!svg) { return; }
    var vb = vbDe(svg);
    var px = cx === undefined ? vb[0] + vb[2] / 2 : cx, py = cy === undefined ? vb[1] + vb[3] / 2 : cy;
    var w = vb[2] / fator, h = vb[3] / fator;
    aplicar(svg, [px - (px - vb[0]) / fator, py - (py - vb[1]) / fator, w, h], false);
  }
  function mover(caixa, dx, dy) {
    var svg = ativo(caixa);
    if (!svg) { return; }
    var vb = vbDe(svg);
    aplicar(svg, [vb[0] + dx * vb[2], vb[1] + dy * vb[3], vb[2], vb[3]], false);
  }

  // ------------------------------------------------------------------------------------- botões e gestos
  function botao(rotulo, classe, texto) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn btn-secondary btn-sm ' + classe;
    b.setAttribute('aria-label', rotulo);
    b.textContent = texto || rotulo;
    return b;
  }
  function montarVisor(caixa) {
    if (caixa.__visor) { return; }
    if (caixa.classList.contains('sem-visor')) { caixa.__visor = true; ajustar(caixa); return; }   // mapa pequeno: só legível
    caixa.__visor = true;
    caixa.setAttribute('tabindex', '0');
    if (!caixa.getAttribute('aria-label')) { caixa.setAttribute('aria-label', 'Planta. Use + e − para ampliar e as setas para mover.'); }
    var barra = document.createElement('div');
    barra.className = 'guia-visor-botoes';
    var mais = botao('Aproximar', 'guia-mais', '+'), menos = botao('Afastar', 'guia-menos', '−');
    var tudo = botao('Ver a planta inteira', 'guia-tudo', 'Inteira');
    var ampliar = botao('Ampliar a planta', 'guia-ampliar');
    ampliar.setAttribute('aria-pressed', 'false');
    barra.appendChild(menos); barra.appendChild(mais); barra.appendChild(tudo); barra.appendChild(ampliar);
    caixa.insertAdjacentElement('afterend', barra);
    mais.addEventListener('click', function () { zoom(caixa, 1.5); });
    menos.addEventListener('click', function () { zoom(caixa, 1 / 1.5); });
    tudo.addEventListener('click', function () { inteiro(caixa); });
    var voltarFoco = null;
    function fechar() {
      caixa.classList.remove('is-ampliada');
      barra.classList.remove('is-ampliada');
      document.documentElement.classList.remove('guia-tela-cheia');
      ampliar.setAttribute('aria-pressed', 'false');
      ampliar.textContent = 'Ampliar a planta';
      ajustar(caixa);
      if (voltarFoco) { voltarFoco.focus(); voltarFoco = null; }
    }
    ampliar.addEventListener('click', function () {
      if (caixa.classList.contains('is-ampliada')) { fechar(); return; }
      voltarFoco = ampliar;
      caixa.classList.add('is-ampliada');
      barra.classList.add('is-ampliada');
      document.documentElement.classList.add('guia-tela-cheia');
      ampliar.setAttribute('aria-pressed', 'true');
      ampliar.textContent = 'Fechar';
      ajustar(caixa);
      caixa.focus({ preventScroll: true });
    });
    // Esc fecha a tela cheia de qualquer lugar (o foco pode estar nos botões + e −, fora da caixa)
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && caixa.classList.contains('is-ampliada')) { fechar(); ev.preventDefault(); }
    });
    caixa.addEventListener('keydown', function (ev) {
      var k = ev.key;
      if (k === '+' || k === '=') { zoom(caixa, 1.4); } else if (k === '-' || k === '_') { zoom(caixa, 1 / 1.4); } else if (k === '0') { inteiro(caixa); } else if (k === 'Escape' && caixa.classList.contains('is-ampliada')) { fechar(); } else if (k === 'ArrowLeft' && !ev.altKey) { mover(caixa, -0.15, 0); } else if (k === 'ArrowRight' && !ev.altKey) { mover(caixa, 0.15, 0); } else if (k === 'ArrowUp') { mover(caixa, 0, -0.15); } else if (k === 'ArrowDown') { mover(caixa, 0, 0.15); } else { return; }
      ev.preventDefault();
      ev.stopPropagation();
    });
    // arrastar e pinça (no celular só na tela cheia: fora dela o dedo rola a página)
    var toques = {}, inicio = null;
    function pontoNoSvg(svg, x, y) {
      var r = svg.getBoundingClientRect(), vb = vbDe(svg), k = escala(svg) || 1;
      var ox = (r.width - vb[2] * k) / 2, oy = (r.height - vb[3] * k) / 2;
      return [vb[0] + (x - r.left - ox) / k, vb[1] + (y - r.top - oy) / k];
    }
    caixa.addEventListener('pointerdown', function (ev) {
      if (ev.pointerType === 'touch' && !caixa.classList.contains('is-ampliada')) { return; }
      if (ev.target.closest && ev.target.closest('a')) { return; }
      toques[ev.pointerId] = [ev.clientX, ev.clientY];
      var svg = ativo(caixa);
      inicio = svg ? { vb: vbDe(svg), toques: JSON.parse(JSON.stringify(toques)) } : null;
      if (caixa.setPointerCapture) { try { caixa.setPointerCapture(ev.pointerId); } catch (e) { /* sem captura */ } }
    });
    caixa.addEventListener('pointermove', function (ev) {
      if (!(ev.pointerId in toques) || !inicio) { return; }
      toques[ev.pointerId] = [ev.clientX, ev.clientY];
      var svg = ativo(caixa), k = escala(svg) || 1, ids = Object.keys(toques);
      if (ids.length === 1) {
        var a = inicio.toques[ids[0]] || toques[ids[0]];
        aplicar(svg, [inicio.vb[0] - (toques[ids[0]][0] - a[0]) / k, inicio.vb[1] - (toques[ids[0]][1] - a[1]) / k, inicio.vb[2], inicio.vb[3]], false);
      } else if (ids.length === 2 && inicio.toques[ids[0]] && inicio.toques[ids[1]]) {
        var d0 = Math.hypot(inicio.toques[ids[0]][0] - inicio.toques[ids[1]][0], inicio.toques[ids[0]][1] - inicio.toques[ids[1]][1]) || 1;
        var d1 = Math.hypot(toques[ids[0]][0] - toques[ids[1]][0], toques[ids[0]][1] - toques[ids[1]][1]) || 1;
        var f = d1 / d0, cx = (toques[ids[0]][0] + toques[ids[1]][0]) / 2, cy = (toques[ids[0]][1] + toques[ids[1]][1]) / 2;
        svg.setAttribute('viewBox', inicio.vb.join(' '));
        var p = pontoNoSvg(svg, cx, cy);
        aplicar(svg, [p[0] - (p[0] - inicio.vb[0]) / f, p[1] - (p[1] - inicio.vb[1]) / f, inicio.vb[2] / f, inicio.vb[3] / f], false);
      }
      ev.preventDefault();
    });
    function soltar(ev) { delete toques[ev.pointerId]; var svg = ativo(caixa); inicio = svg ? { vb: vbDe(svg), toques: JSON.parse(JSON.stringify(toques)) } : null; }
    caixa.addEventListener('pointerup', soltar);
    caixa.addEventListener('pointercancel', soltar);
    caixa.addEventListener('wheel', function (ev) {
      if (!caixa.classList.contains('is-ampliada') && !ev.ctrlKey) { return; }
      var svg = ativo(caixa);
      if (!svg) { return; }
      var p = pontoNoSvg(svg, ev.clientX, ev.clientY);
      zoom(caixa, ev.deltaY < 0 ? 1.2 : 1 / 1.2, p[0], p[1]);
      ev.preventDefault();
    }, { passive: false });
    ajustar(caixa);
  }

  var caixas = document.querySelectorAll('.guia-planta-caixa');
  caixas.forEach(montarVisor);
  var espera = null;
  window.addEventListener('resize', function () {
    clearTimeout(espera);
    espera = setTimeout(function () { caixas.forEach(ajustar); }, 150);
  });
  window.GuiaPlanta = { focar: focar, inteiro: inteiro, ajustar: ajustar, ativo: ativo };

  // ------------------------------------------------------------------------------------- vista /interior/<prédio>
  var bruto = document.getElementById('guia-dados');
  if (!bruto) { return; }
  var D = JSON.parse(bruto.textContent);
  var modelos = document.getElementById('guia-modelos-setas');
  var abas = document.querySelectorAll('[data-guia-abas] [data-andar]');
  var secoes = document.querySelectorAll('.guia-andar[data-andar]');
  var atual = 0;

  function mostrarAndar(andar, foco) {
    if (secoes.length < 2) { return; }
    var achou = false;
    secoes.forEach(function (s) { var sim = String(s.getAttribute('data-andar')) === String(andar); s.hidden = !sim; achou = achou || sim; });
    if (!achou) { secoes.forEach(function (s, i) { s.hidden = i !== 0; }); }
    abas.forEach(function (a) {
      var sim = String(a.getAttribute('data-andar')) === String(andar);
      a.classList.toggle('is-active', sim);
      if (sim) { a.setAttribute('aria-current', 'true'); } else { a.removeAttribute('aria-current'); }
      if (sim && foco) { a.focus(); }
    });
    secoes.forEach(function (s) { if (!s.hidden) { s.querySelectorAll('.guia-planta-caixa').forEach(ajustar); } });
  }
  abas.forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      mostrarAndar(a.getAttribute('data-andar'));
      if (window.history && history.replaceState) { history.replaceState(null, '', a.getAttribute('href')); }
    });
  });
  mostrarAndar(D.andar);

  // no celular, o desenho começa recortado no que importa: a rota, o destino ou o "você está aqui"
  function recortar(secao) {
    if (window.innerWidth > 700) { return; }
    secao.querySelectorAll('.guia-planta-caixa').forEach(function (caixa) {
      caixa.querySelectorAll('svg.guia-planta').forEach(function (svg) {
        var alvos = svg.querySelectorAll('.guia-rota-linha, .guia-sala.is-destino, .guia-aqui');
        if (!alvos.length || !svg.getBBox) { return; }
        var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
        alvos.forEach(function (el) {
          try { var b = el.getBBox(); x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height); } catch (e) { /* oculto */ }
        });
        if (!isFinite(x0)) { return; }
        var m = 6;
        aplicar(svg, encaixar(svg, [x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m]), false);
      });
    });
  }
  secoes.forEach(function (s) { if (!s.hidden) { recortar(s); } });

  // ------------------------------------------------------------------------------------- passo a passo
  var passos = D.passos || [];
  var cartao = document.getElementById('guia-cartao');
  if (!cartao || !passos.length) { return; }
  var seta = document.getElementById('guia-cartao-seta');
  var el = {
    metros: document.getElementById('guia-cartao-metros'), instrucao: document.getElementById('guia-cartao-instrucao'),
    detalhe: document.getElementById('guia-cartao-detalhe'), contador: document.getElementById('guia-cartao-contador'),
    anterior: document.getElementById('guia-anterior'), proximo: document.getElementById('guia-proximo')
  };
  cartao.querySelectorAll('.so-js').forEach(function (n) { n.hidden = false; });
  var lista = document.querySelectorAll('#guia-passos > li');
  var total = cartao.getAttribute('data-metros');

  function trocarSeta(tipo) {
    if (!seta || !modelos || seta.getAttribute('data-seta') === tipo) { return; }
    var novo = modelos.content.querySelector('[data-seta="' + tipo + '"]');
    if (!novo) { return; }
    seta.querySelector('.guia-seta-giro').innerHTML = novo.querySelector('.guia-seta-giro').innerHTML;
    seta.setAttribute('data-seta', tipo);
  }

  function mostrar(k) {
    atual = Math.max(0, Math.min(passos.length - 1, k));
    var p = passos[atual];
    trocarSeta(p.seta);
    el.metros.textContent = p.metros ? p.metros + ' m' : '';
    el.instrucao.textContent = p.texto;
    el.detalhe.textContent = p.detalhe || '';
    el.contador.textContent = 'Passo ' + (atual + 1) + ' de ' + passos.length + (total ? ' · ' + total + ' m no total' : '');
    el.anterior.disabled = atual === 0;
    el.proximo.disabled = atual === passos.length - 1;
    lista.forEach(function (li, i) {
      li.classList.toggle('is-atual', i === atual);
      if (i === atual) { li.setAttribute('aria-current', 'step'); } else { li.removeAttribute('aria-current'); }
    });
    document.querySelectorAll('.guia-rota-linha, .guia-rota-seta, .guia-passo-num').forEach(function (l) {
      l.classList.toggle('is-atual', String(l.getAttribute('data-passo')) === String(atual));
    });
    if (p.andar !== null && p.andar !== undefined) { mostrarAndar(p.andar); }
  }
  el.anterior.addEventListener('click', function () { mostrar(atual - 1); });
  el.proximo.addEventListener('click', function () { mostrar(atual + 1); });
  cartao.addEventListener('keydown', function (ev) {
    if (ev.key === 'ArrowRight') { mostrar(atual + 1); ev.preventDefault(); }
    if (ev.key === 'ArrowLeft') { mostrar(atual - 1); ev.preventDefault(); }
  });
  lista.forEach(function (li, i) {
    li.addEventListener('click', function () { mostrar(i); cartao.scrollIntoView({ block: 'nearest' }); });
  });
  mostrar(0);
})();
