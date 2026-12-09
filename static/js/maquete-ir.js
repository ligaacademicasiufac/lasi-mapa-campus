/* Rodada 6 (08/12/2026, agente Maquete, M3 e M4): no /ir/<destino>, os passos de dentro do prédio mostram a maquete
   3D com o trajeto em aparelho capaz (WebGL, sem economia de dados, 2 GB de memória ou mais). "Planta 2D" fica a um
   toque. Em aparelho fraco ou sem JavaScript nada muda: ficam as plantas 2D da rodada 5. O ir.js avisa cada passo
   pelo evento "ir:passo"; o maquete.js (módulo, carregado só aqui) avisa "maquete:pronta". */
(function () {
  'use strict';
  var fig = document.getElementById('ir-maquete');
  var modo = document.getElementById('tour-ir-modo');
  var vistas = document.querySelector('.ir-vistas');
  var dados = document.getElementById('ir-dados');
  if (!fig || !modo || !vistas || !dados) { return; }

  function capaz() {
    try {
      if (window.matchMedia && window.matchMedia('(prefers-reduced-data: reduce)').matches) { return false; }
      if (navigator.connection && navigator.connection.saveData) { return false; }
      if (navigator.deviceMemory && navigator.deviceMemory < 2) { return false; }
      var c = document.createElement('canvas');
      return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
    } catch (e) {
      return false;
    }
  }
  if (!capaz()) { return; }

  var D = JSON.parse(dados.textContent || '{}');
  var passos = D.passos || [];
  var dentro = passos.map(function (p) { return p.andar !== null && p.andar !== undefined && p.andar !== ''; });
  if (!dentro.some(Boolean)) { return; }
  var botoes = modo.querySelectorAll('[data-ir-modo]');
  var escolha = 'maquete', atual = 0, carregado = false, pronto = false;

  function carregar() {
    if (carregado) { return; }
    carregado = true;
    var s = document.createElement('script');
    s.type = 'module';
    s.src = fig.getAttribute('data-js');
    document.head.appendChild(s);
  }

  // passo do /ir -> passo da maquete: o mesmo andar, na mesma altura do caminho de dentro; a chegada é o último
  function passoDaMaquete(k) {
    var R = window.maquete && window.maquete.rota;
    if (!R || !passos[k]) { return null; }
    if (passos[k].seta === 'chegada') { return R.total - 1; }
    var meus = [];
    for (var i = 0; i < passos.length; i++) { if (dentro[i]) { meus.push(i); } }
    var fr = meus.length > 1 ? meus.indexOf(k) / (meus.length - 1) : 0;
    var andar = Number(passos[k].andar), melhor = -1, perto = 2;
    R.andares.forEach(function (a, j) {
      if (Number(a) !== andar) { return; }
      var d = Math.abs((R.total > 1 ? j / (R.total - 1) : 0) - fr);
      if (d < perto) { perto = d; melhor = j; }
    });
    return melhor;
  }

  function aplicar() {
    var ver = escolha === 'maquete' && !!dentro[atual];
    vistas.classList.toggle('is-maquete', ver);
    fig.hidden = !ver;
    modo.hidden = !dentro[atual];
    botoes.forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-ir-modo') === escolha)); });
    if (!ver) { return; }
    carregar();
    if (pronto) {
      var j = passoDaMaquete(atual);
      if (j !== null) { window.maquete.rota.ir(j); }
    }
  }

  document.addEventListener('ir:passo', function (ev) { atual = (ev.detail && ev.detail.k) || 0; aplicar(); });
  document.addEventListener('maquete:pronta', function () { pronto = true; aplicar(); });
  botoes.forEach(function (b) {
    b.addEventListener('click', function () { escolha = b.getAttribute('data-ir-modo'); aplicar(); });
  });
  document.documentElement.classList.add('ir-maquete-capaz');
  aplicar();
})();
