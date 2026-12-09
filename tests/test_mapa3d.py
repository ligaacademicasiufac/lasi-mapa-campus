"""Mapa 3D em camadas (pedido da equipe LASI, 07/12/2026): andares, salas das plantas publicadas, banheiros por andar,
importância das salas, cartão da sala, banheiro mais perto, vista aérea e cabeçalhos.

A planta usada é a de demonstração (tests/test_interior_dados.py), só no banco temporário de cada teste.
"""
import json
import shutil
from pathlib import Path

import pytest

import geo
import interior_grafo as ig
import mapa3d
import test_interior_dados as demo
from conftest import CSRF, DADOS, FORA, criar_conta, entrar

MVP = Path(__file__).resolve().parent.parent


@pytest.fixture
def app3d(pasta_dados, fabrica):
    for nome in ('osm_extra.json', 'proppi_laboratorios.json'):
        shutil.copy(DADOS / nome, pasta_dados / nome)
    return fabrica()


def _api(app):
    """Primeiro JSON do mapa 3D com as salas e os pontos de cada prédio com planta juntados (rodada 6: eles vêm sob
    demanda em /api/mapa3d/predio/<chave>.json); 'pontos_acess' guarda os pontos de acessibilidade do primeiro JSON."""
    c = app.test_client()
    r = c.get('/api/mapa3d.json')
    assert r.status_code == 200
    d = r.get_json()
    assert 'salas' not in d and 'corredores' not in d
    d['pontos_acess'] = d['pontos']
    d['salas'], d['pontos'] = {'features': []}, {'features': []}
    for chave, p in d['predios'].items():
        if p['plantas']:
            x = c.get(d['url_predio'].replace('__chave__', chave)).get_json()
            d['salas']['features'] += x['salas']['features']
            d['pontos']['features'] += x['pontos']['features']
    return d


def _banheiro(app, **campos):
    with app.app_context():
        import db
        agora = db.agora_iso()
        dados = {'local_chave': 'A07', 'andar': 0, 'nome': 'Banheiros de teste', 'tipos': 'masculino,feminino', 'lon': None, 'lat': None,
                 'fonte': 'teste em campo', 'situacao': 'publicado'}
        dados.update(campos)
        cols = list(dados)
        db.executar('INSERT INTO banheiro (%s, criado_em, atualizado_em) VALUES (%s, ?, ?)' % (', '.join(cols), ', '.join('?' for _ in cols)),
                    [dados[c] for c in cols] + [agora, agora])


# ============================================================================== andares e salas
def test_sem_planta_cada_predio_tem_andares_estimados_ou_do_osm_e_nenhuma_sala(app3d):
    d = _api(app3d)
    assert d['salas']['features'] == []                      # nenhuma planta publicada: nada inventado
    assert d['resumo']['com_planta'] == 0
    a07 = d['predios']['A07']
    assert a07['andares'] == 1 and a07['estimado'] and 'estimado' in a07['fonte']
    # quem tem building:levels no OSM fica com os andares do OSM
    do_osm = [p for p in d['predios'].values() if 'building:levels' in p['fonte']]
    assert do_osm and all(not p['estimado'] for p in do_osm)
    # um bloco por andar: base e topo crescem 3 m por andar e o último andar fecha o prédio
    for f in d['andares']['features']:
        p = f['properties']
        assert 0 <= p['andar'] < p['n']
        assert p['topo'] > p['base']
        if not p['cobertura']:
            assert abs(p['base'] - p['andar'] * p['h']) < 0.01
    dois = [f['properties'] for f in d['andares']['features'] if f['properties']['n'] >= 2]
    assert {p['andar'] for p in dois} >= {0, 1}


def test_planta_publicada_desenha_as_salas_por_andar_dentro_do_predio(app3d):
    demo.publicar_demo(app3d)
    d = _api(app3d)
    a07 = d['predios']['A07']
    assert a07['plantas'] == [0, 1] and a07['andares'] == 2 and not a07['estimado']
    salas = [f for f in d['salas']['features'] if f['properties']['predio'] == 'A07']
    assert {f['properties']['andar'] for f in salas} == {0, 1}
    with app3d.app_context():
        loc = app3d.extensions['repositorio'].atual().local('A07')
    for f in salas:
        assert ig.dentro(tuple(f['properties']['centro']), loc.aneis[0][0]), f['properties']
        anel = f['geometry']['coordinates'][0]
        assert anel[0] == anel[-1] and len(anel) >= 4
    ligadas = {f['properties']['sala'] for f in salas if f['properties']['sala']}
    assert ligadas == set(demo.SALAS.values())
    # elementos da planta: entradas, escada, elevador e os dois banheiros do térreo
    tipos = {(f['properties']['tipo'], f['properties']['andar']) for f in d['pontos']['features']}
    assert {('entrada', 0), ('escada', 0), ('elevador', 1), ('banheiro', 0)} <= tipos
    # andares do A07: 2 blocos, o de cima começa onde o de baixo termina (com a fresta)
    blocos = sorted((f['properties'] for f in d['andares']['features'] if f['properties']['chave'] == 'A07'), key=lambda p: p['andar'])
    assert [p['andar'] for p in blocos][:2] == [0, 1]
    assert blocos[1]['base'] == pytest.approx(blocos[0]['topo'] + mapa3d.JUNTA_M, abs=0.02)
    assert all(p['planta'] for p in blocos)


def test_sala_restrita_aparece_sem_nome_e_sem_cartao(app3d):
    demo.publicar_demo(app3d)
    with app3d.app_context():
        import cadastro
        cadastro.gravar_sala(demo.SALAS['s3'], 'nurca', {'nome': 'Sala 3', 'tipo': 'sala_aula', 'local_chave': 'A07',
                                                         'visibilidade': 'restrita', 'fonte': 'teste'})
    d = _api(app3d)
    restritas = [f['properties'] for f in d['salas']['features'] if f['properties']['restrita']]
    assert restritas and all(p['rotulo'] == '' and p['sala'] == '' and p['cor'] == mapa3d.COR_RESTRITA for p in restritas)
    assert app3d.test_client().get('/vista/sala?chave=%s' % demo.SALAS['s3']).status_code == 404


def test_importancia_da_cor_e_o_peso_da_sala(app3d):
    demo.publicar_demo(app3d)
    with app3d.app_context():
        import db
        db.executar("INSERT INTO sala_importancia (sala_chave, etiquetas, peso, atualizado_em) VALUES (?, 'laboratorio,pesquisa', 3, '2026-12-07')",
                    (demo.SALAS['s5'],))
    d = _api(app3d)
    s5 = next(f['properties'] for f in d['salas']['features'] if f['properties']['sala'] == demo.SALAS['s5'])
    assert s5['etiquetas'] == 'laboratorio,pesquisa' and s5['peso'] == 3 and s5['cor'] == mapa3d.ETIQUETAS['laboratorio']['cor']
    outra = next(f['properties'] for f in d['salas']['features'] if f['properties']['sala'] == demo.SALAS['s2'])
    assert outra['peso'] == 2 and outra['etiquetas'] == ''


# ============================================================================== banheiros
def test_banheiros_do_cadastro_e_da_planta_e_o_mais_perto_prefere_o_mesmo_andar(app3d):
    demo.publicar_demo(app3d)
    with app3d.app_context():
        b = app3d.extensions['repositorio'].atual()
        centro = b.local('A07').centro
    _banheiro(app3d, andar=1, nome='Banheiros do 1º andar', tipos='masculino,feminino', lon=centro[0], lat=centro[1])
    _banheiro(app3d, andar=0, nome='Rascunho', situacao='rascunho')
    d = _api(app3d)
    nomes = {(x['origem'], x['nome']) for x in d['banheiros']}
    assert ('cadastro', 'Banheiros do 1º andar') in nomes and ('planta', 'Banheiro acessível') in nomes
    assert all(x['nome'] != 'Rascunho' for x in d['banheiros'])          # rascunho não vai ao mapa
    c = app3d.test_client()
    # da Sala 5 (1º andar): o banheiro do mesmo andar ganha dos do térreo, mesmo um pouco mais longe
    r = c.get('/api/banheiros/perto?sala=%s' % demo.SALAS['s5']).get_json()
    assert r['resultados'][0]['nome'] == 'Banheiros do 1º andar' and r['resultados'][0]['andar'] == 1
    # da Sala 2 (térreo): um banheiro do térreo
    r = c.get('/api/banheiros/perto?sala=%s' % demo.SALAS['s2']).get_json()
    assert r['resultados'][0]['andar'] == 0
    # só acessíveis
    r = c.get('/api/banheiros/perto?sala=%s&acessivel=1' % demo.SALAS['s2']).get_json()
    assert r['resultados'] and all(x['acessivel'] for x in r['resultados'])
    # de um ponto (localização do celular)
    r = c.get('/api/banheiros/perto?lon=%.6f&lat=%.6f' % (centro[0], centro[1])).get_json()
    assert len(r['resultados']) == 3 and 'linha reta' in r['aviso']
    assert c.get('/api/banheiros/perto?lon=abc&lat=1').status_code == 400
    assert c.get('/api/banheiros/perto?sala=nao-existe').status_code == 404


def test_lista_de_banheiros_e_o_painel_do_predio(app3d):
    demo.publicar_demo(app3d)
    _banheiro(app3d, andar=1, tipos='acessivel,fraldario')
    c = app3d.test_client()
    html = c.get('/banheiros').get_data(as_text=True)
    assert 'Banheiros do campus' in html and 'Fraldário' in html and '1º andar' in html
    painel = c.get('/vista/painel?predio=A07').get_data(as_text=True)
    assert 'Andares' in painel and 'Planta publicada' in painel and 'data-m3-andar="1"' in painel
    sem = c.get('/vista/painel?predio=A06').get_data(as_text=True)
    assert 'Planta não levantada' in sem


def test_cartao_da_sala_com_banheiro_perto_e_como_chegar(app3d):
    demo.publicar_demo(app3d)
    _banheiro(app3d, andar=0)
    html = app3d.test_client().get('/vista/sala?chave=%s' % demo.SALAS['s2']).get_data(as_text=True)
    assert 'data-painel-titulo' in html and 'Banheiro mais próximo' in html
    assert '/ir/sala:%s' % demo.SALAS['s2'] in html and 'Ir até aqui' in html      # rodada 5: o passo a passo do /ir
    assert '/ocorrencias/nova?sala=%s' % demo.SALAS['s2'] in html
    assert app3d.test_client().get('/vista/sala?chave=nao-existe').status_code == 404


# ============================================================================== vista aérea e página
def test_vista_aerea_com_licenca_e_arquivo_local(app3d):
    d = _api(app3d)
    a = d['aerea']
    assert a['licenca'] == 'CC BY 4.0' and 'INPE' in a['atribuicao'] and a['url'].startswith('/static/')
    assert (MVP / 'static' / mapa3d.AEREA['arquivo']).is_file()
    assert len(a['cantos']) == 4
    lons, lats = [c[0] for c in a['cantos']], [c[1] for c in a['cantos']]
    # o recorte cobre o campus (contorno do OSM) e não muito mais (folga de ~150 m)
    assert min(lons) < -67.8736 and max(lons) > -67.8578 and min(lats) < -9.9628 and max(lats) > -9.9471
    assert geo.distancia((min(lons), min(lats)), (max(lons), max(lats))) < 3500
    r = app3d.test_client().get('/static/' + mapa3d.AEREA['arquivo'])
    assert r.status_code == 200 and r.data[:4] == b'RIFF' and r.data[8:12] == b'WEBP'


def test_pagina_da_vista_tem_as_camadas_e_libera_so_a_localizacao(app3d):
    r = app3d.test_client().get('/vista')
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'js/mapa3d.js' in html
    # rodada 5 (D5): a vista aérea e o pergaminho viraram uma troca à vista, "Mapa | Satélite | Pergaminho"
    assert all('data-m3-fundo-op="%s"' % op in html for op in ('mapa', 'satelite', 'pergaminho'))
    assert 'Mais camadas' in html and 'data-m3-camada="aerea"' not in html
    for camada in ('predios', 'andares', 'salas', 'banheiros', 'acessibilidade', 'estacionamentos', 'pesquisa', 'servicos', 'verde',
                   'ocorrencias', 'rotas'):
        assert 'data-m3-camada="%s"' % camada in html
    assert 'data-modo="aerea"' in html and 'data-modo="3d"' in html
    assert 'geolocation=(self)' in r.headers['Permissions-Policy'] and 'camera=()' in r.headers['Permissions-Policy']
    csp = r.headers['Content-Security-Policy']
    assert "script-src 'self'" in csp and 'unsafe' not in csp
    assert 'INPE' in html and 'creativecommons.org/licenses/by/4.0' in html


# ============================================================================== equipe
def test_equipe_cadastra_banheiro_com_validacao_e_auditoria(app3d):
    criar_conta(app3d, 'campo@ufac.br', 'equipe')
    c = entrar(app3d, 'campo@ufac.br')
    assert c.get('/equipe/mapa3d/').status_code == 200
    r = c.post('/equipe/mapa3d/banheiro/novo', data=dict(CSRF, local='A07', andar='0', fonte=''))
    assert r.status_code == 400 and 'Marque pelo menos um tipo' in r.get_data(as_text=True)
    r = c.post('/equipe/mapa3d/banheiro/novo', data=dict(CSRF, local='A07', andar='1', tipos=['feminino', 'acessivel', 'xx'],
                                                         fonte='visita em campo', lon='-1', lat='-1'))
    assert r.status_code == 400 and '400 m' in r.get_data(as_text=True)
    r = c.post('/equipe/mapa3d/banheiro/novo', data=dict(CSRF, local='A07', andar='1', tipos=['feminino', 'acessivel'], fonte='visita em campo',
                                                         nome='Banheiro novo'))
    assert r.status_code == 302
    with app3d.app_context():
        import db
        linha = db.um('SELECT * FROM banheiro')
        assert linha['tipos'] == 'feminino,acessivel' and linha['andar'] == 1 and linha['criado_por'] == 'campo@ufac.br'
        assert db.um("SELECT 1 FROM auditoria WHERE acao = 'banheiro cadastrado'")
    assert 'Banheiro novo' in c.get('/banheiros').get_data(as_text=True)


def test_importancia_da_sala_pela_equipe_e_leitura_nao_muda(app3d):
    demo.publicar_demo(app3d)
    criar_conta(app3d, 'campo@ufac.br', 'equipe')
    criar_conta(app3d, 'leitor@ufac.br', 'leitura')
    c = entrar(app3d, 'campo@ufac.br')
    url = '/equipe/mapa3d/sala/%s' % demo.SALAS['s2']
    assert c.get(url).status_code == 200
    assert c.post(url, data=dict(CSRF, peso='2')).status_code == 400
    assert c.post(url, data=dict(CSRF, etiquetas=['aula', 'apoio'], peso='3')).status_code == 302
    with app3d.app_context():
        imp = mapa3d.importancias()[demo.SALAS['s2']]
        assert imp['etiquetas'] == ['aula', 'apoio'] and imp['peso'] == 3 and imp['atualizado_por'] == 'campo@ufac.br'
    leitor = entrar(app3d, 'leitor@ufac.br')
    assert leitor.get(url).status_code == 200
    assert leitor.post(url, data=dict(CSRF, etiquetas=['aula'], peso='1')).status_code == 403
    assert leitor.post('/equipe/mapa3d/banheiro/novo', data=dict(CSRF, local='A07', andar='0', tipos=['feminino'], fonte='x')).status_code == 403
    anonimo = app3d.test_client()
    anonimo.environ_base.update(FORA)
    assert anonimo.get('/equipe/mapa3d/').status_code == 302


def test_formulario_do_banheiro_libera_a_localizacao(app3d):
    criar_conta(app3d, 'campo@ufac.br', 'equipe')
    c = entrar(app3d, 'campo@ufac.br')
    r = c.get('/equipe/mapa3d/banheiro/novo')
    assert r.status_code == 200 and 'geolocation=(self)' in r.headers['Permissions-Policy']
    assert 'no-store' in r.headers.get('Cache-Control', '')


def test_demonstracao_cria_banheiros_e_importancia_sem_duplicar(tmp_path, limpar_ambiente):
    import demonstracao
    from app import create_app
    dados = tmp_path / 'data'
    dados.mkdir()
    for nome in demonstracao.EXTRATOS:
        if (DADOS / nome).is_file():
            shutil.copy(DADOS / nome, dados / nome)
    cfg = {'AMBIENTE': 'demonstracao', 'DATA_DIR': str(dados), 'DB_PATH': str(tmp_path / 'demo.db'), 'SECRET_KEY': 'k' * 40,
           'EMAIL_MODO': 'arquivo', 'HOST': '127.0.0.1', 'TESTING': True}
    criados = demonstracao.montar(dict(cfg), novo=True, avisar=lambda t: None)
    assert criados['banheiro'] == 4 and criados['sala_importancia'] == 4 and criados['ocorrencia'] == 7
    assert demonstracao.preparar(create_app(dict(cfg))) == {}
    app = create_app(dict(cfg))
    with app.app_context():
        import db
        assert all('Demonstração LASI' in r['nome'] for r in db.todos('SELECT nome FROM banheiro'))
        assert {r['situacao'] for r in db.todos('SELECT situacao FROM banheiro')} == {'publicado', 'rascunho'}
    corpo = app.test_client().get('/api/mapa3d.json').get_data(as_text=True)
    d = json.loads(corpo)
    assert d['predios']['A07']['plantas'] == [0, 1] and d['resumo']['banheiros'] >= 5
    # rodada 6 (desempenho): com as plantas sugeridas de todos os prédios, o primeiro JSON fica abaixo de 300 KB
    # (era 1.105 KB com as 1.964 salas); as salas vêm por prédio
    assert d['resumo']['salas'] > 1000 and len(corpo.encode('utf-8')) < 300 * 1024


def test_primeiro_json_sem_salas_e_salas_por_predio_sob_demanda(app3d):
    demo.publicar_demo(app3d)
    c = app3d.test_client()
    d = c.get('/api/mapa3d.json').get_json()
    assert 'salas' not in d and 'corredores' not in d and d['resumo']['salas'] > 0
    # no primeiro JSON, só os pontos de acessibilidade (rampa, elevador, entrada acessível)
    pontos = [f['properties'] for f in d['pontos']['features']]
    assert pontos and all(p['tipo'] in ('rampa', 'elevador') or (p['tipo'] == 'entrada' and p['acessivel']) for p in pontos)
    # o índice das salas com cadastro leva o link #sala=<chave> ao prédio e ao andar
    assert set(d['salas_cadastro']) == set(demo.SALAS.values())
    assert all(x['predio'] == 'A07' and x['andar'] in (0, 1) and len(x['centro']) == 2 for x in d['salas_cadastro'].values())
    r = c.get(d['url_predio'].replace('__chave__', 'A07'))
    assert r.status_code == 200 and r.headers['Cache-Control'] == 'no-cache'
    x = r.get_json()
    assert x['chave'] == 'A07' and x['corredores']['features'] and x['pontos']['features']
    assert {f['properties']['predio'] for f in x['salas']['features']} == {'A07'}
    assert len(x['salas']['features']) == d['resumo']['salas']
    # prédio sem planta: listas vazias; chave que não existe: 404
    sem = next(k for k, p in d['predios'].items() if not p['plantas'])
    assert c.get(d['url_predio'].replace('__chave__', sem)).get_json()['salas']['features'] == []
    assert c.get('/api/mapa3d/predio/NAO-EXISTE.json').status_code == 404
