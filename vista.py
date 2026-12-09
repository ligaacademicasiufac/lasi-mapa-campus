"""Vista do campus (pacote A da expansão de 05/12/2026): mapa só com os dados do campus, maquete 3D, estacionamentos e
pesquisa.

Públicas:
  /vista             MapLibre GL JS sem tiles de fora: fundo liso, área do campus, o que está fora do contorno coberto,
                     verde, água, caminhos, estacionamentos e prédios por categoria. Modos "Vista aérea" e "Maquete 3D".
  /vista/lista       a mesma informação em texto (alternativa à vista em WebGL)
  /vista/painel      painel do prédio ou do estacionamento escolhido (fragmento HTML que a vista põe na lateral)
  /api/vista.json    camadas da vista (GeoJSON)
  /estacionamentos   vagas, vagas reservadas, cobertura, acesso e blocos mais perto a pé
  /pesquisa          laboratórios e salas de pesquisa por bloco (PROPPI, mapa oficial, OSM e cadastro da equipe)
Equipe (/equipe/vista): levantamento dos estacionamentos, categoria dos prédios e prédio de cada laboratório da PROPPI.

Altura na maquete: etiqueta height do OSM; senão building:levels x 3 m; senão os andares do levantamento em campo x 3 m;
senão 1 andar (3 m), marcado "altura estimada". Categoria: equipe, etiquetas do OSM, nome, mapa oficial, NURCA.
Fontes dos dados: data/osm_campus.json e data/osm_extra.json (OpenStreetMap, ODbL), data/mapa_oficial.json,
data/ufac_espacos.json (NURCA) e data/proppi_laboratorios.json (PROPPI); o resto vem do banco (uso real).
"""
import functools
import math
import os
import re
import threading
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

import auditoria
import cadastro
import config
import db
import geo
import icones
import pontos
import seguranca
import texto
from coleta import osm_extra as coleta_osm_extra
from coleta import proppi as coleta_proppi
from coleta.arquivo import ler_json

bp = Blueprint('vista', __name__)
bp_equipe = Blueprint('equipe', __name__, url_prefix='/equipe/vista')

ALTURA_ANDAR_M = 3.0
CORREDOR_BASE_M, CORREDOR_TOPO_M = 2.4, 3.0      # corredor coberto: laje fina, altura simbólica
CATEGORIAS = {                                   # ordem da legenda
    'ensino': {'nome': 'Ensino', 'cor': '#787bf5'},
    'pesquisa': {'nome': 'Pesquisa e laboratórios', 'cor': '#159a8c'},
    'administracao': {'nome': 'Administração', 'cor': '#5d6b8a'},
    'servicos': {'nome': 'Serviços', 'cor': '#d99a1e'},
    'alimentacao': {'nome': 'Alimentação', 'cor': '#e06a3b'},
    'esporte': {'nome': 'Esporte', 'cor': '#4c9a3c'},
    'saude': {'nome': 'Saúde', 'cor': '#cf4b7f'},
    'outros': {'nome': 'Outros', 'cor': '#a5a5b2'},
}
# etiquetas do OSM que dizem a categoria (a primeira que casa vale)
TAGS_CATEGORIA = (
    ('alimentacao', (('amenity', ('restaurant', 'cafe', 'fast_food', 'food_court', 'canteen')),)),
    ('saude', (('amenity', ('clinic', 'hospital', 'doctors', 'dentist', 'pharmacy', 'veterinary')), ('healthcare', None))),
    ('esporte', (('leisure', ('sports_centre', 'sports_hall', 'stadium', 'swimming_pool', 'pitch', 'fitness_centre')),
                 ('building', ('sports_hall', 'sports_centre', 'grandstand', 'stadium')), ('sport', None))),
    ('pesquisa', (('amenity', ('research_institute',)), ('office', ('research',)), ('research', None), ('building', ('laboratory',)))),
    ('administracao', (('amenity', ('townhall',)), ('office', ('government', 'administrative', 'union', 'association')),
                       ('building', ('office',)))),
    ('servicos', (('amenity', ('bank', 'atm', 'post_office', 'toilets', 'theatre', 'arts_centre', 'conference_centre',
                               'events_venue', 'community_centre', 'shelter', 'kindergarten')), ('shop', None))),
    ('ensino', (('amenity', ('library', 'school', 'college', 'university')), ('building', ('school', 'college', 'kindergarten')))),
)
# palavras do nome (sem acento, minúsculas). Num nome, vale a palavra que aparece primeiro ("Bloco Mestrado em Medicina":
# mestrado). "Bloco" sozinho não diz nada: sem outra pista o prédio fica em "Outros" até a equipe definir.
PALAVRAS = (
    ('ensino', ('sala de aula', 'salas de aula', 'ensino', 'biblioteca', 'colegio', 'escola', 'aplicacao', 'centro de ciencias',
                'curso', 'cursos', 'licenciatura', 'bacharelado', 'medicina', 'engenharia', 'geografia', 'historia', 'letras',
                'matematica', 'fisica', 'quimica', 'biologia', 'direito', 'pedagogia', 'enfermagem', 'nutricao', 'agronomia',
                'veterinaria', 'zootecnia', 'educacao', 'artes', 'artes cenicas', 'musica', 'filosofia', 'ciencias sociais',
                'economia', 'contabeis', 'jornalismo', 'psicologia', 'sistemas de informacao', 'sistemas da informacao',
                'florestal', 'ccet', 'cfch', 'ccbn', 'cela', 'ccsd', 'ccjsa', 'salas multifuncionais')),
    ('pesquisa', ('laboratorio', 'laboratorios', 'pesquisa', 'pesquisas', 'bionorte', 'mestrado', 'mestrados', 'doutorado',
                  'pos graduacao', 'centro de excelencia', 'centro de estudos', 'herbario', 'incubadora', 'arqueologia',
                  'antropologia')),
    ('saude', ('hospital', 'clinica', 'saude', 'ambulatorio', 'farmacia', 'odontologia', 'enfermaria')),
    ('esporte', ('ginasio', 'quadra', 'piscina', 'esporte', 'esportes', 'esportivo', 'poliesportivo', 'estadio', 'atletismo',
                 'musculacao', 'ginastica')),
    ('alimentacao', ('restaurante', 'cantina', 'lanchonete', 'cafe', 'cafeteria', 'ru', 'refeitorio', 'quiosque')),
    ('administracao', ('reitoria', 'pro reitoria', 'pro reitorias', 'prefeitura', 'prefcam', 'administracao central', 'diretoria',
                       'secretaria', 'almoxarifado', 'protocolo', 'nti', 'garagem', 'transporte', 'gabinete', 'proplan',
                       'prograd', 'proad', 'progep', 'proex', 'propeg', 'proppi', 'nurca', 'ouvidoria', 'arquivo central',
                       'patrimonio', 'patrimonial', 'deposito', 'adufac', 'sindicato', 'ascom', 'coordenacoes')),
    ('servicos', ('nai', 'banco', 'agencia', 'correio', 'correios', 'grafica', 'reprografia', 'xerox', 'auditorio',
                  'anfiteatro', 'teatro', 'convivencia', 'convencoes', 'livraria', 'creche', 'guarita', 'portaria', 'museu',
                  'editora', 'vigilancia', 'dce', 'diretorio central')),
)
_RE_PALAVRAS = [(cat, p, re.compile(r'(?:^| )%s(?: |$)' % re.escape(p))) for cat, lista in PALAVRAS for p in lista]


@functools.lru_cache(maxsize=4096)
def categoria_pelo_nome(nome):
    """(categoria, palavra) da palavra conhecida que aparece primeiro no nome, ou (None, None)."""
    n = texto.normalizar(nome)
    if not n:
        return None, None
    melhor = None
    for i, (cat, palavra, rx) in enumerate(_RE_PALAVRAS):
        m = rx.search(n)
        if m and (melhor is None or (m.start(), i) < melhor[0]):
            melhor = ((m.start(), i), cat, palavra)
    return (melhor[1], melhor[2]) if melhor else (None, None)
OFICIAL_CATEGORIA = {'Administrativo': 'administracao', 'Ensino e estudantes': 'ensino', 'Alimentação': 'alimentacao'}
PESQUISA_RE = re.compile(r'laborat|pesquisa|mestrado|doutorado|bionorte|herb[áa]rio', re.I)
# camadas do extrato ampliado (coleta/osm_extra.py) -> camada da vista
CAMADA_AREA = {'grama': 'verde', 'jardim': 'verde', 'parque': 'verde', 'cultivo': 'verde', 'mata': 'mata', 'arbustos': 'mata',
               'agua': 'agua', 'alagado': 'agua', 'esporte': 'esporte', 'pista': 'esporte', 'pedestres': 'pedestres',
               'obra': 'obra'}
CAMINHOS = {'footway', 'path', 'pedestrian', 'steps', 'corridor', 'cycleway', 'bridleway'}
PISOS = {'asphalt': 'asfalto', 'concrete': 'concreto', 'paving_stones': 'bloquete', 'sett': 'paralelepípedo',
         'paved': 'pavimentado', 'unpaved': 'sem pavimento', 'gravel': 'cascalho', 'dirt': 'terra', 'ground': 'terra',
         'grass': 'grama', 'sand': 'areia', 'compacted': 'chão batido', 'wood': 'madeira', 'metal': 'metal', 'tiles': 'lajota'}
# referência legal das vagas reservadas (não é dado: só a conta sobre o total levantado)
LEI_PCD = ('Lei nº 13.146/2015 (Estatuto da Pessoa com Deficiência), art. 47, § 1º: 2% das vagas, no mínimo 1',
           'https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13146.htm')
LEI_IDOSOS = ('Lei nº 10.741/2003 (Estatuto da Pessoa Idosa), art. 41: 5% das vagas',
              'https://www.planalto.gov.br/ccivil_03/leis/2003/l10.741.htm')
COBERTO = {'sim': 'Sim', 'nao': 'Não', 'parcial': 'Em parte'}
ACESSO = {'livre': 'Livre', 'servidores': 'Só servidores', 'restrito': 'Restrito'}
COBRANCA = {'sim': 'Pago', 'nao': 'Gratuito'}
ACESSO_OSM = {'yes': 'Livre', 'permissive': 'Livre (permitido pela UFAC)', 'public': 'Livre', 'private': 'Restrito',
              'customers': 'Só clientes', 'permit': 'Com autorização', 'no': 'Fechado', 'employees': 'Só servidores'}
# ícones Lucide (licença ISC, https://lucide.dev) usados só pelo pacote A; entram no mesmo dicionário de icones.py
ICONES = {
    'box': "<path d='M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z'/><path d='m3.3 7 8.7 5 8.7-5'/><path d='M12 22V12'/>",
    'layers': "<path d='m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z'/><path d='m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65'/><path d='m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65'/>",
    'compass': "<path d='m16.24 7.76-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z'/><circle cx='12' cy='12' r='10'/>",
    'rotate-ccw': "<path d='M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8'/><path d='M3 3v5h5'/>",
    'list': "<path d='M3 12h.01'/><path d='M3 18h.01'/><path d='M3 6h.01'/><path d='M8 12h13'/><path d='M8 18h13'/><path d='M8 6h13'/>",
    'droplet': "<path d='M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z'/>",
    'armchair': "<path d='M19 9V6a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v3'/><path d='M3 16a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5a2 2 0 0 0-4 0v1.5a.5.5 0 0 1-.5.5h-9a.5.5 0 0 1-.5-.5V11a2 2 0 0 0-4 0z'/><path d='M5 18v2'/><path d='M19 18v2'/>",
    'trash-2': "<path d='M3 6h18'/><path d='M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6'/><path d='M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2'/><path d='M10 11v6'/><path d='M14 11v6'/>",
    'bike': "<circle cx='18.5' cy='17.5' r='3.5'/><circle cx='5.5' cy='17.5' r='3.5'/><circle cx='15' cy='5' r='1'/><path d='M12 17.5V14l-3-3 4-3 2 3h2'/>",
    'banknote': "<rect width='20' height='12' x='2' y='6' rx='2'/><circle cx='12' cy='12' r='2'/><path d='M6 12h.01M18 12h.01'/>",
    'coffee': "<path d='M10 2v2'/><path d='M14 2v2'/><path d='M16 8a1 1 0 0 1 1 1v8a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V9a1 1 0 0 1 1-1h14a4 4 0 1 1 0 8h-1'/><path d='M6 2v2'/>",
    'pill': "<path d='m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z'/><path d='m8.5 8.5 7 7'/>",
    'heart-pulse': "<path d='M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z'/><path d='M3.22 12H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27'/>",
    'phone': "<path d='M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z'/>",
    'tree-deciduous': "<path d='M8 19a4 4 0 0 1-2.24-7.32A3.5 3.5 0 0 1 9 6.03V6a3 3 0 1 1 6 0v.04a3.5 3.5 0 0 1 3.24 5.65A4 4 0 0 1 16 19Z'/><path d='M12 19v3'/>",
    'camera': "<path d='M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z'/><circle cx='12' cy='13' r='3'/>",
    'image': "<rect width='18' height='18' x='3' y='3' rx='2' ry='2'/><circle cx='9' cy='9' r='2'/><path d='m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21'/>",
    'accessibility': "<circle cx='16' cy='4' r='1'/><path d='m18 19 1-7-6 1'/><path d='m5 8 3-3 5.5 3-2.36 3.5'/><path d='M4.24 14.5a5 5 0 0 0 6.88 6'/><path d='M13.76 17.5a5 5 0 0 0-6.88-6'/>",
    'trophy': "<path d='M6 9H4.5a2.5 2.5 0 0 1 0-5H6'/><path d='M18 9h1.5a2.5 2.5 0 0 0 0-5H18'/><path d='M4 22h16'/><path d='M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22'/><path d='M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22'/><path d='M18 2H6v7a6 6 0 0 0 12 0V2Z'/>",
    'car': "<path d='M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2'/><circle cx='7' cy='17' r='2'/><path d='M9 17h6'/><circle cx='17' cy='17' r='2'/>",
    'shopping-bag': "<path d='M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z'/><path d='M3 6h18'/><path d='M16 10a4 4 0 0 1-8 0'/>",
    'bath': "<path d='M9 6 6.5 3.5a1.5 1.5 0 0 0-1-.5C4.683 3 4 3.683 4 4.5V17a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5'/><path d='M10 5 8 7'/><path d='M2 12h20'/><path d='M7 19v2'/><path d='M17 19v2'/>",
    'umbrella': "<path d='M22 12a10.06 10.06 1 0 0-20 0Z'/><path d='M12 12v8a2 2 0 0 0 4 0'/><path d='M12 2v1'/>",
    'plug': "<path d='M12 22v-5'/><path d='M9 8V2'/><path d='M15 8V2'/><path d='M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z'/>",
    'x': "<path d='M18 6 6 18'/><path d='m6 6 12 12'/>",
    'filter': "<path d='M22 3H2l8 9.46V19l4 2v-8.54z'/>",
}
for _nome, _svg in ICONES.items():
    icones.SVG.setdefault(_nome, _svg)

_TRAVA = threading.Lock()
_CACHE = {}


def base():
    return current_app.extensions['repositorio'].atual()


# ------------------------------------------------------------------------------------------- arquivos de data/
def _arquivo(nome):
    """JSON de data/ lido uma vez por versão do arquivo (data e tamanho)."""
    arq = Path(current_app.config['DATA_DIR']) / nome
    try:
        st = arq.stat()
    except OSError:
        return None, ''
    marca = '%d-%d' % (st.st_mtime_ns, st.st_size)
    with _TRAVA:
        guardado = _CACHE.get(str(arq))
        if guardado and guardado[0] == marca:
            return guardado[1], marca
    dados = ler_json(arq, None)
    with _TRAVA:
        _CACHE[str(arq)] = (marca, dados)
    return dados, marca


def osm_extra():
    return _arquivo(coleta_osm_extra.ARQUIVO)[0]


def proppi():
    return _arquivo(coleta_proppi.ARQUIVO)[0]


def versao_dados(b):
    return '%s-%s-%s' % (b.versao, _arquivo(coleta_osm_extra.ARQUIVO)[1][-8:], _arquivo(coleta_proppi.ARQUIVO)[1][-8:])


def _memo(nome, b, montar):
    """Resultado guardado por versão dos dados públicos (os extratos só mudam quando a coleta roda)."""
    chave = (nome, versao_dados(b))
    with _TRAVA:
        if chave in _CACHE:
            return _CACHE[chave]
    valor = montar()
    with _TRAVA:
        for velha in [k for k in _CACHE if isinstance(k, tuple) and k[0] == nome]:
            del _CACHE[velha]
        _CACHE[chave] = valor
    return valor


# ------------------------------------------------------------------------------------------- prédios
def _tags_extra(b):
    return _memo('tags_extra', b, lambda: {p['osm']: p['tags'] for p in (osm_extra() or {}).get('predios', [])})


def tags_predio(b, local):
    """Etiquetas do maior contorno do prédio, completadas pelo extrato ampliado (que guarda todas)."""
    tags = dict(local.tags or {})
    extra = _tags_extra(b)
    for ref in local.osm:
        for k, v in (extra.get(ref) or {}).items():
            tags.setdefault(k, v)
    return tags


def _numero(valor):
    try:
        n = float(str(valor).strip().lower().replace(',', '.').replace('m', '').strip())
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def altura(tags, bloco=None):
    """(altura em m, andares ou None, de onde veio, estimada?). Ordem do pedido da equipe (brief de 05/12/2026)."""
    if tags.get('building') == 'roof':
        return CORREDOR_TOPO_M, None, 'cobertura sem paredes (building=roof): altura simbólica', True
    h = _numero(tags.get('height'))
    if h:
        return round(h, 1), None, 'altura no OSM (height=%s)' % tags['height'], False
    n = _numero(tags.get('building:levels'))
    if n and n >= 1:
        return round(n * ALTURA_ANDAR_M, 1), int(n), 'andares no OSM (building:levels=%s) x 3 m' % tags['building:levels'], False
    if bloco and (bloco.get('andares') or 0) >= 1:
        return bloco['andares'] * ALTURA_ANDAR_M, bloco['andares'], 'andares do levantamento em campo x 3 m', False
    return ALTURA_ANDAR_M, 1, 'altura estimada: 1 andar de 3 m até o levantamento em campo', True


def categoria(local, tags, equipe=None, nurca=False):
    """(categoria, de onde veio). Equipe > etiquetas do OSM > palavras do nome > mapa oficial > NURCA > nome 'Bloco...'."""
    if equipe:
        return equipe['categoria'], 'definida pela equipe em %s' % equipe['atualizado_em'][:10]
    if local.tipo == 'estacionamento':
        return 'outros', 'estacionamento'
    if tags.get('building') == 'roof':
        return 'outros', 'cobertura sem paredes no OSM'
    for cat, regras in TAGS_CATEGORIA:
        for chave, valores in regras:
            v = tags.get(chave)
            if v and (valores is None or v in valores):
                return cat, 'etiqueta %s=%s no OSM' % (chave, v)
    fontes = [(local.nome_osm, 'nome no OSM')] + [(p.get('titulo', ''), 'mapa oficial') for p in local.oficiais] + \
        [(p.get('conteudo', ''), 'mapa oficial') for p in local.oficiais]
    for nome, onde in fontes:
        cat, palavra = categoria_pelo_nome(nome)
        if cat:
            return cat, '%s ("%s")' % (onde, palavra)
    cats = [OFICIAL_CATEGORIA[p['categoria']] for p in local.oficiais if p.get('categoria') in OFICIAL_CATEGORIA]
    if cats:
        mais = max(set(cats), key=cats.count)
        return mais, 'mapa oficial da UFAC (%s)' % next(p['categoria'] for p in local.oficiais if OFICIAL_CATEGORIA.get(p.get('categoria')) == mais)
    if nurca:
        return 'ensino', 'salas de aula na distribuição do NURCA'
    return 'outros', 'sem informação nas fontes'


def categorias_equipe():
    return {r['local_chave']: dict(r) for r in db.todos('SELECT * FROM predio_categoria')}


def locais_com_nurca(b):
    """Prédios ligados a um bloco do NURCA (pela equipe ou pela ligação automática)."""
    vinc = cadastro.vinculos()
    saida = set()
    for k in b.blocos_nurca:
        loc, _, _ = cadastro.local_do_bloco(b, k, vinc)
        if loc is not None:
            saida.add(loc.chave)
    return saida


def info_predios(b):
    """{chave: {...}} com categoria, altura e rótulo de cada prédio e área pública do mapa (sem a lista de exclusões)."""
    ocultos = cadastro.locais_ocultos()
    equipe = categorias_equipe()
    nurca = locais_com_nurca(b)
    blocos = cadastro.blocos_cadastrados()
    saida = {}
    for l in b.locais.values():
        if l.chave in ocultos or l.tipo not in ('predio', 'area'):
            continue
        tags = tags_predio(b, l)
        cat, cat_fonte = categoria(l, tags, equipe.get(l.chave), l.chave in nurca)
        alt, andares, alt_fonte, estimada = altura(tags, blocos.get(l.chave))
        codigo = cadastro.codigo_local(b, l, blocos)
        saida[l.chave] = {'local': l, 'chave': l.chave, 'nome': l.nome, 'codigo': codigo, 'sem_nome': l.sem_nome and not codigo,
                          'categoria': cat, 'categoria_fonte': cat_fonte, 'altura': alt, 'andares': andares,
                          'altura_fonte': alt_fonte, 'estimada': estimada, 'tags': tags, 'telhado': tags.get('roof:shape', '')}
    return saida


# ------------------------------------------------------------------------------------------- camadas (GeoJSON)
def _feicao(polis, props):
    g_ = {'type': 'Polygon', 'coordinates': polis[0]} if len(polis) == 1 else {'type': 'MultiPolygon', 'coordinates': polis}
    return {'type': 'Feature', 'properties': props, 'geometry': g_}


def _fc(feicoes):
    return {'type': 'FeatureCollection', 'features': feicoes}


def _area_assinada(anel):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anel, anel[1:] + anel[:1])) / 2.0


def _orientar(anel, antihorario):
    return list(anel) if (_area_assinada(anel) > 0) == antihorario else list(reversed(anel))


def contorno(b):
    return (osm_extra() or {}).get('contorno') or (b.osm or {}).get('contorno') or []


def mascara(polis, folga=0.25):
    """Polígono que cobre tudo em volta do campus, com o contorno do campus como buraco."""
    pts = [c for p in polis for c in p[0]]
    if not pts:
        return None
    lons, lats = [c[0] for c in pts], [c[1] for c in pts]
    x0, x1, y0, y1 = min(lons) - folga, max(lons) + folga, min(lats) - folga, max(lats) + folga
    externo = _orientar([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], True)
    buracos = [_orientar(p[0], False) for p in polis]
    return {'type': 'Feature', 'properties': {}, 'geometry': {'type': 'Polygon', 'coordinates': [externo] + buracos}}


def estacionamentos_osm(b):
    """Estacionamentos do OSM no campus: [{'osm', 'nome', 'nome_osm', 'tags', 'aneis', 'centro', 'area_m2', 'chave'}]."""
    extra = osm_extra()
    fonte = [a for a in (extra or {}).get('areas', []) if a['tipo'] == 'estacionamento'] or \
        [a for a in (b.osm or {}).get('areas', []) if a['tipo'] == 'estacionamento']
    saida = []
    for a in fonte:
        nome_osm = (a.get('nome') or a.get('tags', {}).get('name') or '').strip()
        m = re.fullmatch(r'parking\s+([a-z0-9]{1,3})', nome_osm, re.I)
        nome = ('Estacionamento %s' % m.group(1).upper()) if m else (nome_osm or '')
        saida.append({'osm': a['osm'], 'nome': nome, 'nome_osm': nome_osm, 'tags': a.get('tags', {}), 'aneis': a['aneis'],
                      'centro': a['centro'], 'area_m2': a.get('area_m2', 0), 'chave': b.por_osm.get(a['osm'], '')})
    saida.sort(key=lambda e: (not e['nome'], texto.normalizar(e['nome']), e['osm']))
    return saida


def camadas_fixas(b):
    """Camadas que só mudam com a coleta: contorno, máscara, verde, água, esporte, vias, caminhos, corredores, árvores."""
    def montar():
        extra = osm_extra() or {}
        polis = contorno(b)
        grupos = {'verde': [], 'mata': [], 'agua': [], 'esporte': [], 'pedestres': [], 'obra': []}
        areas = extra.get('areas') if extra else None
        if areas is None:      # sem o extrato ampliado: o que o extrato principal tem
            areas = [dict(a, tipo={'lazer': 'parque'}.get(a['tipo'], a['tipo'])) for a in (b.osm or {}).get('areas', [])]
        corredores = []
        for a in areas:
            camada = CAMADA_AREA.get(a['tipo'])
            if a['tipo'] == 'corredor' and a.get('aneis'):
                corredores.append(_feicao(a['aneis'], {'osm': a['osm'], 'base': CORREDOR_BASE_M, 'altura': CORREDOR_TOPO_M}))
            elif camada and a.get('aneis'):
                grupos[camada].append(_feicao(a['aneis'], {'osm': a['osm'], 'tipo': a['tipo'], 'nome': a.get('nome', '')}))
        vias = []
        fonte_vias = extra.get('vias') if extra else [dict(v, highway=v['tipo']) for v in (b.osm or {}).get('vias', []) if v.get('no_campus')]
        for v in fonte_vias or []:
            tags = v.get('tags', {})
            caminho = v['highway'] in CAMINHOS
            vias.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': geo.simplificar(v['coords'], 0.5)},
                         'properties': {'osm': v['osm'], 'tipo': 'caminho' if caminho else ('servico' if v['highway'] == 'service' else 'rua'),
                                        'escada': v['highway'] == 'steps', 'coberto': tags.get('covered') == 'yes',
                                        'piso': PISOS.get(tags.get('surface', ''), tags.get('surface', '')), 'nome': v.get('nome', '')}})
        arvores, fileiras = [], []
        for p in extra.get('pontos', []) if extra else []:
            if p['tipo'] == 'arvore':
                arvores.append({'type': 'Feature', 'properties': {'osm': p['osm']}, 'geometry': {'type': 'Point', 'coordinates': p['lonlat']}})
        for a in areas:
            if a['tipo'] == 'fileira_arvores' and a.get('linha'):
                fileiras.append({'type': 'Feature', 'properties': {'osm': a['osm']}, 'geometry': {'type': 'LineString', 'coordinates': a['linha']}})
        todos = [c for p in polis for c in p[0]] or [[geo.LON0, geo.LAT0]]
        lons, lats = [c[0] for c in todos], [c[1] for c in todos]
        nucleo = (b.mapa() or {}).get('nucleo')          # blocos A e B (o mesmo enquadramento do mapa da página inicial)
        nucleo = [[nucleo[0][1], nucleo[0][0]], [nucleo[1][1], nucleo[1][0]]] if nucleo else None
        return {
            'nucleo': nucleo,
            'campus': _fc([_feicao(polis, {})]) if polis else _fc([]),
            'mascara': _fc([m for m in [mascara(polis)] if m]),
            'verde': _fc(grupos['verde']), 'mata': _fc(grupos['mata']), 'agua': _fc(grupos['agua']),
            'esporte': _fc(grupos['esporte']), 'pedestres': _fc(grupos['pedestres']), 'obra': _fc(grupos['obra']),
            'vias': _fc(vias), 'corredores': _fc(corredores), 'arvores': _fc(arvores), 'fileiras': _fc(fileiras),
            'limites': [[min(lons), min(lats)], [max(lons), max(lats)]],
            'centro': [round((min(lons) + max(lons)) / 2, 6), round((min(lats) + max(lats)) / 2, 6)],
        }
    return _memo('camadas', b, montar)


def predios_geojson(b, info):
    """Um contorno por elemento do OSM (as partes de um prédio podem ter alturas diferentes)."""
    feicoes = []
    extra = {p['osm']: p for p in (osm_extra() or {}).get('predios', [])}
    vistos = set()
    for item in (b.osm or {}).get('predios', []):
        chave = b.por_osm.get(item['osm'])
        dados = info.get(chave)
        if chave and dados is None:
            continue                              # prédio na lista de exclusões
        vistos.add(item['osm'])
        tags = dict(item.get('tags') or {})
        tags.update((extra.get(item['osm']) or {}).get('tags') or {})
        if dados:
            # a parte com altura ou andares próprios no OSM usa os dela; as outras, a do prédio (levantamento ou estimada)
            alt, _, fonte_alt, est = altura(tags)
            if not (fonte_alt.startswith(('altura no OSM', 'andares no OSM')) or tags.get('building') == 'roof'):
                alt, est = dados['altura'], dados['estimada']
            props = {'chave': chave, 'categoria': dados['categoria'], 'nome': dados['nome'], 'codigo': dados['codigo'],
                     'sem_nome': dados['sem_nome']}
        else:
            alt, _, _, est = altura(tags)
            props = {'chave': '', 'categoria': 'outros', 'nome': 'Prédio sem nome no OSM', 'codigo': '', 'sem_nome': True}
        base_m = CORREDOR_BASE_M if tags.get('building') == 'roof' else 0
        props.update({'osm': item['osm'], 'altura': alt, 'base': base_m, 'estimada': bool(est)})
        feicoes.append(_feicao(item['aneis'], props))
    for ref, p in extra.items():               # prédios que entraram no OSM depois da coleta principal
        if ref in vistos or p.get('parte'):
            continue
        alt, _, _, est = altura(p['tags'])
        feicoes.append(_feicao(p['aneis'], {'chave': '', 'categoria': 'outros', 'nome': p.get('nome') or 'Prédio sem nome no OSM',
                                            'codigo': '', 'sem_nome': not p.get('nome'), 'osm': ref, 'altura': alt,
                                            'base': 0, 'estimada': bool(est)}))
    return _fc(feicoes)


def ortofoto():
    url = (current_app.config.get('ORTOFOTO_URL') or '').strip()
    if not url.startswith(('https://', 'http://', '/')) or '{z}' not in url:
        return None
    return {'url': url, 'atribuicao': (current_app.config.get('ORTOFOTO_ATRIBUICAO') or '').strip() or 'Foto aérea configurada pela equipe'}


def presets(b, info, fixas):
    saida = [{'id': 'geral', 'nome': 'Visão geral', 'limites': fixas['limites']}]
    portico = next((d for d in info.values() if 'portico' in texto.normalizar(d['nome']) and 'entrada' in texto.normalizar(d['nome'])), None)
    if portico:
        c = portico['local'].centro
        rumo = geo.rumo(c, fixas['centro'])
        # a câmera fica no pórtico olhando para dentro do campus; o centro da tela vai 90 m adiante, nessa direção
        x, y = geo.xy(c)
        adiante = geo.lonlat((x + 90 * math.sin(math.radians(rumo)), y + 90 * math.cos(math.radians(rumo))))
        saida.append({'id': 'entrada', 'nome': 'Entrada principal', 'centro': [round(adiante[0], 6), round(adiante[1], 6)],
                      'zoom': 17.4, 'bearing': round(rumo), 'fonte': 'contorno "%s" no OSM' % portico['nome']})
    return saida


def dados_api(b):
    info = info_predios(b)
    fixas = camadas_fixas(b)
    estac = estacionamentos_osm(b)
    ocultos = cadastro.locais_ocultos()
    levant = levantamentos()
    feicoes_estac = []
    nomes_estac = {}
    for e in estac:
        if e['chave'] and e['chave'] in ocultos:
            continue
        v = vagas(e, levant.get(e['osm']))
        nomes_estac[e['osm']] = nome_estacionamento(b, e, info)
        feicoes_estac.append(_feicao(e['aneis'], {'osm': e['osm'], 'nome': nomes_estac[e['osm']],
                                                  'vagas': v['total'] or 0, 'coberto': v['coberto'] == 'sim'}))
    rotulos = []
    for d in info.values():
        if d['sem_nome']:
            continue
        rotulos.append({'chave': d['chave'], 'texto': d['codigo'] or _curto(d['nome']), 'nome': d['nome'], 'codigo': d['codigo'],
                        'categoria': d['categoria'], 'lonlat': list(d['local'].centro), 'tipo': d['local'].tipo})
    rotulos.sort(key=lambda r: (r['codigo'] == '', r['codigo'], texto.normalizar(r['nome'])))
    contagem = {}
    for d in info.values():
        if d['local'].tipo == 'predio':
            contagem[d['categoria']] = contagem.get(d['categoria'], 0) + 1
    pts = pontos.feicoes_mapa(b)
    camadas = {k: fixas[k] for k in ('campus', 'mascara', 'verde', 'mata', 'agua', 'esporte', 'pedestres', 'obra', 'vias',
                                       'corredores', 'arvores', 'fileiras')}
    camadas.update({'predios': predios_geojson(b, info), 'estacionamentos': _fc(feicoes_estac), 'pontos': pts})
    extra = osm_extra() or {}
    return {
        'versao': versao_dados(b), 'limites': fixas['limites'], 'centro': fixas['centro'], 'nucleo': fixas.get('nucleo'), 'camadas': camadas,
        'rotulos': rotulos, 'estacionamentos': [{'osm': e['osm'], 'nome': nomes_estac[e['osm']], 'lonlat': e['centro']} for e in estac
                                                if e['osm'] in nomes_estac],
        'categorias': [{'chave': k, 'nome': v['nome'], 'cor': v['cor'], 'n': contagem.get(k, 0)} for k, v in CATEGORIAS.items()],
        'presets': presets(b, info, fixas), 'ortofoto': ortofoto(),
        'atribuicao': '© colaboradores do OpenStreetMap (ODbL)',
        'fonte': {'coletado_em': (extra.get('fonte') or (b.osm or {}).get('fonte') or {}).get('coletado_em', ''),
                  'base_osm_em': (extra.get('fonte') or (b.osm or {}).get('fonte') or {}).get('base_osm_em', '')},
        'estimadas': sum(1 for f in camadas['predios']['features'] if f['properties']['estimada']),
    }


def _curto(nome, limite=20):
    nome = re.sub(r'^\s*bloco\s+', '', nome or '', flags=re.I).strip() or nome
    return nome if len(nome) <= limite else nome[:limite - 1].rstrip() + '…'


# ------------------------------------------------------------------------------------------- estacionamentos
def levantamentos():
    return {r['osm']: dict(r) for r in db.todos('SELECT * FROM estacionamento_levantamento')}


def referencia_legal(total):
    """Mínimos legais sobre o total de vagas (referência, não dado): PcD 2% com no mínimo 1; pessoas idosas 5%."""
    if not total:
        return None
    return {'pcd': max(1, math.ceil(total * 0.02)), 'idosos': math.ceil(total * 0.05)}


def _int_tag(valor):
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def vagas(e, lev=None):
    """Vagas de um estacionamento: do levantamento em campo (vale mais) ou das etiquetas do OSM."""
    t = e.get('tags', {})
    osm_total, osm_pcd = _int_tag(t.get('capacity')), _int_tag(t.get('capacity:disabled'))
    d = {'total': osm_total, 'pcd': osm_pcd, 'idosos': _int_tag(t.get('capacity:elderly')), 'moto': _int_tag(t.get('capacity:motorcycle')),
         'coberto': {'yes': 'sim', 'no': 'nao'}.get(t.get('covered', ''), ''), 'acesso': ACESSO_OSM.get(t.get('access', ''), ''),
         'cobranca': {'yes': 'sim', 'no': 'nao'}.get(t.get('fee', ''), ''), 'fonte': 'OpenStreetMap' if osm_total is not None else '',
         'levantado_em': None, 'observacoes': ''}
    if lev:
        for k in ('total', 'pcd', 'idosos', 'moto'):
            v = lev.get('vagas_' + k)
            if v is not None:
                d[k] = v
        if lev.get('coberto'):
            d['coberto'] = lev['coberto']
        if lev.get('acesso'):
            d['acesso'] = ACESSO.get(lev['acesso'], '')
        if lev.get('cobranca'):
            d['cobranca'] = lev['cobranca']
        d['fonte'] = 'levantamento em campo'
        d['levantado_em'] = lev.get('levantado_em')
        d['observacoes'] = lev.get('observacoes') or ''
    d['referencia'] = referencia_legal(d['total'])
    return d


def _distancia_poligonos(aneis_a, aneis_b):
    """Menor distância (m) entre as bordas de dois conjuntos de polígonos (0 se encostam ou se sobrepõem)."""
    va = [tuple(p) for poli in aneis_a for p in poli[0][:-1]]
    vb = [tuple(p) for poli in aneis_b for p in poli[0][:-1]]
    d1 = min((geo.distancia_ao_poligono(v, poli) for v in va for poli in aneis_b), default=float('inf'))
    d2 = min((geo.distancia_ao_poligono(v, poli) for v in vb for poli in aneis_a), default=float('inf'))
    return min(d1, d2)


def _perto_fixo(b, e):
    """Os 8 prédios com nome mais perto de um estacionamento, em linha reta: [(metros, chave)]. Guardado por versão."""
    guardados = _memo('perto_estac', b, dict)
    if e['osm'] in guardados:
        return guardados[e['osm']]
    xs = [p[0] for poli in e['aneis'] for p in poli[0]] or [e['centro'][0]]
    ys = [p[1] for poli in e['aneis'] for p in poli[0]] or [e['centro'][1]]
    folga = 400 / 108000.0                       # só prédios a menos de uns 400 m entram na conta exata
    lista = []
    for l in b.locais.values():
        if l.tipo != 'predio' or l.sem_nome or not l.aneis:
            continue
        lx = [p[0] for poli in l.aneis for p in poli[0]]
        ly = [p[1] for poli in l.aneis for p in poli[0]]
        if max(lx) < min(xs) - folga or min(lx) > max(xs) + folga or max(ly) < min(ys) - folga or min(ly) > max(ys) + folga:
            continue
        lista.append((_distancia_poligonos(e['aneis'], l.aneis), l.chave))
    lista.sort()
    guardados[e['osm']] = lista[:8]
    return guardados[e['osm']]


def blocos_perto(b, e, info, n=3):
    """Os n prédios com nome mais perto (em linha reta) e a distância a pé pelo grafo das rotas (guardada por versão)."""
    def montar():
        return {}
    guardadas = _memo('distancias', b, montar)
    c = tuple(e['centro'])
    perto = [(dist, info[chave]) for dist, chave in _perto_fixo(b, e) if chave in info and not info[chave]['sem_nome']]
    saida = []
    for reta, d in perto[:n]:
        chave = (e['osm'], d['chave'])
        if chave not in guardadas:
            pe = None
            try:
                origem = [tuple(p) for poli in e['aneis'] for p in poli[0][:-1]] or [c]
                r = b.grafo.rota(origem, d['local'].vertices)
                pe = r.get('distancia_m') if not r.get('erro') else None
            except Exception:  # noqa: BLE001 - sem rota: mostra só a distância em linha reta
                pe = None
            guardadas[chave] = pe
        saida.append({'predio': d, 'reta_m': round(reta), 'a_pe_m': guardadas[chave]})
    # na tela, a ordem é a da caminhada (a pé quando há rota; senão em linha reta)
    saida.sort(key=lambda x: max(x['a_pe_m'], x['reta_m']) if x['a_pe_m'] is not None else x['reta_m'])
    return saida


def nome_estacionamento(b, e, info):
    """O nome do OSM ou, sem nome, o prédio com nome mais perto: "Estacionamento perto de Hospital Veterinario"."""
    if e['nome']:
        return e['nome']
    perto = next((info[k]['nome'] for _, k in _perto_fixo(b, e) if k in info and not info[k]['sem_nome']), '')
    return ('Estacionamento perto de %s' % perto) if perto else 'Estacionamento sem nome no OSM'


def lista_estacionamentos(b, info=None, so=None):
    """Estacionamentos públicos com vagas, levantamento e blocos mais perto. so=<osm>: só esse (lista com 0 ou 1)."""
    info = info if info is not None else info_predios(b)
    ocultos = cadastro.locais_ocultos()
    levant = levantamentos()
    saida = []
    for e in estacionamentos_osm(b):
        if (e['chave'] and e['chave'] in ocultos) or (so is not None and e['osm'] != so):
            continue
        v = vagas(e, levant.get(e['osm']))
        saida.append(dict(e, vagas=v, perto=blocos_perto(b, e, info), levantamento=levant.get(e['osm']),
                          nome_exibido=nome_estacionamento(b, e, info)))
    return saida


# ------------------------------------------------------------------------------------------- pesquisa
def laboratorios_proppi():
    dados = proppi() or {}
    return [x for x in dados.get('laboratorios', []) if texto.normalizar(x.get('campus', '')) == 'rio branco'], dados


def confirmacoes_laboratorio():
    return {r['chave']: dict(r) for r in db.todos('SELECT * FROM laboratorio_local')}


def itens_pesquisa(b):
    """Laboratórios e salas de pesquisa: [{'titulo', 'local', 'fonte', 'conferido', 'estado', ...}]."""
    ocultos = cadastro.locais_ocultos()
    saida = []
    labs, dados = laboratorios_proppi()
    conf = confirmacoes_laboratorio()
    data_proppi = (dados.get('fonte') or {}).get('coletado_em', '')
    for lab in labs:
        c = conf.get(lab['chave'])
        if c is not None:
            loc = b.local(c['local_chave']) if c['local_chave'] else None
            estado = 'conferido em campo em %s' % _data(c['conferido_em'])
            conferido, motivo = True, ''
        else:
            chave, motivo = coleta_proppi.ligar_local(b, lab.get('local_texto', ''))
            loc = b.local(chave) if chave else None
            estado = 'a conferir' if loc is not None else 'localização a conferir'
            conferido = False
        if loc is not None and loc.chave in ocultos:
            loc = None
        saida.append({'id': 'lab-' + lab['chave'], 'titulo': lab['nome'], 'local': loc, 'fonte': 'PROPPI', 'fonte_url': lab['url'],
                      'fonte_data': data_proppi, 'descricao': lab.get('descricao', ''), 'areas': lab.get('areas', []),
                      'local_texto': lab.get('local_texto', ''), 'motivo': motivo, 'conferido': conferido, 'estado': estado,
                      'andar': (c or {}).get('andar'), 'sala': (c or {}).get('sala', ''), 'chave': lab['chave'], 'tipo': 'proppi'})
    oficial = b.oficial or {}
    data_oficial = oficial.get('capturado_em') or oficial.get('coletado_em') or ''
    for l in b.locais.values():
        if l.chave in ocultos:
            continue
        vistos = set()
        if l.nome_osm and PESQUISA_RE.search(l.nome_osm) and l.tipo in ('predio', 'area'):
            vistos.add(texto.normalizar(l.nome_osm))
            saida.append({'id': 'osm-' + l.chave, 'titulo': l.nome_osm, 'local': l, 'fonte': 'OpenStreetMap', 'fonte_url':
                          'https://www.openstreetmap.org/' + l.osm[0] if l.osm else '', 'fonte_data': '', 'descricao': '',
                          'conferido': False, 'estado': 'a conferir', 'tipo': 'osm'})
        for p in l.oficiais:
            titulo = re.sub(r'^\s*bloco\s+[a-z]\s*-?\s*\d{1,2}\s*-?\s*', '', p.get('titulo', ''), flags=re.I).strip()
            partes = [x.strip(' .') for x in re.split(r',|\s-\s', titulo)] if PESQUISA_RE.search(titulo) else \
                [x.strip(' .') for x in (p.get('conteudo') or '').split(',')]
            nomes = [x[:1].upper() + x[1:] for x in partes if x and PESQUISA_RE.search(x)]
            for nome in nomes:
                n = texto.normalizar(nome)
                if not n or n in vistos:
                    continue
                vistos.add(n)
                saida.append({'id': 'oficial-%s-%s' % (p.get('n', 0), texto.slug(nome)[:30]), 'titulo': nome, 'local': l if l.tipo != 'ponto' else None,
                              'local_texto': l.nome if l.tipo == 'ponto' else '', 'fonte': 'Mapa oficial da UFAC',
                              'fonte_url': oficial.get('copia_url') or 'https://sistemas.ufac.br/mapa/', 'fonte_data': data_oficial,
                              'descricao': p.get('conteudo', '') if nome != p.get('conteudo') else '', 'conferido': False,
                              'estado': 'a conferir', 'tipo': 'oficial'})
    extra = osm_extra() or {}
    for p in extra.get('pontos', []):
        if p['tipo'] != 'pesquisa':
            continue
        perto = _local_do_ponto(b, p['lonlat'])
        saida.append({'id': 'osmp-' + p['osm'].replace('/', '-'), 'titulo': p.get('nome') or 'Pesquisa (sem nome no OSM)',
                      'local': perto, 'fonte': 'OpenStreetMap', 'fonte_url': 'https://www.openstreetmap.org/' + p['osm'],
                      'fonte_data': (extra.get('fonte') or {}).get('coletado_em', ''), 'descricao': '', 'conferido': False,
                      'estado': 'a conferir', 'tipo': 'osm'})
    for s in cadastro.salas(b, so_publicas=True):
        if s['tipo'] not in ('laboratorio', 'pesquisa'):
            continue
        conferida = bool(s.get('ultima_verificacao'))
        saida.append({'id': 'sala-' + s['chave'], 'titulo': s['titulo'], 'local': s['local'], 'fonte': 'Cadastro da equipe',
                      'fonte_url': '', 'fonte_data': s.get('ultima_verificacao') or '', 'descricao': s.get('setor_responsavel', ''),
                      'conferido': conferida, 'estado': ('conferida em %s' % _data(s['ultima_verificacao'])) if conferida else 'a conferir',
                      'andar': s['andar'], 'url': url_for('publico.sala', chave=s['chave']), 'tipo': 'sala',
                      'tipo_nome': cadastro.TIPOS.get(s['tipo'], {}).get('nome', '')})
    return saida


def _data(iso):
    t = str(iso or '')[:10]
    return '%s/%s/%s' % (t[8:10], t[5:7], t[:4]) if len(t) == 10 else t


def _local_do_ponto(b, lonlat, raio=25):
    """Prédio que contém o ponto (ou o mais perto até `raio` metros)."""
    p = tuple(lonlat)
    melhor, dist = None, None
    for l in b.locais.values():
        if l.tipo != 'predio' or not l.aneis:
            continue
        d = min(geo.distancia_ao_poligono(p, poli) for poli in l.aneis)
        if d <= raio and (dist is None or d < dist):
            melhor, dist = l, d
    return melhor


def pesquisa_por_bloco(b, itens=None):
    itens = itens if itens is not None else itens_pesquisa(b)
    grupos, sem_local = {}, []
    for it in itens:
        if it['local'] is None:
            sem_local.append(it)
        else:
            grupos.setdefault(it['local'].chave, {'local': it['local'], 'itens': []})['itens'].append(it)
    blocos = cadastro.blocos_cadastrados()
    lista = sorted(grupos.values(), key=lambda g_: (cadastro.codigo_local(b, g_['local'], blocos) == '',
                                                   cadastro.codigo_local(b, g_['local'], blocos), texto.normalizar(g_['local'].nome)))
    for g_ in lista:
        g_['codigo'] = cadastro.codigo_local(b, g_['local'], blocos)
        g_['itens'].sort(key=lambda it: (it['tipo'] != 'sala', it['tipo'] != 'proppi', texto.normalizar(it['titulo'])))
    return lista, sem_local


# ------------------------------------------------------------------------------------------- painel do prédio
def links_extras(local):
    """Links de outros pacotes (planta interna, histórias), só quando a rota existe neste app.

    Pacotes que quiserem aparecer aqui podem registrar uma função em app.extensions['vista_links'] que recebe o Local e
    devolve [{'rotulo', 'url', 'icone'}]. Sem isso, procura as rotas /interior/<x> (pacote B) e /historias/.../<x> (pacote C)."""
    saida = []
    for f in current_app.extensions.get('vista_links', ()):
        try:
            saida.extend(f(local) or [])
        except Exception:  # noqa: BLE001 - link de outro pacote com erro não derruba o painel
            continue
    if saida:
        return saida
    for regra in current_app.url_map.iter_rules():
        if 'GET' not in (regra.methods or ()) or len(regra.arguments) != 1:
            continue
        arg = next(iter(regra.arguments))
        caminho = regra.rule
        try:
            if re.fullmatch(r'/interior/<[^>]+>', caminho):
                saida.append({'rotulo': 'Planta interna', 'url': url_for(regra.endpoint, **{arg: local.chave}), 'icone': 'layers'})
            elif re.search(r'^/hist[oó]rias?/', caminho) and arg in ('chave', 'local', 'lugar', 'local_chave', 'bloco') and 'local' in caminho:
                saida.append({'rotulo': 'Histórias', 'url': url_for(regra.endpoint, **{arg: local.chave}), 'icone': 'book-open'})
        except Exception:  # noqa: BLE001 - rota com conversor diferente (ex.: int): sem link
            continue
    vistos, unicos = set(), []
    for x in saida:
        if x['url'] not in vistos:
            vistos.add(x['url'])
            unicos.append(x)
    return unicos


def painel_predio(b, chave):
    l = b.local(chave)
    if l is None or l.chave in cadastro.locais_ocultos():
        return None
    info = info_predios(b)
    d = info.get(l.chave)
    if d is None:
        return None
    salas = cadastro.salas_do_local(b, l.chave)
    andares = {}
    for s in salas:
        andares.setdefault(s['andar'], []).append(s)
    servicos = pontos.servicos_do_predio(b, l)
    pesquisa = [it for it in itens_pesquisa(b) if it['local'] is not None and it['local'].chave == l.chave]
    estac = []
    ocultos = cadastro.locais_ocultos()
    for e in estacionamentos_osm(b):
        if e['chave'] and e['chave'] in ocultos:
            continue
        dist = _distancia_poligonos(l.aneis, e['aneis']) if l.aneis else geo.distancia(tuple(l.centro), tuple(e['centro']))
        estac.append((dist, e))
    estac.sort(key=lambda x: x[0])
    return {'d': d, 'l': l, 'salas': salas, 'andares': sorted(andares.items(), key=lambda x: (x[0] is None, x[0] or 0)),
            'servicos': servicos, 'pesquisa': pesquisa, 'estacionamentos': [{'e': e, 'reta_m': round(dist)} for dist, e in estac[:2]],
            'links': links_extras(l), 'categoria': CATEGORIAS[d['categoria']]}


# ------------------------------------------------------------------------------------------- páginas públicas
@bp.get('/vista')
def vista():
    b = base()
    # mapa 3D em camadas (07/12/2026): a página da vista passou a ser templates/mapa3d_vista.html (andares, salas, banheiros,
    # ocorrências e vista aérea, em static/js/mapa3d.js); vista_mapa.html fica como a versão sem camadas
    modelo = 'mapa3d_vista.html' if 'mapa3d' in current_app.blueprints else 'vista_mapa.html'
    return render_template(modelo, dados=resumo_vista(b), modo=request.args.get('modo', ''),
                           foco=request.args.get('foco', ''), CATEGORIAS_VISTA=CATEGORIAS)


def resumo_vista(b):
    info = info_predios(b)
    extra = osm_extra() or {}
    fonte = extra.get('fonte') or (b.osm or {}).get('fonte') or {}
    predios = [d for d in info.values() if d['local'].tipo == 'predio']
    return {'n_predios': len(predios), 'n_estimadas': sum(1 for d in predios if d['estimada']),
            'n_com_nome': sum(1 for d in predios if not d['sem_nome']), 'fonte': fonte, 'resumo': extra.get('resumo') or {},
            'tem_extra': bool(extra), 'ortofoto': ortofoto(),
            'contagem': {k: sum(1 for d in predios if d['categoria'] == k) for k in CATEGORIAS}}


@bp.get('/vista/lista')
def vista_lista():
    b = base()
    info = info_predios(b)
    grupos = {k: [] for k in CATEGORIAS}
    salas_por = {}
    for s in cadastro.salas(b, so_publicas=True):
        if s['local'] is not None:
            salas_por[s['local'].chave] = salas_por.get(s['local'].chave, 0) + 1
    pesq = {}
    for it in itens_pesquisa(b):
        if it['local'] is not None:
            pesq[it['local'].chave] = pesq.get(it['local'].chave, 0) + 1
    for d in info.values():
        if d['local'].tipo != 'predio':
            continue
        grupos[d['categoria']].append(d)
    for k in grupos:
        grupos[k].sort(key=lambda d: (d['sem_nome'], d['codigo'] == '', d['codigo'], texto.normalizar(d['nome'])))
    fixas = camadas_fixas(b)
    camadas = {k: len(fixas[k]['features']) for k in ('verde', 'mata', 'agua', 'esporte', 'vias', 'corredores', 'arvores')}
    camadas['caminhos'] = sum(1 for f in fixas['vias']['features'] if f['properties']['tipo'] == 'caminho')
    return render_template('vista_lista.html', grupos=grupos, salas_por=salas_por, pesq=pesq, camadas=camadas,
                           estacionamentos=lista_estacionamentos(b, info), dados=resumo_vista(b), CATEGORIAS_VISTA=CATEGORIAS,
                           presets=presets(b, info, fixas))


@bp.get('/vista/painel')
def vista_painel():
    """Fragmento HTML do painel lateral: ?predio=<chave> ou ?estacionamento=<osm>."""
    b = base()
    if request.args.get('estacionamento'):
        osm = request.args['estacionamento']
        e = next(iter(lista_estacionamentos(b, so=osm)), None) if re.fullmatch(r'(way|relation)/\d+', osm) else None
        if e is None:
            abort(404)
        resp = current_app.make_response(render_template('vista_painel_estacionamento.html', e=e, LEI_PCD=LEI_PCD, LEI_IDOSOS=LEI_IDOSOS,
                                                         COBERTO=COBERTO, COBRANCA=COBRANCA))
    elif request.args.get('ponto'):
        p = pontos.painel_ponto(b, request.args['ponto'][:60])
        if p is None:
            abort(404)
        resp = current_app.make_response(render_template('pontos_painel.html', ACESSIVEL=pontos.ACESSIVEL, **p))
    else:
        p = painel_predio(b, request.args.get('predio', ''))
        if p is None:
            abort(404)
        resp = current_app.make_response(render_template('vista_painel.html', **p))
    resp.headers['X-Robots-Tag'] = 'noindex'
    return resp


@bp.get('/api/vista.json')
def api_vista():
    resp = jsonify(dados_api(base()))
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.get('/estacionamentos')
def estacionamentos():
    b = base()
    lista = lista_estacionamentos(b)
    total = sum(e['vagas']['total'] or 0 for e in lista)
    return render_template('vista_estacionamentos.html', lista=lista, total=total, LEI_PCD=LEI_PCD, LEI_IDOSOS=LEI_IDOSOS,
                           COBERTO=COBERTO, COBRANCA=COBRANCA, com_vagas=sum(1 for e in lista if e['vagas']['total'] is not None),
                           CATEGORIAS_VISTA=CATEGORIAS, dados=resumo_vista(b))


@bp.get('/pesquisa')
def pesquisa():
    b = base()
    itens = itens_pesquisa(b)
    grupos, sem_local = pesquisa_por_bloco(b, itens)
    labs, dados = laboratorios_proppi()
    outros_campi = [x for x in (dados.get('laboratorios') or []) if texto.normalizar(x.get('campus', '')) != 'rio branco']
    fontes = {}
    for it in itens:
        fontes[it['fonte']] = fontes.get(it['fonte'], 0) + 1
    return render_template('vista_pesquisa.html', grupos=grupos, sem_local=sem_local, fontes=fontes, n=len(itens),
                           conferidos=sum(1 for it in itens if it['conferido']), proppi=dados, outros_campi=outros_campi,
                           CATEGORIAS_VISTA=CATEGORIAS, dados=resumo_vista(b))


# ------------------------------------------------------------------------------------------- área da equipe
def pode_editar():
    """Para os atalhos da equipe nas páginas públicas: conta com papel de edição ou o modo local sem contas."""
    return seguranca.pode('editar') or (getattr(g, 'usuario', None) is None and seguranca.modo_local_permitido())


@bp_equipe.before_request
def _modo_local():
    """A área da equipe do pacote A segue a mesma regra das outras: sem conta, só no computador local em desenvolvimento."""
    if getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


@bp_equipe.get('/')
@seguranca.so_equipe
def painel():
    b = base()
    info = info_predios(b)
    lista = lista_estacionamentos(b, info)
    labs, dados = laboratorios_proppi()
    conf = confirmacoes_laboratorio()
    lab_linhas = []
    for lab in labs:
        chave, motivo = coleta_proppi.ligar_local(b, lab.get('local_texto', ''))
        c = conf.get(lab['chave'])
        lab_linhas.append({'lab': lab, 'conf': c, 'conf_local': b.local(c['local_chave']) if c and c['local_chave'] else None,
                           'auto': b.local(chave) if chave else None, 'motivo': motivo,
                           'sugestoes': [b.local(k) for k, _ in coleta_proppi.sugestoes(b, lab) if b.local(k) is not None]})
    predios = sorted([d for d in info.values() if d['local'].tipo == 'predio' and not d['sem_nome']],
                     key=lambda d: (d['codigo'] == '', d['codigo'], texto.normalizar(d['nome'])))
    return render_template('vista_equipe.html', estacionamentos=lista, labs=lab_linhas, predios=predios, CATEGORIAS_VISTA=CATEGORIAS,
                           candidatos=[l for l in b.locais_ordenados() if l.tipo in ('predio', 'area') and not l.sem_nome],
                           hoje=config.hoje(), pontos_n=pontos.contagem_equipe())


def _int_form(nome, minimo=0, maximo=5000):
    v = (request.form.get(nome) or '').strip()
    if not v:
        return None, None
    if not v.isdigit() or not (minimo <= int(v) <= maximo):
        return None, 'Use um número de %d a %d.' % (minimo, maximo)
    return int(v), None


@bp_equipe.route('/estacionamento/<path:osm>', methods=['GET', 'POST'])
@seguranca.so_equipe
def estacionamento(osm):
    """Levantamento em campo de um estacionamento do OSM (vagas, vagas reservadas, cobertura, acesso, cobrança)."""
    b = base()
    e = next(iter(lista_estacionamentos(b, so=osm)), None) if re.fullmatch(r'(way|relation)/\d+', osm) else None
    if e is None:
        abort(404)
    erros = {}
    atual = e['levantamento'] or {}
    if request.method == 'POST':
        f = request.form
        dados = {}
        for campo, maximo in (('vagas_total', 5000), ('vagas_pcd', 500), ('vagas_idosos', 500), ('vagas_moto', 1000)):
            dados[campo], erro = _int_form(campo, 0, maximo)
            if erro:
                erros[campo] = erro
        for campo, valores in (('coberto', COBERTO), ('acesso', ACESSO), ('cobranca', COBRANCA)):
            v = f.get(campo, '')
            dados[campo] = v if v in valores else ''
        if dados['vagas_total'] is not None:
            for campo in ('vagas_pcd', 'vagas_idosos', 'vagas_moto'):
                if dados[campo] is not None and dados[campo] > dados['vagas_total']:
                    erros[campo] = 'Não pode passar do total de vagas (%d).' % dados['vagas_total']
        dados['observacoes'] = ' '.join((f.get('observacoes') or '').split())[:500]
        if not erros:
            quem = auditoria.quem()[1][:120]
            db.executar(
                'INSERT INTO estacionamento_levantamento (osm, vagas_total, vagas_pcd, vagas_idosos, vagas_moto, coberto, acesso, cobranca, '
                'observacoes, levantado_em, levantado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (osm) DO UPDATE SET '
                'vagas_total = excluded.vagas_total, vagas_pcd = excluded.vagas_pcd, vagas_idosos = excluded.vagas_idosos, '
                'vagas_moto = excluded.vagas_moto, coberto = excluded.coberto, acesso = excluded.acesso, cobranca = excluded.cobranca, '
                'observacoes = excluded.observacoes, levantado_em = excluded.levantado_em, levantado_por = excluded.levantado_por',
                (osm, dados['vagas_total'], dados['vagas_pcd'], dados['vagas_idosos'], dados['vagas_moto'], dados['coberto'],
                 dados['acesso'], dados['cobranca'], dados['observacoes'], config.hoje().isoformat(), quem))
            auditoria.registrar('estacionamento levantado em campo', '%s (%s): %s vagas' % (
                e['nome'] or 'sem nome', osm, dados['vagas_total'] if dados['vagas_total'] is not None else 'total não contado'),
                categoria='levantamento')
            flash('%s: levantamento salvo.' % (e['nome'] or osm), 'ok')
            return redirect(url_for('vista.equipe.painel') + '#estacionamentos')
        atual = dict(atual, **dados)
    return render_template('vista_equipe_estacionamento.html', e=e, atual=atual, erros=erros, COBERTO=COBERTO, ACESSO=ACESSO,
                           COBRANCA=COBRANCA, LEI_PCD=LEI_PCD, LEI_IDOSOS=LEI_IDOSOS)


@bp_equipe.post('/categoria')
@seguranca.so_equipe
def categoria_predio():
    b = base()
    chave = request.form.get('local_chave', '')
    l = b.local(chave)
    cat = request.form.get('categoria', '')
    if l is None:
        abort(404)
    if cat == '_fontes':
        db.executar('DELETE FROM predio_categoria WHERE local_chave = ?', (l.chave,))
        auditoria.registrar('categoria do prédio volta às fontes', l.nome, categoria='cadastro')
        flash('%s: categoria volta a vir das fontes.' % l.nome, 'ok')
    elif cat in CATEGORIAS:
        db.executar('INSERT INTO predio_categoria (local_chave, categoria, observacao, atualizado_em, atualizado_por) VALUES (?, ?, ?, ?, ?) '
                    'ON CONFLICT (local_chave) DO UPDATE SET categoria = excluded.categoria, observacao = excluded.observacao, '
                    'atualizado_em = excluded.atualizado_em, atualizado_por = excluded.atualizado_por',
                    (l.chave, cat, ' '.join((request.form.get('observacao') or '').split())[:300], db.agora_iso(), auditoria.quem()[1][:120]))
        auditoria.registrar('categoria do prédio definida', '%s: %s' % (l.nome, CATEGORIAS[cat]['nome']), categoria='cadastro')
        flash('%s: %s.' % (l.nome, CATEGORIAS[cat]['nome']), 'ok')
    else:
        flash('Escolha uma categoria.', 'erro')
    return redirect(url_for('vista.equipe.painel') + '#predios')


@bp_equipe.post('/laboratorio/<chave>')
@seguranca.so_equipe
def laboratorio(chave):
    """Prédio (e andar, sala) de um laboratório da PROPPI, conferido no local; ou volta a 'a conferir'."""
    b = base()
    labs, _ = laboratorios_proppi()
    lab = next((x for x in labs if x['chave'] == chave), None)
    if lab is None:
        abort(404)
    escolha = request.form.get('local_chave', '')
    if escolha == '_desfazer':
        db.executar('DELETE FROM laboratorio_local WHERE chave = ?', (chave,))
        auditoria.registrar('laboratório volta a "a conferir"', lab['nome'], categoria='levantamento')
        flash('%s volta a "localização a conferir".' % lab['nome'], 'ok')
        return redirect(url_for('vista.equipe.painel') + '#laboratorios')
    if escolha == '_nenhum':
        alvo = ''
    elif b.local(escolha) is not None:
        alvo = b.local(escolha).chave
    else:
        flash('Escolha o prédio onde fica o laboratório.', 'erro')
        return redirect(url_for('vista.equipe.painel') + '#laboratorios')
    andar = (request.form.get('andar') or '').strip()
    andar = int(andar) if andar.isdigit() and int(andar) <= 20 else None
    sala = ' '.join((request.form.get('sala') or '').split())[:60]
    db.executar('INSERT INTO laboratorio_local (chave, local_chave, andar, sala, observacao, conferido_em, conferido_por) '
                'VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (chave) DO UPDATE SET local_chave = excluded.local_chave, '
                'andar = excluded.andar, sala = excluded.sala, observacao = excluded.observacao, conferido_em = excluded.conferido_em, '
                'conferido_por = excluded.conferido_por',
                (chave, alvo, andar, sala, ' '.join((request.form.get('observacao') or '').split())[:300], config.hoje().isoformat(),
                 auditoria.quem()[1][:120]))
    destino = b.local(alvo).nome if alvo else 'fora dos prédios do mapa'
    auditoria.registrar('laboratório conferido em campo', '%s -> %s' % (lab['nome'], destino), categoria='levantamento')
    flash('%s: %s (conferido hoje).' % (lab['nome'], destino), 'ok')
    return redirect(url_for('vista.equipe.painel') + '#laboratorios')


# ------------------------------------------------------------------------------------------- integração com o resto do app
def itens_busca(b):
    """Itens extras da busca: pontos do OSM e da equipe, estacionamentos e laboratórios (publico.itens_busca chama)."""
    import busca
    itens = pontos.itens_busca(b)
    itens.append(busca.Item('ponto', 'estacionamentos', 'Estacionamentos', '%d no campus' % len(estacionamentos_osm(b)),
                            url_for('vista.estacionamentos'), textos=['estacionamento', 'estacionar', 'vaga', 'vagas', 'carro', 'parking'],
                            icone='square-parking'))
    itens.append(busca.Item('ponto', 'pesquisa', 'Pesquisa e laboratórios', 'Por bloco', url_for('vista.pesquisa'),
                            textos=['laboratorio', 'laboratorios', 'pesquisa', 'proppi', 'multiusuario'], icone='flask-conical'))
    itens.append(busca.Item('ponto', 'vista', 'Vista 3D do campus', 'Maquete e vista aérea', url_for('vista.vista'),
                            textos=['3d', 'maquete', 'aerea', 'vista', 'mapa'], icone='box'))
    labs, _ = laboratorios_proppi()
    for lab in labs:
        itens.append(busca.Item('ponto', 'lab-' + lab['chave'], lab['nome'], 'Laboratório multiusuário (PROPPI)',
                                url_for('vista.pesquisa') + '#lab-' + lab['chave'], textos=[lab.get('sigla', ''), 'laboratorio'] + lab.get('areas', []),
                                icone='flask-conical'))
    return itens


def fontes_publicas():
    """Fontes do pacote A para a página /dados: extrato ampliado do OSM e lista da PROPPI, com datas e números."""
    extra = osm_extra() or {}
    labs, dados = laboratorios_proppi()
    return {'osm': extra.get('fonte') or {}, 'resumo': extra.get('resumo') or {}, 'proppi': dados.get('fonte') or {},
            'labs': len(dados.get('laboratorios') or []), 'labs_rb': len(labs), 'ortofoto': ortofoto()}


def _registrar(estado):
    app = estado.app
    app.extensions.setdefault('busca_extra', []).append(itens_busca)
    app.jinja_env.globals.update(vista_links=lambda local: links_extras(local), CATEGORIAS_VISTA=CATEGORIAS,
                                 vista_pode_editar=pode_editar, vista_fontes=fontes_publicas)
    # foto aérea opcional (desligada por padrão): ORTOFOTO_URL com {z}/{x}/{y}; o .env já foi lido por config.completa()
    app.config.setdefault('ORTOFOTO_URL', os.environ.get('ORTOFOTO_URL', '').strip())
    app.config.setdefault('ORTOFOTO_ATRIBUICAO', os.environ.get('ORTOFOTO_ATRIBUICAO', '').strip())


bp.record_once(_registrar)


@bp.after_request
def _cabecalhos(resposta):
    """CSP e Permissions-Policy por rota do pacote A (o resto vem de seguranca.cabecalhos, que só completa o que falta).

    - páginas com a vista: a foto aérea configurada (ORTOFOTO_URL) entra em img-src e connect-src;
    - formulário de ponto da equipe: localização liberada (botão "usar minha posição");
    - fotos: nada além da própria imagem."""
    ep = request.endpoint or ''
    if ep in ('vista.vista', 'vista.estacionamentos', 'vista.pesquisa', 'vista.pontos.campus'):
        foto = ortofoto()
        origem = seguranca.origem_tiles(foto['url']) if foto and foto['url'].startswith('http') else ''
        if origem:
            tiles = seguranca.origem_tiles(current_app.config.get('TILE_URL') or '')
            img = "'self' data: blob: %s%s" % (origem, (' ' + tiles) if tiles else '')
            resposta.headers['Content-Security-Policy'] = (
                "default-src 'self'; img-src %s; style-src 'self'; script-src 'self'; connect-src 'self' %s; font-src 'self'; "
                "manifest-src 'self'; worker-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'; "
                "object-src 'none'" % (img, origem))
    elif ep in ('vista.pontos_equipe.novo', 'vista.pontos_equipe.editar'):
        resposta.headers['Permissions-Policy'] = 'geolocation=(self), camera=(), microphone=(), payment=(), usb=()'
    elif ep in ('vista.pontos.foto', 'vista.pontos_equipe.foto_equipe'):
        resposta.headers['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; sandbox"
    return resposta


bp.register_blueprint(bp_equipe)
bp.register_blueprint(pontos.bp)
bp.register_blueprint(pontos.bp_equipe)
