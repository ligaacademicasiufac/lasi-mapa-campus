"""Registros (aprovações, K8, K9, K11, K12), lista de exclusões, rotas conferidas, dicionário, indicadores, K5 e PWA."""
from io import BytesIO
from pathlib import Path

import config
from conftest import CSRF, criar_conta, entrar

SENHA = 'senha-bem-comprida-1'
HOJE = config.hoje().isoformat()


def test_registros_alimentam_k8_k9_k11_k12(cliente, app, base):
    cliente.post('/equipe/registros/reuniao', data=dict(CSRF, data=HOJE, setores='PREFCAM e PROGRAD', usou_painel='1', ata_referencia='Ata 3'))
    cliente.post('/equipe/registros/mapathon', data=dict(CSRF, data=HOJE, nome='Mapathon 1 #MapaUFAC', participantes='23', edicoes='410'))
    cliente.post('/equipe/registros/mapathon', data=dict(CSRF, data=HOJE, nome='Mapathon 2', participantes='19'))
    cliente.post('/equipe/registros/acessibilidade', data=dict(CSRF, data=HOJE, versao='2.0.0', itens_criticos='20', itens_criticos_atendidos='18'))
    r = cliente.post('/equipe/registros/acessibilidade', data=dict(CSRF, data=HOJE, itens_criticos='5', itens_criticos_atendidos='9'),
                     follow_redirects=True)
    assert 'não pode passar do total' in r.get_data(as_text=True)
    r = cliente.post('/equipe/registros/mapathon', data=dict(CSRF, data='2999-01-01', nome='Futuro', participantes='1'), follow_redirects=True)
    assert 'não pode ser no futuro' in r.get_data(as_text=True)
    with app.app_context():
        import indicadores
        v = indicadores.calcular(base)
    assert v['K9']['valor'] == 1 and v['K9']['ok'] is True
    assert v['K12']['valor'] == 42 and v['K12']['ok'] is True
    assert v['K8']['valor'] == 0.9 and v['K8']['ok'] is False
    assert v['K11']['valor'] == 0 and v['K11']['ok'] is True
    cliente.post('/equipe/registros/incidente', data=dict(CSRF, data=HOJE, descricao='Planilha com contagem exata enviada por engano.',
                                                         suspender='0'))
    with app.app_context():
        import indicadores
        assert indicadores.calcular(base)['K11']['valor'] == 1
    html = cliente.get('/equipe/indicadores').get_data(as_text=True)
    assert 'K12 · Comunidade' in html and '42' in html


def test_incidente_segue_os_passos_e_so_encerra_com_a_causa_corrigida(cliente, app):
    cliente.post('/equipe/registros/incidente', data=dict(CSRF, data=HOJE, descricao='Exportação do NTI veio com coluna de MAC.', suspender='1'))
    with app.app_context():
        import db
        i = db.um('SELECT * FROM incidente')
        import ocupacao
        assert ocupacao.estado_piloto()['estado'] == 'suspenso'
    r = cliente.post('/equipe/registros/incidente/%d' % i['id'], data=dict(CSRF, passo='encerrar'), follow_redirects=True)
    assert 'antes de encerrar' in r.get_data(as_text=True)
    for passo in ('avisados', 'encarregado', 'corrigido', 'encerrar'):
        cliente.post('/equipe/registros/incidente/%d' % i['id'], data=dict(CSRF, passo=passo))
    with app.app_context():
        import db
        i = db.um('SELECT * FROM incidente')
        assert i['situacao'] == 'encerrado' and i['coordenacao_nti_avisados_em'] and i['encarregado_comunicado_em']


def test_aprovacoes_do_piloto_so_com_papel_de_ocupacao(app):
    criar_conta(app, 'equipe@ufac.br', 'equipe')
    c = entrar(app, 'equipe@ufac.br', SENHA)
    r = c.post('/equipe/registros/aprovacao', data=dict(CSRF, tipo='ripd', data=HOJE, quem_aprovou='Procuradoria', referencia='SEI 1'))
    assert r.status_code == 403
    r = c.post('/equipe/registros/aprovacao', data=dict(CSRF, tipo='dicionario', data=HOJE, quem_aprovou='PREFCAM', referencia='Despacho SEI 2'),
               follow_redirects=True)
    assert 'Aprovação registrada' in r.get_data(as_text=True)
    html = app.test_client().get('/dados/dicionario').get_data(as_text=True)
    assert 'Aprovado por PREFCAM' in html and 'a validar' not in html


def test_dicionario_publico_sem_aprovacao_e_proposta(cliente):
    html = cliente.get('/dados/dicionario').get_data(as_text=True)
    assert 'Proposta da equipe LASI, a validar' in html and 'ocupacao_observada' in html
    csv = cliente.get('/dados/dicionario.csv').get_data(as_text=True)
    assert 'entidade;campo;descricao;valores_permitidos;quem_atualiza;obrigatorio' in csv


def test_exclusao_tira_o_predio_de_todo_o_publico(cliente, app):
    r = cliente.post('/equipe/exclusoes', data=dict(CSRF, acao='ocultar', local_chave='A06', motivo='teste de sala técnica'), follow_redirects=True)
    assert 'saiu do mapa' in r.get_data(as_text=True)
    assert cliente.get('/local/A06').status_code == 404
    mapa = cliente.get('/api/mapa.json').get_json()
    assert 'A06' not in {f['properties'].get('chave') for f in mapa['predios']['features']}
    assert 'A06' not in {r['chave'] for r in mapa['rotulos']}
    assert all(r['chave'] != 'A06' for r in cliente.get('/api/busca?q=a06').get_json()['resultados'])
    assert '"A06"' not in cliente.get('/dados/locais.geojson').get_data(as_text=True)
    assert 'Bloco A06' not in cliente.get('/lugares').get_data(as_text=True)
    assert 'value="local:A06"' not in cliente.get('/rota').get_data(as_text=True)
    assert 'coordenacao-sistemas-de-informacao' not in cliente.get('/dados/salas.csv').get_data(as_text=True)   # sala dentro do prédio
    html = cliente.get('/equipe/exclusoes').get_data(as_text=True)
    assert 'ainda não foi validada' in html
    cliente.post('/equipe/registros/aprovacao', data=dict(CSRF, tipo='exclusoes', data=HOJE, quem_aprovou='Segurança do campus (PREFCAM)',
                                                          referencia='e-mail de validação'))
    assert 'Validada por Segurança do campus' in cliente.get('/equipe/exclusoes').get_data(as_text=True)
    cliente.post('/equipe/exclusoes', data=dict(CSRF, acao='mostrar', local_chave='A06'))
    assert cliente.get('/local/A06').status_code == 200
    assert 'depois da última validação' in cliente.get('/equipe/exclusoes').get_data(as_text=True)


def test_rota_conferida_aparece_na_tela_de_rotas(app):
    criar_conta(app, 'equipe@ufac.br', 'equipe')
    c = entrar(app, 'equipe@ufac.br', SENHA)
    url = '/rota?de=local:A06&para=local:A07&sem_escadas=1'
    assert 'registrar a conferência desta rota' in c.get(url).get_data(as_text=True)
    c.post('/equipe/registros/rota', data=dict(CSRF, de='local:A06', para='local:A07', sem_escadas='1', data=HOJE,
                                               quem_conferiu='Projeto 3.2 e NAI', resultado='ok'))
    html = app.test_client().get(url).get_data(as_text=True)
    assert 'Rota conferida em campo' in html and 'Projeto 3.2 e NAI' in html


def test_lista_oficial_da_prefcam_vira_k1(cliente, app, base):
    csv = 'codigo;nome;centro\nA06;Bloco A06;CCET\nA07;Jersey Nazareno;CCET\nD02;Bloco D02;CCET\nZ99;Bloco que não existe;\n'
    r = cliente.post('/equipe/dados/blocos-oficiais', data=dict(CSRF, arquivo=(BytesIO(csv.encode()), 'lista.csv')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert '4 blocos da lista oficial importados' in r.get_data(as_text=True)
    with app.app_context():
        import indicadores
        k1 = indicadores.calcular(base)['K1']
    assert k1['aproximado'] is False and k1['num'] == 2 and k1['den'] == 4 and k1['faltam'] == ['D02', 'Z99']
    assert 'Blocos da lista da PREFCAM no mapa' in cliente.get('/equipe/').get_data(as_text=True)


def test_historico_mensal_dos_indicadores(cliente, app, base):
    with app.app_context():
        import indicadores
        assert indicadores.guardar_mes(base) == 12
    csv = cliente.get('/equipe/indicadores.csv').get_data(as_text=True)
    assert config.hoje().strftime('%Y-%m') + ';K2;Salas cadastradas' in csv


# ------------------------------------------------------------------ K5: acessos sem cookies
def test_k5_conta_visitas_sem_cookie_nem_ip(app):
    c = app.test_client()
    c.get('/', headers={'User-Agent': 'Mozilla/5.0'})
    c.get('/lugares', headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'http://localhost/'})      # navegação interna
    c.get('/sala/jersey-nazareno-sala-2?qr=Q0001', headers={'User-Agent': 'Mozilla/5.0'})
    c.get('/', headers={'User-Agent': 'Googlebot/2.1'})                                           # robô não conta
    c.get('/equipe/', headers={'User-Agent': 'Mozilla/5.0'})                                      # área da equipe não conta
    c.get('/api/mapa.json', headers={'User-Agent': 'Mozilla/5.0'})                                # API não conta
    with app.app_context():
        import db
        import uso
        colunas = [r[1] for r in db.obter().execute('PRAGMA table_info(acesso_diario)')]
        assert colunas == ['dia', 'pagina', 'visualizacoes', 'entradas']                           # nada de IP, cookie ou aparelho
        linhas = {r['pagina']: (r['visualizacoes'], r['entradas']) for r in db.todos('SELECT * FROM acesso_diario')}
        assert linhas == {'/': (1, 1), '/lugares': (1, 0), '/sala/jersey-nazareno-sala-2': (1, 1)}
        mes = uso.resumo_mes(config.hoje().strftime('%Y-%m'))
        assert mes['visualizacoes'] == 3 and mes['entradas'] == 2
    resp = c.get('/', headers={'User-Agent': 'Mozilla/5.0'})
    assert 'Set-Cookie' not in resp.headers                       # visitante comum não ganha cookie


# ------------------------------------------------------------------ PWA
def test_pwa_manifest_service_worker_e_offline(app):
    c = app.test_client()
    pasta = Path(app.static_folder)
    for nome in ('icones/icone-192.png', 'icones/icone-512.png', 'icones/icone-maskable-512.png'):
        assert (pasta / nome).read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
    m = c.get('/static/manifest.webmanifest')
    assert m.status_code == 200 and b'"display": "standalone"' in m.data
    sw = c.get('/sw.js')
    assert sw.status_code == 200 and sw.mimetype == 'application/javascript' and sw.headers['Service-Worker-Allowed'] == '/'
    assert config.VERSAO in sw.get_data(as_text=True) and '__VERSAO__' not in sw.get_data(as_text=True)
    assert c.get('/offline').status_code == 200
    html = c.get('/').get_data(as_text=True)
    assert 'rel="manifest"' in html and 'data-sw="/sw.js"' in html
