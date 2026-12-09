/*! LASI Tour 1.1 (08/12/2026) · tour guiado e checklist "O que dá para ver" · sem dependências · MIT
 *
 * Funciona com CSP estrita (script-src 'self'; style-src 'self'): sem eval, sem handlers inline, sem <style> injetado;
 * posições só com element.style.setProperty. Passos em <script type="application/json" id="lasi-tour"> ou na URL de
 * data-tour-url no <html>. Começa com ?tour=<nome>, com [data-tour-iniciar="<nome>"] ou LasiTour.iniciar('<nome>').
 * 1.1: o balão mostra de quem é o tour ("Tour do estudante · 2 de 6"); botão "Ouvir" (voz do navegador, pt-BR), que
 * continua lendo os passos seguintes até "Parar"; ao concluir, se o tour tiver "proximos", um painel oferece os
 * outros pontos de vista. As chaves "mostra" (passo) e "mostrar" (raiz) são só para conferir a cobertura.
 * Veja LEIAME.md.
 */
(function () {
  'use strict';
  if (window.LasiTour) return;

  var raiz = document.documentElement;
  var ESTADO = 'lasi-tour-estado';
  var dados = null, tour = null, nomeTour = null, indice = -1, focoAntes = null;
  var el = {};            // elementos da interface, criados uma vez
  var alvoAtual = null, quadroPendente = false;
  var calmo = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var esperando = [];     // chamadas feitas antes de os dados carregarem
  var voz = 'speechSynthesis' in window && typeof window.SpeechSynthesisUtterance === 'function' ? window.speechSynthesis : null;
  var LENDO = 'lasi-tour-lendo';   // sessionStorage: a pessoa pediu para ouvir; os passos seguintes também são lidos

  function projeto() { return raiz.getAttribute('data-tour-projeto') || location.host; }
  function chave(sufixo) { return 'lasi-tour:' + projeto() + ':' + sufixo; }
  function ler(armazem, k) { try { return JSON.parse(armazem.getItem(k) || 'null'); } catch (e) { return null; } }
  function gravar(armazem, k, v) { try { armazem.setItem(k, JSON.stringify(v)); } catch (e) { /* modo privado */ } }
  function apagar(armazem, k) { try { armazem.removeItem(k); } catch (e) { /* nada */ } }
  function criar(tag, classe, texto) {
    var n = document.createElement(tag);
    if (classe) n.className = classe;
    if (texto) n.textContent = texto;
    return n;
  }
  function px(n, prop, v) { n.style.setProperty(prop, Math.round(v) + 'px'); }
  function celular() { return window.matchMedia('(max-width: 600px)').matches; }

  // ---------------------------------------------------------------- endereços
  function caminhoNormal(p) { return (p || '/').replace(/\/+$/, '') || '/'; }
  function semTour(busca) {
    var q = new URLSearchParams(busca || '');
    q.delete('tour');
    var s = q.toString();
    return s ? '?' + s : '';
  }
  function mesmaPagina(pagina) {
    if (!pagina) return true;
    var u = new URL(pagina, location.href);
    if (u.origin !== location.origin || caminhoNormal(u.pathname) !== caminhoNormal(location.pathname)) return false;
    return !u.search || semTour(u.search) === semTour(location.search);
  }

  // ---------------------------------------------------------------- dados
  function carregar(pronto) {
    if (dados) { pronto(); return; }
    var bloco = document.getElementById('lasi-tour');
    if (bloco) {
      try { dados = JSON.parse(bloco.textContent); } catch (e) { console.warn('LasiTour: JSON inválido em #lasi-tour', e); dados = {}; }
      pronto();
      return;
    }
    var url = raiz.getAttribute('data-tour-url');
    if (!url) { dados = {}; pronto(); return; }
    fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { console.warn('LasiTour: não deu para ler ' + url); return {}; })
      .then(function (j) { dados = j || {}; pronto(); });
  }

  // ---------------------------------------------------------------- interface
  function montar() {
    if (el.pop) return;
    el.fundo = criar('div', 'lasi-tour-fundo');
    el.recorte = criar('div', 'lasi-tour-recorte');
    el.pop = criar('div', 'lasi-tour-pop');
    el.pop.setAttribute('role', 'dialog');
    el.pop.setAttribute('aria-modal', 'false');
    el.pop.setAttribute('aria-labelledby', 'lasi-tour-titulo');
    el.pop.setAttribute('aria-describedby', 'lasi-tour-texto');
    el.pop.tabIndex = -1;
    var cab = criar('div', 'lt-cab');
    el.cont = criar('p', 'lt-contador');
    cab.appendChild(el.cont);
    if (voz) {
      el.ouvir = criar('button', 'lt-ouvir', 'Ouvir'); el.ouvir.type = 'button';
      el.ouvir.setAttribute('aria-pressed', 'false');
      el.ouvir.addEventListener('click', function () { alternarOuvir(); });
      cab.appendChild(el.ouvir);
    }
    el.titulo = criar('h2', 'lt-titulo'); el.titulo.id = 'lasi-tour-titulo';
    el.texto = criar('p', 'lt-texto'); el.texto.id = 'lasi-tour-texto';
    el.acao = criar('p', 'lt-acao');
    var botoes = criar('div', 'lt-botoes');
    el.sair = criar('button', 'lt-sair', 'Sair do tour'); el.sair.type = 'button';
    el.ant = criar('button', 'lt-ant', 'Anterior'); el.ant.type = 'button';
    el.prox = criar('button', 'lt-prox', 'Próximo'); el.prox.type = 'button';
    botoes.appendChild(el.sair); botoes.appendChild(el.ant); botoes.appendChild(el.prox);
    el.pop.appendChild(cab); el.pop.appendChild(el.titulo); el.pop.appendChild(el.texto);
    el.pop.appendChild(el.acao); el.pop.appendChild(botoes);
    el.vivo = criar('div', 'lasi-tour-sr');
    el.vivo.setAttribute('aria-live', 'polite');
    el.vivo.setAttribute('role', 'status');
    [el.fundo, el.recorte, el.pop].forEach(function (n) { n.hidden = true; document.body.appendChild(n); });
    document.body.appendChild(el.vivo);
    el.sair.addEventListener('click', function () { sair(); });
    el.ant.addEventListener('click', function () { anterior(); });
    el.prox.addEventListener('click', function () { proximo(); });
  }

  function visivel(n) {
    if (!n || !n.getClientRects().length) return false;
    var cs = getComputedStyle(n);
    if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    var r = n.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }

  function anunciar(t) {
    el.vivo.textContent = '';
    setTimeout(function () { el.vivo.textContent = t; }, 60);
  }

  function mostrar(i) {
    montar();
    indice = i;
    var passos = tour.passos || [], p = passos[i], n = passos.length;
    gravar(sessionStorage, ESTADO, { nome: nomeTour, passo: i });
    el.pop.setAttribute('data-passo', String(i + 1));
    pararFala();
    el.cont.textContent = (tour.titulo ? tour.titulo + ' · ' : '') + (i + 1) + ' de ' + n;
    el.ant.hidden = i === 0;
    alvoAtual = null;
    el.pop.removeAttribute('data-sem-alvo');
    el.pop.removeAttribute('data-outra-pagina');
    if (!mesmaPagina(p.pagina)) {
      // O passo fica em outra tela: avisa e leva até lá.
      el.titulo.textContent = p.titulo || 'Próxima tela';
      el.texto.textContent = 'Este passo fica em outra tela do sistema.';
      el.acao.hidden = true;
      el.prox.textContent = 'Ir para a próxima tela';
      el.pop.setAttribute('data-outra-pagina', p.pagina);
    } else {
      el.titulo.textContent = p.titulo || '';
      el.texto.textContent = p.texto || '';
      el.acao.textContent = p.acao || '';
      el.acao.hidden = !p.acao;
      var seguinte = passos[i + 1];
      el.prox.textContent = i === n - 1 ? 'Concluir' : (seguinte && !mesmaPagina(seguinte.pagina) ? 'Ir para a próxima tela' : 'Próximo');
      if (p.seletor) {
        var alvo = null;
        try { alvo = document.querySelector(p.seletor); } catch (e) { alvo = null; }
        if (visivel(alvo)) alvoAtual = alvo;
        else {
          console.warn('LasiTour: alvo do passo ' + (i + 1) + ' de "' + nomeTour + '" não encontrado ou escondido: ' + p.seletor);
          el.pop.setAttribute('data-sem-alvo', p.seletor);
        }
      }
    }
    el.fundo.hidden = false;
    el.pop.hidden = false;
    raiz.classList.add('lasi-tour-ativo');
    if (alvoAtual) {
      el.recorte.hidden = false;
      el.fundo.classList.add('com-recorte');
      rolarAte(alvoAtual);
    } else {
      el.recorte.hidden = true;
      el.fundo.classList.remove('com-recorte');
    }
    posicionar();
    el.pop.focus({ preventScroll: true });
    anunciar('Passo ' + (i + 1) + ' de ' + n + ': ' + el.titulo.textContent + '. ' + el.texto.textContent);
    marcarOuvir();
    if (lendo()) falar(el.titulo.textContent + '. ' + el.texto.textContent + (el.acao.hidden ? '' : ' ' + el.acao.textContent));
  }

  // ---------------------------------------------------------------- voz ("Ouvir"): só a voz do próprio navegador
  var vozBloqueada = false;        // o navegador recusou falar sem um toque nesta página (regra de reprodução automática)
  function lendo() { return !!voz && ler(sessionStorage, LENDO) === true; }
  function vozPt() {
    var lista = voz.getVoices ? voz.getVoices() : [];
    for (var k = 0; k < lista.length; k++) { if (/^pt(-|_)BR/i.test(lista[k].lang)) return lista[k]; }
    for (var j = 0; j < lista.length; j++) { if (/^pt/i.test(lista[j].lang)) return lista[j]; }
    return null;
  }
  function falar(texto) {
    if (!voz || !texto) return;
    try {
      voz.cancel();
      var u = new window.SpeechSynthesisUtterance(texto);
      u.lang = 'pt-BR';
      var v = vozPt();
      if (v) u.voice = v;
      u.rate = 0.95;
      u.addEventListener('error', function (e) {
        if (e && e.error === 'not-allowed') { vozBloqueada = true; marcarOuvir(); }
      });
      voz.speak(u);
    } catch (e) { /* sem voz neste navegador */ }
  }
  function pararFala() { if (voz) { try { voz.cancel(); } catch (e) { /* nada */ } } }
  function marcarOuvir() {
    if (!el.ouvir) return;
    var on = lendo() && !vozBloqueada;
    el.ouvir.textContent = on ? 'Parar de ouvir' : 'Ouvir';
    el.ouvir.setAttribute('aria-pressed', on ? 'true' : 'false');
  }
  function alternarOuvir() {
    if (vozBloqueada) {            // a leitura continua ligada; faltava só o toque nesta página
      vozBloqueada = false;
      gravar(sessionStorage, LENDO, true);
      falar(el.titulo.textContent + '. ' + el.texto.textContent + (el.acao.hidden ? '' : ' ' + el.acao.textContent));
    } else if (lendo()) { gravar(sessionStorage, LENDO, false); pararFala(); }
    else {
      gravar(sessionStorage, LENDO, true);
      falar(el.titulo.textContent + '. ' + el.texto.textContent + (el.acao.hidden ? '' : ' ' + el.acao.textContent));
    }
    marcarOuvir();
  }

  function rolarAte(alvo) {
    var r = alvo.getBoundingClientRect();
    var folga = celular() ? window.innerHeight * 0.45 : window.innerHeight;
    if (r.top < 70 || r.bottom > folga - 20) {
      var y = window.pageYOffset + r.top - (celular() ? 72 : Math.max(80, (window.innerHeight - r.height) / 2));
      window.scrollTo({ top: Math.max(0, y), behavior: calmo ? 'auto' : 'smooth' });
    }
    // acompanha a rolagem suave por um instante
    var fim = Date.now() + (calmo ? 50 : 700);
    (function segue() { posicionar(); if (Date.now() < fim) requestAnimationFrame(segue); })();
  }

  function posicionar() {
    if (!el.pop || el.pop.hidden) return;
    var vw = document.documentElement.clientWidth, vh = window.innerHeight, m = 12;
    var folha = celular();
    el.pop.classList.toggle('folha', folha);
    var r = null;
    if (alvoAtual) {
      if (!alvoAtual.isConnected) { alvoAtual = null; el.recorte.hidden = true; el.fundo.classList.remove('com-recorte'); }
      else {
        var b = alvoAtual.getBoundingClientRect(), f = 6;
        r = { left: b.left - f, top: b.top - f, width: b.width + 2 * f, height: b.height + 2 * f };
        px(el.recorte, 'left', r.left); px(el.recorte, 'top', r.top);
        px(el.recorte, 'width', r.width); px(el.recorte, 'height', r.height);
      }
    }
    ['left', 'top', 'right', 'bottom'].forEach(function (k) { el.pop.style.removeProperty(k); });
    el.pop.classList.remove('centro');
    if (folha) return;
    var w = el.pop.offsetWidth, h = el.pop.offsetHeight;
    if (!r) { el.pop.classList.add('centro'); px(el.pop, 'left', (vw - w) / 2); px(el.pop, 'top', Math.max(m, (vh - h) / 2)); return; }
    var p = tour.passos[indice].posicao || 'auto';
    var cabe = {
      bottom: vh - (r.top + r.height) >= h + m, top: r.top >= h + m,
      right: vw - (r.left + r.width) >= w + m, left: r.left >= w + m
    };
    if (p === 'auto' || !cabe[p]) p = cabe.bottom ? 'bottom' : cabe.top ? 'top' : cabe.right ? 'right' : cabe.left ? 'left' : 'sobre';
    var x, y;
    if (p === 'bottom' || p === 'top') {
      x = r.left + r.width / 2 - w / 2;
      y = p === 'bottom' ? r.top + r.height + m : r.top - h - m;
    } else if (p === 'left' || p === 'right') {
      x = p === 'right' ? r.left + r.width + m : r.left - w - m;
      y = r.top + r.height / 2 - h / 2;
    } else { x = vw - w - m; y = vh - h - m; }
    px(el.pop, 'left', Math.min(Math.max(m, x), vw - w - m));
    px(el.pop, 'top', Math.min(Math.max(m, y), vh - h - m));
  }

  function agenda() {
    if (quadroPendente) return;
    quadroPendente = true;
    requestAnimationFrame(function () { quadroPendente = false; posicionar(); });
  }

  // ---------------------------------------------------------------- navegação
  function irPara(i) {
    var p = tour.passos[i];
    if (!mesmaPagina(p.pagina)) {
      gravar(sessionStorage, ESTADO, { nome: nomeTour, passo: i });
      location.href = p.pagina;
      return;
    }
    mostrar(i);
  }

  function proximo() {
    if (!tour) return;
    var p = tour.passos[indice];
    if (el.pop.hasAttribute('data-outra-pagina')) { irPara(indice); return; }
    if (indice >= tour.passos.length - 1) { concluir(); return; }
    irPara(indice + 1);
  }

  function anterior() {
    if (!tour || indice <= 0) return;
    irPara(indice - 1);
  }

  function esconder() {
    raiz.classList.remove('lasi-tour-ativo');
    if (!el.pop) return;
    el.pop.hidden = true; el.fundo.hidden = true; el.recorte.hidden = true;
    alvoAtual = null;
  }

  function sair(motivo) {
    if (!tour) return;
    var nome = nomeTour;
    pararFala();
    if (motivo !== 'concluido') apagar(sessionStorage, LENDO);
    esconder();
    apagar(sessionStorage, ESTADO);
    tour = null; nomeTour = null; indice = -1;
    anunciar(motivo || 'Tour encerrado.');
    var volta = focoAntes && focoAntes.isConnected ? focoAntes : null;
    if (volta && volta.focus) volta.focus(); else if (document.body.focus) {
      var main = document.querySelector('main') || document.body;
      if (!main.hasAttribute('tabindex')) main.setAttribute('tabindex', '-1');
      main.focus({ preventScroll: true });
    }
    document.dispatchEvent(new CustomEvent('lasi-tour:fim', { detail: { nome: nome, concluido: motivo === 'concluido' } }));
  }

  function concluir() {
    gravar(localStorage, chave(nomeTour + ':concluido'), new Date().toISOString());
    var nome = nomeTour;
    var falava = lendo();
    sair('concluido');
    var titulo = (dados.tours[nome] || {}).titulo || nome;
    anunciar('Tour "' + titulo + '" concluído.');
    atualizarChecklist();
    var t = dados.tours[nome] || {};
    if ((t.proximos || []).length) mostrarFim(nome, falava);
    else apagar(sessionStorage, LENDO);
  }

  // ---------------------------------------------------------------- fim do tour: outros pontos de vista
  var fimPainel = null, fimGatilho = null;
  function fecharFim(devolve) {
    if (!fimPainel) return;
    fimPainel.remove(); fimPainel = null;
    apagar(sessionStorage, LENDO);
    pararFala();
    if (devolve && fimGatilho && fimGatilho.isConnected && fimGatilho.focus) fimGatilho.focus();
  }
  function mostrarFim(nome, falava) {
    var t = dados.tours[nome] || {};
    fecharFim(false);
    fimGatilho = document.activeElement;
    fimPainel = criar('div', 'lasi-tour-painel lasi-tour-fim' + (celular() ? ' folha' : ''));
    fimPainel.setAttribute('role', 'dialog'); fimPainel.setAttribute('aria-labelledby', 'lasi-tour-fim-titulo');
    fimPainel.tabIndex = -1;
    var cab = criar('div', 'lt-painel-cab');
    var tit = criar('div', 'lt-painel-tit');
    var h = criar('h2', '', 'Tour concluído'); h.id = 'lasi-tour-fim-titulo';
    tit.appendChild(h);
    tit.appendChild(criar('p', 'lt-painel-prog', t.titulo || nome));
    cab.appendChild(tit);
    var fechar = criar('button', 'lt-painel-fechar', 'Fechar'); fechar.type = 'button';
    fechar.addEventListener('click', function () { fecharFim(true); });
    cab.appendChild(fechar);
    fimPainel.appendChild(cab);
    var corpo = criar('div', 'lt-painel-corpo');
    corpo.appendChild(criar('h3', 'lt-grupo', t.proximosTitulo || 'Veja pelo olhar de outra pessoa'));
    var ul = criar('ul', 'lt-itens');
    t.proximos.forEach(function (p) {
      if (!p || !p.url) return;
      var u = new URL(p.url, location.href);
      if (u.origin !== location.origin) return;          // só endereços do próprio sistema
      var li = criar('li', ''), a = criar('a', 'lt-item lt-proximo');
      a.href = u.pathname + u.search + u.hash;
      a.appendChild(criar('span', 'lt-item-titulo', p.titulo || p.url));
      if (p.texto) a.appendChild(criar('span', 'lt-item-texto', p.texto));
      li.appendChild(a); ul.appendChild(li);
    });
    corpo.appendChild(ul);
    if ((dados.checklist || []).length) {
      var ver = criar('button', 'lt-recomecar', 'O que dá para ver'); ver.type = 'button';
      ver.addEventListener('click', function () { fecharFim(false); abrirChecklist(nome); });
      corpo.appendChild(ver);
    }
    fimPainel.appendChild(corpo);
    document.body.appendChild(fimPainel);
    fimPainel.focus();
    if (falava && voz) falar('Tour concluído. ' + (t.proximosTitulo || 'Veja pelo olhar de outra pessoa') + ': ' +
      t.proximos.map(function (p) { return p.titulo; }).join(', ') + '.');
  }

  function iniciar(nome, passo) {
    focoAntes = document.activeElement;
    carregar(function () {
      var t = (dados.tours || {})[nome];
      if (!t || !(t.passos || []).length) { console.warn('LasiTour: tour não encontrado: ' + nome); return; }
      tour = t; nomeTour = nome;
      gravar(localStorage, chave('ultimo'), nome);
      irPara(Math.min(Math.max(0, passo || 0), t.passos.length - 1));
    });
  }

  function continuar() {
    var e = ler(sessionStorage, ESTADO);
    if (!e || !e.nome) return false;
    carregar(function () {
      var t = (dados.tours || {})[e.nome];
      if (!t || !t.passos || !t.passos[e.passo]) { apagar(sessionStorage, ESTADO); return; }
      tour = t; nomeTour = e.nome;
      if (!focoAntes) focoAntes = document.activeElement;
      mostrar(e.passo);
    });
    return true;
  }

  function reiniciar(nome) {
    var n = nome || nomeTour || ler(localStorage, chave('ultimo'));
    if (tour) sair();
    if (n) iniciar(n, 0);
  }

  // ---------------------------------------------------------------- checklist "O que dá para ver"
  function listaChecklist(nome) {
    var t = nome && dados.tours && dados.tours[nome];
    if (t && t.checklist) return { chave: nome, grupos: t.checklist };
    return { chave: 'geral', grupos: dados.checklist || [] };
  }
  function itemVisto(item, vistos) {
    var u = new URL(item.url, location.href);
    var k = caminhoNormal(u.pathname) + semTour(u.search);
    return vistos.indexOf(k) >= 0 || (!u.search && vistos.some(function (v) { return v.split('?')[0] === k; }));
  }
  function registrarVisita() {
    var aqui = caminhoNormal(location.pathname) + semTour(location.search);
    var todas = [{ chave: 'geral', grupos: dados.checklist || [] }];
    Object.keys(dados.tours || {}).forEach(function (n) { if (dados.tours[n].checklist) todas.push({ chave: n, grupos: dados.tours[n].checklist }); });
    todas.forEach(function (c) {
      var usa = c.grupos.some(function (g) { return (g.itens || []).some(function (it) { return itemVisto(it, [aqui]); }); });
      if (!usa) return;
      var k = chave('visitas:' + c.chave), vistos = ler(localStorage, k) || [];
      if (vistos.indexOf(aqui) < 0) { vistos.push(aqui); gravar(localStorage, k, vistos); }
    });
  }
  function contar(c) {
    var vistos = ler(localStorage, chave('visitas:' + c.chave)) || [], total = 0, feitos = 0;
    c.grupos.forEach(function (g) { (g.itens || []).forEach(function (it) { total++; if (itemVisto(it, vistos)) feitos++; }); });
    return { total: total, feitos: feitos, vistos: vistos };
  }

  var SVGNS = 'http://www.w3.org/2000/svg';
  function anel(feitos, total) {
    var s = document.createElementNS(SVGNS, 'svg');
    s.setAttribute('viewBox', '0 0 44 44'); s.setAttribute('width', '44'); s.setAttribute('height', '44');
    s.setAttribute('aria-hidden', 'true'); s.setAttribute('class', 'lt-anel');
    var c = 2 * Math.PI * 18;
    [['lt-anel-fundo', c], ['lt-anel-valor', total ? c * feitos / total : 0]].forEach(function (par) {
      var k = document.createElementNS(SVGNS, 'circle');
      k.setAttribute('cx', '22'); k.setAttribute('cy', '22'); k.setAttribute('r', '18');
      k.setAttribute('class', par[0]);
      k.setAttribute('stroke-dasharray', par[1].toFixed(2) + ' ' + c.toFixed(2));
      s.appendChild(k);
    });
    return s;
  }

  var painel = null, gatilho = null;
  function abrirChecklist(nome, origem) {
    carregar(function () {
      var c = listaChecklist(nome || ler(localStorage, chave('ultimo')));
      if (!c.grupos.length) { console.warn('LasiTour: nenhum checklist nos dados'); return; }
      fecharChecklist(false);
      gatilho = origem || document.activeElement;
      var n = contar(c);
      painel = criar('div', 'lasi-tour-painel' + (celular() ? ' folha' : ''));
      painel.setAttribute('role', 'dialog'); painel.setAttribute('aria-labelledby', 'lasi-tour-painel-titulo');
      painel.tabIndex = -1;
      var cab = criar('div', 'lt-painel-cab');
      cab.appendChild(anel(n.feitos, n.total));
      var tit = criar('div', 'lt-painel-tit');
      var h = criar('h2', '', 'O que dá para ver'); h.id = 'lasi-tour-painel-titulo';
      tit.appendChild(h);
      tit.appendChild(criar('p', 'lt-painel-prog', n.feitos + ' de ' + n.total + ' vistos'));
      cab.appendChild(tit);
      var fechar = criar('button', 'lt-painel-fechar', 'Fechar'); fechar.type = 'button';
      fechar.addEventListener('click', function () { fecharChecklist(true); });
      cab.appendChild(fechar);
      painel.appendChild(cab);
      var corpo = criar('div', 'lt-painel-corpo');
      c.grupos.forEach(function (g) {
        corpo.appendChild(criar('h3', 'lt-grupo', g.grupo || ''));
        var ul = criar('ul', 'lt-itens');
        (g.itens || []).forEach(function (it) {
          var visto = itemVisto(it, n.vistos);
          var li = criar('li', visto ? 'visto' : '');
          var a = criar('a', 'lt-item'); a.href = it.url;
          var marca = criar('span', 'lt-marca'); marca.setAttribute('aria-hidden', 'true');
          a.appendChild(marca);
          a.appendChild(criar('span', 'lt-item-titulo', it.titulo || it.url));
          a.appendChild(criar('span', 'lasi-tour-sr', visto ? ' (já visto)' : ' (ainda não visto)'));
          li.appendChild(a); ul.appendChild(li);
        });
        corpo.appendChild(ul);
      });
      var t = nome && dados.tours && dados.tours[nome] ? nome : ler(localStorage, chave('ultimo'));
      if (t && dados.tours && dados.tours[t]) {
        var rec = criar('button', 'lt-recomecar', 'Fazer o tour de novo'); rec.type = 'button';
        rec.addEventListener('click', function () { fecharChecklist(false); reiniciar(t); });
        corpo.appendChild(rec);
      }
      painel.appendChild(corpo);
      document.body.appendChild(painel);
      if (gatilho && gatilho.setAttribute) gatilho.setAttribute('aria-expanded', 'true');
      painel.focus();
    });
  }
  function fecharChecklist(devolve) {
    if (!painel) return;
    painel.remove(); painel = null;
    if (gatilho && gatilho.setAttribute) gatilho.setAttribute('aria-expanded', 'false');
    if (devolve && gatilho && gatilho.focus) gatilho.focus();
  }
  function atualizarChecklist() {
    if (!dados) return;
    Array.prototype.forEach.call(document.querySelectorAll('[data-tour-checklist]'), function (b) {
      var c = listaChecklist(b.getAttribute('data-tour-checklist') || ler(localStorage, chave('ultimo')));
      var n = contar(c), alvo = b.querySelector('[data-tour-contagem]');
      if (alvo) alvo.textContent = n.feitos + ' de ' + n.total;
      b.setAttribute('aria-haspopup', 'dialog');
      if (!b.hasAttribute('aria-expanded')) b.setAttribute('aria-expanded', 'false');
    });
  }

  // ---------------------------------------------------------------- eventos
  document.addEventListener('click', function (ev) {
    var t = ev.target.closest ? ev.target.closest('[data-tour-iniciar], [data-tour-checklist]') : null;
    // o clique em "Concluir" (dentro do balão) é o que abre o painel do fim: não fecha na mesma hora
    if (fimPainel && !fimPainel.contains(ev.target) && !(el.pop && el.pop.contains(ev.target))) fecharFim(false);
    if (painel && !painel.contains(ev.target) && !(t && t.hasAttribute('data-tour-checklist'))) fecharChecklist(false);
    if (!t) return;
    ev.preventDefault();
    if (t.hasAttribute('data-tour-iniciar')) { fecharChecklist(false); if (tour) sair(); iniciar(t.getAttribute('data-tour-iniciar') || 'geral', 0); }
    else if (painel) fecharChecklist(true);
    else abrirChecklist(t.getAttribute('data-tour-checklist'), t);
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && painel) { ev.preventDefault(); fecharChecklist(true); return; }
    if (ev.key === 'Escape' && fimPainel) { ev.preventDefault(); fecharFim(true); return; }
    if (!tour || !el.pop || el.pop.hidden) return;
    var alvo = ev.target, campo = alvo && /^(INPUT|TEXTAREA|SELECT)$/.test(alvo.tagName) || (alvo && alvo.isContentEditable);
    if (ev.key === 'Escape') { ev.preventDefault(); sair(); }
    else if (!campo && ev.key === 'ArrowRight') { ev.preventDefault(); proximo(); }
    else if (!campo && ev.key === 'ArrowLeft') { ev.preventDefault(); anterior(); }
  });
  window.addEventListener('resize', agenda);
  window.addEventListener('scroll', agenda, { passive: true });

  function aoCarregar() {
    carregar(function () {
      registrarVisita();
      atualizarChecklist();
      var q = new URLSearchParams(location.search), pedido = q.get('tour');
      if (pedido) {
        q.delete('tour');
        var resto = q.toString();
        try { history.replaceState(history.state, '', location.pathname + (resto ? '?' + resto : '') + location.hash); } catch (e) { /* nada */ }
        iniciar(pedido, 0);
      } else {
        continuar();
      }
      esperando.forEach(function (f) { f(); });
      esperando = [];
    });
  }

  window.LasiTour = {
    versao: '1.1',
    iniciar: iniciar,
    continuar: continuar,
    sair: function () { sair(); },
    reiniciar: reiniciar,
    proximo: proximo,
    anterior: anterior,
    abrirChecklist: function (nome) { abrirChecklist(nome); },
    fecharChecklist: function () { fecharChecklist(true); },
    estado: function () { return tour ? { nome: nomeTour, passo: indice, total: tour.passos.length } : null; },
    dados: function () { return dados; },
    pronto: function (f) { if (dados) f(); else esperando.push(f); }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', aoCarregar);
  else aoCarregar();
})();
