"""Ir para uma sala (rodada 5, 08/12/2026, agente Salas): "Para onde você vai?" e o passo a passo até a sala.

Pedido do usuário: "o objetivo é ir para uma sala específica dentro de um bloco de forma fácil e rápida e bem guiada
[...] bem dividido para entender exatamente onde ele está".

- /ir: uma busca só ("Para onde você vai?") por número de sala, código ou nome do bloco, curso, coordenação,
  laboratório, "banheiro" e "banheiro acessível". Resultado: "Sala 5 · Bloco A07, Matemática · 1º andar", com um mapa
  pequeno do prédio. Sem JavaScript, a mesma busca no servidor.
- /ir/<destino>: celular primeiro. (1) o destino (nome, bloco, andar, "Planta sugerida", minutos e metros); (2) "De onde
  você sai?" (minha localização, código do QR da porta, um prédio, "já estou no prédio"); (3) o passo a passo, um passo
  por tela no celular e lista com a planta ao lado no computador, cada passo com a parte certa do mapa ou da planta
  ampliada, setas e número do passo, "Você está aqui" e o destino em destaque; (4) "Você chegou".
- O caminho é o mesmo do guia com câmera (/ar): a árvore de caminhos mais curtos de interior_grafo.arvore sobre as
  rotas a pé do OpenStreetMap e as plantas publicadas. Aqui entram só o prédio do destino e os prédios com QR code de
  "você está aqui" (sem atalhos inventados por dentro de outros prédios). A posição da pessoa (GPS) vai na própria
  URL da página, como no "Como chegar"; o servidor não guarda nada.
- Sem JavaScript: os mesmos passos em lista, com a planta e o mapa inteiros.
"""
import math
import re
import threading
from collections import OrderedDict

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, url_for
from markupsafe import Markup, escape

import busca
import cadastro
import config
import db
import geo
import interior
import interior_grafo as ig
import seguranca
import texto

bp = Blueprint('ir', __name__)

# ícones Lucide (ISC, os mesmos de icones.py) destas telas; setdefault não troca os que outros módulos registraram
import icones  # noqa: E402

for _nome, _svg in {
    'accessibility': "<circle cx='16' cy='4' r='1'/><path d='m18 19 1-7-6 1'/><path d='m5 8 3-3 5.5 3-2.36 3.5'/>"
                     "<path d='M4.24 14.5a5 5 0 0 0 6.88 6'/><path d='M13.76 17.5a5 5 0 0 0-6.88-6'/>",
    'bath': "<path d='M10 4 8 6'/><path d='M17 19v2'/><path d='M2 12h20'/><path d='M7 19v2'/>"
            "<path d='M9 5 7.621 3.621A2.121 2.121 0 0 0 4 5v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5'/>",
    'maximize-2': "<polyline points='15 3 21 3 21 9'/><polyline points='9 21 3 21 3 15'/><line x1='21' x2='14' y1='3' y2='10'/>"
                  "<line x1='3' x2='10' y1='21' y2='14'/>",
    'minus': "<path d='M5 12h14'/>",
    'x': "<path d='M18 6 6 18'/><path d='m6 6 12 12'/>",
    'arrow-right': "<path d='M5 12h14'/><path d='m12 5 7 7-7 7'/>",
    'footprints': "<path d='M4 16v-2.38C4 11.5 2.97 10.5 3 8c.03-2.72 1.49-6 4.5-6C9.37 2 10 3.8 10 5.5c0 3.11-2 5.66-2 8.68V16a2 2 0 1 1-4 0Z'/>"
                  "<path d='M20 20v-2.38c0-2.12 1.03-3.12 1-5.62-.03-2.72-1.49-6-4.5-6C14.63 6 14 7.8 14 9.5c0 3.11 2 5.66 2 8.68V20a2 2 0 1 0 4 0Z'/>"
                  "<path d='M16 17h4'/><path d='M4 13h4'/>",
    'box': "<path d='M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z'/>"
           "<path d='m3.3 7 8.7 5 8.7-5'/><path d='M12 22V12'/>",
    'flag': "<path d='M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528'/>",
    'sparkles': "<path d='M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 "
                ".963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 "
                "1-.963 0z'/><path d='M20 3v4'/><path d='M22 5h-4'/><path d='M4 17v2'/><path d='M5 18H3'/>",
}.items():
    icones.SVG.setdefault(_nome, _svg)

METROS_POR_MINUTO = 67.0
LIMITE_RESULTADOS = 10
RE_DE = re.compile(r'^(gps:-?\d{1,3}(\.\d+)?,-?\d{1,3}(\.\d+)?|qr:Q\d{4,6}|local:[\w.-]{1,80}|entrada:-?\d{1,2}:[a-z][a-z0-9-]{0,23})$')
RE_DESTINO = re.compile(r'^(sala:[\w.-]{1,120}|local:[\w.-]{1,80}|planta:[\w.-]{1,80}:-?\d{1,2}:[a-z][a-z0-9-]{0,23}|banheiro|banheiro_acessivel)$')
TERMOS_BANHEIRO = {'banheiro', 'banheiros', 'sanitario', 'sanitarios', 'wc', 'toalete', 'lavabo'}
_CACHE = OrderedDict()
_TRAVA = threading.Lock()
MAX_ARVORES = 24


def base():
    return current_app.extensions['repositorio'].atual()


def nome_andar(andar):
    return interior.nome_andar(andar) if andar is not None else ''


def predio_curto(loc):
    """'Bloco A07, Matemática' (código e nome sem repetir)."""
    if loc is None:
        return ''
    nome = loc.nome
    if loc.codigo:
        resto = re.sub(r'^\s*bloco\s+%s\s*[-–:]?\s*' % re.escape(loc.codigo), '', nome, flags=re.I).strip()
        return 'Bloco %s%s' % (loc.codigo, (', ' + resto) if resto and resto.lower() != ('bloco %s' % loc.codigo).lower() else '')
    return nome


# =============================================================================================== busca
def _itens_planta(b, pps):
    """Salas das plantas publicadas sem ligação com o cadastro (as sugeridas: "Sala 12", "Laboratório 2")."""
    itens = []
    for chave, pp in pps.items():
        curto = predio_curto(pp.loc)
        for d in pp.destinos():
            if d['sala']:
                continue                       # a sala do cadastro já entra pela busca de sempre
            itens.append(busca.Item('planta', 'planta:%s:%s' % (chave, d['valor']), d['nome'], '%s · %s' % (curto, nome_andar(d['andar'])),
                                    url_for('ir.rota', destino='planta:%s:%s' % (chave, d['valor'])), codigo='',
                                    textos=[pp.loc.nome, pp.loc.codigo, curto] + pp.loc.nomes(), icone='door-open',
                                    extra={'predio': chave, 'andar': d['andar'], 'elem': d['valor'].split(':', 1)[1]}))
    return itens


_CACHE_ITENS = {}
MAX_RESULTADOS = 120


def _itens_planta_cache(b, pps):
    chave = (current_app.config.get('DB_PATH', ''), b.versao, interior.assinatura_publicadas())
    if _CACHE_ITENS.get('chave') != chave:
        _CACHE_ITENS.clear()
        _CACHE_ITENS.update(chave=chave, itens=_itens_planta(b, pps))
    return _CACHE_ITENS['itens']


def buscar(b, q, de='', sem_escadas=False):
    """Resultados para "Para onde você vai?": [{'titulo', 'linha', 'url', 'tipo', 'sugerida', 'mini'}] e o total."""
    import publico
    termos = busca.termos_da_consulta(q)
    if not termos:
        return [], 0
    pps = interior.predios_publicados(b)
    args = {}
    if de:
        args['de'] = de
    if sem_escadas:
        args['sem_escadas'] = '1'
    saida = []
    if set(termos) & TERMOS_BANHEIRO:
        acess = any(t.startswith('acess') for t in termos)
        if any(pp.banheiros(True) for pp in pps.values()):
            saida.append({'titulo': 'Banheiro acessível mais perto', 'linha': 'O app procura a partir de onde você sai',
                          'url': url_for('ir.rota', destino='banheiro_acessivel', **args), 'tipo': 'banheiro', 'sugerida': False,
                          'mini': None, 'icone': 'accessibility'})
        if not acess and any(pp.banheiros() for pp in pps.values()):
            saida.insert(0, {'titulo': 'Banheiro mais perto', 'linha': 'O app procura a partir de onde você sai',
                             'url': url_for('ir.rota', destino='banheiro', **args), 'tipo': 'banheiro', 'sugerida': False, 'mini': None,
                             'icone': 'bath'})
        termos = [t for t in termos if t not in TERMOS_BANHEIRO and not t.startswith('acess')]
        if not termos:
            return saida, len(saida)
    itens = [i for i in publico.itens_busca(b) if i.tipo in ('sala', 'local')] + _itens_planta_cache(b, pps)
    achados = busca.buscar(itens, q, limite=MAX_RESULTADOS)
    total = len(achados) + len(saida)
    salas = {s['chave']: s for s in cadastro.salas(b, so_publicas=True)}
    for it in achados:
        if it.tipo == 'sala':
            s = salas.get(it.chave)
            if s is None:
                continue
            loc = s['local']
            pp = pps.get(loc.chave) if loc is not None else None
            andar = s['andar']
            no = pp.no_da_sala(s['chave']) if pp else None
            if andar is None and no:
                andar = pp.grafo.nos[no]['andar']
            partes = [predio_curto(loc) if loc is not None else (s['bloco_nome'] or 'Prédio ainda não localizado')]
            if andar is not None:
                partes.append(nome_andar(andar))
            saida.append({'titulo': interior.nome_simples(s), 'linha': ' · '.join(partes), 'tipo': 'sala',
                          'url': url_for('ir.rota', destino='sala:%s' % s['chave'], **args),
                          'sugerida': bool(pp and pp.sugerida), 'local_sugerido': bool(s.get('local_sugerido')),
                          'mini': mini_mapa(pp, no, loc), 'icone': it.icone})
        elif it.tipo == 'planta':
            pp = pps.get(it.extra['predio'])
            no = pp.no('%d:%s' % (it.extra['andar'], it.extra['elem'])) if pp else None
            saida.append({'titulo': it.titulo, 'linha': it.subtitulo, 'tipo': 'sala', 'url': url_for('ir.rota', destino=it.chave, **args),
                          'sugerida': bool(pp and pp.sugerida), 'mini': mini_mapa(pp, no, pp.loc if pp else None), 'icone': 'door-open'})
        else:
            loc = b.local(it.chave)
            if loc is None or loc.tipo not in ('predio', 'area'):
                continue
            pp = pps.get(loc.chave)
            saida.append({'titulo': predio_curto(loc), 'linha': 'Prédio%s' % (' · %d andares' % len(pp.andares) if pp and len(pp.andares) > 1 else ''),
                          'tipo': 'local', 'url': url_for('ir.rota', destino='local:%s' % loc.chave, **args), 'sugerida': bool(pp and pp.sugerida),
                          'mini': mini_mapa(pp, None, loc), 'icone': it.icone})
    return saida, total


def mini_mapa(pp, no, loc):
    """Desenho pequeno (SVG) do contorno do prédio com o ponto da sala. Só decorativo: a linha do resultado diz tudo."""
    if loc is None or not loc.aneis:
        return None
    pts = [geo.xy(tuple(p)) for poli in loc.aneis for p in poli[0]]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    lado = max(x1 - x0, y1 - y0, 10.0) * 1.15
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def t(p):
        return (50 + (p[0] - cx) / lado * 92, 50 - (p[1] - cy) / lado * 92)
    corpo = ''.join("<polygon points='%s'/>" % ' '.join('%.1f,%.1f' % t(geo.xy(tuple(p))) for p in poli[0]) for poli in loc.aneis)
    ponto = ''
    if pp is not None and no:
        m = pp.grafo.mundo(no)
        q = t(m)
        ponto = "<circle cx='%.1f' cy='%.1f' r='9'/>" % q
    return Markup("<svg class='ir-mini' viewBox='0 0 100 100' aria-hidden='true' focusable='false'><g class='ir-mini-predio'>%s</g>"
                  "<g class='ir-mini-ponto'>%s</g></svg>" % (corpo, ponto))


# =============================================================================================== árvore de caminhos
def _assinatura():
    import ar
    return (base().versao, interior.assinatura_publicadas(), ar._assinatura_cadastro(), interior.assinatura_qr(),
            tuple(sorted(cadastro.locais_ocultos())), current_app.config.get('DB_PATH', ''))


def arvore(b, destino, valor, sem_escadas):
    """Árvore até o destino com o prédio do destino e os prédios que têm QR de "você está aqui" (ou todos, para o
    banheiro mais perto). Guardada em cache como a do /ar."""
    chave = (valor, bool(sem_escadas)) + _assinatura()
    with _TRAVA:
        if chave in _CACHE:
            _CACHE.move_to_end(chave)
            return _CACHE[chave]
    pps = interior.predios_publicados(b)
    if destino['tipo'] == 'banheiro':
        usar = set(pps)
    else:
        usar = {c for c, _ in destino['internos']} | {a['local'] for a in interior.ancoras(b).values()}
        if destino.get('predio'):
            usar.add(destino['predio'])
    predios = {c: pp for c, pp in pps.items() if c in usar}
    arv = ig.arvore(b.grafo, {c: pp.grafo for c, pp in predios.items()}, destinos_internos=destino['internos'],
                    pontos_destino=destino['pontos'], sem_escadas=sem_escadas, contornos={c: pp.contornos for c, pp in predios.items()})
    corpo = (arv, predios)
    with _TRAVA:
        _CACHE[chave] = corpo
        while len(_CACHE) > MAX_ARVORES:
            _CACHE.popitem(last=False)
    return corpo


def _no_perto_dos_pontos(arv, pontos, raio=80.0):
    """Nó externo da árvore que minimiza 1,3 x a distância até um dos pontos + os metros que faltam."""
    pts = [geo.xy(tuple(p)) for p in pontos]
    melhor = None
    for i, n in enumerate(arv['nos']):
        if n[6] is not None:
            continue
        q = geo.xy((n[0], n[1]))
        d = min(math.hypot(q[0] - p[0], q[1] - p[1]) for p in pts)
        if d > raio:
            continue
        nota = 1.3 * d + n[3]
        if melhor is None or nota < melhor[0]:
            melhor = (nota, i)
    return melhor[1] if melhor else None


def origem(b, arv, predios, de):
    """(índice do nó de partida, descrição) para o valor de 'de', ou (None, motivo)."""
    tipo, _, resto = de.partition(':')
    if tipo == 'gps':
        try:
            lat, lon = [float(x) for x in resto.split(',')]
        except ValueError:
            return None, {'erro': 'Posição inválida.'}
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None, {'erro': 'Posição inválida.'}
        i = ig.no_mais_perto(arv, (lon, lat))
        if i is None:
            return None, {'erro': 'Você está longe dos caminhos do campus (mais de 150 m). Escolha um prédio.'}
        return i, {'tipo': 'gps', 'nome': 'Sua localização', 'de_nome': 'da sua localização', 'lonlat': (lon, lat)}
    if tipo == 'qr':
        a = interior.ancoras(b).get(resto)
        if not a:
            return None, {'erro': 'Esse QR code não está numa planta publicada. Escolha um prédio.'}
        pp = predios.get(a['local'])
        no = pp.grafo.no_do_elemento.get((a['andar'], a['elem'])) if pp else None
        i = arv['internos'].get('%s|%s' % (a['local'], no)) if no else None
        if i is None:
            return None, {'erro': 'Não há caminho desse QR code até o destino.'}
        return i, {'tipo': 'qr', 'nome': 'QR %s · %s, %s' % (resto, a['predio_curto'], a['andar_nome'].lower()), 'predio': a['local'],
                   'andar': a['andar'], 'xy': a['xy']}
    if tipo == 'entrada':
        andar, _, eid = resto.partition(':')
        for c, pp in predios.items():
            no = pp.grafo.no_do_elemento.get((int(andar), eid))
            if no and pp.grafo.nos[no]['tipo'] == 'entrada':
                i = arv['internos'].get('%s|%s' % (c, no))
                if i is not None:
                    e = pp.grafo.elementos.get((int(andar), eid)) or {}
                    return i, {'tipo': 'entrada', 'nome': '%s do %s' % (e.get('rotulo') or 'Entrada', interior.nome_curto(pp.loc)),
                               'de_nome': 'da %s' % (e.get('rotulo') or 'entrada').lower(),
                               'predio': c, 'andar': int(andar), 'xy': e.get('ponto')}
        return None, {'erro': 'Escolha uma entrada do prédio.'}
    if tipo == 'local':
        loc = b.local(resto)
        if loc is None or loc.chave in cadastro.locais_ocultos():
            return None, {'erro': 'Escolha um prédio da lista.'}
        i = _no_perto_dos_pontos(arv, loc.vertices)
        if i is None:
            return None, {'erro': 'Não achei caminho mapeado perto de %s.' % loc.nome}
        return i, {'tipo': 'local', 'nome': predio_curto(loc), 'de_nome': do_predio(so_codigo(loc)), 'local': loc}
    return None, {'erro': 'Escolha de onde você sai.'}


# =============================================================================================== passos
FEMININOS = {'biblioteca', 'reitoria', 'prefeitura', 'casa', 'coordenação', 'clínica', 'unidade', 'usina', 'sala', 'gráfica',
             'cantina', 'lanchonete', 'fundação', 'estação', 'oficina', 'creche', 'escola', 'incubadora', 'pró-reitoria', 'diretoria',
             'secretaria', 'vigilância', 'guarita', 'academia', 'quadra', 'piscina', 'capela', 'editora', 'farmácia', 'residência',
             'policlínica', 'central', 'subestação', 'associação', 'rádio', 'tv', 'garagem', 'portaria', 'assessoria', 'ouvidoria'}
VIAS_FEMININAS = ('rua', 'avenida', 'calçada', 'passarela', 'rodovia', 'estrada', 'via', 'alameda', 'travessa', 'praça', 'trilha', 'ciclovia')
VIAS_MASCULINAS = ('caminho', 'corredor', 'acesso', 'estacionamento', 'bosque', 'pátio', 'largo', 'ramal', 'beco')


def so_codigo(loc):
    """'Bloco A06' (o nome curto das instruções); sem código, o nome do prédio."""
    return ('Bloco %s' % loc.codigo) if loc.codigo else loc.nome


def do_predio(nome):
    """'do Bloco A06' ou 'da Biblioteca Central'."""
    primeira = (nome.split() or [''])[0].lower()
    return '%s %s' % ('da' if primeira in FEMININOS else 'do', nome)


def _pela_via(via):
    primeira = (via.split() or [''])[0].lower()
    if primeira in VIAS_FEMININAS:
        return 'pela %s' % via
    if primeira in VIAS_MASCULINAS:
        return 'pelo %s' % via
    return 'por %s' % via


def _texto_do_passo(p, k, partida, destino_nome, predio_destino=''):
    """Instrução curta e completa (o lado da escada entra na frase: "Suba a escada à direita até o 1º andar")."""
    texto_, detalhe = p['texto'], p.get('detalhe') or ''
    if detalhe == 'trecho sem caminho mapeado':
        detalhe = ''                           # um trecho reto até a porta: a linha do mapa mostra
    if p['seta'] in ('subir', 'descer', 'elevador') and detalhe:
        m = re.match(r'^(a escada|o elevador|a rampa) fica (à direita|à esquerda)$', detalhe)
        if m:
            if p['seta'] == 'elevador':
                texto_ = 'Pegue o elevador %s até o %s' % (m.group(2), texto_.rsplit('até o ', 1)[-1])
            else:
                texto_ = texto_.replace(' até o ', ' %s até o ' % m.group(2), 1)
            detalhe = ''
    via = detalhe[4:] if detalhe.startswith('por ') else ''
    if 'sem caminho mapeado' in via:
        via, detalhe = '', ''
    # "até o Bloco A07" / "até a Biblioteca Central" (o artigo de do_predio sem o "d")
    ate = (' até %s' % do_predio(predio_destino)[1:]) if predio_destino and p.get('andar') is None else ''
    if k == 0 and partida.get('tipo') == 'local' and p['seta'] not in ('entrar', 'chegada'):
        # o prédio de onde sai já está no cartão "Saindo do Bloco A06": a instrução fica curta
        texto_ = 'Saia e siga %s%s' % (_pela_via(via), ate) if via else 'Saia e siga a linha%s' % ate
        detalhe = ''
    elif k == 0 and partida.get('tipo') == 'gps' and p['seta'] not in ('entrar', 'chegada'):
        texto_ = 'Siga %s%s' % (_pela_via(via), ate) if via else 'Siga a linha do mapa%s' % ate
        detalhe = ''
    elif via:
        detalhe = 'Siga %s' % _pela_via(via)
    if p['seta'] == 'chegada':
        texto_ = 'Você chegou: %s' % destino_nome
        if detalhe.startswith('fica '):
            detalhe = 'A porta %s' % detalhe
    return texto_, detalhe


def _vista_do_passo(caminho, p):
    """Onde o passo acontece: ('campus', None, None) ou ('planta', prédio, andar)."""
    nos = caminho[p['inicio']:p['fim'] + 1] or caminho[-1:]
    dentro = [n for n in nos if n['andar'] is not None]
    if p['seta'] in ('subir', 'descer', 'elevador'):
        n = nos[-1]
        return ('planta', n['predio'], n['andar'])
    if not dentro or len(dentro) * 2 < len(nos) and p['seta'] != 'entrar':
        return ('campus', None, None)
    n = dentro[-1]
    return ('planta', n['predio'], n['andar'])


def montar(b, destino_valor, de, sem_escadas):
    """Tudo o que a página precisa. Devolve dict (ou None se o destino não existe)."""
    import ar
    d = ar.resolver_destino(b, destino_valor)
    if d is None:
        return None
    pps = interior.predios_publicados(b)
    pp = pps.get(d['predio']) if d.get('predio') else None
    s = cadastro.sala(b, destino_valor[5:]) if destino_valor.startswith('sala:') else None
    no_destino = d['internos'][0][1] if d['internos'] and d['tipo'] != 'banheiro' else None
    andar = d.get('andar')
    nome = d['nome']
    elem = None
    if s is not None:
        nome = interior.nome_simples(s)
    elif destino_valor.startswith('planta:') and pp is not None and no_destino:
        n = pp.grafo.nos[no_destino]
        nome = pp.rotulos.get(n['andar'], {}).get(n['elem'], {}).get('rotulo') or n['rotulo'] or 'Banheiro'
    elif d['tipo'] == 'local' and pp is None:
        nome = predio_curto(b.local(d['predio']))
    if pp is not None and no_destino:
        elem = pp.grafo.nos[no_destino]['elem']
        andar = pp.grafo.nos[no_destino]['andar']
    loc = b.local(d['predio']) if d.get('predio') else None
    info = {'valor': destino_valor, 'nome': nome, 'tipo': d['tipo'], 'loc': loc, 'pp': pp, 'andar': andar, 'elem': elem, 's': s,
            'com_planta': bool(pp and no_destino), 'sugerida': bool(pp and pp.sugerida), 'banheiro': d['tipo'] == 'banheiro',
            'local_sugerido': bool(s and s.get('local_sugerido')), 'local_motivo': (s or {}).get('local_motivo', '')}
    saida = {'destino': info, 'rota': None, 'erro': '', 'partida': None}
    if not de:
        return saida
    if seguranca.LIMITE_ROTAS.estourou(seguranca.ip_cliente()):
        saida['erro'] = 'Muitos pedidos de rota em pouco tempo. Espere um minuto.'
        return saida
    seguranca.LIMITE_ROTAS.contar(seguranca.ip_cliente())
    arv, predios = arvore(b, d, destino_valor, sem_escadas)
    if arv is None:
        saida['erro'] = 'Não encontrei caminho mapeado até o destino.'
        return saida
    inicio, partida = origem(b, arv, predios, de)
    if inicio is None:
        saida['erro'] = partida['erro']
        return saida
    caminho = ig.caminho_da_arvore(arv, inicio)
    if len(caminho) < 2 and arv['nos'][inicio][2] == -1:
        caminho = caminho * 2
    tipo_inicio = {'gps': 'gps', 'qr': 'qr', 'entrada': 'entrada'}.get(partida['tipo'], '')
    passos = ig.instrucoes(caminho, nome, tipo_inicio)
    planta_xy = arv['planta_xy']
    for n in caminho:
        xy = planta_xy.get(str(n['indice']))
        n['xy'] = tuple(xy) if xy else None
        n['lonlat'] = tuple(arv['nos'][n['indice']][:2])
    fim = caminho[-1]
    if d['tipo'] == 'banheiro' and fim.get('predio'):
        info['pp'] = pp = pps.get(fim['predio'])
        info['loc'] = loc = pp.loc if pp else None
        info['andar'] = fim['andar']
        info['com_planta'] = pp is not None
        info['sugerida'] = bool(pp and pp.sugerida)
    metros = arv['nos'][inicio][3]
    lista = []
    for k, p in enumerate(passos):
        texto_, detalhe = _texto_do_passo(p, k, partida, nome, so_codigo(loc) if loc is not None else '')
        vista = _vista_do_passo(caminho, p)
        lista.append(dict(p, texto=texto_, detalhe=detalhe, vista=vista, n=k + 1))
    saida.update(rota={'passos': lista, 'caminho': caminho, 'metros': int(round(metros)),
                       'minutos': max(1, int(round(metros / METROS_POR_MINUTO))),
                       'fora': any(n['andar'] is None for n in caminho), 'dentro': any(n['andar'] is not None for n in caminho)},
                 partida=partida)
    return saida


# =============================================================================================== desenhos da rota
def trechos_por_planta(caminho, passos):
    """{(prédio, andar): [{'passo', 'pontos'}...]} e as marcas de início e fim (o formato de interior.desenhar)."""
    saida = {}
    for k, p in enumerate(passos):
        ini = 0 if k == 0 else p['inicio']
        fim = len(caminho) - 1 if p['seta'] == 'chegada' else p['fim']
        if p['seta'] == 'chegada' and k > 0:
            ini = passos[k - 1]['fim']
        grupo = None
        for n in caminho[ini:fim + 1]:
            if n['andar'] is None or n.get('xy') is None:
                grupo = None
                continue
            chave = (n['predio'], n['andar'])
            if grupo is None or grupo[0] != chave:
                grupo = (chave, {'passo': k, 'pontos': []})
                saida.setdefault(chave, []).append(grupo[1])
            grupo[1]['pontos'].append(n['xy'])
    dentro = [n for n in caminho if n['andar'] is not None and n.get('xy') is not None]
    if dentro:
        if caminho[0]['andar'] is not None:
            saida.setdefault((caminho[0]['predio'], caminho[0]['andar']), []).append({'passo': -1, 'pontos': [caminho[0]['xy']], 'inicio': True})
        n = caminho[-1]
        if n['andar'] is not None and n.get('xy') is not None:
            saida.setdefault((n['predio'], n['andar']), []).append({'passo': -1, 'pontos': [n['xy']], 'fim': True})
    return saida


class Campus:
    """Mapa do campus em SVG (metros da projeção local de geo.py): prédios perto da rota, o prédio do destino em
    destaque, a linha de cada passo com setas e números e o "Você está aqui"."""

    def __init__(self, b, pontos, destaque=None, origem_loc=None, margem=45.0):
        self.b = b
        pts = [geo.xy(tuple(p)) for p in pontos]
        if destaque is not None and destaque.aneis:
            pts += [geo.xy(tuple(p)) for poli in destaque.aneis for p in poli[0]]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.x0, self.x1 = min(xs) - margem, max(xs) + margem
        self.y0, self.y1 = min(ys) - margem, max(ys) + margem
        if self.x1 - self.x0 < 160:
            meio = (self.x0 + self.x1) / 2
            self.x0, self.x1 = meio - 80, meio + 80
        if self.y1 - self.y0 < 120:
            meio = (self.y0 + self.y1) / 2
            self.y0, self.y1 = meio - 60, meio + 60
        self.w, self.h = self.x1 - self.x0, self.y1 - self.y0
        self.destaque, self.origem_loc = destaque, origem_loc

    def t(self, lonlat):
        x, y = geo.xy(tuple(lonlat))
        return (x - self.x0, self.y1 - y)

    def caixa(self, pontos, margem=18.0):
        q = [self.t(p) for p in pontos]
        if not q:
            return None
        xs, ys = [p[0] for p in q], [p[1] for p in q]
        lado = max(max(xs) - min(xs), max(ys) - min(ys), 40.0)
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        lado += 2 * margem
        return [round(cx - lado / 2, 1), round(cy - lado / 2, 1), round(lado, 1), round(lado, 1)]

    def svg(self, caminho, passos, partida, ident='campus'):
        fonte = max(2.2, min(6.0, max(self.w, self.h) / 70.0))
        partes = ["<svg class='guia-planta ir-campus' viewBox='0 0 %.1f %.1f' role='img' aria-labelledby='%s-t %s-d' "
                  "preserveAspectRatio='xMidYMid meet' data-vb-w='%.1f' data-vb-h='%.1f'>" % (self.w, self.h, ident, ident, self.w, self.h),
                  "<title id='%s-t'>Mapa do caminho pelo campus</title>" % ident,
                  "<desc id='%s-d'>Os passos estão em texto ao lado do mapa.</desc>" % ident,
                  # o fundo passa das bordas: a caixa mostra além do viewBox (preserveAspectRatio "meet" e o zoom)
                  "<rect class='guia-fundo ir-campus-fundo' x='%.1f' y='%.1f' width='%.1f' height='%.1f'/>"
                  % (-2 * self.w, -2 * self.h, 5 * self.w, 5 * self.h)]
        caixa = (self.x0, self.y0, self.x1, self.y1)
        for l in self.b.locais.values():
            if l.tipo != 'predio' or not l.aneis:
                continue
            c = geo.xy(tuple(l.centro))
            if not (caixa[0] - 60 <= c[0] <= caixa[2] + 60 and caixa[1] - 60 <= c[1] <= caixa[3] + 60):
                continue
            classe = 'ir-campus-predio'
            if self.destaque is not None and l.chave == self.destaque.chave:
                classe += ' is-destino'
            elif self.origem_loc is not None and l.chave == self.origem_loc.chave:
                classe += ' is-origem'
            for poli in l.aneis:
                partes.append("<polygon class='%s' points='%s'/>" % (classe, ' '.join('%.1f,%.1f' % self.t(p) for p in poli[0])))
        # rótulos dos códigos dos blocos (só os que têm código), o destino maior
        for l in self.b.locais.values():
            if l.tipo != 'predio' or not l.codigo or not l.aneis:
                continue
            c = geo.xy(tuple(l.centro))
            if not (caixa[0] <= c[0] <= caixa[2] and caixa[1] <= c[1] <= caixa[3]):
                continue
            p = self.t(l.centro)
            grande = self.destaque is not None and l.chave == self.destaque.chave
            partes.append("<text class='ir-campus-codigo%s' x='%.1f' y='%.1f' font-size='%.1f' data-fs='%.1f'>%s</text>"
                          % (' is-destino' if grande else '', p[0], p[1] + fonte * 0.35, fonte * (1.5 if grande else 1.0),
                             fonte * (1.5 if grande else 1.0), escape(l.codigo)))
        numeros = []
        for k, p in enumerate(passos):
            ini = 0 if k == 0 else p['inicio']
            fim = len(caminho) - 1 if p['seta'] == 'chegada' else p['fim']
            if p['seta'] == 'chegada' and k > 0:
                ini = passos[k - 1]['fim']
            pts = [self.t(n['lonlat']) for n in caminho[ini:fim + 1] if n['andar'] is None]
            if len(pts) >= 2:
                partes.append("<polyline class='guia-rota-linha' data-passo='%d' points='%s'/>" % (k, ' '.join('%.1f,%.1f' % q for q in pts)))
                numeros.append((k, pts[0], pts))
        for k, inicio, pts in numeros:
            andado, proxima = 0.0, fonte * 4
            for a, c in zip(pts, pts[1:]):
                comp = math.hypot(c[0] - a[0], c[1] - a[1])
                while comp > 0.01 and andado + comp >= proxima:
                    f = (proxima - andado) / comp
                    x, y = a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f
                    giro = math.degrees(math.atan2(c[1] - a[1], c[0] - a[0]))
                    partes.append("<path class='guia-rota-seta' data-passo='%d' data-tam='%.1f' d='M%.1f %.1fL%.1f 0L%.1f %.1f' "
                                  "transform='translate(%.1f %.1f) rotate(%.1f)'/>"
                                  % (k, fonte * 0.84, -fonte * 0.45, -fonte * 0.42, fonte * 0.3, -fonte * 0.45, fonte * 0.42, x, y, giro))
                    proxima += fonte * 7
                andado += comp
            partes.append("<g class='guia-passo-num' data-passo='%d' transform='translate(%.1f %.1f)'><circle r='%.1f'/>"
                          "<text y='%.1f' font-size='%.1f'>%d</text></g>" % (k, inicio[0], inicio[1], fonte * 0.85, fonte * 0.36, fonte, k + 1))
        if caminho and caminho[0]['andar'] is None:
            p = self.t(partida['lonlat']) if partida and partida.get('lonlat') else self.t(caminho[0]['lonlat'])
            partes.append("<g class='guia-aqui' data-tam='%.1f' transform='translate(%.1f %.1f)'><circle class='guia-aqui-onda' r='%.1f'/>"
                          "<circle class='guia-aqui-ponto' r='%.1f'/><text class='guia-aqui-texto' y='%.1f' font-size='%.1f'>Você está aqui</text></g>"
                          % (fonte * 1.6, p[0], p[1], fonte * 2.2, fonte * 0.8, -fonte * 2.6, fonte * 1.3))
        fora = [n for n in caminho if n['andar'] is None]
        if fora and caminho[-1]['andar'] is None:
            p = self.t(fora[-1]['lonlat'])
            partes.append("<g class='guia-rota-fim' data-tam='%.1f' transform='translate(%.1f %.1f)'><circle r='%.1f'/></g>"
                          % (fonte * 1.8, p[0], p[1], fonte * 0.9))
        partes.append(interior.rosa_norte(self.w - fonte * 3.0, fonte * 3.0, 0.0, fonte))
        escala = 50 if self.w < 500 else 100
        partes.append("<g class='guia-escala'><path d='M%.1f %.1f h%d'/><text x='%.1f' y='%.1f' font-size='%.1f'>%d m</text></g>"
                      % (fonte, self.h - fonte, escala, fonte + escala / 2, self.h - fonte * 1.5, fonte * 0.9, escala))
        partes.append('</svg>')
        return Markup(''.join(partes))


def plantas(b, info, rota, sufixo='ir'):
    """[{'predio', 'andar', 'svg', 'svg_em_pe', 'nome'}] dos andares que a página mostra: todos do prédio do destino e
    os andares de outros prédios por onde a rota passa (QR lido em outro prédio)."""
    pp_dest = info['pp']
    trechos = trechos_por_planta(rota['caminho'], rota['passos']) if rota else {}
    chaves = []
    if pp_dest is not None:
        chaves += [(pp_dest.loc.chave, a) for a in pp_dest.andares]
    for c in sorted(trechos, key=lambda k: (k[0] != (pp_dest.loc.chave if pp_dest else ''), k)):
        if c not in chaves:
            chaves.append(c)
    pps = interior.predios_publicados(b)
    saida = []
    for predio, andar in chaves:
        pp = pps.get(predio)
        if pp is None or andar not in pp.plantas:
            continue
        destaque = info['elem'] if pp_dest is not None and predio == pp_dest.loc.chave and andar == info['andar'] else None
        args = dict(rota=trechos.get((predio, andar)), destaque=destaque, sufixo='-%s-%s' % (sufixo, re.sub(r'[^a-z0-9]', '', predio.lower())))
        g = pp.georefs[andar]
        dados, cont, rot = pp.plantas[andar]['dados'], pp.contornos[andar], pp.rotulos[andar]
        saida.append({'predio': predio, 'andar': andar, 'nome': interior.nome_andar(andar), 'predio_nome': interior.nome_curto(pp.loc),
                      'svg': interior.desenhar(dados, g, cont, rot, andar, pp.loc.nome, **args),
                      'svg_em_pe': interior.desenhar(dados, g, cont, rot, andar, pp.loc.nome, em_pe=True, **args) if interior.vale_em_pe(g) else None,
                      'georef': g, 'id': id_do_desenho(predio, andar)})
    return saida


def caixas_dos_passos(rota, desenhos, campus):
    """Para cada passo: o desenho (id) e o retângulo a mostrar (largo e em pé), para o planta.js ampliar o passo."""
    por_chave = {(d['predio'], d['andar']): d for d in desenhos}
    caminho = rota['caminho']
    for k, p in enumerate(rota['passos']):
        ini = 0 if k == 0 else p['inicio']
        fim = len(caminho) - 1 if p['seta'] == 'chegada' else p['fim']
        if p['seta'] == 'chegada' and k > 0:
            ini = passos_fim(rota['passos'], k)
        nos = caminho[ini:fim + 1] or caminho[-1:]
        tipo, predio, andar = p['vista']
        p['desenho'], p['caixa'], p['caixa_em_pe'] = '', None, None
        if tipo == 'planta' and (predio, andar) in por_chave:
            d = por_chave[(predio, andar)]
            pts = [n['xy'] for n in nos if n['andar'] == andar and n['predio'] == predio and n.get('xy')]
            if not pts:
                pts = [n['xy'] for n in caminho if n['andar'] == andar and n['predio'] == predio and n.get('xy')][-1:]
            p['desenho'] = d['id']
            p['caixa'] = interior.caixa_do_trecho(pts, d['georef'], margem=5.0)
            if d['svg_em_pe'] is not None:
                p['caixa_em_pe'] = interior.caixa_do_trecho(pts, d['georef'], em_pe=True, margem=5.0)
        elif campus is not None:
            pts = [n['lonlat'] for n in nos]
            p['desenho'] = 'ir-campus'
            p['caixa'] = campus.caixa(pts)


def passos_fim(passos, k):
    return passos[k - 1]['fim']


def andares_do_predio(info, rota):
    """Pilha de andares do prédio do destino, de cima para baixo: [{'andar', 'nome', 'destino', 'partida'}]."""
    pp = info['pp']
    if pp is None:
        return []
    partida_andar = None
    if rota and rota['caminho'][0]['andar'] is not None and rota['caminho'][0]['predio'] == pp.loc.chave:
        partida_andar = rota['caminho'][0]['andar']
    elif rota:
        entrou = next((n for n in rota['caminho'] if n['andar'] is not None and n['predio'] == pp.loc.chave), None)
        partida_andar = entrou['andar'] if entrou else None
    return [{'andar': a, 'nome': interior.nome_andar(a), 'destino': a == info['andar'], 'partida': a == partida_andar,
             'id': id_do_desenho(pp.loc.chave, a)} for a in sorted(pp.andares, reverse=True)]


def id_do_desenho(predio, andar):
    return 'ir-andar-%s-%s' % (re.sub(r'[^a-z0-9]', '', predio.lower()), str(andar).replace('-', 'm'))


# =============================================================================================== páginas
POLITICA = {'geolocation': '(self)'}


@bp.after_request
def cabecalhos_da_rota(resposta):
    """"Minha localização" pede o GPS do navegador só no /ir/<destino> (o resto do site continua com geolocation=())."""
    if request.endpoint == 'ir.rota' and resposta.status_code < 400:
        import ar
        padrao = seguranca.cabecalhos(Response())
        resposta.headers['Permissions-Policy'] = ar.politica_permissoes(padrao.headers['Permissions-Policy'], POLITICA)
    return resposta


def _de_valido(de):
    de = (de or '').strip()[:160]
    return de if RE_DE.match(de) else ''


def _opcoes_predios(b):
    import publico
    locais, _ = publico.opcoes_rota(b)
    return [l for l in locais if l.tipo == 'predio']


@bp.get('/ir')
def inicio():
    b = base()
    q = (request.args.get('q') or '').strip()[:120]
    de = _de_valido(request.args.get('de'))
    sem_escadas = request.args.get('sem_escadas') == '1'
    resultados, total = buscar(b, q, de, sem_escadas) if q else ([], 0)
    todas = request.args.get('todas') == '1'
    mostrar = resultados if todas else resultados[:LIMITE_RESULTADOS]
    return render_template('ir_inicio.html', q=q, de=de, sem_escadas=sem_escadas, resultados=mostrar, total=len(resultados),
                           todas=todas, atalhos=_atalhos(b, de, sem_escadas))


def _atalhos(b, de, sem_escadas):
    """Atalhos da tela vazia: banheiros e, na demonstração, uma sala de exemplo."""
    pps = interior.predios_publicados(b)
    args = {'de': de} if de else {}
    if sem_escadas:
        args['sem_escadas'] = '1'
    saida = []
    if any(pp.banheiros() for pp in pps.values()):
        saida.append({'rotulo': 'Banheiro', 'url': url_for('ir.rota', destino='banheiro', **args), 'icone': 'bath'})
    if any(pp.banheiros(True) for pp in pps.values()):
        saida.append({'rotulo': 'Banheiro acessível', 'url': url_for('ir.rota', destino='banheiro_acessivel', **args), 'icone': 'accessibility'})
    return saida


@bp.get('/api/ir/busca')
def api_busca():
    q = (request.args.get('q') or '').strip()[:120]
    resultados, total = buscar(base(), q) if len(q) >= 2 else ([], 0)
    return jsonify({'consulta': q, 'total': len(resultados),
                    'resultados': [{k: (str(v) if k == 'mini' and v else v) for k, v in r.items()} for r in resultados[:LIMITE_RESULTADOS]]})


@bp.get('/ir/<destino>')
def rota(destino):
    destino = (destino or '').strip()[:200]
    if not RE_DESTINO.match(destino):
        abort(404)
    b = base()
    sem_escadas = request.args.get('sem_escadas') == '1'
    qr = (request.args.get('qr') or '').strip().upper().replace(' ', '')
    if qr:                                     # código digitado (formulário sem JavaScript): vira de=qr:<código>
        if re.fullmatch(r'Q\d{4,6}', qr):
            return redirect(url_for('ir.rota', destino=destino, de='qr:%s' % qr, sem_escadas='1' if sem_escadas else None) + '#ir-passos')
        return redirect(url_for('ir.rota', destino=destino, sem_escadas='1' if sem_escadas else None))
    de = _de_valido(request.args.get('de'))
    r = montar(b, destino, de, sem_escadas)
    if r is None:
        return render_template('erro.html', codigo=404, titulo='Destino não encontrado',
                               mensagem='Esse destino não existe ou não está no mapa público. Procure de novo em "Para onde você vai?".'), 404
    info, rt = r['destino'], r['rota']
    desenhos = plantas(b, info, rt)
    # 1º nível de "onde fica": o campus com o bloco em destaque (e, com rota, o caminho por fora)
    campus = None
    if rt and rt['fora']:
        fora = [n['lonlat'] for n in rt['caminho'] if n['andar'] is None]
        partida = r['partida'] or {}
        campus = Campus(b, fora + ([partida['lonlat']] if partida.get('lonlat') else []), destaque=info['loc'], origem_loc=partida.get('local'))
    elif info['loc'] is not None and info['loc'].aneis:
        campus = Campus(b, [tuple(info['loc'].centro)], destaque=info['loc'])
    svg_campus = None
    if campus is not None:
        svg_campus = campus.svg(rt['caminho'] if rt and rt['fora'] else [], rt['passos'] if rt and rt['fora'] else [], r['partida'],
                                ident='ir-campus-svg')
    if rt:
        caixas_dos_passos(rt, desenhos, campus)
    args = {'de': de} if de else {}
    if sem_escadas:
        args['sem_escadas'] = '1'
    entradas = info['pp'].entradas() if info['pp'] is not None else []
    url_ar = url_for('ar.guia', para=destino, aqui=de[3:] if de.startswith('qr:') else None, sem_escadas='1' if sem_escadas else None)
    # "Ver em 3D": o 3D abre o prédio no andar do destino (os outros andares ficam apagados)
    if info.get('s') is not None and info['pp'] is not None:
        url_3d = url_for('vista.vista') + '#sala=%s' % info['s']['chave']
    elif info['loc'] is not None and info['andar'] is not None:
        url_3d = url_for('vista.vista') + '#andar=%s:%d' % (info['loc'].chave, info['andar'])
    else:
        url_3d = url_for('vista.vista') + ('#predio=%s' % info['loc'].chave if info['loc'] is not None else '')
    # rodada 6 (agente Maquete, M4): "Ver na maquete" abre o trajeto de dentro na maquete 3D (da entrada ou do QR escolhido)
    url_maquete, maquete_ir = '', None
    if info['pp'] is not None and info['loc'] is not None and 'maquete.pagina' in current_app.view_functions:
        # entrada do prédio ("entrada:0:e2" no /ir vira "0:e2" na maquete) ou QR; de fora, a maquete sai da entrada principal
        interno = de[8:] if de.startswith('entrada:') else (de if de.startswith('qr:') else None)
        if destino.startswith(('sala:', 'planta:')):
            url_maquete = url_for('maquete.pagina', chave=info['pp'].loc.chave, para=destino, de=interno,
                                  sem_escadas='1' if sem_escadas else None)
            # passos de dentro: a maquete por padrão em aparelho capaz (maquete-ir.js), a planta 2D a um toque
            if rt and any(p['vista'][2] is not None for p in rt['passos']):
                import maquete
                maquete_ir = maquete.no_ir(info['pp'].loc.chave, destino, interno, sem_escadas)
        else:
            url_maquete = url_for('maquete.pagina', chave=info['pp'].loc.chave)
    chegada = None
    if info.get('s') is not None:
        import mapa3d
        chegada = mapa3d.cartao_sala(b, info['s']['chave'])
    dados_js = {'passos': [{'n': p['n'], 'texto': p['texto'], 'detalhe': p['detalhe'], 'metros': p['metros'], 'seta': p['seta'],
                            'desenho': p.get('desenho', ''), 'caixa': p.get('caixa'), 'caixa_em_pe': p.get('caixa_em_pe'),
                            'andar': p['vista'][2], 'predio': p['vista'][1]} for p in rt['passos']] if rt else [],
                'destino': destino, 'tem_rota': bool(rt)}
    return render_template('ir_rota.html', info=info, rt=rt, r=r, de=de, sem_escadas=sem_escadas, desenhos=desenhos, svg_campus=svg_campus,
                           entradas=entradas, url_ar=url_ar, url_3d=url_3d, url_maquete=url_maquete, maquete_ir=maquete_ir,
                           chegada=chegada, dados_js=dados_js, args=args,
                           predios=_opcoes_predios(b), pilha=andares_do_predio(info, rt), simbolos=interior.simbolos_svg(),
                           url_sem_escadas=url_for('ir.rota', destino=destino, **dict({k: v for k, v in args.items() if k != 'sem_escadas'},
                                                                                     **({} if sem_escadas else {'sem_escadas': '1'}))),
                           nome_andar=nome_andar, predio_curto=predio_curto, leitor_qr=_leitor_qr(destino))


def _leitor_qr(destino):
    """Leitor de QR do app (agente Descoberta, /camera/qr), quando existe."""
    if 'camera.leitor' in current_app.view_functions:
        return url_for('camera.leitor', para=destino)
    return ''


def url_ir(tipo, chave, **args):
    """Endereço do /ir para outras páginas ('sala', chave) ou ('local', chave)."""
    return url_for('ir.rota', destino='%s:%s' % (tipo, chave), **args)


@bp.record_once
def _registrar(estado):
    import uso
    estado.app.jinja_env.globals.update(url_ir=url_ir)
    uso.PAGINAS.update({'ir.inicio', 'ir.rota'})
