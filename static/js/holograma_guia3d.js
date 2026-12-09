/* Guia 3D ("holograma"), pedido da equipe LASI de 07/12/2026: o personagem guia da LASI.
   Figura original e simples, montada aqui com formas low-poly (sem modelo de terceiros, sem semelhança com pessoa real):
   corpo de cápsula, cabeça facetada com um pino de mapa em cima, crachá no peito, braços com ombro e cotovelo.
   Visual de holograma: shader ciano translúcido com borda acesa (fresnel), linhas de varredura, leve cintilar, anel de
   luz na base e um cone de luz do projetor. Animações: respirar, piscar, olhar em volta, acenar, falar (boca pelo nível
   do áudio ou pelos eventos de palavra da voz sintética), gesticular, apontar e comemorar. Com prefers-reduced-motion:
   sem cintilar, sem pulos nem giros, varredura parada e movimentos mínimos.
   Uso: const guia = criarGuia(THREE, {movimentoReduzido}); cena.add(guia.raiz); a cada quadro guia.atualizar(dt). */

const VS = [
  'varying vec3 vNormal;',
  'varying vec3 vVista;',
  'varying float vAltura;',
  'void main() {',
  '  vec4 mundo = modelMatrix * vec4(position, 1.0);',
  '  vec4 mv = viewMatrix * mundo;',
  '  vNormal = normalize(normalMatrix * normal);',
  '  vVista = normalize(-mv.xyz);',
  '  vAltura = mundo.y;',
  '  gl_Position = projectionMatrix * mv;',
  '}'
].join('\n');

const FS = [
  'uniform vec3 uCor;',
  'uniform float uTempo;',
  'uniform float uOpacidade;',
  'uniform float uRealce;',
  'uniform float uLinhas;',
  'uniform float uMovimento;',
  'varying vec3 vNormal;',
  'varying vec3 vVista;',
  'varying float vAltura;',
  'void main() {',
  '  float f = 1.0 - abs(dot(normalize(vNormal), normalize(vVista)));',
  '  float borda = pow(f, 2.2);',
  '  float linhas = 0.8 + 0.2 * sin((vAltura * uLinhas - uTempo * 1.4 * uMovimento) * 6.28318);',
  '  float brilho = mix(0.45 + 0.95 * borda, 1.2, uRealce);',
  '  vec3 cor = uCor * brilho * linhas;',
  '  float alfa = clamp(mix(0.34 + 0.6 * borda, 0.96, uRealce) * uOpacidade * (0.9 + 0.1 * linhas), 0.0, 1.0);',
  '  gl_FragColor = vec4(cor, alfa);',
  '}'
].join('\n');

const FS_ANEL = [
  'uniform vec3 uCor;',
  'uniform float uTempo;',
  'uniform float uOpacidade;',
  'uniform float uMovimento;',
  'varying vec2 vUv;',
  'void main() {',
  '  float r = length(vUv - 0.5) * 2.0;',
  '  float anel = smoothstep(0.62, 0.8, r) * (1.0 - smoothstep(0.86, 1.0, r));',
  '  float miolo = (1.0 - smoothstep(0.0, 0.7, r)) * 0.22;',
  '  float pulso = 0.8 + 0.2 * sin(uTempo * 2.4 * uMovimento);',
  '  gl_FragColor = vec4(uCor * (anel * 1.3 + miolo), (anel * 0.9 + miolo) * pulso * uOpacidade);',
  '}'
].join('\n');

const VS_UV = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';

const FS_CONE = [
  'uniform vec3 uCor;',
  'uniform float uOpacidade;',
  'varying vec2 vUv;',
  'void main() {',
  '  float a = pow(1.0 - vUv.y, 2.0) * 0.16 * uOpacidade;',
  '  gl_FragColor = vec4(uCor, a);',
  '}'
].join('\n');

export function criarGuia(THREE, opcoes) {
  const op = opcoes || {};
  const reduzido = !!op.movimentoReduzido;
  const amp = reduzido ? 0.25 : 1;
  const corHex = op.cor || [0.32, 0.9, 1.0];
  const tempo = { value: 0 };
  const opac = { value: 1 };
  const mov = { value: reduzido ? 0 : 1 };
  const cor = { value: new THREE.Vector3(corHex[0], corHex[1], corHex[2]) };
  const corClara = { value: new THREE.Vector3(0.82, 1.0, 1.0) };
  const geometrias = [];
  const materiais = [];

  function material(realce, uCor) {
    const m = new THREE.ShaderMaterial({
      uniforms: { uCor: uCor || cor, uTempo: tempo, uOpacidade: opac, uRealce: { value: realce }, uLinhas: { value: 26 }, uMovimento: mov },
      vertexShader: VS, fragmentShader: FS, transparent: true, depthWrite: false, blending: THREE.NormalBlending
    });
    materiais.push(m);
    return m;
  }
  const matCorpo = material(0);
  const matDetalhe = material(1, corClara);

  function facetada(g) {
    const n = g.index ? g.toNonIndexed() : g;
    if (n !== g) { g.dispose(); }
    n.computeVertexNormals();
    geometrias.push(n);
    return n;
  }
  function malha(geo, mat, x, y, z, ordem) {
    const m = new THREE.Mesh(facetada(geo), mat || matCorpo);
    m.position.set(x || 0, y || 0, z || 0);
    m.renderOrder = ordem === undefined ? 2 : ordem;
    return m;
  }

  const raiz = new THREE.Group();
  raiz.name = 'guia-lasi';
  const corpo = new THREE.Group();
  raiz.add(corpo);

  // pernas e pés
  [-1, 1].forEach(function (lado) {
    corpo.add(malha(new THREE.CylinderGeometry(0.055, 0.045, 0.42, 6), matCorpo, 0.075 * lado, 0.25, 0));
    const pe = malha(new THREE.IcosahedronGeometry(0.062, 0), matCorpo, 0.075 * lado, 0.035, 0.025);
    pe.scale.set(1, 0.55, 1.45);
    corpo.add(pe);
  });
  // tronco
  const tronco = malha(new THREE.CapsuleGeometry(0.175, 0.3, 2, 7), matCorpo, 0, 0.63, 0);
  corpo.add(tronco);
  const cracha = malha(new THREE.BoxGeometry(0.085, 0.11, 0.012), matDetalhe, 0, 0.7, 0.172, 3);
  cracha.rotation.x = -0.08;
  corpo.add(cracha);
  // cabeça (pivô no pescoço)
  const pescoco = new THREE.Group();
  pescoco.position.set(0, 0.96, 0);
  corpo.add(pescoco);
  pescoco.add(malha(new THREE.CylinderGeometry(0.05, 0.06, 0.07, 6), matCorpo, 0, 0.02, 0));
  const cabeca = malha(new THREE.IcosahedronGeometry(0.165, 1), matCorpo, 0, 0.16, 0);
  pescoco.add(cabeca);
  const olhos = [-1, 1].map(function (lado) {
    const olho = malha(new THREE.SphereGeometry(0.022, 8, 6), matDetalhe, 0.058 * lado, 0.185, 0.142, 3);
    olho.scale.set(0.9, 1.35, 0.6);
    pescoco.add(olho);
    return olho;
  });
  const boca = malha(new THREE.SphereGeometry(0.036, 10, 5), matDetalhe, 0, 0.1, 0.148, 3);
  boca.scale.set(1.35, 0.22, 0.5);
  pescoco.add(boca);
  // pino de mapa em cima da cabeça
  const pino = new THREE.Group();
  pino.position.set(0, 0.36, 0);
  pescoco.add(pino);
  const ponta = malha(new THREE.ConeGeometry(0.042, 0.09, 6), matDetalhe, 0, 0, 0, 3);
  ponta.rotation.x = Math.PI;
  pino.add(ponta);
  pino.add(malha(new THREE.IcosahedronGeometry(0.05, 1), matDetalhe, 0, 0.065, 0, 3));
  // braços: grupo no ombro, antebraço no cotovelo
  function braco(lado) {
    const ombro = new THREE.Group();
    ombro.position.set(0.215 * lado, 0.88, 0);
    ombro.add(malha(new THREE.CylinderGeometry(0.042, 0.036, 0.27, 6), matCorpo, 0, -0.13, 0));
    const cotovelo = new THREE.Group();
    cotovelo.position.set(0, -0.27, 0);
    ombro.add(cotovelo);
    cotovelo.add(malha(new THREE.CylinderGeometry(0.036, 0.03, 0.22, 6), matCorpo, 0, -0.11, 0));
    cotovelo.add(malha(new THREE.IcosahedronGeometry(0.047, 0), matCorpo, 0, -0.245, 0.005));
    corpo.add(ombro);
    return { ombro: ombro, cotovelo: cotovelo, lado: lado };
  }
  const bracoD = braco(-1);      // direito do personagem (ele olha para +z)
  const bracoE = braco(1);

  // base do projetor: anel de luz e cone
  const base = new THREE.Group();
  raiz.add(base);
  const geoAnel = new THREE.PlaneGeometry(0.95, 0.95);
  geometrias.push(geoAnel);
  const matAnel = new THREE.ShaderMaterial({ uniforms: { uCor: cor, uTempo: tempo, uOpacidade: opac, uMovimento: mov }, vertexShader: VS_UV,
    fragmentShader: FS_ANEL, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  materiais.push(matAnel);
  const anel = new THREE.Mesh(geoAnel, matAnel);
  anel.rotation.x = -Math.PI / 2;
  anel.position.y = 0.004;
  anel.renderOrder = 0;
  base.add(anel);
  const geoCone = new THREE.CylinderGeometry(0.3, 0.4, 1.45, 24, 1, true);
  geometrias.push(geoCone);
  const matCone = new THREE.ShaderMaterial({ uniforms: { uCor: cor, uOpacidade: opac }, vertexShader: VS_UV, fragmentShader: FS_CONE,
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
  materiais.push(matCone);
  const cone = new THREE.Mesh(geoCone, matCone);
  cone.position.y = 0.725;
  cone.renderOrder = 1;
  base.add(cone);
  // partículas subindo (sem elas com movimento reduzido)
  const N = reduzido ? 0 : 36;
  let particulas = null;
  if (N) {
    const pos = new Float32Array(N * 3);
    const fase = [];
    for (let i = 0; i < N; i++) {
      const a = Math.random() * Math.PI * 2, r = 0.12 + Math.random() * 0.24;
      pos[i * 3] = Math.cos(a) * r; pos[i * 3 + 1] = Math.random() * 1.3; pos[i * 3 + 2] = Math.sin(a) * r;
      fase.push(0.18 + Math.random() * 0.3);
    }
    const geoP = new THREE.BufferGeometry();
    geoP.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geometrias.push(geoP);
    const matP = new THREE.PointsMaterial({ color: 0x7ff0ff, size: 0.022, transparent: true, opacity: 0.75, depthWrite: false,
      blending: THREE.AdditiveBlending });
    materiais.push(matP);
    particulas = new THREE.Points(geoP, matP);
    particulas.userData.fase = fase;
    particulas.renderOrder = 1;
    base.add(particulas);
  }

  // ------------------------------------------------------------------------------------------ animação
  const E = { t: 0, nivel: 0, alvo: 0, piscarEm: 1.8 + Math.random() * 2, piscando: 0, aceno: 0, festa: 0, apontar: null, opacidade: 1,
    giroAlvo: null, falou: 0 };
  const tmpV = new THREE.Vector3(), tmpQ = new THREE.Quaternion(), baixo = new THREE.Vector3(0, -1, 0);

  function rumo(atual, alvo, k) { return atual + (alvo - atual) * k; }

  function pose(b, z, x, k) {
    // rotation e quaternion andam juntos no three.js: ler a rotação atual mantém a transição suave depois de apontar
    const r = b.ombro.rotation;
    r.set(rumo(r.x, x || 0, k), rumo(r.y, 0, k), rumo(r.z, z, k));
  }

  function atualizar(dt) {
    dt = Math.min(0.1, Math.max(0, dt || 0));
    E.t += dt;
    const t = E.t, k = Math.min(1, dt * 8);
    tempo.value = t;
    // respirar e olhar em volta
    const resp = Math.sin(t * 1.7);
    tronco.scale.set(1 + 0.012 * resp * amp, 1 + 0.022 * resp * amp, 1 + 0.012 * resp * amp);
    pescoco.position.y = 0.96 + 0.007 * resp * amp;
    E.nivel += (E.alvo - E.nivel) * Math.min(1, dt * 20);
    E.alvo *= Math.pow(0.02, dt);                              // o nível cai sozinho se ninguém chamar falar()
    pescoco.rotation.y = rumo(pescoco.rotation.y, amp * 0.2 * Math.sin(t * 0.37), k);
    pescoco.rotation.x = rumo(pescoco.rotation.x, -0.05 * E.nivel + amp * 0.04 * Math.sin(t * 0.53), k);
    // piscar
    E.piscarEm -= dt;
    if (E.piscarEm <= 0) { E.piscando = 0.14; E.piscarEm = 2.4 + Math.random() * 3.2; }
    const fechado = E.piscando > 0;
    if (fechado) { E.piscando -= dt; }
    olhos.forEach(function (o) { o.scale.y = fechado ? 0.15 : 1.35; });
    // boca
    boca.scale.y = 0.22 + Math.min(1, E.nivel) * 0.95;
    boca.scale.x = 1.35 - Math.min(1, E.nivel) * 0.25;
    // braços
    const kb = Math.min(1, dt * 10);
    if (E.aceno > 0) {
      E.aceno -= dt;
      pose(bracoD, -2.5, 0, kb);
      bracoD.cotovelo.rotation.z = (reduzido ? 0.2 : 0.5 * Math.sin(t * 9));
      pose(bracoE, 0.14, 0, kb);
    } else if (E.festa > 0) {
      E.festa -= dt;
      pose(bracoD, -2.7, 0, kb);
      pose(bracoE, 2.7, 0, kb);
      bracoD.cotovelo.rotation.z = 0.3 * Math.sin(t * 11) * amp;
      bracoE.cotovelo.rotation.z = -0.3 * Math.sin(t * 11) * amp;
      corpo.position.y = reduzido ? 0 : 0.11 * Math.abs(Math.sin(t * 7));
      if (!reduzido) { corpo.rotation.y += dt * 5.2; }
      if (E.festa <= 0) { corpo.position.y = 0; corpo.rotation.y = 0; }
    } else if (E.apontar) {
      // apontar: o braço direito vai da posição "para baixo" até a direção pedida (no espaço do personagem)
      tmpV.copy(E.apontar);
      raiz.updateMatrixWorld();
      tmpQ.copy(raiz.getWorldQuaternion(new THREE.Quaternion())).invert();
      tmpV.applyQuaternion(tmpQ).normalize();
      if (tmpV.lengthSq() > 0.5) {
        const q = new THREE.Quaternion().setFromUnitVectors(baixo, tmpV);
        bracoD.ombro.quaternion.slerp(q, kb);
      }
      bracoD.cotovelo.rotation.z = rumo(bracoD.cotovelo.rotation.z, 0, kb);
      pose(bracoE, 0.14, 0, kb);
    } else {
      const falando = E.nivel > 0.06 || (t - E.falou) < 0.5;
      pose(bracoD, -0.14 - (falando ? 0.12 + 0.1 * Math.sin(t * 2.1) * amp : 0), falando ? -0.25 : 0, kb);
      pose(bracoE, 0.14 + (falando ? 0.08 * Math.sin(t * 1.7 + 1) * amp : 0), falando ? -0.15 : 0, kb);
      bracoD.cotovelo.rotation.z = rumo(bracoD.cotovelo.rotation.z, falando ? -0.35 : 0, kb);
      bracoE.cotovelo.rotation.z = rumo(bracoE.cotovelo.rotation.z, falando ? 0.25 : 0, kb);
    }
    // pino e cintilar
    pino.position.y = 0.36 + 0.016 * Math.sin(t * 2.2) * amp;
    pino.rotation.y += dt * 0.9 * amp;
    opac.value = E.opacidade * (reduzido ? 1 : 0.93 + 0.07 * Math.sin(t * 37) * Math.sin(t * 23.3));
    if (particulas) {
      const p = particulas.geometry.attributes.position, fase = particulas.userData.fase;
      for (let i = 0; i < p.count; i++) {
        let y = p.getY(i) + dt * fase[i];
        if (y > 1.35) { y = 0.02; }
        p.setY(i, y);
      }
      p.needsUpdate = true;
    }
    // virar para quem olha (suave)
    if (E.giroAlvo !== null && E.festa <= 0) {
      let d = E.giroAlvo - raiz.rotation.y;
      d = Math.atan2(Math.sin(d), Math.cos(d));
      raiz.rotation.y += d * Math.min(1, dt * 4);
    }
  }

  return {
    raiz: raiz,
    corpo: corpo,
    atualizar: atualizar,
    /* nível da fala de 0 a 1 (áudio analisado ou pulso de uma palavra da voz sintética) */
    falar: function (nivel) { E.alvo = Math.max(E.alvo, Math.min(1, nivel || 0)); if (nivel > 0.05) { E.falou = E.t; } },
    acenar: function (s) { E.aceno = s || 1.8; E.festa = 0; },
    comemorar: function (s) { E.festa = s || 2.2; E.aceno = 0; },
    /* direção no mundo (THREE.Vector3) para o braço apontar, ou null */
    apontar: function (dir) { E.apontar = dir ? dir.clone() : null; },
    /* gira o guia (em volta do eixo vertical) para ficar de frente para um ponto do mundo */
    virarPara: function (ponto) {
      raiz.updateMatrixWorld();
      const p = raiz.getWorldPosition(new THREE.Vector3());
      E.giroAlvo = Math.atan2(ponto.x - p.x, ponto.z - p.z);
    },
    definirOpacidade: function (v) { E.opacidade = v; },
    estado: function () { return { nivel: E.nivel, aceno: E.aceno > 0, festa: E.festa > 0, apontando: !!E.apontar }; },
    descartar: function () {
      geometrias.forEach(function (g) { g.dispose(); });
      materiais.forEach(function (m) { m.dispose(); });
      if (raiz.parent) { raiz.parent.remove(raiz); }
    }
  };
}

/* Vídeo de uma pessoa real como "holograma": o fundo verde sai no shader (chroma key na diferença de crominância,
   com borda suave e redução do verde que vaza no contorno), com as linhas de varredura do guia. */
const FS_PESSOA = [
  'uniform sampler2D uVideo;',
  'uniform vec3 uChave;',
  'uniform float uTol;',
  'uniform float uTempo;',
  'uniform float uMovimento;',
  'varying vec2 vUv;',
  'vec2 crominancia(vec3 c) { return vec2(-0.168736 * c.r - 0.331264 * c.g + 0.5 * c.b, 0.5 * c.r - 0.418688 * c.g - 0.081312 * c.b); }',
  'void main() {',
  '  vec4 t = texture2D(uVideo, vUv);',
  '  float d = distance(crominancia(t.rgb), crominancia(uChave));',
  '  float a = smoothstep(uTol, uTol + 0.08, d);',
  '  vec3 c = t.rgb;',
  '  float vaza = max(0.0, c.g - max(c.r, c.b));',
  '  c.g -= vaza * 0.85;',
  '  float linhas = 0.9 + 0.1 * sin((vUv.y * 140.0 - uTempo * 3.0 * uMovimento) * 6.28318);',
  '  c = mix(c, c * vec3(0.8, 1.0, 1.12), 0.3) * linhas;',
  '  gl_FragColor = vec4(c, a * 0.96);',
  '}'
].join('\n');

export function criarPessoa(THREE, video, opcoes) {
  const op = opcoes || {};
  const chave = hexParaVetor(THREE, op.cor || '#00b140');
  const textura = new THREE.VideoTexture(video);
  textura.minFilter = THREE.LinearFilter;
  textura.magFilter = THREE.LinearFilter;
  textura.generateMipmaps = false;
  const tempo = { value: 0 };
  const mat = new THREE.ShaderMaterial({
    uniforms: { uVideo: { value: textura }, uChave: { value: chave }, uTol: { value: op.tolerancia || 0.12 }, uTempo: tempo,
      uMovimento: { value: op.movimentoReduzido ? 0 : 1 } },
    vertexShader: VS_UV, fragmentShader: FS_PESSOA, transparent: true, depthWrite: false
  });
  const geo = new THREE.PlaneGeometry(1, 1);
  geo.translate(0, 0.5, 0);                      // a base do plano fica no chão
  const plano = new THREE.Mesh(geo, mat);
  plano.renderOrder = 2;
  const altura = op.altura || 1.7;
  function proporcao() {
    const w = video.videoWidth || op.largura || 9, h = video.videoHeight || op.alturaPx || 16;
    plano.scale.set(altura * w / h, altura, 1);
  }
  proporcao();
  video.addEventListener('loadedmetadata', proporcao);
  return {
    malha: plano,
    atualizar: function (dt) { tempo.value += dt || 0; },
    descartar: function () { geo.dispose(); mat.dispose(); textura.dispose(); if (plano.parent) { plano.parent.remove(plano); } }
  };
}

export function hexParaVetor(THREE, hex) {
  const n = parseInt(String(hex || '#00b140').replace('#', ''), 16) || 0x00b140;
  return new THREE.Vector3(((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255);
}
