/* Leitor do QR da porta (/camera/qr). Rodada 5, 08/12/2026, agente Descoberta.
 * Com BarcodeDetector e câmera: lê o QR na imagem da câmera e abre a página dele no próprio mapa. Só aceita endereços
 * do mapa (/q/<código>, /sala/, /local/, /holograma/) ou o código impresso (Q0001); o resto vira um aviso.
 * Sem BarcodeDetector (iPhone, computador): o texto diz para usar a câmera do próprio celular; o código digitado sempre
 * funciona (formulário GET, sem JavaScript). A imagem não sai do aparelho; a câmera desliga ao sair da página.
 * Sem eval, sem handlers inline, sem estilo inline (CSP estrita). */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-leitor-qr]');
  if (!raiz) return;
  var ligar = raiz.querySelector('[data-qr-ligar]');
  var parar = raiz.querySelector('[data-qr-parar]');
  var caixa = raiz.querySelector('[data-qr-caixa]');
  var video = raiz.querySelector('[data-qr-video]');
  var sem = raiz.querySelector('[data-qr-sem]');
  var status = raiz.querySelector('[data-qr-status]');
  var CAMINHO = /^\/(q\/Q\d{4,6}|sala\/[^/?#]+|local\/[^/?#]+|holograma\/(sala|local|ponto)\/[^?#]+)$/i;
  var CODIGO = /^Q\s?\d{4,6}$/i;
  var fluxo = null, detector = null, laco = null, lendo = false;

  function dizer(texto) { if (status) status.textContent = texto; }

  function destino(valor) {
    var t = String(valor || '').trim();
    if (CODIGO.test(t)) return '/q/' + t.replace(/\s/g, '').toUpperCase();
    var u;
    try { u = new URL(t, window.location.href); } catch (e) { return null; }
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return null;
    var caminho = u.pathname.replace(/\/+$/, '');
    if (!CAMINHO.test(caminho)) return null;
    // o QR impresso leva o endereço público; aqui abre a mesma página neste mapa (só o caminho e o ?qr= do QR)
    var qr = u.searchParams.get('qr');
    return caminho + (qr && CODIGO.test(qr) ? '?qr=' + encodeURIComponent(qr.toUpperCase()) : '');
  }

  function desligar() {
    if (laco) { window.clearTimeout(laco); laco = null; }
    if (fluxo) { fluxo.getTracks().forEach(function (t) { t.stop(); }); fluxo = null; }
    if (video) { video.srcObject = null; }
    if (caixa) caixa.hidden = true;
    if (parar) parar.hidden = true;
    if (ligar) ligar.hidden = false;
  }

  function ler() {
    laco = null;
    if (!fluxo || lendo || !video || video.readyState < 2) { laco = window.setTimeout(ler, 300); return; }
    lendo = true;
    detector.detect(video).then(function (achados) {
      lendo = false;
      for (var i = 0; i < achados.length; i++) {
        var d = destino(achados[i].rawValue);
        if (d) {
          dizer('QR lido. Abrindo a página do lugar.');
          desligar();
          window.location.assign(d);
          return;
        }
      }
      if (achados.length) dizer('Este QR não é de uma porta do mapa. Tente outro ou digite o código.');
      if (fluxo) laco = window.setTimeout(ler, 300);
    }).catch(function () {
      lendo = false;
      if (fluxo) laco = window.setTimeout(ler, 600);
    });
  }

  function comecar() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      dizer('A câmera não abre neste navegador. Digite o código embaixo do QR.');
      return;
    }
    dizer('Abrindo a câmera...');
    navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false }).then(function (s) {
      fluxo = s;
      video.srcObject = s;
      caixa.hidden = false;
      ligar.hidden = true;
      parar.hidden = false;
      parar.focus();
      var tocar = video.play();
      if (tocar && tocar.catch) tocar.catch(function () {});
      dizer('Câmera ligada. Aponte para o QR da porta.');
      ler();
    }).catch(function (e) {
      desligar();
      dizer(e && e.name === 'NotAllowedError' ? 'A câmera não foi liberada. Digite o código embaixo do QR.'
        : 'Não deu para abrir a câmera. Digite o código embaixo do QR.');
    });
  }

  function iniciar() {
    var temDetector = 'BarcodeDetector' in window;
    if (!temDetector) {
      if (ligar) ligar.hidden = true;
      if (sem) sem.hidden = false;
      return;
    }
    try { detector = new window.BarcodeDetector({ formats: ['qr_code'] }); } catch (e) { detector = null; }
    if (!detector) {
      if (ligar) ligar.hidden = true;
      if (sem) sem.hidden = false;
      return;
    }
    if (ligar) ligar.addEventListener('click', comecar);
    if (parar) parar.addEventListener('click', function () { desligar(); dizer('Câmera desligada.'); if (ligar) ligar.focus(); });
    window.addEventListener('pagehide', desligar);
    document.addEventListener('visibilitychange', function () { if (document.hidden && fluxo) { desligar(); dizer('Câmera desligada.'); } });
  }

  window.LasiCameraQr = { destino: destino };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
  else iniciar();
})();
