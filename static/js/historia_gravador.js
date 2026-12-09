/* Mapa do Campus, pacote C (Acervo): gravador e envios da área da equipe.
   - Gravação no navegador (MediaRecorder): o áudio fica no aparelho até a pessoa tocar em Enviar.
   - Envio em partes de até 1 MB (gravação de até 15 MB), com nova tentativa quando a rede falha.
   - Fotos: reduzidas no navegador para 2.000 pixels antes do envio (o servidor ainda tira os metadados).
   Sem JavaScript, os formulários enviam o arquivo do jeito comum. */
(function () {
  'use strict';

  function pronto(fn) {
    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', fn); } else { fn(); }
  }

  function mmss(s) {
    s = Math.max(0, Math.round(s));
    return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2);
  }

  function json(resp) {
    return resp.json().catch(function () { return {}; }).then(function (j) { return { ok: resp.ok, status: resp.status, j: j }; });
  }

  function espera(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  /* ------------------------------------------------------------------ envio em partes */
  function enviarEmPartes(caixa, blob, opcoes, aoProgresso) {
    var url = caixa.getAttribute('data-envio');
    var csrf = caixa.getAttribute('data-csrf');
    var fd = new FormData();
    fd.append('csrf_token', csrf);
    fd.append('total', String(blob.size));
    fd.append('nome', opcoes.nome || '');
    fd.append('duracao', opcoes.duracao ? String(opcoes.duracao) : '');
    fd.append('navegador', opcoes.navegador ? '1' : '0');
    fd.append('autorizacao', opcoes.autorizacao || '');
    return fetch(url, { method: 'POST', body: fd, headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(json)
      .then(function (r) {
        if (!r.ok) { throw new Error(r.j.erro || 'Não deu para começar o envio.'); }
        var token = r.j.envio;
        var tamanho = r.j.parte_max || 1048576;
        var total = Math.max(1, Math.ceil(blob.size / tamanho));
        function parte(n, tentativa) {
          if (n >= total) { return Promise.resolve(); }
          var pedaco = blob.slice(n * tamanho, Math.min(blob.size, (n + 1) * tamanho));
          return fetch(url + '/' + encodeURIComponent(token) + '/' + n, {
            method: 'POST', body: pedaco, credentials: 'same-origin',
            headers: { 'X-CSRF-Token': csrf, 'Content-Type': 'application/octet-stream', Accept: 'application/json' }
          }).then(json).then(function (rp) {
            if (!rp.ok) { throw new Error(rp.j.erro || 'Falha ao enviar a parte ' + (n + 1) + '.'); }
            aoProgresso(Math.min(blob.size, (n + 1) * tamanho), blob.size);
            return parte(n + 1, 0);
          }, function () {
            if (tentativa >= 3) { throw new Error('A conexão caiu durante o envio. Tente de novo quando o sinal melhorar.'); }
            return espera(1500 * (tentativa + 1)).then(function () { return parte(n, tentativa + 1); });
          });
        }
        return parte(0, 0).then(function () {
          return fetch(url + '/' + encodeURIComponent(token) + '/fim', {
            method: 'POST', credentials: 'same-origin', headers: { 'X-CSRF-Token': csrf, Accept: 'application/json' }
          }).then(json);
        });
      })
      .then(function (r) {
        if (!r.ok) { throw new Error(r.j.erro || 'O servidor não aceitou o arquivo.'); }
        return r.j;
      });
  }

  function areaEnvio(caixa) {
    return {
      area: caixa.querySelector('[data-envio-area]'),
      barra: caixa.querySelector('[data-envio-barra]'),
      estado: caixa.querySelector('[data-envio-estado]')
    };
  }

  function mostrarProgresso(caixa, feito, total) {
    var a = areaEnvio(caixa);
    if (!a.area) { return; }
    a.area.hidden = false;
    var pct = total ? Math.round(100 * feito / total) : 0;
    a.barra.style.width = pct + '%';
    a.estado.textContent = 'Enviando: ' + pct + '%';
  }

  function enviar(caixa, blob, opcoes) {
    var a = areaEnvio(caixa);
    var max = parseInt(caixa.getAttribute('data-max'), 10) || 15728640;
    if (blob.size > max) {
      if (a.area) { a.area.hidden = false; a.estado.textContent = 'O arquivo passa de 15 MB.'; }
      return Promise.resolve();
    }
    var sel = caixa.querySelector('[data-autorizacao]');
    opcoes.autorizacao = sel ? sel.value : '';
    mostrarProgresso(caixa, 0, blob.size);
    return enviarEmPartes(caixa, blob, opcoes, function (f, t) { mostrarProgresso(caixa, f, t); })
      .then(function (j) {
        if (a.estado) { a.estado.textContent = 'Gravação guardada. Abrindo a história...'; }
        window.location.href = j.proximo;
      })
      .catch(function (e) {
        if (a.area) { a.area.hidden = false; a.estado.textContent = e.message; }
      });
  }

  /* ------------------------------------------------------------------ gravador */
  function tipoGravacao() {
    var tipos = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4', 'audio/webm'];
    for (var k = 0; k < tipos.length; k++) {
      if (window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(tipos[k])) { return tipos[k]; }
    }
    return '';
  }

  function gravador(caixa) {
    var area = caixa.querySelector('[data-gravador-area]');
    var semGravador = caixa.querySelector('[data-sem-gravador]');
    if (!area) { return; }
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder)) {
      area.hidden = true;
      if (semGravador) { semGravador.hidden = false; }
      return;
    }
    area.hidden = false;
    var botao = area.querySelector('[data-gravar]');
    var tempo = area.querySelector('[data-tempo]');
    var medidor = area.querySelector('[data-medidor]');
    var estado = area.querySelector('[data-estado]');
    var previa = area.querySelector('[data-previa]');
    var acoes = area.querySelector('[data-acoes]');
    var maxMin = parseInt(caixa.getAttribute('data-max-min'), 10) || 20;
    var rec = null, fluxo = null, pedacos = [], inicio = 0, relogio = null, ctx = null, analisador = null, quadro = null;
    var blob = null, segundos = 0;
    var iconeMic = botao.innerHTML;

    function soltarMicrofone() {
      if (fluxo) { fluxo.getTracks().forEach(function (t) { t.stop(); }); fluxo = null; }
      if (ctx) { ctx.close().catch(function () {}); ctx = null; }
      if (quadro) { cancelAnimationFrame(quadro); quadro = null; }
      if (medidor) { medidor.style.width = '0'; }
    }
    function nivel() {
      if (!analisador) { return; }
      var dados = new Uint8Array(analisador.fftSize);
      analisador.getByteTimeDomainData(dados);
      var pico = 0;
      for (var k = 0; k < dados.length; k++) { pico = Math.max(pico, Math.abs(dados[k] - 128)); }
      medidor.style.width = Math.min(100, Math.round(pico / 128 * 140)) + '%';
      quadro = requestAnimationFrame(nivel);
    }
    function parar() { if (rec && rec.state !== 'inactive') { rec.stop(); } }
    function comecar() {
      estado.textContent = 'Pedindo o microfone...';
      navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }).then(function (s) {
        fluxo = s;
        var tipo = tipoGravacao();
        rec = tipo ? new MediaRecorder(s, { mimeType: tipo, audioBitsPerSecond: 64000 }) : new MediaRecorder(s);
        pedacos = [];
        rec.ondataavailable = function (e) { if (e.data && e.data.size) { pedacos.push(e.data); } };
        rec.onstop = function () {
          clearInterval(relogio);
          segundos = (Date.now() - inicio) / 1000;
          soltarMicrofone();
          blob = new Blob(pedacos, { type: (rec.mimeType || tipo || 'audio/webm').split(';')[0] });
          previa.src = URL.createObjectURL(blob);
          previa.hidden = false;
          acoes.hidden = false;
          area.classList.remove('gravando');
          botao.innerHTML = iconeMic;
          botao.setAttribute('aria-label', 'Gravar de novo');
          estado.textContent = 'Gravação de ' + mmss(segundos) + ' pronta. Ouça antes de enviar.';
        };
        try {
          var AC = window.AudioContext || window.webkitAudioContext;
          if (AC && medidor) {
            ctx = new AC();
            analisador = ctx.createAnalyser();
            analisador.fftSize = 512;
            ctx.createMediaStreamSource(s).connect(analisador);
            nivel();
          }
        } catch (e) { analisador = null; }
        rec.start(1000);
        inicio = Date.now();
        area.classList.add('gravando');
        botao.innerHTML = '<svg class="i" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><rect width="14" height="14" x="5" y="5" rx="2"/></svg>';
        botao.setAttribute('aria-label', 'Parar a gravação');
        estado.textContent = 'Gravando. Toque de novo para parar (até ' + maxMin + ' minutos).';
        previa.hidden = true;
        acoes.hidden = true;
        relogio = setInterval(function () {
          var s2 = (Date.now() - inicio) / 1000;
          tempo.textContent = mmss(s2);
          if (s2 >= maxMin * 60) { parar(); }
        }, 250);
      }, function (e) {
        estado.textContent = (e && e.name === 'NotAllowedError') ? 'O navegador não permitiu usar o microfone. Libere nas permissões do site e tente de novo.' :
          'Não deu para usar o microfone neste aparelho. Envie um arquivo ao lado.';
      });
    }
    botao.addEventListener('click', function () {
      if (rec && rec.state === 'recording') { parar(); } else { comecar(); }
    });
    area.querySelector('[data-de-novo]').addEventListener('click', function () {
      blob = null;
      previa.removeAttribute('src');
      previa.hidden = true;
      acoes.hidden = true;
      tempo.textContent = '0:00';
      comecar();
    });
    area.querySelector('[data-enviar-gravacao]').addEventListener('click', function (ev) {
      var b = ev.currentTarget;
      if (!blob) { return; }
      b.disabled = true;
      var ext = /ogg/.test(blob.type) ? 'ogg' : (/mp4/.test(blob.type) ? 'm4a' : 'webm');
      enviar(caixa, blob, { nome: 'gravacao-navegador.' + ext, duracao: segundos.toFixed(1), navegador: true }).then(function () {
        b.disabled = false;
      });
    });
    window.addEventListener('pagehide', soltarMicrofone);
  }

  function arquivoEmPartes(caixa) {
    var form = caixa.querySelector('[data-enviar-arquivo]');
    if (!form || !window.fetch || !window.Blob) { return; }
    form.addEventListener('submit', function (ev) {
      var entrada = form.querySelector('input[type="file"]');
      var arq = entrada && entrada.files && entrada.files[0];
      if (!arq) { return; }
      ev.preventDefault();
      var botao = form.querySelector('button[type="submit"]');
      if (botao) { botao.disabled = true; }
      enviar(caixa, arq, { nome: arq.name, navegador: false }).then(function () { if (botao) { botao.disabled = false; } });
    });
  }

  /* ------------------------------------------------------------------ fotos reduzidas no navegador */
  function reduzir(arquivo, lado) {
    return createImageBitmap(arquivo).then(function (img) {
      var escala = Math.min(1, lado / Math.max(img.width, img.height));
      var tela = document.createElement('canvas');
      tela.width = Math.round(img.width * escala);
      tela.height = Math.round(img.height * escala);
      tela.getContext('2d').drawImage(img, 0, 0, tela.width, tela.height);
      return new Promise(function (ok) { tela.toBlob(ok, 'image/jpeg', 0.85); }).then(function (b) {
        return { blob: b, grande: Math.max(img.width, img.height) > lado };
      });
    });
  }

  function fotos(form) {
    form.addEventListener('submit', function (ev) {
      var entrada = form.querySelector('input[type="file"]');
      var arq = entrada && entrada.files && entrada.files[0];
      var estado = form.querySelector('[data-foto-estado]');
      var max = parseInt(form.getAttribute('data-max'), 10) || 2621440;
      if (!arq || form.getAttribute('data-reduzida') === '1') { return; }
      if (arq.type === 'application/pdf') {
        if (arq.size > max) { ev.preventDefault(); if (estado) { estado.textContent = 'O PDF passa de 2,5 MB. Digitalize em resolução menor.'; } }
        return;
      }
      if (!/^image\//.test(arq.type) || !window.createImageBitmap || !window.DataTransfer) { return; }
      ev.preventDefault();
      if (estado) { estado.textContent = 'Preparando a foto...'; }
      reduzir(arq, 2000).then(function (r) {
        if (!r.blob || (!r.grande && arq.size <= max && /jpeg|png|webp/.test(arq.type))) {
          form.setAttribute('data-reduzida', '1');
          form.submit();
          return;
        }
        var dt = new DataTransfer();
        dt.items.add(new File([r.blob], (arq.name || 'foto').replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' }));
        entrada.files = dt.files;
        form.setAttribute('data-reduzida', '1');
        if (estado) { estado.textContent = 'Enviando...'; }
        form.submit();
      }).catch(function () {
        form.setAttribute('data-reduzida', '1');
        form.submit();
      });
    });
  }

  pronto(function () {
    document.querySelectorAll('[data-gravador]').forEach(function (caixa) { gravador(caixa); arquivoEmPartes(caixa); });
    document.querySelectorAll('form[data-foto-reduzir]').forEach(fotos);
  });
})();
