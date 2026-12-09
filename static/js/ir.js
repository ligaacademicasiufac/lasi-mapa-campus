/* Rodada 5 (08/12/2026, agente Salas): passo a passo do /ir/<destino>.
   - "Minha localização": pede o GPS do navegador e abre a mesma página com de=gps:lat,lon (a posição não é guardada).
   - Um passo por vez: a instrução grande, "Passo 3 de 6", Anterior e Próximo (setas do teclado também), e o desenho do
     passo (mapa do campus ou a planta do andar) recortado no trecho, com a linha do passo em destaque. A planta troca de
     andar sozinha. No último passo aparece "Você chegou".
   - No celular, a lista de todos os passos fica fechada (abre no "Todos os passos"); no computador, lista e desenho
     ficam lado a lado. Sem JavaScript, tudo aparece de uma vez (lista e desenhos inteiros). */
(function () {
  'use strict';
  var bruto = document.getElementById('ir-dados');
  if (!bruto) { return; }
  var D = JSON.parse(bruto.textContent);
  document.querySelectorAll('.so-js').forEach(function (n) { n.hidden = false; });

  // ------------------------------------------------------------------------------------- minha localização
  var gps = document.querySelector('[data-ir-gps]');
  if (gps) {
    if (!navigator.geolocation) { gps.hidden = true; } else {
      gps.addEventListener('click', function () {
        gps.disabled = true;
        var rotulo = gps.querySelector('span');
        var antes = rotulo.textContent;
        rotulo.textContent = 'Procurando você…';
        navigator.geolocation.getCurrentPosition(function (pos) {
          var lat = pos.coords.latitude.toFixed(6), lon = pos.coords.longitude.toFixed(6);
          var url = gps.getAttribute('data-url') + '?de=' + encodeURIComponent('gps:' + lat + ',' + lon);
          if (gps.getAttribute('data-sem-escadas')) { url += '&sem_escadas=1'; }
          window.location.href = url + '#ir-passos';
        }, function () {
          gps.disabled = false;
          rotulo.textContent = antes;
          var aviso = document.createElement('p');
          aviso.className = 'notice notice-warn mt-8';
          aviso.setAttribute('role', 'alert');
          aviso.textContent = 'Não deu para usar a sua localização. Escolha um prédio ou o código do QR.';
          gps.parentNode.insertAdjacentElement('afterend', aviso);
        }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 30000 });
      });
    }
  }

  // ------------------------------------------------------------------------------------- passo a passo
  var passos = D.passos || [];
  var caixaPasso = document.getElementById('tour-ir-passo');
  var vistas = document.querySelectorAll('.ir-vista[data-vista]');
  var abas = document.querySelectorAll('[data-ir-abas] [data-andar]');
  var pilha = document.querySelectorAll('.ir-pilha li[data-andar]');
  var lista = document.querySelectorAll('#ir-lista-passos > li');
  var todos = document.getElementById('ir-todos');
  var chegada = document.getElementById('tour-ir-chegada');
  var modelos = document.getElementById('guia-modelos-setas');
  var celular = window.matchMedia ? window.matchMedia('(max-width: 899px)') : { matches: false };
  var G = window.GuiaPlanta;

  function mostrarVista(id) {
    var algum = false;
    vistas.forEach(function (v) { var sim = v.getAttribute('data-vista') === id; v.hidden = !sim; algum = algum || sim; });
    if (!algum && vistas.length) { vistas[0].hidden = false; }
    var vista = document.querySelector('.ir-vista[data-vista="' + id + '"]');
    var andar = vista ? vista.getAttribute('data-andar') : null;
    abas.forEach(function (a) {
      var sim = andar !== null && a.getAttribute('data-andar') === andar;
      a.classList.toggle('is-active', sim);
      if (sim) { a.setAttribute('aria-current', 'true'); } else { a.removeAttribute('aria-current'); }
    });
    pilha.forEach(function (li) { li.classList.toggle('is-agora', andar !== null && li.getAttribute('data-andar') === andar); });
    return vista;
  }

  if (!passos.length || !caixaPasso) {
    // sem rota: mostra o campus e a planta do andar do destino, e as abas trocam o andar
    abas.forEach(function (a) {
      a.addEventListener('click', function (ev) {
        var alvo = document.getElementById((a.getAttribute('href') || '').slice(1));
        if (!alvo) { return; }
        ev.preventDefault();
        var vista = alvo.closest('.ir-vista');
        document.querySelectorAll('.ir-vista[data-andar]').forEach(function (v) { v.hidden = v !== vista; });
        abas.forEach(function (b) { b.classList.toggle('is-active', b === a); if (b === a) { b.setAttribute('aria-current', 'true'); } else { b.removeAttribute('aria-current'); } });
        if (G) { G.ajustar(alvo); }
      });
    });
    var ativa = document.querySelector('[data-ir-abas] .is-active');
    if (ativa) {
      var alvoInicial = document.getElementById((ativa.getAttribute('href') || '').slice(1));
      document.querySelectorAll('.ir-vista[data-andar]').forEach(function (v) { v.hidden = !alvoInicial || v !== alvoInicial.closest('.ir-vista'); });
    }
    return;
  }

  document.documentElement.classList.add('ir-com-passos');
  var el = {
    contador: document.getElementById('ir-passo-contador'), instrucao: document.getElementById('ir-passo-instrucao'),
    detalhe: document.getElementById('ir-passo-detalhe'), anterior: document.getElementById('ir-anterior'),
    proximo: document.getElementById('ir-proximo'), seta: document.getElementById('ir-passo-seta')
  };
  var atual = 0;
  if (todos && celular.matches) { todos.open = false; }

  function trocarSeta(tipo) {
    if (!el.seta || !modelos || el.seta.getAttribute('data-seta') === tipo) { return; }
    var novo = modelos.content.querySelector('[data-seta="' + tipo + '"]');
    if (!novo) { return; }
    el.seta.querySelector('.guia-seta-giro').innerHTML = novo.querySelector('.guia-seta-giro').innerHTML;
    el.seta.setAttribute('data-seta', tipo);
  }

  function mostrar(k, rolar) {
    atual = Math.max(0, Math.min(passos.length - 1, k));
    var p = passos[atual];
    trocarSeta(p.seta);
    el.contador.textContent = 'Passo ' + (atual + 1) + ' de ' + passos.length;
    el.instrucao.textContent = p.texto;
    el.detalhe.textContent = (p.detalhe || '') + (p.metros ? (p.detalhe ? ' · ' : '') + p.metros + ' m' : '');
    el.anterior.disabled = atual === 0;
    el.proximo.disabled = atual === passos.length - 1;
    el.proximo.classList.toggle('is-fim', atual === passos.length - 1);
    lista.forEach(function (li, i) {
      li.classList.toggle('is-atual', i === atual);
      if (i === atual) { li.setAttribute('aria-current', 'step'); } else { li.removeAttribute('aria-current'); }
    });
    document.querySelectorAll('.ir-vistas .guia-rota-linha, .ir-vistas .guia-rota-seta, .ir-vistas .guia-passo-num').forEach(function (l) {
      l.classList.toggle('is-atual', String(l.getAttribute('data-passo')) === String(atual));
      l.classList.toggle('is-feito', Number(l.getAttribute('data-passo')) < atual);
    });
    var vista = mostrarVista(p.desenho || 'ir-campus');
    if (vista && G) {
      var caixa = vista.querySelector('.guia-planta-caixa');
      if (caixa) {
        if (p.caixa) { G.focar(caixa, p.caixa, p.caixa_em_pe || p.caixa); } else { G.inteiro(caixa); }
      }
    }
    if (chegada) { chegada.classList.toggle('is-agora', p.seta === 'chegada'); }
    // rodada 6 (agente Maquete): a maquete do /ir (maquete-ir.js) acompanha o passo
    document.dispatchEvent(new CustomEvent('ir:passo', { detail: { k: atual } }));
    if (rolar && celular.matches) { caixaPasso.scrollIntoView({ block: 'start', behavior: 'smooth' }); }
  }
  el.anterior.addEventListener('click', function () { mostrar(atual - 1); });
  el.proximo.addEventListener('click', function () { mostrar(atual + 1); });
  document.addEventListener('keydown', function (ev) {
    var t = ev.target;
    if (t && (t.closest && t.closest('input, select, textarea, .guia-planta-caixa, .mq-palco'))) { return; }
    if (ev.altKey || ev.ctrlKey || ev.metaKey) { return; }
    if (ev.key === 'ArrowRight') { mostrar(atual + 1); ev.preventDefault(); }
    if (ev.key === 'ArrowLeft') { mostrar(atual - 1); ev.preventDefault(); }
  });
  lista.forEach(function (li, i) {
    li.setAttribute('tabindex', '0');
    li.addEventListener('click', function () { mostrar(i, true); });
    li.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { mostrar(i, true); ev.preventDefault(); } });
  });
  abas.forEach(function (a) {
    a.addEventListener('click', function (ev) {
      var alvo = (a.getAttribute('href') || '').slice(1);
      if (!alvo) { return; }
      ev.preventDefault();
      var vista = mostrarVista(alvo);
      if (vista && G) { G.inteiro(vista.querySelector('.guia-planta-caixa')); }
    });
  });
  var comecar = document.getElementById('ir-comecar');
  if (comecar) {
    comecar.addEventListener('click', function (ev) {
      ev.preventDefault();
      mostrar(0);
      caixaPasso.scrollIntoView({ block: 'start', behavior: 'smooth' });
      caixaPasso.focus({ preventScroll: true });
    });
  }
  mostrar(0);
})();
