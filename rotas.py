"""Rotas a pé no grafo de caminhos do OpenStreetMap (caminho mais curto com Dijkstra).

O grafo tem:
- as vias mapeadas no OSM (calçadas, caminhos, escadas, ruas internas, corredores de estacionamento);
- os corredores cobertos mapeados como área (indoor=corridor): dá para andar pela borda e por dentro;
- trechos retos por áreas abertas (gramados, pátios, estacionamentos), que não estão no OSM. Eles ligam os
  cantos dos prédios e os nós das vias que se enxergam, sem atravessar prédio nem lago, até 60 m cada
  (grafo de visibilidade). No campus quase não há calçadas mapeadas; sem esses trechos, ir de um bloco ao
  vizinho daria a volta pelas ruas;
- ligações curtas em linha reta: de cada corredor coberto até os corredores e vias a até 20 m (no OSM um
  corredor costuma terminar num prédio e o seguinte começar do outro lado, sem vértice em comum); entre
  partes do grafo que não se tocam (até 60 m); e entre a partida ou a chegada e a via mais próxima.
Tudo o que não está mapeado aparece tracejado no mapa e custa mais que um caminho mapeado.

A opção "sem escadas" não usa highway=steps nem wheelchair=no, evita trechos sem pavimento e dá ainda mais
peso aos trechos tracejados (pode haver degrau ou meio-fio que ninguém mapeou).
"""
import heapq
import math
from collections import defaultdict

import geo

CAMINHAVEIS = {'footway', 'path', 'pedestrian', 'steps', 'corridor', 'living_street', 'residential', 'service',
               'unclassified', 'track', 'cycleway', 'tertiary', 'tertiary_link', 'secondary', 'secondary_link',
               'primary', 'primary_link', 'road'}
# multiplicador do comprimento: prefere caminhos de pedestres e vias internas a avenidas movimentadas
FATOR = {'footway': 1.0, 'path': 1.0, 'pedestrian': 1.0, 'steps': 1.0, 'corridor': 1.0, 'living_street': 1.0,
         'service': 1.1, 'residential': 1.1, 'unclassified': 1.1, 'track': 1.2, 'cycleway': 1.2, 'road': 1.2,
         'tertiary': 1.4, 'tertiary_link': 1.4, 'secondary': 1.5, 'secondary_link': 1.5, 'primary': 1.6, 'primary_link': 1.6,
         'area_corredor': 1.0, 'ligacao': 1.5}
SEM_PAVIMENTO = {'unpaved', 'dirt', 'earth', 'ground', 'grass', 'gravel', 'fine_gravel', 'sand', 'mud', 'compacted',
                 'pebblestone', 'woodchips', 'grass_paver'}
PENALIDADE_SEM_PAVIMENTO = 4.0
FATOR_LIGACAO_ACESSIVEL = 2.0   # trecho sem caminho mapeado: pode ter degrau ou meio-fio que ninguém mapeou
METROS_POR_MINUTO = 67.0        # 4 km/h, passo tranquilo
LIGACAO_MAXIMA_M = 400.0        # partida ou chegada mais longe que isso de qualquer via: não calcula
LIGACAO_ENTRE_PARTES_M = 60.0   # ligação reta entre partes do grafo que não se tocam
LIGACAO_CORREDOR_M = 20.0       # ligação reta de um corredor coberto até outro corredor ou via vizinha
LIGACAO_EXTRA_M = 80.0          # partida/chegada também se liga a outras partes do grafo até essa distância
AREA_ABERTA_M = 60.0            # trecho reto por área aberta entre dois pontos que se enxergam
AFASTAMENTO_CANTO_M = 1.5       # o ponto de contorno fica 1,5 m para fora do canto do prédio
VISTA_PONTA_M = 60.0            # partida ou chegada num ponto solto (GPS, parada): pontos visíveis até essa distância
CELULA_M = 60.0                 # tamanho da célula do índice espacial das vias
CELULA_OBST_M = 25.0            # tamanho da célula do índice dos obstáculos (prédios e lagos)

NOMES_TIPO = {'footway': 'caminho de pedestres', 'path': 'trilha', 'pedestrian': 'calçadão', 'steps': 'escada',
              'corridor': 'corredor', 'living_street': 'rua', 'residential': 'rua', 'service': 'via interna',
              'unclassified': 'rua', 'track': 'estrada de terra', 'cycleway': 'ciclovia', 'road': 'via',
              'tertiary': 'avenida', 'tertiary_link': 'acesso', 'secondary': 'avenida', 'secondary_link': 'acesso',
              'primary': 'avenida', 'primary_link': 'acesso', 'area_corredor': 'corredor coberto',
              'ligacao': 'trecho sem caminho mapeado'}


def caminhavel(via):
    tags = via.get('tags', {})
    if via.get('tipo') not in CAMINHAVEIS:
        return False
    foot = tags.get('foot', '')
    if foot == 'no':
        return False
    if tags.get('access') in ('no', 'private') and foot not in ('yes', 'designated', 'permissive'):
        return False
    return True


def bloqueada_acessivel(via):
    return via.get('tipo') == 'steps' or via.get('tags', {}).get('wheelchair') == 'no'


def nome_trecho(via):
    tags = via.get('tags', {})
    tipo = via.get('tipo', '')
    rotulo = NOMES_TIPO.get(tipo, 'via')
    if tipo == 'footway' and tags.get('footway') == 'crossing':
        rotulo = 'faixa de pedestres'
    elif tipo == 'footway' and tags.get('footway') == 'sidewalk':
        rotulo = 'calçada'
    elif tipo == 'service' and tags.get('service') == 'parking_aisle':
        rotulo = 'corredor do estacionamento'
    nome = (via.get('nome') or '').strip()
    return '%s (%s)' % (nome, rotulo) if nome else rotulo


def _cruza(a, b, c, d):
    """Os segmentos a-b e c-d se cruzam no meio (sem contar pontas encostadas)?"""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = lado(c, d, a), lado(c, d, b), lado(a, b, c), lado(a, b, d)
    return ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4))


def _dentro_xy(p, anel):
    """Ponto dentro do anel (coordenadas em metros), teste do raio."""
    x, y = p
    dentro = False
    n = len(anel)
    for i in range(n):
        x1, y1 = anel[i]
        x2, y2 = anel[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dentro = not dentro
    return dentro


def _celulas(a, b, tamanho):
    """Células da grade que a caixa do segmento a-b toca."""
    for cx in range(int(math.floor(min(a[0], b[0]) / tamanho)), int(math.floor(max(a[0], b[0]) / tamanho)) + 1):
        for cy in range(int(math.floor(min(a[1], b[1]) / tamanho)), int(math.floor(max(a[1], b[1]) / tamanho)) + 1):
            yield cx, cy


def diagonais_visiveis(anel):
    """Pares de vértices (i, j) cuja reta fica dentro do polígono (grafo de visibilidade)."""
    pts = [geo.xy(p) for p in anel[:-1]] if anel[0] == anel[-1] else [geo.xy(p) for p in anel]
    n = len(pts)
    bordas = [(pts[k], pts[(k + 1) % n]) for k in range(n)]
    pares = []
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            a, b = pts[i], pts[j]
            if any(_cruza(a, b, c, d) for c, d in bordas if c not in (a, b) and d not in (a, b)):
                continue
            meio = geo.lonlat(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            anel_ll = [geo.lonlat(p) for p in pts]
            if geo.ponto_no_anel(meio, anel_ll):
                pares.append((i, j))
    return pares


def cantos_para_fora(anel_xy, afastamento=AFASTAMENTO_CANTO_M):
    """Cantos convexos de um anel (em metros): [(índice do vértice, ponto afastado para fora)].

    Para contornar um prédio, basta passar pelos cantos que apontam para fora. O ponto fica a
    `afastamento` metros do canto, na bissetriz, para a reta não raspar na parede."""
    pts = anel_xy[:-1] if anel_xy[0] == anel_xy[-1] else list(anel_xy)
    n = len(pts)
    if n < 3:
        return []
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    sentido = 1 if area > 0 else -1
    saida = []
    for i in range(n):
        a, p, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        v1 = (p[0] - a[0], p[1] - a[1])
        v2 = (c[0] - p[0], c[1] - p[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-6 or l2 < 1e-6 or (v1[0] * v2[1] - v1[1] * v2[0]) * sentido <= 0:
            continue                       # canto côncavo, reto ou repetido: não serve para contornar
        n1 = (v1[1] / l1 * sentido, -v1[0] / l1 * sentido)    # normais para fora das duas paredes
        n2 = (v2[1] / l2 * sentido, -v2[0] / l2 * sentido)
        bx, by = n1[0] + n2[0], n1[1] + n2[1]
        lb = math.hypot(bx, by)
        if lb < 1e-6:
            continue
        saida.append((i, (p[0] + bx / lb * afastamento, p[1] + by / lb * afastamento)))
    return saida


class Grafo:
    def __init__(self, vias, corredores=(), obstaculos=(), area=None):
        """vias: vias do extrato do OSM; corredores: anéis (lon, lat) das áreas indoor=corridor;
        obstaculos: [{'anel': [(lon, lat)...], 'rotulo': 'Bloco A06', 'cantos': True}] (prédios e lagos);
        area: polígonos (lon, lat) onde valem os trechos por área aberta (o contorno do campus)."""
        self.vias = []                     # vias reais e "pseudo-vias" (corredor coberto, ligação)
        self.coords = {}
        self.adj = defaultdict(list)       # nó -> [(vizinho, comprimento_m, indice_da_via)]
        self.segmentos = []                # (u, v, indice_da_via)
        for via in vias or []:
            if not caminhavel(via) or len(via.get('nos', [])) != len(via.get('coords', [])):
                continue
            i = self._nova_via(via)
            nos, coords = via['nos'], via['coords']
            for k in range(len(nos) - 1):
                self._aresta(nos[k], tuple(coords[k]), nos[k + 1], tuple(coords[k + 1]), i)
        self.corredores = 0
        self._pecas_corredor = []          # (indice_da_via, nós, pontos) de cada corredor coberto
        for anel in corredores or ():
            self._corredor(anel)
        # uma única pseudo-via para todas as ligações retas (não mexemos na lista durante as consultas)
        self.via_ligacao = self._nova_via({'tipo': 'ligacao', 'nome': '', 'tags': {}})
        self.ligacoes = 0
        self.trechos_area_aberta = 0
        self.canto_de = {}                 # vértice (lon, lat) de um prédio -> nó do canto afastado
        self.rotulo_no = {}                # nó de canto -> nome curto do prédio ("Bloco A06")
        self._indexar()
        self._obstaculos(obstaculos)
        self._ligar_corredores()
        self._ligar_areas_abertas(area)
        self._componentes()
        self._ligar_partes()

    # --------------------------------------------------------------- montagem
    def _nova_via(self, via):
        self.vias.append(via)
        return len(self.vias) - 1

    def _aresta(self, u, cu, v, cv, i, guardar_segmento=True):
        if u == v:
            return
        self.coords[u], self.coords[v] = cu, cv
        d = geo.distancia(cu, cv)
        self.adj[u].append((v, d, i))
        self.adj[v].append((u, d, i))
        if guardar_segmento:
            self.segmentos.append((u, v, i))

    def _corredor(self, anel):
        """Corredor coberto (área): borda e diagonais internas viram arestas. Vértices iguais se juntam."""
        if len(anel) < 4:
            return
        i = self._nova_via({'tipo': 'area_corredor', 'nome': '', 'tags': {'indoor': 'corridor'}})
        pts = anel[:-1] if anel[0] == anel[-1] else anel
        nos = ['c:%.6f,%.6f' % (p[0], p[1]) for p in pts]
        n = len(pts)
        for k in range(n):
            self._aresta(nos[k], tuple(pts[k]), nos[(k + 1) % n], tuple(pts[(k + 1) % n]), i)
        if n <= 80:
            for a, b in diagonais_visiveis(list(pts) + [pts[0]]):
                self._aresta(nos[a], tuple(pts[a]), nos[b], tuple(pts[b]), i, guardar_segmento=False)
        self._pecas_corredor.append((i, nos, [tuple(p) for p in pts]))
        self.corredores += 1

    def _indexar(self):
        self.grade = defaultdict(list)
        for k, (u, v, _) in enumerate(self.segmentos):
            for c in _celulas(geo.xy(self.coords[u]), geo.xy(self.coords[v]), CELULA_M):
                self.grade[c].append(k)

    def _componentes(self):
        self.componente = {}
        n = 0
        for inicio in self.adj:
            if inicio in self.componente:
                continue
            pilha = [inicio]
            self.componente[inicio] = n
            while pilha:
                x = pilha.pop()
                for y, _, _ in self.adj[x]:
                    if y not in self.componente:
                        self.componente[y] = n
                        pilha.append(y)
            n += 1
        # a parte principal é a que tem mais nós de vias do OSM (os nós dos corredores têm chave em texto)
        tamanhos = defaultdict(int)
        for no, c in self.componente.items():
            tamanhos[c] += 1 if isinstance(no, int) else 0.001
        self.principal = max(tamanhos, key=tamanhos.get) if tamanhos else None

    def _ligar_no(self, no, e):
        """Liga um nó a um ponto no meio de um trecho de via (encaixe e) com uma ligação reta, não mapeada."""
        novo = 'x:%d' % self.ligacoes
        comp = geo.distancia(self.coords[e['u']], self.coords[e['v']])
        self.coords[novo] = tuple(e['ponto'])
        for alvo, d in ((e['u'], comp * e['t']), (e['v'], comp * (1 - e['t']))):
            self.adj[novo].append((alvo, d, e['via']))
            self.adj[alvo].append((novo, d, e['via']))
        self._aresta(no, self.coords[no], novo, self.coords[novo], self.via_ligacao, guardar_segmento=False)
        self.ligacoes += 1

    def _ligar_corredores(self):
        """Corredores cobertos vizinhos não têm vértice em comum no OSM: um corredor termina num prédio e o
        próximo começa do outro lado, ou dois se cruzam. Cada corredor ganha uma ligação reta, do vértice mais
        perto, até cada corredor ou via a menos de LIGACAO_CORREDOR_M."""
        for i_cor, nos, pts in self._pecas_corredor:
            melhores = {}           # via vizinha -> (distância, nó do corredor, encaixe)
            for no, p in zip(nos, pts):
                for u, v, i in self._perto(p, LIGACAO_CORREDOR_M):
                    if i == i_cor:
                        continue
                    d, t, q = geo.projetar_no_segmento(p, self.coords[u], self.coords[v])
                    if d <= LIGACAO_CORREDOR_M and (i not in melhores or d < melhores[i][0]):
                        melhores[i] = (d, no, {'u': u, 'v': v, 't': t, 'ponto': tuple(q), 'via': i, 'distancia_m': d})
            for _, no, e in sorted(melhores.values(), key=lambda x: x[0]):
                self._ligar_no(no, e)

    # --------------------------------------------------------------- áreas abertas (grafo de visibilidade)
    def _obstaculos(self, obstaculos):
        """Índice das paredes dos prédios e das margens dos lagos, em metros."""
        self._bordas = []
        self._aneis_obst = []
        self._aneis_ll = []
        self._grade_bordas = defaultdict(list)
        self._grade_aneis = defaultdict(list)
        self._cantos = []                  # (chave do vértice, ponto afastado em metros, rótulo)
        for item in obstaculos or ():
            anel = [tuple(c) for c in item['anel']]
            if len(anel) < 4:
                continue
            pts = [geo.xy(c) for c in anel]
            if pts[0] != pts[-1]:
                pts.append(pts[0])
                anel.append(anel[0])
            k_anel = len(self._aneis_obst)
            self._aneis_obst.append(pts)
            self._aneis_ll.append(anel)
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            for c in _celulas((min(xs), min(ys)), (max(xs), max(ys)), CELULA_OBST_M):
                self._grade_aneis[c].append(k_anel)
            for a, b in zip(pts, pts[1:]):
                k = len(self._bordas)
                self._bordas.append((a, b))
                for c in _celulas(a, b, CELULA_OBST_M):
                    self._grade_bordas[c].append(k)
            if item.get('cantos', True):
                for i, q in cantos_para_fora(pts):
                    chave = (round(anel[i][0], 6), round(anel[i][1], 6))
                    self._cantos.append((chave, q, item.get('rotulo', '')))

    def obstaculo_em(self, q):
        """Índice do prédio ou lago onde o ponto (em metros) está, ou None."""
        c = (int(math.floor(q[0] / CELULA_OBST_M)), int(math.floor(q[1] / CELULA_OBST_M)))
        return next((k for k in self._grade_aneis.get(c, ()) if _dentro_xy(q, self._aneis_obst[k])), None)

    def dentro_de_obstaculo(self, q):
        """O ponto (em metros) está dentro de algum prédio ou lago?"""
        return self.obstaculo_em(q) is not None

    def sair_de_dentro(self, pontos):
        """Partida num ponto dentro de um prédio (o GPS de quem está numa sala): sai pelos cantos desse prédio."""
        if len(pontos) != 1 or not self._aneis_obst:
            return pontos
        k = self.obstaculo_em(geo.xy(pontos[0]))
        return pontos if k is None else [tuple(c) for c in self._aneis_ll[k][:-1]]

    def livre(self, a, b):
        """A reta a-b (em metros) não atravessa parede de prédio nem margem de lago?"""
        if not self._bordas:
            return True
        vistos = set()
        for c in _celulas(a, b, CELULA_OBST_M):
            for k in self._grade_bordas.get(c, ()):
                if k in vistos:
                    continue
                vistos.add(k)
                if _cruza(a, b, *self._bordas[k]):
                    return False
        # reta que passa exatamente pelos cantos (sem cruzar parede no meio): confere pontos no caminho
        for f in (0.25, 0.5, 0.75):
            if self.dentro_de_obstaculo((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)):
                return False
        return True

    def _ligar_areas_abertas(self, area):
        """Trechos retos por áreas abertas entre cantos de prédios e nós de vias que se enxergam."""
        self._nos_abertos = {}             # nó -> ponto em metros (para a partida/chegada em ponto solto)
        self._grade_abertos = defaultdict(list)
        if not self._cantos:
            return

        def no_campus(ll):
            return area is None or any(geo.ponto_no_poligono(ll, poli) for poli in area)

        for n, (chave, q, rotulo) in enumerate(self._cantos):
            ll = geo.lonlat(q)
            if not no_campus(ll) or self.dentro_de_obstaculo(q):
                continue
            no = 'k:%d' % n
            self.coords[no] = (round(ll[0], 7), round(ll[1], 7))
            self.canto_de.setdefault(chave, no)
            if rotulo:
                self.rotulo_no[no] = rotulo
            self._nos_abertos[no] = q
        vias_do_no = {}
        for no, ll in list(self.coords.items()):
            if not (isinstance(no, int) or str(no).startswith('c:')):
                continue
            q = geo.xy(ll)
            if not no_campus(ll) or self.dentro_de_obstaculo(q):
                continue
            self._nos_abertos[no] = q
            vias_do_no[no] = {i for _, _, i in self.adj.get(no, ())}
        for no, q in self._nos_abertos.items():
            self._grade_abertos[(int(math.floor(q[0] / AREA_ABERTA_M)), int(math.floor(q[1] / AREA_ABERTA_M)))].append(no)
        ordem = {no: k for k, no in enumerate(self._nos_abertos)}
        for no, q in self._nos_abertos.items():
            cx, cy = int(math.floor(q[0] / AREA_ABERTA_M)), int(math.floor(q[1] / AREA_ABERTA_M))
            for i in range(cx - 1, cx + 2):
                for j in range(cy - 1, cy + 2):
                    for outro in self._grade_abertos.get((i, j), ()):
                        if ordem[outro] <= ordem[no]:
                            continue
                        if vias_do_no.get(no, set()) & vias_do_no.get(outro, set()):
                            continue       # os dois estão na mesma via: a própria via já liga
                        r = self._nos_abertos[outro]
                        d = math.hypot(q[0] - r[0], q[1] - r[1])
                        if 0.3 < d <= AREA_ABERTA_M and self.livre(q, r):
                            self._aresta(no, self.coords[no], outro, self.coords[outro], self.via_ligacao, guardar_segmento=False)
                            self.trechos_area_aberta += 1

    def visiveis(self, ponto, raio=VISTA_PONTA_M):
        """Pontos do grafo de áreas abertas que se enxergam a partir de um ponto solto: [(nó, distância)]."""
        if not self._nos_abertos:
            return []
        q = geo.xy(ponto)
        if self.dentro_de_obstaculo(q):
            return []
        r = int(math.ceil(raio / AREA_ABERTA_M))
        cx, cy = int(math.floor(q[0] / AREA_ABERTA_M)), int(math.floor(q[1] / AREA_ABERTA_M))
        saida = []
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                for no in self._grade_abertos.get((i, j), ()):
                    p = self._nos_abertos[no]
                    d = math.hypot(q[0] - p[0], q[1] - p[1])
                    if d <= raio and self.livre(q, p):
                        saida.append((no, d))
        return saida

    def _ligar_partes(self):
        """Cada parte solta do grafo (ex.: um conjunto de corredores) ganha uma ligação reta até a parte principal."""
        if self.principal is None:
            return
        partes = defaultdict(list)
        for no, c in self.componente.items():
            if c != self.principal:
                partes[c].append(no)
        for c, nos in partes.items():
            melhor = None
            for no in nos:
                e = self.encaixar(self.coords[no], componente=self.principal, raio=LIGACAO_ENTRE_PARTES_M)
                if e and (melhor is None or e['distancia_m'] < melhor[1]['distancia_m']):
                    melhor = (no, e)
            if not melhor or melhor[1]['distancia_m'] > LIGACAO_ENTRE_PARTES_M:
                continue
            self._ligar_no(*melhor)
        self._componentes()

    @property
    def vazio(self):
        return not self.segmentos

    # --------------------------------------------------------------- custo
    def custo(self, indice, comprimento, acessivel):
        via = self.vias[indice]
        if acessivel and bloqueada_acessivel(via):
            return math.inf
        c = comprimento * FATOR.get(via.get('tipo'), 1.3)
        if acessivel and via.get('tags', {}).get('surface') in SEM_PAVIMENTO:
            c *= PENALIDADE_SEM_PAVIMENTO
        if acessivel and via.get('tipo') == 'ligacao':
            c *= FATOR_LIGACAO_ACESSIVEL / FATOR['ligacao']
        return c

    # --------------------------------------------------------------- encaixe no grafo
    def _perto(self, ponto, raio):
        x, y = geo.xy(ponto)
        r = int(math.ceil(raio / CELULA_M))
        cx, cy = int(math.floor(x / CELULA_M)), int(math.floor(y / CELULA_M))
        vistos = set()
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                for k in self.grade.get((i, j), ()):
                    if k not in vistos:
                        vistos.add(k)
                        yield self.segmentos[k]

    def encaixar(self, ponto, acessivel=False, componente=None, raio=LIGACAO_MAXIMA_M):
        """Trecho de via mais perto do ponto (dentro do raio): distancia_m, u, v, t, ponto, via."""
        melhor = None
        for u, v, i in self._perto(ponto, raio):
            if acessivel and bloqueada_acessivel(self.vias[i]):
                continue
            if componente is not None and self.componente.get(u) != componente:
                continue
            d, t, q = geo.projetar_no_segmento(ponto, self.coords[u], self.coords[v])
            if d <= raio and (melhor is None or d < melhor['distancia_m']):
                melhor = {'distancia_m': d, 'u': u, 'v': v, 't': t, 'ponto': tuple(q), 'via': i, 'original': tuple(ponto)}
        return melhor

    def encaixes(self, pontos, acessivel=False, maximo=10):
        """Encaixes candidatos para a partida ou a chegada.

        Para cada ponto candidato (vértice do prédio), o trecho de via mais perto que se enxerga dali (sem
        atravessar outro prédio); e, para cada parte solta do grafo, o trecho mais perto até LIGACAO_EXTRA_M.
        Assim a rota pode sair por qualquer lado do prédio."""
        achados = {}
        por_parte = {}
        for p in pontos:
            melhor = None
            xp = geo.xy(p)
            for raio in (LIGACAO_EXTRA_M, 150.0, LIGACAO_MAXIMA_M):
                for u, v, i in self._perto(p, raio):
                    if acessivel and bloqueada_acessivel(self.vias[i]):
                        continue
                    d, t, q = geo.projetar_no_segmento(p, self.coords[u], self.coords[v])
                    if d > LIGACAO_MAXIMA_M or (melhor is not None and d >= melhor['distancia_m']
                                                and not (self.componente.get(u) != self.principal and d <= LIGACAO_EXTRA_M)):
                        continue
                    if self._bordas and d > 0.5 and not self.livre(xp, geo.xy(q)):
                        continue
                    e = {'distancia_m': d, 'u': u, 'v': v, 't': t, 'ponto': tuple(q), 'via': i, 'original': tuple(p)}
                    if melhor is None or d < melhor['distancia_m']:
                        melhor = e
                    c = self.componente.get(u)
                    if c != self.principal and d <= LIGACAO_EXTRA_M and (c not in por_parte or d < por_parte[c]['distancia_m']):
                        por_parte[c] = e
                if melhor is not None and melhor['distancia_m'] <= raio:
                    break
            if melhor is not None:
                chave = (melhor['u'], melhor['v'], round(melhor['t'], 2))
                if chave not in achados or melhor['distancia_m'] < achados[chave]['distancia_m']:
                    achados[chave] = melhor
        lista = sorted(achados.values(), key=lambda e: e['distancia_m'])[:maximo]
        for e in por_parte.values():
            if all(e is not x for x in lista):
                lista.append(e)
        return lista

    # --------------------------------------------------------------- caminho mais curto
    def rota(self, pontos_origem, pontos_destino, acessivel=False, rotulos=('partida', 'chegada')):
        """pontos_*: lista de (lon, lat) candidatos (um ponto, ou os vértices de um prédio).

        Devolve um dicionário com as partes da linha, a distância, o tempo, os passos e os avisos,
        ou {'erro': '...'} quando não há rota."""
        if self.vazio:
            return {'erro': 'O extrato do OpenStreetMap ainda não tem vias. Rode python coletar.py osm.'}
        pontos_origem = self.sair_de_dentro([tuple(p) for p in pontos_origem])
        pontos_destino = self.sair_de_dentro([tuple(p) for p in pontos_destino])
        if set(pontos_origem) & set(pontos_destino) and len(pontos_origem) > 1:
            return {'erro': 'Você já está no prédio de destino.'}
        eo = self.encaixes(pontos_origem, acessivel)
        ed = self.encaixes(pontos_destino, acessivel)
        vo = self._pontas_abertas(pontos_origem)
        vd = self._pontas_abertas(pontos_destino)
        if not eo and not vo:
            return {'erro': 'A partida está a mais de %d m de qualquer via mapeada. Fora do campus, use o app de mapas do celular.' % LIGACAO_MAXIMA_M}
        if not ed and not vd:
            return {'erro': 'O destino está a mais de %d m de qualquer via mapeada.' % LIGACAO_MAXIMA_M}

        extra = defaultdict(list)
        coords = dict()
        via_lig = self.via_ligacao

        def ligar(virtual, nome_ponta, encs, abertas):
            coords[virtual] = None
            for k, e in enumerate(encs):
                no_proj = '%s%d' % (nome_ponta, k)
                no_orig = '%s%d*' % (nome_ponta, k)
                coords[no_proj] = e['ponto']
                coords[no_orig] = e['original']
                comp = geo.distancia(self.coords[e['u']], self.coords[e['v']])
                for alvo, d in ((e['u'], comp * e['t']), (e['v'], comp * (1 - e['t']))):
                    extra[no_proj].append((alvo, d, e['via']))
                    extra[alvo].append((no_proj, d, e['via']))
                extra[no_proj].append((no_orig, e['distancia_m'], via_lig))
                extra[no_orig].append((no_proj, e['distancia_m'], via_lig))
                extra[no_orig].append((virtual, 0.0, via_lig))
                extra[virtual].append((no_orig, 0.0, via_lig))
            # grafo de áreas abertas: cantos do próprio prédio, ou pontos que se enxergam do ponto solto
            for k, (no, d, original) in enumerate(abertas):
                if original is None:
                    extra[virtual].append((no, d, via_lig))
                    extra[no].append((virtual, d, via_lig))
                else:
                    no_orig = '%sv%d*' % (nome_ponta, k)
                    coords[no_orig] = original
                    extra[no_orig].append((virtual, 0.0, via_lig))
                    extra[virtual].append((no_orig, 0.0, via_lig))
                    extra[no_orig].append((no, d, via_lig))
                    extra[no].append((no_orig, d, via_lig))

        ligar('O', 'o', eo, vo)
        ligar('D', 'd', ed, vd)
        # partida e chegada no mesmo trecho de via
        for a, x in enumerate(eo):
            for b, y in enumerate(ed):
                if x['via'] == y['via'] and {x['u'], x['v']} == {y['u'], y['v']}:
                    comp = geo.distancia(self.coords[x['u']], self.coords[x['v']])
                    tx = x['t'] if x['u'] == y['u'] else 1 - x['t']
                    d = abs(tx - y['t']) * comp
                    extra['o%d' % a].append(('d%d' % b, d, x['via']))
                    extra['d%d' % b].append(('o%d' % a, d, x['via']))

        def pos(n):
            return coords[n] if n in coords else self.coords[n]

        dist = {'O': 0.0}
        anterior = {}
        fila = [(0.0, 0, 'O')]
        contador = 1
        while fila:
            c, _, no = heapq.heappop(fila)
            if no == 'D':
                break
            if c > dist.get(no, math.inf):
                continue
            for viz, comp, i in self.adj.get(no, []) + extra.get(no, []):
                nc = c + self.custo(i, comp, acessivel)
                if nc < dist.get(viz, math.inf):
                    dist[viz] = nc
                    anterior[viz] = (no, i)
                    heapq.heappush(fila, (nc, contador, viz))
                    contador += 1
        if 'D' not in dist:
            if acessivel:
                return {'erro': 'Não encontrei rota sem escadas entre esses pontos com o que está mapeado no OSM.'}
            return {'erro': 'Não encontrei rota entre esses pontos com o que está mapeado no OSM.'}
        nos, usadas = ['D'], []
        while nos[-1] != 'O':
            ant, i = anterior[nos[-1]]
            usadas.append(i)
            nos.append(ant)
        nos.reverse()
        usadas.reverse()
        # tira as pontas virtuais (O e D não têm posição; a linha começa no primeiro ponto de verdade)
        nos, usadas = nos[1:-1], usadas[1:-1]
        trechos = []
        for k, i in enumerate(usadas):
            a, b = pos(nos[k]), pos(nos[k + 1])
            m = geo.distancia(a, b)
            if m < 0.05:
                continue
            via = self.vias[i]
            trechos.append({'via': via, 'a': a, 'b': b, 'm': m, 'mapeado': via.get('tipo') != 'ligacao',
                            'perto': self.rotulo_no.get(nos[k + 1], '') or self.rotulo_no.get(nos[k], '')})
        return self._resumir(trechos, pontos_origem, pontos_destino, acessivel, rotulos)

    def _pontas_abertas(self, pontos):
        """Entradas da partida ou da chegada no grafo de áreas abertas: [(nó, distância, ponto original ou None)].

        Prédio (vários vértices): os cantos afastados do próprio prédio. Ponto solto (GPS, parada de ônibus):
        os pontos que se enxergam a até VISTA_PONTA_M."""
        if not self._nos_abertos:
            return []
        if len(pontos) == 1:
            return [(no, d, pontos[0]) for no, d in self.visiveis(pontos[0])]
        saida = []
        for p in pontos:
            no = self.canto_de.get((round(p[0], 6), round(p[1], 6)))
            if no is not None and no in self._nos_abertos:
                saida.append((no, AFASTAMENTO_CANTO_M, None))
        if not saida:
            # área ou estacionamento (não é obstáculo): olha de alguns vértices do contorno
            passo = max(1, len(pontos) // 8)
            for p in pontos[::passo][:8]:
                saida += [(no, d, p) for no, d in self.visiveis(p, 30.0)]
        return saida

    def _resumir(self, trechos, pontos_origem, pontos_destino, acessivel, rotulos):
        partes = []
        for t in trechos:
            if partes and partes[-1]['mapeado'] == t['mapeado'] and partes[-1]['coords'][-1] == list(t['a']):
                partes[-1]['coords'].append(list(t['b']))
            else:
                partes.append({'mapeado': t['mapeado'], 'coords': [list(t['a']), list(t['b'])]})
        total = sum(t['m'] for t in trechos)
        sem_mapa = sum(t['m'] for t in trechos if not t['mapeado'])
        escadas = sum(1 for k, t in enumerate(trechos) if t['via'].get('tipo') == 'steps'
                      and (k == 0 or trechos[k - 1]['via'] is not t['via']))
        sem_pav = any(t['via'].get('tags', {}).get('surface') in SEM_PAVIMENTO for t in trechos)
        reta = geo.distancia(trechos[0]['a'], trechos[-1]['b']) if trechos else 0
        avisos = []
        if escadas and not acessivel:
            avisos.append('A rota passa por %d escada(s). Marque "sem escadas" se precisar.' % escadas)
        if sem_pav:
            avisos.append('Parte do caminho não tem pavimento (terra, grama ou cascalho), segundo o OSM.')
        if sem_mapa >= 15:
            avisos.append('%d m da rota são trechos sem caminho mapeado no OSM (tracejados): áreas abertas entre os prédios '
                          'ou passagens entre corredores. Confira no local.' % round(sem_mapa))
        if acessivel and sem_mapa >= 15:
            avisos.append('Nos trechos tracejados pode haver degrau, meio-fio ou grama que ainda não foi mapeado.')
        if reta and total > 2 * reta and total - reta > 150:
            avisos.append('Pelas vias mapeadas são %d m, mas em linha reta são %d m. Pode haver um caminho mais curto que ainda não está no OSM.' % (
                round(total), round(reta)))
        return {
            'partes': partes,
            'linha': [p for parte in partes for p in parte['coords']],
            'distancia_m': round(total),
            'sem_caminho_mapeado_m': round(sem_mapa),
            'linha_reta_m': round(reta),
            'minutos': max(1, round(total / METROS_POR_MINUTO)),
            'passos': self.passos(trechos, rotulos),
            'escadas': escadas,
            'acessivel': acessivel,
            'avisos': avisos,
        }

    def passos(self, trechos, rotulos=('partida', 'chegada')):
        """Instruções em texto: junta trechos seguidos da mesma via e diz para onde virar."""
        grupos = []
        for t in trechos:
            rotulo = nome_trecho(t['via'])
            mesma = bool(grupos) and grupos[-1]['rotulo'] == rotulo
            quebra = False
            if mesma and not t['mapeado'] and grupos[-1]['m'] >= 25:
                # área aberta não tem nome de rua: uma curva forte (40 graus ou mais) começa um passo novo
                virada = (geo.rumo(t['a'], t['b']) - geo.rumo(*grupos[-1]['fim']) + 540) % 360 - 180
                if abs(virada) >= 40:
                    mesma, quebra = False, True
            if mesma:
                g = grupos[-1]
                g['m'] += t['m']
                g['fim'] = (t['a'], t['b'])
            else:
                g = {'rotulo': rotulo, 'm': t['m'], 'inicio': (t['a'], t['b']), 'fim': (t['a'], t['b']), 'perto': [], 'quebra': quebra}
                grupos.append(g)
            if t.get('perto') and not t['mapeado'] and t['perto'] not in g['perto']:
                g['perto'].append(t['perto'])
        # trechos de poucos metros sem nome (ex.: 4 m de "rua" entre dois trechos da Ronda UFAC) entram no trecho anterior
        juntos = []
        for g in grupos:
            if juntos and g['m'] < 10 and '(' not in g['rotulo'] and g['rotulo'] != NOMES_TIPO['ligacao']:
                juntos[-1]['m'] += g['m']
                juntos[-1]['fim'] = g['fim']
            elif juntos and juntos[-1]['rotulo'] == g['rotulo'] and not g['quebra']:
                juntos[-1]['m'] += g['m']
                juntos[-1]['fim'] = g['fim']
                juntos[-1]['perto'] += [x for x in g['perto'] if x not in juntos[-1]['perto']]
            else:
                juntos.append(g)
        grupos = juntos
        saida = []
        for k, g in enumerate(grupos):
            if k == 0:
                texto = 'Saia da %s por %s' % (rotulos[0], g['rotulo'])
            else:
                antes = geo.rumo(*grupos[k - 1]['fim'])
                depois = geo.rumo(*g['inicio'])
                delta = (depois - antes + 540) % 360 - 180
                if abs(delta) < 30:
                    texto = 'Continue em frente por %s' % g['rotulo']
                elif abs(delta) > 150:
                    texto = 'Faça o retorno e siga por %s' % g['rotulo']
                else:
                    texto = 'Vire à %s em %s' % ('direita' if delta > 0 else 'esquerda', g['rotulo'])
            if g['perto']:
                nomes = g['perto'][:3]
                texto += ', ao lado de %s' % (nomes[0] if len(nomes) == 1 else '%s e %s' % (', '.join(nomes[:-1]), nomes[-1]))
            saida.append({'texto': texto + '.', 'distancia_m': max(1, round(g['m']))})
        saida.append({'texto': 'Chegada.', 'distancia_m': 0})
        return saida
