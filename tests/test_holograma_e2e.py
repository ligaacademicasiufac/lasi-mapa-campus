"""Holograma (pedido da equipe LASI de 07/12/2026) no navegador: Playwright com o Microsoft Edge e o servidor de produção.

- Câmera falsa do Chromium (--use-fake-device-for-media-stream, --use-fake-ui-for-media-stream), GPS fixo do contexto
  e eventos de orientação sintéticos (deviceorientation e deviceorientationabsolute).
- Guia 3D: o canvas desenha (pixels não vazios, ciano do holograma), as legendas avançam, os cartões de fatos aparecem,
  pausar e continuar, AR simplificado com a câmera falsa e os sensores, modo 3D sem câmera, modo texto sem JavaScript,
  vídeo de pessoa com o fundo verde tirado (o vídeo de teste é uma figura de formas coloridas, não uma pessoa).
- Guia com câmera (/ar): seta 3D, trilha no chão, o guia que anda junto, aviso antes da curva (vibração e voz), chegada.
- Contas do celular (ar_nav_calc.js) iguais às do Python (holograma.py).
- Nenhum erro de JavaScript, nenhuma violação da CSP e nenhum pedido para fora do site.
WebXR não existe no Edge sem tela: a sessão immersive-ar só pode ser conferida num Android com ARCore (Tarefa de
pessoas, junto com o teste no iPhone). Pula se o Playwright ou o Edge faltarem.
"""
import random

import pytest

import holograma
import interior_grafo as ig
import test_holograma_dados as hd
import test_interior_dados as planta

playwright = pytest.importorskip('playwright.sync_api')
ARGS = ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required']
INICIO = ("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"
          "window.__vib = []; navigator.vibrate = (p) => { window.__vib.push(p); return true; };")
GEO = ig.Georef((-67.8648649, -9.9571093), 1.1, 83.42, 21.09)
PERMISSOES = ['camera', 'accelerometer', 'gyroscope', 'magnetometer', 'geolocation']
ORIENTAR = """([alpha, beta, vezes]) => { for (let i = 0; i < vezes; i++) {
  window.dispatchEvent(new DeviceOrientationEvent('deviceorientation', {alpha: alpha, beta: beta, gamma: 0, absolute: false}));
  window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute', {alpha: alpha, beta: beta, gamma: 0, absolute: true})); } }"""


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    proc, base = hd.servidor(tmp_path_factory.mktemp('holograma-e2e') / 'data', planta.porta_livre())
    yield base
    planta.parar_servidor(proc)


def _navegador(p):
    try:
        return p.chromium.launch(channel='msedge', headless=True, args=ARGS)
    except Exception as erro:  # noqa: BLE001
        pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)


def _pagina(nav, base, problemas, pedidos, **extra):
    opcoes = dict(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR', permissions=PERMISSOES)
    opcoes.update(extra)
    ctx = nav.new_context(**opcoes)
    ctx.add_init_script(INICIO)
    page = ctx.new_page()
    page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
    page.on('request', lambda r: pedidos.append(r.url))
    return ctx, page


def _esperar(page, js, condicao, vezes=80, ms=150):
    """Espera uma condição sobre page.evaluate(js) (wait_for_function usaria eval, que a CSP do site bloqueia)."""
    valor = None
    for _ in range(vezes):
        valor = page.evaluate(js)
        if condicao(valor):
            return valor
        page.wait_for_timeout(ms)
    raise AssertionError('condição não chegou: %s' % (valor,))


def _sem_problemas(page, base, problemas, pedidos):
    assert not problemas, problemas
    assert page.evaluate('window.__csp') == []
    fora = [u for u in pedidos if not u.startswith((base, 'data:', 'blob:'))]
    assert not fora, fora[:5]


ESTADO = 'window.Holograma.estado()'
AMOSTRA = 'window.Holograma.amostra()'


def test_guia_3d_sem_camera_desenha_fala_e_mostra_os_fatos(servidor):
    base, problemas, pedidos = servidor, [], []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx, page = _pagina(nav, base, problemas, pedidos)
        page.goto(base + '/holograma/local/A07')
        # sem WebXR no Edge: o modo AR é o simplificado (a resposta do navegador sobre o WebXR chega depois do carregamento)
        _esperar(page, "document.getElementById('holo-suporte').textContent", lambda t: 'AR simplificado' in t)
        assert page.evaluate('document.documentElement.scrollWidth') <= 390
        page.click('button[data-modo="3d"]')
        e = _esperar(page, ESTADO, lambda s: s['modo'] == '3d' and s['colocado'] and s['tocando'])
        assert e['narracao'] == 'sintetica' and e['legenda'] == 0 and e['texto'] == 'Demonstração LASI: o Bloco A07'
        a = page.evaluate(AMOSTRA)
        assert a['desenhados'] > 0.03 * a['total'] and a['ciano'] > 0.5 * a['desenhados']      # o holograma ciano aparece
        assert page.evaluate("document.activeElement.id") == 'holo-fechar'
        assert page.evaluate("document.querySelector('.app-header').inert")
        # legendas avançam (voz do navegador ou ritmo de leitura) e os cartões de fatos aparecem
        e = _esperar(page, ESTADO, lambda s: s['legenda'] >= 2 and s['cartoes'] >= 1, vezes=160)
        assert e['texto'] and e['progresso'] > 0.4
        assert page.locator('#holo-cartoes .holo-cartao').count() >= 1
        # pausar e continuar
        page.click('#holo-tocar')
        e = _esperar(page, ESTADO, lambda s: s['pausado'])
        assert page.inner_text('#holo-tocar') == 'Continuar'
        parada = e['legenda']
        page.wait_for_timeout(1800)
        assert page.evaluate(ESTADO)['legenda'] == parada
        page.click('#holo-tocar')
        _esperar(page, ESTADO, lambda s: s['tocando'] and not s['pausado'])
        # teclado no canvas e legendas desligadas
        page.focus('#holo-canvas')
        page.keyboard.press('ArrowLeft')
        page.click('#holo-legendas')
        assert page.get_attribute('#holo-legendas', 'aria-pressed') == 'false' and page.is_hidden('#holo-legenda')
        page.keyboard.press('Escape')
        assert page.is_hidden('#holo-palco')
        assert page.evaluate("document.activeElement.getAttribute('data-modo')") == '3d'
        assert not page.evaluate("document.querySelector('.app-header').inert")
        _sem_problemas(page, base, problemas, pedidos)
        nav.close()


def test_ar_simplificado_com_camera_falsa_sensores_e_gravacao(servidor):
    base, problemas, pedidos = servidor, [], []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx, page = _pagina(nav, base, problemas, pedidos)
        page.goto(base + '/holograma/sala/' + hd.SALA)
        page.click('button[data-modo="ar"]')
        page.evaluate(ORIENTAR, [30, 80, 12])
        e = _esperar(page, ESTADO, lambda s: s['camera'] and s['colocado'])
        assert e['modo'] == 'pseudo' and e['orientacoes'] >= 1 and e['narracao'] == 'gravacao'
        trilha = page.evaluate("(() => { const t = document.getElementById('holo-camera').srcObject.getVideoTracks()[0]; return [t.readyState, t.kind]; })()")
        assert trilha == ['live', 'video']
        assert page.evaluate("getComputedStyle(document.getElementById('holo-camera')).display") == 'block'
        a = page.evaluate(AMOSTRA)
        assert a['desenhados'] > 0.01 * a['total']
        # o guia fica no lugar: girar o celular para o lado tira o guia do centro da tela
        page.evaluate(ORIENTAR, [75, 80, 30])
        page.wait_for_timeout(600)
        assert page.evaluate(AMOSTRA)['desenhados'] < a['desenhados']
        page.evaluate(ORIENTAR, [30, 80, 30])
        page.wait_for_timeout(600)
        # tamanho pelo teclado (+), como a pinça
        page.focus('#holo-canvas')
        page.keyboard.press('+')
        page.keyboard.press('+')
        assert page.evaluate(ESTADO)['escala'] > 1.15
        # a gravação (5 s) leva as legendas da transcrição até o fim
        e = _esperar(page, ESTADO, lambda s: s['fim'], vezes=120)
        assert e['legenda'] == 2 and page.inner_text('#holo-tocar') == 'Ouvir de novo'
        assert page.is_visible('#holo-rota')
        # sem câmera: o mesmo guia em 3D
        page.click('#holo-trocar')
        e = _esperar(page, ESTADO, lambda s: s['modo'] == '3d')
        assert not e['camera'] and page.evaluate("document.getElementById('holo-camera').srcObject") is None
        _sem_problemas(page, base, problemas, pedidos)
        nav.close()


def test_video_de_pessoa_aparece_sem_o_fundo_verde(servidor):
    base, problemas, pedidos = servidor, [], []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx, page = _pagina(nav, base, problemas, pedidos)
        page.goto(base + '/holograma/sala/' + hd.SALA_VIDEO)
        assert 'Vídeo de Figura de teste' in page.inner_text('.holo-inicio')
        page.click('button[data-modo="3d"]')
        _esperar(page, "document.getElementById('holo-pessoa').currentTime", lambda t: t > 0.4, vezes=100)
        e = _esperar(page, ESTADO, lambda s: s['legenda'] >= 1, vezes=100)
        assert e['narracao'] == 'video'
        a = page.evaluate(AMOSTRA)
        assert a['azul'] > 200                          # a figura do vídeo aparece
        assert a['verde'] < 0.01 * a['desenhados']      # e o fundo verde saiu
        _sem_problemas(page, base, problemas, pedidos)
        nav.close()


def test_modo_texto_funciona_sem_javascript(servidor):
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 320, 'height': 640}, java_script_enabled=False, locale='pt-BR')
        page = ctx.new_page()
        page.goto(servidor + '/holograma/local/A07?modo=texto')
        texto = page.text_content('#holo-texto')          # os títulos do LASI são maiúsculos por CSS: o texto vem do DOM
        assert 'O guia conta a história frase por frase.' in texto and 'Fatos do lugar' in texto and 'Banheiros' in texto
        assert page.is_hidden('button[data-modo="ar"]') and page.is_hidden('button[data-modo="3d"]')
        # com JavaScript, a 320 px, nada rola de lado (guia, convite na sala e área da equipe ficam para o teste de telas)
        outra = nav.new_context(viewport={'width': 320, 'height': 640}, is_mobile=True, locale='pt-BR').new_page()
        larguras = []
        for url in ('/holograma/local/A07?modo=texto', '/holograma/sala/' + hd.SALA, '/sala/' + hd.SALA, '/holograma/local/A06'):
            outra.goto(servidor + url)
            larguras.append(outra.evaluate('document.documentElement.scrollWidth'))
        nav.close()
    assert max(larguras) <= 320, larguras


def test_camada_3d_do_guia_com_camera_curva_e_chegada(servidor):
    base, problemas, pedidos = servidor, [], []
    fora = GEO.lonlat(40.0, -30.0)               # 30 m ao norte da entrada principal do Bloco A07
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx, page = _pagina(nav, base, problemas, pedidos, geolocation={'latitude': fora[1], 'longitude': fora[0], 'accuracy': 6})
        page.goto(base + '/ar?para=sala:' + planta.SALAS['s5'])
        assert page.is_visible('#ar-nav-junto') and page.is_checked('#ar-nav-3d')
        page.click('#guia-ar-comecar')
        page.evaluate(ORIENTAR, [180, 75, 20])
        _esperar(page, "document.getElementById('guia-ar-instrucao').textContent", lambda t: t == 'Siga a seta')   # rota pelo GPS
        e = _esperar(page, 'window.ArNav.estado()', lambda s: s['ativo'] and s['marcas'] >= 3 and s['guiaVisivel'])
        assert e['guia']['apontando'] and abs(e['rumo'] - 180) < 1
        assert page.inner_text('#ar-nav-depois').startswith('Depois: ')              # a instrução seguinte, já na tela
        assert page.evaluate("document.getElementById('guia-ar').classList.contains('com-3d')")
        assert page.evaluate('window.ArNav.amostra()')['desenhados'] > 0
        assert page.evaluate("document.activeElement.id") == 'guia-ar-instrucao'
        # voz sob demanda
        page.click('#ar-nav-voz-bt')
        assert page.get_attribute('#ar-nav-voz-bt', 'aria-pressed') == 'true'
        # aviso antes da curva: rota sintética de 20 m para o norte e uma curva à direita, a pessoa a 6 m da curva
        page.evaluate("""() => { const E = window.GuiaAR, C = window.GuiaCalc;
          E.passos = [{texto: 'Siga em frente', seta: 'frente', metros: 20}, {texto: 'Vire à direita', seta: 'direita', metros: 10},
                      {texto: 'Chegou: teste', seta: 'chegada', metros: 0}];
          E.linha = [[0, 0], [0, 20], [10, 20]]; E.sFim = [20, 30, 30]; E.atual = 0; E.total = 30; E.modoInterno = false; E.gpsRuim = false;
          E.pos = C.lonlat([0, 14]); }""")
        e = _esperar(page, 'window.ArNav.estado()', lambda s: [40, 60, 40] in s['vibracoes'])
        assert 'Em 6 metros, vire à direita' in e['falas']
        # chegada: o QR da sala de destino marca a chegada e o guia comemora
        page.evaluate("window.GuiaAR.usarQr(window.GuiaAR.dados.qrs_destino[0])")
        e = _esperar(page, 'window.ArNav.estado()', lambda s: s['chegou'])
        assert e['guia']['festa'] and e['guiaVisivel'] and page.is_visible('#ar-nav-chegada')
        assert any(f.startswith('Você chegou: Sala 5') for f in e['falas'])
        page.keyboard.press('Escape')
        _esperar(page, 'window.ArNav.estado()', lambda s: not s['ativo'])
        _sem_problemas(page, base, problemas, pedidos)
        nav.close()


def test_contas_do_celular_iguais_as_do_python(servidor):
    """ar_nav_calc.js (no navegador) e holograma.py dão o mesmo rumo filtrado e as mesmas marcas da trilha."""
    sorteio = random.Random(77)
    medidas, t = [], 0
    for i in range(400):
        t += sorteio.choice([0, 5, 16, 33, 120])
        base = 350 if i < 150 else (80 if i < 260 else 200)
        medidas.append([round((base + sorteio.gauss(0, 15)) % 360, 3), sorteio.choice([None, -1, 5, 20, 45]), t])
    rotas = []
    for _ in range(12):
        pts, x, y = [[0.0, 0.0]], 0.0, 0.0
        for _ in range(sorteio.randint(2, 6)):
            x += sorteio.uniform(-25, 25)
            y += sorteio.uniform(-25, 25)
            pts.append([round(x, 2), round(y, 2)])
        rotas.append({'pts': pts, 'pos': [round(sorteio.uniform(-10, 10), 2), round(sorteio.uniform(-10, 10), 2)],
                      'rumo': round(sorteio.uniform(0, 360), 2)})
    f = holograma.FiltroRumo()
    python_rumos = [f.passo(z, prec, tt) for z, prec, tt in medidas]
    python_marcas = [holograma.marcos_a_frente([tuple(p) for p in r['pts']], tuple(r['pos']), r['rumo'], 2.0, 24.0) for r in rotas]
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        page = nav.new_page()
        page.goto(servidor + '/ar?para=sala:' + planta.SALAS['s5'])
        js = page.evaluate("""([medidas, rotas]) => {
          const N = window.ArNavCalc, f = new N.FiltroRumo();
          return {rumos: medidas.map(m => f.passo(m[0], m[1], m[2])), marcas: rotas.map(r => N.marcosAFrente(r.pts, r.pos, r.rumo, 2, 24))};
        }""", [medidas, rotas])
        nav.close()
    assert len(js['rumos']) == len(python_rumos)
    for a, b in zip(js['rumos'], python_rumos):
        assert abs(holograma.angulo_relativo(a, b)) < 1e-6
    for mj, mp in zip(js['marcas'], python_marcas):
        assert len(mj) == len(mp)
        for (dj, aj), (dp, ap) in zip(mj, mp):
            assert abs(dj - dp) < 2e-3 and abs(holograma.angulo_relativo(aj, ap)) < 2e-3
