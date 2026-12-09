/* Guia 3D ("holograma"): palco three.js comum ao guia do lugar (/holograma) e à camada 3D do guia com câmera (/ar).
   - criarPalco: renderizador com fundo transparente (a câmera ou o fundo da página aparecem por trás), cena, câmera,
     ajuste ao tamanho da tela, densidade de pixels que cai sozinha quando o celular está lento, laço que para quando a
     aba some e amostra de pixels para os testes.
   - orientacaoDoAparelho: quaternion da câmera a partir de alpha, beta e gamma do DeviceOrientation (a mesma conta do
     antigo DeviceOrientationControls do three.js, MIT), com a orientação da tela.
   - temWebGL, suporteXR: o que o aparelho oferece. */

export function temWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
  } catch (e) {
    return false;
  }
}

/* Promise<boolean>: sessão WebXR immersive-ar disponível (Chrome do Android com ARCore). */
export function suporteXR() {
  if (!navigator.xr || !navigator.xr.isSessionSupported || !window.isSecureContext) { return Promise.resolve(false); }
  return navigator.xr.isSessionSupported('immersive-ar').catch(function () { return false; });
}

export function anguloTela() {
  if (screen.orientation && typeof screen.orientation.angle === 'number') { return screen.orientation.angle; }
  return typeof window.orientation === 'number' ? window.orientation : 0;
}

const graus = Math.PI / 180;

export function orientacaoDoAparelho(THREE, q, alpha, beta, gamma, orientTela) {
  const euler = new THREE.Euler(beta * graus, alpha * graus, -gamma * graus, 'YXZ');
  const q1 = new THREE.Quaternion(-Math.sqrt(0.5), 0, 0, Math.sqrt(0.5));    // olha pela traseira do aparelho, não pelo topo
  const q0 = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), -(orientTela || 0) * graus);
  q.setFromEuler(euler);
  q.multiply(q1);
  q.multiply(q0);
  return q;
}

export function criarPalco(THREE, opcoes) {
  const op = opcoes || {};
  const canvas = op.canvas;
  const renderer = new THREE.WebGLRenderer({ canvas: canvas, alpha: true, antialias: true, powerPreference: 'default' });
  let densidade = Math.min(2, window.devicePixelRatio || 1);
  renderer.setPixelRatio(densidade);
  renderer.setClearColor(0x000000, 0);
  const cena = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(op.fov || 60, 1, 0.05, 80);
  let rodando = null, ultimo = 0, lentos = 0, quadros = 0;

  function tamanho() {
    const w = canvas.clientWidth || window.innerWidth, h = canvas.clientHeight || window.innerHeight;
    if (!w || !h) { return; }
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', tamanho);
  tamanho();

  function laco(fn) {
    rodando = fn;
    ultimo = 0;
    renderer.setAnimationLoop(function (t, quadro) {
      const dt = ultimo ? Math.min(0.1, (t - ultimo) / 1000) : 0.016;
      ultimo = t;
      quadros += 1;
      // celular lento (mais de 45 ms por quadro em 40 dos últimos 60): menos pixels por ponto
      if (dt > 0.045) { lentos += 1; }
      if (quadros % 60 === 0) {
        if (lentos > 40 && densidade > 1 && !renderer.xr.isPresenting) { densidade = 1; renderer.setPixelRatio(1); tamanho(); }
        lentos = 0;
      }
      fn(dt, t, quadro);
      renderer.render(cena, camera);
    });
  }
  function parar() { renderer.setAnimationLoop(null); }
  function aoMudarVisibilidade() {
    if (document.hidden) { renderer.setAnimationLoop(null); } else if (rodando && !renderer.xr.isPresenting) { laco(rodando); }
  }
  document.addEventListener('visibilitychange', aoMudarVisibilidade);

  /* Para os testes: renderiza e conta os pixels desenhados (o fundo é transparente). */
  function amostra() {
    renderer.render(cena, camera);
    const gl = renderer.getContext();
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    let n = 0, ciano = 0, verde = 0, azul = 0;
    for (let i = 0; i < px.length; i += 4) {
      if (px[i + 3] <= 8) { continue; }
      const r = px[i], g = px[i + 1], b = px[i + 2];
      n += 1;
      if (b > r + 20 && g > r + 10 && Math.abs(g - b) < 70) { ciano += 1; }
      if (g > 120 && g > r + 40 && g > b + 40) { verde += 1; }          // fundo verde que deveria ter saído
      if (b > 110 && b > r + 40 && b > g + 40) { azul += 1; }           // roupa azul da figura do vídeo de teste
    }
    return { largura: w, altura: h, desenhados: n, ciano: ciano, verde: verde, azul: azul, total: w * h };
  }

  function descartar() {
    parar();
    window.removeEventListener('resize', tamanho);
    document.removeEventListener('visibilitychange', aoMudarVisibilidade);
    renderer.dispose();
  }

  return { renderer: renderer, cena: cena, camera: camera, tamanho: tamanho, laco: laco, parar: parar, amostra: amostra, descartar: descartar };
}

/* Gestos no canvas: um dedo arrasta, dois dedos fazem pinça; roda do mouse e teclado também.
   aoArrastar(dx, dy, x, y), aoPincar(fator), aoTeclar(tecla). */
export function gestos(alvo, aoArrastar, aoPincar, aoTeclar) {
  const ponteiros = new Map();
  let distancia = 0;
  function dist() {
    const p = Array.from(ponteiros.values());
    return Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y);
  }
  alvo.addEventListener('pointerdown', function (ev) {
    ponteiros.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    try { alvo.setPointerCapture(ev.pointerId); } catch (e) { /* sem captura */ }
    if (ponteiros.size === 2) { distancia = dist(); }
  });
  alvo.addEventListener('pointermove', function (ev) {
    const p = ponteiros.get(ev.pointerId);
    if (!p) { return; }
    const dx = ev.clientX - p.x, dy = ev.clientY - p.y;
    p.x = ev.clientX; p.y = ev.clientY;
    if (ponteiros.size === 1) {
      aoArrastar(dx, dy, ev.clientX, ev.clientY);
    } else if (ponteiros.size === 2) {
      const d = dist();
      if (distancia > 0 && d > 0) { aoPincar(d / distancia); }
      distancia = d;
    }
  });
  function soltar(ev) { ponteiros.delete(ev.pointerId); distancia = ponteiros.size === 2 ? dist() : 0; }
  alvo.addEventListener('pointerup', soltar);
  alvo.addEventListener('pointercancel', soltar);
  alvo.addEventListener('wheel', function (ev) { ev.preventDefault(); aoPincar(ev.deltaY < 0 ? 1.08 : 1 / 1.08); }, { passive: false });
  alvo.addEventListener('keydown', function (ev) {
    if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '-', '='].indexOf(ev.key) >= 0) {
      ev.preventDefault();
      aoTeclar(ev.key);
    }
  });
}
