import math

import geo
import texto


def test_normalizar_tira_acento_e_pontuacao():
    assert texto.normalizar('Bloco A-06: Sistemas da Informação') == 'bloco a 06 sistemas da informacao'
    assert texto.slug('Coordenação  de Matemática') == 'coordenacao-de-matematica'


def test_tokens_junta_codigo_de_bloco_so_quando_e_codigo():
    assert texto.tokens('Bloco A 06') == ['bloco', 'a06']
    assert texto.tokens('BLOCO G02 - NAI') == ['bloco', 'g02', 'nai']
    assert texto.tokens('A-7') == ['a07']
    # "salas 2 a 4" não pode virar o bloco A04
    assert 'a04' not in texto.tokens('Salas 2 a 4 possuem uso compartilhado')
    # numa consulta digitada, "a 6" vira A06
    assert texto.tokens('a 6', consulta=True) == ['a06']


def test_comparacao_de_nomes_de_blocos():
    sig = texto.significativas
    assert sig('Bloco Jersey Nazareno') == ['jersey', 'nazareno']
    assert sig('BLOCO A07 - Jersey Nazareno de Brito Nunes') == ['jersey', 'nazareno', 'brito', 'nunes']
    assert texto.contidas(sig('Bloco Jersey Nazareno'), sig('BLOCO A07 - Jersey Nazareno de Brito Nunes'))
    # erro de digitação no comunicado da Reitoria: Magabeira x Mangabeira
    assert texto.mesmas_palavras(sig('Bloco Francisco Mangabeira'), sig('Francisco Magabeira'))
    # "Anexo I" não é o mesmo que "Anexo"
    assert not texto.mesmas_palavras(sig('Bloco Anexo I ao Djalma Batista'), sig('Anexo Djalma Batista'))
    assert not texto.parecidas('artes', 'arte')


def test_distancia_haversine():
    # 0,001 grau de latitude perto do equador ~ 110,6 m
    d = geo.distancia((-67.86, -9.95), (-67.86, -9.951))
    assert 110 < d < 112


def test_poligono_area_e_centroide():
    # quadrado de ~100 m x ~100 m
    dx = 100 / geo.KX
    dy = 100 / geo.KY
    anel = [(geo.LON0, geo.LAT0), (geo.LON0 + dx, geo.LAT0), (geo.LON0 + dx, geo.LAT0 + dy), (geo.LON0, geo.LAT0 + dy), (geo.LON0, geo.LAT0)]
    area, centro = geo.area_centroide(anel)
    assert math.isclose(area, 10000, rel_tol=0.01)
    assert math.isclose(centro[0], geo.LON0 + dx / 2, rel_tol=1e-6)
    assert geo.ponto_no_poligono(centro, [anel])
    assert not geo.ponto_no_poligono((geo.LON0 + 2 * dx, geo.LAT0), [anel])
    fora = (geo.LON0 + dx + 20 / geo.KX, geo.LAT0 + dy / 2)
    assert math.isclose(geo.distancia_ao_poligono(fora, [anel]), 20, rel_tol=0.02)


def test_projetar_no_segmento():
    a, b = (geo.LON0, geo.LAT0), (geo.LON0 + 100 / geo.KX, geo.LAT0)
    d, t, q = geo.projetar_no_segmento((geo.LON0 + 50 / geo.KX, geo.LAT0 + 10 / geo.KY), a, b)
    assert math.isclose(d, 10, rel_tol=0.01)
    assert math.isclose(t, 0.5, rel_tol=0.01)
