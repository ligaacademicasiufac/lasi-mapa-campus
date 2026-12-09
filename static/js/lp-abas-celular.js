/* Barra de abas do celular: abre e fecha a folha "Mais" (<dialog>). Trecho LASI, 07/12/2026.
 * Sem dependências e compatível com a CSP estrita (sem eval, sem handlers inline, sem estilo inline).
 * Marcação: um botão [data-lp-mais] com aria-controls="<id do dialog>". Esc, o botão Fechar e um toque fora
 * fecham; o foco volta para o botão "Mais". Se a página atual está na folha, o botão "Mais" fica marcado. */
(function () {
  'use strict';
  function iniciar() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-lp-mais]'), function (bt) {
      var folha = document.getElementById(bt.getAttribute('aria-controls') || '');
      if (!folha || folha.getAttribute('data-lp-pronto')) return;
      folha.setAttribute('data-lp-pronto', '1');
      bt.setAttribute('aria-haspopup', 'dialog');
      bt.setAttribute('aria-expanded', 'false');
      if (folha.querySelector('[aria-current="page"]')) bt.classList.add('lp-atual');
      var modal = typeof folha.showModal === 'function';
      function aoFechar() {
        bt.setAttribute('aria-expanded', 'false');
        bt.focus();
      }
      function fechar() {
        if (!folha.hasAttribute('open')) return;
        if (modal) folha.close(); else { folha.removeAttribute('open'); aoFechar(); }
      }
      bt.addEventListener('click', function () {
        if (folha.hasAttribute('open')) return;
        if (modal) folha.showModal(); else folha.setAttribute('open', '');
        bt.setAttribute('aria-expanded', 'true');
        var atual = folha.querySelector('[aria-current="page"]');
        if (atual) atual.focus();
      });
      folha.addEventListener('close', aoFechar);
      folha.addEventListener('click', function (ev) {
        // o conteúdo fica numa caixa interna: clique direto no <dialog> é clique no véu, fora da folha
        if (ev.target === folha || (ev.target.closest && ev.target.closest('[data-lp-fechar]'))) fechar();
      });
      if (!modal) {
        document.addEventListener('keydown', function (ev) {
          if (ev.key === 'Escape' && folha.hasAttribute('open')) fechar();
        });
      }
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
  else iniciar();
})();
