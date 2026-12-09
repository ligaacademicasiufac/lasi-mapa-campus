"""Maquete 3D do prédio (rodada 6, 08/12/2026, agente Maquete, parte M).

Pedido do usuário: "o objetivo do mapa é ser mais 'maquete' [...] as salas e espaço bem divididos e demarcados e
informados, e seja possível escolher uma sala por exemplo no andar 1 e navegar do térreo até o andar 1 e ficar fácil
de observar a trajetória".

- /api/maquete/<prédio>.json: o prédio montado das plantas publicadas (na demonstração, as sugeridas), em metros do
  quadro da planta do andar mais baixo: contorno de cada andar, salas (polígono, uso, nome, número, área, links),
  paredes já unidas (a parede entre duas salas vizinhas sai uma vez só, com o vão de cada porta), corredores, portas,
  entradas, escadas, rampas e elevadores com o grupo que liga os andares, banheiros e QR codes. A sala restrita sai
  só como forma, sem nome, sem link e sem identificador. Guardado em cache junto do PredioPublico.
- /maquete/<prédio>: a página (three.js vendorizado, módulo ES, em static/js/maquete.js). A lista de salas por andar
  em texto fica ao lado do modelo e é também o caminho sem JavaScript ou sem WebGL (com as plantas em SVG da rodada 5).
"""
import math
import re

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, url_for

import icones
import interior
import interior_grafo as ig

bp = Blueprint('maquete', __name__)

ALTURA_ANDAR_M = 3.2          # distância entre as lajes na maquete
PAREDE_M = 0.15               # espessura das paredes
PAREDE_ALTURA_M = 1.1         # altura das paredes desenhadas (maquete aberta: dá para ver dentro das salas)
LAJE_M = 0.22                 # espessura da laje
CORREDOR_M = 1.9              # largura do corredor (a mesma faixa da planta 2D)
VAO_PORTA_M = 0.9             # vão da porta na parede
POCO_M = 2.2                  # lado do poço da escada ou do elevador sem sala de circulação em volta
TOL_ANGULO = math.radians(0.6)
TOL_RETA_M = 0.05
RE_NUMERO = re.compile(r'(\d+[A-Za-z]?)\s*$')

# ícones Lucide (ISC) que esta tela usa e que podem faltar em icones.py; setdefault não troca os que já existem
for _nome, _svg in {
    'monitor': "<rect width='20' height='14' x='2' y='3' rx='2'/><line x1='8' x2='16' y1='21' y2='21'/><line x1='12' x2='12' y1='17' y2='21'/>",
    'library': "<path d='m16 6 4 14'/><path d='M12 6v14'/><path d='M8 8v12'/><path d='M4 4v16'/>",
    'id-card': "<path d='M16 10h2'/><path d='M16 14h2'/><path d='M6.17 15a3 3 0 0 1 5.66 0'/><circle cx='9' cy='11' r='2'/>"
               "<rect x='2' y='5' width='20' height='14' rx='2'/>",
    'wrench': "<path d='M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3"
              "l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z'/>",
    'coffee': "<path d='M10 2v2'/><path d='M14 2v2'/><path d='M16 8a1 1 0 0 1 1 1v8a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V9a1 1 0 0 1 1-1h14a4 4 0 1 1 0 8h-1'/>"
              "<path d='M6 2v2'/>",
    'package': "<path d='M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z'/>"
               "<path d='M12 22V12'/><polyline points='3.29 7 12 12 20.71 7'/><path d='m7.5 4.27 9 5.15'/>",
    'crosshair': "<circle cx='12' cy='12' r='10'/><line x1='22' x2='18' y1='12' y2='12'/><line x1='6' x2='2' y1='12' y2='12'/>"
                 "<line x1='12' x2='12' y1='6' y2='2'/><line x1='12' x2='12' y1='22' y2='18'/>",
    'square': "<rect width='18' height='18' x='3' y='3' rx='2'/>",
    'arrow-up-from-line': "<path d='m18 9-6-6-6 6'/><path d='M12 3v14'/><path d='M5 21h14'/>",
    # passos da rota (M3)
    'arrow-up': "<path d='m5 12 7-7 7 7'/><path d='M12 19V5'/>",
    'arrow-down': "<path d='M12 5v14'/><path d='m19 12-7 7-7-7'/>",
    'corner-up-right': "<polyline points='15 14 20 9 15 4'/><path d='M4 20v-7a4 4 0 0 1 4-4h12'/>",
    'corner-up-left': "<polyline points='9 14 4 9 9 4'/><path d='M20 20v-7a4 4 0 0 0-4-4H4'/>",
    'flag': "<path d='M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z'/><line x1='4' x2='4' y1='22' y2='15'/>",
    'chevron-left': "<path d='m15 18-6-6 6-6'/>",
    'maximize-2': "<polyline points='15 3 21 3 21 9'/><polyline points='9 21 3 21 3 15'/><line x1='21' x2='14' y1='3' y2='10'/>"
                  "<line x1='3' x2='10' y1='21' y2='14'/>",
    'accessibility': "<circle cx='16' cy='4' r='1'/><path d='m18 19 1-7-6 1'/><path d='m5 8 3-3 5.5 3-2.36 3.5'/>"
                     "<path d='M4.24 14.5a5 5 0 0 0 6.88 6'/><path d='M13.76 17.5a5 5 0 0 0-6.88-6'/>",
}.items():
    icones.SVG.setdefault(_nome, _svg)

# tabela comum de usos (BRIEF_R6_MAQUETE): a fonte é interior.USOS (parte D); aqui só o que falta, para as chaves
# antigas ({chave: rótulo}) continuarem funcionando enquanto a tabela nova não chega
USOS_PADRAO = {
    'aula': ('Sala de aula', 'presentation', True, '#e4e5fb'),
    'informatica': ('Laboratório de informática', 'monitor', True, '#dcebfc'),
    'laboratorio': ('Laboratório', 'flask-conical', True, '#d7f0e3'),
    'auditorio': ('Auditório', 'theater', True, '#eee0fa'),
    'biblioteca': ('Biblioteca e estudo', 'library', True, '#fbe2ee'),
    'administrativo': ('Administração e secretaria', 'briefcase', True, '#fbeccb'),
    'coordenacao': ('Coordenação', 'id-card', True, '#fde1cc'),
    'professores': ('Sala de professores', 'users', True, '#d6f1ec'),
    'apoio': ('Apoio e serviços', 'wrench', True, '#eceef2'),
    'copa': ('Copa e convivência', 'coffee', True, '#e9f2d3'),
    'deposito': ('Depósito', 'package', False, '#ece4da'),
    'banheiro': ('Banheiro', 'bath', False, '#d3ecf7'),
    'circulacao': ('Escada e elevador', 'footprints', False, '#dcdce4'),
}
COR_RESTRITA = '#d9dbe1'
# ícone de cada seta dos passos (ig.instrucoes); a palavra vai sempre junto
ICONES_SETA = {'frente': 'arrow-up', 'direita': 'corner-up-right', 'esquerda': 'corner-up-left', 'volta': 'rotate-ccw',
               'subir': 'arrow-up-from-line', 'descer': 'arrow-down', 'elevador': 'arrow-up-down', 'entrar': 'log-in',
               'sair': 'log-in', 'chegada': 'flag'}
ICONES_PONTOS = {'entrada': 'log-in', 'escada': 'arrow-up-down', 'elevador': 'arrow-up-from-line', 'rampa': 'accessibility',
                 'banheiro': 'bath', 'qr': 'qr-code'}


def tabela_usos():
    """{chave: {'rotulo', 'cor', 'icone', 'destino'}} na ordem da tabela comum (destino: True ou False)."""
    fonte = getattr(interior, 'USOS', {}) or {}
    saida = {}
    for chave in list(USOS_PADRAO) + [k for k in fonte if k not in USOS_PADRAO]:
        rot, ico, dest, cor = USOS_PADRAO.get(chave, (chave.capitalize(), 'square', True, '#eceef2'))
        v = fonte.get(chave)
        if isinstance(v, dict):
            rot, ico, cor = v.get('rotulo') or rot, v.get('icone') or ico, v.get('cor') or cor
            d = v.get('destino', dest)
            dest = d is True or d == 'sim'
        elif isinstance(v, str) and v:
            rot = USOS_PADRAO.get(chave, (v,))[0]
        saida[chave] = {'rotulo': rot, 'cor': cor, 'icone': ico if ico in icones.SVG else 'square', 'destino': bool(dest)}
    return saida


# =============================================================================================== geometria
def _r(v):
    return round(float(v), 2)


def _agrupar(valores, tol):
    """Índices agrupados por proximidade (ligação simples: vizinhos na ordem a até tol ficam no mesmo grupo)."""
    ordem = sorted(range(len(valores)), key=lambda i: valores[i])
    grupos, atual, anterior = [], [], None
    for i in ordem:
        if anterior is not None and valores[i] - anterior > tol:
            grupos.append(atual)
            atual = []
        atual.append(i)
        anterior = valores[i]
    if atual:
        grupos.append(atual)
    return grupos


def _unir(intervalos, folga=0.02):
    saida = []
    for a, b in sorted(intervalos):
        if saida and a <= saida[-1][1] + folga:
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return saida


def _tirar(intervalos, a, b):
    saida = []
    for x, y in intervalos:
        if b <= x or a >= y:
            saida.append([x, y])
            continue
        if a > x:
            saida.append([x, a])
        if b < y:
            saida.append([b, y])
    return saida


def paredes(poligonos, portas=(), vao=VAO_PORTA_M, alcance=ig.PORTA_PAREDE_M, minimo=0.05):
    """Paredes das salas de um andar como segmentos [x0, y0, x1, y1], unidas: lados de salas vizinhas que se encostam
    (no todo ou em parte) viram um traço só, e cada porta abre um vão de `vao` metros na parede mais perto (até
    `alcance` metros). Devolve (segmentos, vãos), cada vão como [x, y, dx, dy] (centro e direção da parede)."""
    lados = []
    for poli in poligonos:
        n = len(poli)
        for i in range(n):
            a, b = poli[i], poli[(i + 1) % n]
            if math.hypot(b[0] - a[0], b[1] - a[1]) < minimo:
                continue
            ang = math.atan2(b[1] - a[1], b[0] - a[0]) % math.pi
            if ang > math.pi - TOL_ANGULO:
                ang -= math.pi
            lados.append((ang, a, b))
    retas = []                                      # [(ux, uy, deslocamento, [[t0, t1], ...])]
    for grupo in _agrupar([l[0] for l in lados], TOL_ANGULO):
        comp = [math.hypot(lados[i][2][0] - lados[i][1][0], lados[i][2][1] - lados[i][1][1]) for i in grupo]
        ang = sum(lados[i][0] * c for i, c in zip(grupo, comp)) / sum(comp)
        ux, uy = math.cos(ang), math.sin(ang)
        desl = [-uy * lados[i][1][0] + ux * lados[i][1][1] for i in grupo]
        for sub in _agrupar(desl, TOL_RETA_M):
            idx = [grupo[k] for k in sub]
            pesos = [comp[k] for k in sub]
            d = sum(desl[k] * p for k, p in zip(sub, pesos)) / sum(pesos)
            ints = []
            for i in idx:
                _, a, b = lados[i]
                t0, t1 = ux * a[0] + uy * a[1], ux * b[0] + uy * b[1]
                ints.append([min(t0, t1), max(t0, t1)])
            retas.append([ux, uy, d, _unir(ints)])
    vaos = []
    for p in portas:
        melhor = None
        for k, (ux, uy, d, ints) in enumerate(retas):
            dist = abs(-uy * p[0] + ux * p[1] - d)
            if dist > alcance:
                continue
            t = ux * p[0] + uy * p[1]
            if any(x - 0.1 <= t <= y + 0.1 for x, y in ints) and (melhor is None or dist < melhor[0]):
                melhor = (dist, k, t)
        if melhor is None:
            continue
        _, k, t = melhor
        ux, uy, d, ints = retas[k]
        retas[k][3] = _tirar(ints, t - vao / 2.0, t + vao / 2.0)
        vaos.append([_r(t * ux - d * uy), _r(t * uy + d * ux), round(ux, 4), round(uy, 4)])
    segs = []
    for ux, uy, d, ints in retas:
        for t0, t1 in ints:
            if t1 - t0 < minimo:
                continue
            segs.append([_r(t0 * ux - d * uy), _r(t0 * uy + d * ux), _r(t1 * ux - d * uy), _r(t1 * uy + d * ux)])
    segs.sort()
    return segs, vaos


def _no_quadro(g_base, g):
    """Função que leva um ponto do quadro da planta g para o quadro g_base (o mesmo quadro: identidade)."""
    if g_base.como_dict() == g.como_dict():
        return lambda p: (float(p[0]), float(p[1]))
    return lambda p: g_base.plano_do_mundo(g.mundo(float(p[0]), float(p[1])))


def _numero(nome):
    m = RE_NUMERO.search(nome or '')
    return m.group(1) if m else ''


def montar(pp):
    """Dicionário da maquete do prédio (sem a turma de agora, que muda com a hora). Precisa de um pedido (url_for)."""
    usos = tabela_usos()
    loc = pp.loc
    base_andar = pp.andares[0]
    g0 = pp.georefs[base_andar]
    ativos = {c for c, a in interior.ancoras(interior.base()).items() if a['local'] == loc.chave}
    tem_ir = 'ir.rota' in current_app.view_functions
    andares = []
    for i, a in enumerate(pp.andares):
        T = _no_quadro(g0, pp.georefs[a])
        elementos = pp.elementos(a)
        rotulos = pp.rotulos[a]
        salas, restritos, polis = [], [], []
        for e in elementos:
            if e['tipo'] != 'sala':
                continue
            poli = [T(p) for p in e['pontos']]
            polis.append(poli)
            r = rotulos.get(e['id'], {})
            if r.get('restrita'):
                restritos.append({'pontos': [[_r(x), _r(y)] for x, y in poli]})
                continue
            uso = r.get('uso') if r.get('uso') in usos else 'aula'
            nome = r.get('rotulo') or usos[uso]['rotulo']
            c = ig.ponto_interior(poli)
            destino = usos[uso]['destino'] and bool(r.get('rotulo'))
            ir_url = ''
            if destino and tem_ir:
                alvo = ('sala:%s' % r['chave']) if r.get('chave') else 'planta:%s:%d:%s' % (loc.chave, a, e['id'])
                ir_url = url_for('ir.rota', destino=alvo)
            salas.append({'id': e['id'], 'nome': nome, 'uso': uso, 'numero': _numero(nome), 'area_m2': round(abs(ig.area(poli)), 1),
                          'pontos': [[_r(x), _r(y)] for x, y in poli], 'centro': [_r(c[0]), _r(c[1])], 'destino': destino,
                          'pagina': r['url'] if r.get('chave') else '', 'ir': ir_url, 'cadastro': r.get('chave') or '',
                          # M3: "Ir até aqui" do cartão mostra o trajeto na própria maquete (da entrada principal)
                          'rota': url_for('maquete.pagina', chave=loc.chave, para='%d:%s' % (a, e['id'])) if destino else '',
                          'planta': url_for('interior.ver', chave=loc.chave, andar=a) + '#planta'})
        portas = [T(e['ponto']) for e in elementos if e['tipo'] == 'porta']
        segs, vaos = paredes(polis, portas)
        corredores = [{'pontos': [[_r(x), _r(y)] for x, y in (T(p) for p in e['pontos'])], 'degrau': bool(e.get('degrau'))}
                      for e in elementos if e['tipo'] == 'corredor']
        pontos = []
        for e in elementos:
            if e['tipo'] not in ig.PONTUAIS or e['tipo'] == 'porta':
                continue
            x, y = T(e['ponto'])
            item = {'id': e['id'], 'tipo': e['tipo'], 'ponto': [_r(x), _r(y)], 'icone': ICONES_PONTOS.get(e['tipo'], 'square')}
            if e['tipo'] in ('entrada', 'banheiro'):
                item['nome'] = e.get('rotulo') or interior.TIPOS[e['tipo']]
                item['acessivel'] = e.get('acessivel')
            if e['tipo'] == 'entrada':
                item['principal'] = bool(e.get('principal'))
            if e['tipo'] in ig.VERTICAIS:
                item['grupo'] = e.get('grupo') or interior.TIPOS[e['tipo']]
                item['nome'] = item['grupo']
                caixa = next((s for s in salas if s['uso'] == 'circulacao' and ig.dentro((x, y), s['pontos'])), None)
                if caixa is not None:
                    xs, ys = [p[0] for p in caixa['pontos']], [p[1] for p in caixa['pontos']]
                    item['caixa'] = [_r(min(xs)), _r(min(ys)), _r(max(xs)), _r(max(ys))]
                else:
                    item['caixa'] = [_r(x - POCO_M / 2), _r(y - POCO_M / 2), _r(x + POCO_M / 2), _r(y + POCO_M / 2)]
            if e['tipo'] == 'qr':
                if e.get('codigo') not in ativos:
                    continue
                item['codigo'] = e['codigo']
                item['nome'] = 'QR %s' % e['codigo']
            pontos.append(item)
        contorno = [[[_r(x), _r(y)] for x, y in (T(p) for p in anel)] for anel in pp.contornos[a]]
        andares.append({'andar': a, 'nome': interior.nome_andar(a), 'nivel': i, 'altura_m': round(i * ALTURA_ANDAR_M, 2),
                        'contorno': contorno, 'salas': salas, 'restritos': restritos, 'paredes': segs, 'vaos': vaos,
                        'corredores': corredores, 'pontos': pontos})
    # escadas, rampas e elevadores: um poço por grupo, do andar mais baixo ao mais alto em que o grupo aparece
    verticais = {}
    for d in andares:
        for p in d['pontos']:
            if p['tipo'] in ig.VERTICAIS:
                v = verticais.setdefault((p['tipo'], p['grupo']), {'tipo': p['tipo'], 'grupo': p['grupo'], 'andares': [],
                                                                    'caixa': p['caixa'], 'ponto': p['ponto']})
                v['andares'].append(d['andar'])
    todos_x = [p[0] for d in andares for anel in d['contorno'] for p in anel] or [0.0, g0.largura]
    todos_y = [p[1] for d in andares for anel in d['contorno'] for p in anel] or [0.0, g0.altura]
    usados = []
    for d in andares:
        for s in d['salas']:
            if s['uso'] not in usados:
                usados.append(s['uso'])
    return {
        'formato': 1,
        'predio': {'chave': loc.chave, 'nome': loc.nome, 'curto': interior.nome_curto(loc), 'sugerida': pp.sugerida,
                   'pagina': url_for('publico.local', chave=loc.chave), 'interior': url_for('interior.ver', chave=loc.chave),
                   'giro_norte': round(g0.giro_norte, 1)},
        'medidas': {'altura_andar_m': ALTURA_ANDAR_M, 'parede_m': PAREDE_M, 'parede_altura_m': PAREDE_ALTURA_M, 'laje_m': LAJE_M,
                    'corredor_m': CORREDOR_M, 'vao_porta_m': VAO_PORTA_M,
                    'caixa': [_r(min(todos_x)), _r(min(todos_y)), _r(max(todos_x)), _r(max(todos_y))]},
        'usos': {k: v for k, v in usos.items() if k in usados},
        'ordem_usos': [k for k in usos if k in usados],
        'andares': andares,
        'verticais': sorted(verticais.values(), key=lambda v: (v['tipo'], v['grupo'])),
        'fonte': 'Planta sugerida pelo app (demonstração), a conferir no levantamento' if pp.sugerida else 'Plantas publicadas pela equipe',
    }


def maquete_do_predio(pp):
    """A maquete do PredioPublico, guardada nele (o cache do predio_com_planta troca o objeto quando a planta, o nome
    ou a visibilidade de uma sala muda) e pela assinatura dos QR codes ativos."""
    guardadas = pp.__dict__.setdefault('_maquetes', {})
    chave = interior.assinatura_qr()
    if chave not in guardadas:
        guardadas.clear()
        guardadas[chave] = montar(pp)
    return guardadas[chave]


def turmas_agora(b, maquete):
    """{id da sala: {'ate', 'cursos'}} das salas ligadas ao cadastro com turma agora (dados do NURCA)."""
    try:
        import ocupacao
    except ImportError:                                  # pragma: no cover
        return {}
    saida = {}
    for d in maquete['andares']:
        for s in d['salas']:
            if not s['cadastro']:
                continue
            try:
                ag = ocupacao.agora_da_sala(s['cadastro'], b)
            except Exception:                            # pragma: no cover - dado do NURCA ausente não derruba a página
                ag = None
            if ag and ag.get('situacao') == 'em_uso':
                saida['%d:%s' % (d['andar'], s['id'])] = {'ate': ag.get('ate') or '', 'cursos': list(ag.get('cursos') or [])[:3]}
    return saida


# =============================================================================================== rota na maquete (M3)
RE_LOCAL = re.compile(r'^-?\d+:[\w.-]+$')


def _alvo(valor):
    """Destino como o rota_interna aceita: 'planta:<prédio>:<andar>:<id>' (formato do /ir) vira '<andar>:<id>'."""
    v = (valor or '')[:120]
    partes = v.split(':')
    if v.startswith('planta:') and len(partes) == 4:
        return '%s:%s' % (partes[2], partes[3])
    return v


def rota(b, pp, para, de='', sem_escadas=False):
    """Rota de `de` (entrada '0:e1', QR 'qr:<código>' ou, de fora, um prédio ou parada; sem nada, a entrada principal)
    até `para`, pronta para a maquete: pontos [x, y, andar, aresta] no quadro da maquete (aresta 'escada', 'elevador'
    ou 'rampa' no ponto que chega a outro andar), passos de ig.instrucoes com o trecho [primeiro, último ponto] de cada
    um (os trechos se encostam: o tubo não tem buracos) e a sala de destino. Com erro: {'erro', 'para', 'de'}."""
    para = _alvo(para)
    entradas = pp.entradas()
    de = (de or '')[:120] or (entradas[0]['valor'] if entradas else '')
    base = {'para': para, 'de': de, 'sem_escadas': bool(sem_escadas)}
    if RE_LOCAL.match(de) or de.startswith('qr:'):
        r = interior.rota_interna(pp, de, para, sem_escadas)
        partida = next((e['nome'] for e in entradas if e['valor'] == de), 'QR code' if de.startswith('qr:') else '')
    else:
        fora = interior.rota_de_fora(b, pp, de, para, sem_escadas)
        if fora.get('erro'):
            return dict(base, erro=fora['erro'])
        r, partida = fora['interno'], fora['entrada']['nome']
    if r.get('erro'):
        return dict(base, erro=r['erro'])
    g0 = pp.georefs[pp.andares[0]]
    quadros = {a: _no_quadro(g0, pp.georefs[a]) for a in pp.andares}
    cam = r['caminho']
    pontos = []
    for n in cam:
        x, y = quadros[n['andar']](n['xy'])
        pontos.append([_r(x), _r(y), n['andar'], n.get('aresta') if n.get('aresta') in ig.VERTICAIS else ''])
    passos, ultimo = [], 0
    for k, p in enumerate(r['passos']):
        fim = len(cam) - 1 if p['seta'] == 'chegada' else max(p['fim'], ultimo)
        passos.append({'texto': p['texto'], 'detalhe': p.get('detalhe') or '', 'metros': p.get('metros') or 0, 'seta': p['seta'],
                       'andar': p.get('andar'), 'trecho': [ultimo, fim]})
        ultimo = fim
    fim = cam[-1]
    return dict(base, partida=partida or 'Entrada', nome=r['nome'], metros=r['metros'], pontos=pontos, passos=passos,
                alvo={'andar': fim['andar'], 'id': fim['elem']} if fim['tipo'] == 'sala' else None,
                andares=r['andares'], meios=sorted({p[3] for p in pontos if p[3]}))


def _pedido_de_rota():
    """(para, de, sem_escadas) da URL; para vazio: sem rota."""
    return ((request.args.get('para') or '')[:120], (request.args.get('de') or '')[:120],
            request.args.get('sem_escadas') in ('1', 'sim', 'true'))


def _predio_ou_404(chave, endpoint, **extra):
    b = interior.base()
    loc = interior.predio_publico(b, chave)
    if loc is None:
        abort(404)
    if loc.chave != chave:
        return b, loc, None, redirect(url_for(endpoint, chave=loc.chave, **extra), code=301)
    return b, loc, interior.predio_com_planta(b, loc.chave), None


# =============================================================================================== entradas (M4)
@bp.app_template_global('maquete_do_local')
def maquete_do_local(chave):
    """Endereço da maquete do prédio, ou '' sem planta publicada (página do prédio e /interior)."""
    b = interior.base()
    loc = b.local(chave) if chave else None
    pp = interior.predio_com_planta(b, loc.chave) if loc is not None else None
    return url_for('maquete.pagina', chave=pp.loc.chave) if pp else ''


@bp.app_template_global('maquete_da_sala')
def maquete_da_sala(chave_sala):
    """Trajeto até a sala na maquete (da entrada principal), ou '' se a sala não está numa planta publicada."""
    import cadastro
    b = interior.base()
    s = cadastro.sala(b, chave_sala) if chave_sala else None
    if s is None or not s['publica'] or s['local'] is None:
        return ''
    pp = interior.predio_com_planta(b, s['local'].chave)
    no = pp.no_da_sala(chave_sala) if pp else None
    if not no:
        return ''
    n = pp.grafo.nos[no]
    return url_for('maquete.pagina', chave=pp.loc.chave, para='%d:%s' % (n['andar'], n['elem']))


def no_ir(chave, para, de=None, sem_escadas=False):
    """Maquete embutida nos passos de dentro do /ir (templates/maquete_embutida.html): endereço da API com o trajeto
    e os ícones dos rótulos. O maquete-ir.js só a liga em aparelho capaz; senão ficam as plantas 2D."""
    usos = tabela_usos()
    icones_usados = sorted({u['icone'] for u in usos.values()} | set(ICONES_PONTOS.values()))
    args = {k: v for k, v in (('para', para), ('de', de), ('sem_escadas', '1' if sem_escadas else '')) if v}
    return {'api': url_for('maquete.api', chave=chave, **args),
            'sprite': [(n, icones.SVG[n]) for n in icones_usados if n in icones.SVG]}


# =============================================================================================== rotas
@bp.get('/api/maquete/<chave>.json')
def api(chave):
    b, loc, pp, desvio = _predio_ou_404(chave, 'maquete.api')
    if desvio is not None:
        return desvio
    if pp is None:
        resp = jsonify({'erro': 'Este prédio ainda não tem planta publicada.', 'predio': loc.chave})
        resp.status_code = 404
        return resp
    dados = dict(maquete_do_predio(pp))
    dados['agora'] = turmas_agora(b, dados)
    para, de, sem_escadas = _pedido_de_rota()
    if para:
        dados['rota'] = rota(b, pp, para, de, sem_escadas)
    resp = jsonify(dados)
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.get('/maquete/<chave>')
def pagina(chave):
    b, loc, pp, desvio = _predio_ou_404(chave, 'maquete.pagina', **request.args)
    if desvio is not None:
        return desvio
    nome_curto = interior.nome_curto(loc)
    if pp is None:
        return render_template('maquete.html', loc=loc, pp=None, nome_curto=nome_curto), 404
    m = maquete_do_predio(pp)
    usos = tabela_usos()
    agora = turmas_agora(b, m)
    # cartão sem JavaScript: ?sala=<andar>:<id>
    escolhida = None
    valor = (request.args.get('sala') or '')[:60]
    andar_txt, _, eid = valor.partition(':')
    for d in m['andares']:
        if str(d['andar']) == andar_txt:
            s = next((x for x in d['salas'] if x['id'] == eid), None)
            if s is not None:
                escolhida = {'sala': s, 'andar': d, 'agora': agora.get(valor)}
    andar_ativo = request.args.get('andar', type=int)
    if andar_ativo not in pp.andares:
        andar_ativo = None
    plantas = []
    for a in pp.andares:
        dados_a, g_a = pp.plantas[a]['dados'], pp.georefs[a]
        destaque = escolhida['sala']['id'] if escolhida and escolhida['andar']['andar'] == a else None
        plantas.append((a, interior.desenhar(dados_a, g_a, pp.contornos[a], pp.rotulos[a], a, pp.loc.nome, destaque=destaque,
                                             sufixo='-mq')))
    icones_usados = sorted({u['icone'] for u in usos.values()} | set(ICONES_PONTOS.values()))
    # rota na maquete (M3): ?para=<destino>&de=<origem>&sem_escadas=1; a lista de passos sai aqui (também sem JavaScript)
    para, de, sem_escadas = _pedido_de_rota()
    r = rota(b, pp, para, de, sem_escadas) if para else None
    if r and not r.get('erro'):
        for p in r['passos']:
            p['icone'] = ICONES_SETA.get(p['seta'], 'arrow-up')
        alvo_sala = next((s for d in m['andares'] if r['alvo'] and d['andar'] == r['alvo']['andar']
                          for s in d['salas'] if s['id'] == r['alvo']['id']), None)
        r['ir'] = alvo_sala['ir'] if alvo_sala else ''
    args_rota = {k: v for k, v in (('para', para), ('de', de), ('sem_escadas', '1' if sem_escadas else '')) if v}
    return render_template('maquete.html', loc=loc, pp=pp, m=m, usos=usos, nome_curto=nome_curto, escolhida=escolhida,
                           andar_ativo=andar_ativo, plantas=plantas, simbolos=interior.simbolos_svg(), agora=agora,
                           sprite=[(n, icones.SVG[n]) for n in icones_usados if n in icones.SVG],
                           api=url_for('maquete.api', chave=loc.chave, **args_rota), rota=r, entradas=pp.entradas(),
                           sem_escadas=sem_escadas, args_rota=args_rota,
                           com_escadas_url=url_for('maquete.pagina', chave=loc.chave, **dict(args_rota, sem_escadas=None)),
                           sem_escadas_url=url_for('maquete.pagina', chave=loc.chave, **dict(args_rota, sem_escadas='1')))
