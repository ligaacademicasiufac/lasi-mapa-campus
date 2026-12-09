"""Geometria, grafo e rotas dentro dos prédios (pacote B, Guia). Sem banco e sem Flask: funções puras, testáveis.

Quadro da planta: metros, x para a direita e y para baixo (como no SVG), girado para alinhar com o lado principal do
contorno do prédio no OpenStreetMap. A georreferência (origem em longitude e latitude e o ângulo do eixo x, medido a
partir do leste no sentido anti-horário) liga a planta ao mapa: dá a posição de cada porta no mundo, o rumo de cada
corredor e o norte desenhado na planta.

Grafo de um prédio (todos os andares publicados):
- corredores (linhas) viram arestas; cruzamentos e pontas encostadas em outro corredor viram nós;
- portas, entradas, escadas, rampas, elevadores, banheiros e âncoras de QR ligam no corredor mais perto
  (ou na sala onde estão); portas também ligam as salas cujas paredes tocam;
- escadas, rampas e elevadores com o mesmo nome em andares diferentes ligam os andares;
- "sem escadas" não usa escada nem corredor marcado com degrau, e não sai por entrada marcada com degrau.

A árvore até o destino (usada pelo AR) junta o grafo externo das rotas a pé (rotas.Grafo) com os prédios que têm
planta publicada, ligados pelas entradas. Ela sai do servidor sem nenhuma posição da pessoa: o celular escolhe
sozinho o ponto de partida (GPS ou QR lido) e segue os ponteiros "próximo" até o destino.
"""
import heapq
import math
from collections import defaultdict

import geo

ALTURA_ANDAR_M = 3.0
ESCADA_M_POR_ANDAR = 8.0          # comprimento andado numa escada por andar (estimativa)
RAMPA_M_POR_ANDAR = 36.0          # rampa de 8,33% (NBR 9050) para 3 m de desnível
ELEVADOR_M_POR_ANDAR = 3.0
ELEVADOR_ESPERA_M = 20.0          # custo extra da espera, em metros equivalentes
FATOR_SALA = 3.0                  # atravessar uma sala custa 3 vezes o corredor
JUNTAR_M = 0.08                   # nós a menos que isso viram um só
PONTA_T_M = 0.6                   # ponta de corredor a até 0,6 m de outro corredor: junção em T
PORTA_PAREDE_M = 0.75             # porta a até 0,75 m da parede de uma sala liga essa sala
LIGACAO_PORTA_M = 3.0             # porta liga no corredor a até 3 m
LIGACAO_PONTO_M = 6.0             # entrada, escada, banheiro, QR: corredor a até 6 m
AFASTAMENTO_ENTRADA_M = 1.5       # ponto externo da entrada, para fora do contorno
CURVA_GRAUS = 30.0                # mudança de direção que vira um passo novo
TRECHO_MINIMO_M = 1.0             # arestas menores não definem direção

PONTUAIS = ('porta', 'entrada', 'escada', 'rampa', 'elevador', 'banheiro', 'qr')
VERTICAIS = ('escada', 'elevador', 'rampa')
TIPOS_ARESTA = ('externo', 'aberto', 'corredor', 'acesso', 'sala', 'escada', 'elevador', 'rampa', 'entrada')
INF = math.inf


# =============================================================================================== geometria plana
def distancia(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def projetar(p, a, b):
    """Ponto do segmento a-b mais perto de p: (distância, t de 0 a 1, ponto)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    c2 = dx * dx + dy * dy
    t = 0.0 if c2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / c2))
    q = (a[0] + t * dx, a[1] + t * dy)
    return distancia(p, q), t, q


def interseccao(a, b, c, d):
    """Cruzamento dos segmentos a-b e c-d: (t, u) com 0 <= t, u <= 1, ou None (paralelos ou separados)."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    qp = (c[0] - a[0], c[1] - a[1])
    t = (qp[0] * s[1] - qp[1] * s[0]) / den
    u = (qp[0] * r[1] - qp[1] * r[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return min(1.0, max(0.0, t)), min(1.0, max(0.0, u))
    return None


def area(poli):
    n = len(poli)
    return abs(sum(poli[i][0] * poli[(i + 1) % n][1] - poli[(i + 1) % n][0] * poli[i][1] for i in range(n))) / 2.0


def centroide(poli):
    n = len(poli)
    a = cx = cy = 0.0
    for i in range(n):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % n]
        f = x1 * y2 - x2 * y1
        a += f
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    if abs(a) < 1e-9:
        return (sum(p[0] for p in poli) / n, sum(p[1] for p in poli) / n)
    return (cx / (3 * a), cy / (3 * a))


def dentro(p, poli):
    x, y = p
    res = False
    n = len(poli)
    for i in range(n):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            res = not res
    return res


def distancia_ao_contorno(p, poli):
    n = len(poli)
    return min(projetar(p, poli[i], poli[(i + 1) % n])[0] for i in range(n))


def ponto_interior(poli):
    """Centroide, se cair dentro; senão, o meio da maior faixa horizontal que passa pelo centro da caixa."""
    c = centroide(poli)
    if dentro(c, poli):
        return c
    ys = sorted(p[1] for p in poli)
    y = (ys[0] + ys[-1]) / 2.0
    xs = []
    n = len(poli)
    for i in range(n):
        (x1, y1), (x2, y2) = poli[i], poli[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    melhor = None
    for k in range(0, len(xs) - 1, 2):
        if melhor is None or xs[k + 1] - xs[k] > melhor[1] - melhor[0]:
            melhor = (xs[k], xs[k + 1])
    return ((melhor[0] + melhor[1]) / 2.0, y) if melhor else c


def angulo_relativo(rumo_novo, rumo_antigo):
    """Diferença entre dois rumos em graus, de -180 (exclusive) a 180. Positivo = para a direita."""
    d = (rumo_novo - rumo_antigo) % 360.0
    return d - 360.0 if d > 180.0 else d


def rumo_xy(a, b):
    """Rumo de a para b em graus (0 = norte, 90 = leste), com a e b em metros (leste, norte)."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360.0


def rumo_bussola(alpha, beta, gamma):
    """Rumo para onde aponta a câmera traseira (eixo -z do aparelho), pelos ângulos do DeviceOrientation absoluto.
    Mesma conta do exemplo "compass heading" da especificação W3C (DeviceOrientation Event, apêndice A)."""
    a, b, g = math.radians(alpha), math.radians(beta), math.radians(gamma)
    ra = -math.cos(a) * math.sin(g) - math.sin(a) * math.sin(b) * math.cos(g)
    rb = -math.sin(a) * math.sin(g) + math.cos(a) * math.sin(b) * math.cos(g)
    return math.degrees(math.atan2(ra, rb)) % 360.0


# =============================================================================================== georreferência
def angulo_principal(aneis_lonlat):
    """Ângulo (graus, de -45 a 45) do lado dominante do contorno, pela média dos lados ponderada pelo comprimento
    (truque do ângulo quádruplo: lados a 90 graus contam juntos). Abaixo de 1 grau vira 0."""
    s = c = 0.0
    for anel in aneis_lonlat:
        pts = [geo.xy(p) for p in anel]
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            comp = math.hypot(dx, dy)
            if comp < 0.5:
                continue
            ang = math.atan2(dy, dx)
            s += comp * math.sin(4 * ang)
            c += comp * math.cos(4 * ang)
    if abs(s) < 1e-9 and abs(c) < 1e-9:
        return 0.0
    teta = math.degrees(math.atan2(s, c)) / 4.0
    return 0.0 if abs(teta) < 1.0 else round(teta, 1)


class Georef:
    """Liga o quadro da planta (metros, y para baixo) ao mundo (metros da projeção local de geo.py e lon/lat)."""

    def __init__(self, origem, angulo, largura=0.0, altura=0.0):
        self.origem = (float(origem[0]), float(origem[1]))
        self.angulo = float(angulo)
        self.largura = float(largura)
        self.altura = float(altura)
        t = math.radians(self.angulo)
        self.ux = (math.cos(t), math.sin(t))        # eixo x da planta no mundo (leste, norte)
        self.uy = (math.sin(t), -math.cos(t))       # eixo y da planta (para baixo) no mundo
        self.o = geo.xy(self.origem)

    @classmethod
    def de_dict(cls, d):
        return cls(d['origem'], d.get('angulo', 0.0), d.get('largura', 0.0), d.get('altura', 0.0))

    @classmethod
    def do_contorno(cls, aneis_lonlat, margem=3.0):
        """Georreferência nova a partir do contorno do OSM: quadro alinhado ao prédio, com margem em volta."""
        teta = angulo_principal(aneis_lonlat)
        base = cls((geo.LON0, geo.LAT0), teta)
        base.o = (0.0, 0.0)
        pts = [geo.xy(p) for anel in aneis_lonlat for p in anel]
        if not pts:
            raise ValueError('contorno vazio')
        xs = [p[0] * base.ux[0] + p[1] * base.ux[1] for p in pts]
        ys = [p[0] * base.uy[0] + p[1] * base.uy[1] for p in pts]
        x0, y0 = min(xs) - margem, min(ys) - margem
        mundo = (x0 * base.ux[0] + y0 * base.uy[0], x0 * base.ux[1] + y0 * base.uy[1])
        lon, lat = geo.lonlat(mundo)
        return cls((round(lon, 7), round(lat, 7)), teta, round(max(xs) - x0 + margem, 2), round(max(ys) - y0 + margem, 2))

    def como_dict(self):
        return {'origem': [self.origem[0], self.origem[1]], 'angulo': self.angulo, 'largura': self.largura, 'altura': self.altura}

    def mundo(self, x, y):
        return (self.o[0] + x * self.ux[0] + y * self.uy[0], self.o[1] + x * self.ux[1] + y * self.uy[1])

    def lonlat(self, x, y):
        return geo.lonlat(self.mundo(x, y))

    def plano_do_mundo(self, w):
        d = (w[0] - self.o[0], w[1] - self.o[1])
        return (d[0] * self.ux[0] + d[1] * self.ux[1], d[0] * self.uy[0] + d[1] * self.uy[1])

    def plano(self, lonlat):
        return self.plano_do_mundo(geo.xy(lonlat))

    def rumo(self, dx, dy):
        """Rumo no mundo (graus, 0 = norte) de uma direção (dx, dy) da planta."""
        leste = dx * self.ux[0] + dy * self.uy[0]
        norte = dx * self.ux[1] + dy * self.uy[1]
        return math.degrees(math.atan2(leste, norte)) % 360.0

    def direcao(self, rumo):
        """Vetor unitário na planta para um rumo do mundo (inverso de rumo())."""
        r = math.radians(rumo)
        leste, norte = math.sin(r), math.cos(r)
        return (leste * self.ux[0] + norte * self.ux[1], leste * self.uy[0] + norte * self.uy[1])

    @property
    def giro_norte(self):
        """Giro (graus, horário na tela) da seta que aponta o norte desenhada na planta."""
        return self.angulo % 360.0


def contorno_no_plano(aneis_poligonos, georef):
    """Anéis do contorno do OSM ([[externo, buracos...], ...] em lon/lat) no quadro da planta."""
    saida = []
    for poli in aneis_poligonos:
        for anel in poli:
            saida.append([georef.plano(tuple(p)) for p in anel])
    return saida


# =============================================================================================== grafo do prédio
class GrafoPredio:
    """Grafo dos andares de um prédio. plantas: {andar: (Georef, [elementos])}. bloqueados: ids de salas que não
    entram no público (espaços restritos): não são destino nem passagem."""

    def __init__(self, chave, plantas, bloqueados=()):
        self.chave = chave
        self.georefs = {}
        self.nos = {}                         # id -> dict(x, y, andar, tipo, elem, rotulo, ...)
        self.adj = defaultdict(list)          # id -> [(vizinho, comprimento, tipo_aresta, degrau)]
        self.elementos = {}                   # (andar, id do elemento) -> elemento
        self.no_do_elemento = {}              # (andar, id do elemento) -> id do nó
        self.bloqueados = set(bloqueados)
        self._grade = {}
        self.avisos = []
        for andar, (georef, elementos) in sorted(plantas.items()):
            self.georefs[andar] = georef
            self._montar_andar(andar, elementos)
        self._ligar_andares()

    # ------------------------------------------------------------------ nós e arestas
    def _no(self, andar, x, y, tipo='v', elem=None, rotulo=''):
        """Nó em (x, y) no andar; reaproveita um nó a menos de JUNTAR_M (só para nós de corredor)."""
        if tipo == 'v':
            cx, cy = int(math.floor(x / 0.1)), int(math.floor(y / 0.1))
            for i in (cx - 1, cx, cx + 1):
                for j in (cy - 1, cy, cy + 1):
                    for nid in self._grade.get((andar, i, j), ()):
                        n = self.nos[nid]
                        if math.hypot(n['x'] - x, n['y'] - y) <= JUNTAR_M:
                            return nid
        nid = '%d:%s' % (andar, elem if elem else 'v%d' % len(self.nos))
        if nid in self.nos:
            nid = '%d:%s~%d' % (andar, elem or 'v', len(self.nos))
        self.nos[nid] = {'id': nid, 'x': x, 'y': y, 'andar': andar, 'tipo': tipo, 'elem': elem, 'rotulo': rotulo}
        if tipo == 'v':
            self._grade.setdefault((andar, int(math.floor(x / 0.1)), int(math.floor(y / 0.1))), []).append(nid)
        return nid

    def _aresta(self, a, b, tipo, comprimento=None, degrau=False):
        if a == b:
            return
        if comprimento is None:
            na, nb = self.nos[a], self.nos[b]
            comprimento = math.hypot(nb['x'] - na['x'], nb['y'] - na['y'])
        self.adj[a].append((b, comprimento, tipo, degrau))
        self.adj[b].append((a, comprimento, tipo, degrau))

    def _tirar_aresta(self, a, b):
        self.adj[a] = [e for e in self.adj[a] if e[0] != b]
        self.adj[b] = [e for e in self.adj[b] if e[0] != a]

    # ------------------------------------------------------------------ montagem de um andar
    def _montar_andar(self, andar, elementos):
        corredores = [e for e in elementos if e.get('tipo') == 'corredor' and len(e.get('pontos') or []) >= 2]
        salas = [e for e in elementos if e.get('tipo') == 'sala' and len(e.get('pontos') or []) >= 3]
        pontos = [e for e in elementos if e.get('tipo') in PONTUAIS and e.get('ponto')]
        for e in elementos:
            self.elementos[(andar, e.get('id'))] = e
        # 1) segmentos dos corredores, com os pontos de corte (cruzamentos e junções em T)
        segs = []
        for c in corredores:
            pts = [tuple(p) for p in c['pontos']]
            for a, b in zip(pts, pts[1:]):
                if distancia(a, b) > 0.01:
                    segs.append({'a': a, 'b': b, 'cortes': {0.0, 1.0}, 'degrau': bool(c.get('degrau')), 'corredor': c.get('id')})
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                s, r = segs[i], segs[j]
                if min(distancia(p, q) for p in (s['a'], s['b']) for q in (r['a'], r['b'])) < 0.05:
                    continue
                cruz = interseccao(s['a'], s['b'], r['a'], r['b'])
                if cruz:
                    s['cortes'].add(round(cruz[0], 6))
                    r['cortes'].add(round(cruz[1], 6))
        ligacoes_t = []
        pontas = []
        for c in corredores:
            pontas += [tuple(c['pontos'][0]), tuple(c['pontos'][-1])]
        for p in pontas:
            for s in segs:
                if distancia(p, s['a']) < 0.05 or distancia(p, s['b']) < 0.05:
                    continue
                d, t, q = projetar(p, s['a'], s['b'])
                if d <= PONTA_T_M and 0.0 < t < 1.0:
                    s['cortes'].add(round(t, 6))
                    ligacoes_t.append((p, q))
        for s in segs:
            ts = sorted(s['cortes'])
            ant = None
            for t in ts:
                x = s['a'][0] + (s['b'][0] - s['a'][0]) * t
                y = s['a'][1] + (s['b'][1] - s['a'][1]) * t
                nid = self._no(andar, x, y)
                if ant is not None and ant != nid:
                    self._aresta(ant, nid, 'corredor', degrau=s['degrau'])
                ant = nid
        for p, q in ligacoes_t:
            a, b = self._no(andar, p[0], p[1]), self._no(andar, q[0], q[1])
            if a != b:
                self._aresta(a, b, 'corredor')
        # 2) salas: um nó no meio de cada sala (destino e, com custo maior, passagem)
        poligonos = {}
        for s in salas:
            poli = [tuple(p) for p in s['pontos']]
            poligonos[s['id']] = poli
            c = ponto_interior(poli)
            nid = self._no(andar, c[0], c[1], tipo='sala', elem=s['id'], rotulo=s.get('rotulo', ''))
            self.no_do_elemento[(andar, s['id'])] = nid
        # 3) pontos: portas, entradas, escadas, rampas, elevadores, banheiros e âncoras
        for e in pontos:
            p = tuple(e['ponto'])
            nid = self._no(andar, p[0], p[1], tipo=e['tipo'], elem=e['id'], rotulo=e.get('rotulo') or e.get('grupo') or '')
            self.no_do_elemento[(andar, e['id'])] = nid
            ligado = False
            if e['tipo'] in ('porta', 'entrada'):
                for sid, poli in poligonos.items():
                    if distancia_ao_contorno(p, poli) <= PORTA_PAREDE_M:
                        self._aresta(nid, self.no_do_elemento[(andar, sid)], 'sala')
                        ligado = True
                alcance = LIGACAO_PORTA_M if e['tipo'] == 'porta' else LIGACAO_PONTO_M
                ligado = self._ligar_no_corredor(andar, nid, p, alcance) or ligado
            else:
                sala_dentro = next((sid for sid, poli in poligonos.items() if dentro(p, poli)), None)
                if sala_dentro is not None:
                    self._aresta(nid, self.no_do_elemento[(andar, sala_dentro)], 'sala')
                    ligado = True
                else:
                    ligado = self._ligar_no_corredor(andar, nid, p, LIGACAO_PONTO_M)
            if not ligado:
                self.avisos.append((andar, e['id'], 'solto'))
        # portas e outros pontos sem corredor: ligam na porta mais perto (até 3 m)
        for e in pontos:
            nid = self.no_do_elemento[(andar, e['id'])]
            if self.adj.get(nid):
                continue
            portas = [x for x in pontos if x['tipo'] == 'porta' and x is not e and self.adj.get(self.no_do_elemento[(andar, x['id'])])]
            perto = min(portas, key=lambda x: distancia(tuple(x['ponto']), tuple(e['ponto'])), default=None)
            if perto is not None and distancia(tuple(perto['ponto']), tuple(e['ponto'])) <= LIGACAO_PORTA_M:
                self._aresta(nid, self.no_do_elemento[(andar, perto['id'])], 'acesso')

    def _ligar_no_corredor(self, andar, nid, p, alcance):
        """Liga o nó ao trecho de corredor mais perto (corta o trecho no ponto projetado)."""
        melhor = None
        vistos = set()
        for a, viz in list(self.adj.items()):
            na = self.nos[a]
            if na['andar'] != andar or na['tipo'] != 'v':
                continue
            for b, _, tipo, degrau in viz:
                if tipo != 'corredor' or (b, a) in vistos:
                    continue
                vistos.add((a, b))
                nb = self.nos[b]
                d, t, q = projetar(p, (na['x'], na['y']), (nb['x'], nb['y']))
                if d <= alcance and (melhor is None or d < melhor[0]):
                    melhor = (d, t, q, a, b, degrau)
        if melhor is None:
            return False
        d, t, q, a, b, degrau = melhor
        comp = distancia((self.nos[a]['x'], self.nos[a]['y']), (self.nos[b]['x'], self.nos[b]['y']))
        if t * comp < JUNTAR_M:
            alvo = a
        elif (1 - t) * comp < JUNTAR_M:
            alvo = b
        else:
            alvo = self._no(andar, q[0], q[1])
            if alvo not in (a, b):
                self._tirar_aresta(a, b)
                self._aresta(a, alvo, 'corredor', degrau=degrau)
                self._aresta(alvo, b, 'corredor', degrau=degrau)
        self._aresta(nid, alvo, 'acesso', comprimento=d)
        return True

    def _ligar_andares(self):
        grupos = defaultdict(dict)
        for (andar, eid), e in self.elementos.items():
            if e.get('tipo') in VERTICAIS:
                nome = ' '.join(str(e.get('grupo') or '').lower().split()) or e['tipo']
                grupos[(e['tipo'], nome)][andar] = self.no_do_elemento[(andar, eid)]
        for (tipo, _), por_andar in grupos.items():
            andares = sorted(por_andar)
            for a1, a2 in zip(andares, andares[1:]):
                n = a2 - a1
                comp = {'escada': ESCADA_M_POR_ANDAR, 'rampa': RAMPA_M_POR_ANDAR, 'elevador': ELEVADOR_M_POR_ANDAR}[tipo] * n
                self._aresta(por_andar[a1], por_andar[a2], tipo, comprimento=comp)
            if len(andares) == 1 and len(self.georefs) > 1:
                no = por_andar[andares[0]]
                self.avisos.append((andares[0], self.nos[no]['elem'], 'vertical_sem_par'))

    # ------------------------------------------------------------------ consulta
    def custo(self, tipo, comprimento, degrau, sem_escadas, destino=None):
        if sem_escadas and (tipo == 'escada' or degrau):
            return INF
        if tipo == 'sala':
            return comprimento * FATOR_SALA
        if tipo == 'elevador':
            return comprimento + ELEVADOR_ESPERA_M
        return comprimento

    def passavel(self, nid, destinos=()):
        n = self.nos[nid]
        if n['tipo'] == 'sala' and n['elem'] in self.bloqueados and nid not in destinos:
            return False
        return True

    def vizinhos(self, nid, sem_escadas, destinos=()):
        for viz, comp, tipo, degrau in self.adj.get(nid, ()):
            if not self.passavel(viz, destinos):
                continue
            c = self.custo(tipo, comp, degrau, sem_escadas)
            if c < INF:
                yield viz, comp, c, tipo

    def rota(self, origem, destinos, sem_escadas=False):
        """Caminho mais curto (Dijkstra) da origem até o destino mais perto. Devolve (lista de nós, metros) ou None."""
        destinos = set(destinos)
        if origem not in self.nos or not destinos:
            return None
        dist = {origem: 0.0}
        comp = {origem: 0.0}
        ant = {}
        fila = [(0.0, 0, origem)]
        k = 1
        while fila:
            c, _, no = heapq.heappop(fila)
            if c > dist.get(no, INF):
                continue
            if no in destinos:
                caminho = [no]
                while caminho[-1] != origem:
                    caminho.append(ant[caminho[-1]])
                caminho.reverse()
                return caminho, comp[no]
            for viz, metros, custo, _ in self.vizinhos(no, sem_escadas, destinos):
                nc = c + custo
                if nc < dist.get(viz, INF):
                    dist[viz] = nc
                    comp[viz] = comp[no] + metros
                    ant[viz] = no
                    heapq.heappush(fila, (nc, k, viz))
                    k += 1
        return None

    def tipo_aresta(self, a, b):
        return next((t for v, _, t, _ in self.adj.get(a, ()) if v == b), 'corredor')

    def alcancaveis(self, origens, sem_escadas=False):
        vistos = set(origens)
        pilha = list(origens)
        while pilha:
            no = pilha.pop()
            for viz, _, _, _ in self.vizinhos(no, sem_escadas):
                if viz not in vistos:
                    vistos.add(viz)
                    pilha.append(viz)
        return vistos

    def entradas(self):
        return [nid for nid, n in self.nos.items() if n['tipo'] == 'entrada']

    def mundo(self, nid):
        n = self.nos[nid]
        return self.georefs[n['andar']].mundo(n['x'], n['y'])

    def lonlat(self, nid):
        n = self.nos[nid]
        return self.georefs[n['andar']].lonlat(n['x'], n['y'])

    def ponto_externo(self, nid, contorno_plano):
        """Ponto 1,5 m para fora do contorno, em frente à entrada (no quadro da planta)."""
        n = self.nos[nid]
        p = (n['x'], n['y'])
        melhor = None
        for anel in contorno_plano:
            for a, b in zip(anel, anel[1:] + anel[:1]):
                d, _, q = projetar(p, a, b)
                if melhor is None or d < melhor[0]:
                    melhor = (d, a, b, q)
        if melhor is None:
            return p
        _, a, b, q = melhor
        dx, dy = b[0] - a[0], b[1] - a[1]
        comp = math.hypot(dx, dy) or 1.0
        normal = (dy / comp, -dx / comp)
        teste = (q[0] + normal[0] * 0.3, q[1] + normal[1] * 0.3)
        if any(dentro(teste, anel) for anel in contorno_plano):
            normal = (-normal[0], -normal[1])
        return (q[0] + normal[0] * AFASTAMENTO_ENTRADA_M, q[1] + normal[1] * AFASTAMENTO_ENTRADA_M)


# =============================================================================================== passos em texto
def nome_andar(andar):
    if andar is None:
        return ''
    andar = int(andar)
    if andar == 0:
        return 'térreo'
    if andar < 0:
        return 'subsolo' if andar == -1 else '%dº subsolo' % (-andar)
    return '%dº andar' % andar


def arredondar(x):
    """Arredonda meio para cima, como Math.round do JavaScript (o guia no celular faz a mesma conta)."""
    return int(math.floor(x + 0.5))


def _lado(delta):
    if abs(delta) < CURVA_GRAUS:
        return 'frente'
    if abs(delta) > 150:
        return 'volta'
    return 'direita' if delta > 0 else 'esquerda'


def _rumo_aresta(perna, rumo, metros):
    """Atualiza o rumo de início e de fim da perna. Arestas curtas (menos de 1 m) só valem se não houver outra."""
    if rumo is None:
        return
    longa = metros >= TRECHO_MINIMO_M
    if perna['rumo_inicio'] is None or (longa and perna['_inicio_curto']):
        perna['rumo_inicio'], perna['_inicio_curto'] = rumo, not longa
    if longa or perna['rumo_fim'] is None or perna['_fim_curto']:
        perna['rumo_fim'], perna['_fim_curto'] = rumo, not longa


def pernas(caminho):
    """Divide um caminho em pernas: trechos retos, mudanças de andar e entrada ou saída de prédio.

    caminho: [{'pos': (leste, norte) em metros, 'andar', 'predio', 'tipo' do nó, 'rotulo', 'aresta' (tipo da aresta
    que vem do nó anterior), 'via' (nome do trecho externo)}]."""
    saida = []
    atual = None
    for k in range(1, len(caminho)):
        a, b = caminho[k - 1], caminho[k]
        tipo = b.get('aresta') or 'corredor'
        if tipo in VERTICAIS:
            ultima = saida[-1] if saida else None
            if atual is None and ultima is not None and ultima['tipo'] == 'andar' and ultima['meio'] == tipo:
                ultima['para'], ultima['fim'] = b['andar'], k
            else:
                saida.append({'tipo': 'andar', 'meio': tipo, 'de': a['andar'], 'para': b['andar'], 'inicio': k - 1, 'fim': k,
                              'metros': 0.0, 'predio': b.get('predio'), 'andar': b['andar']})
            atual = None
            continue
        m = distancia(a['pos'], b['pos'])
        fora = tipo in ('externo', 'aberto')
        rumo = rumo_xy(a['pos'], b['pos']) if m >= 0.01 else None
        nova = atual is None or tipo == 'entrada' or atual['ambiente'] != ('fora' if fora else 'dentro')
        if not nova and rumo is not None and m >= TRECHO_MINIMO_M and atual['rumo_fim'] is not None and not atual['_fim_curto']:
            nova = abs(angulo_relativo(rumo, atual['rumo_fim'])) >= CURVA_GRAUS
        if nova:
            atual = {'tipo': 'trecho', 'ambiente': 'fora' if fora else 'dentro', 'metros': 0.0, 'inicio': k - 1, 'fim': k,
                     'rumo_inicio': None, 'rumo_fim': None, '_inicio_curto': False, '_fim_curto': False, 'vias': {},
                     'mapeado': True, 'andar': b.get('andar'), 'predio': None if fora else b.get('predio'),
                     'entra': None, 'sai': None, 'sala': None}
            if tipo == 'entrada':
                if a.get('tipo') == 'entrada':
                    atual.update(sai=a.get('rotulo') or 'entrada', ambiente='fora', predio=None, andar=None)
                else:
                    atual['entra'] = b.get('rotulo') or 'entrada'
            saida.append(atual)
        atual['metros'] += m
        atual['fim'] = k
        _rumo_aresta(atual, rumo, m)
        if fora:
            if tipo == 'aberto':
                atual['mapeado'] = False
            if b.get('via'):
                atual['vias'][b['via']] = atual['vias'].get(b['via'], 0.0) + m
        elif b.get('tipo') == 'sala' and k < len(caminho) - 1 and b.get('rotulo'):
            atual['sala'] = b['rotulo']
    return [p for p in saida if p['tipo'] == 'andar' or p['metros'] >= 0.5 or p['entra'] or p['sai']]


def _texto_entrada(verbo, rotulo):
    r = (rotulo or 'entrada').strip()
    if r.lower().startswith('entrada'):
        return '%s pela %s' % (verbo, r[0].lower() + r[1:])
    return '%s por %s' % (verbo, r)


GIROS = {'frente': 'Siga em frente', 'volta': 'Volte', 'direita': 'Vire à direita', 'esquerda': 'Vire à esquerda'}
GIROS_QR = {'frente': 'Com a placa às costas, siga em frente', 'volta': 'Com a placa às costas, siga em frente',
            'direita': 'Com a placa às costas, vire à direita', 'esquerda': 'Com a placa às costas, vire à esquerda'}
GIROS_ENTRADA = {'frente': 'Entre e siga em frente', 'volta': 'Entre e volte', 'direita': 'Entre e vire à direita',
                 'esquerda': 'Entre e vire à esquerda'}
GIROS_SALA = {'frente': 'Saia da sala e siga em frente', 'volta': 'Saia da sala e volte', 'direita': 'Saia da sala e vire à direita',
              'esquerda': 'Saia da sala e vire à esquerda'}
SAIDA_VERTICAL = {'escada': 'Saia da escada e siga pelo corredor', 'elevador': 'Saia do elevador e siga pelo corredor',
                  'rampa': 'Saia da rampa e siga pelo corredor'}
LADOS = {'direita': 'fica à direita', 'esquerda': 'fica à esquerda', 'frente': 'fica em frente', 'volta': 'fica atrás de você'}
CONECTOR_M = 2.0                  # trecho curto até a escada ou o elevador não vira passo
ARTIGO = {'escada': 'a escada', 'elevador': 'o elevador', 'rampa': 'a rampa'}


def instrucoes(caminho, destino_nome='', inicio=''):
    """Passos curtos: [{'texto', 'detalhe', 'metros', 'seta', 'giro', 'andar', 'inicio', 'fim'}].

    inicio: 'gps' para quem sai do GPS; sem ele, vale o tipo do primeiro nó ('qr' na parede, 'entrada' ou 'sala').
    A ligação curta do ponto de partida até o corredor não vira passo: o primeiro passo já diz para que lado virar.
    Na chegada, a ligação curta até a porta também sai e o último passo diz de que lado fica a porta. Trechos de até
    2 m antes ou depois de escada e elevador também não viram passo (o lado vai no detalhe)."""
    cam = list(caminho)
    if not cam:
        return []
    inicio = inicio or cam[0].get('tipo') or ''
    referencia_final = None
    if len(cam) >= 2 and cam[-1].get('aresta') == 'sala' and cam[-2].get('tipo') == 'porta':
        porta = cam[-2]
        if len(cam) >= 3 and porta.get('aresta') == 'acesso' and distancia(cam[-3]['pos'], porta['pos']) <= 4.0:
            referencia_final = (cam[-3]['pos'], porta['pos'])
            cam = cam[:-2]
        else:
            referencia_final = (porta['pos'], cam[-1]['pos'])
            cam = cam[:-1]
    elif len(cam) >= 3 and cam[-1].get('aresta') == 'acesso' and distancia(cam[-2]['pos'], cam[-1]['pos']) <= 4.0:
        referencia_final = (cam[-2]['pos'], cam[-1]['pos'])
        cam = cam[:-1]
    rumo_partida = None
    tamanho = len(cam)
    if inicio == 'sala' and len(cam) >= 2 and cam[1].get('tipo') == 'porta' and cam[1].get('aresta') == 'sala':
        if len(cam) >= 3 and cam[2].get('aresta') == 'acesso' and distancia(cam[1]['pos'], cam[2]['pos']) <= 4.0:
            if distancia(cam[1]['pos'], cam[2]['pos']) >= 0.05:
                rumo_partida = rumo_xy(cam[1]['pos'], cam[2]['pos'])
            cam = cam[2:]
        else:
            rumo_partida = rumo_xy(cam[0]['pos'], cam[1]['pos'])
            cam = cam[1:]
    elif inicio in ('qr', 'entrada') and len(cam) >= 2 and cam[1].get('aresta') == 'acesso' and \
            distancia(cam[0]['pos'], cam[1]['pos']) <= 4.0:
        if distancia(cam[0]['pos'], cam[1]['pos']) >= 0.05:
            rumo_partida = rumo_xy(cam[0]['pos'], cam[1]['pos'])
        cam = cam[1:]
    desloc = tamanho - len(cam)         # nós tirados do começo: os índices dos passos valem no caminho inteiro
    lista = pernas(cam)
    passos = []
    rumo_ant = None
    saiu_de = None                     # escada, elevador ou rampa logo antes (a direção de saída é desconhecida)
    lado_conector = None
    for i, p in enumerate(lista):
        base = {'detalhe': '', 'metros': 0, 'giro': 0, 'andar': p.get('andar'), 'inicio': p['inicio'] + desloc,
                'fim': p['fim'] + desloc}
        if p['tipo'] == 'andar':
            sobe = p['para'] > p['de']
            lado = '%s %s' % (ARTIGO[p['meio']], LADOS[lado_conector]) if lado_conector in ('direita', 'esquerda') else ''
            if p['meio'] == 'elevador':
                passos.append(dict(base, texto='Pegue o elevador até o %s' % nome_andar(p['para']), seta='elevador', detalhe=lado))
            else:
                passos.append(dict(base, texto='%s a %s até o %s' % ('Suba' if sobe else 'Desça', p['meio'], nome_andar(p['para'])),
                                   seta='subir' if sobe else 'descer', detalhe=lado))
            rumo_ant, saiu_de, lado_conector = None, p['meio'], None
            continue
        curto = p['metros'] <= CONECTOR_M and not p['entra'] and not p['sai']
        if curto and i + 1 < len(lista) and lista[i + 1]['tipo'] == 'andar':
            lado_conector = _lado(angulo_relativo(p['rumo_inicio'], rumo_ant)) if rumo_ant is not None and p['rumo_inicio'] is not None else None
            continue
        if curto and saiu_de and i + 1 < len(lista):
            continue
        giro = 0.0
        if p['entra']:
            texto, seta = _texto_entrada('Entre', p['entra']), 'entrar'
        elif p['sai']:
            texto, seta = _texto_entrada('Saia', p['sai']), 'sair'
        elif saiu_de:
            texto, seta = SAIDA_VERTICAL[saiu_de], 'frente'
        elif i == 0 and rumo_partida is not None and p['rumo_inicio'] is not None:
            giro = angulo_relativo(p['rumo_inicio'], rumo_partida)
            seta = _lado(giro)
            texto = {'qr': GIROS_QR, 'sala': GIROS_SALA}.get(inicio, GIROS_ENTRADA)[seta]
            if seta == 'volta' and inicio == 'qr':
                seta = 'frente'
        elif i == 0 and inicio == 'gps':
            texto, seta = 'Siga a seta', 'frente'
        elif i == 0 and inicio == 'entrada':
            texto, seta = 'Entre e siga em frente', 'frente'
        elif rumo_ant is None or p['rumo_inicio'] is None:
            texto, seta = 'Siga em frente', 'frente'
        else:
            giro = angulo_relativo(p['rumo_inicio'], rumo_ant)
            seta = _lado(giro)
            texto = GIROS[seta]
        saiu_de = None
        detalhe = ''
        if p['ambiente'] == 'fora' and p['vias']:
            detalhe = 'por %s' % max(p['vias'].items(), key=lambda x: x[1])[0]
        elif p['ambiente'] == 'fora' and not p['mapeado']:
            detalhe = 'trecho sem caminho mapeado'
        elif p.get('sala'):
            detalhe = 'atravesse: %s' % p['sala']
        metros = arredondar(p['metros']) if p['metros'] >= 0.5 else 0
        passos.append(dict(base, texto=texto, seta=seta, giro=arredondar(giro), detalhe=detalhe, metros=max(metros, 1) if metros else 0))
        if p['rumo_fim'] is not None:
            rumo_ant = p['rumo_fim']
    lado = None
    if referencia_final is not None and rumo_ant is not None and distancia(*referencia_final) >= 0.05:
        lado = _lado(angulo_relativo(rumo_xy(*referencia_final), rumo_ant))
    passos.append({'texto': 'Chegou: %s' % (destino_nome or 'destino'), 'detalhe': LADOS.get(lado, ''), 'metros': 0,
                   'seta': 'chegada', 'giro': 0, 'andar': caminho[-1].get('andar'), 'inicio': len(caminho) - 1,
                   'fim': len(caminho) - 1, 'lado': lado})
    return passos


def caminho_interno(gp, nos):
    """Converte uma lista de nós do GrafoPredio no formato de pernas() e instrucoes()."""
    saida = []
    for k, nid in enumerate(nos):
        n = gp.nos[nid]
        saida.append({'pos': gp.mundo(nid), 'xy': (n['x'], n['y']), 'andar': n['andar'], 'predio': gp.chave, 'tipo': n['tipo'],
                      'rotulo': n['rotulo'], 'elem': n['elem'], 'id': nid,
                      'aresta': gp.tipo_aresta(nos[k - 1], nid) if k else None})
    return saida


def metros_do_caminho(caminho):
    total = 0.0
    for a, b in zip(caminho, caminho[1:]):
        if b.get('aresta') in VERTICAIS:
            continue
        total += distancia(a['pos'], b['pos'])
    return total


# =============================================================================================== árvore até o destino (AR)
def _tipo_via(grafo, i):
    return 'aberto' if grafo.vias[i].get('tipo') == 'ligacao' else 'externo'


def _junta(extra, a, b, metros, custo, tipo, rotulo):
    if custo == INF:
        return
    extra[a].append((b, metros, custo, tipo, rotulo))
    extra[b].append((a, metros, custo, tipo, rotulo))


def _ligar_ponto_externo(grafo, extra, coords, no, ponto, acessivel):
    """Liga um ponto solto (lon, lat) ao grafo externo: o trecho de via mais perto que se enxerga e os pontos de área
    aberta visíveis (a mesma ligação que rotas.Grafo.rota faz para a partida e a chegada)."""
    import rotas
    ligou = False
    for k, e in enumerate(grafo.encaixes([tuple(ponto)], acessivel)):
        proj = ('p', no, k)
        coords[proj] = tuple(e['ponto'])
        comp = geo.distancia(grafo.coords[e['u']], grafo.coords[e['v']])
        via = grafo.vias[e['via']]
        for alvo, d in ((e['u'], comp * e['t']), (e['v'], comp * (1 - e['t']))):
            _junta(extra, proj, alvo, d, grafo.custo(e['via'], d, acessivel), _tipo_via(grafo, e['via']), rotas.nome_trecho(via))
        _junta(extra, no, proj, e['distancia_m'], grafo.custo(grafo.via_ligacao, e['distancia_m'], acessivel), 'aberto', '')
        ligou = True
    for viz, d in grafo.visiveis(tuple(ponto)):
        _junta(extra, no, viz, d, grafo.custo(grafo.via_ligacao, d, acessivel), 'aberto', '')
        ligou = True
    return ligou


TIPOS_NO = ('', 'v', 'sala', 'porta', 'entrada', 'escada', 'rampa', 'elevador', 'banheiro', 'qr', 'saida')


def arvore(grafo, predios, destinos_internos=(), pontos_destino=(), sem_escadas=False, contornos=None, limite_m=6000.0):
    """Árvore de caminhos mais curtos até o destino, sobre o grafo externo das rotas a pé e os prédios com planta.

    grafo: rotas.Grafo (ou None, para só o interior); predios: {chave: GrafoPredio}; destinos_internos: [(chave, id
    do nó)]; pontos_destino: [(lon, lat)] quando o destino não tem planta (porta gravada no levantamento ou contorno
    do prédio); contornos: {chave: {andar: anéis no quadro da planta}}, para o ponto externo de cada entrada.
    Cada nó: [lon, lat, índice do próximo nó (-1 no destino), metros até o destino, tipo da aresta até o próximo,
    rótulo do trecho externo, andar (None fora), prédio (-1 fora), tipo do nó, nome do nó]."""
    import rotas
    extra = defaultdict(list)
    coords, info = {}, {}
    contornos = contornos or {}
    alvos = defaultdict(set)
    for chave, nid in destinos_internos:
        alvos[chave].add(nid)
    for chave, gp in predios.items():
        for nid, n in gp.nos.items():
            no = ('i', chave, nid)
            coords[no] = gp.lonlat(nid)
            info[no] = (n['andar'], chave, n['tipo'], n['rotulo'] or '', (round(n['x'], 2), round(n['y'], 2)))
            if not gp.passavel(nid, alvos[chave]):
                continue
            for viz, metros, custo, tipo in gp.vizinhos(nid, sem_escadas, alvos[chave]):
                extra[no].append((('i', chave, viz), metros, custo, tipo, ''))
        if grafo is None:
            continue
        for nid in gp.entradas():
            n = gp.nos[nid]
            elem = gp.elementos.get((n['andar'], n['elem'])) or {}
            plano = contornos.get(chave, {}).get(n['andar'])
            if (sem_escadas and elem.get('acessivel') is False) or not plano:
                continue
            fora_xy = gp.ponto_externo(nid, plano)
            fora = ('o', chave, nid)
            coords[fora] = gp.georefs[n['andar']].lonlat(*fora_xy)
            info[fora] = (None, None, 'saida', elem.get('rotulo') or 'entrada', None)
            metros = distancia((n['x'], n['y']), fora_xy)
            _junta(extra, fora, ('i', chave, nid), metros, metros, 'entrada', '')
            _ligar_ponto_externo(grafo, extra, coords, fora, coords[fora], sem_escadas)
    sementes = [(0.0, ('i', c, nid)) for c, nid in destinos_internos if c in predios and nid in predios[c].nos]
    if pontos_destino and grafo is not None:
        pts = grafo.sair_de_dentro([tuple(p) for p in pontos_destino])
        for k, e in enumerate(grafo.encaixes(pts, sem_escadas)):
            alvo, proj = ('d', k), ('dp', k)
            coords[alvo], coords[proj] = tuple(e['original']), tuple(e['ponto'])
            comp = geo.distancia(grafo.coords[e['u']], grafo.coords[e['v']])
            via = grafo.vias[e['via']]
            for viz, d in ((e['u'], comp * e['t']), (e['v'], comp * (1 - e['t']))):
                _junta(extra, proj, viz, d, grafo.custo(e['via'], d, sem_escadas), _tipo_via(grafo, e['via']), rotas.nome_trecho(via))
            _junta(extra, proj, alvo, e['distancia_m'], grafo.custo(grafo.via_ligacao, e['distancia_m'], sem_escadas), 'aberto', '')
            sementes.append((0.0, alvo))
        for k, (no, d, original) in enumerate(grafo._pontas_abertas(pts)):
            if original is None:
                sementes.append((d, no))
            else:
                alvo = ('dv', k)
                coords[alvo] = tuple(original)
                _junta(extra, alvo, no, d, grafo.custo(grafo.via_ligacao, d, sem_escadas), 'aberto', '')
                sementes.append((0.0, alvo))
    if not sementes:
        return None

    def pos(n):
        return coords[n] if n in coords else grafo.coords[n]

    dist, metros_ate, prox, aresta, rot = {}, {}, {}, {}, {}
    fila = []
    k = 0
    for c, s in sementes:
        if c < dist.get(s, INF):
            dist[s] = metros_ate[s] = c
            prox[s] = None
            heapq.heappush(fila, (c, k, s))
            k += 1
    while fila:
        c, _, no = heapq.heappop(fila)
        if c > dist.get(no, INF) or metros_ate[no] > limite_m:
            continue
        vizinhos = list(extra.get(no, ()))
        if grafo is not None and not isinstance(no, tuple):
            for viz, comp, i in grafo.adj.get(no, ()):
                custo = grafo.custo(i, comp, sem_escadas)
                if custo < INF:
                    vizinhos.append((viz, comp, custo, _tipo_via(grafo, i), rotas.nome_trecho(grafo.vias[i])))
        for viz, comp, custo, tipo, rotulo in vizinhos:
            nc = c + custo
            if nc < dist.get(viz, INF):
                dist[viz] = nc
                metros_ate[viz] = metros_ate[no] + comp
                prox[viz], aresta[viz], rot[viz] = no, tipo, rotulo
                heapq.heappush(fila, (nc, k, viz))
                k += 1
    ordem = sorted(dist, key=lambda n: dist[n])
    indice = {n: i for i, n in enumerate(ordem)}
    rotulos, nomes = {}, {}
    lista_predios = sorted(predios)
    nos = []
    for n in ordem:
        lon, lat = pos(n)
        r = rot.get(n, '')
        if r and r not in rotulos:
            rotulos[r] = len(rotulos)
        andar, predio, tipo_no, nome, _ = info.get(n, (None, None, '', '', None))
        if nome and nome not in nomes:
            nomes[nome] = len(nomes)
        nos.append([round(lon, 7), round(lat, 7), indice[prox[n]] if prox[n] is not None else -1, round(metros_ate[n], 1),
                    TIPOS_ARESTA.index(aresta[n]) if n in aresta else -1, rotulos[r] if r else -1, andar,
                    lista_predios.index(predio) if predio else -1, TIPOS_NO.index(tipo_no) if tipo_no in TIPOS_NO else 0,
                    nomes[nome] if nome else -1])
    internos = {'%s|%s' % (n[1], n[2]): i for n, i in indice.items() if isinstance(n, tuple) and n[0] == 'i'}
    planta = {str(indice[n]): info[n][4] for n in indice if n in info and info[n][4] is not None}
    return {'nos': nos, 'tipos': list(TIPOS_ARESTA), 'tipos_no': list(TIPOS_NO), 'rotulos': sorted(rotulos, key=rotulos.get),
            'nomes': sorted(nomes, key=nomes.get), 'predios': lista_predios, 'internos': internos, 'planta_xy': planta}


def seguir(arv, inicio):
    """Índices do caminho pela árvore, do nó de início até o destino."""
    caminho = [inicio]
    vistos = {inicio}
    while arv['nos'][caminho[-1]][2] != -1:
        prox = arv['nos'][caminho[-1]][2]
        if prox in vistos:
            break
        vistos.add(prox)
        caminho.append(prox)
    return caminho


def caminho_da_arvore(arv, inicio):
    """Caminho da árvore no formato de instrucoes()."""
    saida = []
    idx = seguir(arv, inicio)
    for k, i in enumerate(idx):
        lon, lat, _, _, _, _, andar, predio, tipo_no, nome = arv['nos'][i]
        anterior = arv['nos'][idx[k - 1]] if k else None
        saida.append({'pos': geo.xy((lon, lat)), 'andar': andar, 'predio': arv['predios'][predio] if predio >= 0 else None,
                      'tipo': arv['tipos_no'][tipo_no], 'rotulo': arv['nomes'][nome] if nome >= 0 else '', 'indice': i,
                      'aresta': arv['tipos'][anterior[4]] if anterior and anterior[4] >= 0 else None,
                      'via': arv['rotulos'][anterior[5]] if anterior and anterior[5] >= 0 else ''})
    return saida


def no_mais_perto(arv, lonlat, raio_m=150.0):
    """Ponto de partida pelo GPS (a mesma conta que o celular faz): o nó externo que minimiza 1,3 x a distância em
    linha reta + os metros que faltam pela árvore, entre os nós a até raio_m."""
    p = geo.xy(lonlat)
    melhor = None
    for i, n in enumerate(arv['nos']):
        if n[6] is not None:
            continue
        q = geo.xy((n[0], n[1]))
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if d > raio_m:
            continue
        nota = 1.3 * d + n[3]
        if melhor is None or nota < melhor[0]:
            melhor = (nota, i)
    return melhor[1] if melhor else None
