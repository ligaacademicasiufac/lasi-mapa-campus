"""Montagem da base: pontos do mapa oficial nos prédios, códigos de bloco e ligação dos blocos do NURCA."""
import json

import base
import geo


def quadrado(x, y, lado=20):
    pts = [geo.lonlat((x, y)), geo.lonlat((x + lado, y)), geo.lonlat((x + lado, y + lado)), geo.lonlat((x, y + lado))]
    pts = [[round(a, 7), round(b, 7)] for a, b in pts]
    return [pts + [pts[0]]]


def centro(x, y, lado=20):
    return [round(v, 7) for v in geo.lonlat((x + lado / 2, y + lado / 2))]


def predio(osm_id, nome, x, y, codigo=''):
    return {'osm': 'way/%d' % osm_id, 'nome': nome, 'codigo': codigo, 'tags': {'building': 'yes', 'name': nome} if nome else {'building': 'yes'},
            'aneis': [quadrado(x, y)], 'centro': centro(x, y), 'area_m2': 400}


def montar(tmp_path, pontos_oficiais, blocos_nurca, reitoria=()):
    osm = {'fonte': {}, 'resumo': {}, 'contorno': [quadrado(-500, -500, 1000)], 'vias': [], 'pontos': [], 'areas': [],
           'predios': [predio(1, 'Bloco A07 - Matemática', 0, 0, 'A07'), predio(2, 'UFAC', 100, 0), predio(3, '', 200, 0),
                       predio(4, 'Bloco B05 - Restaurante Universitário', 300, 0, 'B05'),
                       predio(5, 'Bloco B05 - Restaurante Universitário', 330, 0, 'B05')]}
    oficial = {'origem': 'internet_archive', 'pontos': pontos_oficiais}
    ufac = {'nurca': {'semestre': '2026.2', 'blocos': blocos_nurca, 'salas': [
        {'chave': '%s-sala-1' % b['chave'], 'bloco': b['chave'], 'andar': None, 'numero': '1', 'uso': [], 'pagina': 1} for b in blocos_nurca]},
        'coordenacoes': [], 'centros': {}, 'blocos_reitoria': {'publicado_em': '2026-11-06', 'itens': list(reitoria)}}
    for nome, dados in (('osm_campus.json', osm), ('mapa_oficial.json', oficial), ('ufac_espacos.json', ufac)):
        (tmp_path / nome).write_text(json.dumps(dados), encoding='utf-8')
    return base.Base(tmp_path)


def ponto(n, titulo, x, y, categoria='Ensino e estudantes'):
    return {'n': n, 'titulo': titulo, 'conteudo': '', 'categoria': categoria, 'lonlat': [round(v, 7) for v in geo.lonlat((x, y))]}


def bloco(chave, nome):
    return {'chave': chave, 'nome': nome, 'nomes': [nome], 'observacoes': []}


def test_pontos_oficiais_dentro_perto_e_sem_predio(tmp_path):
    b = montar(tmp_path, [ponto(1, 'BLOCO A07 - Jersey Nazareno de Brito Nunes', 10, 10),
                          ponto(2, 'BLOCO G02 - NAI, Mespa, Veterinária', 110, 30),   # 10 m acima do prédio "UFAC"
                          ponto(3, 'Parque Zoobotanico', 900, 900)], [])
    a07 = b.local('A07')
    assert a07.oficiais[0]['como'] == 'dentro do contorno do OSM'
    generico = b.local('w2')
    assert generico.oficiais[0]['como'].startswith('a 10 m')
    assert generico.codigo == 'G02' and generico.codigo_fonte.startswith('título no mapa oficial')
    assert generico.nome == 'BLOCO G02 - NAI, Mespa, Veterinária'     # nome genérico "UFAC" dá lugar ao do mapa oficial
    zoo = [l for l in b.locais.values() if l.tipo == 'ponto']
    assert len(zoo) == 1 and zoo[0].nome == 'Parque Zoobotanico'


def test_predios_com_mesmo_codigo_viram_um_local(tmp_path):
    b = montar(tmp_path, [], [])
    b05 = b.local('B05')
    assert b05.osm == ['way/4', 'way/5'] and len(b05.aneis) == 2


def test_conflito_de_codigo_vira_aviso(tmp_path):
    b = montar(tmp_path, [ponto(1, 'BLOCO B04 - CCET', 10, 10)], [])
    assert b.local('A07').codigo == 'A07'
    assert b.conflitos and 'B04' in b.conflitos[0]


def test_ligacao_automatica_dos_blocos_do_nurca(tmp_path):
    b = montar(tmp_path,
               [ponto(1, 'BLOCO A07 - Jersey Nazareno de Brito Nunes', 10, 10), ponto(2, 'Bloco Djalma Batista', 110, 10),
                ponto(3, 'Anexo Djalma Batista', 210, 10)],
               [bloco('jersey-nazareno', 'Bloco Jersey Nazareno'), bloco('djalma-batista', 'Bloco Djalma Batista'),
                bloco('anexo-i', 'Bloco Anexo I ao Djalma Batista'), bloco('artes', 'Bloco de Artes'), bloco('bloco-75', 'Bloco 75')])
    nb = b.blocos_nurca
    assert nb['jersey-nazareno']['auto_local'] == 'A07'
    assert nb['djalma-batista']['auto_local'] == 'w2'                 # nome igual vence o "Anexo Djalma Batista"
    assert nb['anexo-i']['auto_local'] is None                        # "Anexo I" não é o mesmo que "Anexo"
    assert nb['artes']['auto_local'] is None                          # uma palavra só não basta
    assert nb['bloco-75']['auto_local'] is None


def test_comunicado_da_reitoria_da_codigo_e_liga_bloco(tmp_path):
    b = montar(tmp_path, [ponto(1, 'Bloco Omar Sabino de Paula', 210, 10), ponto(2, 'BLOCO G03 - Medicina', 110, 10)],
               [bloco('francisco-mangabeira', 'Bloco Francisco Mangabeira')],
               reitoria=[{'nome_antigo': 'Omar Sabino', 'estacionamento': 'G', 'bloco': 'G01', 'uso': 'Salas de Engenharia Civil'},
                         {'nome_antigo': 'Francisco Magabeira', 'estacionamento': 'G', 'bloco': 'G03', 'uso': 'Salas de Medicina'}])
    assert b.local('G01').chave == 'w3' and 'Reitoria' in b.local('G01').codigo_fonte
    assert b.blocos_nurca['francisco-mangabeira']['auto_local'] == 'w2'
    assert 'Reitoria' in b.blocos_nurca['francisco-mangabeira']['auto_motivo']


def test_mapa_geojson_tem_camadas_e_rotulos(tmp_path):
    b = montar(tmp_path, [ponto(1, 'Parque Zoobotanico', 900, 900)], [])
    m = b.mapa()
    assert {f['properties']['chave'] for f in m['predios']['features']} >= {'A07', 'B05', 'w3'}
    assert any(r['codigo'] == 'A07' for r in m['rotulos'])
    assert m['pontos']['features'][0]['properties']['ponto'] == 'oficial'
