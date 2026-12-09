"""Rotas a pé num grafo pequeno montado à mão (coordenadas em metros em volta do campus)."""
import geo
import rotas


def p(x, y):
    """Ponto a x metros para leste e y metros para norte do centro de referência."""
    return list(geo.lonlat((x, y)))


def via(osm_id, tipo, pontos, nos, **tags):
    return {'osm': 'way/%d' % osm_id, 'tipo': tipo, 'nome': tags.pop('nome', ''), 'nos': nos,
            'coords': [p(*xy) for xy in pontos], 'tags': dict(tags, highway=tipo)}


def grafo_escada():
    """Dois caminhos de A (0,0) até B (100,0): reto por uma escada (100 m) ou contornando por rampa (200 m)."""
    return rotas.Grafo([
        via(1, 'footway', [(0, 0), (40, 0)], [1, 2]),
        via(2, 'steps', [(40, 0), (60, 0)], [2, 3]),
        via(3, 'footway', [(60, 0), (100, 0)], [3, 4]),
        via(4, 'footway', [(0, 0), (0, 50), (100, 50), (100, 0)], [1, 5, 6, 4]),
    ])


def test_rota_normal_usa_a_escada_e_avisa():
    g = grafo_escada()
    r = g.rota([tuple(p(0, 0))], [tuple(p(100, 0))])
    assert 99 <= r['distancia_m'] <= 101
    assert r['escadas'] == 1
    assert any('escada' in a for a in r['avisos'])


def test_rota_sem_escadas_contorna():
    g = grafo_escada()
    r = g.rota([tuple(p(0, 0))], [tuple(p(100, 0))], acessivel=True)
    assert 199 <= r['distancia_m'] <= 201
    assert r['escadas'] == 0
    assert r['acessivel'] is True


def test_sem_rota_sem_escadas_quando_so_ha_escada():
    g = rotas.Grafo([via(1, 'footway', [(0, 0), (40, 0)], [1, 2]), via(2, 'steps', [(40, 0), (60, 0)], [2, 3]),
                     via(3, 'footway', [(60, 0), (100, 0)], [3, 4])])
    # os dois lados se ligam pela escada; sem ela não há caminho (e o app não inventa uma ligação por cima da escada)
    r = g.rota([tuple(p(0, 0))], [tuple(p(100, 0))], acessivel=True)
    assert 'erro' in r and 'sem escadas' in r['erro']
    assert 'erro' not in g.rota([tuple(p(0, 0))], [tuple(p(100, 0))])


def test_ligacao_ate_o_predio_aparece_tracejada():
    g = rotas.Grafo([via(1, 'service', [(0, 0), (200, 0)], [1, 2])])
    predio = [tuple(p(90, 30)), tuple(p(110, 30)), tuple(p(110, 50)), tuple(p(90, 50))]
    r = g.rota([tuple(p(0, 0))], predio)
    assert 'erro' not in r
    tracejadas = [parte for parte in r['partes'] if not parte['mapeado']]
    assert tracejadas and 29 <= r['sem_caminho_mapeado_m'] <= 31
    assert r['passos'][-1]['texto'] == 'Chegada.'


def test_muito_longe_de_qualquer_via():
    g = rotas.Grafo([via(1, 'footway', [(0, 0), (50, 0)], [1, 2])])
    r = g.rota([tuple(p(0, 3000))], [tuple(p(50, 0))])
    assert 'erro' in r and 'Fora do campus' in r['erro']


def test_vias_proibidas_para_pedestre_ficam_fora():
    assert not rotas.caminhavel({'tipo': 'service', 'tags': {'access': 'private'}})
    assert rotas.caminhavel({'tipo': 'service', 'tags': {'access': 'private', 'foot': 'yes'}})
    assert not rotas.caminhavel({'tipo': 'motorway', 'tags': {}})
    assert not rotas.caminhavel({'tipo': 'footway', 'tags': {'foot': 'no'}})


def test_corredor_coberto_entra_no_grafo_e_liga_ao_resto():
    corredor = [p(0, 10), p(30, 10), p(30, 14), p(0, 14), p(0, 10)]
    g = rotas.Grafo([via(1, 'service', [(-100, 0), (100, 0)], [1, 2])], corredores=[corredor])
    assert g.corredores == 1 and g.ligacoes == 1
    r = g.rota([tuple(p(0, 12))], [tuple(p(30, 12))])
    assert 'erro' not in r
    assert r['distancia_m'] < 40          # atravessa o corredor, não volta para a rua


def test_diagonais_visiveis_em_poligono_em_l():
    # forma de L: a diagonal entre as pontas cruza o "vazio" e não pode entrar
    anel = [p(0, 0), p(20, 0), p(20, 10), p(10, 10), p(10, 20), p(0, 20), p(0, 0)]
    pares = rotas.diagonais_visiveis(anel)
    assert (1, 4) not in pares          # (20,0) -> (10,20) passa por fora
    assert (0, 3) in pares              # (0,0) -> (10,10) fica dentro


def quadrado(x0, y0, x1, y1):
    return [p(x0, y0), p(x1, y0), p(x1, y1), p(x0, y1), p(x0, y0)]


def grafo_com_predio():
    """Dois caminhos de pedestres (x = 0 e x = 100) que só se ligam por uma volta de 800 m ao sul,
    e um prédio no meio (x e y de 30 a 70)."""
    vias = [via(1, 'footway', [(0, 0), (0, 100)], [1, 2]),
            via(2, 'service', [(0, 0), (0, -300), (100, -300), (100, 0)], [1, 3, 4, 5]),
            via(3, 'footway', [(100, 0), (100, 100)], [5, 6])]
    predio = {'anel': quadrado(30, 30, 70, 70), 'rotulo': 'Bloco Teste', 'cantos': True}
    return rotas.Grafo(vias, obstaculos=[predio])


def cruza_o_predio(linha):
    x0, y0, x1, y1 = 30, 30, 70, 70
    for a, b in zip(linha, linha[1:]):
        for k in range(1, 20):
            x, y = geo.xy((a[0] + (b[0] - a[0]) * k / 20, a[1] + (b[1] - a[1]) * k / 20))
            if x0 + 0.5 < x < x1 - 0.5 and y0 + 0.5 < y < y1 - 0.5:
                return True
    return False


def test_area_aberta_contorna_o_predio_em_vez_de_dar_a_volta():
    g = grafo_com_predio()
    assert g.trechos_area_aberta > 0
    r = g.rota([tuple(p(0, 50))], [tuple(p(100, 50))])
    assert 'erro' not in r
    assert 100 < r['distancia_m'] < 140                # contorna o prédio; pela rua seriam uns 800 m
    assert not cruza_o_predio(r['linha'])
    assert any('ao lado de Bloco Teste' in x['texto'] for x in r['passos'])
    assert any('tracejados' in a for a in r['avisos'])


def test_sem_obstaculos_nao_ha_trecho_por_area_aberta():
    g = grafo_escada()
    assert g.trechos_area_aberta == 0 and not g.canto_de


def test_reta_pelos_cantos_do_predio_nao_passa():
    g = grafo_com_predio()
    # a diagonal de um canto afastado ao canto oposto passa exatamente pelos vértices, sem cruzar parede no meio
    assert not g.livre(geo.xy(p(28.9, 28.9)), geo.xy(p(71.1, 71.1)))
    assert g.livre(geo.xy(p(0, 50)), geo.xy(p(28, 75)))


def test_partida_dentro_do_predio_sai_pelos_cantos():
    g = grafo_com_predio()
    r = g.rota([tuple(p(50, 50))], [tuple(p(100, 100))])     # GPS de quem está dentro do prédio
    assert 'erro' not in r and r['distancia_m'] < 120


def test_codigo_do_bloco_na_etiqueta_ref():
    from coleta import osm
    assert osm.codigo_da_ref('A6') == 'A06' and osm.codigo_da_ref('bloco b-12') == 'B12'
    assert osm.codigo_da_ref('UFAC-1') == '' and osm.codigo_da_ref('') == ''
    assert osm.codigo_e_origem('Bloco A06 - SI', {'ref': 'B01'}) == ('A06', 'nome')
    assert osm.codigo_e_origem('Prédio da Reitoria', {'ref': 'A3'}) == ('A03', 'ref')


def test_passos_dizem_para_que_lado_virar():
    g = rotas.Grafo([via(1, 'footway', [(0, 0), (100, 0)], [1, 2]), via(2, 'service', [(100, 0), (100, 100)], [2, 3], nome='Ronda UFAC')])
    r = g.rota([tuple(p(0, 0))], [tuple(p(100, 100))])
    textos = [x['texto'] for x in r['passos']]
    assert textos[0] == 'Saia da partida por caminho de pedestres.'
    assert textos[1] == 'Vire à esquerda em Ronda UFAC (via interna).'
