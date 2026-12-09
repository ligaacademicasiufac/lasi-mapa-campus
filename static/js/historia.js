/* Mapa do Campus, pacote C (Acervo): tocador das histórias.
   Sem JavaScript a página já funciona (o <audio> do navegador e o texto). Com JavaScript:
   - gravação: botão grande de tocar e pausar, barra de posição, tempo e velocidade;
   - sem gravação: a voz sintética do próprio navegador (Web Speech API, pt-BR) lê o texto frase por frase e a frase
     lida fica marcada. Nada sai do aparelho: a leitura é feita pelo navegador. */
(function () {
  'use strict';
  var VELOCIDADES = [1, 1.25, 1.5, 0.85];
  var tocadores = [];

  function pronto(fn) {
    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', fn); } else { fn(); }
  }

  function mmss(s) {
    if (!isFinite(s) || s < 0) { return '0:00'; }
    s = Math.round(s);
    return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2);
  }

  function rotuloVelocidade(v) { return (v === 1 ? '1' : String(v).replace('.', ',')) + 'x'; }

  function pausarOutros(atual) {
    tocadores.forEach(function (t) { if (t.el !== atual && t.pausar) { t.pausar(); } });
  }

  function tocadorAudio(el) {
    var audio = el.querySelector('audio');
    var botao = el.querySelector('[data-tocar]');
    var barra = el.querySelector('[data-barra]');
    var tempo = el.querySelector('[data-tempo]');
    var dur = el.querySelector('[data-duracao]');
    var vel = el.querySelector('[data-velocidade]');
    if (!audio || !botao) { return; }
    el.classList.add('js');
    audio.removeAttribute('controls');
    var salva = parseFloat(el.getAttribute('data-duracao-s')) || 0;
    var iv = 0;

    function duracao() { return (isFinite(audio.duration) && audio.duration > 0) ? audio.duration : salva; }
    function atualizar() {
      var d = duracao();
      tempo.textContent = mmss(audio.currentTime);
      if (d) {
        dur.textContent = mmss(d);
        barra.value = Math.min(1000, Math.round(1000 * audio.currentTime / d));
        barra.setAttribute('aria-valuetext', mmss(audio.currentTime) + ' de ' + mmss(d));
      }
    }
    botao.addEventListener('click', function () {
      if (audio.paused) {
        pausarOutros(el);
        var p = audio.play();
        if (p && p.catch) { p.catch(function () {}); }
      } else {
        audio.pause();
      }
    });
    audio.addEventListener('play', function () { el.classList.add('tocando'); botao.setAttribute('aria-label', 'Pausar a gravação'); });
    audio.addEventListener('pause', function () { el.classList.remove('tocando'); botao.setAttribute('aria-label', 'Tocar a gravação'); });
    audio.addEventListener('ended', function () { el.classList.remove('tocando'); botao.setAttribute('aria-label', 'Tocar de novo'); });
    ['timeupdate', 'loadedmetadata', 'durationchange'].forEach(function (n) { audio.addEventListener(n, atualizar); });
    barra.addEventListener('input', function () {
      var d = duracao();
      if (d) { audio.currentTime = d * barra.value / 1000; }
    });
    vel.addEventListener('click', function () {
      iv = (iv + 1) % VELOCIDADES.length;
      audio.playbackRate = VELOCIDADES[iv];
      vel.textContent = rotuloVelocidade(VELOCIDADES[iv]);
      vel.setAttribute('aria-label', 'Velocidade da gravação: ' + rotuloVelocidade(VELOCIDADES[iv]));
    });
    tocadores.push({ el: el, pausar: function () { audio.pause(); } });
  }

  function tocadorVoz(el) {
    var botao = el.querySelector('[data-tocar]');
    var situacao = el.querySelector('[data-situacao]');
    var barra = el.querySelector('[data-progresso]');
    var parar = el.querySelector('[data-parar]');
    var vel = el.querySelector('[data-velocidade]');
    var alvo = document.querySelector(el.getAttribute('data-texto'));
    var semVoz = el.querySelector('[data-sem-voz]');
    if (!botao) { return; }
    if (!('speechSynthesis' in window) || !window.SpeechSynthesisUtterance || !alvo) {
      if (semVoz) { semVoz.hidden = false; }
      return;
    }
    el.classList.add('js');
    var frases = Array.prototype.slice.call(alvo.querySelectorAll('[data-frase]'));
    var original = situacao ? situacao.textContent : '';
    var i = 0, ativo = false, pausado = false, iv = 0, voz = null, atual = null;
    var sintese = window.speechSynthesis;

    function escolherVoz() {
      var vozes = sintese.getVoices() || [];
      voz = vozes.filter(function (v) { return /^pt[-_]BR/i.test(v.lang); })[0] ||
            vozes.filter(function (v) { return /^pt/i.test(v.lang); })[0] || null;
    }
    escolherVoz();
    if (sintese.addEventListener) { sintese.addEventListener('voiceschanged', escolherVoz); }

    function marcar(n) {
      frases.forEach(function (f, k) { f.classList.toggle('lendo', k === n); });
      if (barra) { barra.style.width = (n < 0 ? 0 : Math.round(100 * (n + 1) / frases.length)) + '%'; }
      if (situacao && n >= 0) { situacao.textContent = 'Frase ' + (n + 1) + ' de ' + frases.length; }
    }
    function tocando(sim) {
      el.classList.toggle('tocando', sim);
      botao.setAttribute('aria-label', sim ? 'Pausar a leitura' : (ativo ? 'Continuar a leitura' : 'Ouvir com a voz do navegador'));
      if (parar) { parar.hidden = !ativo; }
    }
    function falar() {
      if (i >= frases.length) { terminar(); return; }
      var u = new window.SpeechSynthesisUtterance(frases[i].textContent);
      u.lang = 'pt-BR';
      if (voz) { u.voice = voz; }
      u.rate = VELOCIDADES[iv];
      atual = u;
      u.onend = function () {
        if (!ativo || pausado || u !== atual) { return; }
        i += 1;
        falar();
      };
      u.onerror = function (e) {
        if (u !== atual || pausado || (e && (e.error === 'interrupted' || e.error === 'canceled'))) { return; }
        terminar();
        if (situacao) { situacao.textContent = 'A voz do navegador parou. Leia o texto abaixo.'; }
      };
      marcar(i);
      sintese.speak(u);
    }
    function iniciar(de) {
      pausarOutros(el);
      sintese.cancel();
      i = de || 0;
      ativo = true;
      pausado = false;
      tocando(true);
      falar();
    }
    function pausar() {
      if (!ativo || pausado) { return; }
      pausado = true;
      atual = null;
      sintese.cancel();
      tocando(false);
      if (situacao) { situacao.textContent = 'Pausado na frase ' + (i + 1) + ' de ' + frases.length; }
    }
    function continuar() {
      pausarOutros(el);
      pausado = false;
      tocando(true);
      falar();
    }
    function terminar() {
      ativo = false;
      pausado = false;
      atual = null;
      sintese.cancel();
      marcar(-1);
      i = 0;
      tocando(false);
      if (situacao) { situacao.textContent = original; }
    }
    botao.addEventListener('click', function () {
      if (!ativo) { iniciar(0); } else if (pausado) { continuar(); } else { pausar(); }
    });
    if (parar) { parar.addEventListener('click', terminar); }
    if (vel) {
      vel.addEventListener('click', function () {
        iv = (iv + 1) % VELOCIDADES.length;
        vel.textContent = rotuloVelocidade(VELOCIDADES[iv]);
        vel.setAttribute('aria-label', 'Velocidade da leitura: ' + rotuloVelocidade(VELOCIDADES[iv]));
        if (ativo && !pausado) { atual = null; sintese.cancel(); falar(); }
      });
    }
    // clicar numa frase do texto começa a leitura dali
    alvo.addEventListener('click', function (ev) {
      var f = ev.target.closest ? ev.target.closest('[data-frase]') : null;
      if (f && frases.indexOf(f) >= 0) { iniciar(frases.indexOf(f)); }
    });
    window.addEventListener('pagehide', function () { sintese.cancel(); });
    tocadores.push({ el: el, pausar: pausar });
  }

  pronto(function () {
    document.querySelectorAll('[data-tocador="audio"]').forEach(tocadorAudio);
    document.querySelectorAll('[data-tocador="voz"]').forEach(tocadorVoz);
  });
})();
