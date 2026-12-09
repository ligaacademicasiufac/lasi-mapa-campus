/* Holograma (07/12/2026): contas da camada 3D do guia com câmera (/ar). Espelho de holograma.py (FiltroRumo,
   marcos_a_frente, aviso_de_curva): os testes conferem que as duas dão o mesmo resultado. Exposto em window.ArNavCalc.
   - FiltroRumo: filtro de Kalman simples do rumo da bússola, com a volta de 360 graus tratada na inovação e detecção de
     manobra (uma virada de verdade é seguida em poucos eventos; parado, a seta não treme).
   - marcosAFrente: marcas da trilha no chão à frente na rota (distância e ângulo em relação ao celular).
   - avisoDeCurva: padrão de vibração antes de uma curva (direita: dois toques curtos; esquerda: um longo). */
(function (raiz) {
  'use strict';

  function norm360(a) { return ((a % 360) + 360) % 360; }
  function anguloRelativo(novo, antigo) { var d = norm360(novo - antigo); return d > 180 ? d - 360 : d; }

  function FiltroRumo(q, r, dtMin, dtMax) {
    this.q = q === undefined ? 900 : q;          // graus² por segundo: o quanto a pessoa pode virar
    this.r = r === undefined ? 100 : r;          // graus²: ruído da bússola quando o aparelho não diz a precisão
    this.dtMin = dtMin === undefined ? 1 / 60 : dtMin;
    this.dtMax = dtMax === undefined ? 1 : dtMax;
    this.x = null;
    this.p = 0;
    this.t = null;
  }
  FiltroRumo.prototype.passo = function (z, precisao, tMs) {
    if (z === null || z === undefined || isNaN(z)) { return this.x; }
    var r = (precisao !== null && precisao !== undefined && precisao > 0) ? precisao * precisao : this.r;
    if (this.x === null) { this.x = norm360(z); this.p = r; this.t = tMs === undefined ? null : tMs; return this.x; }
    var dt = (tMs === undefined || tMs === null || this.t === null) ? this.dtMin : (tMs - this.t) / 1000;
    dt = Math.min(this.dtMax, Math.max(this.dtMin, dt));
    this.t = tMs === undefined ? null : tMs;
    this.p += this.q * dt;
    var inov = anguloRelativo(z, this.x);
    if (Math.abs(inov) > 3 * Math.sqrt(this.p + r)) { this.p += inov * inov; }
    var k = this.p / (this.p + r);
    this.x = norm360(this.x + k * inov);
    this.p = (1 - k) * this.p;
    return this.x;
  };

  function dist(a, b) { return Math.hypot(b[0] - a[0], b[1] - a[1]); }
  function projetar(pts, p) {
    var melhor = null, acum = 0;
    for (var k = 0; k < pts.length - 1; k++) {
      var a = pts[k], b = pts[k + 1], dx = b[0] - a[0], dy = b[1] - a[1], c2 = dx * dx + dy * dy, comp = Math.sqrt(c2);
      var t = c2 === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / c2));
      var q = [a[0] + t * dx, a[1] + t * dy], d = dist(p, q);
      if (melhor === null || d < melhor.d - 1e-9) { melhor = { s: acum + t * comp, d: d }; }
      acum += comp;
    }
    return melhor || { s: 0, d: pts.length ? dist(p, pts[0]) : 0 };
  }
  function pontoNaLinha(pts, s) {
    var acum = 0;
    for (var k = 0; k < pts.length - 1; k++) {
      var comp = dist(pts[k], pts[k + 1]);
      if (acum + comp >= s) {
        var t = comp ? (s - acum) / comp : 0;
        return [pts[k][0] + (pts[k + 1][0] - pts[k][0]) * t, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * t];
      }
      acum += comp;
    }
    return pts[pts.length - 1];
  }
  function comprimento(pts) { var s = 0; for (var i = 0; i < pts.length - 1; i++) { s += dist(pts[i], pts[i + 1]); } return s; }
  function arred(x) { return Math.round(x * 1000) / 1000; }

  /* [[distância, ângulo relativo]] das marcas a cada `espaco` metros, até `alcance` metros à frente ou a chegada. */
  function marcosAFrente(pts, pos, rumo, espaco, alcance) {
    espaco = espaco || 2;
    alcance = alcance || 24;
    if (!pts || pts.length < 2) { return []; }
    var s0 = projetar(pts, pos).s, total = comprimento(pts), saida = [];
    for (var s = s0 + espaco; s <= Math.min(total, s0 + alcance) + 1e-9; s += espaco) {
      var q = pontoNaLinha(pts, s), d = dist(pos, q);
      if (d >= 0.5) {
        var rq = norm360(Math.atan2(q[0] - pos[0], q[1] - pos[1]) * 180 / Math.PI);
        saida.push([arred(d), arred(anguloRelativo(rq, rumo))]);
      }
    }
    return saida;
  }

  var PADROES = { direita: [40, 60, 40], esquerda: [160], volta: [60, 40, 60, 40, 60] };
  function avisoDeCurva(metros, setaSeguinte, jaAvisou, antecedencia) {
    antecedencia = antecedencia === undefined ? 8 : antecedencia;
    if (jaAvisou || metros === null || metros === undefined || metros > antecedencia || metros < 0) { return null; }
    return PADROES[setaSeguinte] || null;
  }

  /* Ângulo da seta 3D quando não há bússola: a manobra do passo (o mesmo que a seta 2D do guia mostra). */
  var MANOBRA = { frente: 0, entrar: 0, sair: 0, direita: 90, esquerda: -90, volta: 180 };

  raiz.ArNavCalc = { FiltroRumo: FiltroRumo, marcosAFrente: marcosAFrente, avisoDeCurva: avisoDeCurva, anguloRelativo: anguloRelativo,
    projetar: projetar, pontoNaLinha: pontoNaLinha, comprimento: comprimento, MANOBRA: MANOBRA };
})(window);
