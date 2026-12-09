"""Extrato ampliado do OpenStreetMap dentro do campus Rio Branco (relação 9579465), para a vista do campus.

Uma consulta só à Overpass API por execução, com tudo o que está dentro do contorno do campus:
- prédios com todas as etiquetas (building:levels, height, roof:*, name, ref...);
- áreas verdes, água, esporte e uso do solo (grama, árvores, mata, arbustos, quadras, pista, parque);
- vias e caminhos com piso (surface) e largura (width);
- estacionamentos com capacity, capacity:disabled, access, fee, covered;
- entradas, escadas, rampas e todos os pontos (banheiro, bebedouro, bancos, bicicletário, caixa, café, restaurante,
  biblioteca, farmácia, saúde, correio, máquinas de venda, lixeiras, abrigos, esporte, auditório, pesquisa, escritórios),
  com as etiquetas de acessibilidade (wheelchair) e de horário (opening_hours).

Grava data/osm_extra.json com a data da coleta e a atribuição (© colaboradores do OpenStreetMap, ODbL 1.0).
Usa as mesmas instâncias da Overpass do coletor principal (coleta/osm.py), que permitem acesso automático no robots.txt.
Se a consulta falhar, o arquivo anterior continua valendo.
"""
from datetime import datetime

import geo
from coleta import osm
from coleta.arquivo import gravar_json
from coleta.cliente import ErroColeta

RELACAO_CAMPUS = osm.RELACAO_CAMPUS
ARQUIVO = 'osm_extra.json'
CHAVES_DENTRO = ('building', 'building:part', 'landuse', 'natural', 'leisure', 'amenity', 'highway', 'entrance', 'shop',
                 'office', 'research', 'healthcare', 'sport', 'tourism', 'man_made', 'indoor', 'barrier', 'name',
                 'wheelchair', 'opening_hours', 'covered', 'ramp')

# uso do solo e cobertura -> camada do mapa
AREAS = (
    (('natural', 'water'), 'agua'), (('landuse', 'reservoir'), 'agua'), (('landuse', 'basin'), 'agua'),
    (('natural', 'wetland'), 'alagado'),
    (('landuse', 'forest'), 'mata'), (('natural', 'wood'), 'mata'),
    (('natural', 'scrub'), 'arbustos'), (('natural', 'heath'), 'arbustos'),
    (('landuse', 'grass'), 'grama'), (('landuse', 'meadow'), 'grama'), (('natural', 'grassland'), 'grama'),
    (('landuse', 'village_green'), 'grama'), (('leisure', 'garden'), 'jardim'), (('leisure', 'park'), 'parque'),
    (('landuse', 'recreation_ground'), 'parque'), (('landuse', 'orchard'), 'cultivo'), (('landuse', 'farmland'), 'cultivo'),
    (('landuse', 'plant_nursery'), 'cultivo'),
    (('leisure', 'track'), 'pista'), (('leisure', 'pitch'), 'esporte'), (('leisure', 'sports_centre'), 'esporte'),
    (('leisure', 'stadium'), 'esporte'), (('leisure', 'swimming_pool'), 'esporte'), (('leisure', 'playground'), 'esporte'),
    (('leisure', 'fitness_station'), 'esporte'),
    (('amenity', 'parking'), 'estacionamento'),
    (('indoor', 'corridor'), 'corredor'),
    (('landuse', 'construction'), 'obra'),
)
# pontos de interesse: (chave, valor) -> tipo. A ordem importa: o primeiro que casa vale.
PONTOS = (
    (('amenity', 'toilets'), 'banheiro'), (('amenity', 'drinking_water'), 'bebedouro'), (('amenity', 'bench'), 'assento'),
    (('leisure', 'picnic_table'), 'assento'), (('amenity', 'bicycle_parking'), 'bicicletario'), (('amenity', 'atm'), 'caixa'),
    (('amenity', 'bank'), 'agencia'), (('amenity', 'cafe'), 'cafe'), (('amenity', 'restaurant'), 'restaurante'),
    (('amenity', 'fast_food'), 'lanchonete'), (('amenity', 'food_court'), 'lanchonete'), (('amenity', 'library'), 'biblioteca'),
    (('amenity', 'pharmacy'), 'farmacia'), (('amenity', 'clinic'), 'saude'), (('amenity', 'doctors'), 'saude'),
    (('amenity', 'dentist'), 'saude'), (('amenity', 'hospital'), 'saude'), (('amenity', 'veterinary'), 'saude'),
    (('amenity', 'post_box'), 'correio'), (('amenity', 'post_office'), 'correio'), (('amenity', 'vending_machine'), 'venda'),
    (('amenity', 'waste_basket'), 'lixeira'), (('amenity', 'recycling'), 'reciclagem'), (('amenity', 'waste_disposal'), 'lixeira'),
    (('amenity', 'shelter'), 'abrigo'), (('amenity', 'theatre'), 'auditorio'), (('amenity', 'conference_centre'), 'auditorio'),
    (('amenity', 'arts_centre'), 'auditorio'), (('amenity', 'events_venue'), 'auditorio'),
    (('amenity', 'research_institute'), 'pesquisa'), (('office', 'research'), 'pesquisa'),
    (('amenity', 'telephone'), 'telefone'), (('highway', 'bus_stop'), 'parada'), (('amenity', 'taxi'), 'taxi'),
    (('amenity', 'parking_entrance'), 'estacionamento'), (('amenity', 'parking'), 'estacionamento'),
    (('amenity', 'charging_station'), 'recarga'), (('amenity', 'fuel'), 'combustivel'),
    (('amenity', 'school'), 'escola'), (('amenity', 'kindergarten'), 'escola'), (('amenity', 'college'), 'escola'),
    (('amenity', 'place_of_worship'), 'templo'), (('amenity', 'fountain'), 'fonte'),
    (('shop', 'copyshop'), 'reprografia'), (('craft', 'printer'), 'reprografia'),
    (('highway', 'crossing'), 'travessia'), (('highway', 'street_lamp'), 'poste'),
    (('leisure', 'pitch'), 'esporte'), (('leisure', 'sports_centre'), 'esporte'), (('leisure', 'stadium'), 'esporte'),
    (('leisure', 'track'), 'esporte'), (('leisure', 'swimming_pool'), 'esporte'), (('leisure', 'fitness_station'), 'esporte'),
    (('leisure', 'playground'), 'esporte'), (('leisure', 'sports_hall'), 'esporte'),
    (('natural', 'tree'), 'arvore'),
)
CHAVES_PONTO_GENERICAS = (('shop', 'loja'), ('office', 'escritorio'), ('healthcare', 'saude'), ('research', 'pesquisa'),
                          ('sport', 'esporte'), ('tourism', 'turismo'))
# vias: só o que interessa para desenhar e para a acessibilidade
CAMINHOS = {'footway', 'path', 'pedestrian', 'steps', 'corridor', 'cycleway', 'bridleway'}


def consulta():
    """Uma consulta: a relação do campus e tudo o que está dentro da área dela."""
    linhas = ['[out:json][timeout:180];', 'rel(%d)->.rel;' % RELACAO_CAMPUS, '.rel map_to_area->.campus;', '(', '  .rel;']
    linhas += ['  nwr(area.campus)["%s"];' % chave for chave in CHAVES_DENTRO]
    linhas += ['  node(area.campus)(if:count_tags() > 0);', ');', 'out geom qt;']
    return '\n'.join(linhas)


def baixar(cliente, registrar=print):
    """(resposta JSON, instância usada). Uma consulta; tenta outra instância só se a primeira falhar."""
    return osm._overpass(cliente, consulta(), registrar, tentativas=2)


def _tipo_area(tags):
    for (k, v), tipo in AREAS:
        if tags.get(k) == v:
            return tipo
    if 'water' in tags:
        return 'agua'
    return ''


def tipo_ponto(tags):
    """Tipo do ponto de interesse pelas etiquetas do OSM ('' = não é ponto de interesse)."""
    for (k, v), tipo in PONTOS:
        if tags.get(k) == v:
            return tipo
    if 'entrance' in tags:
        return 'entrada'
    if tags.get('highway') == 'steps':
        return 'escada'
    if tags.get('kerb') in ('lowered', 'flush') or tags.get('ramp') == 'yes' or tags.get('ramp:wheelchair') == 'yes':
        return 'rampa'
    for chave, tipo in CHAVES_PONTO_GENERICAS:
        if chave in tags:
            return tipo
    if tags.get('room') == 'auditorium' or tags.get('building') == 'auditorium':
        return 'auditorio'
    return ''


def _numero(valor):
    """'2,5 m' -> 2.5; '12' -> 12.0; texto sem número -> None."""
    if valor in (None, ''):
        return None
    texto = str(valor).strip().lower().replace(',', '.').replace('m', '').strip()
    try:
        n = float(texto.split(';')[0].strip())
    except ValueError:
        return None
    return n if n >= 0 else None


def _linha(e):
    return [osm._pt(g) for g in e.get('geometry') or [] if g]


def processar(dados, instancia='', agora=None):
    """Resposta da Overpass -> extrato usado pela vista do campus (data/osm_extra.json)."""
    els = dados.get('elements', [])
    rel = next((e for e in els if e.get('type') == 'relation' and e.get('id') == RELACAO_CAMPUS), None)
    if not rel:
        raise ErroColeta('A resposta não tem a relação do campus.')
    campus = osm.poligonos_do_elemento(rel)
    if not campus:
        raise ErroColeta('Não deu para montar o contorno do campus.')

    def dentro(p):
        return any(geo.ponto_no_poligono(p, poli) for poli in campus)

    saida = {
        'fonte': {
            'nome': 'OpenStreetMap', 'atribuicao': '© colaboradores do OpenStreetMap', 'licenca': 'ODbL 1.0',
            'licenca_url': 'https://www.openstreetmap.org/copyright', 'relacao': RELACAO_CAMPUS,
            'relacao_url': 'https://www.openstreetmap.org/relation/%d' % RELACAO_CAMPUS, 'servico': 'Overpass API',
            'instancia': instancia, 'base_osm_em': (dados.get('osm3s') or {}).get('timestamp_osm_base', ''),
            'coletado_em': agora or '', 'consultas': 1,
        },
        'contorno': campus,
        'campus': {k: v for k, v in (rel.get('tags') or {}).items() if k in ('name', 'natural', 'landuse', 'wheelchair', 'website', 'wikidata')},
        'predios': [], 'areas': [], 'vias': [], 'pontos': [],
    }
    resumo = {'elementos': 0, 'predios': 0, 'predios_com_altura': 0, 'predios_com_andares': 0, 'predios_com_telhado': 0,
              'areas': 0, 'areas_verdes': 0, 'agua': 0, 'esporte': 0, 'estacionamentos': 0, 'estacionamentos_com_capacidade': 0,
              'corredores': 0, 'vias': 0, 'caminhos': 0, 'caminhos_com_piso': 0, 'caminhos_com_largura': 0, 'escadas': 0,
              'rampas': 0, 'entradas': 0, 'pontos': 0, 'arvores': 0, 'com_horario': 0, 'com_wheelchair': 0}
    vistos = set()
    for e in els:
        chave = (e.get('type'), e.get('id'))
        if chave in vistos or chave == ('relation', RELACAO_CAMPUS):
            continue
        vistos.add(chave)
        tags = e.get('tags') or {}
        if not tags:
            continue
        ref = '%s/%d' % chave
        resumo['elementos'] += 1
        resumo['com_horario'] += 'opening_hours' in tags
        resumo['com_wheelchair'] += 'wheelchair' in tags

        if e['type'] == 'node':
            p = [round(e['lon'], 6), round(e['lat'], 6)]
            tipo = tipo_ponto(tags)
            if not dentro(p) or not (tipo or tags.get('name')):
                continue
            tipo = tipo or 'outro'
            saida['pontos'].append({'osm': ref, 'tipo': tipo, 'nome': tags.get('name', ''), 'lonlat': p, 'tags': tags})
            resumo['pontos'] += 1
            resumo['arvores'] += tipo == 'arvore'
            resumo['entradas'] += tipo == 'entrada'
            resumo['rampas'] += tipo == 'rampa'
            continue

        if e['type'] == 'way' and 'highway' in tags and not _eh_area(e, tags):
            coords = _linha(e)
            if len(coords) < 2 or not any(dentro(c) for c in coords):
                continue
            caminho = tags['highway'] in CAMINHOS
            saida['vias'].append({'osm': ref, 'highway': tags['highway'], 'nome': tags.get('name', ''), 'coords': coords,
                                  'tags': tags, 'caminho': caminho,
                                  'largura_m': _numero(tags.get('width')), 'comprimento_m': round(geo.comprimento(coords))})
            resumo['vias'] += 1
            if caminho:
                resumo['caminhos'] += 1
                resumo['caminhos_com_piso'] += 'surface' in tags
                resumo['caminhos_com_largura'] += 'width' in tags
            resumo['escadas'] += tags['highway'] == 'steps'
            resumo['rampas'] += tags.get('ramp') == 'yes' or tags.get('ramp:wheelchair') == 'yes'
            continue

        if e['type'] == 'way' and tags.get('natural') == 'tree_row':
            coords = _linha(e)
            if len(coords) >= 2 and any(dentro(c) for c in coords):
                saida['areas'].append({'osm': ref, 'tipo': 'fileira_arvores', 'nome': tags.get('name', ''), 'tags': tags,
                                       'linha': coords, 'aneis': [], 'centro': coords[len(coords) // 2], 'area_m2': 0})
                resumo['areas'] += 1
                resumo['areas_verdes'] += 1
            continue

        polis = osm.poligonos_do_elemento(e)
        if not polis:
            continue
        area, centro = osm.info_poligonos(polis)
        if not dentro(centro):
            continue
        if 'building' in tags or 'building:part' in tags:
            saida['predios'].append({'osm': ref, 'nome': tags.get('name', ''), 'parte': 'building:part' in tags and 'building' not in tags,
                                     'tags': tags, 'aneis': polis, 'centro': centro, 'area_m2': area,
                                     'altura_m': _numero(tags.get('height')), 'andares': _numero(tags.get('building:levels')),
                                     'ponto': tipo_ponto(tags)})
            resumo['predios'] += 1
            resumo['predios_com_altura'] += 'height' in tags
            resumo['predios_com_andares'] += 'building:levels' in tags
            resumo['predios_com_telhado'] += any(k.startswith('roof:') for k in tags)
            continue
        tipo = _tipo_area(tags) or ('pedestres' if 'highway' in tags else '')
        ponto = tipo_ponto(tags)
        if not tipo and not ponto and not tags.get('name'):
            if 'landuse' not in tags and 'natural' not in tags and 'leisure' not in tags:
                continue
            tipo = 'uso_solo'
        saida['areas'].append({'osm': ref, 'tipo': tipo or 'outra', 'nome': tags.get('name', ''), 'tags': tags,
                               'aneis': polis, 'centro': centro, 'area_m2': area, 'ponto': ponto})
        resumo['areas'] += 1
        resumo['areas_verdes'] += tipo in ('grama', 'mata', 'arbustos', 'jardim', 'parque', 'cultivo')
        resumo['agua'] += tipo in ('agua', 'alagado')
        resumo['esporte'] += tipo in ('esporte', 'pista')
        resumo['corredores'] += tipo == 'corredor'
        if tipo == 'estacionamento':
            resumo['estacionamentos'] += 1
            resumo['estacionamentos_com_capacidade'] += 'capacity' in tags
    saida['resumo'] = resumo
    saida['predios'].sort(key=lambda p: p['osm'])
    saida['areas'].sort(key=lambda a: (a['tipo'], a['osm']))
    saida['vias'].sort(key=lambda v: v['osm'])
    saida['pontos'].sort(key=lambda p: (p['tipo'], p['osm']))
    return saida


def _eh_area(e, tags):
    """Via fechada marcada como área (area=yes): praça ou calçadão de pedestres, desenhado como polígono."""
    geom = e.get('geometry') or []
    fechada = len(geom) >= 4 and geom[0] == geom[-1]
    return fechada and tags.get('area') == 'yes'


def coletar(cliente, destino, registrar=print, agora=None):
    """Baixa (uma consulta), processa e grava data/osm_extra.json. Devolve o resumo."""
    dados, instancia = baixar(cliente, registrar)
    agora = agora or datetime.now().astimezone().isoformat(timespec='seconds')
    extrato = processar(dados, instancia, agora)
    if extrato['resumo']['predios'] == 0:
        raise ErroColeta('A resposta veio sem prédios dentro do campus.')
    gravar_json(destino, extrato)
    r = extrato['resumo']
    registrar('  OSM (vista): %d prédios, %d áreas, %d vias e caminhos, %d pontos; base do OSM de %s.' % (
        r['predios'], r['areas'], r['vias'], r['pontos'], extrato['fonte']['base_osm_em']))
    return r
