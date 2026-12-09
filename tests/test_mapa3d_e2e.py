"""Mapa 3D e ocorrências no navegador (Playwright com o Microsoft Edge), no modo demonstração.

Prepara um banco de demonstração numa pasta temporária (gerenciar.py demo-preparar) e sobe app.py nele. Confere:
o canvas desenha (andares na cena), a pilha de andares muda a cena (o andar de cima some, as salas aparecem), separar
os andares, as camadas ligam e desligam, pergaminho e vista aérea, a imagem da maquete (PNG) sai, nada vai para fora do
site e não há violação de CSP; no celular (390 x 844), o reporte em 3 toques com foto e localização chega à tela de
recebida sem rolagem lateral, e nada abaixo de /ocorrencias/ (foto, formulário, recebida, as da pessoa) entra no cache
do PWA. O WebGL do Edge sem tela usa o SwiftShader. Pula se o Playwright ou o Edge faltarem.
"""
import os
import shutil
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
A07 = {'latitude': -9.95468, 'longitude': -67.86435, 'accuracy': 12}


def _porta_livre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    pasta = tmp_path_factory.mktemp('mapa3d_e2e')
    porta = _porta_livre()
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_', 'ORTOFOTO_', 'OCORRENCIAS_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'TRUST_PROXY', 'COOKIE_SECURE', 'DEMO_PUBLICA')}
    env.update({'AMBIENTE': 'demonstracao', 'SECRET_KEY': 'mapa3d-e2e-' + 'k' * 50, 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demo.db'),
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


def _esperar(page, js, limite=20.0, passo=0.25):
    """Espera uma expressão ficar verdadeira (wait_for_function usa eval, que a CSP bloqueia)."""
    fim = time.time() + limite
    while time.time() < fim:
        if page.evaluate(js):
            return True
        time.sleep(passo)
    return False


def test_mapa_3d_andares_salas_camadas_e_maquete(servidor):
    base = servidor
    problemas, fora = [], []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR', accept_downloads=True)
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
        page.on('request', lambda r: fora.append(r.url) if not r.url.startswith((base, 'data:', 'blob:')) else None)
        page.goto(base + '/vista')
        try:
            page.wait_for_selector('[data-m3-pronto="1"]', timeout=60000)
        except Exception:  # noqa: BLE001
            assert page.is_visible('[data-vista-sem-webgl]'), 'nem o mapa 3D nem o aviso sem WebGL apareceram'
            nav.close()
            pytest.skip('este Edge não tem WebGL')
        # o canvas desenha: andares na cena e uma imagem com conteúdo
        assert _esperar(page, "window.LasiMapa3D && window.LasiMapa3D.contar('m3-andares') > 30"), 'andares não apareceram na cena'
        assert len(page.locator('.maplibregl-canvas').screenshot()) > 20000
        assert page.evaluate("window.LasiMapa3D.visivel('m3-andares') && !window.LasiMapa3D.visivel('predios-3d')")
        # rodada 6 (desempenho): na vista do campus, no máximo uns 60 marcadores HTML, nenhum nome de sala e nenhum
        # banheiro (zoom de campus); "Separar andares" sem prédio escolhido só afasta as lajes
        marcas = "document.querySelectorAll('.maplibregl-marker').length"
        assert page.evaluate(marcas) <= 60 and page.locator('.m3-sala').count() == 0 and page.locator('.m3-banheiro').count() == 0
        page.click('[data-m3-separar]')
        assert _esperar(page, "window.LasiMapa3D.estado().separar && window.LasiMapa3D.estado().gap > 8.9", limite=8)
        assert page.locator('.m3-sala').count() == 0 and page.evaluate("window.LasiMapa3D.contar('m3-salas')") == 0
        assert page.evaluate(marcas) <= 60 and page.evaluate("window.LasiMapa3D.estado().salasCarregadas.length") == 0
        page.click('[data-m3-separar]')
        assert _esperar(page, "!window.LasiMapa3D.estado().separar && window.LasiMapa3D.estado().gap === 0", limite=8)
        # escolhe o A07 (2 andares, plantas publicadas na demonstração)
        rotulo = page.locator('button.vista-rotulo', has_text='A07').first
        rotulo.focus()
        page.keyboard.press('Enter')
        page.wait_for_selector('[data-m3-andar-botao="1"]', timeout=15000)
        assert _esperar(page, "window.LasiMapa3D.contar('m3-andares', 'A07', 1) > 0"), 'o 1º andar do A07 não está na cena'
        # pilha de andares: "Térreo" tira o 1º andar da cena e mostra as salas do térreo
        page.click('[data-m3-andar-botao="0"]')
        assert _esperar(page, "window.LasiMapa3D.contar('m3-andares', 'A07', 1) === 0"), 'o andar de cima não saiu da cena'
        assert _esperar(page, "window.LasiMapa3D.contar('m3-salas', 'A07', 0) > 0"), 'as salas do térreo não apareceram'
        assert page.locator('.m3-sala').count() >= 2
        assert page.get_attribute('[data-m3-andar-botao="0"]', 'aria-pressed') == 'true'
        # 1º andar: as salas mudam de andar
        page.click('[data-m3-andar-botao="1"]')
        assert _esperar(page, "window.LasiMapa3D.contar('m3-salas', 'A07', 1) > 0 && window.LasiMapa3D.contar('m3-salas', 'A07', 0) === 0")
        # separar os andares: os dois andares voltam, afastados
        page.click('[data-m3-separar]')
        assert _esperar(page, "window.LasiMapa3D.estado().separar && window.LasiMapa3D.estado().gap > 8.9", limite=8)
        assert _esperar(page, "window.LasiMapa3D.contar('m3-andares', 'A07', 1) > 0 && window.LasiMapa3D.contar('m3-andares', 'A07', 0) > 0")
        # só as salas do A07 foram pedidas ao servidor, e os marcadores continuam no limite
        assert page.evaluate("window.LasiMapa3D.estado().salasCarregadas") == ['A07']
        assert page.evaluate(marcas) <= 60 and page.evaluate("window.LasiMapa3D.estado().marcas") <= 30
        # camadas: banheiros desligam e ligam
        antes = page.locator('.m3-banheiro').count()
        assert antes > 0
        page.click('[data-m3-camada="banheiros"]')
        assert page.locator('.m3-banheiro').count() == 0 and page.get_attribute('[data-m3-camada="banheiros"]', 'aria-pressed') == 'false'
        page.click('[data-m3-camada="banheiros"]')
        assert page.locator('.m3-banheiro').count() == antes
        # vista aérea (foto do satélite, local) e pergaminho; o crédito do INPE (CC BY 4.0) aparece no canto só com ela ligada
        credito = "[...document.querySelectorAll('.maplibregl-ctrl-attrib-inner')].map(e => e.textContent).join(' ')"
        assert 'INPE' not in page.evaluate(credito)
        # rodada 5 (D5): a troca "Mapa | Satélite | Pergaminho" fica à vista (antes, dentro das 13 camadas)
        page.click('[data-m3-fundo-op="satelite"]')
        assert page.evaluate("window.LasiMapa3D.visivel('m3-aerea')")
        assert page.get_attribute('[data-m3-fundo-op="satelite"]', 'aria-pressed') == 'true'
        assert _esperar(page, "(%s).includes('CBERS-4A/WPM de 06/07/2025 © INPE (CC BY 4.0)')" % credito, limite=8)
        page.click('[data-m3-fundo-op="pergaminho"]')
        assert 'm3-pergaminho' in page.get_attribute('[data-mapa3d]', 'class')
        assert not page.evaluate("window.LasiMapa3D.visivel('m3-aerea')")
        assert page.get_attribute('[data-m3-fundo-op="pergaminho"]', 'aria-pressed') == 'true'
        assert page.get_attribute('[data-m3-fundo-op="satelite"]', 'aria-pressed') == 'false'
        # o modo plano (2D) desenha a planta do andar no chão
        page.click('[data-modo="aerea"]')
        assert _esperar(page, "window.LasiMapa3D.visivel('m3-salas-plano') && !window.LasiMapa3D.visivel('m3-andares')")
        page.click('[data-modo="3d"]')
        # imagem da maquete em PNG
        with page.expect_download(timeout=60000) as d:
            page.click('[data-m3-exportar]')
        arquivo = d.value.path()
        dados = Path(arquivo).read_bytes()
        assert dados[:8] == b'\x89PNG\r\n\x1a\n' and len(dados) > 50000
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not fora, 'pedidos para fora do site: %s' % fora[:5]
    assert not csp, 'violações da CSP: %s' % csp
    assert not problemas, problemas


def _png():
    sys.path.insert(0, str(MVP))
    import demonstracao
    return demonstracao.png_demonstracao(320, 200)


GUARDADOS = ("() => caches.keys().then(ns => Promise.all(ns.map(n => caches.open(n).then(c => c.keys()))))"
             ".then(ls => [].concat(...ls).map(p => new URL(p.url).pathname))")


def _sem_ocorrencias_no_cache_do_celular(page, base, protocolo):
    """Com o service worker do PWA no comando da página: a foto enviada, o formulário, a tela da ocorrência e "Minhas
    ocorrências" passam por ele e não entram no cache; a página pública /ocorrencias entra (prova de que ele guarda)."""
    controlada = '!!navigator.serviceWorker.controller'
    if not _esperar(page, controlada, limite=10):
        page.reload()
        assert _esperar(page, controlada, limite=20), 'o service worker do PWA não assumiu a página'
    page.goto(base + '/ocorrencias/' + protocolo)
    foto = page.get_attribute('.oc-galeria img', 'src')
    assert foto and foto.startswith('/ocorrencias/foto/')
    assert page.evaluate("(us) => Promise.all(us.map(u => fetch(u).then(r => r.status)))",
                         [foto, '/ocorrencias/nova', '/ocorrencias/minhas', '/ocorrencias/recebida/' + protocolo]) == [200] * 4
    page.goto(base + '/ocorrencias')
    caminhos = []
    for _ in range(60):
        caminhos = page.evaluate(GUARDADOS)
        if '/ocorrencias' in caminhos:
            break
        time.sleep(0.25)
    assert '/ocorrencias' in caminhos, 'a página pública não entrou no cache do PWA: %s' % caminhos
    assert [c for c in caminhos if c.startswith('/ocorrencias/')] == [], caminhos


def test_reporte_em_tres_toques_no_celular(servidor):
    base = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR',
                              geolocation=A07, permissions=['geolocation'])
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
        page.goto(base + '/ocorrencias')
        assert page.evaluate('document.documentElement.scrollWidth') <= 390
        page.goto(base + '/ocorrencias/nova')
        page.click('text=Entrar como Estudante (demonstração)')
        page.wait_for_selector('[data-oc-progresso]:not([hidden])')
        assert 'Etapa 1 de 3' in page.inner_text('[data-oc-progresso]')
        assert page.evaluate('document.documentElement.scrollWidth') <= 390
        # toque 1: a categoria avança sozinha
        page.click('label.oc-categoria:has(input[value="goteira"])')
        assert _esperar(page, "!document.querySelector('[data-oc-passo=\"2\"]').hidden")
        # toque 2: localização do celular
        page.click('[data-oc-gps]')
        assert _esperar(page, "!document.querySelector('[data-oc-passo=\"3\"]').hidden")
        assert page.input_value('[data-oc-origem]') == 'gps'
        # toque 3: foto (comprimida no navegador) e enviar
        page.set_input_files('[data-oc-fotos]', files=[{'name': 'foto.png', 'mimeType': 'image/png', 'buffer': _png()}])
        page.wait_for_selector('.oc-previas img')
        assert 'sem localização' in page.inner_text('.oc-previas')
        assert page.evaluate('document.documentElement.scrollWidth') <= 390
        page.fill('#descricao', 'Goteira em cima da porta')
        page.click('[data-oc-enviar]')
        page.wait_for_url('**/ocorrencias/recebida/OC-*', timeout=30000)
        assert 'Protocolo OC-' in page.text_content('h1')
        assert page.evaluate('document.documentElement.scrollWidth') <= 390
        _sem_ocorrencias_no_cache_do_celular(page, base, page.url.rsplit('/', 1)[1])
        # o mapa 3D cabe no celular, com os controles à vista
        page.goto(base + '/vista')
        page.wait_for_selector('[data-m3-pronto="1"]', timeout=60000)
        assert page.evaluate('document.documentElement.scrollWidth') <= 390
        assert page.is_visible('[data-m3-reportar]')
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not csp, 'violações da CSP: %s' % csp
    assert not problemas, problemas
