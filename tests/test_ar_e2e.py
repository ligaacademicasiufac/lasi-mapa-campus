"""Pacote B (Guia): o guia com câmera no navegador (Playwright com o Microsoft Edge), com o servidor de produção.

- Câmera falsa do Chromium (--use-fake-device-for-media-stream, --use-fake-ui-for-media-stream), GPS fixo do contexto
  (set_geolocation, inclusive com precisão ruim) e eventos de orientação sintéticos (deviceorientationabsolute do
  Android e webkitCompassHeading do iPhone).
- Confere: seta, distância e uma instrução de cada vez; a câmera que para sozinha volta; GPS fraco vira o modo só
  bússola; dentro do prédio a seta é aproximada e o QR corrige a posição; chegada; modo sem câmera; o pedido ao servidor
  só leva o destino; nenhum pedido para fora; nenhum erro de JavaScript nem violação da CSP.
- As contas do celular (ar-calc.js) dão os mesmos passos, distâncias e rumos que o Python (interior_grafo.py).
Pula se o Playwright ou o Edge faltarem.
"""
import json
import random
import urllib.parse
import urllib.request

import pytest

import interior_grafo as ig
import test_interior_dados as demo

playwright = pytest.importorskip('playwright.sync_api')
ARGS = ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream']
CSP = "window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"
GEO = ig.Georef((-67.8648649, -9.9571093), 1.1, 83.42, 21.09)        # quadro do Bloco A07 (o mesmo que o app calcula do OSM)
ESTADO = ("() => ({modo: document.getElementById('guia-ar').getAttribute('data-modo'), instrucao: document.getElementById('guia-ar-instrucao').textContent,"
          " metros: document.getElementById('guia-ar-metros').textContent, angulo: Number(document.getElementById('guia-ar-seta').getAttribute('data-angulo')),"
          " alerta: document.getElementById('guia-ar-alerta').textContent, cheguei: !document.getElementById('guia-ar-cheguei').hidden,"
          " camera: document.getElementById('guia-ar').getAttribute('data-camera'), gps: document.getElementById('guia-ar-gps').textContent})")


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    proc, base = demo.servidor_de_demonstracao(tmp_path_factory.mktemp('guia-ar-e2e') / 'data', demo.porta_livre())
    yield base
    demo.parar_servidor(proc)


def _navegador(p):
    try:
        return p.chromium.launch(channel='msedge', headless=True, args=ARGS)
    except Exception as erro:  # noqa: BLE001
        pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)


def _esperar(page, condicao, vezes=40):
    """Espera uma condição do estado da tela (wait_for_function usaria eval, que a CSP do site bloqueia)."""
    estado = None
    for _ in range(vezes):
        estado = page.evaluate(ESTADO)
        if condicao(estado):
            return estado
        page.wait_for_timeout(150)
    raise AssertionError('estado esperado não chegou: %s' % estado)


TRILHA = ("() => { const v = document.getElementById('guia-ar-video'), t = v.srcObject && v.srcObject.getVideoTracks()[0];"
          " return t ? [t.readyState, t.kind, t.enabled] : null; }")


def _trilha_viva(page, vezes=60):
    """Espera a trilha da câmera falsa viva. No Edge sem tela ela às vezes termina sozinha logo depois de ligar
    ("ended", visto na suíte inteira de 08/12/2026); o guia liga a câmera de novo (ar.js, cameraParou), então o teste
    espera a trilha nova em vez de ler uma vez só."""
    trilha = None
    for _ in range(vezes):
        trilha = page.evaluate(TRILHA)
        if trilha == ['live', 'video', True]:
            break
        page.wait_for_timeout(150)
    return trilha


def _girar(page, alpha=None, ios=None, vezes=24):
    """Eventos de orientação sintéticos: celular em pé (beta 90). alpha: Android (absoluto); ios: webkitCompassHeading."""
    page.evaluate("""([alpha, ios, vezes]) => {
      for (let i = 0; i < vezes; i++) {
        if (ios === null) {
          window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute', {alpha: alpha, beta: 90, gamma: 0, absolute: true}));
        } else {
          const ev = new DeviceOrientationEvent('deviceorientation', {alpha: 10, beta: 90, gamma: 0, absolute: false});
          Object.defineProperty(ev, 'webkitCompassHeading', {value: ios});
          Object.defineProperty(ev, 'webkitCompassAccuracy', {value: 10});
          window.dispatchEvent(ev);
        }
      }
    }""", [alpha, ios, vezes])


def _angulo(a):
    return ((a + 180) % 360) - 180


def test_guia_com_camera_falsa_gps_fixo_e_bussola_sintetica(servidor):
    base = servidor
    fora = GEO.lonlat(40.0, -12.0)            # 15 m ao norte da entrada principal do Bloco A07, ao ar livre
    porta = GEO.lonlat(40.0, 1.6)             # 1,5 m da entrada
    problemas, pedidos = [], []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR',
                              geolocation={'latitude': fora[1], 'longitude': fora[0], 'accuracy': 8},
                              permissions=['geolocation', 'camera', 'accelerometer', 'gyroscope', 'magnetometer'])
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
        page.on('request', lambda r: pedidos.append(r.url))
        page.goto(base + '/ar?para=sala:jersey-nazareno-sala-5')
        # alternativa em texto antes de começar: os passos a partir da entrada principal
        page.click('text=Passos em texto')
        page.wait_for_selector('#guia-ar-previa li')
        previa = page.inner_text('#guia-ar-previa')
        assert 'A partir da entrada principal' in previa and 'Suba a escada até o 1º andar' in previa
        assert page.evaluate('document.documentElement.scrollWidth') <= 400
        page.click('#guia-ar-comecar')
        page.wait_for_selector('#guia-ar', state='visible')
        e = _esperar(page, lambda s: s['instrucao'] == 'Siga a seta' and s['camera'] == '1')
        assert e['modo'] == 'externo' and e['gps'] == 'GPS ±8 m' and e['metros'].endswith(' m')
        # a trilha de vídeo está viva e pede a câmera de trás (no Edge sem tela, os quadros da câmera falsa às vezes não
        # chegam ao elemento de vídeo: isso é do navegador de teste, por isso o teste confere a trilha, não os quadros)
        assert _trilha_viva(page) == ['live', 'video', True]
        # a câmera que para sozinha (outro app pegou a câmera, uma ligação) volta: o guia solta a trilha velha e liga
        # de novo, sem sair do modo com câmera
        velha = page.evaluate("(() => { const t = document.getElementById('guia-ar-video').srcObject.getVideoTracks()[0];"
                              " window.__trilhaVelha = t; t.dispatchEvent(new Event('ended')); return t.id; })()")
        assert _trilha_viva(page) == ['live', 'video', True]
        assert page.evaluate("document.getElementById('guia-ar-video').srcObject.getVideoTracks()[0].id") != velha
        assert page.evaluate('window.__trilhaVelha.readyState') == 'ended'
        assert page.get_attribute('#guia-ar', 'data-camera') == '1'
        assert page.evaluate("document.getElementById('guia-ar').scrollWidth") <= 390       # nada vaza para os lados
        assert page.evaluate("document.activeElement.id") == 'guia-ar-instrucao'          # leitor de tela começa na instrução
        # bússola do Android: olhando para o oeste, a entrada (ao sul) fica à esquerda; olhando para o sul, em frente
        _girar(page, alpha=90)
        assert abs(page.evaluate('window.GuiaAR.rumo') - 270) < 0.5
        e = _esperar(page, lambda s: abs(_angulo(s['angulo'] + 90)) < 20)
        assert 'Bússola ligada' in page.inner_text('#guia-ar-bussola')
        _girar(page, alpha=180)
        _esperar(page, lambda s: abs(_angulo(s['angulo'])) < 20)
        # bússola do iPhone (webkitCompassHeading): olhando para o leste, a entrada fica à direita
        _girar(page, ios=90)
        assert abs(page.evaluate('window.GuiaAR.rumo') - 90) < 1
        _esperar(page, lambda s: abs(_angulo(s['angulo'] - 90)) < 20)
        # GPS fraco: avisa e passa para o modo só bússola, com "Cheguei aqui"
        ctx.set_geolocation({'latitude': fora[1], 'longitude': fora[0], 'accuracy': 60})
        e = _esperar(page, lambda s: s['modo'] == 'bussola')
        assert 'GPS fraco (±60 m)' in e['alerta'] and e['cheguei'] and e['gps'] == 'GPS ±60 m'
        # GPS bom na frente da entrada: os passos de dentro, com a seta aproximada
        ctx.set_geolocation({'latitude': porta[1], 'longitude': porta[0], 'accuracy': 6})
        e = _esperar(page, lambda s: s['modo'] == 'interno')
        assert e['instrucao'] == 'Entre pela entrada principal' and 'aproximada' in e['alerta'] and e['cheguei']
        # um QR lido (âncora na planta) corrige a posição dentro do prédio
        assert page.evaluate("window.GuiaAR.usarQr('Q0002')") is True
        _girar(page, alpha=180)                  # a bússola continua mandando eventos: o aviso do QR fica na tela
        e = _esperar(page, lambda s: s['instrucao'] == 'Com a placa às costas, vire à esquerda')
        assert 'Posição corrigida pelo QR Q0002' in e['alerta'] and e['metros'] == '18 m'
        for _ in range(6):
            if page.is_visible('#guia-ar-cheguei'):
                page.click('#guia-ar-cheguei')
        e = _esperar(page, lambda s: s['modo'] == 'chegou')
        assert e['instrucao'] == 'Chegou: Sala 5 · Bloco Jersey Nazareno'
        # a lista de passos (alternativa em texto) está dentro do guia também
        page.click('#guia-ar-passos')
        assert page.locator('#guia-ar-ol li').count() == 4
        # modo sem câmera
        page.click('#guia-ar-camera')
        e = _esperar(page, lambda s: s['camera'] == '0')
        assert page.evaluate("document.getElementById('guia-ar-video').srcObject") is None
        assert page.evaluate("document.querySelector('.app-header').inert && document.getElementById('guia-ar-inicio').inert")
        page.keyboard.press('Escape')
        assert page.is_hidden('#guia-ar')
        assert page.evaluate("!document.querySelector('.app-header').inert && document.activeElement.id === 'guia-ar-comecar'")
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp, csp
    fora_do_site = [u for u in pedidos if not u.startswith((base, 'data:', 'blob:'))]
    assert not fora_do_site, fora_do_site[:5]
    arvores = [u for u in pedidos if '/ar/arvore.json' in u]
    assert arvores and all(set(urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)) <= {'para', 'sem_escadas'} for u in arvores)


def test_contas_do_celular_iguais_as_do_python(servidor):
    """ar-calc.js (no navegador) e interior_grafo.py dão os mesmos passos, distâncias, setas e rumos."""
    base = servidor
    with urllib.request.urlopen(base + '/ar/arvore.json?para=sala:jersey-nazareno-sala-5', timeout=20) as r:
        corpo = json.loads(r.read().decode('utf-8'))
    arv, nome = corpo['arvore'], corpo['destino']['nome']
    sorteio = random.Random(37)
    inicios = sorted({a['no'] for a in corpo['ancoras'].values()} | set(sorteio.sample(range(len(arv['nos'])), 25)))
    python = {}
    for i in inicios:
        passos = ig.instrucoes(ig.caminho_da_arvore(arv, i), nome)
        python[str(i)] = [[p['texto'], p['detalhe'], p['metros'], p['seta']] for p in passos]
    pontos = [GEO.lonlat(40.0, -12.0), GEO.lonlat(-10.0, 10.6), GEO.lonlat(90.0, 25.0), (-67.8657, -9.9549)]
    angulos = [[sorteio.uniform(0, 360), sorteio.uniform(-180, 180), sorteio.uniform(-90, 90)] for _ in range(40)] + [[90, 90, 0], [0, 90, 0]]
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        page = nav.new_page()
        page.goto(base + '/ar?para=sala:jersey-nazareno-sala-5')
        js = page.evaluate("""([arv, nome, inicios, pontos, angulos]) => {
          const C = window.GuiaCalc, passos = {};
          inicios.forEach(i => { passos[String(i)] = C.instrucoes(C.caminho(arv, i), nome, '').map(p => [p.texto, p.detalhe, p.metros, p.seta]); });
          return {passos: passos, perto: pontos.map(q => C.noMaisPerto(arv, q, 150)),
                  rumos: angulos.map(a => C.rumoBussola(a[0], a[1], a[2])), metros: inicios.map(i => C.caminho(arv, i).length)};
        }""", [arv, nome, inicios, pontos, angulos])
        nav.close()
    assert js['passos'] == python
    assert js['perto'] == [ig.no_mais_perto(arv, q) for q in pontos]
    for a, r in zip(angulos, js['rumos']):
        assert abs(_angulo(r - ig.rumo_bussola(*a))) < 1e-6, a
    assert js['metros'] == [len(ig.caminho_da_arvore(arv, i)) for i in inicios]
