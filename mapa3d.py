"""Mapa 3D em camadas (pedido da equipe LASI, 07/12/2026): prédios por andar, salas das plantas publicadas, banheiros,
importância das salas, vista aérea do campus e o cartão da sala.

Públicas:
  /api/mapa3d.json        andares de cada prédio (um bloco por andar), salas e elementos das plantas publicadas
                          (pacote B), banheiros, importância das salas e a vista aérea (com atribuição)
  /vista/sala?chave=...   cartão da sala (fragmento HTML para a folha da vista 3D): o que é, quem usa agora e a próxima
                          turma (NURCA), capacidade, recursos, acessibilidade, andar, banheiro mais próximo, "Como chegar"
  /banheiros              banheiros por prédio e andar (a mesma informação do mapa, em texto)
  /api/banheiros/perto    banheiros mais próximos de uma sala (?sala=) ou de um ponto (?lon=&lat=[&andar=])
Equipe (/equipe/mapa3d): cadastro dos banheiros por andar e a importância de cada sala.

Regras: nada é inventado. Andares: OSM (building:levels), levantamento em campo ou "estimado" (1 andar). Salas: só das
plantas publicadas; os outros andares aparecem como "planta não levantada". Banheiros: cadastro da equipe e plantas
publicadas. Sala restrita: desenhada sem nome e sem cartão (as mesmas regras do resto do mapa).
Vista aérea: CBERS-4A/WPM (INPE, CC BY 4.0), 2 m, 06/07/2025, recortada pelo contorno do campus (static/mapa3d/).
"""
import math
import re

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

import auditoria
import cadastro
import config
import db
import geo
import icones
import seguranca
import texto

bp = Blueprint('mapa3d', __name__)
bp_equipe = Blueprint('mapa3d_equipe', __name__, url_prefix='/equipe/mapa3d')

ALTURA_ANDAR_M = 3.0
JUNTA_M = 0.18                     # fresta entre um andar e outro (a linha que mostra os andares na maquete)
PENALIDADE_ANDAR_M = 25.0          # banheiro em outro andar "conta" como mais 25 m de caminhada
ETIQUETAS = {                      # importância das salas (definida pela equipe); cor e ícone no mapa
    'aula': {'nome': 'Aula', 'cor': '#6366f1', 'icone': 'presentation'},
    'laboratorio': {'nome': 'Laboratório', 'cor': '#0f9488', 'icone': 'flask-conical'},
    'pesquisa': {'nome': 'Pesquisa', 'cor': '#0e7490', 'icone': 'flask-conical'},
    'atendimento': {'nome': 'Atendimento', 'cor': '#c2410c', 'icone': 'users'},
    'administrativo': {'nome': 'Administrativo', 'cor': '#5d6b8a', 'icone': 'briefcase'},
    'apoio': {'nome': 'Apoio', 'cor': '#8a7a52', 'icone': 'armchair'},
}
PESOS = {1: 'Discreta', 2: 'Normal', 3: 'Destaque'}
TIPOS_BANHEIRO = {'masculino': 'Masculino', 'feminino': 'Feminino', 'acessivel': 'Acessível', 'familia': 'Família',
                  'fraldario': 'Fraldário'}
SITUACOES_BANHEIRO = {'rascunho': 'Rascunho', 'publicado': 'No mapa', 'retirado': 'Retirado'}
# cor do tipo de sala quando a equipe ainda não deu etiqueta (cadastro.TIPOS)
COR_TIPO_SALA = {'sala_aula': '#8b8ef7', 'laboratorio': '#2bb3a3', 'pesquisa': '#2ba0b8', 'auditorio': '#b07ad6',
                 'setor': '#8792ab', 'servico': '#b5a77d'}
COR_SEM_TIPO = '#c9c3b4'
COR_RESTRITA = '#b9b9c4'

# Vista aérea (pesquisa de 07/12/2026, as notas internas da equipe): CBERS-4A, câmera WPM, produto fundido (PCA, RGB 3-2-1,
# 2 m) do INPE no Brazil Data Cube, licença CC BY 4.0; recortada pelo contorno do campus no OSM, com contraste ajustado.
# Os cantos são os do recorte em UTM 19S convertidos para WGS 84.
AEREA = {
    'arquivo': 'mapa3d/aerea-ufac-cbers4a-20250706.webp',
    'cantos': [[-67.8751721, -9.9456822], [-67.8562913, -9.9456182], [-67.8562263, -9.9643006], [-67.8751082, -9.9643647]],
    'data': '2025-07-06', 'resolucao_m': 2,
    'atribuicao': 'Imagem CBERS-4A/WPM de 06/07/2025 © INPE (CC BY 4.0)',
    'fonte': 'CBERS-4A, câmera WPM, produto fundido PCA RGB 3-2-1 (2 m), cena 233/126',
    'produtor': 'Instituto Nacional de Pesquisas Espaciais (INPE), Brazil Data Cube',
    'licenca': 'CC BY 4.0', 'licenca_url': 'https://creativecommons.org/licenses/by/4.0/',
    'url_item': 'https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-PCA-FUSED-1/items/CBERS4A_WPM_PCA_RGB321_20250706_233_126',
    'processamento': 'recorte do campus, contraste pelos percentis 1 e 99, máscara pelo contorno do OSM (equipe LASI)',
}
# ícones Lucide (ISC) usados só pelo mapa 3D e pelas ocorrências
ICONES = {
    'siren': "<path d='M7 18v-6a5 5 0 1 1 10 0v6'/><path d='M5 21a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-1a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2z'/><path d='M21 12h1'/><path d='M18.5 4.5 18 5'/><path d='M2 12h1'/><path d='M12 2v1'/><path d='m4.929 4.929.707.707'/><path d='M12 12v6'/>",
    'shield-alert': "<path d='M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z'/><path d='M12 8v4'/><path d='M12 16h.01'/>",
    'thumbs-up': "<path d='M7 10v12'/><path d='M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z'/>",
    'baby': "<path d='M9 12h.01'/><path d='M15 12h.01'/><path d='M10 16c.5.3 1.2.5 2 .5s1.5-.2 2-.5'/><path d='M19 6.3a9 9 0 0 1 1.8 3.9 2 2 0 0 1 0 3.6 9 9 0 0 1-17.6 0 2 2 0 0 1 0-3.6A9 9 0 0 1 12 3c2 0 3.5 1.1 3.5 2.5s-.9 2.5-2 2.5c-.8 0-1.5-.4-1.5-1'/>",
    'lightbulb': "<path d='M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5'/><path d='M9 18h6'/><path d='M10 22h4'/>",
    'zap': "<path d='M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z'/>",
    'construction': "<rect x='2' y='6' width='20' height='8' rx='1'/><path d='M17 14v7'/><path d='M7 14v7'/><path d='M17 3v3'/><path d='M7 3v3'/><path d='M10 14 2.3 6.3'/><path d='m14 6 7.7 7.7'/><path d='m8 6 8 8'/>",
    'wind': "<path d='M12.8 19.6A2 2 0 1 0 14 16H2'/><path d='M17.5 8a2.5 2.5 0 1 1 2 4H2'/><path d='M9.8 4.4A2 2 0 1 1 11 8H2'/>",
    'scroll': "<path d='M19 17V5a2 2 0 0 0-2-2H4'/><path d='M8 21h12a2 2 0 0 0 2-2v-1a1 1 0 0 0-1-1H11a1 1 0 0 0-1 1v1a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v2a1 1 0 0 0 1 1h3'/>",
    'bell': "<path d='M10.268 21a2 2 0 0 0 3.464 0'/><path d='M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326'/>",
    'flag': "<path d='M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528'/>",
    'sparkles': "<path d='M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z'/>",
    'moon': "<path d='M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z'/>",
    'mountain': "<path d='m8 3 4 8 5-5 5 15H2L8 3z'/>",
}
for _nome, _svg in ICONES.items():
    icones.SVG.setdefault(_nome, _svg)


def base():
    return current_app.extensions['repositorio'].atual()


def _agora():
    return db.agora_iso()


def _quem():
    return auditoria.quem()[1][:120]


# =============================================================================================== banheiros
def _tipos(texto_tipos):
    return [t for t in (texto_tipos or '').split(',') if t in TIPOS_BANHEIRO]


def banheiros_cadastrados(so_publicados=True):
    sql = 'SELECT * FROM banheiro'
    if so_publicados:
        sql += " WHERE situacao = 'publicado'"
    return [dict(r, tipos_lista=_tipos(r['tipos'])) for r in db.todos(sql + ' ORDER BY local_chave, andar, id')]


def lista_banheiros(b, predios_plantas=None):
    """Todos os banheiros públicos: cadastro da equipe (por andar) e os desenhados nas plantas publicadas."""
    import interior
    ocultos = cadastro.locais_ocultos()
    saida = []
    for r in banheiros_cadastrados():
        loc = b.local(r['local_chave'])
        if loc is None or loc.chave in ocultos:
            continue
        lonlat = [r['lon'], r['lat']] if r['lon'] is not None and r['lat'] is not None else list(loc.centro)
        saida.append({'id': 'b%d' % r['id'], 'origem': 'cadastro', 'local': loc.chave, 'predio': interior.nome_curto(loc),
                      'andar': r['andar'], 'nome': r['nome'] or 'Banheiro', 'tipos': r['tipos_lista'],
                      'acessivel': 'acessivel' in r['tipos_lista'], 'lonlat': [round(lonlat[0], 7), round(lonlat[1], 7)],
                      'ponto_exato': r['lon'] is not None, 'fonte': r['fonte'], 'verificado_em': r['verificado_em'] or ''})
    pps = predios_plantas if predios_plantas is not None else interior.predios_publicados(b)
    for chave, pp in pps.items():
        for a in pp.andares:
            for e in pp.elementos(a):
                if e['tipo'] != 'banheiro':
                    continue
                lon, lat = pp.georefs[a].lonlat(*e['ponto'])
                saida.append({'id': 'p-%s-%d-%s' % (chave, a, e['id']), 'origem': 'planta', 'local': chave,
                              'predio': interior.nome_curto(pp.loc), 'andar': a, 'nome': e.get('rotulo') or 'Banheiro',
                              'tipos': ['acessivel'] if e.get('acessivel') is True else [], 'acessivel': e.get('acessivel') is True,
                              'lonlat': [round(lon, 7), round(lat, 7)], 'ponto_exato': True,
                              'fonte': 'planta publicada do %s' % cadastro.andar_nome(a).lower(), 'verificado_em': ''})
    return saida


def banheiros_perto(lista, lonlat, andar=None, local=None, n=3, so_acessiveis=False):
    """Os n banheiros mais perto de um ponto. Outro andar custa PENALIDADE_ANDAR_M; outro prédio, a distância a pé
    em linha reta (sem rota: é uma estimativa, dita na tela)."""
    saida = []
    for x in lista:
        if so_acessiveis and not x['acessivel']:
            continue
        d = geo.distancia(tuple(lonlat), tuple(x['lonlat']))
        andar_b = int(x['andar'] or 0)
        if local and x['local'] == local and andar is not None:
            mudar = abs(andar_b - int(andar))           # mesmo prédio: sobe ou desce a diferença
        else:
            mudar = abs(andar_b) + (abs(int(andar)) if andar is not None else 0)   # outro prédio: desce ao térreo e sobe lá
        saida.append(dict(x, distancia_m=round(d), mesmo_predio=bool(local) and x['local'] == local, muda_andares=mudar,
                          custo=d + mudar * PENALIDADE_ANDAR_M))
    saida.sort(key=lambda x: (x['custo'], x['id']))
    return saida[:n]


def descrever_perto(x):
    """'Mesmo andar, uns 20 m' / '1º andar do Bloco A07, uns 80 m'."""
    partes = []
    if x.get('mesmo_predio') and not x.get('muda_andares'):
        partes.append('Mesmo andar')
    else:
        partes.append('%s · %s' % (cadastro.andar_nome(x['andar']), x['predio']))
    partes.append('uns %s em linha reta' % _metros(x['distancia_m']))
    return ', '.join(partes)


def _metros(m):
    m = int(round(m or 0))
    return '%d m' % (max(5, int(round(m / 5.0)) * 5)) if m < 1000 else ('%.1f km' % (m / 1000)).replace('.', ',')


# =============================================================================================== importância das salas
def importancias():
    saida = {}
    for r in db.todos('SELECT * FROM sala_importancia'):
        etiquetas = [e for e in (r['etiquetas'] or '').split(',') if e in ETIQUETAS]
        saida[r['sala_chave']] = {'etiquetas': etiquetas, 'peso': r['peso'], 'observacao': r['observacao'],
                                  'atualizado_em': r['atualizado_em'], 'atualizado_por': r['atualizado_por']}
    return saida


def cor_da_sala(imp, s):
    if imp and imp['etiquetas']:
        return ETIQUETAS[imp['etiquetas'][0]]['cor']
    if s is not None:
        return COR_TIPO_SALA.get(s['tipo'], COR_SEM_TIPO)
    return COR_SEM_TIPO


# =============================================================================================== andares e plantas (API)
def andares_de(d, plantas=()):
    """(n, fonte, estimado) do prédio: OSM ou levantamento (vista.altura); altura no OSM sem andares vira altura / 3 m;
    sem nada, 1 andar estimado. Planta publicada num andar acima do que se sabe aumenta a conta (e diz de onde veio)."""
    n, fonte, estimado = 1, 'estimado: 1 andar até o levantamento em campo', True
    if d.get('estimada'):
        pass
    elif d.get('andares'):
        n, fonte, estimado = int(d['andares']), d['altura_fonte'], False
    elif not d.get('estimada') and d.get('altura'):
        n, fonte, estimado = max(1, int(round(d['altura'] / ALTURA_ANDAR_M))), d['altura_fonte'] + ' (andares pela altura)', False
    acima = max([a for a in plantas if a >= 0] or [-1]) + 1
    if acima > n:
        n, fonte, estimado = acima, 'plantas publicadas até o %s' % cadastro.andar_nome(acima - 1).lower(), False
    return min(n, 12), fonte, estimado


def _fc(feicoes):
    return {'type': 'FeatureCollection', 'features': feicoes}


def _feicao(geometria, props):
    return {'type': 'Feature', 'properties': props, 'geometry': geometria}


def _anel(pontos, georef):
    anel = [[round(c, 7) for c in georef.lonlat(x, y)] for x, y in pontos]
    if anel and anel[0] != anel[-1]:
        anel.append(anel[0])
    return anel


def _centro(pontos):
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def dados_api(b):
    import interior
    import vista
    info = vista.info_predios(b)
    pps = interior.predios_publicados(b)
    salas = {s['chave']: s for s in cadastro.salas(b)}
    imps = importancias()
    predios = {}
    for chave, d in info.items():
        if d['local'].tipo != 'predio':
            continue
        pp = pps.get(chave)
        plantas = list(pp.andares) if pp else []
        n, fonte, estimado = andares_de(d, plantas)
        predios[chave] = {'nome': d['nome'], 'codigo': d['codigo'], 'andares': n, 'fonte': fonte, 'estimado': estimado,
                          'plantas': plantas, 'centro': [round(c, 7) for c in d['local'].centro], 'categoria': d['categoria']}
    # um bloco por andar de cada contorno do OSM (as partes de um prédio podem ter alturas diferentes)
    andares = []
    for f in vista.predios_geojson(b, info)['features']:
        p = f['properties']
        chave = p.get('chave') or ''
        cobertura = (p.get('base') or 0) > 0
        if cobertura:
            n, h = 1, (p['altura'] - p['base'])
        elif chave in predios:
            n = predios[chave]['andares']
            h = ALTURA_ANDAR_M
            if not p.get('estimada') and p.get('altura') and abs(p['altura'] - n * ALTURA_ANDAR_M) > 0.5:
                h = max(2.4, p['altura'] / n)          # altura do OSM dividida pelos andares
        else:
            n = max(1, int(round((p.get('altura') or ALTURA_ANDAR_M) / ALTURA_ANDAR_M)))
            h = (p.get('altura') or ALTURA_ANDAR_M) / n
        com_planta = set(predios.get(chave, {}).get('plantas', []))
        for k in range(n):
            base_m = (p.get('base') or 0) + k * h
            andares.append(_feicao(f['geometry'], {
                'chave': chave, 'osm': p.get('osm', ''), 'categoria': p.get('categoria', 'outros'), 'estimada': bool(p.get('estimada')),
                'andar': k, 'n': n, 'base': round(base_m, 2), 'topo': round(base_m + h - (JUNTA_M if n > 1 or k else 0.0), 2),
                'h': round(h, 2), 'cobertura': cobertura, 'planta': k in com_planta, 'ultimo': k == n - 1}))
    # Rodada 6 (desempenho, 08/12/2026): as salas, os corredores e os pontos de cada prédio vêm sob demanda em
    # /api/mapa3d/predio/<chave>.json (dados_predio); aqui ficam só os pontos de acessibilidade (o mapa mostra de perto,
    # a partir do zoom 18) e o índice das salas com cadastro (o link #sala=<chave> acha o prédio e o andar).
    n_salas, acess, indice = 0, [], {}
    for chave, pp in pps.items():
        if chave not in predios:
            continue
        f_salas, _, f_pontos = elementos_do_predio(chave, pp, salas, imps)
        n_salas += len(f_salas)
        for f in f_salas:
            p = f['properties']
            if p['sala']:
                indice[p['sala']] = {'predio': chave, 'andar': p['andar'], 'centro': p['centro']}
        for f in f_pontos:
            p = f['properties']
            if p['tipo'] in ('rampa', 'elevador') or (p['tipo'] == 'entrada' and p['acessivel']):
                acess.append(_feicao(f['geometry'], {'predio': chave, 'andar': p['andar'], 'tipo': p['tipo'], 'acessivel': p['acessivel']}))
    banheiros = lista_banheiros(b, pps)
    pesquisa, _ = vista.pesquisa_por_bloco(b)
    return {
        'andar_m': ALTURA_ANDAR_M, 'predios': predios, 'andares': _fc(andares), 'pontos': _fc(acess), 'salas_cadastro': indice,
        'url_predio': url_for('mapa3d.api_mapa3d_predio', chave='__chave__'), 'banheiros': banheiros,
        'pesquisa': {g_['local'].chave: len(g_['itens']) for g_ in pesquisa},
        'etiquetas': ETIQUETAS, 'tipos_banheiro': TIPOS_BANHEIRO, 'tipos_sala': {k: v['nome'] for k, v in cadastro.TIPOS.items()},
        'aerea': dict(AEREA, url=url_for('static', filename=AEREA['arquivo'])),
        'resumo': {'predios': len(predios), 'com_planta': sum(1 for p in predios.values() if p['plantas']),
                   'estimados': sum(1 for p in predios.values() if p['estimado']), 'salas': n_salas,
                   'banheiros': len(banheiros), 'dois_andares_ou_mais': sum(1 for p in predios.values() if p['andares'] >= 2)},
    }


def elementos_do_predio(chave, pp, salas, imps):
    """(salas, corredores, pontos) das plantas publicadas de um prédio, como feições GeoJSON (subsolo fica de fora)."""
    import interior
    f_salas, f_corr, f_pontos = [], [], []
    for a in pp.andares:
        if a < 0:
            continue                    # subsolo: fica na planta interna (/interior), não na maquete
        g_ = pp.georefs[a]
        rot = pp.rotulos[a]
        for e in pp.elementos(a):
            if e['tipo'] == 'sala':
                r = rot.get(e['id'], {})
                s = salas.get(r.get('chave') or '')
                imp = imps.get(s['chave']) if s is not None else None
                restrita = bool(r.get('restrita'))
                cx, cy = _centro(e['pontos'])
                lon, lat = g_.lonlat(cx, cy)
                f_salas.append(_feicao({'type': 'Polygon', 'coordinates': [_anel(e['pontos'], g_)]}, {
                    'predio': chave, 'andar': a, 'id': e['id'], 'sala': '' if restrita or s is None else s['chave'],
                    'rotulo': '' if restrita else (r.get('rotulo') or ''), 'restrita': restrita,
                    'uso': r.get('uso') or '',      # rodada 5: sala sugerida (sem cadastro) também abre "Ir até aqui"
                    # rodada 6: a tabela comum diz se o uso é destino (depósito, banheiro e circulação não são)
                    'destino': not restrita and bool(interior.USOS.get(r.get('uso') or '', {}).get('destino', True)),
                    'tipo': '' if s is None or restrita else s['tipo'],
                    'etiquetas': ','.join(imp['etiquetas']) if imp and not restrita else '',
                    'peso': (imp or {}).get('peso', 2) if not restrita else 1,
                    'cor': COR_RESTRITA if restrita else cor_da_sala(imp, s), 'centro': [round(lon, 7), round(lat, 7)]}))
            elif e['tipo'] == 'corredor':
                f_corr.append(_feicao({'type': 'LineString', 'coordinates': [[round(c, 7) for c in g_.lonlat(x, y)] for x, y in e['pontos']]},
                                      {'predio': chave, 'andar': a}))
            elif e['tipo'] in ('entrada', 'escada', 'rampa', 'elevador', 'banheiro'):
                lon, lat = g_.lonlat(*e['ponto'])
                f_pontos.append(_feicao({'type': 'Point', 'coordinates': [round(lon, 7), round(lat, 7)]}, {
                    'predio': chave, 'andar': a, 'tipo': e['tipo'], 'rotulo': e.get('rotulo') or '',
                    'acessivel': e.get('acessivel') is True, 'principal': bool(e.get('principal'))}))
    return f_salas, f_corr, f_pontos


def dados_predio(b, chave):
    """Salas, corredores e pontos das plantas publicadas de um prédio (o mapa 3D pede ao escolher o prédio), ou None."""
    import interior
    pp = interior.predios_publicados(b).get(chave)
    loc = b.local(chave) if hasattr(b, 'local') else None
    if pp is None and (loc is None or getattr(loc, 'tipo', '') != 'predio'):
        return None
    if pp is None:
        f_salas, f_corr, f_pontos = [], [], []
    else:
        f_salas, f_corr, f_pontos = elementos_do_predio(chave, pp, {s['chave']: s for s in cadastro.salas(b)}, importancias())
    return {'chave': chave, 'salas': _fc(f_salas), 'corredores': _fc(f_corr), 'pontos': _fc(f_pontos)}


# =============================================================================================== cartão da sala
def proxima_turma(chave, b, quando=None):
    """Próxima turma da sala hoje no plano do NURCA (ocupação planejada): {'inicio', 'fim', 'cursos'} ou None."""
    import ocupacao
    quando = quando or config.agora()
    periodo = ocupacao.periodo_atual(b)
    if not periodo:
        return None
    hora = quando.strftime('%H:%M')
    linhas = db.todos('SELECT * FROM ocupacao_planejada WHERE periodo = ? AND origem = ? AND sala_chave = ? AND dia_semana = ? '
                      'AND inicio > ? ORDER BY inicio', (periodo, ocupacao.origem_ativa(periodo), chave, quando.weekday(), hora))
    if not linhas:
        return None
    inicio = linhas[0]['inicio']
    mesmas = [r for r in linhas if r['inicio'] == inicio]
    return {'inicio': inicio, 'fim': max(r['fim'] for r in mesmas), 'cursos': sorted({r['curso'] for r in mesmas if r['curso']})}


def andar_na_planta(b, s):
    """(andar, lon/lat do centro) da sala desenhada numa planta publicada, ou (None, None)."""
    import interior
    if s['local'] is None:
        return None, None
    pp = interior.predio_com_planta(b, s['local'].chave)
    if pp is None:
        return None, None
    for a in pp.andares:
        for eid, r in pp.rotulos[a].items():
            if r.get('chave') == s['chave']:
                e = next((x for x in pp.elementos(a) if x['id'] == eid), None)
                if e is not None:
                    return a, pp.georefs[a].lonlat(*_centro(e['pontos']))
    return None, None


def ponto_da_sala(b, s):
    """(lon, lat, de onde veio) da sala: porta do levantamento, centro do desenho na planta publicada ou centro do prédio."""
    if s.get('porta'):
        return tuple(s['porta']), 'porta levantada em campo'
    if s['local'] is not None:
        _, centro = andar_na_planta(b, s)
        if centro is not None:
            return centro, 'desenho da planta publicada'
        return tuple(s['local'].centro), 'centro do prédio'
    return None, ''


def andar_da_sala(b, s):
    """Andar do cadastro ou, sem ele, o da planta publicada onde a sala está desenhada."""
    if s.get('andar') is not None:
        return s['andar']
    return andar_na_planta(b, s)[0]


def cartao_sala(b, chave):
    import ocupacao
    s = cadastro.sala(b, chave)
    if s is None or not s['publica']:
        return None
    imp = importancias().get(s['chave'])
    ponto, ponto_fonte = ponto_da_sala(b, s)
    perto = []
    if ponto is not None:
        perto = banheiros_perto(lista_banheiros(b), ponto, andar=andar_da_sala(b, s), local=s['local'].chave if s['local'] is not None else None)
    return {'s': s, 'imp': imp, 'agora': ocupacao.agora_da_sala(s['chave'], b), 'proxima': proxima_turma(s['chave'], b),
            'perto': perto, 'ponto_fonte': ponto_fonte, 'tipo': cadastro.TIPOS.get(s['tipo'], {}).get('nome', ''),
            'andar': andar_da_sala(b, s)}


# =============================================================================================== rotas públicas
@bp.get('/api/mapa3d.json')
def api_mapa3d():
    resp = jsonify(dados_api(base()))
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.get('/api/mapa3d/predio/<chave>.json')
def api_mapa3d_predio(chave):
    """Salas e elementos das plantas de um prédio, pedidos pelo mapa 3D só quando o prédio é escolhido (rodada 6)."""
    d = dados_predio(base(), chave[:80])
    if d is None:
        abort(404)
    resp = jsonify(d)
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.get('/vista/sala')
def vista_sala():
    """Fragmento do cartão da sala (folha da vista 3D)."""
    c = cartao_sala(base(), (request.args.get('chave') or '')[:120])
    if c is None:
        abort(404)
    resp = current_app.make_response(render_template('mapa3d_sala.html', ETIQUETAS=ETIQUETAS, TIPOS_BANHEIRO=TIPOS_BANHEIRO,
                                                     descrever_perto=descrever_perto, **c))
    resp.headers['X-Robots-Tag'] = 'noindex'
    return resp


@bp.get('/banheiros')
def banheiros():
    b = base()
    lista = lista_banheiros(b)
    grupos = {}
    for x in lista:
        grupos.setdefault(x['local'], {'predio': x['predio'], 'chave': x['local'], 'andares': {}})['andares'].setdefault(x['andar'], []).append(x)
    # rodada 5 (A.3): os prédios com banheiro conferido pela equipe primeiro; a página mostra 10 e "Mostrar todos (N)"
    ordem = sorted(grupos.values(), key=lambda g_: (not any(x['origem'] == 'cadastro' for xs in g_['andares'].values() for x in xs),
                                                    texto.normalizar(g_['predio'])))
    for g_ in ordem:
        g_['andares'] = sorted(g_['andares'].items())
    return render_template('mapa3d_banheiros.html', grupos=ordem, total=len(lista), TIPOS_BANHEIRO=TIPOS_BANHEIRO,
                           acessiveis=sum(1 for x in lista if x['acessivel']))


def _float(nome):
    try:
        v = float((request.args.get(nome) or '').replace(',', '.'))
    except ValueError:
        return None
    return v if math.isfinite(v) else None


@bp.get('/api/banheiros/perto')
def api_banheiros_perto():
    """?sala=<chave> ou ?lon=&lat=[&andar=]; &acessivel=1 só os acessíveis. Até 3 resultados."""
    b = base()
    so_acess = request.args.get('acessivel') == '1'
    if request.args.get('sala'):
        s = cadastro.sala(b, request.args['sala'][:120])
        if s is None or not s['publica']:
            abort(404)
        ponto, _ = ponto_da_sala(b, s)
        if ponto is None:
            return jsonify({'resultados': [], 'erro': 'Esta sala ainda não tem lugar no mapa.'})
        andar, local = andar_da_sala(b, s), (s['local'].chave if s['local'] is not None else None)
    else:
        lon, lat = _float('lon'), _float('lat')
        if lon is None or lat is None or not (-180 <= lon <= 180 and -90 <= lat <= 90):
            abort(400)
        ponto, local = (lon, lat), None
        andar = request.args.get('andar')
        andar = int(andar) if andar and re.fullmatch(r'-?\d{1,2}', andar) else None
    perto = banheiros_perto(lista_banheiros(b), ponto, andar=andar, local=local, so_acessiveis=so_acess)
    return jsonify({'resultados': [{'id': x['id'], 'nome': x['nome'], 'predio': x['predio'], 'local': x['local'], 'andar': x['andar'],
                                    'andar_nome': cadastro.andar_nome(x['andar']), 'tipos': [TIPOS_BANHEIRO[t] for t in x['tipos']],
                                    'acessivel': x['acessivel'], 'lonlat': x['lonlat'], 'distancia_m': x['distancia_m'],
                                    'descricao': descrever_perto(x), 'origem': x['origem']} for x in perto],
                    'aviso': 'Distância em linha reta; outro andar conta como mais %d m.' % PENALIDADE_ANDAR_M})


# =============================================================================================== painel do prédio (vista)
def andares_do_painel(chave):
    """Para o painel do prédio na vista: cada andar com a planta (publicada ou não) e os banheiros."""
    import interior
    import vista
    b = base()
    d = vista.info_predios(b).get(chave)
    if d is None:
        return None
    pp = interior.predio_com_planta(b, chave)
    plantas = list(pp.andares) if pp else []
    n, fonte, estimado = andares_de(d, plantas)
    bans = [x for x in lista_banheiros(b, {chave: pp} if pp else {}) if x['local'] == chave]
    linhas = []
    for k in range(n - 1, -1, -1):
        aqui = [x for x in bans if x['andar'] == k]
        linhas.append({'andar': k, 'nome': cadastro.andar_nome(k), 'planta': k in plantas, 'banheiros': len(aqui),
                       'acessiveis': sum(1 for x in aqui if x['acessivel'])})
    return {'n': n, 'fonte': fonte, 'estimado': estimado, 'linhas': linhas, 'url_planta': url_for('interior.ver', chave=chave) if pp else ''}


def _registrar(estado):
    import demonstracao
    app = estado.app
    app.jinja_env.globals.update(mapa3d_andares=andares_do_painel, ETIQUETAS_SALA=ETIQUETAS, TIPOS_BANHEIRO=TIPOS_BANHEIRO,
                                 MAPA3D_AEREA=AEREA)
    # {{ lista | map('extract', dicionario) }}: troca cada chave pelo valor do dicionário (nomes dos tipos e etiquetas)
    app.jinja_env.filters.setdefault('extract', lambda chave, d: d.get(chave, chave))
    seguranca.COM_LOCALIZACAO.add('mapa3d_equipe.banheiro')
    import mapa3d_navegacao                  # tours, checklist e ajuda "?" (BRIEF_NAV, seção A)
    mapa3d_navegacao.registrar(app)
    if preparar_demonstracao not in demonstracao.PREPARAR_EXTRAS:
        demonstracao.PREPARAR_EXTRAS.append(preparar_demonstracao)


bp.record_once(_registrar)


# =============================================================================================== equipe
@bp_equipe.before_request
def _modo_local():
    if getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


def _texto(nome, n):
    return ' '.join((request.form.get(nome) or '').split())[:n]


@bp_equipe.get('/')
@seguranca.so_equipe
def painel():
    b = base()
    lista = banheiros_cadastrados(so_publicados=False)
    for r in lista:
        loc = b.local(r['local_chave'])
        r['predio'] = loc.nome if loc is not None else r['local_chave']
    imps = importancias()
    salas = [s for s in cadastro.salas(b) if s['local'] is not None]
    salas.sort(key=lambda s: (s['chave'] not in imps, texto.normalizar(s['titulo'])))
    return render_template('mapa3d_equipe.html', banheiros=lista, imps=imps, salas=salas[:400], n_salas=len(salas),
                           ETIQUETAS=ETIQUETAS, PESOS=PESOS, TIPOS_BANHEIRO=TIPOS_BANHEIRO, SITUACOES=SITUACOES_BANHEIRO)


def _predios(b):
    import interior
    return [l for l in interior.predios_elegiveis(b) if l.chave not in cadastro.locais_ocultos()]


@bp_equipe.route('/banheiro/novo', methods=['GET', 'POST'])
@bp_equipe.route('/banheiro/<int:bid>', methods=['GET', 'POST'])
@seguranca.so_equipe
def banheiro(bid=None):
    b = base()
    linha = dict(db.um('SELECT * FROM banheiro WHERE id = ?', (bid,)) or {}) if bid else {}
    if bid and not linha:
        abort(404)
    erros, valores = {}, dict(linha)
    if request.method == 'POST':
        local = (request.form.get('local') or '').strip()
        loc = b.local(local)
        andar = (request.form.get('andar') or '0').strip()
        tipos = [t for t in request.form.getlist('tipos') if t in TIPOS_BANHEIRO]
        situacao = request.form.get('situacao') or 'publicado'
        valores = {'local_chave': local, 'andar': andar, 'nome': _texto('nome', 80), 'tipos': ','.join(tipos),
                   'observacao': _texto('observacao', 300), 'fonte': _texto('fonte', 200), 'situacao': situacao,
                   'verificado_em': (request.form.get('verificado_em') or '').strip()[:10], 'lon': None, 'lat': None}
        if loc is None or loc.tipo != 'predio':
            erros['local'] = 'Escolha o prédio na lista.'
        if not re.fullmatch(r'-?\d{1,2}', andar) or not -3 <= int(andar) <= 30:
            erros['andar'] = 'Use um número de -3 a 30 (0 = térreo).'
        if not tipos:
            erros['tipos'] = 'Marque pelo menos um tipo.'
        if situacao not in SITUACOES_BANHEIRO:
            erros['situacao'] = 'Situação inválida.'
        if not valores['fonte']:
            erros['fonte'] = 'Diga como foi levantado (ex.: visita em campo, data).'
        if valores['verificado_em'] and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', valores['verificado_em']):
            erros['verificado_em'] = 'Data no formato AAAA-MM-DD.'
        lon, lat = (request.form.get('lon') or '').strip(), (request.form.get('lat') or '').strip()
        if lon or lat:
            try:
                lonf, latf = float(lon.replace(',', '.')), float(lat.replace(',', '.'))
            except ValueError:
                erros['ponto'] = 'Ponto inválido.'
            else:
                if loc is not None and geo.distancia((lonf, latf), tuple(loc.centro)) > 400:
                    erros['ponto'] = 'O ponto fica a mais de 400 m do prédio escolhido.'
                else:
                    valores['lon'], valores['lat'] = round(lonf, 7), round(latf, 7)
        if not erros:
            agora, quem = _agora(), _quem()
            campos = ('local_chave', 'andar', 'nome', 'tipos', 'lon', 'lat', 'observacao', 'fonte', 'situacao', 'verificado_em')
            dados = [valores[c] if c != 'andar' else int(valores['andar']) for c in campos]
            dados[campos.index('verificado_em')] = valores['verificado_em'] or None
            if bid:
                db.executar('UPDATE banheiro SET %s, atualizado_em = ?, atualizado_por = ? WHERE id = ?' % ', '.join('%s = ?' % c for c in campos),
                            dados + [agora, quem, bid])
                acao = 'banheiro alterado'
            else:
                cur = db.executar('INSERT INTO banheiro (%s, criado_em, criado_por, atualizado_em, atualizado_por) VALUES (%s)'
                                  % (', '.join(campos), ', '.join('?' for _ in range(len(campos) + 4))), dados + [agora, quem, agora, quem])
                bid = cur.lastrowid
                acao = 'banheiro cadastrado'
            auditoria.registrar(acao, '%s, %s: %s' % (loc.nome, cadastro.andar_nome(int(andar)), ', '.join(TIPOS_BANHEIRO[t] for t in tipos)),
                                categoria='levantamento')
            flash('Banheiro salvo: %s, %s.' % (loc.nome, cadastro.andar_nome(int(andar)).lower()), 'ok')
            return redirect(url_for('mapa3d_equipe.painel') + '#banheiros')
    return render_template('mapa3d_banheiro_form.html', bid=bid, v=valores, erros=erros, predios=_predios(b),
                           TIPOS_BANHEIRO=TIPOS_BANHEIRO, SITUACOES=SITUACOES_BANHEIRO), (400 if erros else 200)


@bp_equipe.route('/sala/<path:chave>', methods=['GET', 'POST'])
@seguranca.so_equipe
def importancia(chave):
    b = base()
    s = cadastro.sala(b, chave)
    if s is None:
        abort(404)
    atual = importancias().get(s['chave']) or {'etiquetas': [], 'peso': 2, 'observacao': ''}
    erros = {}
    if request.method == 'POST':
        etiquetas = [e for e in request.form.getlist('etiquetas') if e in ETIQUETAS]
        peso = request.form.get('peso', '2')
        if peso not in ('1', '2', '3'):
            erros['peso'] = 'Escolha o peso.'
        if not etiquetas and request.form.get('acao') != 'limpar':
            erros['etiquetas'] = 'Marque pelo menos uma etiqueta (ou use "Tirar a importância").'
        if not erros:
            if request.form.get('acao') == 'limpar':
                db.executar('DELETE FROM sala_importancia WHERE sala_chave = ?', (s['chave'],))
                auditoria.registrar('importância da sala retirada', s['titulo'], categoria='cadastro')
                flash('Importância retirada: %s.' % s['titulo'], 'ok')
            else:
                db.executar('INSERT INTO sala_importancia (sala_chave, etiquetas, peso, observacao, atualizado_em, atualizado_por) '
                            'VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (sala_chave) DO UPDATE SET etiquetas = excluded.etiquetas, '
                            'peso = excluded.peso, observacao = excluded.observacao, atualizado_em = excluded.atualizado_em, '
                            'atualizado_por = excluded.atualizado_por',
                            (s['chave'], ','.join(etiquetas), int(peso), _texto('observacao', 300), _agora(), _quem()))
                auditoria.registrar('importância da sala definida', '%s: %s (peso %s)' % (
                    s['titulo'], ', '.join(ETIQUETAS[e]['nome'] for e in etiquetas), peso), categoria='cadastro')
                flash('Importância salva: %s.' % s['titulo'], 'ok')
            return redirect(url_for('mapa3d_equipe.painel') + '#salas')
        atual = {'etiquetas': etiquetas, 'peso': int(peso) if peso in ('1', '2', '3') else 2, 'observacao': _texto('observacao', 300)}
    return render_template('mapa3d_importancia_form.html', s=s, atual=atual, erros=erros, ETIQUETAS=ETIQUETAS, PESOS=PESOS), (400 if erros else 200)


# =============================================================================================== demonstração
def preparar_demonstracao(b, criados):
    """Modo demonstração: banheiros por andar no Bloco A07 e a importância das Salas 2 a 5 (só no banco de teste)."""
    import demonstracao
    marca = demonstracao.MARCA
    if db.um('SELECT 1 FROM banheiro WHERE fonte LIKE ?', ('%' + marca + '%',)):
        return
    loc = b.local(demonstracao.PREDIO)
    if loc is None:
        return
    agora, quem = _agora(), demonstracao.email_de('equipe')
    lon, lat = loc.centro
    itens = [(0, 'Banheiros do térreo · %s' % marca, 'masculino,feminino', 0.00018, 0.00002, 'publicado'),
             (0, 'Banheiro acessível e fraldário · %s' % marca, 'acessivel,fraldario,familia', 0.00022, 0.00002, 'publicado'),
             (1, 'Banheiros do 1º andar · %s' % marca, 'masculino,feminino', 0.0002, 0.00002, 'publicado'),
             (1, 'Banheiro novo, falta conferir · %s' % marca, 'acessivel', -0.0003, 0.0, 'rascunho')]
    for andar, nome, tipos, dx, dy, situacao in itens:
        db.executar('INSERT INTO banheiro (local_chave, andar, nome, tipos, lon, lat, observacao, fonte, situacao, verificado_em, '
                    'criado_em, criado_por, atualizado_em, atualizado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (loc.chave, andar, nome, tipos, round(lon + dx, 7), round(lat + dy, 7), 'Posição fictícia (%s).' % marca,
                     'Levantamento de demonstração (%s)' % marca, situacao, config.hoje().isoformat(), agora, quem, agora, quem))
        criados['banheiro'] = criados.get('banheiro', 0) + 1
    salas = demonstracao.SALAS_A07
    for k, etiquetas, peso in (('s2', 'aula', 3), ('s3', 'aula', 2), ('s4', 'aula,apoio', 1), ('s5', 'laboratorio,pesquisa', 3)):
        db.executar('INSERT OR IGNORE INTO sala_importancia (sala_chave, etiquetas, peso, observacao, atualizado_em, atualizado_por) '
                    'VALUES (?, ?, ?, ?, ?, ?)', (salas[k], etiquetas, peso, 'Importância de demonstração (%s).' % marca, agora, quem))
        criados['sala_importancia'] = criados.get('sala_importancia', 0) + 1


def blueprints():
    """Blueprints do mapa 3D e das ocorrências (app.py registra na ordem)."""
    import ocorrencias
    return [bp, bp_equipe] + ocorrencias.blueprints()
