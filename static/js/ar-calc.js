/* Pacote B (Guia): contas do guia no celular. Espelho de interior_grafo.py (as mesmas regras e os mesmos textos),
   para que a posição do GPS e o QR lido nunca precisem sair do aparelho. Exposto em window.GuiaCalc. */
(function (raiz) {
  'use strict';
  var LON0 = -67.8657, LAT0 = -9.9549;                 // mesmo centro de geo.py
  var KX = 111320.0 * Math.cos(LAT0 * Math.PI / 180), KY = 110540.0;
  var RAIO_TERRA = 6371008.8;
  var CURVA = 30, TRECHO_MIN = 1.0, CONECTOR = 2.0;
  var VERTICAIS = { escada: true, elevador: true, rampa: true };
  var GIROS = { frente: 'Siga em frente', volta: 'Volte', direita: 'Vire à direita', esquerda: 'Vire à esquerda' };
  var GIROS_QR = { frente: 'Com a placa às costas, siga em frente', volta: 'Com a placa às costas, siga em frente',
    direita: 'Com a placa às costas, vire à direita', esquerda: 'Com a placa às costas, vire à esquerda' };
  var GIROS_ENTRADA = { frente: 'Entre e siga em frente', volta: 'Entre e volte', direita: 'Entre e vire à direita', esquerda: 'Entre e vire à esquerda' };
  var GIROS_SALA = { frente: 'Saia da sala e siga em frente', volta: 'Saia da sala e volte', direita: 'Saia da sala e vire à direita',
    esquerda: 'Saia da sala e vire à esquerda' };
  var SAIDA_VERTICAL = { escada: 'Saia da escada e siga pelo corredor', elevador: 'Saia do elevador e siga pelo corredor',
    rampa: 'Saia da rampa e siga pelo corredor' };
  var LADOS = { direita: 'fica à direita', esquerda: 'fica à esquerda', frente: 'fica em frente', volta: 'fica atrás de você' };
  var ARTIGO = { escada: 'a escada', elevador: 'o elevador', rampa: 'a rampa' };

  function xy(p) { return [(p[0] - LON0) * KX, (p[1] - LAT0) * KY]; }
  function lonlat(q) { return [q[0] / KX + LON0, q[1] / KY + LAT0]; }
  function rad(g) { return g * Math.PI / 180; }
  function distanciaGeo(a, b) {
    var f1 = rad(a[1]), f2 = rad(b[1]), dl = rad(b[0] - a[0]), df = f2 - f1;
    var h = Math.pow(Math.sin(df / 2), 2) + Math.cos(f1) * Math.cos(f2) * Math.pow(Math.sin(dl / 2), 2);
    return 2 * RAIO_TERRA * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  function dist(a, b) { return Math.hypot(b[0] - a[0], b[1] - a[1]); }
  function norm360(g) { return ((g % 360) + 360) % 360; }
  function rumoXY(a, b) { return norm360(Math.atan2(b[0] - a[0], b[1] - a[1]) * 180 / Math.PI); }
  function rumo(a, b) { return rumoXY(xy(a), xy(b)); }
  function anguloRelativo(novo, antigo) { var d = norm360(novo - antigo); return d > 180 ? d - 360 : d; }
  function arredondar(x) { return Math.floor(x + 0.5); }

  /* Rumo para onde aponta a câmera traseira, pelos ângulos absolutos do DeviceOrientation (W3C, apêndice A). */
  function rumoBussola(alpha, beta, gamma) {
    var a = rad(alpha), b = rad(beta), g = rad(gamma);
    var ra = -Math.cos(a) * Math.sin(g) - Math.sin(a) * Math.sin(b) * Math.cos(g);
    var rb = -Math.sin(a) * Math.sin(g) + Math.cos(a) * Math.sin(b) * Math.cos(g);
    return norm360(Math.atan2(ra, rb) * 180 / Math.PI);
  }

  function lado(delta) {
    if (Math.abs(delta) < CURVA) { return 'frente'; }
    if (Math.abs(delta) > 150) { return 'volta'; }
    return delta > 0 ? 'direita' : 'esquerda';
  }

  function nomeAndar(andar) {
    if (andar === null || andar === undefined) { return ''; }
    if (andar === 0) { return 'térreo'; }
    if (andar < 0) { return andar === -1 ? 'subsolo' : (-andar) + 'º subsolo'; }
    return andar + 'º andar';
  }

  /* ------------------------------------------------------------------ árvore até o destino */
  function seguir(arv, inicio) {
    var cam = [inicio], vistos = {};
    vistos[inicio] = true;
    while (arv.nos[cam[cam.length - 1]][2] !== -1) {
      var prox = arv.nos[cam[cam.length - 1]][2];
      if (vistos[prox]) { break; }
      vistos[prox] = true;
      cam.push(prox);
    }
    return cam;
  }

  function caminho(arv, inicio) {
    var idx = seguir(arv, inicio);
    return idx.map(function (i, k) {
      var n = arv.nos[i], ant = k ? arv.nos[idx[k - 1]] : null;
      return {
        pos: xy([n[0], n[1]]), ll: [n[0], n[1]], andar: n[6], predio: n[7] >= 0 ? arv.predios[n[7]] : null,
        tipo: arv.tipos_no[n[8]] || '', rotulo: n[9] >= 0 ? arv.nomes[n[9]] : '', indice: i, metros: n[3],
        aresta: ant && ant[4] >= 0 ? arv.tipos[ant[4]] : null, via: ant && ant[5] >= 0 ? arv.rotulos[ant[5]] : ''
      };
    });
  }

  /* Partida pelo GPS: nó externo que minimiza 1,3 x a linha reta + os metros que faltam (como no_mais_perto). */
  function noMaisPerto(arv, ll, raio) {
    raio = raio || 150;
    var p = xy(ll), melhor = null;
    for (var i = 0; i < arv.nos.length; i++) {
      var n = arv.nos[i];
      if (n[6] !== null && n[6] !== undefined) { continue; }
      var q = xy([n[0], n[1]]);
      var d = Math.hypot(q[0] - p[0], q[1] - p[1]);
      if (d > raio) { continue; }
      var nota = 1.3 * d + n[3];
      if (melhor === null || nota < melhor[0]) { melhor = [nota, i]; }
    }
    return melhor ? melhor[1] : null;
  }

  /* ------------------------------------------------------------------ pernas e passos (mesmas regras do Python) */
  function rumoAresta(perna, r, m) {
    if (r === null) { return; }
    var longa = m >= TRECHO_MIN;
    if (perna.rumoInicio === null || (longa && perna.inicioCurto)) { perna.rumoInicio = r; perna.inicioCurto = !longa; }
    if (longa || perna.rumoFim === null || perna.fimCurto) { perna.rumoFim = r; perna.fimCurto = !longa; }
  }

  function pernas(cam) {
    var saida = [], atual = null;
    for (var k = 1; k < cam.length; k++) {
      var a = cam[k - 1], b = cam[k];
      var tipo = b.aresta || 'corredor';
      if (VERTICAIS[tipo]) {
        var ultima = saida.length ? saida[saida.length - 1] : null;
        if (atual === null && ultima && ultima.tipo === 'andar' && ultima.meio === tipo) {
          ultima.para = b.andar; ultima.fim = k;
        } else {
          saida.push({ tipo: 'andar', meio: tipo, de: a.andar, para: b.andar, inicio: k - 1, fim: k, metros: 0, predio: b.predio, andar: b.andar });
        }
        atual = null;
        continue;
      }
      var m = dist(a.pos, b.pos);
      var fora = tipo === 'externo' || tipo === 'aberto';
      var r = m >= 0.01 ? rumoXY(a.pos, b.pos) : null;
      var nova = atual === null || tipo === 'entrada' || atual.ambiente !== (fora ? 'fora' : 'dentro');
      if (!nova && r !== null && m >= TRECHO_MIN && atual.rumoFim !== null && !atual.fimCurto) {
        nova = Math.abs(anguloRelativo(r, atual.rumoFim)) >= CURVA;
      }
      if (nova) {
        atual = { tipo: 'trecho', ambiente: fora ? 'fora' : 'dentro', metros: 0, inicio: k - 1, fim: k, rumoInicio: null, rumoFim: null,
          inicioCurto: false, fimCurto: false, vias: [], mapeado: true, andar: b.andar, predio: fora ? null : b.predio,
          entra: null, sai: null, sala: null };
        if (tipo === 'entrada') {
          if (a.tipo === 'entrada') { atual.sai = a.rotulo || 'entrada'; atual.ambiente = 'fora'; atual.predio = null; atual.andar = null; } else { atual.entra = b.rotulo || 'entrada'; }
        }
        saida.push(atual);
      }
      atual.metros += m;
      atual.fim = k;
      rumoAresta(atual, r, m);
      if (fora) {
        if (tipo === 'aberto') { atual.mapeado = false; }
        if (b.via) {
          var achou = false;
          for (var v = 0; v < atual.vias.length; v++) { if (atual.vias[v][0] === b.via) { atual.vias[v][1] += m; achou = true; } }
          if (!achou) { atual.vias.push([b.via, m]); }
        }
      } else if (b.tipo === 'sala' && k < cam.length - 1 && b.rotulo) {
        atual.sala = b.rotulo;
      }
    }
    return saida.filter(function (p) { return p.tipo === 'andar' || p.metros >= 0.5 || p.entra || p.sai; });
  }

  function textoEntrada(verbo, rotulo) {
    var r = (rotulo || 'entrada').trim();
    if (r.toLowerCase().indexOf('entrada') === 0) { return verbo + ' pela ' + r.charAt(0).toLowerCase() + r.slice(1); }
    return verbo + ' por ' + r;
  }

  function instrucoes(caminhoOriginal, nomeDestino, inicio) {
    var cam = caminhoOriginal.slice();
    if (!cam.length) { return []; }
    inicio = inicio || cam[0].tipo || '';
    var referencia = null, n = cam.length;
    if (n >= 2 && cam[n - 1].aresta === 'sala' && cam[n - 2].tipo === 'porta') {
      var porta = cam[n - 2];
      if (n >= 3 && porta.aresta === 'acesso' && dist(cam[n - 3].pos, porta.pos) <= 4.0) {
        referencia = [cam[n - 3].pos, porta.pos]; cam = cam.slice(0, n - 2);
      } else {
        referencia = [porta.pos, cam[n - 1].pos]; cam = cam.slice(0, n - 1);
      }
    } else if (n >= 3 && cam[n - 1].aresta === 'acesso' && dist(cam[n - 2].pos, cam[n - 1].pos) <= 4.0) {
      referencia = [cam[n - 2].pos, cam[n - 1].pos]; cam = cam.slice(0, n - 1);
    }
    var rumoPartida = null, tamanho = cam.length;
    if (inicio === 'sala' && cam.length >= 2 && cam[1].tipo === 'porta' && cam[1].aresta === 'sala') {
      if (cam.length >= 3 && cam[2].aresta === 'acesso' && dist(cam[1].pos, cam[2].pos) <= 4.0) {
        if (dist(cam[1].pos, cam[2].pos) >= 0.05) { rumoPartida = rumoXY(cam[1].pos, cam[2].pos); }
        cam = cam.slice(2);
      } else {
        rumoPartida = rumoXY(cam[0].pos, cam[1].pos); cam = cam.slice(1);
      }
    } else if ((inicio === 'qr' || inicio === 'entrada') && cam.length >= 2 && cam[1].aresta === 'acesso' && dist(cam[0].pos, cam[1].pos) <= 4.0) {
      if (dist(cam[0].pos, cam[1].pos) >= 0.05) { rumoPartida = rumoXY(cam[0].pos, cam[1].pos); }
      cam = cam.slice(1);
    }
    var desloc = tamanho - cam.length;
    var lista = pernas(cam), passos = [], rumoAnt = null, saiuDe = null, ladoConector = null;
    for (var i = 0; i < lista.length; i++) {
      var p = lista[i];
      var base = { detalhe: '', metros: 0, giro: 0, andar: p.andar, inicio: p.inicio + desloc, fim: p.fim + desloc };
      if (p.tipo === 'andar') {
        var sobe = p.para > p.de;
        var ladoTxt = (ladoConector === 'direita' || ladoConector === 'esquerda') ? ARTIGO[p.meio] + ' ' + LADOS[ladoConector] : '';
        if (p.meio === 'elevador') {
          passos.push(Object.assign({}, base, { texto: 'Pegue o elevador até o ' + nomeAndar(p.para), seta: 'elevador', detalhe: ladoTxt }));
        } else {
          passos.push(Object.assign({}, base, { texto: (sobe ? 'Suba' : 'Desça') + ' a ' + p.meio + ' até o ' + nomeAndar(p.para),
            seta: sobe ? 'subir' : 'descer', detalhe: ladoTxt }));
        }
        rumoAnt = null; saiuDe = p.meio; ladoConector = null;
        continue;
      }
      var curto = p.metros <= CONECTOR && !p.entra && !p.sai;
      if (curto && i + 1 < lista.length && lista[i + 1].tipo === 'andar') {
        ladoConector = (rumoAnt !== null && p.rumoInicio !== null) ? lado(anguloRelativo(p.rumoInicio, rumoAnt)) : null;
        continue;
      }
      if (curto && saiuDe && i + 1 < lista.length) { continue; }
      var giro = 0, texto, seta;
      if (p.entra) { texto = textoEntrada('Entre', p.entra); seta = 'entrar'; }
      else if (p.sai) { texto = textoEntrada('Saia', p.sai); seta = 'sair'; }
      else if (saiuDe) { texto = SAIDA_VERTICAL[saiuDe]; seta = 'frente'; }
      else if (i === 0 && rumoPartida !== null && p.rumoInicio !== null) {
        giro = anguloRelativo(p.rumoInicio, rumoPartida);
        seta = lado(giro);
        texto = (inicio === 'qr' ? GIROS_QR : inicio === 'sala' ? GIROS_SALA : GIROS_ENTRADA)[seta];
        if (seta === 'volta' && inicio === 'qr') { seta = 'frente'; }
      }
      else if (i === 0 && inicio === 'gps') { texto = 'Siga a seta'; seta = 'frente'; }
      else if (i === 0 && inicio === 'entrada') { texto = 'Entre e siga em frente'; seta = 'frente'; }
      else if (rumoAnt === null || p.rumoInicio === null) { texto = 'Siga em frente'; seta = 'frente'; }
      else { giro = anguloRelativo(p.rumoInicio, rumoAnt); seta = lado(giro); texto = GIROS[seta]; }
      saiuDe = null;
      var detalhe = '';
      if (p.ambiente === 'fora' && p.vias.length) {
        var maior = p.vias[0];
        for (var w = 1; w < p.vias.length; w++) { if (p.vias[w][1] > maior[1]) { maior = p.vias[w]; } }
        detalhe = 'por ' + maior[0];
      } else if (p.ambiente === 'fora' && !p.mapeado) { detalhe = 'trecho sem caminho mapeado'; }
      else if (p.sala) { detalhe = 'atravesse: ' + p.sala; }
      var metros = p.metros >= 0.5 ? arredondar(p.metros) : 0;
      passos.push(Object.assign({}, base, { texto: texto, seta: seta, giro: arredondar(giro), detalhe: detalhe, metros: metros ? Math.max(metros, 1) : 0,
        ambiente: p.ambiente, rumo: p.rumoInicio, rumoFim: p.rumoFim }));
      if (p.rumoFim !== null) { rumoAnt = p.rumoFim; }
    }
    var ladoFinal = null;
    if (referencia && rumoAnt !== null && dist(referencia[0], referencia[1]) >= 0.05) {
      ladoFinal = lado(anguloRelativo(rumoXY(referencia[0], referencia[1]), rumoAnt));
    }
    var ultimo = caminhoOriginal[caminhoOriginal.length - 1];
    passos.push({ texto: 'Chegou: ' + (nomeDestino || 'destino'), detalhe: LADOS[ladoFinal] || '', metros: 0, seta: 'chegada', giro: 0,
      andar: ultimo.andar, inicio: caminhoOriginal.length - 1, fim: caminhoOriginal.length - 1, lado: ladoFinal });
    return passos;
  }

  /* ------------------------------------------------------------------ andar sobre a linha */
  function linhaMetros(cam) { return cam.map(function (n) { return n.pos; }); }

  /* Projeta o ponto p (metros) na linha: {s: metros desde o começo, d: distância até a linha, k: trecho}. */
  function projetar(pts, p) {
    var melhor = null, acum = 0;
    for (var k = 0; k < pts.length - 1; k++) {
      var a = pts[k], b = pts[k + 1], dx = b[0] - a[0], dy = b[1] - a[1], c2 = dx * dx + dy * dy, comp = Math.sqrt(c2);
      var t = c2 === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / c2));
      var q = [a[0] + t * dx, a[1] + t * dy], d = dist(p, q);
      if (melhor === null || d < melhor.d - 1e-9) { melhor = { s: acum + t * comp, d: d, k: k, q: q }; }
      acum += comp;
    }
    return melhor || { s: 0, d: pts.length ? dist(p, pts[0]) : 0, k: 0, q: pts[0] };
  }

  function comprimentoAte(pts, k) {
    var s = 0;
    for (var i = 0; i < k && i < pts.length - 1; i++) { s += dist(pts[i], pts[i + 1]); }
    return s;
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

  raiz.GuiaCalc = {
    xy: xy, lonlat: lonlat, distanciaGeo: distanciaGeo, dist: dist, rumo: rumo, rumoXY: rumoXY, anguloRelativo: anguloRelativo,
    rumoBussola: rumoBussola, lado: lado, nomeAndar: nomeAndar, seguir: seguir, caminho: caminho, noMaisPerto: noMaisPerto,
    pernas: pernas, instrucoes: instrucoes, projetar: projetar, pontoNaLinha: pontoNaLinha, comprimentoAte: comprimentoAte,
    linhaMetros: linhaMetros, arredondar: arredondar
  };
})(window);
