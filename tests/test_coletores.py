"""Leitura das páginas da UFAC, do mapa oficial e do extrato do OSM (trechos com a mesma estrutura das páginas reais)."""
import pytest

from coleta import oficial, osm, ufac
from coleta.cliente import BloqueadoPeloRobots, Cliente

CALENDARIO = """<div id="content">
<a href="https://www.ufac.br/site/academico/calendario-academico/espaco_fisico_dos_cursos_de_graduacao___2026-2.pdf/view">Distribuição dos Cursos de Graduação por Bloco e Sala – 2º Semestre Letivo – 2026 – Campus Rio Branco (Publicado em 05/11/2026)</a>
<a href="https://www.ufac.br/site/academico/calendario-academico/espaco_fisico_dos_cursos_de_graduacao___2025-2.pdf">Distribuição do Espaço Físico Acadêmico por Bloco - Campus Rio Branco - 2º Semestre Letivo de 2025 (Publicado em: 24/10/2025)</a>
<a href="/site/academico/calendario-academico/calendario-2026.pdf">Calendário Acadêmico 2026</a>
</div>"""

CURSO = """<html><head><title>Sistemas de Informação — Universidade Federal do  Acre</title></head><body><div id="content">
<div class="visualClear"><div class="visualClear"><strong>Segunda-feira à Sexta-feira</strong></div><div class="visualClear"><strong>(07h30 às 16h30)</strong></div>
<div class="visualClear">Horário de funcionamento da coordenação</div><div class="visualClear"><br/></div>
<div class="visualClear"><div class="visualClear"><strong>Bloco A06 - Térreo, sala 04</strong></div></div><div class="visualClear">Localização da coordenação</div></div>
</div></body></html>"""

COMUNICADO = """<div id="content"><span>publicado</span>: <span>06/11/2026 12h17</span>
<p>- Francisco Magabeira: Estacionamento G - Bloco G3 - Salas de Medicina</p>
<p>- Omar Sabino: Estacionamento G - Bloco G1 - Salas de Engenharia Civil</p>
<p>Texto que não é item.</p></div>"""

CURSOS = """<div id="content">Campus Rio Branco
CCBN – Centro de Ciências Biológicas e da Natureza
Física
CCET – Centro de Ciências Exatas e Tecnológicas
Engenharia Civil
Sistemas de Informação
Campus Floresta
CMULTI - Centro Multidisciplinar
Direito</div>"""

MAPA_OFICIAL = """<script>
    var image = "administrativo.png";
    var beachMarker = new google.maps.Marker({
     position: {lat: -9.956854, lng: -67.864242},
     map: map,
     title: "Bloco ClÃ³vis Barros FranÃ§a",
     content:"Laboratórios Sistemas de Informação, Coordenação SI.",
     icon: image,
   });
        var image = "estudante.png";
    var beachMarker = new google.maps.Marker({
     position: {lat: -9.957211, lng: -67.864242},
     map: map,
     title: "BLOCO A07 - Jersey Nazareno de Brito Nunes",
     content:"Sala de Aula SI, Sala de Aula Matemática",
     icon: image,
   });
</script>"""


def test_escolhe_a_distribuicao_mais_recente_e_tira_o_view():
    link = ufac.achar_pdf_nurca(CALENDARIO)
    assert link['semestre'] == '2026.2'
    assert link['publicado_em'] == '2026-11-05'
    assert link['url'].endswith('espaco_fisico_dos_cursos_de_graduacao___2026-2.pdf')


def test_le_localizacao_da_coordenacao():
    dados = ufac.ler_coordenacao(CURSO)
    assert dados['local_texto'] == 'Bloco A06 - Térreo, sala 04'
    assert dados['horario_texto'] == 'Segunda-feira à Sexta-feira (07h30 às 16h30)'
    assert ufac.interpretar_local(dados['local_texto']) == {'bloco': 'A06', 'andar': 0, 'sala': '04'}
    assert ufac.interpretar_local('Bloco G01 - Térreo, sala identificada') == {'bloco': 'G01', 'andar': 0, 'sala': ''}


def test_comunicado_da_reitoria_e_centros():
    itens, publicado = ufac.ler_comunicado_blocos(COMUNICADO)
    assert publicado == '2026-11-06'
    assert itens == [
        {'nome_antigo': 'Francisco Magabeira', 'estacionamento': 'G', 'bloco': 'G03', 'uso': 'Salas de Medicina'},
        {'nome_antigo': 'Omar Sabino', 'estacionamento': 'G', 'bloco': 'G01', 'uso': 'Salas de Engenharia Civil'}]
    centros = ufac.ler_centros(CURSOS)
    assert centros == {'CCBN': ['Física'], 'CCET': ['Engenharia Civil', 'Sistemas de Informação']}


def test_mapa_oficial_marcadores_e_codificacao_dupla():
    pontos = oficial.ler_html(MAPA_OFICIAL)
    assert [p['titulo'] for p in pontos] == ['Bloco Clóvis Barros França', 'BLOCO A07 - Jersey Nazareno de Brito Nunes']
    assert pontos[0]['categoria'] == 'Administrativo'
    assert pontos[1]['categoria'] == 'Ensino e estudantes'
    assert pontos[0]['lonlat'] == [-67.864242, -9.956854]
    assert pontos[0]['conteudo'] == 'Laboratórios Sistemas de Informação, Coordenação SI'
    # texto com trechos certos e estragados ao mesmo tempo
    assert oficial.consertar('Bloco LÃºcia (Nutrição)') == 'Bloco Lúcia (Nutrição)'
    assert oficial.consertar('SÃO PAULO') == 'SÃO PAULO'


def test_arquivo_salvo_sem_marcadores_da_erro():
    with pytest.raises(Exception):
        oficial.de_arquivo('<html>outra página</html>', 'x.html')


class _Resposta:
    def __init__(self, status, texto=''):
        self.status_code, self.text, self.content = status, texto, texto.encode()


class _Sessao:
    def __init__(self, robots):
        self.robots, self.headers, self.pedidos = robots, {}, []

    def get(self, url, timeout=None):
        self.pedidos.append(url)
        if url.endswith('/robots.txt'):
            return _Resposta(200, self.robots)
        return _Resposta(200, 'conteúdo')


def test_cliente_respeita_robots_txt():
    sessao = _Sessao('User-agent: *\nDisallow: /\n')
    c = Cliente(sessao=sessao)
    with pytest.raises(BloqueadoPeloRobots):
        c.baixar('https://sistemas.ufac.br/mapa/', usar_cache=False)
    assert sessao.pedidos == ['https://sistemas.ufac.br/robots.txt']   # a página em si nunca foi pedida
    livre = _Sessao('User-agent: *\nDisallow: /admin\n')
    assert Cliente(sessao=livre).baixar('https://www.ufac.br/site/cursos', usar_cache=False) == 'conteúdo'.encode()


# ---------------------------------------------------------------- OSM
def _quadrado(lon, lat, lado):
    return [{'lon': lon, 'lat': lat}, {'lon': lon + lado, 'lat': lat}, {'lon': lon + lado, 'lat': lat + lado},
            {'lon': lon, 'lat': lat + lado}, {'lon': lon, 'lat': lat}]


def _resposta_overpass():
    lon0, lat0 = -67.87, -9.96
    contorno = _quadrado(lon0, lat0, 0.01)
    return {'osm3s': {'timestamp_osm_base': '2026-11-28T18:42:50Z'}, 'elements': [
        {'type': 'relation', 'id': osm.RELACAO_CAMPUS, 'tags': {'name': 'Universidade Federal do Acre', 'wheelchair': 'limited'},
         'members': [{'type': 'way', 'ref': 1, 'role': 'outer', 'geometry': contorno[:3]},
                     {'type': 'way', 'ref': 2, 'role': 'outer', 'geometry': contorno[2:]}]},
        {'type': 'way', 'id': 10, 'tags': {'building': 'university', 'name': 'Bloco A06 - Sistemas da Informação'},
         'nodes': [1, 2, 3, 4, 1], 'geometry': _quadrado(lon0 + 0.002, lat0 + 0.002, 0.0003)},
        {'type': 'way', 'id': 11, 'tags': {'building': 'yes', 'name': 'UFAC'},
         'nodes': [5, 6, 7, 8, 5], 'geometry': _quadrado(lon0 + 0.004, lat0 + 0.004, 0.0003)},
        {'type': 'way', 'id': 12, 'tags': {'building': 'yes'}, 'nodes': [9, 10, 11, 12, 9],
         'geometry': _quadrado(lon0 + 0.02, lat0 + 0.02, 0.0003)},          # fora do campus
        {'type': 'way', 'id': 13, 'tags': {'indoor': 'corridor'}, 'nodes': [13, 14, 15, 16, 13],
         'geometry': _quadrado(lon0 + 0.0023, lat0 + 0.002, 0.0001)},
        {'type': 'way', 'id': 20, 'tags': {'highway': 'service', 'name': 'Ronda UFAC'}, 'nodes': [100, 101],
         'geometry': [{'lon': lon0, 'lat': lat0 + 0.005}, {'lon': lon0 + 0.009, 'lat': lat0 + 0.005}]},
        {'type': 'way', 'id': 21, 'tags': {'highway': 'steps'}, 'nodes': [101, 102],
         'geometry': [{'lon': lon0 + 0.009, 'lat': lat0 + 0.005}, {'lon': lon0 + 0.009, 'lat': lat0 + 0.006}]},
        {'type': 'node', 'id': 500, 'lat': lat0 + 0.001, 'lon': lon0 + 0.001, 'tags': {'highway': 'bus_stop'}},
        {'type': 'node', 'id': 501, 'lat': lat0 + 0.001, 'lon': lon0 + 0.001, 'tags': {'natural': 'tree'}},
    ]}


def test_processar_extrato_do_osm():
    ext = osm.processar(_resposta_overpass(), 'https://overpass.teste', None, '2026-11-28T13:44:56-05:00')
    r = ext['resumo']
    assert r['predios'] == 2                       # o terceiro prédio está fora do campus
    assert r['predios_com_nome'] == 1 and r['predios_nome_generico'] == 1
    assert r['predios_com_codigo_no_nome'] == 1
    assert r['paradas_onibus'] == 1 and r['corredores_cobertos'] == 1 and r['escadas_no_campus'] == 1
    assert [p['codigo'] for p in ext['predios']] == ['A06', '']
    assert [p['tipo'] for p in ext['pontos']] == ['parada']        # árvore não entra
    assert ext['fonte']['base_osm_em'] == '2026-11-28T18:42:50Z'
    assert len(ext['contorno']) == 1 and ext['contorno'][0][0][0] == ext['contorno'][0][0][-1]


def test_codigo_do_nome_e_costura():
    assert osm.codigo_do_nome('Bloco A06 - Sistemas da Informação') == 'A06'
    assert osm.codigo_do_nome('BLOCO G2 - NAI') == 'G02'
    assert osm.codigo_do_nome('Anexo Bloco A05') == ''
    anel = osm.costurar([[[0, 0], [1, 0]], [[1, 1], [1, 0]], [[1, 1], [0, 1], [0, 0]]])
    assert len(anel) == 1 and anel[0][0] == anel[0][-1] and len(anel[0]) == 5
