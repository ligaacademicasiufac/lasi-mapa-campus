"""Ocorrências no estilo do Waze (pedido da equipe LASI, 07/12/2026): validação, e-mail da UFAC por link de uso único,
fotos (tipo pelo conteúdo, tamanho, metadados), limite por hora, caminho anônimo da segurança, privacidade na camada
pública, votos, fila da equipe (permissões, situação, setor, notas, e-mail pela caixa de saída, CSV, auditoria),
retenção na rotina "limpeza" e cabeçalhos.
"""
import io
import re
import struct
from datetime import timedelta

import pytest

import config
import ocorrencias
from conftest import CSRF, FORA, criar_conta, entrar

A07 = (-67.8644, -9.9547)       # perto do Bloco A07 (dentro do campus)


def jpeg_com_gps(largura=40, altura=30):
    """JPEG mínimo com um APP1 EXIF que diz GPS (o conteúdo não precisa ser uma foto de verdade)."""
    exif = b'Exif\x00\x00' + b'II*\x00' + b'GPSLatitude=-9.9547;GPSLongitude=-67.8644' + b'\x00' * 8
    app1 = b'\xff\xe1' + struct.pack('>H', len(exif) + 2) + exif
    sof = b'\xff\xc0' + struct.pack('>HBHHB', 11, 8, altura, largura, 1) + b'\x01\x11\x00'
    sos = b'\xff\xda' + struct.pack('>H', 8) + b'\x01\x01\x00\x00\x3f\x00'
    return b'\xff\xd8' + app1 + sof + sos + b'\x12\x34\x56\x78' * 10 + b'\xff\xd9'


def _relator(app, cliente, email='aluna@sou.ufac.br'):
    with app.app_context():
        import db
        t = db.agora_iso()
        rid = db.executar('INSERT INTO relator (email, criado_em, confirmado_em) VALUES (?, ?, ?)', (email, t, t)).lastrowid
    with cliente.session_transaction() as s:
        s['relator'] = rid
    return rid


def _reportar(cliente, **campos):
    dados = dict(CSRF, categoria='goteira', lon='%.6f' % A07[0], lat='%.6f' % A07[1], origem_lugar='mapa', descricao='Goteira na porta')
    dados.update(campos)
    return cliente.post('/ocorrencias/nova', data=dados, content_type='multipart/form-data')


def _linha(app, protocolo=None):
    with app.app_context():
        import db
        if protocolo:
            return dict(db.um('SELECT * FROM ocorrencia WHERE protocolo = ?', (protocolo,)))
        return dict(db.um('SELECT * FROM ocorrencia ORDER BY id DESC LIMIT 1'))


def _envelhecer(app, oid, horas):
    """Volta a criação (e o "público desde") da ocorrência no tempo."""
    with app.app_context():
        import db
        o = db.um('SELECT * FROM ocorrencia WHERE id = ?', (oid,))
        t = config.agora() - timedelta(hours=horas)
        atraso = timedelta(hours=ocorrencias.ATRASO_SEGURANCA_H) if o['grupo'] == 'seguranca' else timedelta(0)
        db.executar('UPDATE ocorrencia SET criado_em = ?, publica_desde = ? WHERE id = ?',
                    (t.isoformat(timespec='seconds'), (t + atraso).isoformat(timespec='seconds'), oid))


# ============================================================================== quem reporta
def test_estrutura_pede_email_da_ufac_confirmado(app, cliente):
    r = _reportar(cliente)
    assert r.status_code == 400 and 'confirme antes o seu e-mail da UFAC' in r.get_data(as_text=True)
    assert cliente.post('/ocorrencias/entrar', data=dict(CSRF, email='fulano@gmail.com')).status_code == 400
    r = cliente.post('/ocorrencias/entrar', data=dict(CSRF, email='Aluna@Sou.UFAC.br', proximo='/ocorrencias/nova?categoria=goteira'))
    assert r.status_code == 200 and 'link chega em instantes' in r.get_data(as_text=True)
    with app.app_context():
        import db
        msg = db.um("SELECT * FROM emails WHERE para = 'aluna@sou.ufac.br'")
        assert msg and 'confirme' in msg['assunto']
        token = re.search(r'/ocorrencias/confirmar/([\w-]+)', msg['texto']).group(1)
        assert db.um('SELECT token_hash FROM relator_link')['token_hash'] != token          # só o hash fica no banco
    # o GET não gasta o link (leitores de e-mail abrem links sozinhos)
    assert cliente.get('/ocorrencias/confirmar/%s' % token).status_code == 200
    r = cliente.post('/ocorrencias/confirmar/%s' % token, data=dict(CSRF, proximo='/ocorrencias/nova?categoria=goteira'))
    assert r.status_code == 302 and r.headers['Location'].endswith('/ocorrencias/nova?categoria=goteira')
    assert cliente.get('/ocorrencias/confirmar/%s' % token).status_code == 410                # uso único
    r = _reportar(cliente)
    assert r.status_code == 302 and '/ocorrencias/recebida/OC-' in r.headers['Location']
    o = _linha(app)
    assert o['grupo'] == 'estrutura' and o['relator_id'] and not o['anonima'] and o['situacao'] == 'nova'
    with app.app_context():
        import db
        assert db.um("SELECT 1 FROM emails WHERE para = 'aluna@sou.ufac.br' AND assunto LIKE '%recebemos%'")
        assert db.um("SELECT 1 FROM notificacao WHERE para_tipo = 'equipe' AND ocorrencia_id = ?", (o['id'],))
        assert db.um("SELECT 1 FROM auditoria WHERE acao = 'ocorrência recebida'")


def test_link_vencido_nao_vale(app, cliente):
    cliente.post('/ocorrencias/entrar', data=dict(CSRF, email='servidor@ufac.br'))
    with app.app_context():
        import db
        msg = db.um("SELECT texto FROM emails WHERE para = 'servidor@ufac.br'")['texto']
        db.executar("UPDATE relator_link SET expira_em = '2000-01-01T00:00:00-05:00'")
    token = re.search(r'/ocorrencias/confirmar/([\w-]+)', msg).group(1)
    r = cliente.post('/ocorrencias/confirmar/%s' % token, data=CSRF)
    assert r.status_code == 302 and '/ocorrencias/entrar' in r.headers['Location']
    with cliente.session_transaction() as s:
        assert 'relator' not in s


def test_validacao_do_lugar_do_texto_e_da_categoria(app, cliente):
    _relator(app, cliente)
    assert _reportar(cliente, categoria='nao-existe').status_code == 400
    r = _reportar(cliente, lon='-60.0', lat='-3.0')
    assert r.status_code == 400 and 'fora do campus' in r.get_data(as_text=True)
    r = _reportar(cliente, lon='', lat='')
    assert r.status_code == 400 and 'Diga onde é' in r.get_data(as_text=True)
    r = _reportar(cliente, descricao='me liga 68 99999-1234')
    assert r.status_code == 400 and 'telefones' in r.get_data(as_text=True)
    r = _reportar(cliente, descricao='x' * 501)
    assert r.status_code == 400
    r = _reportar(cliente, site='robô')                    # campo isca
    assert r.status_code == 302 and r.headers['Location'].endswith('/ocorrencias')
    # a sala do QR dá o lugar, o prédio e o andar
    r = _reportar(cliente, lon='', lat='', sala='jersey-nazareno-sala-2')
    assert r.status_code == 302
    o = _linha(app)
    assert o['origem_lugar'] == 'sala' and o['sala_chave'] == 'jersey-nazareno-sala-2' and o['local_chave'] == 'A07'


# ============================================================================== fotos
def test_fotos_validadas_pelo_conteudo_e_sem_metadados(app, cliente):
    _relator(app, cliente)
    r = _reportar(cliente, fotos=[(io.BytesIO(b'%PDF-1.4 nao e foto'), 'foto.jpg')])
    assert r.status_code == 400 and 'JPEG, PNG ou WebP' in r.get_data(as_text=True)
    r = _reportar(cliente, fotos=[(io.BytesIO(jpeg_com_gps()), 'f%d.jpg' % i) for i in range(4)])
    assert r.status_code == 400 and 'No máximo 3 fotos' in r.get_data(as_text=True)
    grande = jpeg_com_gps() + b'\x00' * (ocorrencias.MAX_FOTO_BYTES + 10)
    assert _reportar(cliente, fotos=[(io.BytesIO(grande), 'g.jpg')]).status_code == 400
    r = _reportar(cliente, fotos=[(io.BytesIO(jpeg_com_gps()), 'a.jpg'), (io.BytesIO(jpeg_com_gps(80, 60)), 'b.jpg')])
    assert r.status_code == 302
    o = _linha(app)
    pasta = ocorrencias_pasta(app)
    with app.app_context():
        import db
        fotos = db.todos('SELECT * FROM ocorrencia_foto WHERE ocorrencia_id = ?', (o['id'],))
    assert len(fotos) == 2 and {f['largura'] for f in fotos} == {40, 80}
    for f in fotos:
        conteudo = (pasta / f['arquivo']).read_bytes()
        assert b'GPSLatitude' not in conteudo and b'Exif' not in conteudo and conteudo[:2] == b'\xff\xd8'
        assert 'static' not in str(pasta / f['arquivo'])
    # quem reportou vê a própria foto; outra pessoa, não; a equipe vê pela rota dela
    assert cliente.get('/ocorrencias/foto/%s' % fotos[0]['arquivo']).status_code == 200
    outro = app.test_client()
    assert outro.get('/ocorrencias/foto/%s' % fotos[0]['arquivo']).status_code == 404
    r = cliente.get('/ocorrencias/foto/%s' % fotos[0]['arquivo'])
    assert r.headers['Content-Security-Policy'].startswith("default-src 'none'") and r.headers['X-Content-Type-Options'] == 'nosniff'


def ocorrencias_pasta(app):
    from pathlib import Path
    return Path(app.config['DATA_DIR']) / 'ocorrencias'


def test_limite_de_reportes_por_hora(app, cliente):
    _relator(app, cliente)
    for _ in range(6):
        assert _reportar(cliente).status_code == 302
    assert _reportar(cliente).status_code == 429


# ============================================================================== segurança e privacidade
def test_seguranca_anonima_com_codigo_e_area_aproximada_depois_do_atraso(app, cliente):
    r = cliente.get('/ocorrencias/nova?categoria=furto_roubo')
    html = r.get_data(as_text=True)
    assert 'tel:190' in html and 'tel:193' in html and 'tel:192' in html and 'a confirmar' in html
    r = _reportar(cliente, categoria='furto_roubo', anonima='1', descricao='levaram meu celular')
    assert r.status_code == 302
    o = _linha(app)
    assert o['anonima'] == 1 and o['relator_id'] is None and o['acompanhamento_hash']
    with cliente.session_transaction() as s:
        codigo = s['acompanhar']['codigo']
    # a página da ocorrência de segurança só existe para quem reportou (pelo código)
    outro = app.test_client()
    assert outro.get('/ocorrencias/%s' % o['protocolo']).status_code == 404
    outro.environ_base.update({'REMOTE_ADDR': '127.0.0.1'})
    with outro.session_transaction() as s:
        s['csrf'] = 'token-teste'
    assert outro.post('/ocorrencias/acompanhar', data=dict(CSRF, protocolo=o['protocolo'], codigo='ERRADO')).status_code == 400
    r = outro.post('/ocorrencias/acompanhar', data=dict(CSRF, protocolo=o['protocolo'], codigo=codigo))
    assert r.status_code == 302 and outro.get('/ocorrencias/%s' % o['protocolo']).status_code == 200
    # camada pública: nada antes do atraso; depois, só uma área aproximada, sem texto nem protocolo
    camada = cliente.get('/api/ocorrencias.json').get_json()
    assert camada['areas']['features'] == [] and camada['pontos']['features'] == []
    _envelhecer(app, o['id'], ocorrencias.ATRASO_SEGURANCA_H + 1)
    camada = cliente.get('/api/ocorrencias.json').get_json()
    texto = str(camada)
    assert len(camada['areas']['features']) == 1 and camada['pontos']['features'] == []
    assert o['protocolo'] not in texto and 'celular' not in texto and 'relator' not in texto
    centro = camada['areas']['features'][0]['properties']['centro']
    import geo
    assert geo.distancia(tuple(centro), (o['lon'], o['lat'])) > 1        # não é o ponto exato
    assert geo.distancia(tuple(centro), (o['lon'], o['lat'])) <= ocorrencias.CELULA_M


def test_assedio_nunca_vai_ao_mapa_publico_e_mostra_o_180(app, cliente):
    assert 'tel:180' in cliente.get('/ocorrencias/nova?categoria=assedio').get_data(as_text=True)
    assert _reportar(cliente, categoria='assedio', anonima='1', descricao='').status_code == 302
    o = _linha(app)
    _envelhecer(app, o['id'], 10)
    camada = cliente.get('/api/ocorrencias.json').get_json()
    assert camada['areas']['features'] == [] and camada['pontos']['features'] == []


def test_estrutura_aparece_como_ponto_sem_texto_e_vence_pela_categoria(app, cliente):
    _relator(app, cliente)
    _reportar(cliente, categoria='limpeza', descricao='lixeira cheia no corredor')
    o = _linha(app)
    camada = cliente.get('/api/ocorrencias.json').get_json()
    p = camada['pontos']['features'][0]['properties']
    assert p['protocolo'] == o['protocolo'] and p['nome'] == 'Limpeza' and 'lixeira' not in str(camada)
    assert 'aluna@' not in str(camada)
    with app.app_context():
        import db
        db.executar("UPDATE ocorrencia SET expira_em = '2000-01-01T00:00:00-05:00' WHERE id = ?", (o['id'],))
    assert cliente.get('/api/ocorrencias.json').get_json()['pontos']['features'] == []


def test_votos_mais_um_e_tres_ja_resolvido_fecham(app, cliente):
    _relator(app, cliente)
    _reportar(cliente)
    o = _linha(app)
    url = '/ocorrencias/%s/voto' % o['protocolo']
    assert cliente.post(url, data=dict(CSRF, tipo='confirma')).status_code == 302
    cliente.post(url, data=dict(CSRF, tipo='confirma'))                    # repetido: não conta
    o2 = _linha(app, o['protocolo'])
    assert o2['confirmacoes'] == 1 and o2['expira_em'] >= o['expira_em']
    for i in range(3):
        c = app.test_client()
        with c.session_transaction() as s:
            s['csrf'] = 'token-teste'
        r = c.post(url, data=dict(CSRF, tipo='resolvido'), headers={'Accept': 'application/json'})
        assert r.status_code == 200
    assert _linha(app, o['protocolo'])['situacao'] == 'resolvida'
    with app.app_context():
        import db
        assert db.um("SELECT 1 FROM notificacao WHERE para_tipo = 'relator' AND texto LIKE '%Resolvida%'")
    assert cliente.post(url, data=dict(CSRF, tipo='xx')).status_code == 400


def test_seguranca_nao_aceita_votos_do_publico(app, cliente):
    _reportar(cliente, categoria='briga', anonima='1')
    o = _linha(app)
    cliente.post('/ocorrencias/%s/voto' % o['protocolo'], data=dict(CSRF, tipo='resolvido'))
    assert _linha(app, o['protocolo'])['votos_resolvido'] == 0


# ============================================================================== fila da equipe
def test_fila_pede_login_e_segura_os_detalhes_de_seguranca(app, cliente):
    _relator(app, cliente)
    _reportar(cliente, fotos=[(io.BytesIO(jpeg_com_gps()), 'a.jpg')])
    estrutura = _linha(app)
    anon = app.test_client()
    with anon.session_transaction() as s:
        s['csrf'] = 'token-teste'
    _reportar(anon, categoria='furto_roubo', anonima='1', descricao='texto sensível de segurança',
              fotos=[(io.BytesIO(jpeg_com_gps()), 'b.jpg')])
    seg = _linha(app)
    fora = app.test_client()
    fora.environ_base.update(FORA)
    assert fora.get('/equipe/ocorrencias/').status_code == 302
    criar_conta(app, 'campo@ufac.br', 'equipe')
    criar_conta(app, 'coord@ufac.br', 'admin')
    criar_conta(app, 'leitor@ufac.br', 'leitura')
    eq = entrar(app, 'campo@ufac.br')
    html = eq.get('/equipe/ocorrencias/').get_data(as_text=True)
    assert estrutura['protocolo'] in html and seg['protocolo'] in html and 'texto sensível' not in html
    det = eq.get('/equipe/ocorrencias/%d' % seg['id']).get_data(as_text=True)
    assert 'só para a coordenação' in det and 'texto sensível' not in det
    with app.app_context():
        import db
        foto_seg = db.um('SELECT arquivo FROM ocorrencia_foto WHERE ocorrencia_id = ?', (seg['id'],))['arquivo']
    assert eq.get('/equipe/ocorrencias/foto/%s' % foto_seg).status_code == 404
    assert eq.post('/equipe/ocorrencias/%d/situacao' % seg['id'], data=dict(CSRF, situacao='em_analise')).status_code == 403
    adm = entrar(app, 'coord@ufac.br')
    det = adm.get('/equipe/ocorrencias/%d' % seg['id']).get_data(as_text=True)
    assert 'texto sensível de segurança' in det
    assert adm.get('/equipe/ocorrencias/foto/%s' % foto_seg).status_code == 200
    # leitura vê a fila, mas não trata
    leitor = entrar(app, 'leitor@ufac.br')
    assert leitor.get('/equipe/ocorrencias/').status_code == 200
    assert leitor.post('/equipe/ocorrencias/%d/situacao' % estrutura['id'], data=dict(CSRF, situacao='em_analise')).status_code == 403
    # o mapa da equipe não entrega o ponto exato de segurança para quem não tem a permissão
    pontos = {f['properties']['id']: f['geometry']['coordinates'] for f in eq.get('/equipe/ocorrencias/mapa.json').get_json()['features']}
    assert pontos[seg['id']] != [round(seg['lon'], 6), round(seg['lat'], 6)]
    assert pontos[estrutura['id']] == [round(estrutura['lon'], 6), round(estrutura['lat'], 6)]


def test_fluxo_da_equipe_situacao_setor_nota_email_e_auditoria(app, cliente):
    _relator(app, cliente)
    _reportar(cliente)
    o = _linha(app)
    criar_conta(app, 'campo@ufac.br', 'equipe')
    eq = entrar(app, 'campo@ufac.br')
    assert eq.post('/equipe/ocorrencias/%d/situacao' % o['id'], data=dict(CSRF, situacao='em_analise', nota='Vamos olhar amanhã',
                                                                          avisar='1')).status_code == 302
    assert eq.post('/equipe/ocorrencias/%d/setor' % o['id'], data=dict(CSRF, setor='prefcam', responsavel='Manutenção',
                                                                       avisar='1')).status_code == 302
    assert eq.post('/equipe/ocorrencias/%d/nota' % o['id'], data=dict(CSRF, texto='Ligar para a PREFCAM')).status_code == 302
    assert eq.post('/equipe/ocorrencias/%d/setor' % o['id'], data=dict(CSRF, setor='xx')).status_code == 400
    o2 = _linha(app, o['protocolo'])
    assert o2['situacao'] == 'encaminhada' and o2['setor'] == 'prefcam'
    with app.app_context():
        import db
        eventos = [(e['tipo'], e['para'], e['interno']) for e in db.todos('SELECT * FROM ocorrencia_evento WHERE ocorrencia_id = ? ORDER BY id',
                                                                          (o['id'],))]
        assert ('situacao', 'em_analise', 0) in eventos and ('setor', 'prefcam', 1) in eventos and ('situacao', 'encaminhada', 0) in eventos
        assert ('nota', '', 1) in eventos
        emails_ = [m['assunto'] for m in db.todos("SELECT assunto FROM emails WHERE para = 'aluna@sou.ufac.br'")]
        assert any('em análise' in a for a in emails_) and any('encaminhada' in a for a in emails_)
        acoes = {r['acao'] for r in db.todos("SELECT acao FROM auditoria WHERE categoria = 'ocorrencia'")}
        assert {'ocorrência: situação', 'ocorrência: setor', 'ocorrência: nota interna'} <= acoes
    # quem reportou vê a linha do tempo pública (sem a nota interna) e a novidade em "Minhas ocorrências"
    pub = cliente.get('/ocorrencias/%s' % o['protocolo']).get_data(as_text=True)
    assert 'Vamos olhar amanhã' in pub and 'Ligar para a PREFCAM' not in pub
    minhas = cliente.get('/ocorrencias/minhas').get_data(as_text=True)
    assert 'novidade' in minhas and o['protocolo'] in minhas


def test_csv_sem_email_e_com_seguranca_aproximada(app, cliente):
    _relator(app, cliente)
    _reportar(cliente)
    anon = app.test_client()
    with anon.session_transaction() as s:
        s['csrf'] = 'token-teste'
    _reportar(anon, categoria='pessoa_suspeita', anonima='1', lon='-67.866123', lat='-9.955321')
    seg = _linha(app)
    criar_conta(app, 'coord@ufac.br', 'admin')
    adm = entrar(app, 'coord@ufac.br')
    r = adm.get('/equipe/ocorrencias/exportar.csv?situacao=todas')
    texto = r.get_data(as_text=True)
    assert r.status_code == 200 and 'text/csv' in r.headers['Content-Type'] and texto.count('\n') == 3
    assert 'aluna@' not in texto and '%.6f' % seg['lon'] not in texto
    with app.app_context():
        import db
        assert db.um("SELECT 1 FROM auditoria WHERE categoria = 'exportacao' AND acao LIKE 'ocorrências exportadas%'")


# ============================================================================== retenção
def test_limpeza_anonimiza_apaga_fotos_e_textos_vencidos(app, cliente):
    _relator(app, cliente)
    _reportar(cliente, fotos=[(io.BytesIO(jpeg_com_gps()), 'a.jpg')])
    est = _linha(app)
    anon = app.test_client()
    with anon.session_transaction() as s:
        s['csrf'] = 'token-teste'
    _reportar(anon, categoria='furto_roubo', anonima='1', descricao='detalhe de segurança')
    seg = _linha(app)
    velho = (config.agora() - timedelta(days=200)).isoformat(timespec='seconds')
    with app.app_context():
        import db
        db.executar("UPDATE ocorrencia SET situacao = 'resolvida', fechado_em = ?", (velho,))
        db.executar('UPDATE relator SET ultimo_uso_em = ?, criado_em = ?', (velho, velho))
        arquivo = db.um('SELECT arquivo FROM ocorrencia_foto')['arquivo']
        import rotinas
        resumo = rotinas.r_limpeza()
        assert 'ocorrencias_anonimizadas: 1' in resumo and 'fotos_apagadas: 1' in resumo and 'textos_seguranca: 1' in resumo
        assert db.um('SELECT relator_id FROM ocorrencia WHERE id = ?', (est['id'],))['relator_id'] is None
        assert db.um('SELECT descricao FROM ocorrencia WHERE id = ?', (seg['id'],))['descricao'] == ''
        assert db.um('SELECT descricao FROM ocorrencia WHERE id = ?', (est['id'],))['descricao'] == 'Goteira na porta'
        assert db.um('SELECT COUNT(*) AS n FROM relator')['n'] == 0
        assert not (ocorrencias_pasta(app) / arquivo).exists()
        # rodar de novo não muda nada
        assert 'ocorrencias_anonimizadas: 0' in rotinas.r_limpeza()


# ============================================================================== cabeçalhos e páginas
def test_cabecalhos_do_formulario_e_paginas_publicas(app, cliente):
    r = cliente.get('/ocorrencias/nova')
    assert r.status_code == 200
    csp = r.headers['Content-Security-Policy']
    assert "img-src 'self' data: blob:" in csp and "script-src 'self'" in csp and 'unsafe' not in csp
    assert 'geolocation=(self)' in r.headers['Permissions-Policy'] and 'camera=()' in r.headers['Permissions-Policy']
    assert 'no-store' in r.headers['Cache-Control']
    inicio = cliente.get('/ocorrencias')
    assert inicio.status_code == 200 and 'blob:' not in inicio.headers['Content-Security-Policy']
    assert 'geolocation=()' in inicio.headers['Permissions-Policy']
    assert cliente.get('/ocorrencias/OC-2026-99999').status_code == 404
    assert cliente.get('/ocorrencias/minhas').status_code == 302


def test_persona_estudante_da_demonstracao(tmp_path, limpar_ambiente):
    import shutil

    import demonstracao
    from app import create_app
    from conftest import DADOS
    dados = tmp_path / 'data'
    dados.mkdir()
    for nome in demonstracao.EXTRATOS:
        if (DADOS / nome).is_file():
            shutil.copy(DADOS / nome, dados / nome)
    cfg = {'AMBIENTE': 'demonstracao', 'DATA_DIR': str(dados), 'DB_PATH': str(tmp_path / 'demo.db'), 'SECRET_KEY': 'k' * 40,
           'EMAIL_MODO': 'arquivo', 'HOST': '127.0.0.1', 'TESTING': True}
    demonstracao.montar(dict(cfg), novo=True, avisar=lambda t: None)
    app = create_app(dict(cfg))
    c = app.test_client()
    c.environ_base.update({'REMOTE_ADDR': '127.0.0.1'})
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    assert 'Estudante' in c.get('/demonstracao').get_data(as_text=True)
    r = c.post('/demonstracao/trocar', data=dict(CSRF, persona='estudante'))
    assert r.status_code == 302 and r.headers['Location'].endswith('/ocorrencias/nova')
    html = c.get('/ocorrencias/nova').get_data(as_text=True)
    assert 'estudante@demonstracao.example.org' in html and 'Demonstração · Estudante' in html
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    assert _reportar(c).status_code == 302
    # a fila da demonstração tem ocorrências em todas as situações, com a marca
    with app.app_context():
        import db
        assert {r['situacao'] for r in db.todos('SELECT situacao FROM ocorrencia')} == {'nova', 'em_analise', 'encaminhada', 'resolvida'}
        assert all('Demonstração LASI' in r['descricao'] for r in db.todos('SELECT descricao FROM ocorrencia WHERE descricao != ?',
                                                                            ('Goteira na porta',)))


# ============================================================================== fora do Git, da imagem Docker e do cache do PWA
def _regras_ignorar(nome):
    from conftest import PASTA
    return [l.strip() for l in (PASTA / nome).read_text(encoding='utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')]


def _ignorado(regras, caminho):
    """Regras de pasta a partir da raiz ('data/x/'), que valem igual no .gitignore e no .dockerignore."""
    return any(r.endswith('/') and '*' not in r and caminho.startswith(r.lstrip('/')) for r in regras)


def test_fotos_das_ocorrencias_e_outros_envios_ficam_fora_do_git_e_da_imagem(app):
    """Onde o app grava o que as pessoas enviam (fotos das ocorrências, vídeos de pessoa do guia 3D, termos assinados,
    gravações, fotos dos pontos e dos bens, fundos das plantas): tudo fora do Git e da imagem Docker (dados pessoais)."""
    from pathlib import Path

    import historias
    import holograma
    import interior_equipe
    import operacao
    import pontos
    dados = Path(app.config['DATA_DIR']).resolve()
    with app.app_context():
        gravados = {'foto de ocorrência': ocorrencias.pasta_fotos(), 'vídeo de pessoa do guia 3D': holograma.pasta_videos(),
                    'termo assinado': historias.pasta('termos'), 'gravação ou foto de história': historias.pasta('historias'),
                    'foto de bem': historias.pasta('patrimonio'), 'envio pela metade': historias.pasta('tmp'),
                    'foto de ponto': pontos.pasta_fotos(), 'fundo de planta': interior_equipe.pasta_fundos()}
    caminhos = {k: 'data/%s/%s.bin' % (p.resolve().relative_to(dados).as_posix(), 'a' * 32) for k, p in gravados.items()}
    caminhos.update({'backup de %s' % rel: 'data/%s/x.bin' % rel for rel in operacao.PASTAS_ARQUIVOS})
    assert caminhos['foto de ocorrência'].startswith('data/ocorrencias/')
    assert caminhos['vídeo de pessoa do guia 3D'].startswith('data/uploads/holograma/')
    for nome in ('.gitignore', '.dockerignore'):
        regras = _regras_ignorar(nome)
        assert 'data/ocorrencias/' in regras, nome
        soltos = sorted(k for k, c in caminhos.items() if not _ignorado(regras, c))
        assert not soltos, '%s não cobre: %s' % (nome, soltos)


def _fora_do_cache_do_sw():
    """As expressões do sw.js que tiram um endereço do cache: NUNCA e os ouvintes que param o fetch antes do cache
    (stopImmediatePropagation). São expressões simples, que valem igual em JavaScript e em Python."""
    from conftest import PASTA
    js = (PASTA / 'static' / 'js' / 'sw.js').read_text(encoding='utf-8')
    nunca = re.search(r'var NUNCA = /(.+?)/;', js).group(1)
    paradas = re.findall(r'if \(/(.+?)/\.test\(new URL\(ev\.request\.url\)\.pathname\)\) \{ ev\.stopImmediatePropagation\(\); \}', js)
    assert len(paradas) >= 2, 'os ouvintes das gravações (pacote C) e do vídeo do guia 3D sumiram do sw.js'
    assert 'tirarDoCache' in js                     # cópias guardadas por uma versão anterior saem na ativação
    regras = [re.compile(p) for p in [nunca] + paradas]
    return lambda caminho: any(r.search(caminho) for r in regras)


def test_service_worker_nao_guarda_fotos_nem_envios_nem_telas_de_quem_reporta(app):
    """No celular, o PWA não guarda as fotos das ocorrências, o formulário com o envio das fotos, a tela de recebida (com
    o código de acompanhamento), as ocorrências da pessoa e os links de uso único, nem os envios e arquivos da equipe.
    As páginas públicas continuam com a cópia para o sinal fraco."""
    fora = _fora_do_cache_do_sw()
    valores = {'arquivo': 'a' * 32 + '.jpg', 'protocolo': 'OC-2026-00001', 'token': 'abc-123', 'tipo': 'local', 'chave': 'a07'}
    exemplos = {r.endpoint: re.sub(r'<(?:[^:>]+:)?([^>]+)>', lambda m: valores.get(m.group(1), '1'), r.rule) for r in app.url_map.iter_rules()}
    publicas = {'ocorrencias.inicio', 'ocorrencias.api_publica'}
    privadas = {ep: c for ep, c in exemplos.items() if ep.startswith(('ocorrencias.', 'ocorrencias_equipe.')) and ep not in publicas}
    assert {'ocorrencias.foto', 'ocorrencias.nova', 'ocorrencias.recebida', 'ocorrencias.ver', 'ocorrencias.minhas',
            'ocorrencias.confirmar', 'ocorrencias.entrar', 'ocorrencias.acompanhar', 'ocorrencias_equipe.foto_equipe'} <= set(privadas)
    assert sorted(c for c in privadas.values() if not fora(c)) == []
    # toda rota que recebe arquivo fica na área da equipe ou nas ocorrências; arquivos de pessoas: fora do cache
    envios = [c for ep, c in exemplos.items() if any(m in c for m in ('/envio', '/video', '/foto', '/audio', '/fundo', '/importar', '/assinar'))]
    assert envios and sorted(c for c in envios if not fora(c) and not c.startswith('/campus/foto/')) == []
    for c in ('/historia/1/midia/1', '/holograma/video/1', '/equipe/holograma/1/video/envio', '/equipe/ocorrencias/foto/%s' % valores['arquivo']):
        assert fora(c), c
    for c in ('/', '/ocorrencias', '/api/ocorrencias.json', '/api/mapa.json', '/vista', '/static/js/app.js', '/offline'):
        assert not fora(c), c
