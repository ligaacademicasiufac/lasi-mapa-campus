"""Pacote C (Acervo), ponta a ponta no Edge (Playwright) com o servidor de produção numa porta livre.

Grava uma história pelo navegador com o microfone falso do Chromium (--use-fake-device-for-media-stream), envia em
partes, registra o termo assinado, publica como coordenação e toca a gravação na página pública, sem erro de
JavaScript nem violação da CSP. Também abre a placa 3D e a conferência de patrimônio no celular. Pula sem o Edge.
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
EMAIL = 'demonstracao@example.org'
SENHA = 'frase de teste do acervo'
playwright = pytest.importorskip('playwright.sync_api')
PDF = b'%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n'


def _porta_livre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


def _parar(proc):
    if os.name == 'nt':                                   # o python do venv abre um processo filho: derruba a árvore
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    pasta = tmp_path_factory.mktemp('acervo-e2e') / 'data'
    pasta.mkdir()
    for nome in ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json', 'osm_extra.json', 'proppi_laboratorios.json'):
        if (MVP / 'data' / nome).is_file():
            shutil.copy(MVP / 'data' / nome, pasta / nome)
    porta = _porta_livre()
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'ADMIN_PASSWORD', 'TRUST_PROXY', 'COOKIE_SECURE')}
    env.update({'AMBIENTE': 'producao', 'SECRET_KEY': 'e2e-' + 'k' * 60, 'BASE_URL': 'https://mapa.teste.invalid', 'DATA_DIR': str(pasta),
                'HOST': '127.0.0.1', 'PORT': str(porta), 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off', 'WAITRESS_THREADS': '4',
                'PYTHONIOENCODING': 'utf-8'})
    senha = pasta.parent / 'senha.txt'
    senha.write_text(SENHA + '\n', encoding='utf-8')
    subprocess.run([sys.executable, '-B', 'gerenciar.py', 'usuario-criar', '--email', EMAIL, '--nome', 'Demonstração LASI', '--papel', 'admin',
                    '--senha-arquivo', str(senha)], cwd=MVP, env=env, check=True, capture_output=True)
    log = open(pasta.parent / 'servidor.log', 'wb')
    proc = subprocess.Popen([sys.executable, '-B', 'servir.py'], cwd=MVP, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = 'http://localhost:%d' % porta
    for _ in range(120):
        try:
            with urllib.request.urlopen(base + '/saude', timeout=2) as r:
                if r.status == 200:
                    break
        except OSError:
            if proc.poll() is not None:
                break
            time.sleep(0.25)
    if proc.poll() is not None:
        log.close()
        pytest.fail('o servidor não subiu: %s' % (pasta.parent / 'servidor.log').read_text(encoding='utf-8', errors='replace')[-2000:])
    yield base, pasta
    _parar(proc)
    log.close()


def _navegador(p):
    try:
        return p.chromium.launch(channel='msedge', headless=True,
                                 args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
    except Exception as erro:  # noqa: BLE001
        pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)


def _vigiar(page, problemas):
    page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' or 'Content Security Policy' in m.text else None)
    page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))


def test_gravar_publicar_e_ouvir_a_historia(servidor, tmp_path):
    base, pasta = servidor
    problemas = []
    termo = tmp_path / 'termo-assinado.pdf'
    termo.write_bytes(PDF)
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR')
        ctx.grant_permissions(['microphone'], origin=base)
        page = ctx.new_page()
        _vigiar(page, problemas)
        page.goto(base + '/entrar')
        page.fill('#email', EMAIL)
        page.fill('#senha', SENHA)
        page.get_by_role('button', name='Entrar').click()
        page.wait_for_url('**/equipe/')
        # nova história do Bloco A07
        page.goto(base + '/equipe/historias/nova')
        page.select_option('#lugar', 'local:A07')
        page.fill('#titulo', 'Primeiras aulas no Bloco A07')
        page.get_by_role('button', name='Criar rascunho').click()
        page.wait_for_selector('text=História criada como rascunho')
        editor = page.url
        page.fill('#resumo', 'Uma pessoa da equipe conta como foi a primeira aula no bloco.')
        page.check('input[name="narracao"][value="gravacao"]')
        page.get_by_role('button', name='Salvar texto').click()
        page.wait_for_selector('text=Texto salvo.')
        # gravar com o microfone falso e enviar em partes
        page.get_by_role('link', name='Gravar ou enviar').click()
        page.wait_for_selector('[data-gravar]')
        page.click('[data-gravar]')
        page.wait_for_selector('.gravador.gravando')
        page.wait_for_timeout(2500)
        page.click('[data-gravar]')
        page.wait_for_selector('[data-enviar-gravacao]', state='visible')
        page.click('[data-enviar-gravacao]')
        page.wait_for_url(editor)
        page.wait_for_selector('text=Gravação guardada.')
        assert 'gravada no navegador' in page.inner_text('#gravacao')
        # autorização: termo gerado, assinatura registrada com o termo digitalizado
        page.get_by_role('link', name='Nova autorização (gera o termo)').click()
        page.fill('#pessoa_nome', 'Demonstração LASI')
        page.get_by_role('button', name='Gerar o termo').click()
        page.wait_for_selector('text=Termo gerado')
        page.set_input_files('#arquivo-termo', str(termo))
        page.get_by_role('button', name='Salvar').click()
        page.wait_for_selector('text=Assinatura registrada')
        page.goto(editor)
        page.check('#gravacao input[name="autorizacoes"]')
        page.locator('#gravacao').get_by_role('button', name='Salvar autorização').click()
        page.wait_for_selector('text=Autorizações do arquivo salvas.')
        page.fill('#transcricao', 'Eu cheguei cedo, a sala ainda cheirava a tinta, e a primeira aula foi de cálculo.')
        page.get_by_role('button', name='Salvar texto').click()
        page.wait_for_selector('text=Texto salvo.')
        page.get_by_role('button', name='Enviar para revisão').click()
        page.wait_for_selector('text=História: em revisão.')
        page.get_by_role('button', name='Publicar').click()
        page.wait_for_selector('text=História: publicada.')
        publica = page.url.replace('/equipe/historias/', '/historia/')

        # público, sem login: toca a gravação
        anonimo = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        pub = anonimo.new_page()
        _vigiar(pub, problemas)
        pub.goto(publica)
        assert 'primeiras aulas no bloco a07' in pub.inner_text('h1').lower()
        assert 'Contada por Demonstração LASI' in pub.inner_text('main')
        pub.click('[data-tocador="audio"] [data-tocar]')
        tocou = 0.0
        for _ in range(40):                       # wait_for_function usaria eval, que a CSP do site bloqueia
            tocou = pub.evaluate("document.querySelector('[data-tocador=\"audio\"] audio').currentTime")
            if tocou > 0.3:
                break
            pub.wait_for_timeout(250)
        assert tocou > 0.3
        assert 'tocando' in pub.get_attribute('[data-tocador="audio"]', 'class')
        assert pub.evaluate('document.documentElement.scrollWidth') <= 400
        # a página do prédio mostra a faixa da história
        pub.goto(base + '/local/A07')
        assert pub.locator('.historia-faixa').count() == 1
        anonimo.close()
        nav.close()
    assert not problemas, problemas


def test_placa_3d_e_conferencia_no_celular(servidor):
    base, pasta = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        page = ctx.new_page()
        _vigiar(page, problemas)
        page.goto(base + '/entrar')
        page.fill('#email', EMAIL)
        page.fill('#senha', SENHA)
        page.get_by_role('button', name='Entrar').click()
        page.wait_for_url('**/equipe/')
        page.goto(base + '/equipe/qrcodes')
        page.locator('input[name="alvo"][value="sala:jersey-nazareno-sala-2"]').check()
        page.locator('form[action$="/qrcodes/gerar"] button[type="submit"]').first.click()
        page.goto(base + '/equipe/placas/Q0001')
        page.wait_for_selector('.placa-previa img')
        assert page.evaluate("document.querySelector('.placa-previa img').naturalWidth") > 0
        with page.expect_download() as baixado:
            page.get_by_role('link', name='Baixar placa.stl').click()
        caminho = baixado.value.path()
        assert Path(caminho).stat().st_size > 50000
        # conferência: marca um bem sem cadastro pelo número, sem recarregar
        page.goto(base + '/equipe/patrimonio/sala/jersey-nazareno-sala-2')
        page.get_by_role('button', name='Conferir esta sala').click()
        # espera o "load" da tela da conferência: com a máquina carregada (suíte inteira, 08/12/2026), o formulário
        # aparecia antes do patrimonio.js ligar o envio por fetch, o envio ia sem JavaScript e a descrição ficava fechada
        page.wait_for_url('**/equipe/patrimonio/conferencia/*', wait_until='load')
        page.wait_for_selector('[data-ler-form]')
        page.fill('#tombamento', '000777')
        page.locator('[data-ler-form] button[type="submit"]').click()
        page.wait_for_selector('#descricao-novo', state='visible')           # sem cadastro: o app pede o que é
        assert 'escreva o que é' in page.inner_text('[data-mensagem]')
        page.fill('#descricao-novo', 'Cadeira preta sem plaqueta')
        page.locator('[data-ler-form] button[type="submit"]').click()
        page.wait_for_selector('[data-lista-extras] .item-conferencia')
        assert '000777' in page.inner_text('[data-lista-extras]')
        assert page.evaluate('document.documentElement.scrollWidth') <= 400
        nav.close()
    # o 400 esperado é a resposta "escreva o que é" da primeira tentativa, sem descrição
    assert [x for x in problemas if 'status of 400' not in x] == [] and len(problemas) <= 1, problemas
