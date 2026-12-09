"""Rodada 6 (08/12/2026, agente Maquete, M3): o trajeto na maquete, do térreo até uma sala do 1º andar.

/api/maquete/<prédio>.json?para=<andar>:<id>&de=<entrada>&sem_escadas=1 devolve `rota` (pontos no quadro da maquete,
cada um com o andar e o meio que chega a outro andar, e os passos com o trecho) e /maquete/<prédio>?para=... mostra os
passos também sem JavaScript. Também: o depósito não é destino (tabela comum interior.USOS) no mapa 3D e na maquete.
Um banco de demonstração por módulo, numa pasta temporária (como em test_maquete_api.py).
"""
from pathlib import Path

import pytest

import demonstracao
from app import create_app
from conftest import LOCAL, VARIAVEIS
from test_maquete_api import _cfg


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS + ('DEMO_PUBLICA',):
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        cfg = _cfg(tmp_path_factory.mktemp('maquete_rota'))
        demonstracao.montar(cfg, avisar=lambda *_: None)
        yield create_app(cfg)


@pytest.fixture
def cliente(demo):
    c = demo.test_client()
    c.environ_base.update(LOCAL)
    return c


def _sala(dados, andar, nome):
    d = next(a for a in dados['andares'] if a['andar'] == andar)
    return next(s for s in d['salas'] if s['nome'] == nome)


def _rota(cliente, extra=''):
    dados = cliente.get('/api/maquete/A07.json').get_json()
    s4 = _sala(dados, 1, 'Sala 4')
    r = cliente.get('/api/maquete/A07.json?para=1:%s%s' % (s4['id'], extra)).get_json()['rota']
    return dados, s4, r


def _troca_de_andar(r):
    """Índices dos pontos que chegam a outro andar."""
    return [k for k in range(1, len(r['pontos'])) if r['pontos'][k][2] != r['pontos'][k - 1][2]]


def _dentro(p, caixa, folga=0.3):
    return caixa[0] - folga <= p[0] <= caixa[2] + folga and caixa[1] - folga <= p[1] <= caixa[3] + folga


def test_trajeto_do_terreo_ao_1o_andar_sobe_pelo_grupo_da_escada(cliente):
    dados, s4, r = _rota(cliente)
    assert not r.get('erro'), r
    assert r['de'] == '0:e1' and r['partida'] == 'Entrada principal'
    assert r['alvo'] == {'andar': 1, 'id': s4['id']} and r['nome'] == 'Sala 4'
    assert r['pontos'][0][2] == 0 and r['pontos'][-1][2] == 1 and r['andares'] == [0, 1]
    trocas = _troca_de_andar(r)
    assert len(trocas) == 1
    k = trocas[0]
    assert r['pontos'][k][3] == 'escada' and r['meios'] == ['escada']
    # os dois pontos da subida ficam no mesmo poço (grupo da escada nos dois andares)
    escada = next(v for v in dados['verticais'] if v['tipo'] == 'escada')
    assert escada['andares'] == [0, 1]
    assert _dentro(r['pontos'][k - 1], escada['caixa']) and _dentro(r['pontos'][k], escada['caixa'])
    # a chegada é na sala de destino
    from interior_grafo import dentro
    assert dentro(r['pontos'][-1][:2], s4['pontos'])
    # passos: o trecho de cada um começa onde o anterior acabou e o último chega no fim do caminho
    passos = r['passos']
    assert passos[0]['trecho'][0] == 0 and passos[-1]['trecho'][1] == len(r['pontos']) - 1
    assert all(passos[i]['trecho'][0] == passos[i - 1]['trecho'][1] for i in range(1, len(passos)))
    subir = [p for p in passos if p['seta'] == 'subir']
    assert len(subir) == 1 and 'escada' in subir[0]['texto'] and '1º andar' in subir[0]['texto']
    assert subir[0]['trecho'][0] <= k - 1 and subir[0]['trecho'][1] >= k
    assert passos[-1]['seta'] == 'chegada' and 'Sala 4' in passos[-1]['texto']
    assert r['metros'] > 10


def test_sem_escadas_vai_pelo_elevador_e_nao_passa_pela_escada(cliente):
    dados, s4, r = _rota(cliente, '&sem_escadas=1')
    assert not r.get('erro'), r
    assert r['sem_escadas'] is True
    assert 'escada' not in r['meios'] and set(r['meios']) <= {'elevador', 'rampa'} and r['meios']
    assert all(p[3] != 'escada' for p in r['pontos'])
    k = _troca_de_andar(r)[0]
    meio = next(v for v in dados['verticais'] if v['tipo'] == r['pontos'][k][3])
    assert _dentro(r['pontos'][k - 1], meio['caixa']) and _dentro(r['pontos'][k], meio['caixa'])
    escada = next(v for v in dados['verticais'] if v['tipo'] == 'escada')
    # nenhum ponto do caminho no ponto da escada (em nenhum andar)
    assert not any(abs(p[0] - escada['ponto'][0]) < 0.3 and abs(p[1] - escada['ponto'][1]) < 0.3 for p in r['pontos'])
    assert not any('escada' in p['texto'].lower() for p in r['passos'])
    assert any(p['seta'] == 'elevador' for p in r['passos']) or 'rampa' in r['meios']


def test_pagina_mostra_os_passos_sem_javascript_e_o_cartao_leva_ao_trajeto(cliente):
    dados, s4, r = _rota(cliente)
    # "Ir até aqui" do cartão: o trajeto na própria maquete
    assert s4['rota'].replace('%3A', ':') == '/maquete/A07?para=1:%s' % s4['id']
    html = cliente.get('/maquete/A07?para=1:%s' % s4['id']).get_data(as_text=True)
    assert 'id="mq-rota"' in html and 'mq-com-rota' in html
    assert html.count('class="mq-passo"') == len(r['passos'])
    assert 'Suba a escada até o 1º andar' in html and 'Chegou: Sala 4' in html
    assert 'Passo' not in html.split('id="mq-passo-n"')[1].split('</p>')[0]      # sem JS: "N passos"
    assert 'name="de"' in html and 'name="sem_escadas"' in html and 'Entrada lateral' in html
    assert 'data-api="/api/maquete/A07.json?para=1:%s"' % s4['id'] in html.replace('%3A', ':')
    sem = cliente.get('/maquete/A07?para=1:%s&sem_escadas=1' % s4['id']).get_data(as_text=True)
    assert 'Pegue o elevador até o 1º andar' in sem and 'Suba a escada' not in sem
    assert 'name="sem_escadas" value="1" checked' in sem
    # da entrada lateral
    lat = cliente.get('/api/maquete/A07.json?para=1:%s&de=0:e2' % s4['id']).get_json()['rota']
    assert not lat.get('erro') and lat['partida'] == 'Entrada lateral' and lat['pontos'][0][:2] != r['pontos'][0][:2]


def test_destino_que_nao_existe_mostra_o_erro_e_o_formulario(cliente):
    r = cliente.get('/api/maquete/A07.json?para=1:nao-existe').get_json()['rota']
    assert r['erro'] and 'pontos' not in r
    html = cliente.get('/maquete/A07?para=1:nao-existe').get_data(as_text=True)
    assert 'role="alert"' in html and 'Escolha para onde você vai.' in html and 'name="de"' in html
    assert 'id="mq-proximo"' not in html


def test_entradas_da_maquete_no_predio_na_sala_na_planta_e_no_mapa_3d(cliente, demo):
    """M4: "Maquete 3D" logo depois do "Ir até aqui" no prédio, "Ver na maquete" na sala (trajeto até ela), a aba
    "Maquete 3D" no /interior e "Abrir maquete" no painel do prédio do mapa 3D; sem planta, nada."""
    dados = cliente.get('/api/maquete/A07.json').get_json()
    predio = cliente.get(dados['predio']['pagina']).get_data(as_text=True)
    assert predio.index('id="tour-local-ir"') < predio.index('id="tour-local-maquete"') < predio.index('Ver em 3D')
    assert 'href="/maquete/A07" id="tour-local-maquete"' in predio
    s5 = next((a['andar'], s) for a in dados['andares'] for s in a['salas'] if s['cadastro'] == 'jersey-nazareno-sala-5')
    sala = cliente.get('/sala/jersey-nazareno-sala-5').get_data(as_text=True).replace('%3A', ':')
    assert 'href="/maquete/A07?para=%d:%s" id="tour-sala-maquete"' % (s5[0], s5[1]['id']) in sala and 'Ver na maquete' in sala
    planta = cliente.get(dados['predio']['interior']).get_data(as_text=True)
    assert 'href="/maquete/A07" id="tour-planta-maquete"' in planta and 'aria-current="page"' in planta
    painel = cliente.get('/vista/painel?predio=A07').get_data(as_text=True)
    assert 'id="m3-abrir-maquete"' in painel and 'href="/maquete/A07"' in painel
    import interior
    with demo.test_request_context('/'):
        b = interior.base()
        com = set(interior.predios_publicados(b))
        sem = next(l for l in interior.predios_elegiveis(b) if l.chave not in com)
        import flask
        pagina_sem = flask.url_for('publico.local', chave=sem.chave)
    html = cliente.get(pagina_sem).get_data(as_text=True)
    # (o JSON dos tours da demonstração cita /maquete/A07 em toda página: conta só o link)
    assert 'id="tour-local-maquete"' not in html and 'href="/maquete/' not in html
    assert 'm3-abrir-maquete' not in cliente.get('/vista/painel?predio=%s' % sem.chave).get_data(as_text=True)


def test_ir_tem_ver_na_maquete_com_a_entrada_e_sem_escadas(cliente):
    html = cliente.get('/ir/sala:jersey-nazareno-sala-5').get_data(as_text=True).replace('%3A', ':')
    assert 'id="tour-ir-maquete" href="/maquete/A07?para=sala:jersey-nazareno-sala-5"' in html and 'Ver na maquete' in html
    html = cliente.get('/ir/sala:jersey-nazareno-sala-5?de=entrada:0:e2&sem_escadas=1').get_data(as_text=True).replace('%3A', ':')
    link = html.split('id="tour-ir-maquete" href="', 1)[1].split('"', 1)[0].replace('&amp;', '&')
    assert link.startswith('/maquete/A07?') and 'para=sala:jersey-nazareno-sala-5' in link
    assert 'de=0:e2' in link and 'sem_escadas=1' in link
    # o trajeto que o link abre existe e vai pelo elevador
    r = cliente.get(link.replace('/maquete/A07?', '/api/maquete/A07.json?')).get_json()['rota']
    assert not r.get('erro') and r['partida'] == 'Entrada lateral' and 'escada' not in r['meios']


def test_deposito_nao_e_destino_no_mapa3d_nem_na_maquete(cliente):
    """USOS_PRONTO.txt (parte D): depósito, banheiro e circulação não são destino; o mapa 3D usa o campo "destino"."""
    salas = cliente.get('/api/mapa3d/predio/A05.json').get_json()['salas']
    props = [f.get('properties', f) for f in (salas.get('features') if isinstance(salas, dict) else salas)]
    depositos = [p for p in props if p.get('uso') == 'deposito']
    assert depositos, 'o A05 da demonstração devia ter depósitos na planta sugerida'
    assert all(p['destino'] is False for p in depositos)
    assert any(p['destino'] is True for p in props if p.get('uso') not in ('deposito', 'banheiro', 'circulacao') and p.get('rotulo'))
    m = cliente.get('/api/maquete/A05.json').get_json()
    dm = [s for a in m['andares'] for s in a['salas'] if s['uso'] == 'deposito']
    assert dm and all(not s['destino'] and not s['ir'] and not s['rota'] for s in dm)
    js = (Path(__file__).resolve().parent.parent / 'static' / 'js' / 'mapa3d.js').read_text(encoding='utf-8')
    corpo = js.split('function destinoSugerido(p) {')[1].split('\n  }')[0]
    assert 'p.destino' in corpo and "'deposito'" in corpo


def test_ir_traz_a_maquete_embutida_nos_passos_de_dentro(cliente):
    """Sessão 4 (M3, resto): o /ir traz a maquete com o trajeto, escondida até o maquete-ir.js ver que o aparelho aguenta
    (WebGL, sem economia de dados), e o botão "Planta 2D". O módulo da maquete (e o three.js) não vem no HTML."""
    import re
    html = cliente.get('/ir/sala:jersey-nazareno-sala-5?de=entrada:0:e2&sem_escadas=1').get_data(as_text=True)
    html = html.replace('%3A', ':').replace('&amp;', '&')
    assert 'id="ir-maquete"' in html and 'js/maquete-ir.js' in html and 'css/maquete.css' in html
    assert ' hidden' in html.split('id="ir-maquete"', 1)[1].split('>', 1)[0]      # sem JavaScript: só as plantas 2D
    assert 'data-ir-modo="maquete"' in html and 'data-ir-modo="planta"' in html
    assert not re.search(r'<script[^>]+maquete\.js', html)
    api = html.split('id="maquete" data-api="', 1)[1].split('"', 1)[0]
    assert api.startswith('/api/maquete/A07.json?') and 'para=sala:jersey-nazareno-sala-5' in api
    assert 'de=0:e2' in api and 'sem_escadas=1' in api
    r = cliente.get(api).get_json()['rota']
    assert not r.get('erro') and r['passos'] and all('andar' in p for p in r['passos'])