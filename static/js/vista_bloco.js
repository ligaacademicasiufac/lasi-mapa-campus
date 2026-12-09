/* Mapa do Campus, pacote A: filtros das salas na página do prédio (andar, tipo e texto). Sem JavaScript a lista inteira aparece. */
(function () {
  'use strict';
  function iniciar() {
    var caixa = document.querySelector('[data-salas-bloco]');
    if (!caixa) { return; }
    var andar = '', tipo = '', textoFiltro = '';
    var vazio = caixa.querySelector('[data-filtro-vazio]');
    var campo = caixa.querySelector('[data-filtro-texto]');
    function normalizar(t) {
      return (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }
    function aplicar() {
      var algum = false;
      caixa.querySelectorAll('.salas-andar').forEach(function (grupo) {
        var mostrarGrupo = !andar || grupo.getAttribute('data-andar') === andar;
        var visiveis = 0;
        grupo.querySelectorAll('.sala-cartao').forEach(function (s) {
          var ok = mostrarGrupo && (!tipo || s.getAttribute('data-tipo') === tipo) &&
            (!textoFiltro || normalizar(s.getAttribute('data-texto')).indexOf(textoFiltro) >= 0);
          s.hidden = !ok;
          if (ok) { visiveis += 1; }
        });
        grupo.hidden = visiveis === 0;
        if (visiveis) { algum = true; }
      });
      if (vazio) { vazio.hidden = algum; }
    }
    caixa.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-filtro-andar], [data-filtro-tipo]');
      if (!b) { return; }
      if (b.hasAttribute('data-filtro-andar')) {
        andar = b.getAttribute('data-filtro-andar');
        caixa.querySelectorAll('[data-filtro-andar]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      } else {
        var valor = b.getAttribute('data-filtro-tipo');
        tipo = tipo === valor ? '' : valor;
        caixa.querySelectorAll('[data-filtro-tipo]').forEach(function (x) { x.setAttribute('aria-pressed', x.getAttribute('data-filtro-tipo') === tipo ? 'true' : 'false'); });
      }
      aplicar();
    });
    if (campo) {
      campo.addEventListener('input', function () { textoFiltro = normalizar(campo.value.trim()); aplicar(); });
    }
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciar); } else { iniciar(); }
})();
