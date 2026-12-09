"""Pacote A (Mapa): a vista 3D no navegador (Playwright com o Microsoft Edge), com o servidor de produção.

Sobe `python servir.py` com AMBIENTE=producao numa cópia dos dados (com os extratos da vista) e confere que:
a vista abre sem nenhum pedido para fora do site (sem tiles, sem fontes, sem CDN), sem erro de JavaScript e sem violação
da CSP; os rótulos dos prédios são botões que o teclado alcança; o painel do prédio abre e o foco vai para ele; o modo
"Vista aérea" e o "Maquete 3D" trocam; a lista em texto e a página do bloco cabem no celular.
O WebGL do Edge sem tela usa o SwiftShader (--enable-unsafe-swiftshader). Pula se o Playwright ou o Edge faltarem.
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
DADOS = ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json', 'osm_extra.json', 'proppi_laboratorios.json')


def _porta_livre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    pasta = tmp_path_factory.mktemp('vista_e2e') / 'data'
    pasta.mkdir()
    for nome in DADOS:
        shutil.copy(MVP / 'data' / nome, pasta / nome)
    porta = _porta_livre()
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_', 'ORTOFOTO_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'TRUST_PROXY', 'COOKIE_SECURE')}
    env.update({'AMBIENTE': 'producao', 'SECRET_KEY': 'vista-e2e-' + 'k' * 50, 'BASE_URL': 'https://mapa.teste.invalid', 'DATA_DIR': str(pasta),
                'HOST': '127.0.0.1', 'PORT': str(porta), 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off', 'WAITRESS_THREADS': '4',
                'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'})
    log = open(pasta.parent / 'servidor.log', 'wb')
    proc = subprocess.Popen([sys.executable, '-B', 'servir.py'], cwd=MVP, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = 'http://127.0.0.1:%d' % porta
    for _ in range(80):
        try:
            with urllib.request.urlopen(base + '/saude', timeout=2) as r:
                if r.status in (200, 503):
                    break
        except OSError:
            if proc.poll() is not None:
                break
            time.sleep(0.25)
    if proc.poll() is not None:
        log.close()
        pytest.fail('o servidor de produção não subiu: %s' % (pasta.parent / 'servidor.log').read_text(encoding='utf-8', errors='replace')[-2000:])
    yield base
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


CSP = "window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"


def test_vista_3d_sem_pedidos_para_fora_e_com_teclado(servidor):
    base = servidor
    problemas, fora = [], []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR')
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))
        page.on('request', lambda r: fora.append(r.url) if not r.url.startswith((base, 'data:', 'blob:')) else None)
        page.goto(base + '/vista')
        try:
            page.wait_for_selector('.vista-rotulo', timeout=30000)
        except Exception:  # noqa: BLE001
            assert page.is_visible('[data-vista-sem-webgl]'), 'nem o mapa nem o aviso sem WebGL apareceram'
            nav.close()
            pytest.skip('este Edge não tem WebGL (o aviso com o link para a lista apareceu)')
        assert page.locator('.maplibregl-canvas').count() == 1
        # rótulo do bloco é um botão: teclado chega nele e o Enter abre o painel, com o foco no título
        rotulo = page.locator('button.vista-rotulo', has_text='A06').first
        rotulo.focus()
        page.keyboard.press('Enter')
        page.wait_for_selector('[data-painel-titulo]', timeout=15000)
        assert 'Bloco A06' in page.inner_text('[data-painel-titulo]')
        assert page.evaluate('document.activeElement.hasAttribute("data-painel-titulo")')
        assert 'predio=A06' in page.url
        # modos
        page.click('[data-modo="aerea"]')
        page.wait_for_selector('[data-modo="aerea"][aria-pressed="true"]')    # (wait_for_function usa eval, que a CSP bloqueia)
        page.click('[data-modo="3d"]')
        # categoria desligada some da legenda e do mapa
        page.click('[data-categoria="outros"]')
        assert page.get_attribute('[data-categoria="outros"]', 'aria-pressed') == 'false'
        # fechar o painel volta ao começo
        page.click('[data-painel-fechar]')
        assert page.is_visible('.vista-dica')
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not fora, 'pedidos para fora do site: %s' % fora[:5]
    assert not csp, 'violações da CSP: %s' % csp
    assert not problemas, problemas


def test_texto_alternativo_e_celular(servidor):
    base = servidor
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        page = ctx.new_page()
        for url in ('/vista', '/vista/lista', '/local/A07', '/estacionamentos', '/pesquisa', '/campus'):
            page.goto(base + url)
            assert page.evaluate('document.documentElement.scrollWidth') <= 400, url      # nada vaza para os lados
        page.goto(base + '/vista/lista')
        assert 'Bloco A06 - Sistemas da Informação' in page.inner_text('main')
        page.goto(base + '/local/A07')
        assert page.locator('.sala-cartao').count() == 4
        nav.close()
