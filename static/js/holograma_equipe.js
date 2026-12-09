/* Guia 3D ("holograma"), área da equipe: envio do vídeo de pessoa em partes de 1 MB (até 30 MB) e prévia do fundo
   verde tirado (a mesma conta do shader do celular, aqui num canvas 2D pequeno). Sem JavaScript, o formulário envia
   até 2,5 MB de uma vez. */
(function () {
  'use strict';

  function crominancia(r, g, b) {
    return [-0.168736 * r - 0.331264 * g + 0.5 * b, 0.5 * r - 0.418688 * g - 0.081312 * b];
  }
  function hexRgb(hex) {
    var n = parseInt(String(hex || '#00b140').replace('#', ''), 16) || 0x00b140;
    return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
  }
  function suave(a, b, x) { var t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); }

  /* Prévia: desenha o quadro atual do vídeo sem o fundo verde (xadrez por trás mostra o que ficou transparente). */
  function previa(caixa) {
    var video = caixa.querySelector('video'), tela = caixa.querySelector('canvas');
    if (!video || !tela || !tela.getContext) { return; }
    var ctx = tela.getContext('2d', { willReadFrequently: true });
    var form = caixa.parentElement;
    var campoCor = form ? form.querySelector('[data-chroma-cor]') : null, campoTol = form ? form.querySelector('[data-chroma-tol]') : null;
    function desenhar() {
      if (!video.videoWidth) { return; }
      var h = tela.height, w = Math.max(1, Math.round(h * video.videoWidth / video.videoHeight));
      if (tela.width !== w) { tela.width = w; }
      ctx.clearRect(0, 0, w, h);
      ctx.drawImage(video, 0, 0, w, h);
      var img;
      try { img = ctx.getImageData(0, 0, w, h); } catch (e) { return; }
      var chave = hexRgb(campoCor ? campoCor.value : caixa.getAttribute('data-cor'));
      var tol = parseFloat(campoTol ? campoTol.value : caixa.getAttribute('data-tolerancia')) || 0.12;
      var ck = crominancia(chave[0], chave[1], chave[2]), d = img.data;
      for (var i = 0; i < d.length; i += 4) {
        var r = d[i] / 255, g = d[i + 1] / 255, b = d[i + 2] / 255;
        var c = crominancia(r, g, b);
        var a = suave(tol, tol + 0.08, Math.hypot(c[0] - ck[0], c[1] - ck[1]));
        var vaza = Math.max(0, g - Math.max(r, b));
        d[i + 1] = Math.round((g - vaza * 0.85) * 255);
        d[i + 3] = Math.round(a * 255);
      }
      ctx.putImageData(img, 0, 0);
    }
    ['loadeddata', 'seeked', 'timeupdate'].forEach(function (n) { video.addEventListener(n, desenhar); });
    // com preload="metadata" o navegador não pinta o primeiro quadro: pula para meio segundo e a prévia aparece
    video.addEventListener('loadedmetadata', function () {
      try { if (!video.currentTime) { video.currentTime = Math.min(0.5, (video.duration || 1) / 2); } } catch (e) { /* sem busca */ }
    });
    if (video.readyState >= 1 && !video.currentTime) { try { video.currentTime = 0.5; } catch (e) { /* sem busca */ } }
    [campoCor, campoTol].forEach(function (c) { if (c) { c.addEventListener('input', desenhar); } });
  }

  /* Envio em partes: começa, manda cada parte (com nova tentativa) e conclui com os campos do formulário. */
  function envio(form) {
    var url = form.getAttribute('data-envio'), max = Number(form.getAttribute('data-max')), parte = Number(form.getAttribute('data-parte'));
    var campo = form.querySelector('input[type=file]'), barra = form.querySelector('.holo-envio-barra'), estado = form.querySelector('[data-envio-estado]');
    var token = form.querySelector('input[name=csrf_token]').value;
    if (!url || !campo || !window.fetch || !window.FormData) { return; }
    function dizer(t) { if (estado) { estado.textContent = t; } }
    function post(endereco, corpo, tipo) {
      var cab = { 'X-CSRF-Token': token, Accept: 'application/json' };
      if (tipo) { cab['Content-Type'] = tipo; }
      return fetch(endereco, { method: 'POST', body: corpo, headers: cab, credentials: 'same-origin' }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) { throw new Error(j.erro || ('HTTP ' + r.status)); } return j; });
      });
    }
    form.addEventListener('submit', function (ev) {
      var arq = campo.files && campo.files[0];
      if (!arq) { return; }
      ev.preventDefault();
      if (arq.size > max) { dizer('O vídeo passa de 30 MB. Grave até 90 segundos em 720p.'); return; }
      var botao = form.querySelector('button[type=submit]');
      if (botao) { botao.disabled = true; }
      if (barra) { barra.hidden = false; }
      var inicio = new FormData();
      inicio.append('total', String(arq.size));
      inicio.append('nome', arq.name);
      post(url, inicio).then(function (r) {
        var n = 0, partes = Math.ceil(arq.size / parte);
        function proxima(tentativa) {
          if (n >= partes) { return Promise.resolve(); }
          var pedaco = arq.slice(n * parte, Math.min(arq.size, (n + 1) * parte));
          return post(url + '/' + r.envio + '/' + n, pedaco, 'application/octet-stream').then(function () {
            n += 1;
            if (barra) { barra.firstElementChild.style.width = Math.round(100 * n / partes) + '%'; }
            dizer('Enviando: ' + n + ' de ' + partes + ' partes.');
            return proxima(0);
          }).catch(function (e) {
            if (tentativa < 3 && !/fora de ordem|não é MP4/.test(e.message)) {
              return new Promise(function (ok) { setTimeout(ok, 1200 * (tentativa + 1)); }).then(function () { return proxima(tentativa + 1); });
            }
            throw e;
          });
        }
        return proxima(0).then(function () {
          var fim = new FormData(form);
          fim.delete('arquivo');
          fim.delete('csrf_token');
          dizer('Conferindo o vídeo no servidor...');
          return post(url + '/' + r.envio + '/fim', fim);
        });
      }).then(function (j) {
        dizer('Vídeo guardado.');
        window.location.href = j.proximo || window.location.href;
      }).catch(function (e) {
        dizer('Não deu para enviar: ' + e.message);
        if (botao) { botao.disabled = false; }
      });
    });
  }

  function pronto() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-chroma]'), previa);
    var f = document.getElementById('holo-envio');
    if (f) { envio(f); }
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', pronto); } else { pronto(); }
})();
