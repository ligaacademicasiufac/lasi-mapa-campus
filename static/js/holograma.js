/* Guia 3D ("holograma") do lugar, em /holograma/<tipo>/<chave>. Pedido da equipe LASI de 07/12/2026.
   O personagem conta a história publicada do lugar, com legendas e cartões de fatos. Modos:
   - AR do celular: sessão WebXR immersive-ar com hit-test (Android com ARCore): o guia fica no chão, onde a pessoa tocar;
   - AR simplificado: a câmera de trás no fundo e o guia por cima, parado no lugar pelos sensores de orientação
     (deviceorientation; no iPhone a permissão é pedida no toque); arrastar move, pinça muda o tamanho;
   - 3D sem câmera: o guia num fundo neutro, girando com o dedo;
   - texto: a história e os fatos na própria página (funciona sem JavaScript).
   Narração: a gravação da pessoa (com autorização) com a boca do guia pelo nível do áudio (Web Audio AnalyserNode), o
   vídeo da pessoa como holograma (fundo verde tirado no shader), ou a voz sintética do navegador frase por frase (boca
   pelos eventos de palavra). Sem voz no aparelho, as legendas seguem no ritmo de leitura e a tela diz isso.
   A câmera fica no celular: nada é gravado nem enviado. */
import * as THREE from '../vendor/three/three.module.min.js';
import { criarGuia, criarPessoa } from './holograma_guia3d.js';
import { anguloTela, criarPalco, gestos, orientacaoDoAparelho, suporteXR, temWebGL } from './holograma_cena.js';

const fonte = document.getElementById('holograma-dados');
if (fonte) { iniciar(JSON.parse(fonte.textContent)); }

function iniciar(D) {
  const $ = function (id) { return document.getElementById(id); };
  const palco = $('holo-palco'), canvas = $('holo-canvas'), cameraVideo = $('holo-camera'), audio = $('holo-audio'), pessoaVideo = $('holo-pessoa');
  const el = { legenda: $('holo-legenda'), cartoes: $('holo-cartoes'), dica: $('holo-dica'), selo: $('holo-selo'), tocar: $('holo-tocar'),
    legendasBt: $('holo-legendas'), trocar: $('holo-trocar'), fechar: $('holo-fechar'), progresso: $('holo-progresso'),
    narrador: $('holo-narrador'), suporte: $('holo-suporte'), rota: $('holo-rota'), modelos: $('holo-modelos-cartoes') };
  if (!palco || !canvas) { return; }
  const reduzido = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const legendas = D.legendas || [];
  const pesos = legendas.map(function (l) { return Math.max(12, (l.texto || '').length); });
  const somaPesos = pesos.reduce(function (a, b) { return a + b; }, 0) || 1;
  const inicioFracao = [];
  pesos.reduce(function (acum, p, i) { inicioFracao[i] = acum / somaPesos; return acum + p; }, 0);
  const temCamera = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  const S = { aberto: false, modo: '', xrOk: false, webgl: temWebGL(), legenda: -1, fim: false, tocando: false, pausado: false,
    comecou: false, semVoz: false, falando: false, orientacoes: 0, colocado: false, mostrados: [], aviso: '', progresso: 0 };
  let P = null, guia = null, pessoa = null, ancora = null, reticulo = null, grade = null, stream = null, sessao = null, fonteHit = null;
  let ctxAudio = null, analisador = null, amostraAudio = null, utter = null, timer = null, vigia = null, voz = null, origem = null, dicaAte = 0;
  const ligados = new WeakSet();
  const alvoQ = new THREE.Quaternion();
  let temAlvo = false;

  window.Holograma = {
    dados: D,
    estado: function () {
      return { modo: S.modo, legenda: S.legenda, texto: el.legenda ? el.legenda.textContent : '', cartoes: el.cartoes ? el.cartoes.children.length : 0,
        mostrados: S.mostrados.slice(), fim: S.fim, tocando: S.tocando, pausado: S.pausado, semVoz: S.semVoz, narracao: D.narracao,
        orientacoes: S.orientacoes, colocado: S.colocado, xrOk: S.xrOk, aberto: S.aberto, camera: !!stream, aviso: S.aviso,
        escala: ancora ? ancora.scale.x : 1, guia: guia ? guia.estado() : null, progresso: S.progresso,
        posicao: ancora ? [ancora.position.x, ancora.position.y, ancora.position.z] : null };
    },
    amostra: function () { return P ? P.amostra() : null; }
  };

  // ---------------------------------------------------------------------------------------- o que o aparelho tem
  const botoes = Array.prototype.slice.call(document.querySelectorAll('.holo-modo'));
  const botaoAR = botoes.filter(function (b) { return b.getAttribute('data-modo') === 'ar'; })[0];
  function suporte(texto) { if (el.suporte) { el.suporte.textContent = texto; } }
  if (!S.webgl) {
    botoes.forEach(function (b) { b.hidden = true; });
    suporte('Este navegador não mostra 3D. A história e os fatos estão logo abaixo, em texto.');
  } else {
    suporteXR().then(function (ok) {
      S.xrOk = ok;
      if (ok) { suporte('AR completo: o guia fica no chão, onde você tocar.'); } else if (temCamera) {
        suporte('AR simplificado: câmera e sensores do celular.');
      } else {
        if (botaoAR) { botaoAR.hidden = true; }
        suporte('Sem câmera neste aparelho: veja o guia em 3D ou leia em texto.');
      }
    });
  }
  botoes.forEach(function (b) { b.addEventListener('click', function () { abrir(b.getAttribute('data-modo'), b); }); });
  if (/[?&]modo=texto\b/.test(location.search) && $('holo-texto')) { $('holo-texto').focus(); }

  // ---------------------------------------------------------------------------------------- palco 3D
  function garantirPalco() {
    if (P) { return; }
    P = criarPalco(THREE, { canvas: canvas, fov: 64 });     // perto do campo de visão da câmera de trás em pé
    ancora = new THREE.Group();
    P.cena.add(ancora);
    guia = criarGuia(THREE, { movimentoReduzido: reduzido });
    ancora.add(guia.raiz);
    grade = new THREE.PolarGridHelper(1.6, 8, 4, 48, 0x2f7f99, 0x24566a);
    grade.material.transparent = true;
    grade.material.opacity = 0.45;
    grade.material.depthWrite = false;
    grade.visible = false;
    P.cena.add(grade);
    const geoRet = new THREE.RingGeometry(0.12, 0.16, 32).rotateX(-Math.PI / 2);
    reticulo = new THREE.Mesh(geoRet, new THREE.MeshBasicMaterial({ color: 0x7ff0ff, transparent: true, opacity: 0.9 }));
    reticulo.matrixAutoUpdate = false;
    reticulo.visible = false;
    P.cena.add(reticulo);
    if (D.video && pessoaVideo) {
      pessoa = criarPessoa(THREE, pessoaVideo, { cor: D.video.cor_chave, tolerancia: D.video.tolerancia, movimentoReduzido: reduzido,
        largura: D.video.largura_px, alturaPx: D.video.altura_px });
      pessoa.malha.position.set(0.78, 0, -0.1);
      ancora.add(pessoa.malha);
      // no 3D sem câmera, a câmera mira entre o guia e a pessoa e fica mais longe, para os dois caberem em pé
      alvoOrbita.set(0.4, 0.55, 0);
      orbita.raio = 4.3;
      orbita.theta = 0.12;
    }
    gestos(canvas, aoArrastar, aoPincar, aoTeclar);
  }

  const orbita = { theta: 0.3, phi: 0.12, raio: 3.1 };
  const alvoOrbita = new THREE.Vector3(0, 0.72, 0);
  const raycaster = new THREE.Raycaster(), chao = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), ponto = new THREE.Vector3();

  function quadro(dt, t, frame) {
    if (S.modo === '3d') {
      const c = P.camera;
      c.position.set(alvoOrbita.x + orbita.raio * Math.cos(orbita.phi) * Math.sin(orbita.theta), alvoOrbita.y + orbita.raio * Math.sin(orbita.phi),
        alvoOrbita.z + orbita.raio * Math.cos(orbita.phi) * Math.cos(orbita.theta));
      c.lookAt(alvoOrbita);
    } else if (S.modo === 'pseudo' && temAlvo) {
      P.camera.quaternion.slerp(alvoQ, reduzido ? 1 : Math.min(1, dt * 14));
    } else if (S.modo === 'xr' && frame && fonteHit) {
      const ref = P.renderer.xr.getReferenceSpace();
      const achados = frame.getHitTestResults(fonteHit);
      if (achados.length && !S.colocado) {
        const pose = achados[0].getPose(ref);
        reticulo.visible = true;
        reticulo.matrix.fromArray(pose.transform.matrix);
      } else {
        reticulo.visible = false;
      }
    }
    if (S.modo === 'xr' && S.colocado) {
      guia.virarPara(P.renderer.xr.getCamera().position);
    }
    nivelDaFala(t);
    guia.atualizar(dt);
    if (pessoa) {
      pessoa.atualizar(dt);
      const cam = S.modo === 'xr' ? P.renderer.xr.getCamera() : P.camera;
      const pc = new THREE.Vector3();
      cam.getWorldPosition(pc);
      const pp = pessoa.malha.getWorldPosition(new THREE.Vector3());
      pessoa.malha.rotation.y = Math.atan2(pc.x - pp.x, pc.z - pp.z) - ancora.rotation.y;
    }
    acompanharMidia();
    if (dicaAte && performance.now() > dicaAte) { dica(''); }
  }

  // ---------------------------------------------------------------------------------------- gestos
  function aoArrastar(dx, dy, x, y) {
    if (S.modo === '3d') {
      orbita.theta -= dx * 0.008;
      orbita.phi = Math.max(-0.1, Math.min(1.0, orbita.phi + dy * 0.005));
      return;
    }
    if (S.modo !== 'pseudo' || !S.colocado) { return; }
    const r = canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, P.camera);
    if (raycaster.ray.intersectPlane(chao, ponto)) {
      const d = Math.hypot(ponto.x - P.camera.position.x, ponto.z - P.camera.position.z);
      if (d > 0.8 && d < 9) {
        ancora.position.set(ponto.x, 0, ponto.z);
        guia.virarPara(P.camera.position);
      }
    }
  }
  function aoPincar(fator) {
    if (S.modo === '3d') { orbita.raio = Math.max(1.6, Math.min(7, orbita.raio / fator)); return; }
    if (!ancora) { return; }
    ancora.scale.setScalar(Math.max(0.4, Math.min(2.2, ancora.scale.x * fator)));
  }
  function aoTeclar(tecla) {
    if (tecla === '+' || tecla === '=') { aoPincar(1.1); return; }
    if (tecla === '-') { aoPincar(1 / 1.1); return; }
    if (S.modo === '3d') {
      if (tecla === 'ArrowLeft') { orbita.theta += 0.15; }
      if (tecla === 'ArrowRight') { orbita.theta -= 0.15; }
      if (tecla === 'ArrowUp') { orbita.phi = Math.min(1.0, orbita.phi + 0.08); }
      if (tecla === 'ArrowDown') { orbita.phi = Math.max(-0.1, orbita.phi - 0.08); }
      return;
    }
    if (S.modo === 'pseudo' && S.colocado) {
      const frente = new THREE.Vector3(0, 0, -1).applyQuaternion(P.camera.quaternion);
      frente.y = 0;
      frente.normalize();
      const lado = new THREE.Vector3(-frente.z, 0, frente.x);
      if (tecla === 'ArrowUp') { ancora.position.addScaledVector(frente, 0.25); }
      if (tecla === 'ArrowDown') { ancora.position.addScaledVector(frente, -0.25); }
      if (tecla === 'ArrowLeft') { ancora.position.addScaledVector(lado, -0.25); }
      if (tecla === 'ArrowRight') { ancora.position.addScaledVector(lado, 0.25); }
      guia.virarPara(P.camera.position);
    }
  }

  // ---------------------------------------------------------------------------------------- abrir e fechar
  function inerte(sim) {
    Array.prototype.forEach.call(document.body.children, function (n) {
      if (n !== palco && !n.contains(palco) && n.tagName !== 'SCRIPT' && n.tagName !== 'TEMPLATE') { n.inert = sim; }
    });
    if (palco.parentElement) {
      Array.prototype.forEach.call(palco.parentElement.children, function (n) {
        if (n !== palco && n.tagName !== 'SCRIPT' && n.tagName !== 'TEMPLATE') { n.inert = sim; }
      });
    }
  }

  function abrir(modo, botao) {
    origem = botao || null;
    destravarMidia();                           // dentro do toque: áudio, vídeo e voz liberados no iPhone
    if (modo === 'ar') { pedirOrientacao(); }
    S.aberto = true;
    palco.hidden = false;
    document.body.classList.add('holo-aberto');
    inerte(true);
    garantirPalco();
    P.tamanho();
    P.laco(quadro);
    if (modo === 'ar' && S.xrOk) {
      iniciarXR().catch(function () { iniciarPseudoAR(); });
    } else if (modo === 'ar') {
      iniciarPseudoAR();
    } else {
      iniciar3D();
    }
    el.fechar.focus();
  }

  function fechar() {
    S.aberto = false;
    pararNarracao();
    S.mostrados = [];
    S.fim = false;
    if (el.cartoes) { el.cartoes.innerHTML = ''; }
    mostrarLegenda(-1);
    pararCamera();
    window.removeEventListener('deviceorientation', aoOrientar);
    if (sessao) { const s = sessao; sessao = null; s.end().catch(function () {}); }
    if (P) { P.parar(); }
    palco.hidden = true;
    document.body.classList.remove('holo-aberto');
    inerte(false);
    S.modo = '';
    palco.setAttribute('data-modo', '');
    if (origem && origem.focus) { origem.focus(); }
  }

  function modo(nome, selo) {
    S.modo = nome;
    palco.setAttribute('data-modo', nome);
    if (el.selo) { el.selo.textContent = selo; }
    grade.visible = nome === '3d';
    const semCam = nome === '3d';
    rotular(el.trocar, semCam ? 'Com câmera' : 'Sem câmera', semCam ? 'camera' : 'box');
    if (el.trocar) { el.trocar.hidden = semCam && !temCamera && !S.xrOk; }
  }

  function rotular(botao, texto) {
    if (!botao) { return; }
    const s = botao.querySelector('span');
    if (s) { s.textContent = texto; } else { botao.textContent = texto; }
  }

  function dica(texto, ms) {
    if (!el.dica) { return; }
    el.dica.textContent = texto || '';
    dicaAte = texto && ms ? performance.now() + ms : 0;
  }
  function aviso(texto) { S.aviso = texto; dica(texto, 7000); }

  function iniciar3D() {
    pararCamera();
    window.removeEventListener('deviceorientation', aoOrientar);
    temAlvo = false;
    modo('3d', '3D');
    ancora.visible = true;
    ancora.position.set(0, 0, 0);
    ancora.rotation.set(0, 0, 0);
    guia.raiz.rotation.y = orbita.theta;
    guia.virarPara(new THREE.Vector3(Math.sin(orbita.theta) * 3, 0, Math.cos(orbita.theta) * 3));
    if (!S.colocado) { S.colocado = true; guia.acenar(); }
    if (!S.aviso) { dica('Arraste para girar. Pinça ou + e - para aproximar.', 5000); }
    comecarNarracao(reduzido ? 300 : 1500);
  }

  function iniciarPseudoAR() {
    modo('pseudo', 'AR simplificado');
    P.camera.position.set(0, 1.4, 0);
    P.camera.rotation.set(-0.12, 0, 0);
    ancora.visible = true;
    S.colocado = false;
    ligarCamera().then(function (ok) {
      if (!S.aberto || S.modo !== 'pseudo') { return; }
      if (!ok) {
        aviso('A câmera não foi liberada. O guia aparece em 3D, sem câmera.');
        iniciar3D();
        return;
      }
      dica('Arraste para mover o guia. Pinça para mudar o tamanho.', 6000);
      setTimeout(function () {
        if (S.modo === 'pseudo' && !S.colocado) {
          colocarNaFrente();
          if (!S.orientacoes) { aviso('Sem sensor de movimento: o guia fica parado na tela. Arraste para mover.'); }
        }
      }, 900);
    });
    window.addEventListener('deviceorientation', aoOrientar);
  }

  function posicionarNaFrente() {
    const frente = new THREE.Vector3(0, 0, -1).applyQuaternion(P.camera.quaternion);
    frente.y = 0;
    if (frente.lengthSq() < 1e-4) { frente.set(0, 0, -1); }
    frente.normalize();
    ancora.position.copy(P.camera.position).addScaledVector(frente, 2.8);
    ancora.position.y = 0;
    ancora.rotation.set(0, 0, 0);
    guia.virarPara(P.camera.position);
  }
  function colocarNaFrente() {
    if (S.colocado) { return; }
    posicionarNaFrente();
    S.colocado = true;
    S.semSensorAoColocar = S.orientacoes === 0;
    guia.acenar();
    comecarNarracao(reduzido ? 300 : 1600);
  }

  function pedirOrientacao() {
    const DOE = window.DeviceOrientationEvent;
    if (DOE && typeof DOE.requestPermission === 'function') {
      try { DOE.requestPermission().catch(function () {}); } catch (e) { /* sem permissão: o guia fica parado */ }
    }
  }
  function aoOrientar(ev) {
    if (ev.alpha === null && ev.beta === null) { return; }
    S.orientacoes += 1;
    if (S.orientacoes === 1 && S.aviso.indexOf('Sem sensor') === 0) { S.aviso = ''; dica('Arraste para mover o guia. Pinça para mudar o tamanho.', 5000); }
    orientacaoDoAparelho(THREE, alvoQ, ev.alpha || 0, ev.beta || 0, ev.gamma || 0, anguloTela());
    if (!temAlvo && P) { P.camera.quaternion.copy(alvoQ); }
    temAlvo = true;
    if (S.modo === 'pseudo' && S.colocado && S.semSensorAoColocar && P) {
      // o guia foi colocado antes do primeiro sensor: volta para a frente de quem segura o celular
      S.semSensorAoColocar = false;
      P.camera.quaternion.copy(alvoQ);
      posicionarNaFrente();
    }
    if (S.modo === 'pseudo' && !S.colocado && stream) { colocarNaFrente(); }
  }

  function ligarCamera() {
    if (stream) { palco.classList.add('com-camera'); return Promise.resolve(true); }
    if (!temCamera) { return Promise.resolve(false); }
    return navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false }).then(function (s) {
      if (!S.aberto) { s.getTracks().forEach(function (t) { t.stop(); }); return false; }
      stream = s;
      cameraVideo.srcObject = s;
      const p = cameraVideo.play();
      if (p && p.catch) { p.catch(function () {}); }
      palco.classList.add('com-camera');
      return true;
    }).catch(function () { return false; });
  }
  function pararCamera() {
    if (stream) { stream.getTracks().forEach(function (t) { t.stop(); }); stream = null; }
    if (cameraVideo) { cameraVideo.srcObject = null; }
    palco.classList.remove('com-camera');
  }

  function iniciarXR() {
    pararCamera();
    return navigator.xr.requestSession('immersive-ar', { requiredFeatures: ['hit-test'], optionalFeatures: ['dom-overlay', 'local-floor'],
      domOverlay: { root: palco } }).then(function (s) {
      sessao = s;
      P.renderer.xr.enabled = true;
      P.renderer.xr.setReferenceSpaceType('local');
      return P.renderer.xr.setSession(s).then(function () { return s.requestReferenceSpace('viewer'); });
    }).then(function (viewer) {
      return sessao.requestHitTestSource({ space: viewer });
    }).then(function (fh) {
      fonteHit = fh;
      modo('xr', 'AR do celular');
      palco.classList.add('is-xr');
      ancora.visible = false;
      S.colocado = false;
      dica('Aponte o celular para o chão e toque na tela para colocar o guia.');
      P.laco(quadro);
      sessao.addEventListener('select', function () {
        if (!reticulo.visible || S.colocado) { return; }
        ancora.position.setFromMatrixPosition(reticulo.matrix);
        ancora.visible = true;
        reticulo.visible = false;
        S.colocado = true;
        dica('');
        guia.acenar();
        comecarNarracao(reduzido ? 300 : 1600);
      });
      sessao.addEventListener('end', function () {
        fonteHit = null;
        sessao = null;
        palco.classList.remove('is-xr');
        P.renderer.xr.enabled = false;
        if (S.aberto) { S.colocado = false; iniciar3D(); P.laco(quadro); }
      });
    });
  }
  // na sessão WebXR, tocar nos botões e na legenda não coloca o guia no chão
  ['holo-topo', 'holo-base'].forEach(function (classe) {
    const area = palco.querySelector('.' + classe);
    if (area) { area.addEventListener('beforexrselect', function (ev) { ev.preventDefault(); }); }
  });

  // ---------------------------------------------------------------------------------------- áudio e voz
  function destravarMidia() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!ctxAudio && AC) { ctxAudio = new AC(); }
      if (ctxAudio && ctxAudio.state === 'suspended') { ctxAudio.resume().catch(function () {}); }
    } catch (e) { ctxAudio = null; }
    const midia = D.narracao === 'gravacao' ? audio : D.narracao === 'video' ? pessoaVideo : null;
    const url = D.narracao === 'gravacao' ? D.audio : (D.video ? D.video.url : '');
    if (midia && url && !midia.getAttribute('src')) {
      midia.src = url;
      midia.preload = 'auto';
      midia.muted = true;
      const p = midia.play();
      if (p && p.then) { p.then(function () { if (!S.tocando) { midia.pause(); } midia.muted = false; }).catch(function () { midia.muted = false; }); }
      ligarAnalisador(midia);
    }
    if (D.narracao === 'sintetica' && 'speechSynthesis' in window && window.SpeechSynthesisUtterance) {
      try {
        window.speechSynthesis.cancel();
        const u = new window.SpeechSynthesisUtterance(' ');
        u.volume = 0;
        window.speechSynthesis.speak(u);
      } catch (e) { S.semVoz = true; }
      escolherVoz();
      if (window.speechSynthesis.addEventListener) { window.speechSynthesis.addEventListener('voiceschanged', escolherVoz); }
    }
  }
  function escolherVoz() {
    const vozes = (window.speechSynthesis && window.speechSynthesis.getVoices()) || [];
    voz = vozes.filter(function (v) { return /^pt[-_]BR/i.test(v.lang); })[0] || vozes.filter(function (v) { return /^pt/i.test(v.lang); })[0] || null;
  }
  function ligarAnalisador(midia) {
    if (!ctxAudio || ligados.has(midia)) { return; }
    try {
      const fonteMidia = ctxAudio.createMediaElementSource(midia);
      analisador = ctxAudio.createAnalyser();
      analisador.fftSize = 512;
      amostraAudio = new Uint8Array(analisador.fftSize);
      fonteMidia.connect(analisador);
      analisador.connect(ctxAudio.destination);
      ligados.add(midia);
    } catch (e) { analisador = null; }
  }

  function nivelDaFala(t) {
    if (!guia) { return; }
    if (!S.tocando || S.pausado) { return; }
    if (D.narracao === 'gravacao' && !audio.paused) {
      if (analisador) {
        analisador.getByteTimeDomainData(amostraAudio);
        let soma = 0;
        for (let i = 0; i < amostraAudio.length; i++) { const v = (amostraAudio[i] - 128) / 128; soma += v * v; }
        guia.falar(Math.min(1, Math.sqrt(soma / amostraAudio.length) * 5));
      } else {
        guia.falar(0.35 + 0.35 * Math.abs(Math.sin(t / 90)));
      }
    } else if (D.narracao === 'sintetica' && (S.falando || S.semVoz)) {
      // voz sem eventos de palavra (alguns Android) ou sem voz: boca no ritmo de sílabas
      guia.falar(0.25 + 0.45 * Math.abs(Math.sin(t / 85)) * Math.abs(Math.sin(t / 233)));
    }
  }

  // ---------------------------------------------------------------------------------------- legendas e cartões
  function mostrarLegenda(i) {
    S.legenda = i;
    if (el.legenda) { el.legenda.textContent = i >= 0 && legendas[i] ? legendas[i].texto : ''; }
    progresso(legendas.length ? (i + 1) / legendas.length : 1);
  }
  function progresso(p) {
    S.progresso = Math.max(0, Math.min(1, p));
    if (el.progresso) { el.progresso.style.width = Math.round(S.progresso * 100) + '%'; }
    const fatos = D.fatos || [];
    for (let k = 0; k < fatos.length; k++) {
      if (S.mostrados.indexOf(k) < 0 && S.progresso >= (k + 1) / (fatos.length + 1)) { mostrarCartao(k); }
    }
  }
  function mostrarCartao(k) {
    S.mostrados.push(k);
    if (!el.cartoes || !el.modelos) { return; }
    const modelo = el.modelos.content.querySelector('[data-fato="' + k + '"]');
    if (!modelo) { return; }
    const li = modelo.cloneNode(true);
    el.cartoes.appendChild(li);
    while (el.cartoes.children.length > 2) { el.cartoes.removeChild(el.cartoes.firstElementChild); }
    setTimeout(function () {
      if (!li.parentNode) { return; }
      li.classList.add('is-saindo');
      setTimeout(function () { if (li.parentNode) { li.parentNode.removeChild(li); } }, reduzido ? 0 : 320);
    }, 9000);
  }
  function indiceNoTempo(fracao) {
    let i = 0;
    while (i + 1 < inicioFracao.length && inicioFracao[i + 1] <= fracao) { i += 1; }
    return i;
  }

  // ---------------------------------------------------------------------------------------- narração
  function midiaAtual() { return D.narracao === 'gravacao' ? audio : D.narracao === 'video' ? pessoaVideo : null; }

  function comecarNarracao(atraso) {
    if (S.comecou) { return; }
    S.comecou = true;
    setTimeout(function () { if (S.aberto) { tocarDe(0); } }, atraso || 0);
  }

  function tocarDe(i) {
    S.fim = false;
    S.tocando = true;
    S.pausado = false;
    botaoTocar();
    if (el.rota) { el.rota.hidden = true; }
    const m = midiaAtual();
    if (m) {
      if (i === 0) { try { m.currentTime = 0; } catch (e) { /* ainda sem metadados */ } }
      m.muted = false;
      const p = m.play();
      if (p && p.catch) {
        p.catch(function () {
          if (!S.tocando) { return; }
          S.semVoz = true;
          aviso('O navegador não tocou o áudio. As legendas seguem no ritmo de leitura.');
          lerFrase(Math.max(0, S.legenda));
        });
      }
      return;
    }
    if (!S.semVoz && 'speechSynthesis' in window && window.SpeechSynthesisUtterance) { falarFrase(i); } else { lerFrase(i); }
  }

  function falarFrase(i) {
    if (i >= legendas.length) { terminar(); return; }
    mostrarLegenda(i);
    const u = new window.SpeechSynthesisUtterance(legendas[i].texto);
    u.lang = 'pt-BR';
    if (voz) { u.voice = voz; }
    let comecouFala = false;
    u.onstart = function () { comecouFala = true; S.falando = true; };
    u.onboundary = function () { if (guia) { guia.falar(0.95); } };
    u.onend = function () {
      S.falando = false;
      if (u !== utter || S.pausado || !S.tocando) { return; }
      falarFrase(i + 1);
    };
    u.onerror = function (ev) {
      if (u !== utter || S.pausado || (ev && (ev.error === 'interrupted' || ev.error === 'canceled'))) { return; }
      semVozAgora(i);
    };
    utter = u;
    window.speechSynthesis.speak(u);
    clearTimeout(vigia);
    vigia = setTimeout(function () {
      if (!comecouFala && u === utter && S.tocando && !S.pausado) { semVozAgora(i); }
    }, 2500);
  }
  function semVozAgora(i) {
    S.semVoz = true;
    utter = null;
    try { window.speechSynthesis.cancel(); } catch (e) { /* sem voz */ }
    if (el.narrador) { el.narrador.textContent = 'Sem voz sintética neste aparelho: as legendas seguem no ritmo de leitura.'; }
    lerFrase(i);
  }
  function lerFrase(i) {
    clearTimeout(timer);
    if (i >= legendas.length) { terminar(); return; }
    mostrarLegenda(i);
    const ms = Math.min(9, Math.max(2.4, (legendas[i].texto || '').length / 14)) * 1000;
    timer = setTimeout(function () { if (S.tocando && !S.pausado) { lerFrase(i + 1); } }, ms);
  }

  function acompanharMidia() {
    const m = midiaAtual();
    if (!m || !S.tocando || S.pausado || S.semVoz) { return; }
    const dur = (isFinite(m.duration) && m.duration > 0) ? m.duration : (D.audio_duracao || (D.video && D.video.duracao_s) || 0);
    if (!dur) { return; }
    const fracao = m.currentTime / dur;
    const i = indiceNoTempo(fracao);
    if (i !== S.legenda) { mostrarLegenda(i); } else { progresso(Math.max(S.progresso, fracao)); }
  }
  [audio, pessoaVideo].forEach(function (m) {
    if (!m) { return; }
    m.addEventListener('ended', function () { if (m === midiaAtual() && S.tocando) { terminar(); } });
  });

  function pausar() {
    if (!S.tocando || S.pausado) { return; }
    S.pausado = true;
    clearTimeout(timer);
    clearTimeout(vigia);
    const m = midiaAtual();
    if (m && !S.semVoz) { m.pause(); } else if ('speechSynthesis' in window) { utter = null; window.speechSynthesis.cancel(); }
    botaoTocar();
  }
  function continuar() {
    if (!S.pausado) { return; }
    S.pausado = false;
    const m = midiaAtual();
    if (m && !S.semVoz) {
      const p = m.play();
      if (p && p.catch) { p.catch(function () {}); }
    } else if (!S.semVoz && 'speechSynthesis' in window && window.SpeechSynthesisUtterance) {
      falarFrase(Math.max(0, S.legenda));
    } else {
      lerFrase(Math.max(0, S.legenda));
    }
    botaoTocar();
  }
  function terminar() {
    S.tocando = false;
    S.pausado = false;
    S.fim = true;
    S.falando = false;
    clearTimeout(timer);
    clearTimeout(vigia);
    progresso(1);
    if (el.legenda) { el.legenda.textContent = 'Fim da história. Toque em "Ouvir de novo" ou leia o texto na página.'; }
    if (el.rota) { el.rota.hidden = false; }
    botaoTocar();
    if (guia) { guia.acenar(1.2); }
  }
  function pararNarracao() {
    S.tocando = false;
    S.pausado = false;
    S.comecou = false;
    clearTimeout(timer);
    clearTimeout(vigia);
    utter = null;
    if ('speechSynthesis' in window) { try { window.speechSynthesis.cancel(); } catch (e) { /* sem voz */ } }
    [audio, pessoaVideo].forEach(function (m) { if (m) { m.pause(); } });
    botaoTocar();
  }
  function botaoTocar() {
    if (!el.tocar) { return; }
    rotular(el.tocar, S.fim ? 'Ouvir de novo' : (S.tocando && !S.pausado) ? 'Pausar' : 'Continuar');
    el.tocar.setAttribute('aria-label', S.fim ? 'Ouvir a história de novo' : (S.tocando && !S.pausado) ? 'Pausar a narração' : 'Continuar a narração');
  }

  // ---------------------------------------------------------------------------------------- botões
  if (el.tocar) {
    el.tocar.addEventListener('click', function () {
      if (S.fim) {
        S.mostrados = [];
        if (el.cartoes) { el.cartoes.innerHTML = ''; }
        S.semVoz = S.semVoz && D.narracao === 'sintetica' ? S.semVoz : false;
        destravarMidia();
        tocarDe(0);
      } else if (!S.tocando) {
        destravarMidia();
        S.comecou = true;
        tocarDe(0);
      } else if (S.pausado) { continuar(); } else { pausar(); }
    });
  }
  if (el.legendasBt) {
    el.legendasBt.addEventListener('click', function () {
      const sem = palco.classList.toggle('sem-legendas');
      el.legendasBt.setAttribute('aria-pressed', sem ? 'false' : 'true');
    });
  }
  if (el.trocar) {
    el.trocar.addEventListener('click', function () {
      if (S.modo === 'xr' && sessao) { sessao.end().catch(function () {}); return; }
      if (S.modo === '3d') {
        pedirOrientacao();
        if (S.xrOk) { iniciarXR().catch(function () { iniciarPseudoAR(); }); } else { iniciarPseudoAR(); }
      } else {
        iniciar3D();
      }
    });
  }
  if (el.fechar) { el.fechar.addEventListener('click', fechar); }
  document.addEventListener('keydown', function (ev) { if (S.aberto && ev.key === 'Escape') { fechar(); } });
  window.addEventListener('pagehide', function () { if ('speechSynthesis' in window) { window.speechSynthesis.cancel(); } pararCamera(); });
}
