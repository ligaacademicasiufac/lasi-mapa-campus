"""Extrato do OpenStreetMap do campus Rio Branco (relação 9579465), pela Overpass API.

Só usamos instâncias públicas da Overpass cujo robots.txt permite o acesso automático. A API de edição
do OSM (api.openstreetmap.org) e a instância overpass-api.de bloqueiam robôs no robots.txt, então o
coletor não usa essas duas. Se nenhuma instância responder, o extrato anterior continua valendo.

Dados © colaboradores do OpenStreetMap, licença ODbL 1.0 (https://www.openstreetmap.org/copyright).
"""
import os
import re
import time
from datetime import datetime

import geo
from coleta.arquivo import gravar_json
from coleta.cliente import BloqueadoPeloRobots, ErroColeta

RELACAO_CAMPUS = 9579465
INSTANCIAS = [
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter',   # VK Maps (sem limite declarado)
    'https://overpass.private.coffee/api/interpreter',           # Private.coffee
]
MARGEM_GRAUS = 0.0015   # cerca de 165 m em volta do campus, para as ruas de acesso

# etiquetas que guardamos de cada elemento (o resto não é usado pelo app)
ETIQUETAS_PREDIO = ('building', 'name', 'short_name', 'alt_name', 'old_name', 'ref', 'amenity', 'building:levels',
                    'wheelchair', 'entrance', 'theatre:type', 'shelter_type', 'operator', 'description', 'height')
ETIQUETAS_VIA = ('highway', 'name', 'foot', 'access', 'wheelchair', 'surface', 'covered', 'service', 'footway',
                 'crossing', 'incline', 'step_count', 'handrail', 'ramp', 'ramp:wheelchair', 'tactile_paving', 'bridge',
                 'layer', 'lit')
TIPOS_PONTO = {
    ('highway', 'bus_stop'): 'parada', ('amenity', 'toilets'): 'banheiro', ('amenity', 'atm'): 'caixa',
    ('amenity', 'bank'): 'banco', ('amenity', 'cafe'): 'cafe', ('amenity', 'restaurant'): 'restaurante',
    ('amenity', 'fast_food'): 'lanchonete', ('amenity', 'drinking_water'): 'bebedouro',
    ('amenity', 'library'): 'biblioteca', ('amenity', 'pharmacy'): 'farmacia', ('amenity', 'clinic'): 'saude',
    ('amenity', 'doctors'): 'saude', ('amenity', 'bicycle_parking'): 'bicicletario', ('amenity', 'telephone'): 'telefone',
    ('amenity', 'post_box'): 'correio', ('amenity', 'post_office'): 'correio',
}


def consulta_limites():
    return '[out:json][timeout:60];rel(%d);out bb tags;' % RELACAO_CAMPUS


def consulta_campus(sul, oeste, norte, leste):
    """Elementos dentro da área do campus + todas as vias numa caixa um pouco maior (para as rotas)."""
    return (
        '[out:json][timeout:90];\n'
        'rel(%d)->.rel;\n'
        '.rel map_to_area->.campus;\n'
        '(\n'
        '  .rel;\n'
        '  way(area.campus)[building]; rel(area.campus)[building];\n'
        '  way(area.campus)[amenity]; way(area.campus)[leisure]; way(area.campus)[natural];\n'
        '  way(area.campus)[landuse]; way(area.campus)[indoor]; way(area.campus)[name]; rel(area.campus)[name];\n'
        '  node(area.campus)(if:count_tags() > 0);\n'
        ')->.dentro;\n'
        'way(%.6f,%.6f,%.6f,%.6f)[highway]->.vias;\n'
        '(.dentro; .vias;);\n'
        'out geom qt;' % (RELACAO_CAMPUS, sul, oeste, norte, leste)
    )


def _instancias():
    extra = os.environ.get('OVERPASS_URL', '').strip()
    return ([extra] if extra else []) + [i for i in INSTANCIAS if i != extra]


def _overpass(cliente, consulta, registrar, tentativas=4):
    """Tenta as instâncias em sequência. Pausa de 30 s depois de erro 429/504, como pede a política da Overpass."""
    ultimo_erro = 'nenhuma instância respondeu'
    instancias = _instancias()
    for n in range(tentativas):
        url = instancias[n % len(instancias)]
        try:
            r = cliente.postar(url, {'data': consulta}, timeout=150)
        except BloqueadoPeloRobots as erro:
            registrar('  %s: %s' % (url, erro))
            ultimo_erro = str(erro)
            continue
        except ErroColeta as erro:
            registrar('  %s: %s' % (url, erro))
            ultimo_erro = str(erro)
        else:
            if r.status_code == 200 and r.content.lstrip().startswith(b'{'):
                return r.json(), url
            ultimo_erro = '%s respondeu HTTP %d' % (url, r.status_code)
            registrar('  ' + ultimo_erro)
        if n < tentativas - 1:
            time.sleep(30)
    raise ErroColeta('Overpass indisponível: %s.' % ultimo_erro)


def baixar(cliente, registrar=print):
    """Faz as duas consultas e devolve (resposta JSON, instância usada)."""
    dados, url = _overpass(cliente, consulta_limites(), registrar)
    rel = next((e for e in dados.get('elements', []) if e.get('type') == 'relation'), None)
    if not rel or 'bounds' not in rel:
        raise ErroColeta('A Overpass não devolveu a relação %d.' % RELACAO_CAMPUS)
    b = rel['bounds']
    caixa = (b['minlat'] - MARGEM_GRAUS, b['minlon'] - MARGEM_GRAUS, b['maxlat'] + MARGEM_GRAUS, b['maxlon'] + MARGEM_GRAUS)
    registrar('  relação %d encontrada; baixando prédios, caminhos e pontos.' % RELACAO_CAMPUS)
    dados, url = _overpass(cliente, consulta_campus(*caixa), registrar)
    return dados, url, caixa


# ---------------------------------------------------------------------------------- processamento
def _pt(g):
    return [round(g['lon'], 6), round(g['lat'], 6)]


def _fechar(anel):
    if anel and anel[0] != anel[-1]:
        anel = anel + [anel[0]]
    return anel


def costurar(trechos):
    """Junta trechos de linha (membros 'outer' ou 'inner' de uma relação) em anéis fechados."""
    trechos = [list(t) for t in trechos if len(t) >= 2]
    aneis = []
    while trechos:
        anel = trechos.pop(0)
        mudou = True
        while anel[0] != anel[-1] and mudou:
            mudou = False
            for i, t in enumerate(trechos):
                if t[0] == anel[-1]:
                    anel += t[1:]
                elif t[-1] == anel[-1]:
                    anel += t[::-1][1:]
                elif t[-1] == anel[0]:
                    anel = t[:-1] + anel
                elif t[0] == anel[0]:
                    anel = t[::-1][:-1] + anel
                else:
                    continue
                trechos.pop(i)
                mudou = True
                break
        aneis.append(_fechar(anel))
    return [a for a in aneis if len(a) >= 4]


def poligonos_do_elemento(e):
    """Lista de polígonos [externo, buracos...] de um way fechado ou de uma relação multipolygon."""
    if e['type'] == 'way':
        anel = _fechar([_pt(g) for g in e.get('geometry') or [] if g])
        return [[anel]] if len(anel) >= 4 else []
    externos = costurar([[_pt(g) for g in m.get('geometry') or [] if g] for m in e.get('members', []) if m.get('role') == 'outer'])
    internos = costurar([[_pt(g) for g in m.get('geometry') or [] if g] for m in e.get('members', []) if m.get('role') == 'inner'])
    polis = [[ext] for ext in externos]
    for buraco in internos:
        for p in polis:
            if geo.ponto_no_anel(buraco[0], p[0]):
                p.append(buraco)
                break
    return polis


def info_poligonos(polis):
    """Área total (m²) e centroide ponderado pela área."""
    total = sx = sy = 0.0
    for p in polis:
        a, c = geo.area_centroide(p[0])
        for buraco in p[1:]:
            a -= geo.area_centroide(buraco)[0]
        total += a
        sx += c[0] * a
        sy += c[1] * a
    if total <= 0:
        _, c = geo.area_centroide(polis[0][0])
        return 0, [round(c[0], 6), round(c[1], 6)]
    return round(total), [round(sx / total, 6), round(sy / total, 6)]


def codigo_do_nome(nome):
    """'Bloco A06 - Sistemas da Informação' -> 'A06'. Só quando o nome começa com 'Bloco' + letra + número."""
    m = re.match(r'^\s*bloco\s+([a-z])\s*-?\s*(\d{1,2})\b', nome or '', re.I)
    return '%s%02d' % (m.group(1).upper(), int(m.group(2))) if m else ''


def codigo_da_ref(ref):
    """Etiqueta ref do OSM com o código do bloco: 'A06', 'a-6' ou 'Bloco A6' -> 'A06'. Outros formatos: ''."""
    m = re.fullmatch(r'\s*(?:bloco\s+)?([a-z])\s*-?\s*(\d{1,2})\s*', ref or '', re.I)
    return '%s%02d' % (m.group(1).upper(), int(m.group(2))) if m else ''


def codigo_e_origem(nome, tags):
    """Código do bloco e de onde veio: do nome ('nome') ou da etiqueta ref ('ref')."""
    codigo = codigo_do_nome(nome)
    if codigo:
        return codigo, 'nome'
    codigo = codigo_da_ref(tags.get('ref', ''))
    return (codigo, 'ref') if codigo else ('', '')


def _sub(tags, chaves):
    return {k: tags[k] for k in chaves if k in tags}


def processar(dados, instancia='', caixa=None, agora=None):
    """Converte a resposta da Overpass no extrato usado pelo app (data/osm_campus.json)."""
    els = dados.get('elements', [])
    rel = next((e for e in els if e['type'] == 'relation' and e['id'] == RELACAO_CAMPUS), None)
    if not rel:
        raise ErroColeta('A resposta não tem a relação do campus.')
    campus_polis = poligonos_do_elemento(rel)
    if not campus_polis:
        raise ErroColeta('Não deu para montar o contorno do campus.')

    def dentro(p):
        return any(geo.ponto_no_poligono(p, poli) for poli in campus_polis)

    t = rel.get('tags', {})
    saida = {
        'fonte': {
            'nome': 'OpenStreetMap', 'atribuicao': '© colaboradores do OpenStreetMap', 'licenca': 'ODbL 1.0',
            'licenca_url': 'https://www.openstreetmap.org/copyright',
            'relacao': RELACAO_CAMPUS, 'relacao_url': 'https://www.openstreetmap.org/relation/%d' % RELACAO_CAMPUS,
            'servico': 'Overpass API', 'instancia': instancia,
            'base_osm_em': (dados.get('osm3s') or {}).get('timestamp_osm_base', ''),
            'coletado_em': agora or '',
            'caixa': list(caixa) if caixa else None,
        },
        'campus': {
            'nome': t.get('name', ''), 'endereco': ' '.join(x for x in (t.get('addr:street', ''), t.get('addr:housenumber', '')) if x),
            'cep': t.get('addr:postcode', ''), 'cidade': t.get('addr:city', ''), 'wheelchair': t.get('wheelchair', ''),
            'site': t.get('website', ''), 'wikidata': t.get('wikidata', ''),
            'area_m2': info_poligonos(campus_polis)[0],
        },
        'contorno': campus_polis,
        'predios': [], 'areas': [], 'pontos': [], 'vias': [],
    }
    resumo = {'predios': 0, 'predios_com_nome': 0, 'predios_nome_generico': 0, 'predios_sem_nome': 0,
              'predios_com_codigo_no_nome': 0, 'predios_com_ref': 0, 'predios_com_wheelchair': 0, 'predios_com_andares': 0,
              'entradas': 0, 'caminhos_a_pe_no_campus': 0, 'escadas_no_campus': 0, 'corredores_cobertos': 0,
              'estacionamentos': 0, 'paradas_onibus': 0, 'banheiros': 0, 'vias_na_caixa': 0}
    vistos = set()
    for e in els:
        chave = (e['type'], e['id'])
        if chave in vistos or chave == ('relation', RELACAO_CAMPUS):
            continue
        vistos.add(chave)
        tags = e.get('tags', {})
        osm = '%s/%d' % (e['type'], e['id'])

        if e['type'] == 'node':
            p = [round(e['lon'], 6), round(e['lat'], 6)]
            if not dentro(p):
                continue
            tipo = next((v for (k, val), v in TIPOS_PONTO.items() if tags.get(k) == val), '')
            if 'entrance' in tags:
                tipo = 'entrada'
                resumo['entradas'] += 1
            if tipo == 'parada':
                resumo['paradas_onibus'] += 1
            if tipo == 'banheiro':
                resumo['banheiros'] += 1
            if tipo or tags.get('name'):
                saida['pontos'].append({'osm': osm, 'tipo': tipo or 'outro', 'nome': tags.get('name', ''), 'lonlat': p,
                                        'tags': _sub(tags, ('name', 'amenity', 'highway', 'office', 'entrance', 'wheelchair',
                                                            'operator', 'shelter', 'bench', 'opening_hours'))})
            continue

        if 'highway' in tags and e['type'] == 'way':
            coords = [_pt(g) for g in e.get('geometry') or [] if g]
            nos = e.get('nodes') or []
            if len(coords) < 2 or len(nos) != len(coords):
                continue
            resumo['vias_na_caixa'] += 1
            no_campus = any(dentro(c) for c in coords)
            if no_campus and tags['highway'] in ('footway', 'path', 'pedestrian', 'steps', 'corridor'):
                resumo['caminhos_a_pe_no_campus'] += 1
            if no_campus and tags['highway'] == 'steps':
                resumo['escadas_no_campus'] += 1
            saida['vias'].append({'osm': osm, 'tipo': tags['highway'], 'nome': tags.get('name', ''), 'nos': nos,
                                  'coords': coords, 'tags': _sub(tags, ETIQUETAS_VIA), 'no_campus': no_campus})
            continue

        polis = poligonos_do_elemento(e)
        if not polis:
            continue
        area, centro = info_poligonos(polis)
        if not dentro(centro):
            continue
        nome = tags.get('name', '')
        if 'building' in tags:
            resumo['predios'] += 1
            resumo['predios_com_ref'] += 'ref' in tags
            resumo['predios_com_wheelchair'] += 'wheelchair' in tags
            resumo['predios_com_andares'] += 'building:levels' in tags
            if not nome:
                resumo['predios_sem_nome'] += 1
            elif nome.strip().upper() == 'UFAC':
                resumo['predios_nome_generico'] += 1
            else:
                resumo['predios_com_nome'] += 1
                resumo['predios_com_codigo_no_nome'] += bool(codigo_do_nome(nome))
            codigo, origem = codigo_e_origem(nome, tags)
            saida['predios'].append({'osm': osm, 'nome': nome, 'codigo': codigo, 'codigo_origem': origem,
                                     'tags': _sub(tags, ETIQUETAS_PREDIO), 'aneis': polis, 'centro': centro, 'area_m2': area})
            continue
        if tags.get('amenity') == 'parking':
            tipo = 'estacionamento'
            resumo['estacionamentos'] += 1
        elif tags.get('natural') == 'water' or tags.get('landuse') == 'reservoir' or 'water' in tags:
            tipo = 'agua'
        elif tags.get('indoor') == 'corridor':
            tipo = 'corredor'
            resumo['corredores_cobertos'] += 1
        elif 'leisure' in tags:
            tipo = 'lazer'
        elif nome:
            tipo = 'area'
        else:
            continue
        codigo, origem = codigo_e_origem(nome, tags)
        saida['areas'].append({'osm': osm, 'tipo': tipo, 'nome': nome, 'codigo': codigo, 'codigo_origem': origem,
                               'tags': _sub(tags, ETIQUETAS_PREDIO + ('leisure', 'landuse', 'natural', 'indoor', 'power', 'parking', 'access')),
                               'aneis': polis, 'centro': centro, 'area_m2': area})
    saida['resumo'] = resumo
    saida['predios'].sort(key=lambda p: (p['codigo'] == '', p['codigo'], p['nome'] == '', p['nome'], p['osm']))
    return saida


def coletar(cliente, destino, registrar=print, agora=None):
    """Baixa, processa e grava data/osm_campus.json. Devolve o resumo."""
    dados, instancia, caixa = baixar(cliente, registrar)
    agora = agora or datetime.now().astimezone().isoformat(timespec='seconds')
    extrato = processar(dados, instancia, caixa, agora)
    if extrato['resumo']['predios'] == 0:
        raise ErroColeta('A resposta veio sem prédios dentro do campus.')
    gravar_json(destino, extrato)
    r = extrato['resumo']
    registrar('  OSM: %d prédios no campus (%d com nome), %d vias na área, base do OSM de %s.' % (
        r['predios'], r['predios_com_nome'], r['vias_na_caixa'], extrato['fonte']['base_osm_em']))
    return r
