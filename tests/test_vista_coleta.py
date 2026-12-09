"""Pacote A (Mapa): coletores da vista do campus com respostas gravadas (nada vai para a internet nos testes).

- tests/dados/overpass_vista_2026-12-06.json.gz: resposta real da Overpass de 06/12/2026 para a consulta de coleta/osm_extra.py.
- tests/dados/proppi/*.html.gz: páginas reais da PROPPI de 06/12/2026, com nomes e telefones de pessoas trocados por
  valores fictícios ("Pessoa Exemplo", "(68) 90000-0000") para conferir que o coletor não guarda nada disso.
"""
import gzip
import json
from pathlib import Path

import pytest

import coletar
from coleta import osm_extra, proppi
from coleta.cliente import ErroColeta

DADOS = Path(__file__).resolve().parent / 'dados'
URL_LISTA = proppi.LISTA


def resposta_overpass():
    with gzip.open(DADOS / 'overpass_vista_2026-12-06.json.gz', 'rb') as f:
        return json.loads(f.read().decode('utf-8'))


def pagina(nome):
    with gzip.open(DADOS / 'proppi' / (nome + '.html.gz'), 'rb') as f:
        return f.read().decode('utf-8')


class RespostaFalsa:
    def __init__(self, dados):
        self.status_code = 200
        self.content = json.dumps(dados).encode('utf-8')

    def json(self):
        return json.loads(self.content)


class ClienteFalso:
    """Devolve as respostas gravadas e anota cada pedido (para contar consultas e páginas)."""

    def __init__(self, sem_predios=False):
        self.posts, self.gets = [], []
        self.sem_predios = sem_predios

    def postar(self, url, dados, timeout=None, checar_robots=True):
        self.posts.append((url, dados['data']))
        r = resposta_overpass()
        if self.sem_predios:
            r['elements'] = [e for e in r['elements'] if 'building' not in (e.get('tags') or {})]
        return RespostaFalsa(r)

    def texto(self, url, **kw):
        self.gets.append(url)
        nome = url.rstrip('/').rsplit('/', 1)[-1].lower()
        if url.rstrip('/') == URL_LISTA:
            return pagina('lista')
        if nome in ('labvirpa', 'labfitotec', 'lbmca'):
            return pagina(nome)
        raise ErroColeta('%s respondeu HTTP 404.' % url)


# ------------------------------------------------------------------------------------------- OpenStreetMap
def test_consulta_overpass_unica_com_tudo_dentro_do_contorno_do_campus():
    q = osm_extra.consulta()
    assert q.count('out ') == 1 and 'rel(9579465)' in q and 'map_to_area->.campus' in q
    for chave in ('building', 'landuse', 'natural', 'leisure', 'amenity', 'highway', 'entrance', 'office', 'research', 'wheelchair',
                  'opening_hours'):
        assert 'nwr(area.campus)["%s"]' % chave in q
    assert 'node(area.campus)(if:count_tags() > 0)' in q


def test_processa_a_resposta_gravada_com_fonte_data_e_odbl():
    x = osm_extra.processar(resposta_overpass(), 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', '2026-12-06T02:36:21-05:00')
    f = x['fonte']
    assert f['licenca'] == 'ODbL 1.0' and 'colaboradores do OpenStreetMap' in f['atribuicao'] and f['consultas'] == 1
    assert f['base_osm_em'] == '2026-12-06T07:34:28Z' and f['coletado_em'].startswith('2026-12-06')
    r = x['resumo']
    assert r['predios'] == 119 and r['estacionamentos'] == 14 and r['estacionamentos_com_capacidade'] == 0
    assert r['predios_com_altura'] == 1 and r['predios_com_andares'] == 2 and r['arvores'] == 54
    tipos = {a['tipo'] for a in x['areas']}
    assert {'agua', 'mata', 'arbustos', 'pista', 'esporte', 'estacionamento', 'corredor', 'jardim', 'parque'} <= tipos
    pontos = {}
    for p in x['pontos']:
        pontos[p['tipo']] = pontos.get(p['tipo'], 0) + 1
    assert pontos['assento'] == 27 and pontos['lixeira'] == 6 and pontos['parada'] == 6
    # todas as etiquetas do prédio ficam guardadas (height, building:levels, roof:*...)
    geografia = next(p for p in x['predios'] if p['nome'] == 'Bloco de geografia')
    assert geografia['tags']['height'] == '3' and geografia['altura_m'] == 3.0
    # tudo dentro do contorno (o campus inteiro tem natural=grass no OSM)
    assert x['campus']['natural'] == 'grass' and x['contorno']
    estac = next(a for a in x['areas'] if a['tipo'] == 'estacionamento' and a['tags'].get('name') == 'Parking G')
    assert estac['tags']['access'] == 'permissive' and estac['tags']['fee'] == 'no'
    assert all(v['coords'] for v in x['vias']) and any(v['caminho'] for v in x['vias'])


def test_tipo_dos_pontos_e_areas_pelas_etiquetas():
    assert osm_extra.tipo_ponto({'amenity': 'toilets'}) == 'banheiro'
    assert osm_extra.tipo_ponto({'amenity': 'drinking_water'}) == 'bebedouro'
    assert osm_extra.tipo_ponto({'entrance': 'main'}) == 'entrada'
    assert osm_extra.tipo_ponto({'kerb': 'lowered'}) == 'rampa'
    assert osm_extra.tipo_ponto({'office': 'research'}) == 'pesquisa'
    assert osm_extra.tipo_ponto({'leisure': 'garden'}) == ''          # jardim é área verde, não ponto de esporte
    assert osm_extra._tipo_area({'natural': 'wood'}) == 'mata' and osm_extra._tipo_area({'landuse': 'grass'}) == 'grama'


def test_coletar_faz_uma_consulta_e_grava_o_extrato(tmp_path):
    c = ClienteFalso()
    destino = tmp_path / 'osm_extra.json'
    r = osm_extra.coletar(c, destino, registrar=lambda t: None, agora='2026-12-06T02:36:21-05:00')
    assert len(c.posts) == 1 and r['predios'] == 119
    gravado = json.loads(destino.read_text(encoding='utf-8'))
    assert gravado['fonte']['coletado_em'] == '2026-12-06T02:36:21-05:00'
    with pytest.raises(ErroColeta):
        osm_extra.coletar(ClienteFalso(sem_predios=True), tmp_path / 'outro.json', registrar=lambda t: None)
    assert not (tmp_path / 'outro.json').exists()


# ------------------------------------------------------------------------------------------- PROPPI
def test_lista_da_proppi_separa_os_campi():
    lista = proppi.ler_lista(pagina('lista'))
    rb = [x for x in lista if x['campus'] == 'Rio Branco']
    assert len(lista) == 14 and len(rb) == 6
    assert len({x['chave'] for x in lista}) == 14                    # LabFitoTec aparece nos dois campi com chaves diferentes
    assert rb[1]['sigla'] == 'LABVIRPA' and rb[1]['url'].endswith('/labvirpa')


def test_pagina_do_laboratorio_sem_nomes_nem_telefones():
    for nome, sigla in (('labvirpa', 'LABVIRPA'), ('labfitotec', 'LabFitoTec'), ('lbmca', 'LBMCA')):
        d = proppi.ler_laboratorio(pagina(nome), nome, sigla)
        texto_salvo = json.dumps(d, ensure_ascii=False)
        assert 'Pessoa Exemplo' not in texto_salvo and '90000' not in texto_salvo and '@' not in texto_salvo
        assert len(d['descricao']) > 60
    fito = proppi.ler_laboratorio(pagina('labfitotec'), 'Laboratório de Fitotecnia (LabFitoTec)', 'LabFitoTec')
    assert fito['areas'] == ['Ciências Agrárias', 'Ciências Exatas e da Terra', 'Tecnologia de Produtos Vegetais']
    virpa = proppi.ler_laboratorio(pagina('labvirpa'), 'Laboratório de Virologia Geral e Parasitologia (LABVIRPA)', 'LABVIRPA')
    assert virpa['local_texto'].startswith('se encontra no Bloco Laércio Wanderley da Nóbrega')
    # a frase sobre o laboratório de apoio (outro prédio) não vira a localização do LBMCA
    lbmca = proppi.ler_laboratorio(pagina('lbmca'), 'Laboratório de Biologia Molecular e Celular Aplicada (LBMCA)', 'LBMCA')
    assert 'BIONORTE' not in lbmca['local_texto']


def test_localizacao_so_liga_quando_o_texto_nomeia_o_predio(base):
    texto_virpa = 'se encontra no Bloco Laércio Wanderley da Nóbrega no complexo de Medicina Veterinária, Campus Sede'
    assert proppi.ligar_local(base, texto_virpa)[0] is None           # esse bloco não está no mapa com esse nome
    assert proppi.ligar_local(base, '')[0] is None
    chave, motivo = proppi.ligar_local(base, 'fica no Bloco A06, térreo')
    assert chave == base.local('A06').chave and 'A06' in motivo
    chave, _ = proppi.ligar_local(base, 'fica na Biblioteca Central, 1º andar')
    assert chave == base.local('A01').chave


def test_coletor_da_proppi_pede_so_as_paginas_do_campus_rio_branco():
    c = ClienteFalso()
    d = proppi.coletar(c, registrar=lambda t: None, agora='2026-12-06T02:41:42-05:00')
    assert len(c.gets) == 7                                             # a lista + os 6 laboratórios de Rio Branco
    assert len(d['laboratorios']) == 14 and d['fonte']['url'] == URL_LISTA
    assert len(d['avisos']) == 3                                        # 3 páginas não gravadas no teste: aviso, sem derrubar a coleta


def test_coletar_py_chama_as_partes_novas(tmp_path):
    assert {'osm_extra', 'proppi'} <= set(coletar.ARQUIVOS) and coletar.PARTES[:3] == ('osm', 'ufac', 'oficial')
    r = coletar.executar(('osm_extra', 'proppi'), pasta=tmp_path, registrar=lambda t: None, cliente=ClienteFalso())
    assert r['osm_extra']['ok'] and r['proppi']['ok'], r
    assert (tmp_path / 'osm_extra.json').is_file() and (tmp_path / 'proppi_laboratorios.json').is_file()
    status = json.loads((tmp_path / 'coleta.json').read_text(encoding='utf-8'))
    assert status['osm_extra']['ok'] and '1 consulta' in status['osm_extra']['mensagem']
