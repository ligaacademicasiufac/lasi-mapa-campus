/* Holograma (07/12/2026): camada 3D do guia com câmera em /ar (pacote B). Pedido: "navegação em tempo real AR".
   Por cima da câmera (ou do fundo escuro, sem câmera): uma seta 3D que aponta para onde ir, uma trilha de marcas no chão
   à frente na rota, o guia da LASI que anda junto e aponta o caminho (opção), comemoração na chegada, vibração antes das
   curvas e instruções por voz (opção, ou tocando na instrução). O rumo da bússola passa por um filtro de Kalman simples
   (ar_nav_calc.js). Quando o celular tem WebXR immersive-ar (Android com ARCore), o botão "AR do celular" abre a sessão
   com a mesma camada presa ao chão de verdade. A lógica do caminho continua toda no ar.js: esta camada só lê o estado
   (window.GuiaAR) e desenha. Sem WebGL, nada muda: a seta 2D, o modo só bússola e os passos em texto seguem como antes. */
import * as THREE from '../vendor/three/three.module.min.js';
import { criarGuia } from './holograma_guia3d.js';
import { anguloTela, criarPalco, orientacaoDoAparelho, suporteXR, temWebGL } from './holograma_cena.js';

const E = window.GuiaAR, C = window.GuiaCalc, N = window.ArNavCalc;
const tela = document.getElementById('guia-ar');
const modelos = document.getElementById('ar-nav-modelos');
if (E && C && N && tela && modelos) { iniciar(); }

function iniciar() {
  const reduzido = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const webgl = temWebGL();
  // o filtro de Kalman do rumo vale mesmo sem WebGL (a seta 2D também fica mais estável)
  E.filtroRumo = new N.FiltroRumo();
  const pegar = function (nome) { return modelos.content.querySelector('[data-ar-nav="' + nome + '"]'); };
  const opcoes = pegar('opcoes'), canvasModelo = pegar('canvas'), botaoVoz = pegar('botao-voz'), botaoXR = pegar('botao-xr'), chegada = pegar('chegada');
  const depois = pegar('depois');
  const detalheAtual = document.getElementById('guia-ar-detalhe');
  if (depois && detalheAtual && detalheAtual.parentNode) { detalheAtual.parentNode.insertBefore(depois, detalheAtual.nextSibling); }
  const comecar = document.getElementById('guia-ar-comecar');
  if (opcoes && comecar && comecar.parentNode) { comecar.parentNode.insertBefore(opcoes, comecar); }
  const caixaBotoes = tela.querySelector('.guia-ar-botoes');
  if (caixaBotoes && botaoVoz) { caixaBotoes.appendChild(botaoVoz); }
  if (caixaBotoes && botaoXR) { caixaBotoes.appendChild(botaoXR); }
  const base = tela.querySelector('.guia-ar-base');
  if (base && chegada) { base.insertBefore(chegada, base.firstChild); }
  const $ = function (id) { return document.getElementById(id); };
  const op3d = $('ar-nav-3d'), opJunto = $('ar-nav-junto'), opVoz = $('ar-nav-voz');
  if (!webgl) {
    [op3d, opJunto].forEach(function (c) { if (c && c.parentElement) { c.parentElement.hidden = true; } });
  }

  const S = { ativo: false, voz: false, ultimoTexto: '', ultimoPasso: -1, avisado: -1, chegou: false, ancora: E.ancora || '', marcas: 0,
    xr: false, xrOk: false, chaoXR: 0, orientacoes: 0, vibracoes: [], falas: [], quadros: 0, angulo: 0 };
  window.ArNav = { estado: function () { return { ativo: S.ativo, voz: S.voz, marcas: S.marcas, xr: S.xr, xrOk: S.xrOk, chegou: S.chegou,
    guia: guia ? guia.estado() : null, guiaVisivel: guia ? guia.raiz.visible : false, vibracoes: S.vibracoes.slice(), falas: S.falas.slice(),
    quadros: S.quadros, angulo: S.angulo, orientacoes: S.orientacoes, rumo: E.rumo }; },
    amostra: function () { return P ? P.amostra() : null; } };

  // ---------------------------------------------------------------------------------------- voz
  function falar(texto, prioridade) {
    S.falas.push(texto);
    if (!S.voz || !('speechSynthesis' in window) || !window.SpeechSynthesisUtterance) { return; }
    try {
      if (prioridade) { window.speechSynthesis.cancel(); }
      const u = new window.SpeechSynthesisUtterance(texto);
      u.lang = 'pt-BR';
      const vozes = window.speechSynthesis.getVoices() || [];
      const v = vozes.filter(function (x) { return /^pt[-_]BR/i.test(x.lang); })[0];
      if (v) { u.voice = v; }
      window.speechSynthesis.speak(u);
    } catch (e) { /* sem voz no aparelho */ }
  }
  function ligarVoz(sim) {
    S.voz = sim;
    if (opVoz) { opVoz.checked = sim; }
    if (botaoVoz) {
      botaoVoz.setAttribute('aria-pressed', sim ? 'true' : 'false');
      botaoVoz.textContent = sim ? 'Voz ligada' : 'Voz';
    }
    if (!sim && 'speechSynthesis' in window) { window.speechSynthesis.cancel(); }
  }
  if (opVoz) { opVoz.addEventListener('change', function () { ligarVoz(opVoz.checked); }); }
  if (botaoVoz) {
    botaoVoz.addEventListener('click', function () {
      ligarVoz(!S.voz);
      if (S.voz) { falar(textoInstrucao(), true); }
    });
  }
  const instrucao = $('guia-ar-instrucao');
  function textoInstrucao() {
    const d = $('guia-ar-detalhe'), m = $('guia-ar-metros');
    const metros = m && m.textContent ? ', ' + m.textContent.replace(/ m$/, ' metros') : '';
    const detalhe = d && d.textContent ? ' ' + d.textContent.charAt(0).toUpperCase() + d.textContent.slice(1) + '.' : '';
    return ((instrucao && instrucao.textContent) || '') + metros + '.' + detalhe;
  }
  if (instrucao) {
    // sob demanda: tocar na instrução lê em voz alta (mesmo com a voz desligada)
    instrucao.addEventListener('click', function () {
      const antes = S.voz;
      S.voz = true;
      falar(textoInstrucao(), true);
      S.voz = antes;
    });
  }

  function vibrar(padrao) {
    S.vibracoes.push(padrao);
    if (navigator.vibrate) { try { navigator.vibrate(padrao); } catch (e) { /* sem vibração */ } }
  }

  // ---------------------------------------------------------------------------------------- cena
  let P = null, guia = null, mundo = null, seta = null, pulso = null, fonteXR = null, sessao = null, cameraAntes = false;
  const marcas = [];
  const alvoQ = new THREE.Quaternion();
  let temAlvo = false;
  const MAX_MARCAS = 12;

  function montar() {
    if (P || !webgl || !canvasModelo) { return; }
    tela.insertBefore(canvasModelo, tela.children[1] || null);
    P = criarPalco(THREE, { canvas: canvasModelo, fov: 64 });
    P.camera.position.set(0, 1.4, 0);
    mundo = new THREE.Group();
    P.cena.add(mundo);
    // seta 3D: chevron extrudado, ciano com contorno claro
    const forma = new THREE.Shape();
    forma.moveTo(0, 0.42); forma.lineTo(0.3, 0.05); forma.lineTo(0.12, 0.05); forma.lineTo(0.12, -0.32);
    forma.lineTo(-0.12, -0.32); forma.lineTo(-0.12, 0.05); forma.lineTo(-0.3, 0.05); forma.closePath();
    const geoSeta = new THREE.ExtrudeGeometry(forma, { depth: 0.05, bevelEnabled: false });
    geoSeta.translate(0, 0, -0.025);
    seta = new THREE.Group();
    const corpoSeta = new THREE.Mesh(geoSeta, new THREE.MeshBasicMaterial({ color: 0x5fe3ff, transparent: true, opacity: 0.92, depthWrite: false }));
    corpoSeta.rotation.x = -Math.PI / 2 + 0.55;    // quase deitada, apontando para -z, com a ponta erguida para a seta ser lida de longe
    const contorno = new THREE.LineSegments(new THREE.EdgesGeometry(geoSeta), new THREE.LineBasicMaterial({ color: 0xffffff }));
    contorno.rotation.x = corpoSeta.rotation.x;
    seta.add(corpoSeta);
    seta.add(contorno);
    seta.scale.setScalar(0.8);
    seta.renderOrder = 5;
    mundo.add(seta);
    // marcas da trilha no chão
    const geoMarca = new THREE.ShapeGeometry((function () {
      const s = new THREE.Shape();
      s.moveTo(0, 0.22); s.lineTo(0.2, -0.06); s.lineTo(0.08, -0.06); s.lineTo(0, 0.06); s.lineTo(-0.08, -0.06); s.lineTo(-0.2, -0.06); s.closePath();
      return s;
    })());
    for (let i = 0; i < MAX_MARCAS; i++) {
      const m = new THREE.Mesh(geoMarca, new THREE.MeshBasicMaterial({ color: 0x7ff0ff, transparent: true, opacity: 0.8, depthWrite: false,
        side: THREE.DoubleSide }));
      m.rotation.order = 'YXZ';
      m.visible = false;
      m.renderOrder = 3;
      mundo.add(m);
      marcas.push(m);
    }
    // pulso no chão quando um QR corrige a posição
    pulso = new THREE.Mesh(new THREE.RingGeometry(0.3, 0.38, 40).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0x7ad3a3, transparent: true, opacity: 0, depthWrite: false }));
    pulso.position.set(0, 0.02, -1.2);
    mundo.add(pulso);
    guia = criarGuia(THREE, { movimentoReduzido: reduzido });
    guia.raiz.scale.setScalar(0.72);
    guia.raiz.visible = false;
    mundo.add(guia.raiz);
    P.laco(quadro);
  }

  function aoOrientar(ev) {
    if (ev.beta === null || ev.beta === undefined) { return; }
    S.orientacoes += 1;
    // só inclinação e giro do celular: o rumo vem da bússola filtrada (E.rumo) e entra nas posições
    orientacaoDoAparelho(THREE, alvoQ, 0, ev.beta || 0, ev.gamma || 0, anguloTela());
    temAlvo = true;
  }

  function anguloDaSeta() {
    const s = $('guia-ar-seta');
    const tipo = s ? (s.getAttribute('data-seta') || 'frente') : 'frente';
    const ang = s ? Number(s.getAttribute('data-angulo')) || 0 : 0;
    if (tipo === 'frente') { return { tipo: tipo, angulo: ang }; }
    return { tipo: tipo, angulo: N.MANOBRA[tipo] !== undefined ? N.MANOBRA[tipo] : 0 };
  }

  function posRelativa(d, rel, y) {
    const r = rel * Math.PI / 180;
    return new THREE.Vector3(d * Math.sin(r), y || 0, -d * Math.cos(r));
  }

  function quadro(dt, t, frame) {
    S.quadros += 1;
    if (E.aberto && !tela.hidden) { acompanharPassos(); }      // voz, vibração e "Depois" valem mesmo sem a camada 3D
    const aberto = E.aberto && !tela.hidden && op3d && op3d.checked;
    tela.classList.toggle('com-3d', !!aberto);
    if (!aberto) { mundo.visible = false; return; }
    mundo.visible = true;
    // câmera: no AR do celular, a pose vem do WebXR; senão, a inclinação do aparelho
    if (S.xr && frame) {
      const cam = P.renderer.xr.getCamera();
      const fr = new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion);
      const yaw = Math.atan2(-fr.x, -fr.z);
      mundo.position.set(cam.position.x, S.chaoXR === null ? cam.position.y - 1.4 : S.chaoXR, cam.position.z);
      mundo.rotation.set(0, yaw, 0);
    } else if (temAlvo) {
      P.camera.quaternion.slerp(alvoQ, reduzido ? 1 : Math.min(1, dt * 12));
    } else {
      P.camera.rotation.set(-0.32, 0, 0);
    }
    const a = anguloDaSeta();
    S.angulo = a.angulo;
    const vertical = a.tipo === 'subir' || a.tipo === 'descer' || a.tipo === 'elevador';
    // nos passos de escada e elevador o desenho 2D explica melhor; na chegada quem comemora é o guia 3D
    tela.classList.toggle('ar-nav-seta-2d', vertical);
    seta.visible = !vertical && !E.chegou;
    const bob = reduzido ? 0 : 0.06 * Math.sin(t / 260);
    seta.position.copy(posRelativa(1.9 + bob, 0, 0.62));
    seta.rotation.set(0, -a.angulo * Math.PI / 180, 0);
    // trilha: pela rota quando há GPS bom e bússola; senão, em linha reta na direção da seta
    let lista = [];
    if (!E.chegou && !vertical) {
      if (E.pos && E.linha && E.rumo !== null && E.rumo !== undefined && !E.modoInterno && !E.gpsRuim) {
        lista = N.marcosAFrente(E.linha, C.xy(E.pos), E.rumo, 2, 22);
      } else {
        for (let k = 0; k < 6; k++) { lista.push([3 + 2 * k, a.angulo]); }
      }
    }
    S.marcas = Math.min(lista.length, MAX_MARCAS);
    for (let i = 0; i < MAX_MARCAS; i++) {
      const m = marcas[i];
      // a marca colada no pé (menos de 3 m) cairia atrás da instrução, no pé da tela: fica escondida
      if (i >= lista.length || lista[i][0] < 3) { m.visible = false; continue; }
      const p = posRelativa(lista[i][0], lista[i][1], 0.02);
      const prox = i + 1 < lista.length ? posRelativa(lista[i + 1][0], lista[i + 1][1], 0.02) : posRelativa(lista[i][0] + 2, lista[i][1], 0.02);
      m.position.copy(p);
      m.rotation.set(-Math.PI / 2, 0, 0);
      m.rotation.y = Math.atan2(-(prox.x - p.x), -(prox.z - p.z));
      m.visible = true;
      m.scale.setScalar(1 + lista[i][0] / 10);       // as marcas de longe crescem um pouco para continuar visíveis
      const onda = reduzido ? 0 : 0.25 * Math.max(0, Math.sin(t / 180 - i * 0.6));
      m.material.opacity = Math.max(0.2, 0.9 - lista[i][0] / 30) + onda;
    }
    // o guia anda com você (ou aparece na chegada)
    const junto = opJunto && opJunto.checked;
    const olho = S.xr ? P.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3()) : P.camera.position;
    if (E.chegou) {
      if (!S.chegou) {
        S.chegou = true;
        guia.raiz.visible = true;
        guia.raiz.position.copy(posRelativa(2.6, 0, 0));
        guia.virarPara(olho);
        guia.comemorar(3.2);
        if (chegada) { chegada.hidden = false; }
        falar('Você chegou: ' + ((E.dados && E.dados.destino && E.dados.destino.nome) || 'destino') + '.', true);
      }
      guia.virarPara(olho);
    } else {
      if (S.chegou) { S.chegou = false; if (chegada) { chegada.hidden = true; } }
      guia.raiz.visible = !!junto && !vertical;
      if (guia.raiz.visible) {
        // o guia vai uns 6 m à frente, na trilha: acima da seta na tela, sem cobrir a seta
        const alvo = lista.length ? lista[Math.min(2, lista.length - 1)] : [5.5, a.angulo];
        const pos = posRelativa(Math.max(4, Math.min(7, alvo[0])), alvo[1], 0.12 + (reduzido ? 0 : 0.05 * Math.sin(t / 400)));
        guia.raiz.position.lerp(pos, Math.min(1, dt * 3));
        guia.virarPara(olho);
        const depois = lista.length > 4 ? posRelativa(lista[4][0], lista[4][1], 0.9) : posRelativa(10, a.angulo, 0.9);
        guia.apontar(depois.sub(guia.raiz.position).normalize());
      } else {
        guia.apontar(null);
      }
    }
    // QR que corrigiu a posição: um pulso verde no chão
    if (E.ancora && E.ancora !== S.ancora) {
      S.ancora = E.ancora;
      pulso.material.opacity = 1;
      pulso.scale.setScalar(0.6);
      vibrar([30, 40, 30]);
    }
    if (pulso.material.opacity > 0) {
      pulso.material.opacity = Math.max(0, pulso.material.opacity - dt * 0.8);
      pulso.scale.multiplyScalar(1 + dt * 1.2);
    }
    guia.atualizar(dt);
  }

  // ---------------------------------------------------------------------------------------- curvas, voz e vibração
  function proximaInstrucao() {
    if (!depois) { return; }
    const seguinte = E.passos && !E.chegou ? E.passos[E.atual + 1] : null;
    const t = seguinte && seguinte.seta !== 'chegada' ? 'Depois: ' + seguinte.texto.charAt(0).toLowerCase() + seguinte.texto.slice(1) +
      (seguinte.metros ? ' (' + seguinte.metros + ' m)' : '') : '';
    if (depois.textContent !== t) { depois.textContent = t; }
    depois.hidden = !t;
  }

  function acompanharPassos() {
    proximaInstrucao();
    if (!E.passos) { return; }
    // instrução nova (passo seguinte ou rota refeita): lida em voz alta quando a voz está ligada
    const texto = (instrucao && instrucao.textContent) || '';
    if (texto && texto !== S.ultimoTexto) {
      S.ultimoTexto = texto;
      S.ultimoPasso = E.atual;
      if (!E.chegou) { falar(textoInstrucao(), true); }
    }
    // aviso antes da curva: só ao ar livre, com a posição do GPS na rota
    const prox = E.passos[E.atual + 1];
    if (!prox || E.chegou || E.modoInterno || E.gpsRuim || !E.pos || !E.linha || !E.sFim) { return; }
    const s0 = C.projetar(E.linha, C.xy(E.pos)).s;
    const faltam = E.sFim[E.atual] - s0;
    const padrao = N.avisoDeCurva(faltam, prox.seta, S.avisado === E.atual, 8);
    if (padrao) {
      S.avisado = E.atual;
      vibrar(padrao);
      falar('Em ' + Math.max(1, Math.round(faltam)) + ' metros, ' + (prox.texto.charAt(0).toLowerCase() + prox.texto.slice(1)), true);
    }
  }

  // ---------------------------------------------------------------------------------------- WebXR (Android com ARCore)
  function abrirXR() {
    cameraAntes = !!E.stream;
    if (E.stream) { E.stream.getTracks().forEach(function (tr) { tr.stop(); }); E.stream = null; }
    const v = $('guia-ar-video');
    if (v) { v.srcObject = null; }
    return navigator.xr.requestSession('immersive-ar', { optionalFeatures: ['dom-overlay', 'local-floor'], domOverlay: { root: tela } })
      .then(function (s) {
        sessao = s;
        P.renderer.xr.enabled = true;
        const tipoChao = (s.enabledFeatures || []).indexOf('local-floor') >= 0 ? 'local-floor' : 'local';
        P.renderer.xr.setReferenceSpaceType(tipoChao);
        S.chaoXR = tipoChao === 'local-floor' ? 0 : null;
        return P.renderer.xr.setSession(s);
      }).then(function () {
        S.xr = true;
        tela.classList.add('is-xr');
        if (botaoXR) { botaoXR.textContent = 'Sair do AR'; }
        P.laco(quadro);
        sessao.addEventListener('end', function () {
          S.xr = false;
          sessao = null;
          tela.classList.remove('is-xr');
          P.renderer.xr.enabled = false;
          mundo.position.set(0, 0, 0);
          mundo.rotation.set(0, 0, 0);
          if (botaoXR) { botaoXR.textContent = 'AR do celular'; }
          P.laco(quadro);
          if (cameraAntes && E.aberto) { const b = $('guia-ar-camera'); if (b) { b.click(); } }
        });
      });
  }
  if (botaoXR) {
    botaoXR.addEventListener('click', function () {
      if (sessao) { sessao.end().catch(function () {}); return; }
      abrirXR().catch(function () { botaoXR.hidden = true; });
    });
  }

  // ---------------------------------------------------------------------------------------- ligar e desligar com o guia
  const observador = new MutationObserver(function () {
    const aberto = !tela.hidden;
    if (aberto && !S.ativo) {
      S.ativo = true;
      montar();
      if (P) { P.tamanho(); P.laco(quadro); }
      window.addEventListener('deviceorientation', aoOrientar);
      if (opVoz && opVoz.checked) { ligarVoz(true); }
      S.ultimoPasso = -1;
      S.ultimoTexto = '';
    } else if (!aberto && S.ativo) {
      S.ativo = false;
      window.removeEventListener('deviceorientation', aoOrientar);
      if (sessao) { sessao.end().catch(function () {}); }
      if (P) { P.parar(); }
      if ('speechSynthesis' in window) { window.speechSynthesis.cancel(); }
      S.chegou = false;
      if (chegada) { chegada.hidden = true; }
    }
  });
  observador.observe(tela, { attributes: true, attributeFilter: ['hidden'] });
  if (webgl) {
    suporteXR().then(function (ok) { S.xrOk = ok; if (botaoXR) { botaoXR.hidden = !ok; } });
  }
  if (op3d) { op3d.addEventListener('change', function () { tela.classList.toggle('com-3d', op3d.checked && S.ativo); }); }
}
