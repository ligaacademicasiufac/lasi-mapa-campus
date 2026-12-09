/* Pacote B (Guia): guia com câmera (AR) e bússola, em /ar.
   - Baixa a árvore de caminhos até o destino (o pedido leva só o destino).
   - Ao ar livre: posição do GPS (watchPosition), seta para um ponto 10 m à frente na rota, distância até a próxima
     curva, uma instrução curta de cada vez e chegada quando falta pouco.
   - Dentro do prédio: posição pelo QR lido (âncora na planta) e bússola; o botão "Cheguei aqui" passa ao próximo
     passo e um QR novo corrige a posição. A seta interna é aproximada (a tela diz isso).
   - Câmera, GPS e QR lido ficam no celular. Nada é enviado nem gravado. */
(function () {
  'use strict';
  var C = window.GuiaCalc;
  var raiz = document.getElementById('guia-ar-inicio');
  if (!C || !raiz) { return; }
  document.documentElement.classList.add('js-guia');

  var GPS_BOM = 15, GPS_RUIM = 30, A_FRENTE_M = 10, DESVIO_M = 25, TTL_QR_MIN = 30;
  var $ = function (id) { return document.getElementById(id); };
  var tela = $('guia-ar'), video = $('guia-ar-video'), seta = $('guia-ar-seta');
  var el = {
    nome: $('guia-ar-nome'), metros: $('guia-ar-metros'), instrucao: $('guia-ar-instrucao'), detalhe: $('guia-ar-detalhe'),
    alerta: $('guia-ar-alerta'), gps: $('guia-ar-gps'), bussola: $('guia-ar-bussola'), cheguei: $('guia-ar-cheguei'),
    passos: $('guia-ar-passos'), camera: $('guia-ar-camera'), lista: $('guia-ar-lista'), ol: $('guia-ar-ol'),
    fechar: $('guia-ar-fechar'), progresso: $('guia-ar-progresso'), comecar: $('guia-ar-comecar'), estado: $('guia-ar-estado'),
    previa: $('guia-ar-previa'), origens: $('guia-ar-origens')
  };
  var E = {
    dados: null, arv: null, cam: null, passos: null, linha: null, sFim: [], total: 0, atual: 0, inicioTipo: '',
    pos: null, acc: null, rumo: null, rumoFonte: '', rumoSuave: null, chegou: false, aberto: false, stream: null,
    watch: null, ultimoRumoEm: 0, giroMostrado: 0, desvios: 0, detector: null, lendo: false, modoInterno: false,
    rotaFeitaEm: 0, ancora: raiz.getAttribute('data-aqui') || '', gpsRuim: false, bussolaNegada: false, abertoEm: 0
  };
  window.GuiaAR = E;      // para os testes e para quem quiser inspecionar no navegador

  // --------------------------------------------------------------------------------------- setas
  var modelos = document.getElementById('guia-modelos-setas');
  function trocarSeta(destino, tipo) {
    if (!destino || !modelos) { return; }
    var novo = modelos.content.querySelector('[data-seta="' + tipo + '"]');
    if (!novo || destino.getAttribute('data-seta') === tipo) { return; }
    var g = destino.querySelector('.guia-seta-giro');
    g.innerHTML = novo.querySelector('.guia-seta-giro').innerHTML;
    destino.setAttribute('data-seta', tipo);
  }
  function girar(graus) {
    // ângulo contínuo: a seta não dá a volta inteira ao passar de 179 para -179
    var atual = E.giroMostrado, alvo = C.anguloRelativo(graus, 0);
    var delta = C.anguloRelativo(alvo, C.anguloRelativo(atual, 0));
    E.giroMostrado = atual + delta;
    seta.querySelector('.guia-seta-giro').style.transform = 'rotate(' + E.giroMostrado.toFixed(1) + 'deg)';
    seta.setAttribute('data-angulo', String(Math.round(alvo)));
  }

  // --------------------------------------------------------------------------------------- dados da árvore
  function urlArvore() {
    var semEscadas = $('guia-ar-sem-escadas');
    return raiz.getAttribute('data-arvore') + '?para=' + encodeURIComponent(raiz.getAttribute('data-para')) +
      (semEscadas && semEscadas.checked ? '&sem_escadas=1' : '');
  }
  var carregando = null;
  function carregar() {
    if (!raiz.getAttribute('data-para')) { return Promise.reject(new Error('sem destino')); }
    var url = urlArvore();
    if (carregando && carregando.url === url) { return carregando.p; }
    var p = fetch(url, { headers: { Accept: 'application/json' } }).then(function (r) {
      if (!r.ok) { throw new Error('HTTP ' + r.status); }
      return r.json();
    }).then(function (d) { E.dados = d; E.arv = d.arvore; return d; });
    carregando = { url: url, p: p };
    return p;
  }

  // --------------------------------------------------------------------------------------- QR lido antes
  function ancoraGuardada() {
    try {
      var a = JSON.parse(localStorage.getItem('guia-aqui') || 'null');
      if (a && a.codigo && Date.now() - a.quando < TTL_QR_MIN * 60000) { return a; }
    } catch (e) { /* armazenamento indisponível */ }
    return null;
  }
  function prepararOrigens() {
    if (!el.origens) { return; }
    var guardada = ancoraGuardada();
    if (!E.ancora && guardada) {
      var min = Math.max(1, Math.round((Date.now() - guardada.quando) / 60000));
      var rotulo = document.createElement('label');
      rotulo.className = 'check';
      rotulo.innerHTML = '<input type="radio" name="origem" value="qr:' + guardada.codigo + '"> <span></span>';
      rotulo.querySelector('span').textContent = 'QR ' + guardada.codigo + ' lido há ' + min + ' min (' + (guardada.predio || '') + ', ' + (guardada.andar || '') + ')';
      el.origens.appendChild(rotulo);
    }
  }
  function origemEscolhida() {
    var marcado = document.querySelector('input[name="origem"]:checked');
    return marcado ? marcado.value : 'gps';
  }

  // --------------------------------------------------------------------------------------- rota no celular
  function montarRota(inicioNo, tipoInicio, pontoGps) {
    var cam = C.caminho(E.arv, inicioNo);
    if (pontoGps) {
      cam[0].aresta = 'aberto';
      cam.unshift({ pos: C.xy(pontoGps), ll: pontoGps, andar: null, predio: null, tipo: 'gps', rotulo: '', aresta: null, via: '' });
    }
    E.cam = cam;
    E.linha = cam.map(function (n) { return n.pos; });
    E.inicioTipo = tipoInicio;
    E.passos = C.instrucoes(cam, E.dados.destino.nome, tipoInicio === 'gps' ? 'gps' : '');
    E.sFim = E.passos.map(function (p) { return C.comprimentoAte(E.linha, p.fim); });
    E.total = C.comprimentoAte(E.linha, E.linha.length - 1);
    E.atual = 0;
    E.chegou = false;
    E.rotaFeitaEm = Date.now();
    desenharLista();
    mostrar();
  }

  function itensDosPassos(passos, ol) {
    passos.forEach(function (p, i) {
      var li = document.createElement('li');
      li.setAttribute('data-passo', String(i));
      var s = modelos ? modelos.content.querySelector('[data-seta="' + p.seta + '"]') : null;
      if (s) { var c = s.cloneNode(true); c.setAttribute('class', 'guia-seta-mini'); li.appendChild(c); }
      var corpo = document.createElement('span');
      var forte = document.createElement('strong');
      forte.textContent = p.texto;
      corpo.appendChild(forte);
      if (p.detalhe) { var d = document.createElement('span'); d.className = 'small muted'; d.textContent = p.detalhe; corpo.appendChild(d); }
      li.appendChild(corpo);
      var m = document.createElement('span');
      m.className = 'small muted nowrap';
      m.textContent = p.metros ? p.metros + ' m' : '';
      li.appendChild(m);
      ol.appendChild(li);
    });
    return ol;
  }
  function desenharLista() {
    if (!el.ol) { return; }
    el.ol.innerHTML = '';
    itensDosPassos(E.passos, el.ol);
    if (el.previa) {
      el.previa.innerHTML = '';
      var ol = document.createElement('ol');
      ol.className = 'guia-passos';
      el.previa.appendChild(itensDosPassos(E.passos, ol));
    }
  }

  /* Prévia em texto sem GPS: os passos a partir da entrada do prédio mais perto do destino (pela árvore). */
  function previaDaEntrada() {
    if (!el.previa || !E.arv) { return false; }
    var tipoSaida = E.arv.tipos_no.indexOf('saida'), melhor = null;
    E.arv.nos.forEach(function (n, i) { if (n[8] === tipoSaida && (melhor === null || n[3] < E.arv.nos[melhor][3])) { melhor = i; } });
    if (melhor === null) { return false; }
    var n = E.arv.nos[melhor];
    var passos = C.instrucoes(C.caminho(E.arv, melhor), E.dados.destino.nome, '');
    el.previa.innerHTML = '';
    var p = document.createElement('p');
    p.className = 'small';
    p.textContent = 'A partir da ' + ((n[9] >= 0 ? E.arv.nomes[n[9]] : 'entrada') || 'entrada').toLowerCase() + ' (' + Math.round(n[3]) + ' m):';
    el.previa.appendChild(p);
    var ol = document.createElement('ol');
    ol.className = 'guia-passos mt-8';
    el.previa.appendChild(itensDosPassos(passos, ol));
    return true;
  }

  function passoInterno(p) { return p && (p.ambiente === 'dentro' || p.seta === 'subir' || p.seta === 'descer' || p.seta === 'elevador'); }

  // --------------------------------------------------------------------------------------- tela do guia
  function texto(elemento, t) { if (elemento && elemento.textContent !== t) { elemento.textContent = t; } }
  function alerta(t) { if (!el.alerta) { return; } el.alerta.hidden = !t; texto(el.alerta, t || ''); }
  function avisoTemporario(t, ms) { E.aviso = { texto: t, ate: Date.now() + (ms || 6000) }; alerta(t); }

  function mostrar() {
    if (!E.passos) { return; }
    var p = E.passos[Math.min(E.atual, E.passos.length - 1)];
    var interno = passoInterno(p) && !E.chegou;
    var soBussola = !interno && !E.chegou && E.gpsRuim;          // GPS fraco: seta pela bússola e o rumo do trecho
    E.modoInterno = interno;
    tela.setAttribute('data-passo', String(E.atual));
    tela.setAttribute('data-modo', E.chegou ? 'chegou' : interno ? 'interno' : soBussola ? 'bussola' : 'externo');
    tela.classList.toggle('is-chegou', E.chegou);
    texto(el.instrucao, p.texto);
    texto(el.detalhe, p.detalhe || '');
    if (el.cheguei) { el.cheguei.hidden = !(interno || soBussola) || p.seta === 'chegada'; }
    if (el.ol) {
      Array.prototype.forEach.call(el.ol.children, function (li, i) { li.classList.toggle('is-atual', i === E.atual); });
    }
    var restante = E.total;
    if (E.pos && !interno && !soBussola) {
      var pr = C.projetar(E.linha, C.xy(E.pos));
      restante = Math.max(0, E.total - pr.s);
    } else if (E.sFim.length) {
      restante = Math.max(0, E.total - (E.atual ? E.sFim[E.atual - 1] : 0));
    }
    if (el.progresso) { el.progresso.style.width = (E.total ? Math.round(100 * (1 - restante / E.total)) : 100) + '%'; }
    if (E.chegou) {
      trocarSeta(seta, 'chegada'); girar(0);
      texto(el.metros, '');
      alerta('');
      return;
    }
    var vertical = p.seta === 'subir' || p.seta === 'descer' || p.seta === 'elevador';
    if (vertical) {
      trocarSeta(seta, p.seta); girar(0);
      texto(el.metros, '');
      return;
    }
    trocarSeta(seta, E.rumo !== null || p.seta === 'chegada' ? (p.seta === 'chegada' ? 'chegada' : 'frente') : p.seta);
    var alvoRumo = null, metros = p.metros;
    if (!interno && !soBussola && E.pos) {
      var q = C.xy(E.pos), pr2 = C.projetar(E.linha, q);
      var alvo = C.pontoNaLinha(E.linha, Math.min(E.total, pr2.s + A_FRENTE_M));
      alvoRumo = C.rumoXY(q, alvo);
      metros = Math.max(0, Math.round(E.sFim[E.atual] - pr2.s));
    } else if (p.rumo !== null && p.rumo !== undefined) {
      alvoRumo = p.rumo;
    }
    if (E.rumo !== null && alvoRumo !== null) {
      girar(alvoRumo - E.rumo);
    } else {
      girar(0);          // sem bússola: a seta mostra a manobra do passo (direita, esquerda...)
    }
    texto(el.metros, metros ? metros + ' m' : '');
    if (E.aviso && Date.now() < E.aviso.ate) {
      alerta(E.aviso.texto);           // aviso recente (QR lido, câmera negada) fica alguns segundos, mesmo com a bússola mexendo
    } else if (interno) {
      alerta('Dentro do prédio a seta é aproximada. ' + (E.lendo ? 'Aponte a câmera para o próximo QR code para corrigir a posição.' :
        'No próximo QR code, leia com a câmera do celular e toque em "Continuar o guia" para corrigir a posição.'));
    } else if (soBussola) {
      alerta('GPS fraco (±' + Math.round(E.acc) + ' m): a seta segue a bússola e o rumo do trecho. Toque em "Cheguei aqui" a cada passo; a posição volta quando o sinal melhorar.');
    } else if (E.rumo === null && Date.now() - E.abertoEm > 4000) {
      alerta(E.bussolaNegada ? 'Sem permissão para a bússola: a seta mostra para que lado virar em cada passo.' :
        'Bússola indisponível: a seta mostra para que lado virar em cada passo.');
    } else {
      alerta('');
    }
  }

  function avancar() {
    if (!E.passos) { return; }
    if (E.atual < E.passos.length - 1) { E.atual += 1; }
    if (E.passos[E.atual].seta === 'chegada') { chegar(); return; }
    vibrar(40);
    mostrar();
  }

  function chegar() {
    if (E.chegou) { return; }
    E.chegou = true;
    E.atual = E.passos.length - 1;
    vibrar([90, 60, 90]);
    try { localStorage.removeItem('guia-destino'); } catch (e) { /* sem armazenamento */ }
    mostrar();
  }

  function vibrar(padrao) { if (navigator.vibrate) { try { navigator.vibrate(padrao); } catch (e) { /* sem vibração */ } } }

  /* Com o guia aberto (tela cheia), o resto da página fica inerte: o Tab e o leitor de tela não saem do guia. */
  function inerte(sim) {
    var trocar = function (n) { if (n !== tela && !n.contains(tela) && n.tagName !== 'SCRIPT' && n.tagName !== 'TEMPLATE') { n.inert = sim; } };
    Array.prototype.forEach.call(document.body.children, trocar);
    if (tela.parentElement) { Array.prototype.forEach.call(tela.parentElement.children, trocar); }
  }

  // --------------------------------------------------------------------------------------- GPS
  function aoPosicionar(pos) {
    var ll = [pos.coords.longitude, pos.coords.latitude];
    E.acc = pos.coords.accuracy;
    E.gpsRuim = E.acc > GPS_RUIM;
    if (el.gps) {
      texto(el.gps, 'GPS ±' + Math.round(E.acc) + ' m');
      el.gps.classList.toggle('is-bom', E.acc <= GPS_BOM);
      el.gps.classList.toggle('is-ruim', E.gpsRuim);
    }
    if (E.gpsRuim && E.pos) { mostrar(); return; }        // fica com a última posição boa (modo só bússola)
    E.pos = ll;
    if (!E.arv) { return; }
    if (!E.cam || (E.inicioTipo === 'gps' && fora(ll))) {
      if (E.cam && E.modoInterno) { mostrar(); return; }
      var no = C.noMaisPerto(E.arv, ll, 150);
      if (no === null) {
        texto(el.instrucao, 'Você está a mais de 150 m de um caminho do campus.');
        texto(el.detalhe, 'Use o app de mapas do celular até chegar perto do campus.');
        texto(el.metros, '');
        return;
      }
      montarRota(no, 'gps', ll);
      return;
    }
    if (E.modoInterno) { mostrar(); return; }
    var pr = C.projetar(E.linha, C.xy(ll));
    while (E.atual < E.passos.length - 1 && E.sFim[E.atual] - pr.s <= Math.max(4, Math.min(E.acc, 12)) && !passoInterno(E.passos[E.atual + 1])) {
      E.atual += 1;
      vibrar(40);
    }
    if (E.atual < E.passos.length - 1 && passoInterno(E.passos[E.atual + 1]) && E.sFim[E.atual] - pr.s <= Math.max(6, Math.min(E.acc, 15))) {
      E.atual += 1;                                                 // chegou à entrada: daqui em diante, passos internos
    }
    if (E.total - pr.s <= Math.max(8, Math.min(E.acc, 20)) && !passoInterno(E.passos[Math.max(0, E.passos.length - 2)])) {
      chegar();
      return;
    }
    mostrar();
  }

  function fora(ll) {
    if (!E.linha || E.modoInterno) { return false; }
    var pr = C.projetar(E.linha, C.xy(ll));
    if (pr.d > Math.max(DESVIO_M, (E.acc || 0) * 1.5)) { E.desvios += 1; } else { E.desvios = 0; }
    return E.desvios >= 2 && Date.now() - E.rotaFeitaEm > 3000;
  }

  function aoErroGps(e) {
    if (el.gps) { texto(el.gps, 'GPS indisponível'); el.gps.classList.add('is-ruim'); }
    if (!E.cam) {
      texto(el.instrucao, e && e.code === 1 ? 'Você não permitiu usar a localização.' : 'Não deu para achar sua posição agora.');
      texto(el.detalhe, 'Leia um QR code de porta ou veja os passos em texto.');
    }
  }

  // --------------------------------------------------------------------------------------- bússola
  function novoRumo(r, fonte, precisao) {
    if (r === null || isNaN(r)) { return; }
    var rad = r * Math.PI / 180;
    if (E.rumoSuave === null) { E.rumoSuave = [Math.sin(rad), Math.cos(rad)]; } else {
      E.rumoSuave = [E.rumoSuave[0] * 0.75 + Math.sin(rad) * 0.25, E.rumoSuave[1] * 0.75 + Math.cos(rad) * 0.25];
    }
    E.rumo = (Math.atan2(E.rumoSuave[0], E.rumoSuave[1]) * 180 / Math.PI + 360) % 360;
    if (E.filtroRumo) { E.rumo = E.filtroRumo.passo(r, precisao, Date.now()); }   // holograma (07/12/2026): filtro de Kalman do rumo (ar_nav_calc.js)
    E.rumoFonte = fonte;
    E.ultimoRumoEm = Date.now();
    if (el.bussola) {
      var ruim = precisao !== undefined && precisao !== null && (precisao < 0 || precisao > 25);
      texto(el.bussola, ruim ? 'Bússola: calibre (faça um 8 com o celular)' : 'Bússola ligada');
      el.bussola.classList.toggle('is-bom', !ruim);
      el.bussola.classList.toggle('is-ruim', ruim);
    }
    if (E.aberto) { mostrar(); }
  }
  function aoOrientarAbsoluto(ev) {
    if (ev.alpha === null || ev.alpha === undefined || ev.absolute === false) { return; }
    novoRumo(C.rumoBussola(ev.alpha, ev.beta || 0, ev.gamma || 0), 'absoluta');
  }
  function aoOrientar(ev) {
    if (typeof ev.webkitCompassHeading === 'number') { novoRumo(ev.webkitCompassHeading, 'ios', ev.webkitCompassAccuracy); return; }
    if (ev.absolute === true && ev.alpha !== null) { novoRumo(C.rumoBussola(ev.alpha, ev.beta || 0, ev.gamma || 0), 'absoluta'); }
  }
  function ligarBussola() {
    // os ouvintes entram sempre: sem permissão o navegador só não manda os eventos (e a tela diz isso)
    window.addEventListener('deviceorientationabsolute', aoOrientarAbsoluto);
    window.addEventListener('deviceorientation', aoOrientar);
    E.bussolaNegada = false;
    if (window.DeviceOrientationEvent && typeof window.DeviceOrientationEvent.requestPermission === 'function') {
      // iPhone (e navegadores novos): o pedido precisa vir do toque no botão "Começar"
      var pedido;
      try { pedido = window.DeviceOrientationEvent.requestPermission(); } catch (e) { return Promise.resolve(); }
      return Promise.resolve(pedido).then(function (r) {
        E.bussolaNegada = r === 'denied';
        if (E.bussolaNegada && el.bussola) { texto(el.bussola, 'Bússola sem permissão'); el.bussola.classList.add('is-ruim'); }
      }).catch(function () {});
    }
    return Promise.resolve();
  }

  // --------------------------------------------------------------------------------------- câmera e leitura de QR
  function ligarCamera(tentativa) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { semCamera(); return Promise.resolve(); }
    return navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false }).then(function (s) {
      if (!E.aberto || E.stream) { s.getTracks().forEach(function (t) { t.stop(); }); return; }   // guia fechado ou câmera já ligada
      E.stream = s;
      video.srcObject = s;                     // a tela do guia já está visível (abrir): o vídeo recebe os quadros
      var tocar = video.play();
      if (tocar && tocar.catch) { tocar.catch(function () {}); }
      tela.classList.remove('sem-camera');
      tela.setAttribute('data-camera', '1');
      texto(el.camera, 'Sem câmera');
      cameraParou(s, tentativa || 0);
      lerQr();
    }).catch(function () { semCamera('A câmera não foi liberada: o guia segue só com a seta.'); });
  }
  // 08/12/2026: a câmera pode parar sozinha (outro app pegou a câmera, uma ligação, o navegador encerrou a trilha).
  // Com o guia aberto, liga de novo até 2 vezes; depois segue só com a seta. stop() do próprio guia não dispara "ended".
  function cameraParou(s, tentativa) {
    s.getVideoTracks().forEach(function (t) {
      t.addEventListener('ended', function () {
        if (E.stream !== s || !E.aberto) { return; }
        s.getTracks().forEach(function (x) { x.stop(); });
        E.stream = null;
        video.srcObject = null;
        if (tentativa >= 2) { semCamera('A câmera parou: o guia segue só com a seta.'); return; }
        setTimeout(function () { if (E.aberto && !E.stream) { ligarCamera(tentativa + 1); } }, 300);
      });
    });
  }
  function semCamera(msg) {
    if (E.stream) { E.stream.getTracks().forEach(function (t) { t.stop(); }); E.stream = null; }
    video.srcObject = null;
    tela.classList.add('sem-camera');
    tela.setAttribute('data-camera', '0');
    texto(el.camera, 'Com câmera');
    if (msg) { avisoTemporario(msg); }
  }
  function codigoDoQr(valor) {
    var m = /\/q\/(Q\d{4,6})\b/i.exec(valor || '');
    return m ? m[1].toUpperCase() : '';
  }
  E.codigoDoQr = codigoDoQr;
  function lerQr() {
    if (!('BarcodeDetector' in window) || E.lendo) { return; }
    try { E.detector = new window.BarcodeDetector({ formats: ['qr_code'] }); } catch (e) { return; }
    E.lendo = true;
    var passo = function () {
      if (!E.stream || !E.aberto) { E.lendo = false; return; }
      E.detector.detect(video).then(function (achados) {
        achados.forEach(function (a) { usarQr(codigoDoQr(a.rawValue)); });
      }).catch(function () {}).then(function () { setTimeout(passo, 700); });
    };
    setTimeout(passo, 700);
  }
  function usarQr(codigo) {
    if (!codigo || !E.dados) { return false; }
    if ((E.dados.qrs_destino || []).indexOf(codigo) >= 0) { chegar(); return true; }
    var a = E.dados.ancoras[codigo];
    if (!a || (E.inicioTipo === 'qr' && E.ancora === codigo)) { return false; }
    E.ancora = codigo;
    montarRota(a.no, 'qr');
    vibrar([40, 40, 40]);
    avisoTemporario('Posição corrigida pelo QR ' + codigo + ' (' + a.predio + ', ' + a.andar + ').');
    return true;
  }
  E.usarQr = usarQr;

  // --------------------------------------------------------------------------------------- abrir e fechar
  function abrir() {
    var origem = origemEscolhida();
    var querCamera = $('guia-ar-com-camera') ? $('guia-ar-com-camera').checked : true;
    if (el.comecar) { el.comecar.disabled = true; }
    ligarBussola();          // no iPhone o pedido precisa vir do toque no botão; o guia não espera a resposta
    // a tela do guia abre na hora (a câmera só desenha quadros num vídeo visível) e a rota chega em seguida
    E.aberto = true;
    E.abertoEm = Date.now();
    tela.hidden = false;
    document.body.classList.add('guia-ar-aberto');
    inerte(true);
    texto(el.instrucao, 'Preparando o guia...');
    texto(el.detalhe, '');
    texto(el.metros, '');
    if (querCamera) { ligarCamera(); } else { semCamera(); }
    carregar().then(function () {
      texto(el.nome, E.dados.destino.nome);
      try { localStorage.setItem('guia-destino', JSON.stringify({ para: raiz.getAttribute('data-para'), nome: E.dados.destino.nome, quando: Date.now() })); } catch (e) { /* sem armazenamento */ }
      if (origem.indexOf('qr:') === 0 && E.dados.ancoras[origem.slice(3)]) {
        E.ancora = origem.slice(3);
        montarRota(E.dados.ancoras[E.ancora].no, 'qr');
      } else {
        texto(el.instrucao, 'Procurando sua posição pelo GPS...');
        texto(el.detalhe, 'Fique ao ar livre por alguns segundos.');
      }
      if ('geolocation' in navigator) {
        E.watch = navigator.geolocation.watchPosition(aoPosicionar, aoErroGps, { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 });
      } else if (!E.cam) {
        aoErroGps(null);
      }
      el.instrucao.focus();
      if (el.estado) { texto(el.estado, ''); }
    }).catch(function () {
      texto(el.instrucao, 'Não deu para carregar a rota.');
      texto(el.detalhe, 'Confira a conexão e tente de novo. Os passos em texto estão em Como chegar.');
      if (el.estado) { texto(el.estado, 'Não deu para carregar a rota. Confira a conexão e tente de novo.'); }
      semCamera();
      el.instrucao.focus();
    }).then(function () { if (el.comecar) { el.comecar.disabled = false; } });
  }

  function fechar() {
    E.aberto = false;
    tela.hidden = true;
    document.body.classList.remove('guia-ar-aberto');
    inerte(false);
    if (E.watch !== null) { navigator.geolocation.clearWatch(E.watch); E.watch = null; }
    window.removeEventListener('deviceorientationabsolute', aoOrientarAbsoluto);
    window.removeEventListener('deviceorientation', aoOrientar);
    semCamera();
    E.cam = null; E.passos = null; E.pos = null; E.chegou = false;
    if (el.comecar) { el.comecar.focus(); }
  }

  // --------------------------------------------------------------------------------------- busca do destino
  function ligarBusca() {
    var campo = $('guia-ar-busca'), saida = $('guia-ar-resultados');
    if (!campo || !saida) { return; }
    var espera = null;
    campo.addEventListener('input', function () {
      clearTimeout(espera);
      var q = campo.value.trim();
      if (q.length < 2) { saida.innerHTML = ''; return; }
      espera = setTimeout(function () {
        fetch(raiz.getAttribute('data-busca') + '?q=' + encodeURIComponent(q)).then(function (r) { return r.json(); }).then(function (d) {
          saida.innerHTML = '';
          d.resultados.filter(function (r) { return r.tipo === 'sala' || r.tipo === 'local'; }).forEach(function (r) {
            var li = document.createElement('li'), a = document.createElement('a');
            a.className = 'btn btn-secondary btn-block';
            a.href = raiz.getAttribute('data-base') + '?para=' + encodeURIComponent(r.tipo + ':' + r.chave);
            var forte = document.createElement('strong');
            forte.textContent = r.titulo;
            a.appendChild(forte);
            li.appendChild(a);
            saida.appendChild(li);
          });
        }).catch(function () { /* sem rede: o formulário continua funcionando */ });
      }, 220);
    });
  }

  // --------------------------------------------------------------------------------------- ligações
  ligarBusca();
  prepararOrigens();
  if (raiz.getAttribute('data-para')) {
    carregar().then(function () {
      // prévia em texto (alternativa sem câmera): a partir do QR escolhido, se houver
      var origem = origemEscolhida();
      if (origem.indexOf('qr:') === 0 && E.dados.ancoras[origem.slice(3)]) {
        montarRota(E.dados.ancoras[origem.slice(3)].no, 'qr');
        E.cam = null;
      } else if (el.previa && !previaDaEntrada()) {
        el.previa.textContent = 'Os passos aparecem quando o GPS achar sua posição. Sem GPS, use Como chegar.';
      }
    }).catch(function () {
      if (el.estado) { texto(el.estado, 'Não deu para carregar a rota até este destino.'); }
    });
  }
  if (el.comecar) { el.comecar.addEventListener('click', abrir); }
  if (el.fechar) { el.fechar.addEventListener('click', fechar); }
  if (el.cheguei) { el.cheguei.addEventListener('click', avancar); }
  if (el.passos) {
    el.passos.addEventListener('click', function () {
      el.lista.hidden = !el.lista.hidden;
      el.passos.setAttribute('aria-expanded', el.lista.hidden ? 'false' : 'true');
    });
  }
  if (el.camera) { el.camera.addEventListener('click', function () { if (E.stream) { semCamera(); } else { ligarCamera(); } }); }
  document.addEventListener('keydown', function (ev) {
    if (!E.aberto) { return; }
    if (ev.key === 'Escape') { fechar(); }
    if ((ev.key === 'ArrowRight' || ev.key === 'Enter') && E.modoInterno && document.activeElement === el.instrucao) { avancar(); }
  });
  // o QR guardado no aparelho entra na lista depois do carregamento: o ouvinte fica no grupo inteiro
  if (el.origens) {
    el.origens.addEventListener('change', function (ev) {
      var r = ev.target;
      if (!E.arv || !r || r.name !== 'origem') { return; }
      if (r.value.indexOf('qr:') === 0 && E.dados.ancoras[r.value.slice(3)]) { montarRota(E.dados.ancoras[r.value.slice(3)].no, 'qr'); E.cam = null; } else { previaDaEntrada(); }
    });
  }
  var semEscadas = $('guia-ar-sem-escadas');
  if (semEscadas) {
    semEscadas.addEventListener('change', function () {
      carregando = null; E.arv = null;
      carregar().then(function () {
        var origem = origemEscolhida();
        if (origem.indexOf('qr:') === 0 && E.dados.ancoras[origem.slice(3)]) { montarRota(E.dados.ancoras[origem.slice(3)].no, 'qr'); E.cam = null; } else { previaDaEntrada(); }
      }).catch(function () {});
    });
  }
})();
