"""Ponta a ponta no navegador (Playwright com o Microsoft Edge instalado), com o servidor de produção.

Sobe `python servir.py` com AMBIENTE=producao, SECRET_KEY e BASE_URL definidos, numa cópia temporária dos dados, com uma
conta criada por `python gerenciar.py usuario-criar`, numa porta livre. Percorre os fluxos públicos (busca, página da sala,
informar erro, rota, salas agora) e os da equipe (login, levantamento em campo, avisos, ocupação), confere que não houve
erro de JavaScript nem violação da CSP, roda as rotinas emails e backup e consulta /saude.
Pula se o Playwright ou o Edge não estiverem disponíveis.
"""
import json
import os
import re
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
SENHA = 'frase de teste do e2e'
playwright = pytest.importorskip('playwright.sync_api')


def _porta_livre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


def _ambiente(pasta, porta):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'ADMIN_PASSWORD', 'TRUST_PROXY', 'COOKIE_SECURE')}
    env.update({'AMBIENTE': 'producao', 'SECRET_KEY': 'e2e-' + 'k' * 60, 'BASE_URL': 'https://mapa.teste.invalid', 'DATA_DIR': str(pasta),
                'HOST': '127.0.0.1', 'PORT': str(porta), 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off', 'WAITRESS_THREADS': '4',
                'PYTHONIOENCODING': 'utf-8'})
    return env


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    pasta = tmp_path_factory.mktemp('e2e') / 'data'
    pasta.mkdir()
    for nome in ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json'):
        shutil.copy(MVP / 'data' / nome, pasta / nome)
    porta = _porta_livre()
    env = _ambiente(pasta, porta)
    senha = pasta.parent / 'senha.txt'
    senha.write_text(SENHA + '\n', encoding='utf-8')
    subprocess.run([sys.executable, '-B', 'gerenciar.py', 'usuario-criar', '--email', EMAIL, '--nome', 'Demonstração LASI', '--papel', 'admin',
                    '--senha-arquivo', str(senha)], cwd=MVP, env=env, check=True, capture_output=True)
    log = open(pasta.parent / 'servidor.log', 'wb')
    proc = subprocess.Popen([sys.executable, '-B', 'servir.py'], cwd=MVP, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = 'http://localhost:%d' % porta
    for _ in range(80):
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
        pytest.fail('o servidor de produção não subiu: %s' % (pasta.parent / 'servidor.log').read_text(encoding='utf-8', errors='replace')[-2000:])
    yield base, pasta, env
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()


def _navegador(p):
    try:
        return p.chromium.launch(channel='msedge', headless=True)
    except Exception as erro:  # noqa: BLE001
        pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)


def test_fluxos_publicos_e_da_equipe_em_producao(servidor):
    base, pasta, env = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR')
        page = ctx.new_page()
        page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))

        # público: busca enquanto digita e página da sala (a que o QR code da porta abre)
        page.goto(base + '/')
        page.wait_for_selector('.leaflet-container')
        page.fill('#q', 'jersey sala 2')
        page.locator('#resultados a[data-tipo="sala"]').first.click()
        page.wait_for_url('**/sala/jersey-nazareno-sala-2')
        assert 'sala 2' in page.inner_text('h1').lower()
        # informar erro, com e-mail para a resposta (o formulário fica recolhido até a pessoa abrir)
        page.click('#informar-erro > summary')
        page.select_option('#aviso-tipo', 'capacidade')
        page.fill('#aviso-desc', 'A sala tem 40 cadeiras, não 30.')
        page.fill('#aviso-contato', EMAIL)
        page.get_by_role('button', name='Enviar aviso').click()
        page.wait_for_selector('text=recebido')
        protocolo = re.search(r'E-\d{4}-\d{4}', page.inner_text('.flashes')).group(0)
        # rota acessível e salas agora
        page.goto(base + '/rota?de=local:A06&para=sala:jersey-nazareno-sala-2&sem_escadas=1')
        assert 'passo a passo' in page.inner_text('main').lower()
        page.goto(base + '/agora')
        assert 'salas agora' in page.inner_text('h1').lower()

        # equipe: login obrigatório em produção
        page.goto(base + '/equipe/')
        page.wait_for_url('**/entrar**')
        page.fill('#email', EMAIL)
        page.fill('#senha', SENHA)
        page.get_by_role('button', name='Entrar').click()
        page.wait_for_url('**/equipe/')
        assert 'painel' in page.inner_text('h1').lower()
        # levantamento em campo: confirma o prédio do bloco e confere a sala
        page.goto(base + '/equipe/levantamento/bloco/nurca:jersey-nazareno')
        page.get_by_role('button', name='Sim, conferi: é este prédio').click()
        page.wait_for_selector('text=conferido em campo')
        page.goto(base + '/equipe/levantamento/sala/jersey-nazareno-sala-2')
        page.fill('#codigo', 'A07-02')
        page.fill('#capacidade', '40')
        page.locator('label.check-chip', has_text='Projetor').click()
        for item in ('Acesso sem degrau', 'Porta com vão livre', 'Banheiro acessível', 'Piso tátil'):
            page.locator('fieldset.campo-pergunta', has_text=item).get_by_text('Sim', exact=True).click()
        page.fill('#setor_responsavel', 'Coordenação de Matemática')
        page.fill('#horario_funcionamento', 'seg a sex, 7h30 às 22h30')
        page.get_by_role('button', name='Salvar', exact=True).click()
        page.wait_for_selector('text=Sala 2 conferida')
        # avisos: resolve e responde por e-mail
        page.goto(base + '/equipe/avisos')
        aviso = page.locator('article.aviso', has_text=protocolo)
        aviso.locator('select[name="status"]').select_option('resolvido')
        aviso.locator('input[name="nota_equipe"]').fill('Contamos 40 lugares no local.')
        aviso.get_by_role('button', name='Salvar').click()
        page.wait_for_selector('text=%s: Resolvido' % protocolo)
        # painel de ocupação planejada e indicadores
        page.goto(base + '/equipe/ocupacao')
        assert 'mapa de calor' in page.inner_text('main').lower()
        page.goto(base + '/equipe/indicadores')
        assert 'k10' in page.inner_text('main').lower()
        page.get_by_role('button', name='Sair').click()
        page.wait_for_url(base + '/')
        # a página pública mostra o que a equipe conferiu
        page.goto(base + '/sala/jersey-nazareno-sala-2')
        assert '40 lugares' in page.inner_text('main').lower() and 'projetor' in page.inner_text('main').lower()
        nav.close()
    assert not problemas, problemas

    # rotinas: e-mails (confirmação e resposta do aviso) e backup
    for rotina in ('emails', 'backup'):
        r = subprocess.run([sys.executable, '-B', 'tarefas.py', rotina], cwd=MVP, env=env, capture_output=True, text=True, encoding='utf-8')
        assert r.returncode == 0, r.stdout + r.stderr
    eml = sorted((pasta / 'outbox').glob('*.eml'))
    assert len(eml) == 2 and all(EMAIL in e.read_text(encoding='utf-8', errors='replace') for e in eml)
    r = subprocess.run([sys.executable, '-B', 'tarefas.py', 'verificar'], cwd=MVP, env=env, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0 and 'ERRO' not in r.stdout, r.stdout
    with urllib.request.urlopen(base + '/saude', timeout=5) as resp:
        saude = json.loads(resp.read().decode('utf-8'))
    assert saude['status'] == 'ok' and saude['ambiente'] == 'producao' and saude['emails_pendentes'] == 0


def test_celular_levantamento_e_mapa(servidor):
    base, pasta, env = servidor
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        page = ctx.new_page()
        page.goto(base + '/')
        page.wait_for_selector('.leaflet-container')
        largura = page.evaluate('document.documentElement.scrollWidth')
        assert largura <= 400                                   # nada vaza para os lados no celular
        page.goto(base + '/agora/piloto')
        assert 'aguardando sensor' in page.inner_text('main').lower()
        nav.close()
