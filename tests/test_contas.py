"""Contas individuais: login, bloqueio, sessão, papéis e permissões, links de senha, modo local e auditoria."""
import re
from datetime import timedelta

import pytest

from conftest import CSRF, FORA, LOCAL, criar_conta, entrar

SENHA = 'senha-bem-comprida-1'


def _cliente(app, environ=None):
    c = app.test_client()
    c.environ_base.update(environ or FORA)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


def _auditoria(app):
    with app.app_context():
        import db
        return [dict(r) for r in db.todos('SELECT * FROM auditoria ORDER BY id')]


def test_login_certo_errado_e_logout_ficam_na_auditoria(app):
    criar_conta(app, 'ana@ufac.br', 'equipe')
    c = _cliente(app)
    r = c.post('/entrar', data=dict(CSRF, email='ana@ufac.br', senha='errada-errada'))
    assert r.status_code == 401 and 'E-mail ou senha incorretos' in r.get_data(as_text=True)
    r = c.post('/entrar', data=dict(CSRF, email='ANA@ufac.br', senha=SENHA))
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/')
    with c.session_transaction() as s:
        assert s['uid'] and s['csrf'] != 'token-teste'          # sessão nova a cada login (token CSRF novo)
        s['csrf'] = 'token-teste'
    assert c.get('/equipe/').status_code == 200
    c.post('/sair', data=CSRF)
    assert c.get('/equipe/').status_code == 302
    acoes = [(a['acao'], a['usuario'], a['ip']) for a in _auditoria(app)]
    assert ('falha de login', 'visitante', '192.0.2.0') in acoes
    assert ('login', 'ana@ufac.br', '192.0.2.0') in acoes and ('logout', 'ana@ufac.br', '192.0.2.0') in acoes


def test_bloqueio_depois_de_5_falhas_por_email_e_por_ip(app):
    criar_conta(app, 'bia@ufac.br', 'equipe')
    c = _cliente(app)
    for _ in range(5):
        c.post('/entrar', data=dict(CSRF, email='bia@ufac.br', senha='errada-errada'))
    r = c.post('/entrar', data=dict(CSRF, email='bia@ufac.br', senha=SENHA))     # senha certa, mas bloqueado
    assert r.status_code == 401 and 'Espere 15 minutos' in r.get_data(as_text=True)
    outro_ip = _cliente(app, {'REMOTE_ADDR': '198.51.100.7'})
    r = outro_ip.post('/entrar', data=dict(CSRF, email='bia@ufac.br', senha=SENHA))  # o e-mail continua bloqueado
    assert r.status_code == 401
    # depois de 15 minutos o bloqueio acaba
    with app.app_context():
        import db
        import config
        velho = (config.agora() - timedelta(minutes=16)).isoformat(timespec='seconds')
        db.executar('UPDATE login_falhas SET quando = ?', (velho,))
    assert outro_ip.post('/entrar', data=dict(CSRF, email='bia@ufac.br', senha=SENHA)).status_code == 302
    # por IP: 5 falhas com e-mails diferentes bloqueiam o IP para qualquer conta
    criar_conta(app, 'caio@ufac.br', 'equipe')
    c3 = _cliente(app, {'REMOTE_ADDR': '203.0.113.9'})
    for i in range(5):
        c3.post('/entrar', data=dict(CSRF, email='naoexiste%d@ufac.br' % i, senha='x' * 12))
    assert c3.post('/entrar', data=dict(CSRF, email='caio@ufac.br', senha=SENHA)).status_code == 401
    assert any(a['acao'] == 'login bloqueado' for a in _auditoria(app))


def test_sessao_vence_em_8_horas_e_desativar_derruba(app):
    criar_conta(app, 'davi@ufac.br', 'equipe')
    c = entrar(app, 'davi@ufac.br', SENHA)
    with app.app_context():
        import config
        nove_horas = (config.agora() - timedelta(hours=9)).isoformat(timespec='seconds')
    with c.session_transaction() as s:
        s['login_em'] = nove_horas
    assert c.get('/equipe/').status_code == 302
    c = entrar(app, 'davi@ufac.br', SENHA)
    criar_conta(app, 'admin@ufac.br', 'admin')
    adm = entrar(app, 'admin@ufac.br', SENHA)
    with app.app_context():
        import contas
        uid = contas.por_email('davi@ufac.br')['id']
    adm.post('/equipe/usuarios/%d' % uid, data=dict(CSRF, acao='desativar'))
    assert c.get('/equipe/').status_code == 302                       # sessão aberta cai no próximo pedido
    assert _cliente(app).post('/entrar', data=dict(CSRF, email='davi@ufac.br', senha=SENHA)).status_code == 401


@pytest.mark.parametrize('papel, get_ok, post_ok, admin_ok, piloto_ok', [
    ('leitura', True, False, False, False),
    ('equipe', True, True, False, False),
    ('ocupacao', True, True, False, True),
    ('admin', True, True, True, True),
])
def test_papeis_e_permissoes(app, papel, get_ok, post_ok, admin_ok, piloto_ok):
    criar_conta(app, '%s@ufac.br' % papel, papel)
    c = entrar(app, '%s@ufac.br' % papel, SENHA)
    assert (c.get('/equipe/salas').status_code == 200) == get_ok
    r = c.post('/equipe/blocos/jersey-nazareno/vincular', data=dict(CSRF, local_chave='A07'))
    assert (r.status_code == 302) == post_ok and (r.status_code == 403) == (not post_ok)
    for url in ('/equipe/usuarios', '/equipe/auditoria', '/equipe/operacao', '/equipe/emails', '/equipe/config'):
        assert (c.get(url).status_code == 200) == admin_ok, url
    r = c.post('/equipe/piloto/sensores', data=dict(CSRF, nome='Porta', sala_chave='jersey-nazareno-sala-2', metodo='pir'))
    assert (r.status_code != 403) == piloto_ok


def test_leitura_nao_ve_formularios_de_edicao(app):
    criar_conta(app, 'prefcam@ufac.br', 'leitura')
    c = entrar(app, 'prefcam@ufac.br', SENHA)
    html = c.get('/equipe/levantamento/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Sua conta é só de leitura' in html and 'name="capacidade"' not in html
    assert 'Importar a grade' not in c.get('/equipe/ocupacao').get_data(as_text=True)


def test_admin_cria_conta_com_convite_e_link_vale_uma_vez(app):
    criar_conta(app, 'admin@ufac.br', 'admin')
    adm = entrar(app, 'admin@ufac.br', SENHA)
    r = adm.post('/equipe/usuarios', data=dict(CSRF, nome='Eva Equipe', email='eva@ufac.br', papel='equipe'))
    html = r.get_data(as_text=True)
    link = re.search(r'(http://localhost/redefinir-senha/[\w-]+)', html).group(1)
    caminho = link.replace('http://localhost', '')
    with app.app_context():
        import db
        assert db.um("SELECT COUNT(*) AS n FROM emails WHERE para = 'eva@ufac.br'")['n'] == 1     # convite na caixa de saída
        assert db.um("SELECT senha_hash FROM usuarios WHERE email = 'eva@ufac.br'")['senha_hash'] is None   # sem senha padrão
    c = _cliente(app)
    r = c.post(caminho, data=dict(CSRF, senha='curta', senha2='curta'))
    assert 'pelo menos 10 caracteres' in r.get_data(as_text=True)
    r = c.post(caminho, data=dict(CSRF, senha='frase longa de teste', senha2='frase longa de teste'))
    assert r.status_code == 302
    assert c.get(caminho).status_code == 410                            # uso único
    assert _cliente(app).post('/entrar', data=dict(CSRF, email='eva@ufac.br', senha='frase longa de teste')).status_code == 302


def test_nao_desativa_a_unica_conta_admin_nem_a_propria(app):
    criar_conta(app, 'admin@ufac.br', 'admin')
    adm = entrar(app, 'admin@ufac.br', SENHA)
    with app.app_context():
        import contas
        uid = contas.por_email('admin@ufac.br')['id']
    r = adm.post('/equipe/usuarios/%d' % uid, data=dict(CSRF, acao='papel', papel='equipe'), follow_redirects=True)
    assert 'única conta de administração' in r.get_data(as_text=True)
    r = adm.post('/equipe/usuarios/%d' % uid, data=dict(CSRF, acao='desativar'), follow_redirects=True)
    assert 'própria conta' in r.get_data(as_text=True)


def test_pedir_link_por_email_nao_revela_se_a_conta_existe(app):
    criar_conta(app, 'fabi@ufac.br', 'equipe')
    c = _cliente(app)
    a = c.post('/redefinir-senha', data=dict(CSRF, email='fabi@ufac.br')).get_data(as_text=True)
    b = c.post('/redefinir-senha', data=dict(CSRF, email='ninguem@ufac.br')).get_data(as_text=True)
    assert 'Se houver uma conta ativa' in a and 'Se houver uma conta ativa' in b
    with app.app_context():
        import db
        assert db.um("SELECT COUNT(*) AS n FROM emails WHERE para = 'fabi@ufac.br'")['n'] == 1
        assert db.um("SELECT COUNT(*) AS n FROM emails WHERE para = 'ninguem@ufac.br'")['n'] == 0


def test_senha_minima_e_email_valido_no_cadastro(app):
    with app.app_context():
        import contas
        with pytest.raises(contas.ErroConta):
            contas.criar('Gil', 'gil@ufac.br', 'equipe', senha='123456789')
        with pytest.raises(contas.ErroConta):
            contas.criar('Gil', 'nao-e-email', 'equipe', senha=SENHA)
        with pytest.raises(contas.ErroConta):
            contas.criar('Gil', 'gil@ufac.br', 'dono', senha=SENHA)


def test_modo_local_some_quando_existe_conta_e_nunca_vale_em_producao(fabrica):
    app = fabrica()
    c = app.test_client()
    assert 'Modo local sem contas' in c.get('/equipe/', environ_base=LOCAL).get_data(as_text=True)
    prod = fabrica(AMBIENTE='producao', COOKIE_SECURE=False)
    assert prod.test_client().get('/equipe/', environ_base=LOCAL).status_code == 302    # produção: sempre login
    criar_conta(app, 'hugo@ufac.br', 'equipe')
    assert c.get('/equipe/', environ_base=LOCAL).status_code == 302


def test_gerenciar_cli_cria_lista_redefine_e_desativa(app, monkeypatch, tmp_path, capsys):
    import gerenciar
    monkeypatch.setenv('DATA_DIR', app.config['DATA_DIR'])
    monkeypatch.setenv('DB_PATH', app.config['DB_PATH'])
    monkeypatch.setenv('BASE_URL', 'https://mapa.teste.invalid')
    arq = tmp_path / 'senha.txt'
    arq.write_text('senha comprida do teste\n', encoding='utf-8')
    assert gerenciar.main(['usuario-criar', '--email', 'Iris@ufac.br', '--nome', 'Íris', '--papel', 'admin', '--senha-arquivo', str(arq)]) == 0
    assert gerenciar.main(['usuario-criar', '--email', 'iris@ufac.br', '--nome', 'Íris', '--papel', 'admin', '--senha-arquivo', str(arq)]) == 1
    assert gerenciar.main(['usuario-listar']) == 0
    assert gerenciar.main(['usuario-redefinir', '--email', 'iris@ufac.br']) == 0
    saida = capsys.readouterr().out
    assert 'iris@ufac.br' in saida and 'https://mapa.teste.invalid/redefinir-senha/' in saida
    assert gerenciar.main(['usuario-desativar', '--email', 'iris@ufac.br']) == 1      # única admin
    assert gerenciar.main(['usuario-criar', '--email', 'joao@ufac.br', '--nome', 'João', '--papel', 'leitura', '--senha-arquivo', str(arq)]) == 0
    assert gerenciar.main(['usuario-desativar', '--email', 'joao@ufac.br']) == 0
    assert _cliente(app).post('/entrar', data=dict(CSRF, email='iris@ufac.br', senha='senha comprida do teste')).status_code == 302
