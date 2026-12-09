"""Modo demonstração (AMBIENTE=demonstracao): troca de usuário, personas, dados de teste e barreiras.

O banco da demonstração é montado uma vez por módulo numa pasta temporária, como o `gerenciar.py demo-preparar` faz:
cópia só para leitura do banco do pacote (data/mapa.db), migrações, personas e dados de teste.
"""
import hashlib
import re
import sqlite3
from pathlib import Path

import pytest

import config
import demonstracao
from app import create_app
from conftest import CSRF, LOCAL, VARIAVEIS

PACOTE = Path(__file__).resolve().parent.parent / 'data' / 'mapa.db'
PAPEIS = [p['papel'] for p in demonstracao.PERSONAS] + ['visitante']


def _cfg(pasta, **extra):
    cfg = {'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
           'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
           'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'SECRET_KEY': 'chave-de-teste-da-demonstracao',
           'TILE_URL': '', 'HOST': '127.0.0.1'}
    cfg.update(extra)
    return config.completa(cfg)


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS + ('DEMO_PUBLICA',):
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('demonstracao')
        cfg = _cfg(pasta)
        criados = demonstracao.montar(cfg, avisar=lambda *_: None)
        app = create_app(cfg)
        yield {'cfg': cfg, 'app': app, 'criados': criados, 'pasta': pasta}


def _cliente(app):
    c = app.test_client()
    c.environ_base.update(LOCAL)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


def _trocar(c, papel):
    r = c.post('/demonstracao/trocar', data=dict(CSRF, persona=papel))
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'          # a troca gera um token novo; o teste volta ao conhecido
    return r


def _contagens(caminho):
    con = sqlite3.connect(Path(caminho).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        tabelas = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
        return {t: con.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0] for t in tabelas}
    finally:
        con.close()


# ------------------------------------------------------------------ fora do modo demonstração
@pytest.mark.parametrize('ambiente', ['desenvolvimento', 'producao'])
def test_sem_troca_de_usuario_fora_da_demonstracao(fabrica, ambiente):
    extra = {'AMBIENTE': ambiente}
    if ambiente == 'producao':
        extra.update(BASE_URL='https://mapa.teste.invalid', COOKIE_SECURE=False)
    app = fabrica(**extra)
    c = _cliente(app)
    assert c.get('/demonstracao').status_code == 404
    assert c.post('/demonstracao/trocar', data=dict(CSRF, persona='admin')).status_code == 404
    assert c.post('/demonstracao/recomecar', data=CSRF).status_code == 404
    html = c.get('/').get_data(as_text=True)
    assert 'Trocar usuário' not in html and 'demo-faixa' not in html and 'Nada aqui é real' not in html
    assert not any(r.endpoint.startswith('demo.') for r in app.url_map.iter_rules())


def test_desenvolvimento_sem_contas_continua_no_modo_local(fabrica):
    c = _cliente(fabrica())
    html = c.get('/equipe/').get_data(as_text=True)
    assert 'Modo local sem contas' in html and 'Trocar usuário' not in html


# ------------------------------------------------------------------ barreiras
def test_demonstracao_recusa_o_banco_do_pacote_e_host_publico(tmp_path, limpar_ambiente):
    assert demonstracao.problemas(_cfg(tmp_path)) == []
    problemas = demonstracao.problemas(_cfg(tmp_path, DB_PATH=str(PACOTE)))
    assert any('data/mapa.db' in p for p in problemas)
    with pytest.raises(demonstracao.ErroDemonstracao):
        create_app(_cfg(tmp_path, DB_PATH=str(PACOTE)))
    assert any('DEMO_PUBLICA' in p for p in demonstracao.problemas(_cfg(tmp_path, HOST='0.0.0.0')))
    assert demonstracao.problemas(_cfg(tmp_path, HOST='0.0.0.0', DEMO_PUBLICA=True)) == []
    assert any('pasta data/' in p for p in demonstracao.problemas(_cfg(tmp_path, DATA_DIR=str(PACOTE.parent))))
    # o caminho relativo do demonstrar.bat vale a partir da pasta do MVP, e o padrão do modo é data/demonstracao.db
    assert Path(config._caminho('data/demonstracao.db')) == config.PASTA / 'data' / 'demonstracao.db'


def test_verificar_avisa_demonstracao_e_producao_recusa_contas_de_teste(demo, tmp_path, limpar_ambiente):
    import operacao
    itens = operacao.verificar(demo['cfg'])
    assert ('AVISO', 'AMBIENTE') in [(n, i) for n, i, _ in itens]
    assert not operacao.tem_erro([x for x in itens if x[1] == 'Demonstração'])
    ruins = operacao.verificar(_cfg(tmp_path, DB_PATH=str(PACOTE)))
    assert any(n == 'ERRO' and i == 'Demonstração' for n, i, _ in ruins)
    # o banco da demonstração usado em produção: as contas de teste dão ERRO no pré-voo
    prod = dict(demo['cfg'], AMBIENTE='producao', PRODUCAO=True)
    assert any(n == 'ERRO' and i == 'Contas' and 'demonstração' in m for n, i, m in operacao.verificar(prod))


# ------------------------------------------------------------------ personas e troca de usuário
def test_personas_uma_por_papel_com_dominio_reservado_e_sem_senha_conhecida(demo):
    import contas
    assert set(contas.PAPEIS) == {p['papel'] for p in demonstracao.PERSONAS}
    con = sqlite3.connect(demo['cfg']['DB_PATH'])
    linhas = con.execute('SELECT nome, email, papel, senha_hash FROM usuarios ORDER BY id').fetchall()
    con.close()
    assert len(linhas) == len(demonstracao.PERSONAS)
    for nome, email, papel, senha in linhas:
        assert email == '%s@demonstracao.example.org' % papel and nome.startswith('Demonstração · ')
        assert senha and senha.startswith(('scrypt:', 'pbkdf2:'))
    c = _cliente(demo['app'])
    for senha in ('', 'demonstracao', 'admin', 'Demonstração LASI'):
        r = c.post('/entrar', data=dict(CSRF, email='admin@demonstracao.example.org', senha=senha))
        assert r.status_code == 401


ACESSOS = {   # endereço: papéis que abrem (os outros: 403; o visitante vai para o login)
    '/equipe/': {'admin', 'equipe', 'ocupacao', 'patrimonio', 'leitura'},
    '/equipe/usuarios': {'admin'},
    '/equipe/auditoria': {'admin'},
    '/equipe/patrimonio': {'admin', 'patrimonio'},
    '/equipe/patrimonio/sala/jersey-nazareno-sala-2': {'admin', 'patrimonio'},
    '/equipe/plantas/A07': {'admin', 'equipe', 'ocupacao', 'patrimonio', 'leitura'},
    '/equipe/historias': {'admin', 'equipe', 'ocupacao', 'patrimonio', 'leitura'},
}
INICIO = {'admin': '/equipe/', 'equipe': '/equipe/levantamento/', 'ocupacao': '/equipe/ocupacao', 'patrimonio': '/equipe/patrimonio',
          'leitura': '/equipe/', 'visitante': '/'}


@pytest.mark.parametrize('papel', PAPEIS)
def test_cada_persona_entra_pela_troca_e_tem_as_permissoes_do_papel(demo, papel):
    c = _cliente(demo['app'])
    r = _trocar(c, papel)
    assert r.status_code == 302 and r.headers['Location'].endswith(INICIO[papel])
    pagina = c.get(INICIO[papel]).get_data(as_text=True)
    assert 'Nada aqui é real' in pagina and 'Trocar usuário' in pagina
    for endereco, quem in ACESSOS.items():
        r = c.get(endereco)
        if papel in quem:
            assert r.status_code == 200, (papel, endereco)
        elif papel == 'visitante':
            assert r.status_code == 302 and '/entrar' in r.headers['Location'], (papel, endereco)
        else:
            assert r.status_code == 403, (papel, endereco, r.status_code)
    # editar (criar uma história em rascunho): equipe, ocupacao e admin
    r = c.post('/equipe/historias/nova', data=dict(CSRF, lugar='local:A07', titulo='Demonstração LASI: teste de %s' % papel))
    if papel in ('admin', 'equipe', 'ocupacao'):
        assert r.status_code == 302, papel
    else:
        assert r.status_code == 403, papel
    # publicar (aprovar a planta em revisão): só a coordenação, que é o papel admin
    if papel in ('equipe', 'ocupacao', 'patrimonio', 'leitura'):
        assert c.post('/equipe/plantas/A07/0/publicar', data=CSRF).status_code == 403


def test_troca_pede_csrf_abre_sessao_nova_e_fica_na_auditoria(demo):
    c = _cliente(demo['app'])
    assert c.post('/demonstracao/trocar', data={'persona': 'admin'}).status_code == 400
    assert c.post('/demonstracao/trocar', data=dict(CSRF, persona='ninguem')).status_code == 400
    with c.session_transaction() as s:
        s['marca'] = 'da sessão anterior'
    _trocar(c, 'equipe')
    with c.session_transaction() as s:
        assert 'marca' not in s and s.get('uid')
    con = sqlite3.connect(demo['cfg']['DB_PATH'])
    ultima = con.execute("SELECT usuario, detalhe FROM auditoria WHERE acao = 'troca de usuário (demonstração)' ORDER BY id DESC LIMIT 1").fetchone()
    con.close()
    assert ultima == ('equipe@demonstracao.example.org', 'visitante -> equipe@demonstracao.example.org')
    _trocar(c, 'visitante')
    with c.session_transaction() as s:
        assert not s.get('uid')


# ------------------------------------------------------------------ dados de teste
def test_dados_de_teste_em_todos_os_estados_e_com_a_marca(demo):
    con = sqlite3.connect(demo['cfg']['DB_PATH'])
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    try:
        assert {r[0] for r in q('SELECT situacao FROM historia')} >= {'rascunho', 'revisao', 'publicada', 'retirada'}
        assert all('Demonstração LASI' in r[0] for r in q('SELECT titulo FROM historia'))
        assert q("SELECT narracao FROM historia WHERE situacao = 'publicada' ORDER BY id") == [('gravacao',), ('sintetica',)]
        assert {r[0] for r in q('SELECT situacao FROM planta')} == {'publicada', 'em_revisao', 'rascunho'}
        # rodada 5: as plantas da demonstração são a sugestão do app ("Sugestão LASI para demonstração · aguarda ...")
        assert all(r[0].startswith(('Demonstração LASI', 'Sugestão LASI para demonstração')) for r in q('SELECT fonte FROM planta'))
        assert {r[0] for r in q('SELECT status FROM qr_code')} >= {'ativo', 'gerado', 'danificado'}
        assert all('Demonstração LASI' in r[0] for r in q('SELECT descricao FROM patrimonio_bem'))
        assert {r[0] for r in q('SELECT situacao FROM patrimonio_bem')} == {'em_uso', 'ocioso', 'em_manutencao', 'baixado'}
        assert {r[0] for r in q('SELECT situacao FROM patrimonio_conferencia')} == {'aberta', 'concluida'}
        assert {r[0] for r in q('SELECT resultado FROM patrimonio_conferencia_item')} >= {'encontrado', 'nao_encontrado', 'outra_sala',
                                                                                         'estado_mudou', 'novo'}
        assert {r[0] for r in q('SELECT status FROM correcao')} == {'novo', 'em_analise', 'resolvido'}
        assert {r[0] for r in q('SELECT situacao FROM ponto_equipe')} == {'rascunho', 'publicado', 'retirado'}
        assert all('Demonstração LASI' in r[0] for r in q('SELECT nome FROM ponto_equipe'))
        assert q("SELECT COUNT(*) FROM sala WHERE levantado_por = 'equipe@demonstracao.example.org'")[0][0] == 4
        emails = [r[0] for r in q('SELECT para FROM emails')]
        assert emails and all(e.endswith('@demonstracao.example.org') for e in emails)
    finally:
        con.close()
    # os arquivos (gravação, foto, termos) ficam na pasta da demonstração, nunca em data/ do pacote
    enviados = sorted(p.suffix for p in (Path(demo['cfg']['DATA_DIR']) / 'acervo').rglob('*') if p.is_file())
    assert enviados == ['.pdf', '.pdf', '.png', '.webm']


def test_ponto_da_porta_das_salas_de_teste_fica_dentro_do_predio(demo):
    """Antes o ponto da porta das Salas 2 e 5 ficava a uns 70 m do Bloco A07: o mini mapa e a rota terminavam fora do
    prédio. Agora vem das portas da planta de demonstração, com o mesmo georreferenciamento."""
    import interior_grafo as ig
    con = sqlite3.connect(demo['cfg']['DB_PATH'])
    try:
        portas = con.execute('SELECT chave, porta_lon, porta_lat FROM sala WHERE porta_lon IS NOT NULL ORDER BY chave').fetchall()
    finally:
        con.close()
    assert [p[0] for p in portas] == ['jersey-nazareno-sala-2', 'jersey-nazareno-sala-5']
    loc = demo['app'].extensions['repositorio'].atual().local('A07')
    for _, lon, lat in portas:
        assert ig.dentro((lon, lat), loc.aneis[0][0]), (lon, lat)


def test_paginas_mostram_a_demonstracao(demo):
    c = _cliente(demo['app'])
    assert 'Demonstração LASI: a primeira aula na Sala 2' in c.get('/historias').get_data(as_text=True)
    sala = c.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Projetor' in sala and 'DEMO-0001' not in sala              # patrimônio só no resumo público
    assert c.get('/interior/A07').status_code == 200
    _trocar(c, 'admin')
    # K6 (leituras por QR) é decimal: vírgula, como no resto do app (antes saía "20.7" no painel e em Indicadores)
    for endereco in ('/equipe/', '/equipe/indicadores'):
        html = c.get(endereco).get_data(as_text=True)
        assert re.search(r'>\s*\d+,\d\s*<', html) and not re.search(r'>\s*\d+\.\d\s*</strong>', html), endereco
    r = c.post('/equipe/dados/atualizar', data=CSRF)
    assert r.status_code == 302
    assert not demo['app'].extensions['coleta'].copia().get('rodando')   # a coleta fica desligada na demonstração


def test_preparar_de_novo_nao_duplica_nada(demo):
    antes = _contagens(demo['cfg']['DB_PATH'])
    assert demonstracao.preparar(create_app(demo['cfg'])) == {}
    assert _contagens(demo['cfg']['DB_PATH']) == antes
    assert demo['criados']['personas'] == len(demonstracao.PERSONAS)


def test_recomecar_so_para_a_administracao_e_volta_ao_inicio(demo):
    c = _cliente(demo['app'])
    _trocar(c, 'equipe')
    assert c.post('/demonstracao/recomecar', data=CSRF).status_code == 403
    c.post('/equipe/historias/nova', data=dict(CSRF, lugar='local:A07', titulo='Demonstração LASI: some no recomeço'))
    _trocar(c, 'admin')
    r = c.post('/demonstracao/recomecar', data=CSRF)
    assert r.status_code == 302
    con = sqlite3.connect(demo['cfg']['DB_PATH'])
    try:
        assert con.execute("SELECT COUNT(*) FROM historia WHERE titulo LIKE '%some no recomeço%'").fetchone()[0] == 0
        assert con.execute('SELECT COUNT(*) FROM historia').fetchone()[0] == 5
    finally:
        con.close()
    assert 'Nada aqui é real' in c.get('/equipe/').get_data(as_text=True)     # a sessão continua como administração


def test_banco_do_pacote_nao_tem_contas_nem_dados(demo):
    con = sqlite3.connect(PACOTE.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        assert con.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0] == 0
        assert con.execute('SELECT COUNT(*) FROM historia').fetchone()[0] == 0
    finally:
        con.close()
    assert hashlib.sha256(PACOTE.read_bytes()).hexdigest()
