"""Rodada 6 (08/12/2026, agente Maquete, M3): o trajeto na maquete no navegador (Playwright com o Microsoft Edge).

Prepara um banco de demonstração numa pasta temporária (gerenciar.py demo-preparar) e sobe app.py nele (porta livre, ou
a de MAQUETE_E2E_PORTA). Confere em /maquete/A07?para=<Sala 4 do 1º andar>: o canvas desenha (pixels, com o tubo do
trajeto), os passos avançam por Próximo, Anterior e pelas setas, a câmera muda a cada passo, os rótulos de sala só do
andar à vista, "Sem escadas" refaz o trajeto pelo elevador, nada de erro no console nem de violação de CSP; a 390 px,
sem rolagem lateral e o marcador parado com movimento reduzido. O WebGL do Edge sem tela usa o SwiftShader. Pula se o
Playwright ou o Edge faltarem.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

MVP = Path(__file__).resolve().parent.parent
playwright = pytest.importorskip('playwright.sync_api')
ARGS = ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist']
CSP = "window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"
VISIVEIS = ("() => [...document.querySelectorAll('.mq-rotulo:not(.is-ponto):not(.is-escolhida)')].filter(e => !e.hidden)"
            ".map(e => e.dataset.andar)")


def _porta():
    fixa = os.environ.get('MAQUETE_E2E_PORTA')
    if fixa:
        return int(fixa)
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    pasta = tmp_path_factory.mktemp('maquete_e2e')
    porta = _porta()
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_', 'ORTOFOTO_', 'OCORRENCIAS_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'TRUST_PROXY', 'COOKIE_SECURE', 'DEMO_PUBLICA')}
    env.update({'AMBIENTE': 'demonstracao', 'SECRET_KEY': 'maquete-e2e-' + 'k' * 50, 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demo.db'),
                'HOST': '127.0.0.1', 'PORT': str(porta), 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off', 'PYTHONIOENCODING': 'utf-8',
                'PYTHONDONTWRITEBYTECODE': '1'})
    prep = subprocess.run([sys.executable, '-B', 'gerenciar.py', 'demo-preparar', '--novo'], cwd=MVP, env=env, capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    assert prep.returncode == 0, prep.stdout[-2000:] + prep.stderr[-2000:]
    log = open(pasta / 'servidor.log', 'wb')
    proc = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=MVP, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = 'http://127.0.0.1:%d' % porta
    for _ in range(120):
        try:
            with urllib.request.urlopen(base + '/saude', timeout=2):
                break
        except OSError:
            if proc.poll() is not None:
                break
            time.sleep(0.25)
    if proc.poll() is not None:
        log.close()
        pytest.fail('o servidor não subiu: %s' % (pasta / 'servidor.log').read_text(encoding='utf-8', errors='replace')[-2000:])
    yield base
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()


def _navegador(p):
    try:
        return p.chromium.launch(channel='msedge', headless=True, args=ARGS)
    except Exception as erro:  # noqa: BLE001
        pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)


def _esperar(page, js, limite=20.0, passo=0.2):
    """Espera uma expressão ficar verdadeira (wait_for_function usa eval, que a CSP bloqueia)."""
    fim = time.time() + limite
    while time.time() < fim:
        if page.evaluate(js):
            return True
        time.sleep(passo)
    return False


def _texto_passo(page):
    return page.locator('#mq-passo-n').inner_text().strip()


def test_trajeto_do_terreo_ao_1o_andar_na_maquete(servidor):
    base = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        try:
            ctx = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR')
            ctx.add_init_script(CSP)
            page = ctx.new_page()
            page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
            dados = page.request.get(base + '/api/maquete/A07.json').json()
            s4 = next(s for a in dados['andares'] if a['andar'] == 1 for s in a['salas'] if s['nome'] == 'Sala 4')
            url = base + '/maquete/A07?para=1:%s' % s4['id']
            page.goto(url)
            assert _esperar(page, "() => !!(window.maquete && window.maquete.rota)"), 'o trajeto não montou'
            total = page.evaluate('() => maquete.rota.total')
            assert total == page.locator('#mq-passos .mq-passo').count() and total >= 3
            assert _texto_passo(page) == '%d passos' % total and page.get_attribute('#mq-inteiro', 'aria-pressed') == 'true'
            page.wait_for_timeout(700)
            px = page.evaluate('() => maquete.pixels()')
            assert px['cheios'] > 300 and px['cores'] > 20, px
            assert px['rota'] > 40, 'o tubo do trajeto não aparece: %s' % px
            # trajeto inteiro: rótulos de sala só do andar de destino (o 1º), além da sala de destino em destaque
            assert set(page.evaluate(VISIVEIS)) <= {'1'}
            assert page.locator('.mq-rotulo.is-escolhida').count() == 1
            m0 = page.evaluate('() => maquete.rota.marcador()')
            page.wait_for_timeout(400)
            assert page.evaluate('() => maquete.rota.marcador()') != m0, 'o marcador devia andar'
            # passos: Próximo, setas e Anterior; a câmera enquadra cada passo
            cam = "() => [maquete.camera.alvo.x, maquete.camera.alvo.y, maquete.camera.alvo.z, maquete.camera.dist].map(v => v.toFixed(2)).join()"
            c_inteiro = page.evaluate(cam)
            page.click('#mq-proximo')
            assert _texto_passo(page) == 'Passo 1 de %d' % total
            page.wait_for_timeout(800)
            c1 = page.evaluate(cam)
            assert c1 != c_inteiro
            assert set(page.evaluate(VISIVEIS)) <= {'0'}, 'no passo 1 (térreo) só os rótulos do térreo'
            page.locator('#mq-passos .mq-passo').first.click()
            page.keyboard.press('ArrowRight')
            assert _texto_passo(page) == 'Passo 2 de %d' % total
            assert page.locator('#mq-passos .mq-passo').nth(1).get_attribute('aria-current') == 'step'
            page.wait_for_timeout(800)
            assert page.evaluate(cam) != c1
            subir = [i for i, t in enumerate(page.locator('#mq-passos .mq-passo').all_inner_texts()) if 'Suba a escada' in t]
            assert subir, 'falta o passo da escada'
            page.evaluate('(k) => maquete.rota.ir(k)', subir[0])
            assert _texto_passo(page) == 'Passo %d de %d' % (subir[0] + 1, total)
            page.click('#mq-anterior')
            assert _texto_passo(page) == 'Passo %d de %d' % (subir[0], total)
            page.click('#mq-inteiro')
            assert _texto_passo(page) == '%d passos' % total and page.get_attribute('#mq-inteiro', 'aria-pressed') == 'true'
            assert page.locator('#mq-anterior').is_disabled()
            # "Sem escadas" refaz o trajeto pelo elevador
            with page.expect_navigation():
                page.check('#mq-sem-escadas')
            assert 'sem_escadas=1' in page.url
            assert _esperar(page, "() => !!(window.maquete && window.maquete.rota)")
            assert page.evaluate('() => maquete.rota.meios') == ['elevador']
            assert 'Pegue o elevador' in page.locator('#mq-passos').inner_text()
            assert page.evaluate('() => window.__csp') == []
            ctx.close()

            # celular: 390 px sem rolagem lateral, passos pelo botão, marcador parado com movimento reduzido
            ctx = nav.new_context(viewport={'width': 390, 'height': 844}, locale='pt-BR', reduced_motion='reduce', has_touch=True)
            ctx.add_init_script(CSP)
            page = ctx.new_page()
            page.on('console', lambda m: problemas.append('console 390: %s' % m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: problemas.append('pageerror 390: %s' % e))
            page.goto(url)
            assert _esperar(page, "() => !!(window.maquete && window.maquete.rota)")
            assert page.evaluate('() => document.documentElement.scrollWidth <= window.innerWidth + 1')
            # a barra do passo fica por cima da maquete (o modelo muda à vista, sem rolar até a lista)
            assert page.locator('#mq-passo-barra').is_visible()
            page.click('#mq-passo-barra [data-passo-mudar="1"]')
            assert _texto_passo(page) == 'Passo 1 de %d' % total
            assert page.locator('#mq-passo-barra-t').inner_text().startswith('1 de %d: ' % total)
            m0 = page.evaluate('() => maquete.rota.marcador()')
            page.wait_for_timeout(400)
            assert page.evaluate('() => maquete.rota.marcador()') == m0, 'com movimento reduzido o marcador fica parado'
            assert page.evaluate('() => maquete.pixels().cheios') > 200
            assert page.evaluate('() => document.documentElement.scrollWidth <= window.innerWidth + 1')
            assert page.evaluate('() => window.__csp') == []
            ctx.close()
        finally:
            nav.close()
    assert problemas == []


def test_ir_mostra_a_maquete_nos_passos_de_dentro_e_a_planta_a_um_toque(servidor):
    """Sessão 4: no /ir, aparelho capaz vê a maquete com o trajeto nos passos de dentro (o passo da maquete acompanha o
    do /ir); "Planta 2D" troca num toque; com pouca memória fica a planta 2D e o three.js nem é baixado."""
    base = servidor
    url = base + '/ir/sala:jersey-nazareno-sala-5?de=entrada:0:e1'
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        try:
            for largura, altura in ((1366, 900), (390, 844)):
                ctx = nav.new_context(viewport={'width': largura, 'height': altura}, locale='pt-BR', is_mobile=largura < 500,
                                      has_touch=largura < 500)
                ctx.add_init_script(CSP)
                page = ctx.new_page()
                page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
                page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
                page.goto(url)
                assert _esperar(page, "() => !!(window.maquete && window.maquete.rota)"), 'a maquete do /ir não montou'
                assert page.is_visible('#ir-maquete') and page.is_visible('#tour-ir-modo')
                assert page.locator('.ir-vista[data-andar]:visible').count() == 0
                assert page.get_attribute('[data-ir-modo="maquete"]', 'aria-pressed') == 'true'
                page.wait_for_timeout(500)
                px = page.evaluate('() => maquete.pixels()')
                assert px['cheios'] > 200 and px['rota'] > 40, px
                assert page.evaluate('() => maquete.rota.passo()') == 0
                page.click('#ir-proximo')
                page.click('#ir-proximo')
                assert page.evaluate('() => maquete.rota.passo()') >= 1
                page.click('[data-ir-modo="planta"]')
                assert page.is_hidden('#ir-maquete') and page.locator('.ir-vista[data-andar]:visible').count() == 1
                assert page.get_attribute('[data-ir-modo="planta"]', 'aria-pressed') == 'true'
                page.click('[data-ir-modo="maquete"]')
                assert page.is_visible('#ir-maquete')
                assert page.evaluate('document.documentElement.scrollWidth') <= largura
                assert not page.evaluate('window.__csp'), page.evaluate('window.__csp')
                ctx.close()
            fraco = nav.new_context(viewport={'width': 390, 'height': 844}, locale='pt-BR')
            fraco.add_init_script("Object.defineProperty(Navigator.prototype, 'deviceMemory', { get: () => 1 });")
            page = fraco.new_page()
            pedidos = []
            page.on('request', lambda r: pedidos.append(r.url))
            page.goto(url)
            page.wait_for_timeout(600)
            assert page.is_hidden('#ir-maquete') and page.is_hidden('#tour-ir-modo')
            assert page.locator('.ir-vista[data-andar]:visible').count() == 1
            assert not [u for u in pedidos if 'three' in u or u.endswith('/maquete.js')], 'aparelho fraco não baixa a maquete'
        finally:
            nav.close()
    assert not problemas, problemas

def test_teclado_lista_de_salas_cartao_e_passos_pelas_setas(servidor):
    """Sessão 4 (M5): Tab anda pela lista de salas, Enter abre o cartão (o foco vai para ele), Esc fecha e devolve o
    foco à sala; no trajeto, as setas na lista de passos trocam o passo. A 320 px, sem rolagem para o lado."""
    base = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        try:
            ctx = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR')
            ctx.add_init_script(CSP)
            page = ctx.new_page()
            page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
            page.goto(base + '/maquete/A07')
            assert _esperar(page, "() => !!window.maquete"), 'a maquete não montou'
            page.focus('.mq-sala >> nth=0')
            page.keyboard.press('Tab')
            segunda = page.evaluate("() => document.activeElement.classList.contains('mq-sala') && document.activeElement.dataset.sala")
            assert segunda, 'Tab devia ir para a sala seguinte da lista'
            page.keyboard.press('Enter')
            assert page.is_visible('#mq-cartao')
            assert page.evaluate("() => document.activeElement.id") == 'mq-cartao'
            nome = page.inner_text('#mq-cartao-t').strip()
            assert nome and nome in page.inner_text('.mq-sala[data-sala="%s"]' % segunda)
            page.keyboard.press('Escape')
            assert page.is_hidden('#mq-cartao')
            assert page.evaluate("() => document.activeElement.dataset.sala") == segunda
            page.goto(base + '/maquete/A07?para=sala:jersey-nazareno-sala-5')
            assert _esperar(page, "() => !!(window.maquete && window.maquete.rota)"), 'o trajeto não montou'
            page.focus('#mq-passos')
            page.keyboard.press('ArrowDown')
            assert _texto_passo(page).startswith('Passo 1 de ')
            page.keyboard.press('ArrowRight')
            assert _texto_passo(page).startswith('Passo 2 de ')
            page.keyboard.press('ArrowLeft')
            assert _texto_passo(page).startswith('Passo 1 de ')
            assert not page.evaluate('() => window.__csp')
            ctx.close()
            estreito = nav.new_context(viewport={'width': 320, 'height': 640}, locale='pt-BR', is_mobile=True, has_touch=True)
            tel = estreito.new_page()
            for url in ('/maquete/A07', '/maquete/A07?para=sala:jersey-nazareno-sala-5', '/ir/sala:jersey-nazareno-sala-5?de=entrada:0:e1'):
                tel.goto(base + url)
                tel.wait_for_timeout(400)
                assert tel.evaluate('document.documentElement.scrollWidth') <= 321, url
        finally:
            nav.close()
    assert not problemas, problemas