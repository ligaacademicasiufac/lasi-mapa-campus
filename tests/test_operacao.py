"""Base de produção: e-mails, backup e restauração, migrações do banco antigo, /saude, cabeçalhos, limites,
verificação prévia, rotinas e auditoria."""
import shutil
import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest

import seguranca
from conftest import CSRF, FORA, criar_conta, entrar

ANTIGO = Path(__file__).resolve().parent / 'dados' / 'mapa_antes_fase2.db'
SENHA = 'senha-bem-comprida-1'


# ------------------------------------------------------------------ e-mails (caixa de saída)
def test_aviso_com_email_confirma_e_responde_pela_caixa_de_saida(cliente, app):
    cliente.post('/avisar', data=dict(CSRF, alvo='sala:jersey-nazareno-sala-2', tipo='capacidade',
                                      descricao='A sala tem 40 cadeiras e não 30.', contato='quem.avisou@teste.invalid'))
    with app.app_context():
        import db
        m = db.um('SELECT * FROM emails ORDER BY id DESC LIMIT 1')
        assert m['para'] == 'quem.avisou@teste.invalid' and 'recebido' in m['assunto'] and m['situacao'] == 'pendente'
        aviso = db.um('SELECT * FROM correcao')
    cliente.post('/equipe/avisos/%d' % aviso['id'], data=dict(CSRF, status='resolvido', nota_equipe='Contamos 40 lugares.'))
    with app.app_context():
        import db
        msgs = db.todos('SELECT * FROM emails ORDER BY id')
        assert len(msgs) == 2 and 'Contamos 40 lugares.' in msgs[1]['texto'] and 'resolvido' in msgs[1]['assunto']
        assert db.um('SELECT contato FROM correcao')['contato'] == ''           # contato apagado ao encerrar
        import emails
        r = emails.enviar_pendentes(app.config)
    assert r['enviados'] == 2
    eml = sorted(Path(app.config['EMAIL_DIR']).glob('*.eml'))
    assert len(eml) == 2 and b'quem.avisou@teste.invalid' in eml[0].read_bytes()


def test_smtp_com_falha_tenta_de_novo_e_desiste_depois_de_5(app):
    with app.app_context():
        import config
        import db
        import emails
        emails.enfileirar('alguem@teste.invalid', 'Assunto', 'Texto')
        cfg = dict(app.config, EMAIL_MODO='smtp', SMTP_HOST='smtp.teste.invalid', SMTP_PASSWORD='segredo-smtp')

        def falha(_cfg, _msg):
            raise OSError('conexão recusada (segredo-smtp)')
        for tentativa in range(1, 6):
            db.executar('UPDATE emails SET proxima_tentativa_em = NULL')
            emails.enviar_pendentes(cfg, enviar_smtp=falha)
            m = db.um('SELECT * FROM emails')
            assert m['tentativas'] == tentativa and 'segredo-smtp' not in m['ultimo_erro']
        assert m['situacao'] == 'falhou'
        emails.reenviar(m['id'])
        enviados = []
        emails.enviar_pendentes(cfg, enviar_smtp=lambda c, msg: enviados.append(msg['To']))
        assert enviados == ['alguem@teste.invalid'] and db.um('SELECT situacao FROM emails')['situacao'] == 'enviado'
        # modo desligado: nada sai
        emails.enfileirar('outra@teste.invalid', 'A', 'B')
        assert emails.enviar_pendentes(dict(app.config, EMAIL_MODO='desligado'))['adiados'] == 1
        # espera crescente entre as tentativas
        emails.enviar_pendentes(cfg, enviar_smtp=falha)
        prox = db.um("SELECT proxima_tentativa_em FROM emails WHERE para = 'outra@teste.invalid'")['proxima_tentativa_em']
        assert prox > config.agora().isoformat(timespec='seconds')


def test_tela_de_emails_reenvia(app):
    criar_conta(app, 'admin@ufac.br', 'admin')
    adm = entrar(app, 'admin@ufac.br', SENHA)
    with app.app_context():
        import emails
        i = emails.enfileirar('x@teste.invalid', 'Teste da fila', 'corpo')
        emails.cancelar(i)
    assert 'Teste da fila' in adm.get('/equipe/emails').get_data(as_text=True)
    adm.post('/equipe/emails/%d' % i, data=dict(CSRF, acao='reenviar'))
    with app.app_context():
        import db
        assert db.um('SELECT situacao FROM emails WHERE id = ?', (i,))['situacao'] == 'pendente'


# ------------------------------------------------------------------ backup, restauração e migrações
def test_backup_integro_e_restauracao_guarda_o_banco_atual(app):
    import operacao
    with app.app_context():
        import cadastro
        cadastro.gerar_qr('local', 'A06')
    r = operacao.fazer_backup(app.config)
    copia = Path(app.config['BACKUP_DIR']) / r['arquivo']
    con = sqlite3.connect(copia)
    assert con.execute('PRAGMA integrity_check').fetchone()[0] == 'ok' and con.execute('SELECT COUNT(*) FROM qr_code').fetchone()[0] == 1
    con.close()
    with app.app_context():
        import db
        db.executar('DELETE FROM qr_code')
    res = operacao.restaurar(app.config, copia)
    assert Path(res['reserva']).is_file()
    with app.app_context():
        import db
        assert db.um('SELECT COUNT(*) AS n FROM qr_code')['n'] == 1


def test_backup_apaga_copias_antigas(app):
    import os
    import operacao
    pasta = Path(app.config['BACKUP_DIR'])
    pasta.mkdir(parents=True, exist_ok=True)
    velha = pasta / 'mapa-20000101-000000.db'
    shutil.copy(app.config['DB_PATH'], velha)
    antigo = velha.stat().st_mtime - 30 * 86400
    os.utime(velha, (antigo, antigo))
    r = operacao.fazer_backup(app.config)
    assert r['apagados'] == 1 and not velha.exists()


def test_migracao_do_banco_da_fase_1_sem_perder_linhas(tmp_path, fabrica):
    banco = tmp_path / 'antigo.db'
    shutil.copy(ANTIGO, banco)
    con = sqlite3.connect(banco)
    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert 'schema_migrations' not in tabelas and 'registro' in tabelas
    con.execute("INSERT INTO sala (chave, origem, nome, capacidade, criado_em, atualizado_em) VALUES "
                "('jersey-nazareno-sala-2', 'nurca', 'Sala 2', 45, '2026-11-28T10:00:00-05:00', '2026-11-28T10:00:00-05:00')")
    con.execute("INSERT INTO qr_code (codigo, alvo_tipo, alvo_chave, status, criado_em, atualizado_em) VALUES "
                "('Q0001', 'sala', 'jersey-nazareno-sala-2', 'ativo', '2026-11-28T10:00:00-05:00', '2026-11-28T10:00:00-05:00')")
    con.execute("INSERT INTO registro (quando, acao, detalhe) VALUES ('2026-11-28T10:00:00-05:00', 'sala atualizada', 'Sala 2')")
    con.execute("INSERT INTO config (chave, valor) VALUES ('base_url', 'https://mapa.teste.invalid')")
    con.commit()
    con.close()
    app = fabrica(DB_PATH=str(banco))
    con = sqlite3.connect(banco)
    versoes = [r[0] for r in con.execute('SELECT versao FROM schema_migrations ORDER BY versao')]
    import migracoes   # expansão 05/12/2026: as migrações novas (0005 em diante) também entram; as 4 da fase 2 continuam
    assert versoes == [v for v, _ in migracoes.disponiveis()] and versoes[:4] == ['0001', '0002', '0003', '0004']
    assert con.execute('SELECT capacidade FROM sala').fetchone()[0] == 45
    assert con.execute('SELECT status FROM qr_code').fetchone()[0] == 'ativo'
    assert con.execute("SELECT valor FROM config WHERE chave = 'base_url'").fetchone()[0] == 'https://mapa.teste.invalid'
    assert con.execute("SELECT usuario, acao FROM auditoria").fetchone() == ('equipe (antes das contas)', 'sala atualizada')
    con.close()
    c = app.test_client()
    assert '45 lugares' in c.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    import migracoes
    assert migracoes.aplicar(banco) == [] and migracoes.pendentes(banco) == []


def test_banco_novo_recebe_todas_as_migracoes(tmp_path):
    import migracoes
    banco = tmp_path / 'novo.db'
    todas = [v for v, _ in migracoes.disponiveis()]     # expansão 05/12/2026: 0005 em diante também
    assert todas[:4] == ['0001', '0002', '0003', '0004']
    assert migracoes.pendentes(banco) == todas
    assert migracoes.aplicar(banco) == todas
    con = sqlite3.connect(banco)
    assert con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('usuarios', 'auditoria', 'emails', 'tarefas_execucoes', "
                       "'ocupacao_planejada', 'ocupacao_observada', 'acesso_diario')").fetchone()[0] == 7
    con.close()


# ------------------------------------------------------------------ /saude e cabeçalhos
def test_saude_ok_degradado_e_erro(app):
    c = app.test_client()
    r = c.get('/saude')
    corpo = r.get_json()
    assert r.status_code == 200 and corpo['status'] == 'ok' and corpo['banco_ok'] is True and corpo['versao']
    assert 'DATA_DIR' not in r.get_data(as_text=True) and app.config['DATA_DIR'] not in r.get_data(as_text=True)
    with app.app_context():
        import db
        db.executar("INSERT INTO tarefas_execucoes (tarefa, inicio, fim, situacao, erro) VALUES ('backup', '2026-12-01T02:00:00-05:00', "
                    "'2026-12-01T02:00:01-05:00', 'erro', 'falhou')")
    corpo = c.get('/saude').get_json()
    assert corpo['status'] == 'degradado' and corpo['tarefas_com_erro'] == ['backup']
    Path(app.config['DB_PATH']).write_bytes(b'isto nao e um banco sqlite' * 100)
    r = c.get('/saude')
    assert r.status_code == 503 and r.get_json()['status'] == 'erro'


def test_cabecalhos_completos_e_geolocalizacao_so_onde_usa(fabrica):
    app = fabrica(COOKIE_SECURE=True)
    c = app.test_client()
    r = c.get('/')
    h = r.headers
    csp = h['Content-Security-Policy']
    assert "default-src 'self'" in csp and "unsafe-inline" not in csp and "frame-ancestors 'none'" in csp and "form-action 'self'" in csp
    assert 'https://tile.openstreetmap.org' in csp
    assert h['X-Content-Type-Options'] == 'nosniff' and h['Referrer-Policy'] == 'strict-origin-when-cross-origin'
    assert h['Cross-Origin-Opener-Policy'] == 'same-origin' and 'max-age=' in h['Strict-Transport-Security']
    assert 'geolocation=()' in h['Permissions-Policy']
    assert 'geolocation=(self)' in c.get('/rota').headers['Permissions-Policy']
    assert r.headers['X-Request-Id']
    sem_hsts = fabrica(COOKIE_SECURE=False).test_client().get('/')
    assert 'Strict-Transport-Security' not in sem_hsts.headers


def test_tiles_proprios_mudam_a_csp_e_sao_servidos(fabrica, tmp_path):
    pasta = tmp_path / 'tiles' / '17' / '1'
    pasta.mkdir(parents=True)
    (pasta / '2.png').write_bytes(b'\x89PNG\r\n\x1a\n')
    app = fabrica(TILE_URL='/tiles/{z}/{x}/{y}.png', TILE_DIR=str(tmp_path / 'tiles'))
    c = app.test_client()
    csp = c.get('/').headers['Content-Security-Policy']
    assert 'tile.openstreetmap.org' not in csp and "img-src 'self' data:;" in csp
    assert c.get('/tiles/17/1/2.png').status_code == 200 and c.get('/tiles/17/1/3.png').status_code == 404
    assert 'data-tiles="/tiles/{z}/{x}/{y}.png"' in c.get('/').get_data(as_text=True)


def test_erro_500_mostra_codigo_do_pedido(app):
    @app.get('/teste-erro')
    def quebra():
        raise RuntimeError('falha proposital')
    app.config['PROPAGATE_EXCEPTIONS'] = False
    r = app.test_client().get('/teste-erro')
    html = r.get_data(as_text=True)
    assert r.status_code == 500 and r.headers['X-Request-Id'] in html and 'Erro no servidor' in html


def test_log_de_acesso_sem_token_nem_senha(app):
    import logging
    criar_conta(app, 'log@ufac.br', 'equipe')
    with app.app_context():
        import contas
        token = contas.novo_link(contas.por_email('log@ufac.br')['id'])
    c = app.test_client()
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    c.post('/redefinir-senha/' + token, data=dict(CSRF, senha='senha nova e longa', senha2='senha nova e longa'))
    with c.session_transaction() as s:                  # a redefinição limpa a sessão
        s['csrf'] = 'token-teste'
    c.post('/entrar', data=dict(CSRF, email='log@ufac.br', senha='senha nova e longa'))
    for h in logging.getLogger('mapa').handlers:
        h.flush()
    texto = (Path(app.config['LOG_DIR']) / 'app.log').read_text(encoding='utf-8')
    assert 'POST /redefinir-senha/*** 302' in texto and 'POST /entrar 302' in texto
    assert token not in texto and 'senha nova e longa' not in texto and 'log@ufac.br' not in texto


def test_limite_do_formulario_de_login_da_429(app):
    c = app.test_client()
    c.environ_base.update(FORA)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    codigos = [c.post('/entrar', data=dict(CSRF, email='x%d@ufac.br' % i, senha='y' * 12)).status_code
               for i in range(seguranca.LIMITE_LOGIN.vezes + 1)]
    assert codigos[-1] == 429 and set(codigos[:-1]) == {401}


# ------------------------------------------------------------------ verificação prévia e rotinas
def _cfg_producao(app, **extra):
    import config
    cfg = dict(app.config)
    cfg.update(AMBIENTE='producao', PRODUCAO=True, SECRET_KEY='s' * 48, BASE_URL='https://mapa.teste.invalid', COOKIE_SECURE=True,
               EMAIL_MODO='arquivo', TILE_URL=config.TILES_OSM)
    cfg.update(extra)
    return cfg


def test_verificacao_previa_em_producao(app):
    import operacao
    itens = operacao.verificar(_cfg_producao(app))
    assert not operacao.tem_erro(itens), [i for i in itens if i[0] == 'ERRO']
    niveis = {i[1]: i[0] for i in itens}
    assert niveis['EMAIL_MODO'] == 'AVISO' and niveis['TILE_URL'] == 'AVISO'
    for faltando in ({'SECRET_KEY': ''}, {'BASE_URL': 'http://inseguro'}, {'COOKIE_SECURE': False}, {'EMAIL_MODO': 'smtp'}):
        assert operacao.tem_erro(operacao.verificar(_cfg_producao(app, **faltando))), faltando
    avisos = operacao.verificar(_cfg_producao(app, ADMIN_PASSWORD='antiga'))
    assert ('AVISO', 'ADMIN_PASSWORD') in [(n, i) for n, i, _ in avisos]


def test_servir_recusa_producao_com_erro(monkeypatch, app, capsys):
    import servir
    for k, v in {'AMBIENTE': 'producao', 'DATA_DIR': app.config['DATA_DIR'], 'DB_PATH': app.config['DB_PATH']}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv('SECRET_KEY', raising=False)
    assert servir.main() == 1
    assert 'não sobe em produção' in capsys.readouterr().out


def test_rotinas_backup_emails_limpeza_e_registro(app, monkeypatch, capsys):
    import tarefas
    monkeypatch.setenv('DATA_DIR', app.config['DATA_DIR'])
    monkeypatch.setenv('DB_PATH', app.config['DB_PATH'])
    monkeypatch.setenv('EMAIL_MODO', 'arquivo')
    with app.app_context():
        import config
        import db
        import emails
        emails.enfileirar('fila@teste.invalid', 'Assunto', 'Texto')
        velho = (config.agora() - timedelta(days=400)).isoformat(timespec='seconds')
        db.executar("INSERT INTO auditoria (quando, usuario, categoria, acao) VALUES (?, 'x', 'conta', 'login')", (velho,))
        db.executar("INSERT INTO correcao (protocolo, alvo_tipo, alvo_chave, alvo_nome, tipo, descricao, contato, status, criado_em, atualizado_em) "
                    "VALUES ('E-2026-0001', 'local', 'A06', 'Bloco A06', 'nome', 'Texto antigo do aviso.', 'antigo@teste.invalid', 'novo', ?, ?)",
                    (velho, velho))
    assert tarefas.main(['backup']) == 0
    assert tarefas.main(['emails']) == 0
    assert tarefas.main(['limpeza']) == 0
    assert tarefas.main(['lembretes']) == 0
    assert tarefas.main(['indicadores']) == 0
    assert tarefas.main(['piloto']) == 0
    saida = capsys.readouterr().out
    assert 'backup: mapa-' in saida and '1 enviado' in saida and 'auditoria: 1' in saida
    with app.app_context():
        import db
        assert db.um("SELECT contato FROM correcao")['contato'] == ''
        feitas = {r['tarefa']: r['situacao'] for r in db.todos('SELECT tarefa, situacao FROM tarefas_execucoes')}
        assert feitas == {'backup': 'ok', 'emails': 'ok', 'limpeza': 'ok', 'lembretes': 'ok', 'indicadores': 'ok', 'piloto': 'ok'}
        assert db.um("SELECT COUNT(*) AS n FROM indicador_mensal")['n'] == 12


def test_lembrete_de_prazo_vai_para_quem_edita(app):
    criar_conta(app, 'equipe@ufac.br', 'equipe')
    criar_conta(app, 'leitor@ufac.br', 'leitura')
    with app.app_context():
        import config
        import db
        import rotinas
        doze = (config.agora() - timedelta(days=12)).isoformat(timespec='seconds')
        db.executar("INSERT INTO correcao (protocolo, alvo_tipo, alvo_chave, alvo_nome, tipo, descricao, status, criado_em, atualizado_em) "
                    "VALUES ('E-2026-0007', 'local', 'A06', 'Bloco A06', 'nome', 'Placa diferente.', 'novo', ?, ?)", (doze, doze))
        rotinas.rodar('lembretes')
        para = [r['para'] for r in db.todos('SELECT para FROM emails')]
    assert para == ['equipe@ufac.br']


def test_loop_roda_uma_volta_so_das_rotinas_pedidas(app, monkeypatch, capsys):
    import tarefas
    monkeypatch.setenv('DATA_DIR', app.config['DATA_DIR'])
    monkeypatch.setenv('DB_PATH', app.config['DB_PATH'])
    assert tarefas.main(['loop', '--so', 'emails,verificar', '--ciclos', '1', '--pausa', '1']) == 0
    with app.app_context():
        import db
        assert {r['tarefa'] for r in db.todos('SELECT tarefa FROM tarefas_execucoes')} == {'emails', 'verificar'}


def test_operacao_mostra_rotinas_e_roda_backup(app):
    criar_conta(app, 'admin@ufac.br', 'admin')
    adm = entrar(app, 'admin@ufac.br', SENHA)
    r = adm.post('/equipe/operacao/backup', data=CSRF, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'Rotina backup: mapa-' in html and 'Verificação prévia' in html


# ------------------------------------------------------------------ auditoria
def test_auditoria_registra_mudancas_e_exportacoes_com_filtro(app):
    criar_conta(app, 'admin@ufac.br', 'admin')
    adm = entrar(app, 'admin@ufac.br', SENHA)
    adm.post('/equipe/blocos/jersey-nazareno/vincular', data=dict(CSRF, local_chave='A07'))
    adm.get('/equipe/salas.csv')
    html = adm.get('/equipe/auditoria?categoria=exportacao').get_data(as_text=True)
    assert 'cadastro de salas exportado' in html and 'bloco ligado ao mapa' not in html
    html = adm.get('/equipe/auditoria?usuario=admin@ufac.br&texto=bloco').get_data(as_text=True)
    assert 'bloco ligado ao mapa' in html
    csv = adm.get('/equipe/auditoria.csv').get_data(as_text=True)
    assert 'quando;usuario;categoria' in csv and 'admin@ufac.br' in csv
