// Maquete 3D do prédio (rodada 6, 08/12/2026, agente Maquete). three.js 0.185 vendorizado (MIT), sem addons: os
// controles (girar, mover, zoom fundo, pinça, + e −, teclado) são deste arquivo. Dados: /api/maquete/<prédio>.json.
// Desenho por andar com geometrias unidas (um piso, uma parede e um corredor por andar), rótulos em HTML por cima do
// canvas com tamanho fixo na tela (os menores somem quando se encostam) e quadro só quando algo muda.
import * as THREE from '../vendor/three/three.module.min.js';

const raiz = document.getElementById('maquete');
const canvas = document.getElementById('mq-canvas');
const aviso = document.getElementById('mq-aviso');
const camada = document.getElementById('mq-rotulos');
const cartao = document.getElementById('mq-cartao');
const movReduzido = window.matchMedia('(prefers-reduced-motion: reduce)');
const NS = 'http://www.w3.org/2000/svg';
const EXPLODIR = 3.2;            // "Todos": andares afastados (vista explodida), cerca de 10 m entre as lajes
const COR_LAJE = '#ebe8e1', COR_CORREDOR = '#fbfbfd', COR_PAREDE = '#5b6170', COR_ESCOLHIDA = '#ffd24d', COR_APAGADA = '#f1f2f5';
const COR_POCO = { escada: '#b45309', elevador: '#1d4ed8', rampa: '#047857' };
// trajeto (M3): tubo grosso com setas, um pouco acima do piso; o passo atual forte, os outros claros
const ROTA_ALT = 0.5, ROTA_RAIO = 0.26, ROTA_VEL = 5;
const COR_ROTA = '#c2185b', COR_ROTA_FRACA = '#eeb3c9', COR_SETA = '#5c0b2b', COR_SETA_FRACA = '#d68aa8', COR_MARCADOR = '#1d4ed8';

function avisar(texto) {
  aviso.hidden = false;
  aviso.querySelector('span').textContent = texto;
}

function temWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
  } catch (e) {
    return false;
  }
}

function iconeSvg(nome) {
  const svg = document.createElementNS(NS, 'svg');
  for (const [k, v] of [['viewBox', '0 0 24 24'], ['fill', 'none'], ['stroke', 'currentColor'], ['stroke-width', '1.9'],
    ['stroke-linecap', 'round'], ['stroke-linejoin', 'round'], ['aria-hidden', 'true'], ['focusable', 'false']]) svg.setAttribute(k, v);
  const use = document.createElementNS(NS, 'use');
  use.setAttribute('href', '#mq-i-' + nome);
  svg.appendChild(use);
  return svg;
}

function dentro(p, poli) {
  let d = false;
  for (let i = 0, j = poli.length - 1; i < poli.length; j = i++) {
    const a = poli[i], b = poli[j];
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) d = !d;
  }
  return d;
}

// ------------------------------------------------------------------------------------------- um andar (maquete e prévia)
const MEDIDAS_PADRAO = { altura_andar_m: 3.2, parede_m: 0.15, parede_altura_m: 1.1, laje_m: 0.22, corredor_m: 1.9 };

function luzes(cena) {
  cena.add(new THREE.HemisphereLight(0xffffff, 0xb9bccb, 2.2));
  const sol = new THREE.DirectionalLight(0xffffff, 1.6);
  sol.position.set(-0.6, 1, 0.4);
  cena.add(sol);
}

// Grupo do three.js com a laje, os corredores, os pisos das salas (cor do uso por vértice) e as paredes de um andar no
// formato da API (andares[i]). faixas: {id da sala: [primeiro vértice, quantos]} para trocar a cor de uma sala.
function geometriaDoAndar(d, med, corUso, X, Z) {
  const PAREDE_H = med.parede_altura_m, ESP = med.parede_m;
  {
    const g = new THREE.Group();
    const mats = [];
    const mat = (m) => { mats.push(m); m.userData.opacidade = m.opacity; return m; };
    // laje com o contorno real
    const formas = d.contorno.filter((anel) => anel.length >= 3).map((anel) => new THREE.Shape(anel.map((p) => new THREE.Vector2(X(p[0]), Z(p[1])))));
    if (formas.length) {
      const geo = new THREE.ExtrudeGeometry(formas, { depth: med.laje_m, bevelEnabled: false });
      geo.rotateX(Math.PI / 2);
      g.add(new THREE.Mesh(geo, mat(new THREE.MeshLambertMaterial({ color: COR_LAJE }))));
      const borda = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 30), mat(new THREE.LineBasicMaterial({ color: 0x6b7080 })));
      g.add(borda);
    }
    // corredores: faixas claras
    const pc = [];
    for (const c of d.corredores) {
      for (let k = 0; k + 1 < c.pontos.length; k++) {
        const a = c.pontos[k], b = c.pontos[k + 1];
        const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, w = med.corredor_m / 2;
        const p = [[a[0] - ux * w - uy * w, a[1] - uy * w + ux * w], [b[0] + ux * w - uy * w, b[1] + uy * w + ux * w],
          [b[0] + ux * w + uy * w, b[1] + uy * w - ux * w], [a[0] - ux * w + uy * w, a[1] - uy * w - ux * w]];
        for (const t of [0, 1, 2, 0, 2, 3]) pc.push(X(p[t][0]), 0.012, Z(p[t][1]));
      }
    }
    if (pc.length) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pc, 3));
      g.add(new THREE.Mesh(geo, mat(new THREE.MeshBasicMaterial({ color: COR_CORREDOR, side: THREE.DoubleSide }))));
    }
    // pisos das salas: uma geometria só, com a cor do uso em cada vértice (faixa de vértices por sala para trocar a cor)
    const pos = [], cores = [], faixas = {};
    const pisos = d.salas.map((s) => ({ s, poli: s.pontos })).concat(d.restritos.map((r) => ({ s: null, poli: r.pontos })));
    for (const { s, poli } of pisos) {
      const contorno = poli.map((p) => new THREE.Vector2(p[0], p[1]));
      if (THREE.ShapeUtils.isClockWise(contorno)) contorno.reverse();
      const tris = THREE.ShapeUtils.triangulateShape(contorno, []);
      const inicio = pos.length / 3;
      const cor = s ? corUso(s.uso) : new THREE.Color('#d9dbe1');
      for (const t of tris) {
        for (const k of t) {
          pos.push(X(contorno[k].x), 0.02, Z(contorno[k].y));
          cores.push(cor.r, cor.g, cor.b);
        }
      }
      if (s) faixas[s.id] = [inicio, pos.length / 3 - inicio];
    }
    let pisoGeo = null;
    if (pos.length) {
      pisoGeo = new THREE.BufferGeometry();
      pisoGeo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      pisoGeo.setAttribute('color', new THREE.Float32BufferAttribute(cores, 3));
      g.add(new THREE.Mesh(pisoGeo, mat(new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }))));
    }
    // paredes: caixas finas ao longo de cada segmento (a API já uniu as paredes comuns e abriu os vãos das portas)
    const pp = [], nn = [];
    const face = (a, b, c, e, n) => { for (const v of [a, b, c, a, c, e]) { pp.push(v[0], v[1], v[2]); nn.push(n[0], n[1], n[2]); } };
    for (const s of d.paredes) {
      const L = Math.hypot(s[2] - s[0], s[3] - s[1]);
      if (L < 0.05) continue;
      const ux = (s[2] - s[0]) / L, uy = (s[3] - s[1]) / L, nx = -uy, ny = ux, e = ESP / 2;
      const a0 = [s[0] - ux * e, s[1] - uy * e], a1 = [s[2] + ux * e, s[3] + uy * e];
      const q = (p, lado, y) => [X(p[0] + nx * e * lado), y, Z(p[1] + ny * e * lado)];
      const b1 = q(a0, 1, 0), b2 = q(a1, 1, 0), b3 = q(a1, -1, 0), b4 = q(a0, -1, 0);
      const t1 = q(a0, 1, PAREDE_H), t2 = q(a1, 1, PAREDE_H), t3 = q(a1, -1, PAREDE_H), t4 = q(a0, -1, PAREDE_H);
      face(t1, t2, t3, t4, [0, 1, 0]);
      face(b1, b2, t2, t1, [nx, 0, ny]);
      face(b3, b4, t4, t3, [-nx, 0, -ny]);
      face(b2, b3, t3, t2, [ux, 0, uy]);
      face(b4, b1, t1, t4, [-ux, 0, -uy]);
    }
    if (pp.length) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pp, 3));
      geo.setAttribute('normal', new THREE.Float32BufferAttribute(nn, 3));
      g.add(new THREE.Mesh(geo, mat(new THREE.MeshLambertMaterial({ color: COR_PAREDE, side: THREE.DoubleSide }))));
    }
    return { g, mats, faixas, pisoGeo };
  }
}

// Andar no formato da API a partir dos elementos de uma planta (rascunho do editor): salas, corredores e paredes pelos
// lados das salas (o lado comum a duas salas sai uma vez; sem os vãos das portas, que só a API calcula).
export function andarDosElementos(elementos, contorno) {
  const salas = [], corredores = [], paredes = [], vistos = new Set();
  const k = (p) => Number(p[0]).toFixed(2) + ',' + Number(p[1]).toFixed(2);
  for (const e of elementos || []) {
    if (e.tipo === 'sala' && Array.isArray(e.pontos) && e.pontos.length >= 3) {
      salas.push({ id: e.id, uso: e.uso || 'aula', nome: e.rotulo || '', pontos: e.pontos });
      for (let i = 0; i < e.pontos.length; i++) {
        const a = e.pontos[i], b = e.pontos[(i + 1) % e.pontos.length];
        const ch = k(a) < k(b) ? k(a) + '|' + k(b) : k(b) + '|' + k(a);
        if (!vistos.has(ch)) { vistos.add(ch); paredes.push([a[0], a[1], b[0], b[1]]); }
      }
    } else if (e.tipo === 'corredor' && Array.isArray(e.pontos) && e.pontos.length >= 2) {
      corredores.push({ pontos: e.pontos, degrau: !!e.degrau });
    }
  }
  let anel = contorno && contorno.length ? contorno : null;
  if (!anel && salas.length) {
    const xs = salas.flatMap((s) => s.pontos.map((p) => p[0])), ys = salas.flatMap((s) => s.pontos.map((p) => p[1]));
    const x0 = Math.min(...xs) - 1, y0 = Math.min(...ys) - 1, x1 = Math.max(...xs) + 1, y1 = Math.max(...ys) + 1;
    anel = [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
  }
  return { contorno: anel || [], salas, restritos: [], paredes, corredores, pontos: [] };
}

// Prévia 3D de um andar num canvas (parte D, editor de plantas). andar: um item de andares da API ou {elementos,
// contorno} do rascunho. opcoes: {usos: {chave: {cor}}, medidas}. Arrastar gira. Devolve {atualizar(andar),
// destruir()}, ou null sem WebGL (o editor fica com a prévia 2D).
export function montarAndar(alvo, andar, opcoes = {}) {
  if (!alvo || !temWebGL()) return null;
  const med = Object.assign({}, MEDIDAS_PADRAO, opcoes.medidas || {});
  const usos = Array.isArray(opcoes.usos) ? Object.fromEntries(opcoes.usos.map((u) => [u.chave, u])) : (opcoes.usos || {});
  const corUso = (u) => new THREE.Color((usos[u] && usos[u].cor) || '#eceef2');
  const renderer = new THREE.WebGLRenderer({ canvas: alvo, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const cena = new THREE.Scene();
  luzes(cena);
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 2000);
  let atual = null, tam = 10, azim = -0.5;
  const polar = 0.9;
  function desenhar() {
    const w = alvo.clientWidth || 300, h = alvo.clientHeight || 200;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    const dist = tam * (w < h ? 1.9 : 1.25);
    camera.position.set(dist * Math.sin(polar) * Math.sin(azim), dist * Math.cos(polar), dist * Math.sin(polar) * Math.cos(azim));
    camera.lookAt(0, 0, 0);
    renderer.render(cena, camera);
  }
  function atualizar(novo) {
    if (atual) {
      cena.remove(atual.g);
      atual.g.traverse((o) => { if (o.geometry) o.geometry.dispose(); });
      atual.mats.forEach((m) => m.dispose());
      atual = null;
    }
    const d = novo && novo.elementos ? andarDosElementos(novo.elementos, novo.contorno) : novo;
    if (d && d.contorno) {
      const pts = d.contorno.flat().concat((d.salas || []).flatMap((s) => s.pontos));
      if (pts.length) {
        const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
        const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
        tam = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 6);
        atual = geometriaDoAndar(Object.assign({ restritos: [], corredores: [], paredes: [], salas: [] }, d), med, corUso,
          (x) => x - cx, (y) => y - cy);
        cena.add(atual.g);
      }
    }
    desenhar();
  }
  let arrasto = null;
  const baixo = (e) => { arrasto = e.clientX; alvo.setPointerCapture(e.pointerId); };
  const anda = (e) => { if (arrasto === null) return; azim -= (e.clientX - arrasto) * 0.01; arrasto = e.clientX; desenhar(); };
  const solta = () => { arrasto = null; };
  alvo.addEventListener('pointerdown', baixo);
  alvo.addEventListener('pointermove', anda);
  alvo.addEventListener('pointerup', solta);
  alvo.addEventListener('pointercancel', solta);
  const obs = new ResizeObserver(desenhar);
  obs.observe(alvo);
  atualizar(andar);
  return {
    atualizar,
    destruir() {
      obs.disconnect();
      for (const [n, f] of [['pointerdown', baixo], ['pointermove', anda], ['pointerup', solta], ['pointercancel', solta]]) alvo.removeEventListener(n, f);
      atualizar(null);
      renderer.dispose();
    },
  };
}

function iniciar(M) {
  const med = M.medidas;
  const H = med.altura_andar_m, PAREDE_H = med.parede_altura_m;
  const cx = (med.caixa[0] + med.caixa[2]) / 2, cy = (med.caixa[1] + med.caixa[3]) / 2;
  const tamanho = Math.max(med.caixa[2] - med.caixa[0], med.caixa[3] - med.caixa[1], 10);
  const X = (x) => x - cx, Z = (y) => y - cy;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const cena = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 4000);
  luzes(cena);

  const usos = M.usos;
  const corUso = (u) => new THREE.Color((usos[u] && usos[u].cor) || '#eceef2');
  // amostras de cor da legenda e da lista com as cores da tabela comum (a CSS traz as mesmas como reserva)
  document.querySelectorAll('.mq-amostra[class*="mq-cor-"]').forEach((el) => {
    const m = /mq-cor-([a-z_]+)/.exec(el.className);
    if (m && usos[m[1]]) el.style.background = usos[m[1]].cor;
  });

  // ----------------------------------------------------------------------------------------- andares
  const andares = M.andares.map((d, i) => {
    const { g, mats, faixas, pisoGeo } = geometriaDoAndar(d, med, corUso, X, Z);
    cena.add(g);
    return { d, i, g, mats, faixas, pisoGeo, y: i * H * EXPLODIR, yAlvo: i * H * EXPLODIR, opac: 1, opacAlvo: 1, visivel: true };
  });
  const porAndar = new Map(andares.map((a) => [a.d.andar, a]));

  // escadas, rampas e elevadores: um poço translúcido por grupo, entre o andar mais baixo e o mais alto
  const pocos = M.verticais.map((v) => {
    const c = v.caixa, w = Math.max(c[2] - c[0], 0.8), dd = Math.max(c[3] - c[1], 0.8);
    const geo = new THREE.BoxGeometry(w, 1, dd);
    const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color: COR_POCO[v.tipo] || '#555', transparent: true, opacity: 0.32, depthWrite: false }));
    m.position.set(X((c[0] + c[2]) / 2), 0, Z((c[1] + c[3]) / 2));
    cena.add(m);
    return { v, m };
  });

  // ----------------------------------------------------------------------------------------- rótulos
  const rotulos = [];
  for (const a of andares) {
    for (const s of a.d.salas) {
      const el = document.createElement('div');
      el.className = 'mq-rotulo';
      el.dataset.andar = a.d.andar;
      el.appendChild(iconeSvg((usos[s.uso] || {}).icone || 'square'));
      const t = document.createElement('span');
      t.textContent = s.nome;
      el.appendChild(t);
      camada.appendChild(el);
      rotulos.push({ el, a, s, x: s.centro[0], z: s.centro[1], alt: 0.25, prio: s.area_m2 });
    }
    for (const p of a.d.pontos) {
      if (p.tipo === 'qr') continue;
      const el = document.createElement('div');
      el.className = 'mq-rotulo is-ponto';
      el.title = p.nome || '';
      el.appendChild(iconeSvg(p.icone));
      camada.appendChild(el);
      const prio = p.tipo === 'entrada' ? (p.principal ? 5000 : 3000) : (p.tipo === 'banheiro' ? 40 : 4000);
      rotulos.push({ el, a, p, x: p.ponto[0], z: p.ponto[1], alt: PAREDE_H + 0.5, prio });
    }
  }
  for (const r of rotulos) { r.w = r.el.offsetWidth || 80; r.h = r.el.offsetHeight || 22; }

  // ----------------------------------------------------------------------------------------- estado e câmera
  const est = { modo: 'todos', teto: true, filtro: new Set(), escolhida: null, alvo: null };
  // trajeto (M3): M.rota vem da API com ?para=&de=&sem_escadas= (pontos [x, y, andar, meio], passos com o trecho)
  const R = M.rota && !M.rota.erro && Array.isArray(M.rota.pontos) && M.rota.pontos.length > 1 ? M.rota : null;
  const rotaEst = R ? { passo: -1, t0: 0 } : null;
  const cam = { alvo: new THREE.Vector3(0, 0, 0), dist: tamanho * 1.6, azim: -0.55, polar: 0.95 };
  let anim = null;
  const v3 = new THREE.Vector3();

  function aplicarCamera() {
    cam.polar = Math.min(1.38, Math.max(0.06, cam.polar));
    cam.dist = Math.min(tamanho * 8, Math.max(2.2, cam.dist));
    const sp = Math.sin(cam.polar);
    camera.position.set(cam.alvo.x + cam.dist * sp * Math.sin(cam.azim), cam.alvo.y + cam.dist * Math.cos(cam.polar),
      cam.alvo.z + cam.dist * sp * Math.cos(cam.azim));
    camera.lookAt(cam.alvo);
  }

  function voarPara(alvo, dist, ja) {
    if (ja || movReduzido.matches) {
      cam.alvo.copy(alvo);
      cam.dist = dist;
      anim = null;
    } else {
      anim = { t0: performance.now(), de: cam.alvo.clone(), para: alvo.clone(), d0: cam.dist, d1: dist };
    }
    pedir();
  }

  // distância em que os 8 cantos da caixa cabem na tela, na direção atual da câmera (a caixa enche a vista)
  function distanciaQueCabe(alvo, x0, z0, x1, z1, y0, y1) {
    const sp = Math.sin(cam.polar);
    const tras = new THREE.Vector3(sp * Math.sin(cam.azim), Math.cos(cam.polar), sp * Math.cos(cam.azim));
    const dir = new THREE.Vector3(Math.cos(cam.azim), 0, -Math.sin(cam.azim));
    const cima = new THREE.Vector3().crossVectors(tras, dir);
    const tv = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2), th = tv * camera.aspect;
    let d = 3;
    for (const x of [x0, x1]) for (const z of [z0, z1]) for (const y of [y0, y1]) {
      const v = new THREE.Vector3(X(x), y, Z(z)).sub(alvo);
      const b = v.dot(tras);
      d = Math.max(d, b + Math.abs(v.dot(dir)) / th, b + Math.abs(v.dot(cima)) / tv);
    }
    return d * 1.06;
  }

  function enquadrar(x0, z0, x1, z1, y0, y1, ja) {
    const alvo = new THREE.Vector3(X((x0 + x1) / 2), (y0 + y1) / 2, Z((z0 + z1) / 2));
    voarPara(alvo, distanciaQueCabe(alvo, x0, z0, x1, z1, y0, y1), ja);
  }

  function visiveis() { return andares.filter((a) => a.opacAlvo > 0.01); }

  function centralizar() {
    const vs = visiveis();
    const ys = vs.map((a) => a.yAlvo);
    const c = med.caixa;
    if (est.modo === 'todos') enquadrar(c[0], c[1], c[2], c[3], Math.min(...ys), Math.max(...ys) + PAREDE_H);
    else enquadrar(c[0], c[1], c[2], c[3], porAndar.get(est.modo).yAlvo, porAndar.get(est.modo).yAlvo + PAREDE_H);
  }

  // ----------------------------------------------------------------------------------------- andares e teto
  function aplicarModo(enquadra) {
    const escolhido = est.modo === 'todos' ? null : porAndar.get(est.modo);
    const foco = R && !escolhido ? andarEmFoco() : null;
    for (const a of andares) {
      a.yAlvo = a.i * H * (escolhido ? 1 : EXPLODIR);
      // trajeto em "Todos": o andar do passo inteiro (com rótulos), os outros do trajeto claros, o resto quase some
      if (foco !== null) a.opacAlvo = a.d.andar === foco ? 1 : (R.andares.includes(a.d.andar) ? 0.4 : 0.1);
      else if (!escolhido || a === escolhido) a.opacAlvo = 1;
      else if (a.i < escolhido.i) a.opacAlvo = 0.3;
      else a.opacAlvo = est.teto ? 0 : 0.18;
    }
    if (movReduzido.matches) for (const a of andares) { a.y = a.yAlvo; a.opac = a.opacAlvo; }
    document.querySelectorAll('.mq-andares [data-andar]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.andar === String(est.modo)));
    });
    if (enquadra) centralizar();
    pedir();
  }

  function aplicarOpacidade(a) {
    a.g.visible = a.opac > 0.01;
    for (const m of a.mats) {
      const o = m.userData.opacidade * a.opac;
      m.transparent = a.opac < 0.999;
      m.opacity = o;
      m.depthWrite = a.opac > 0.6;
    }
  }

  function atualizarPocos() {
    for (const { v, m } of pocos) {
      const as = v.andares.map((n) => porAndar.get(n)).filter((a) => a && a.opac > 0.01);
      if (!as.length) { m.visible = false; continue; }
      const y0 = Math.min(...as.map((a) => a.y)), y1 = Math.max(...as.map((a) => a.y)) + PAREDE_H + 0.4;
      m.visible = true;
      m.scale.y = Math.max(y1 - y0, 0.5);
      m.position.y = (y0 + y1) / 2;
    }
  }

  // ----------------------------------------------------------------------------------------- cores (filtro e sala escolhida)
  function pintar() {
    for (const a of andares) {
      if (!a.pisoGeo) continue;
      const attr = a.pisoGeo.getAttribute('color');
      for (const s of a.d.salas) {
        const f = a.faixas[s.id];
        if (!f) continue;
        let cor = corUso(s.uso);
        if ((est.escolhida && est.escolhida.s === s) || (est.alvo && est.alvo.s === s)) cor = new THREE.Color(COR_ESCOLHIDA);
        else if (est.filtro.size && !est.filtro.has(s.uso)) cor = cor.lerp(new THREE.Color(COR_APAGADA), 0.8);
        for (let k = f[0]; k < f[0] + f[1]; k++) attr.setXYZ(k, cor.r, cor.g, cor.b);
      }
      attr.needsUpdate = true;
    }
    document.querySelectorAll('.mq-sala').forEach((el) => {
      el.classList.toggle('is-apagada', est.filtro.size > 0 && !est.filtro.has(el.dataset.uso));
      el.classList.toggle('is-escolhida', !!est.escolhida && el.dataset.sala === est.escolhida.chave);
    });
    sujo++;
    pedir();
  }

  // ----------------------------------------------------------------------------------------- cartão da sala
  const campo = (n) => cartao.querySelector('[data-campo="' + n + '"]');
  function abrirCartao(chave, opcoes) {
    if (!cartao) return;                         // maquete embutida no /ir: sem cartão
    const [nAndar, id] = chave.split(':');
    const a = porAndar.get(Number(nAndar));
    const s = a && a.d.salas.find((x) => x.id === id);
    if (!s) return;
    est.escolhida = { a, s, chave };
    const u = usos[s.uso] || { rotulo: '', icone: 'square', cor: '#eceef2' };
    campo('nome').textContent = s.nome;
    campo('uso').textContent = u.rotulo;
    const ic = campo('uso-icone');
    ic.replaceChildren(iconeSvg(u.icone));
    ic.firstChild.setAttribute('class', 'i i-sm');
    campo('amostra').style.background = u.cor;
    campo('andar').textContent = a.d.nome;
    campo('area').textContent = Math.round(s.area_m2) + ' m²';
    const ag = (M.agora || {})[chave];
    campo('agora-item').hidden = !ag;
    campo('agora').textContent = ag ? 'Turma agora até ' + ag.ate : '';
    const ir = campo('ir'), planta = campo('planta'), pagina = campo('pagina');
    ir.hidden = !s.rota;                       // M3: "Ir até aqui" abre o trajeto na maquete
    if (s.rota) ir.href = s.rota;
    planta.href = s.planta;
    pagina.hidden = !s.pagina;
    if (s.pagina) pagina.href = s.pagina;
    cartao.hidden = false;
    const url = new URL(window.location.href);
    url.searchParams.set('sala', chave);
    url.hash = '';
    history.replaceState(null, '', url.pathname + url.search);
    if (est.modo !== a.d.andar) { est.modo = a.d.andar; aplicarModo(false); }
    pintar();
    const xs = s.pontos.map((p) => p[0]), zs = s.pontos.map((p) => p[1]);
    enquadrar(Math.min(...xs) - 5, Math.min(...zs) - 5, Math.max(...xs) + 5, Math.max(...zs) + 5, a.yAlvo, a.yAlvo + PAREDE_H);
    if (opcoes && opcoes.foco) cartao.focus();
  }

  function fecharCartao(devolverFoco) {
    if (!cartao) return;
    const antes = est.escolhida;
    est.escolhida = null;
    cartao.hidden = true;
    const url = new URL(window.location.href);
    url.searchParams.delete('sala');
    history.replaceState(null, '', url.pathname + url.search);
    pintar();
    if (devolverFoco && antes) {
      const el = document.querySelector('.mq-sala[data-sala="' + antes.chave + '"]');
      (el || canvas).focus();
    }
  }

  // ----------------------------------------------------------------------------------------- quadro
  let pendente = false;
  function pedir() { if (!pendente) { pendente = true; requestAnimationFrame(quadro); } }

  function quadro(agora) {
    pendente = false;
    let mais = false;
    if (anim) {
      const t = Math.min(1, (agora - anim.t0) / 550), e = t * (2 - t);
      cam.alvo.lerpVectors(anim.de, anim.para, e);
      cam.dist = anim.d0 + (anim.d1 - anim.d0) * e;
      if (t >= 1) anim = null; else mais = true;
    }
    for (const a of andares) {
      const dy = a.yAlvo - a.y, dop = a.opacAlvo - a.opac;
      if (Math.abs(dy) > 0.01 || Math.abs(dop) > 0.01) {
        a.y += dy * 0.18;
        a.opac += dop * 0.2;
        mais = true;
      } else {
        a.y = a.yAlvo;
        a.opac = a.opacAlvo;
      }
      a.g.position.y = a.y;
      aplicarOpacidade(a);
    }
    atualizarPocos();
    aplicarCamera();
    // os rótulos só se mexem quando a câmera, os andares ou o tamanho mudam (o marcador do trajeto anda sozinho)
    const assin = [cam.alvo.x, cam.alvo.y, cam.alvo.z, cam.dist, cam.azim, cam.polar, canvas.clientWidth, canvas.clientHeight,
      sujo].concat(andares.map((a) => a.y.toFixed(3) + '/' + a.opac.toFixed(3))).join();
    const mudou = assin !== ultimaAssin;
    if (R) {
      if (mudou) posicionarRota();
      moverMarcador(agora);
      if (!movReduzido.matches) mais = true;
    }
    renderer.render(cena, camera);
    if (mudou) colocarRotulos();
    ultimaAssin = assin;
    if (mais) pedir();
  }
  let ultimaAssin = '', sujo = 0;

  function colocarRotulos() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    const marca = (r) => !!((est.escolhida && r.s === est.escolhida.s) || (est.alvo && r.s === est.alvo.s));
    const lista = rotulos.slice().sort((p, q) => marca(q) - marca(p) || q.prio - p.prio);
    const postos = [];
    const umAndar = est.modo !== 'todos';
    for (const r of lista) {
      const esc = marca(r);
      // só nos andares à vista (opacidade cheia); a sala de destino do trajeto sempre
      let ok = (r.a.opac > 0.9 || (esc && r.a.opac > 0.05)) && (!umAndar || r.a.d.andar === est.modo);
      if (ok && r.s && est.filtro.size && !est.filtro.has(r.s.uso)) ok = false;
      if (ok) {
        v3.set(X(r.x), r.a.y + r.alt, Z(r.z)).project(camera);
        ok = v3.z < 1 && v3.x > -1.05 && v3.x < 1.05 && v3.y > -1.05 && v3.y < 1.05;
      }
      let x = 0, y = 0;
      if (ok) {
        x = (v3.x + 1) / 2 * w;
        y = (1 - v3.y) / 2 * h;
        const caixa = [x - r.w / 2 - 2, y - r.h / 2 - 2, x + r.w / 2 + 2, y + r.h / 2 + 2];
        if (!esc && postos.some((c) => caixa[0] < c[2] && caixa[2] > c[0] && caixa[1] < c[3] && caixa[3] > c[1])) ok = false;
        else postos.push(caixa);
      }
      r.el.hidden = !ok;
      r.el.classList.toggle('is-escolhida', esc);
      if (ok) r.el.style.transform = 'translate(' + Math.round(x - r.w / 2) + 'px,' + Math.round(y - r.h / 2) + 'px)';
    }
  }

  function redimensionar() {
    const w = canvas.clientWidth || 300, h = canvas.clientHeight || 300;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    pedir();
  }
  new ResizeObserver(redimensionar).observe(canvas);

  // ----------------------------------------------------------------------------------------- toque, mouse e teclado
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  function pontoNoChao(cx_, cy_, y) {
    const r = canvas.getBoundingClientRect();
    ndc.set(((cx_ - r.left) / r.width) * 2 - 1, -((cy_ - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const plano = new THREE.Plane(new THREE.Vector3(0, 1, 0), -y);
    const p = new THREE.Vector3();
    return ray.ray.intersectPlane(plano, p) ? p : null;
  }
  function andarDeReferencia() { return est.modo === 'todos' ? andares[0] : porAndar.get(est.modo); }

  function escolherNoPonto(px, py) {
    let melhor = null;
    for (const a of andares) {
      if (a.opac < 0.9 || (est.modo !== 'todos' && a.d.andar !== est.modo)) continue;
      const p = pontoNoChao(px, py, a.y + 0.02);
      if (!p) continue;
      const q = [p.x + cx, p.z + cy];
      const s = a.d.salas.find((x) => dentro(q, x.pontos));
      if (!s) continue;
      const dist = p.distanceTo(camera.position);
      if (!melhor || dist < melhor.dist) melhor = { dist, chave: a.d.andar + ':' + s.id };
    }
    if (melhor) abrirCartao(melhor.chave);
  }

  function zoom(fator, px, py) {
    anim = null;
    if (px !== undefined) {
      const p = pontoNoChao(px, py, andarDeReferencia().y);
      if (p) cam.alvo.lerp(p, 1 - fator);
    }
    cam.dist *= fator;
    pedir();
  }

  function mover(dx, dy) {
    const k = 2 * cam.dist * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / (canvas.clientHeight || 400);
    const dir = new THREE.Vector3(Math.cos(cam.azim), 0, -Math.sin(cam.azim));
    const frente = new THREE.Vector3(-Math.sin(cam.azim), 0, -Math.cos(cam.azim));
    cam.alvo.addScaledVector(dir, -dx * k).addScaledVector(frente, dy * k / Math.max(Math.cos(cam.polar), 0.35));
    anim = null;
    pedir();
  }

  const toques = new Map();
  let arrasto = null;
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    toques.set(e.pointerId, { x: e.clientX, y: e.clientY });
    arrasto = { x: e.clientX, y: e.clientY, andou: 0, mover: e.button === 2 || e.shiftKey || e.ctrlKey || e.metaKey };
    const dica = document.getElementById('mq-dica');
    if (dica) dica.hidden = true;
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!toques.has(e.pointerId) || !arrasto) return;
    const antes = toques.get(e.pointerId);
    if (toques.size === 2) {
      const [p1, p2] = [...toques.values()];
      const d0 = Math.hypot(p1.x - p2.x, p1.y - p2.y), m0 = [(p1.x + p2.x) / 2, (p1.y + p2.y) / 2];
      toques.set(e.pointerId, { x: e.clientX, y: e.clientY });
      const [q1, q2] = [...toques.values()];
      const d1 = Math.hypot(q1.x - q2.x, q1.y - q2.y), m1 = [(q1.x + q2.x) / 2, (q1.y + q2.y) / 2];
      if (d1 > 0 && d0 > 0) zoom(d0 / d1, m1[0], m1[1]);
      mover(m1[0] - m0[0], m1[1] - m0[1]);
      arrasto.andou += 10;
      return;
    }
    const dx = e.clientX - antes.x, dy = e.clientY - antes.y;
    toques.set(e.pointerId, { x: e.clientX, y: e.clientY });
    arrasto.andou += Math.abs(dx) + Math.abs(dy);
    if (arrasto.mover) mover(dx, dy);
    else {
      cam.azim -= dx * 0.008;
      cam.polar -= dy * 0.006;
      anim = null;
      pedir();
    }
  });
  const soltar = (e) => {
    if (!toques.has(e.pointerId)) return;
    toques.delete(e.pointerId);
    if (arrasto && toques.size === 0) {
      if (arrasto.andou < 6) escolherNoPonto(e.clientX, e.clientY);
      arrasto = null;
    }
  };
  canvas.addEventListener('pointerup', soltar);
  canvas.addEventListener('pointercancel', (e) => { toques.delete(e.pointerId); arrasto = null; });
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    zoom(Math.exp(Math.max(-1, Math.min(1, e.deltaY * (e.deltaMode ? 0.05 : 0.0015)))), e.clientX, e.clientY);
  }, { passive: false });
  canvas.addEventListener('keydown', (e) => {
    const passo = e.shiftKey ? 40 : 0;
    const teclas = {
      ArrowLeft: () => (passo ? mover(passo, 0) : (cam.azim += 0.14)),
      ArrowRight: () => (passo ? mover(-passo, 0) : (cam.azim -= 0.14)),
      ArrowUp: () => (passo ? mover(0, passo) : (cam.polar -= 0.09)),
      ArrowDown: () => (passo ? mover(0, -passo) : (cam.polar += 0.09)),
      '+': () => zoom(1 / 1.35), '=': () => zoom(1 / 1.35), '-': () => zoom(1.35), '_': () => zoom(1.35),
      '0': centralizar, Home: centralizar,
    };
    if (teclas[e.key]) {
      e.preventDefault();
      anim = null;
      teclas[e.key]();
      pedir();
    } else if (e.key === 'Escape' && est.escolhida) fecharCartao(false);
  });
  document.getElementById('mq-mais').addEventListener('click', () => zoom(1 / 1.45));
  document.getElementById('mq-menos').addEventListener('click', () => zoom(1.45));
  document.getElementById('mq-centro').addEventListener('click', centralizar);
  document.querySelectorAll('.mq-andares [data-andar]').forEach((b) => b.addEventListener('click', () => {
    est.modo = b.dataset.andar === 'todos' ? 'todos' : Number(b.dataset.andar);
    aplicarModo(true);
  }));
  const teto = document.getElementById('mq-teto');
  if (teto) teto.addEventListener('click', () => {
    est.teto = teto.getAttribute('aria-pressed') !== 'true';
    teto.setAttribute('aria-pressed', String(est.teto));
    aplicarModo(false);
  });
  document.querySelectorAll('.mq-uso').forEach((b) => b.addEventListener('click', () => {
    const u = b.dataset.uso;
    if (est.filtro.has(u)) est.filtro.delete(u); else est.filtro.add(u);
    b.setAttribute('aria-pressed', String(est.filtro.has(u)));
    pintar();
  }));
  document.querySelectorAll('.mq-sala').forEach((el) => el.addEventListener('click', (e) => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    e.preventDefault();
    abrirCartao(el.dataset.sala, { foco: true });
    if (window.matchMedia('(max-width: 979px)').matches) document.getElementById('mq-palco').scrollIntoView({ block: 'nearest' });
  }));
  document.getElementById('mq-fechar')?.addEventListener('click', (e) => { e.preventDefault(); fecharCartao(true); });
  cartao?.addEventListener('keydown', (e) => { if (e.key === 'Escape') fecharCartao(true); });
  movReduzido.addEventListener('change', pedir);

  // ----------------------------------------------------------------------------------------- trajeto (M3)
  // Tubo por trecho (um InstancedMesh de cilindros, juntas e setas, recolocado quando os andares se afastam), a
  // subida pela escada ou pelo elevador como trecho vertical entre as lajes, a sala de destino em amarelo com uma
  // caixa de vidro, os outros andares claros, um marcador que anda pelo passo (parado com movimento reduzido).
  const P = R ? R.pontos : [];
  const segs = [], setasPos = [];
  const passoDoPonto = new Array(P.length).fill(0);
  if (R) {
    R.passos.forEach((p, k) => { for (let i = p.trecho[0] + 1; i <= p.trecho[1]; i++) passoDoPonto[i] = k; });
    for (let j = 1; j < P.length; j++) {
      const vertical = P[j][2] !== P[j - 1][2];
      segs.push({ i: j - 1, j, passo: passoDoPonto[j], vertical });
      const L = Math.hypot(P[j][0] - P[j - 1][0], P[j][1] - P[j - 1][1]);
      if (vertical) { setasPos.push({ s: segs.length - 1, t: 0.35 }, { s: segs.length - 1, t: 0.7 }); continue; }
      for (let d = Math.min(1.2, L / 2); L >= 1.4 && d < L - 0.5; d += 2.6) setasPos.push({ s: segs.length - 1, t: d / L });
    }
  }
  const matRota = new THREE.MeshLambertMaterial({ color: 0xffffff });
  const tubos = new THREE.InstancedMesh(new THREE.CylinderGeometry(ROTA_RAIO, ROTA_RAIO, 1, 14), matRota, Math.max(segs.length, 1));
  const juntas = new THREE.InstancedMesh(new THREE.SphereGeometry(ROTA_RAIO, 14, 10), matRota, Math.max(P.length, 1));
  const setaGeo = new THREE.ConeGeometry(ROTA_RAIO * 2.1, ROTA_RAIO * 3.4, 14);
  const setas = new THREE.InstancedMesh(setaGeo, matRota, Math.max(setasPos.length, 1));
  const marcador = new THREE.Mesh(new THREE.SphereGeometry(ROTA_RAIO * 2.4, 18, 12), new THREE.MeshLambertMaterial({ color: COR_MARCADOR }));
  for (const o of [tubos, juntas, setas, marcador]) { o.frustumCulled = false; o.renderOrder = 2; if (R) cena.add(o); }
  const EIXO = new THREE.Vector3(0, 1, 0), va = new THREE.Vector3(), vb = new THREE.Vector3(), vd = new THREE.Vector3();
  const quat = new THREE.Quaternion(), mtx = new THREE.Matrix4(), esc3 = new THREE.Vector3();
  const opacDe = (p) => { const a = porAndar.get(p[2]); return a ? a.opac : 0; };
  const noMundo = (p, out) => { const a = porAndar.get(p[2]); return out.set(X(p[0]), (a ? a.y : 0) + ROTA_ALT, Z(p[1])); };

  function andarEmFoco() {
    if (!R) return null;
    if (rotaEst.passo < 0) return R.alvo ? R.alvo.andar : P[P.length - 1][2];
    return P[R.passos[rotaEst.passo].trecho[1]][2];
  }

  function posicionarRota() {
    segs.forEach((s, k) => {
      noMundo(P[s.i], va);
      noMundo(P[s.j], vb);
      vd.subVectors(vb, va);
      const L = vd.length();
      const ok = L > 0.01 && opacDe(P[s.i]) > 0.05 && opacDe(P[s.j]) > 0.05;
      if (ok) { quat.setFromUnitVectors(EIXO, vd.divideScalar(L)); esc3.set(1, L, 1); } else { quat.identity(); esc3.set(0, 0, 0); }
      va.add(vb).multiplyScalar(0.5);
      tubos.setMatrixAt(k, mtx.compose(va, quat, esc3));
    });
    P.forEach((p, k) => {
      noMundo(p, va);
      esc3.setScalar(opacDe(p) > 0.05 ? 1 : 0);
      juntas.setMatrixAt(k, mtx.compose(va, quat.identity(), esc3));
    });
    setasPos.forEach((sp, k) => {
      const s = segs[sp.s];
      noMundo(P[s.i], va);
      noMundo(P[s.j], vb);
      vd.subVectors(vb, va);
      const L = vd.length();
      const ok = L > 0.01 && opacDe(P[s.i]) > 0.05 && opacDe(P[s.j]) > 0.05;
      if (ok) { quat.setFromUnitVectors(EIXO, vd.clone().divideScalar(L)); esc3.setScalar(1); } else { quat.identity(); esc3.setScalar(0); }
      va.addScaledVector(vd, sp.t);
      setas.setMatrixAt(k, mtx.compose(va, quat, esc3));
    });
    for (const o of [tubos, juntas, setas]) o.instanceMatrix.needsUpdate = true;
  }

  function colorirRota() {
    const k = rotaEst.passo;
    const forte = (passo) => k < 0 || passo === k;
    const c1 = new THREE.Color(COR_ROTA), c2 = new THREE.Color(COR_ROTA_FRACA), s1 = new THREE.Color(COR_SETA), s2 = new THREE.Color(COR_SETA_FRACA);
    segs.forEach((s, i) => tubos.setColorAt(i, forte(s.passo) ? c1 : c2));
    P.forEach((p, i) => juntas.setColorAt(i, forte(passoDoPonto[i]) || (i + 1 < P.length && forte(passoDoPonto[i + 1])) ? c1 : c2));
    setasPos.forEach((sp, i) => setas.setColorAt(i, forte(segs[sp.s].passo) ? s1 : s2));
    for (const o of [tubos, juntas, setas]) if (o.instanceColor) o.instanceColor.needsUpdate = true;
  }

  function moverMarcador(agora) {
    const [i0, i1] = rotaEst.passo < 0 ? [0, P.length - 1] : R.passos[rotaEst.passo].trecho;
    const comps = [];
    let total = 0;
    for (let i = i0 + 1; i <= i1; i++) {
      const L = noMundo(P[i - 1], va).distanceTo(noMundo(P[i], vb));
      comps.push(L);
      total += L;
    }
    if (!rotaEst.t0) rotaEst.t0 = agora;
    // anda ao longo do passo e espera 1 s no fim antes de recomeçar; com movimento reduzido fica no começo do passo
    let d = movReduzido.matches || total < 0.05 ? 0 : Math.min(total, ((agora - rotaEst.t0) / 1000 * ROTA_VEL) % (total + ROTA_VEL));
    noMundo(P[i0], marcador.position);
    for (let i = 0; i < comps.length; i++) {
      if (d <= comps[i]) {
        noMundo(P[i0 + i], va);
        noMundo(P[i0 + i + 1], vb);
        marcador.position.lerpVectors(va, vb, comps[i] > 0 ? d / comps[i] : 0);
        break;
      }
      d -= comps[i];
      if (i === comps.length - 1) noMundo(P[i1], marcador.position);
    }
    marcador.position.y += ROTA_RAIO;
    marcador.visible = opacDe(P[i0]) > 0.05 || opacDe(P[i1]) > 0.05;
  }

  const txtPasso = document.getElementById('mq-passo-n');
  const itensPasso = [...document.querySelectorAll('#mq-passos .mq-passo')];
  const listaPassos = document.getElementById('mq-passos');
  const btnAnterior = document.getElementById('mq-anterior'), btnProximo = document.getElementById('mq-proximo');

  function irPara(k, ja) {
    if (!R) return;
    const n = R.passos.length;
    rotaEst.passo = Math.max(-1, Math.min(n - 1, k));
    rotaEst.t0 = 0;
    if (est.modo !== 'todos') est.modo = 'todos';
    aplicarModo(false);
    colorirRota();
    const [i0, i1] = rotaEst.passo < 0 ? [0, P.length - 1] : R.passos[rotaEst.passo].trecho;
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (let i = i0; i <= i1; i++) {
      const p = P[i], a = porAndar.get(p[2]), y = a ? a.yAlvo : 0;
      x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); z0 = Math.min(z0, p[1]); z1 = Math.max(z1, p[1]);
      y0 = Math.min(y0, y); y1 = Math.max(y1, y + PAREDE_H);
    }
    const folga = rotaEst.passo < 0 ? 3 : 5;
    enquadrar(x0 - folga, z0 - folga, x1 + folga, z1 + folga, y0, y1, ja);
    if (txtPasso) txtPasso.textContent = rotaEst.passo < 0 ? n + ' passos' : 'Passo ' + (rotaEst.passo + 1) + ' de ' + n;
    const inteiro = document.getElementById('mq-inteiro');
    if (inteiro) inteiro.setAttribute('aria-pressed', String(rotaEst.passo < 0));
    const barra = document.getElementById('mq-passo-barra-t');
    if (barra) {
      barra.textContent = rotaEst.passo < 0 ? 'Trajeto inteiro: ' + n + ' passos'
        : (rotaEst.passo + 1) + ' de ' + n + ': ' + R.passos[rotaEst.passo].texto;
    }
    document.querySelectorAll('[data-passo-mudar]').forEach((b) => {
      b.disabled = b.dataset.passoMudar === '-1' ? rotaEst.passo < 0 : rotaEst.passo >= n - 1;
    });
    itensPasso.forEach((li, i) => {
      li.classList.toggle('is-atual', i === rotaEst.passo);
      if (i === rotaEst.passo) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
    });
    if (rotaEst.passo >= 0 && listaPassos && itensPasso[rotaEst.passo]) {
      const li = itensPasso[rotaEst.passo];       // rola só a lista (no celular a página fica parada na maquete)
      if (li.offsetTop < listaPassos.scrollTop || li.offsetTop + li.offsetHeight > listaPassos.scrollTop + listaPassos.clientHeight) {
        listaPassos.scrollTop = Math.max(0, li.offsetTop - 6);
      }
    }
    if (btnAnterior) btnAnterior.disabled = rotaEst.passo < 0;
    if (btnProximo) btnProximo.disabled = rotaEst.passo >= n - 1;
    sujo++;
    pedir();
  }

  if (R) {
    if (R.alvo) {
      const a = porAndar.get(R.alvo.andar), s = a && a.d.salas.find((x) => x.id === R.alvo.id);
      if (s) {
        est.alvo = { a, s };
        const forma = new THREE.Shape(s.pontos.map((p) => new THREE.Vector2(X(p[0]), Z(p[1]))));
        const geo = new THREE.ExtrudeGeometry(forma, { depth: PAREDE_H + 0.25, bevelEnabled: false });
        geo.rotateX(Math.PI / 2);
        geo.translate(0, PAREDE_H + 0.25, 0);
        a.g.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: COR_ESCOLHIDA, transparent: true, opacity: 0.35, depthWrite: false })));
        a.g.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: 0x7a5200 })));
      }
    }
    btnAnterior?.addEventListener('click', () => irPara(rotaEst.passo - 1));
    btnProximo?.addEventListener('click', () => irPara(rotaEst.passo + 1));
    document.getElementById('mq-inteiro')?.addEventListener('click', () => irPara(-1));
    itensPasso.forEach((li, i) => li.addEventListener('click', () => irPara(i)));
    document.querySelectorAll('[data-passo-mudar]').forEach((b) => b.addEventListener('click', () => irPara(rotaEst.passo + Number(b.dataset.passoMudar))));
    document.getElementById('mq-rota')?.addEventListener('keydown', (e) => {
      if (e.target.closest('select, input, textarea')) return;
      const mudar = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!mudar) return;
      e.preventDefault();
      irPara(rotaEst.passo + mudar);
    });
  }
  // "Saindo de" e "Sem escadas" refazem o trajeto na hora (sem JavaScript, o botão "Mostrar trajeto")
  const formDe = document.querySelector('.mq-de');
  if (formDe) {
    formDe.querySelectorAll('select, input[type="checkbox"]').forEach((el) => el.addEventListener('change', () => formDe.requestSubmit()));
  }

  // para os testes do Edge: amostra dos pixels do canvas logo depois de desenhar (sem preserveDrawingBuffer)
  function pixels() {
    aplicarCamera();
    renderer.render(cena, camera);
    const gl = renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    let cheios = 0, rota = 0;
    const cores = new Set();
    for (let j = 0; j < 30; j++) {
      for (let i = 0; i < 40; i++) {
        const o = (Math.floor((j + 0.5) * h / 30) * w + Math.floor((i + 0.5) * w / 40)) * 4;
        if (px[o + 3] === 0) continue;
        cheios++;
        cores.add(px[o] + ',' + px[o + 1] + ',' + px[o + 2]);
      }
    }
    for (let o = 0; o < px.length; o += 16) if (px[o] > 150 && px[o + 1] < 90 && px[o + 2] > 60 && px[o + 2] < 140) rota++;
    return { cheios, cores: cores.size, amostras: 1200, rota };
  }

  // ----------------------------------------------------------------------------------------- começo
  raiz.classList.add('tem-3d');
  aviso.hidden = true;
  const dica = document.getElementById('mq-dica');
  if (dica) dica.hidden = false;
  redimensionar();
  const inicial = raiz.dataset.andar;
  if (inicial !== undefined && porAndar.has(Number(inicial))) est.modo = Number(inicial);
  aplicarModo(false);
  for (const a of andares) { a.y = a.yAlvo; a.opac = a.opacAlvo; }
  const c = med.caixa;
  const ys = andares.map((a) => a.yAlvo);
  anim = null;
  // prédio comprido: a câmera olha de frente para o lado comprido
  if (c[2] - c[0] >= c[3] - c[1]) cam.azim = -0.35; else cam.azim = -0.35 - Math.PI / 2;
  const y0 = Math.min(...ys), y1 = Math.max(...ys) + PAREDE_H;
  cam.alvo.set(X((c[0] + c[2]) / 2), (y0 + y1) / 2, Z((c[1] + c[3]) / 2));
  cam.dist = distanciaQueCabe(cam.alvo, c[0], c[1], c[2], c[3], y0, y1);
  if (R) {
    irPara(-1, true);                            // começa pelo trajeto inteiro; Próximo vai ao passo 1
    raiz.classList.add('tem-rota');
  }
  if (raiz.dataset.sala) abrirCartao(raiz.dataset.sala);
  pedir();
  window.maquete = {                             // para os testes do Edge
    estado: est, camera: cam, abrirCartao, andares: M.andares.map((d) => d.andar), pixels,
    rota: R ? { passo: () => rotaEst.passo, total: R.passos.length, ir: irPara, meios: R.meios, marcador: () => marcador.position.toArray(),
      andares: R.passos.map((p) => p.andar) } : null,
  };
  document.dispatchEvent(new CustomEvent('maquete:pronta'));   // o /ir (maquete-ir.js) espera por este aviso
}

if (raiz && canvas) {
  if (!temWebGL()) {
    avisar('Este navegador não mostra 3D. Use a lista de salas e a planta abaixo.');
  } else {
    avisar('Carregando a maquete...');
    fetch(raiz.dataset.api, { credentials: 'same-origin' })
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then(iniciar)
      .catch(() => avisar('Não foi possível montar a maquete agora. A lista de salas e a planta estão abaixo.'));
  }
}
