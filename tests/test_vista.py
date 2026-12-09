"""Pacote A (Mapa): vista do campus (MapLibre), alturas e categorias, estacionamentos, pesquisa, página do bloco e segurança."""
import json
import re
import shutil
import sqlite3
from pathlib import Path

import pytest

from conftest import CSRF, DADOS, FORA, LOCAL, criar_conta, entrar

EXTRAS = ('osm_extra.json', 'proppi_laboratorios.json')


@pytest.fixture
def app_vista(fabrica, pasta_dados):
    for nome in EXTRAS:
        shutil.copy(DADOS / nome, pasta_dados / nome)
    return fabrica()


@pytest.fixture
def cli(app_vista):
    c = app_vista.test_client()
    c.environ_base.update(LOCAL)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


def api(cli):
    r = cli.get('/api/vista.json')
    assert r.status_code == 200
    return r.get_json()


# ------------------------------------------------------------------------------------------- regras
def test_altura_segue_a_ordem_do_pedido():
    import vista
    assert vista.altura({'height': '7.5'})[:2] == (7.5, None)
    alt, andares, fonte, estimada = vista.altura({'building:levels': '2'})
    assert (alt, andares, estimada) == (6.0, 2, False) and 'building:levels' in fonte
    alt, andares, fonte, estimada = vista.altura({}, {'andares': 3})
    assert (alt, andares, estimada) == (9.0, 3, False) and 'levantamento' in fonte
    alt, andares, fonte, estimada = vista.altura({'building:levels': '0'})       # 0 andar no OSM não vale: estimada
    assert (alt, estimada) == (3.0, True) and fonte.startswith('altura estimada')
    assert vista.altura({'building': 'roof'})[3] is True                         # cobertura: altura simbólica


def test_categoria_mostra_de_onde_veio_e_a_equipe_vale_mais(app_vista):
    import vista
    from base import Local
    l = Local(chave='x', tipo='predio', nome_osm='Bloco Mestrado em Medicina')
    assert vista.categoria(l, {}) == ('pesquisa', 'nome no OSM ("mestrado")')
    assert vista.categoria(l, {'amenity': 'restaurant'})[0] == 'alimentacao'
    assert vista.categoria(l, {}, {'categoria': 'saude', 'atualizado_em': '2026-12-06T10:00:00-05:00'}) == \
        ('saude', 'definida pela equipe em 2026-12-06')
    so_bloco = Local(chave='y', tipo='predio', nome_osm='Bloco C02 - Antiga Casa de Força')
    assert vista.categoria(so_bloco, {}) == ('outros', 'sem informação nas fontes')      # "Bloco" sozinho não diz nada
    assert vista.categoria(so_bloco, {}, nurca=True)[0] == 'ensino'
    oficial = Local(chave='z', tipo='predio', oficiais=[{'titulo': 'Bloco Elias Mansour', 'conteudo': 'prefcam, prefeitura do campus',
                                                         'categoria': 'Administrativo'}])
    assert vista.categoria(oficial, {})[0] == 'administracao'


def test_referencia_legal_das_vagas():
    import vista
    assert vista.referencia_legal(None) is None and vista.referencia_legal(0) is None
    assert vista.referencia_legal(10) == {'pcd': 1, 'idosos': 1}       # 2% com no mínimo 1; 5% arredondado para cima
    assert vista.referencia_legal(50) == {'pcd': 1, 'idosos': 3}
    assert vista.referencia_legal(120) == {'pcd': 3, 'idosos': 6}


# ------------------------------------------------------------------------------------------- vista e API
def test_api_da_vista_tem_so_dados_do_campus(cli):
    d = api(cli)
    c = d['camadas']
    assert len(c['predios']['features']) == 119 and len(c['estacionamentos']['features']) == 14
    assert len(c['arvores']['features']) == 54 and len(c['corredores']['features']) == 12
    # máscara: um retângulo em volta com o contorno do campus como buraco
    mascara = c['mascara']['features'][0]['geometry']['coordinates']
    assert len(mascara) == 1 + len(c['campus']['features'][0]['geometry']['coordinates'][0][:1])
    assert mascara[1] == c['campus']['features'][0]['geometry']['coordinates'][0] or list(reversed(mascara[1])) == \
        c['campus']['features'][0]['geometry']['coordinates'][0]
    texto = json.dumps(d)
    assert 'tile.openstreetmap' not in texto and d['ortofoto'] is None          # nada de tiles de fora
    assert [x['chave'] for x in d['categorias']] == ['ensino', 'pesquisa', 'administracao', 'servicos', 'alimentacao', 'esporte',
                                                     'saude', 'outros']
    estimadas = [f for f in c['predios']['features'] if f['properties']['estimada']]
    assert len(estimadas) == d['estimadas'] and len(estimadas) >= 110
    geografia = next(f for f in c['predios']['features'] if f['properties']['nome'] == 'Bloco de geografia')
    assert geografia['properties']['altura'] == 3.0 and geografia['properties']['estimada'] is False
    florestal = next(f for f in c['predios']['features'] if f['properties']['nome'] == 'Engenharia Florestal')
    assert florestal['properties']['altura'] == 6.0                           # building:levels=2 no OSM
    entrada = next(p for p in d['presets'] if p['id'] == 'entrada')
    assert 'Pórtico de Entrada' in entrada['fonte']
    assert {r['codigo'] for r in d['rotulos']} >= {'A06', 'A07', 'B05'}


def test_vista_funciona_sem_o_extrato_ampliado(app):
    """Sem data/osm_extra.json (antes da primeira coleta), a vista usa o extrato principal."""
    c = app.test_client()
    r = c.get('/api/vista.json')
    assert r.status_code == 200 and len(r.get_json()['camadas']['predios']['features']) == 119
    assert c.get('/vista').status_code == 200 and c.get('/vista/lista').status_code == 200
    assert 'python coletar.py osm_extra' in c.get('/dados').get_data(as_text=True)
    html = c.get('/pesquisa').get_data(as_text=True)
    assert 'LABVIRPA' not in html and 'Mapa oficial da UFAC' in html              # sem a lista da PROPPI: só as outras fontes


@pytest.mark.parametrize('url', ['/vista', '/vista?modo=aerea', '/vista/lista', '/estacionamentos', '/pesquisa', '/campus',
                                 '/campus?grupo=convivencia', '/campus?tipo=assento', '/vista/painel?predio=A06',
                                 '/vista/painel?estacionamento=way/592429247', '/vista/painel?ponto=osm:node/6466580444'])
def test_paginas_publicas_do_pacote_a_abrem(cli, url):
    r = cli.get(url)
    assert r.status_code == 200, url
    assert 'cdn' not in r.get_data(as_text=True).lower() or url.startswith('/vista/painel')


def test_painel_do_predio_salas_pesquisa_e_estacionamento(cli):
    html = cli.get('/vista/painel?predio=A06').get_data(as_text=True)
    assert 'Bloco A06' in html and 'Salas por andar' in html and 'Como chegar' in html
    assert 'Laboratórios Sistemas de Informação' in html and 'a conferir' in html
    assert 'Estacionar perto' in html and 'altura estimada' in html
    assert cli.get('/vista/painel?predio=nao-existe').status_code == 404
    assert cli.get('/vista/painel?estacionamento=way/1').status_code == 404
    assert cli.get('/vista/painel?estacionamento=../../etc').status_code == 404


def test_pagina_de_dados_cita_as_fontes_do_pacote_a(cli):
    html = cli.get('/dados').get_data(as_text=True)
    assert '1 consulta à Overpass API em 06/12/2026' in html and 'Lista de laboratórios multiusuário da PROPPI' in html
    assert 'OpenAerialMap' in html


def test_lista_em_texto_tem_a_mesma_informacao(cli):
    # rodada 5 (BRIEF_SIMPLES A.3): 10 prédios por categoria e "Mostrar todos (N)"; com ?todas=1 (sem JavaScript), a lista inteira
    curta = cli.get('/vista/lista').get_data(as_text=True)
    assert 'class="mostrar-todas"' in curta and 'todas=1' in curta
    html = cli.get('/vista/lista?todas=1').get_data(as_text=True)
    assert 'class="mostrar-todas"' not in html
    for trecho in ('Bloco A06 - Sistemas da Informação', 'Bloco B05 - Restaurante Universitário', 'estimada', 'Estacionamento G',
                   'Categoria vem de', 'Pórtico de Entrada'):
        assert trecho in html, trecho


def test_csp_e_permissions_policy_por_rota(fabrica, pasta_dados):
    for nome in EXTRAS:
        shutil.copy(DADOS / nome, pasta_dados / nome)
    c = fabrica().test_client()
    r = c.get('/vista')
    csp = r.headers['Content-Security-Policy']
    assert "worker-src 'self'" in csp and 'unsafe-eval' not in csp and 'blob:' not in csp and 'unsafe-inline' not in csp
    # mapa 3D (07/12/2026): a vista usa a localização só no botão "Banheiro perto"; câmera continua bloqueada
    assert 'geolocation=(self)' in r.headers['Permissions-Policy'] and 'camera=()' in r.headers['Permissions-Policy']
    assert 'geolocation=()' in c.get('/lugares').headers['Permissions-Policy']
    html = r.get_data(as_text=True)
    assert 'vendor/maplibre/maplibre-gl-csp.js' in html and 'maplibre-gl-csp-worker.js' in html
    # com a foto aérea configurada, só a origem dela entra, e só nas páginas da vista
    c2 = fabrica(ORTOFOTO_URL='https://fotos.exemplo.org/campus/{z}/{x}/{y}.png', ORTOFOTO_ATRIBUICAO='Drone LASI 2027').test_client()
    csp2 = c2.get('/vista').headers['Content-Security-Policy']
    assert 'https://fotos.exemplo.org' in csp2.split('img-src', 1)[1].split(';')[0]
    assert 'https://fotos.exemplo.org' in csp2.split('connect-src', 1)[1].split(';')[0]
    assert 'fotos.exemplo.org' not in c2.get('/lugares').headers['Content-Security-Policy']
    assert c2.get('/api/vista.json').get_json()['ortofoto']['atribuicao'] == 'Drone LASI 2027'
    # formulário de ponto da equipe: localização liberada (botão do GPS)
    assert 'geolocation=(self)' in c2.get('/equipe/pontos/novo', environ_base=LOCAL).headers['Permissions-Policy']


def test_lista_de_exclusoes_some_da_vista_e_da_busca(app_vista, cli):
    with app_vista.app_context():
        import db
        db.executar("INSERT INTO local_oculto (local_chave, motivo, criado_em) VALUES ('A06', 'segurança', '2026-12-06T10:00:00-05:00')")
    d = api(cli)
    assert not [f for f in d['camadas']['predios']['features'] if f['properties']['chave'] == 'A06']
    assert 'A06' not in {r['chave'] for r in d['rotulos']}
    assert cli.get('/vista/painel?predio=A06').status_code == 404
    assert 'Sistemas da Informação' not in cli.get('/vista/lista').get_data(as_text=True)


# ------------------------------------------------------------------------------------------- estacionamentos
def test_levantamento_do_estacionamento_e_referencia_legal(app_vista, cli):
    url = '/equipe/vista/estacionamento/way/592429247'
    assert cli.get(url).status_code == 200
    r = cli.post(url, data=dict(CSRF, vagas_total='120', vagas_pcd='2', vagas_idosos='6', coberto='nao', acesso='livre', cobranca='nao',
                                observacoes='2 vagas PcD sem pintura no piso'))
    assert r.status_code == 302
    html = cli.get('/estacionamentos').get_data(as_text=True)
    assert 'Estacionamento G' in html and '>120<' in html and 'abaixo da referência' in html     # 2 PcD < 3 (2% de 120)
    painel = cli.get('/vista/painel?estacionamento=way/592429247').get_data(as_text=True)
    assert 'levantamento em campo' in painel and 'Gratuito' in painel
    feicao = next(f for f in api(cli)['camadas']['estacionamentos']['features'] if f['properties']['osm'] == 'way/592429247')
    assert feicao['properties']['vagas'] == 120
    # mais vagas reservadas que o total: recusa
    r = cli.post(url, data=dict(CSRF, vagas_total='10', vagas_pcd='11'))
    assert r.status_code == 200 and 'Não pode passar do total' in r.get_data(as_text=True)
    with app_vista.app_context():
        import db
        linha = db.um("SELECT * FROM auditoria WHERE acao = 'estacionamento levantado em campo'")
        assert linha['categoria'] == 'levantamento' and '120 vagas' in linha['detalhe']
        assert db.um('SELECT vagas_total FROM estacionamento_levantamento')['vagas_total'] == 120


def test_telas_da_equipe_pedem_login_papel_e_csrf(fabrica, pasta_dados):
    app = fabrica(AMBIENTE='producao', SECRET_KEY='k' * 40, BASE_URL='https://mapa.teste.invalid')
    anonimo = app.test_client()
    anonimo.environ_base.update(FORA)
    for url in ('/equipe/vista/', '/equipe/pontos/', '/equipe/pontos/novo', '/equipe/vista/estacionamento/way/592429247'):
        r = anonimo.get(url)
        assert r.status_code == 302 and '/entrar' in r.headers['Location'], url
    criar_conta(app, email='leitura@ufac.br', papel='leitura')
    c = entrar(app, email='leitura@ufac.br')
    assert c.get('/equipe/vista/').status_code == 200
    assert c.post('/equipe/vista/estacionamento/way/592429247', data=dict(CSRF, vagas_total='10')).status_code == 403
    assert c.post('/equipe/vista/categoria', data=dict(CSRF, local_chave='A06', categoria='saude')).status_code == 403
    criar_conta(app, email='equipe@ufac.br', papel='equipe')
    e = entrar(app, email='equipe@ufac.br')
    assert e.post('/equipe/vista/categoria', data={'local_chave': 'A06', 'categoria': 'saude'}).status_code == 400   # sem CSRF


# ------------------------------------------------------------------------------------------- pesquisa e categorias
def test_pesquisa_comeca_a_conferir_e_a_equipe_confirma_o_predio(app_vista, cli):
    # rodada 5 (BRIEF_SIMPLES A.3): a página mostra 10 prédios e "Mostrar todos os prédios (N)"; ?todas=1 mostra todos
    curta = cli.get('/pesquisa').get_data(as_text=True)
    assert 'Mostrar todos os prédios (' in curta and 'todas=1' in curta
    html = cli.get('/pesquisa?todas=1').get_data(as_text=True)
    assert 'Localização a conferir' in html and 'LABVIRPA' in html and 'Pessoa' not in html
    assert 'Laboratório de Anatomia' in html and 'Mapa oficial da UFAC' in html
    r = cli.post('/equipe/vista/laboratorio/labvirpa', data=dict(CSRF, local_chave='w592429250', andar='0', sala='3'))
    assert r.status_code == 302
    html = cli.get('/pesquisa?todas=1').get_data(as_text=True)
    trecho = html.split('id="g-w592429250"', 1)[1].split('</section>', 1)[0]
    assert 'Laboratório de Virologia Geral e Parasitologia (LABVIRPA)' in trecho and 'conferido em campo' in trecho
    assert cli.post('/equipe/vista/laboratorio/nao-existe', data=dict(CSRF, local_chave='A06')).status_code == 404
    cli.post('/equipe/vista/laboratorio/labvirpa', data=dict(CSRF, local_chave='_desfazer'))
    assert 'id="g-w592429250"' not in cli.get('/pesquisa').get_data(as_text=True) or \
        'LABVIRPA' not in cli.get('/pesquisa').get_data(as_text=True).split('id="g-w592429250"', 1)[1].split('</section>', 1)[0]


def test_sala_de_pesquisa_do_cadastro_entra_na_pesquisa(app_vista, cli):
    with app_vista.app_context():
        import cadastro
        assert 'pesquisa' in cadastro.TIPOS
        cadastro.gravar_sala('eq-a06-grupo', 'equipe', {'nome': 'Sala do grupo de pesquisa em redes', 'tipo': 'pesquisa', 'local_chave': 'A06',
                                                        'andar': 0, 'fonte': 'levantamento em campo em 06/12/2026', 'visibilidade': 'publica',
                                                        'ultima_verificacao': '2026-12-06'})
    html = cli.get('/pesquisa').get_data(as_text=True)
    assert 'Sala do grupo de pesquisa em redes' in html and 'conferida em 06/12/2026' in html


def test_categoria_definida_pela_equipe_vale_na_vista(app_vista, cli):
    r = cli.post('/equipe/vista/categoria', data=dict(CSRF, local_chave='A06', categoria='pesquisa', observacao='laboratórios de SI'))
    assert r.status_code == 302
    f = next(f for f in api(cli)['camadas']['predios']['features'] if f['properties']['chave'] == 'A06')
    assert f['properties']['categoria'] == 'pesquisa'
    assert 'definida pela equipe' in cli.get('/vista/painel?predio=A06').get_data(as_text=True)
    cli.post('/equipe/vista/categoria', data=dict(CSRF, local_chave='A06', categoria='_fontes'))
    f = next(f for f in api(cli)['camadas']['predios']['features'] if f['properties']['chave'] == 'A06')
    assert f['properties']['categoria'] == 'ensino'


# ------------------------------------------------------------------------------------------- página do bloco e busca
def test_pagina_do_bloco_mostra_as_salas_primeiro_com_filtros_e_links(app_vista, cli):
    html = cli.get('/local/A07').get_data(as_text=True)
    assert html.index('id="t-salas-bloco"') < html.index('data-mapa="mini"')       # salas antes do mini mapa
    assert 'data-filtro-texto' in html or 'data-filtro-andar' in html or html.count('class="sala-cartao"') <= 6
    assert '/vista#predio=' in html and 'Ver em 3D' in html
    # links de outros pacotes só quando a rota existe neste app (e cada link abre)
    for url in re.findall(r'class="btn btn-secondary btn-sm" href="([^"#]+)"', html.split('id="t-salas-bloco"', 1)[1].split('</section>', 1)[0]):
        assert cli.get(url).status_code != 404, url
    assert html.count('class="sala-cartao"') == 4


def test_busca_acha_pontos_estacionamentos_e_laboratorios(cli):
    def titulos(q):
        return [r['titulo'] for r in cli.get('/api/busca?q=' + q).get_json()['resultados']]
    assert any(t.startswith('Lixeira') for t in titulos('lixeira'))
    assert 'Estacionamentos' in titulos('estacionamento')
    assert any('LABVIRPA' in t for t in titulos('labvirpa'))
    assert any('Banco para sentar' in t or 'Bancos' in t for t in titulos('banco sentar'))


# ------------------------------------------------------------------------------------------- migrações
def test_migracoes_aplicam_cada_versao_que_falta_e_nao_so_a_maior(tmp_path):
    """Três pacotes criam migrações ao mesmo tempo: uma versão menor criada depois também precisa ser aplicada."""
    import migracoes
    pasta = tmp_path / 'migracoes'
    pasta.mkdir()
    (pasta / '0001_a.sql').write_text('CREATE TABLE a (x INTEGER);', encoding='utf-8')
    (pasta / '0003_c.sql').write_text('CREATE TABLE c (x INTEGER);', encoding='utf-8')
    banco = tmp_path / 'm.db'
    assert migracoes.aplicar(banco, pasta=pasta) == ['0001', '0003']
    (pasta / '0002_b.sql').write_text('CREATE TABLE b (x INTEGER);', encoding='utf-8')
    assert migracoes.pendentes(banco, pasta=pasta) == ['0002']
    assert migracoes.aplicar(banco, pasta=pasta) == ['0002']
    con = sqlite3.connect(banco)
    assert {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} >= {'a', 'b', 'c'}
    con.close()
    assert migracoes.aplicar(banco, pasta=pasta) == []


def test_migracao_do_pacote_a_cria_as_tabelas_vazias(app_vista):
    with app_vista.app_context():
        import db
        for tabela in ('ponto_equipe', 'ponto_foto', 'estacionamento_levantamento', 'predio_categoria', 'laboratorio_local'):
            assert db.um('SELECT COUNT(*) AS n FROM %s' % tabela)['n'] == 0
        assert db.um("SELECT versao FROM schema_migrations WHERE versao = '0005'") is not None


def test_banco_entregue_continua_sem_dados_do_pacote_a():
    banco = DADOS / 'mapa.db'
    if not banco.is_file():
        pytest.skip('sem data/mapa.db')
    con = sqlite3.connect('file:%s?mode=ro' % banco.as_posix(), uri=True)
    try:
        tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for tabela in ('ponto_equipe', 'ponto_foto', 'estacionamento_levantamento', 'predio_categoria', 'laboratorio_local'):
            if tabela in tabelas:
                assert con.execute('SELECT COUNT(*) FROM %s' % tabela).fetchone()[0] == 0
        assert con.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0] == 0
    finally:
        con.close()
