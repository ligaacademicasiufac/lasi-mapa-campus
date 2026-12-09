/* Pacote B (Guia): QR code lido que é âncora numa planta publicada (página da sala ou do prédio).
   Guarda no próprio celular (localStorage) qual QR foi lido e quando, para o guia com câmera partir dali, e oferece
   continuar o guia que estava aberto. Nada vai ao servidor. */
(function () {
  'use strict';
  var faixa = document.querySelector('[data-guia-aqui]');
  if (!faixa) { return; }
  var codigo = faixa.getAttribute('data-codigo');
  try {
    localStorage.setItem('guia-aqui', JSON.stringify({ codigo: codigo, predio: faixa.getAttribute('data-predio'),
      andar: faixa.getAttribute('data-andar'), quando: Date.now() }));
  } catch (e) { return; }
  var destino = null;
  try { destino = JSON.parse(localStorage.getItem('guia-destino') || 'null'); } catch (e) { destino = null; }
  var botao = faixa.querySelector('[data-guia-continuar]');
  if (!botao || !destino || !destino.para || Date.now() - (destino.quando || 0) > 3 * 3600 * 1000) { return; }
  botao.href = faixa.getAttribute('data-ar') + '?para=' + encodeURIComponent(destino.para) + '&aqui=' + encodeURIComponent(codigo);
  botao.querySelector('span').textContent = 'Continuar até ' + (destino.nome || 'o destino');
  botao.hidden = false;
})();
