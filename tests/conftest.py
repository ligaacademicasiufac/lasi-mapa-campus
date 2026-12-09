"""Fixtures: app com cópia dos extratos de data/ numa pasta temporária e banco vazio (nada toca em data/)."""
import hashlib
import shutil
from pathlib import Path

import pytest

import seguranca
from app import create_app

PASTA = Path(__file__).resolve().parent.parent
DADOS = PASTA / 'data'
LOCAL = {'REMOTE_ADDR': '127.0.0.1'}
FORA = {'REMOTE_ADDR': '192.0.2.10'}
CSRF = {'csrf_token': 'token-teste'}
VARIAVEIS = ('ADMIN_PASSWORD', 'BASE_URL', 'SECRET_KEY', 'TILE_URL', 'TILE_DIR', 'TRUST_PROXY', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT',
             'AMBIENTE', 'COOKIE_SECURE', 'EMAIL_MODO', 'EMAIL_DIR', 'EMAIL_EQUIPE', 'SMTP_HOST', 'SMTP_PORT', 'SMTP_USER',
             'SMTP_PASSWORD', 'SMTP_FROM', 'SMTP_SEGURANCA', 'BACKUP_DIR', 'BACKUP_MANTER_DIAS', 'LOG_DIR', 'LOG_NIVEL',
             'WAITRESS_THREADS', 'SENSOR_OFFLINE_MIN', 'DEMO_PUBLICA')


@pytest.fixture(scope='session', autouse=True)
def banco_do_pacote_intocado():
    """O banco que vai com o projeto (data/mapa.db) é o mesmo antes e depois de todos os testes (modo demonstração
    incluído: a cópia é aberta só para leitura)."""
    arquivo = DADOS / 'mapa.db'
    antes = hashlib.sha256(arquivo.read_bytes()).hexdigest() if arquivo.is_file() else None
    yield
    depois = hashlib.sha256(arquivo.read_bytes()).hexdigest() if arquivo.is_file() else None
    assert depois == antes, 'data/mapa.db mudou durante os testes'


@pytest.fixture
def pasta_dados(tmp_path):
    destino = tmp_path / 'data'
    destino.mkdir()
    for nome in ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json'):
        if (DADOS / nome).is_file():
            shutil.copy(DADOS / nome, destino / nome)
    return destino


@pytest.fixture
def limpar_ambiente(monkeypatch):
    for var in VARIAVEIS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr('config.carregar_env', lambda caminho=None: None)
    for limite in seguranca.LIMITES:
        limite.zerar()


@pytest.fixture
def fabrica(pasta_dados, limpar_ambiente):
    """Cria apps com configuração extra (ex.: AMBIENTE=producao) sobre a mesma pasta temporária."""
    def criar(**extra):
        cfg = {'DATA_DIR': str(pasta_dados), 'DB_PATH': str(pasta_dados / 'teste.db'), 'TESTING': True, 'SECRET_KEY': 'chave-de-teste',
               'EMAIL_MODO': 'arquivo'}
        cfg.update(extra)
        return create_app(cfg)
    return criar


@pytest.fixture
def app(fabrica):
    yield fabrica()


@pytest.fixture
def cliente(app):
    c = app.test_client()
    c.environ_base.update(LOCAL)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


@pytest.fixture
def base(app):
    return app.extensions['repositorio'].atual()


def criar_conta(app, email='pessoa@ufac.br', papel='equipe', senha='senha-bem-comprida-1', nome='Conta de teste'):
    with app.app_context():
        import contas
        return contas.criar(nome, email, papel, senha=senha)


def entrar(app, email='pessoa@ufac.br', senha='senha-bem-comprida-1', environ=None):
    """Cliente com sessão iniciada pela tela /entrar."""
    c = app.test_client()
    c.environ_base.update(environ or FORA)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    r = c.post('/entrar', data=dict(CSRF, email=email, senha=senha))
    assert r.status_code == 302, r.get_data(as_text=True)[:500]
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c
