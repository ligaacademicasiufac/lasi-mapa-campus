"""Plantas sugeridas (rodada 5, 08/12/2026): andares e salas divididas em todo prédio com nome ou código.

Pedido do usuário: "no mapa faça os andares e as salas divididas, pode sugerir se não souber onde estão, isso é só
para demonstrar, depois tem o levantamento correto".

- Só entra no banco da demonstração (demonstracao.preparar, pelo fluxo normal: validar, salvar, enviar e publicar) e
  no rascunho "Começar pela sugestão" da equipe (/equipe/plantas/<prédio>), que nunca é publicado sozinho.
- Determinístico: a mesma base e o mesmo cadastro dão o mesmo desenho (sem sorteio).
- Dentro do contorno real do OSM, no quadro da planta (interior_grafo.Georef.do_contorno). Contorno em L, U ou
  irregular: até 3 retângulos inteiros dentro do contorno (alas); nada fica fora.
- Cada ala: corredor no eixo comprido, salas dos dois lados com paredes, portas no corredor, entrada onde o corredor
  encontra a parede de fora (a principal é a do lado mais perto de um caminho a pé), escada e elevador no mesmo
  lugar em todos os andares (mesmo grupo) e banheiros (feminino, masculino, acessível) junto da escada em todo andar.
- Nomes: as salas reais primeiro, no andar delas (NURCA, coordenações, cadastro); depois nomes simples pelo tipo do
  prédio ("Sala 7", "Laboratório 2", "Secretaria").
- Toda peça leva "sugerido": true; a planta leva a fonte FONTE e as páginas mostram "Planta sugerida".
- Blocos do NURCA sem prédio no mapa: SUGESTOES_NURCA diz o prédio sugerido e o porquê (nome, mapa oficial e
  comunicado da Reitoria); gravado só no banco da demonstração (config 'nurca_sugestoes'), lido por
  cadastro.local_do_bloco como "localização sugerida", sempre a conferir.
"""
import json
import re

import cadastro
import geo
import interior
import interior_grafo as ig
import texto

FONTE = 'Sugestão LASI para demonstração · aguarda o levantamento da equipe'
NOTA = 'planta sugerida pelo app'
CHAVE_CONFIG_NURCA = 'nurca_sugestoes'
AREA_MINIMA_M2 = 120
UM_ANDAR_ATE_M2 = 600                 # regra dos andares sugeridos: abaixo disso, 1 andar
MAX_ANDARES = 2                       # térreo e 1º andar bastam para a demonstração
GRADE_M = 0.5                         # grade usada para achar os retângulos dentro do contorno
CORREDOR_M = 2.0
CORREDOR_LARGO_M = 2.4                # alas com 16 m ou mais de fundo
LADO_MIN_ALA_M = 4.5                  # ala mais estreita que isso não recebe salas
AREA_MIN_ALA_M2 = 45
PROFUNDIDADE_MAX_M = 11.0             # sala mais funda que isso fica com 11 m (sobra área livre junto da parede de fora)
ESCADA_M, ELEVADOR_M, BANHEIRO_M, BANHEIRO_ACESSIVEL_M = 3.0, 2.2, 2.4, 2.8
ENTRADA_ALCANCE_M = 12.0              # o corredor pode seguir até 12 m além da ala para achar a parede de fora
SALA_MIN_M = 2.4

# termos que tiram o prédio da lista (cobertura, quiosque, palco aberto) e o motivo dito nas notas
FORA = (('quiosque', 'quiosque'), ('kiosco', 'quiosque'), ('portico', 'cobertura de entrada'), ('arena', 'palco aberto'),
        ('coliseu', 'palco aberto'), ('castanheira', 'abrigo'), ('recanto', 'abrigo'))
AMENITY_FORA = {'shelter': 'abrigo', 'fast_food': 'quiosque'}

# tipo do prédio pelo nome (sem acento): o primeiro que casar
PERFIS = (
    ('biblioteca', ('biblioteca',)),
    ('alimentacao', ('restaurante', 'cantina', 'lanchonete')),
    ('auditorio', ('teatro', 'convencoes', 'convivencia', 'auditorio')),
    ('saude', ('hospital', 'medico pericial', 'servico escola de psicologia', 'serpsi')),
    ('deposito', ('almoxarifado', 'deposito', 'casa de forca', 'grafica', 'arquivo central')),
    ('administracao', ('reitoria', 'reitorias', 'prefeitura', 'tecnologia e informacao', 'coordenacoes', 'vigilancia', 'adufac',
                       'sintest', 'diretorio central', 'ascom', 'multifuncionais')),
    ('laboratorio', ('laboratorio', 'bionorte', 'pop ac', 'tecnologia de alimentos', 'utal', 'energia', 'geoprocessamento',
                     'hidraulica', 'anatomia', 'sementes', 'antropolog', 'arqueolog')),
)
CATEGORIA_PERFIL = {'biblioteca': 'biblioteca', 'alimentacao': 'alimentacao', 'cultura': 'auditorio', 'administracao': 'administracao'}

# nomes simples por tipo de prédio: (nome ou modelo com {n}, uso, largura preferida em metros)
SALA = ('Sala {n}', 'aula', 8.0)
LAB = ('Laboratório {n}', 'laboratorio', 9.0)
# larguras com folga para o nome caber na planta com letra de 13 px (rodada 5: "Coordenação" sumia com 4,5 m)
NOMES = {
    'ensino': {'fixos': [('Coordenação', 'coordenacao', 6.5), ('Sala dos professores', 'professores', 6.0)],
               'ciclo': [SALA, SALA, SALA, LAB]},
    'laboratorio': {'fixos': [('Sala de apoio', 'apoio', 5.0)], 'ciclo': [LAB, LAB, SALA]},
    'administracao': {'fixos': [('Atendimento', 'administrativo', 6.5), ('Secretaria', 'administrativo', 6.0),
                                ('Protocolo', 'administrativo', 5.5), ('Sala de reunião', 'administrativo', 6.0),
                                ('Gabinete', 'administrativo', 5.5)],
                      'ciclo': [('Setor {n}', 'administrativo', 5.0)]},
    'biblioteca': {'salao': ('Acervo', 'biblioteca'), 'fixos': [('Atendimento', 'administrativo', 6.5),
                                                             ('Salão de estudo', 'biblioteca', 10.0)],
                   'ciclo': [('Sala de estudo {n}', 'biblioteca', 5.0)]},
    'alimentacao': {'salao': ('Salão', 'copa'), 'fixos': [('Cozinha', 'apoio', 8.0), ('Caixa', 'administrativo', 4.0)],
                    'ciclo': [('Depósito {n}', 'deposito', 5.5)]},
    'auditorio': {'salao': ('Auditório', 'auditorio'), 'fixos': [('Foyer', 'apoio', 8.0), ('Camarim', 'apoio', 4.5),
                                                            ('Sala técnica', 'apoio', 4.5)],
                  'ciclo': [('Sala {n}', 'aula', 6.0)]},
    'saude': {'fixos': [('Recepção', 'administrativo', 6.0), ('Sala de procedimentos', 'laboratorio', 7.0)],
              'ciclo': [('Consultório {n}', 'administrativo', 6.0)]},
    'deposito': {'fixos': [('Escritório', 'administrativo', 5.5)], 'ciclo': [('Depósito {n}', 'deposito', 7.0)]},
}
USO_DO_TIPO = {'sala_aula': 'aula', 'auditorio': 'aula', 'laboratorio': 'laboratorio', 'pesquisa': 'laboratorio',
               'setor': 'administrativo', 'servico': 'apoio'}

# blocos do NURCA sem prédio no mapa: prédio sugerido (código ou chave da base) e o porquê
SUGESTOES_NURCA = {
    'bloco-01': ('B01', 'o mapa oficial põe História e Letras Português, os cursos das salas do Bloco 01, no Bloco B01'),
    'bloco-02': ('B02', 'o mapa oficial põe Letras Inglês e Economia, cursos das salas do Bloco 02, no Bloco B02'),
    'antigo-bloco-de-medicina': ('w532317537', 'o mapa oficial tem um prédio "Medicina" fora do Bloco G03, que é o bloco atual de Medicina'),
    'bloco-16': ('I01', 'o mapa oficial põe as salas de aula de Enfermagem, curso das salas do Bloco 16, no Bloco I01'),
    'anexo-i-ao-djalma-batista': ('E05', 'o comunicado da Reitoria chama o Anexo Djalma Batista de Bloco E05 (Engenharia Florestal)'),
    'anexo-ii-ao-djalma-batista': ('w550126541', 'o mapa oficial tem a "Sala de Aula Engenharia Florestal II" perto do Djalma Batista'),
    'bloco-22': ('E04', 'o comunicado da Reitoria põe as salas de Geografia, curso das salas do Bloco 22, no Bloco E04'),
    'ccjsa': ('w556157678', 'o prédio "CJSA" do mapa oficial é o Centro de Ciências Jurídicas e Sociais Aplicadas'),
    'walter-felix-i': ('w414848763', 'os pontos "Bloco Walter Felix de Souza" e "... II" do mapa oficial caem no mesmo prédio do OSM'),
    'bloco-76': ('G02', 'o comunicado da Reitoria põe as salas de Psicologia, curso das salas do Bloco 76, no Bloco G02'),
    'laercio-wanderley-da-nobrega': ('w592429250', 'as salas são de Medicina Veterinária e o mapa oficial tem o Hospital Veterinário'),
    'bloco-75': ('G01', 'o comunicado da Reitoria põe as salas de Engenharia Civil, curso das salas do Bloco 75, no Bloco G01'),
    'artes': ('B06', 'o mapa oficial tem o Bloco B06 - Artes Cênicas e Música'),
}


# =============================================================================================== prédios e andares
def _norm(t):
    return ' %s ' % texto.normalizar(t)


def motivo_fora(loc, exigir_nome=True):
    """Por que o prédio não recebe planta sugerida ('' quando recebe). exigir_nome=False: a equipe ("Começar pela
    sugestão") pode começar também um prédio sem nome no mapa."""
    if loc.tipo != 'predio' or not loc.aneis:
        return 'sem contorno de prédio'
    if loc.sem_nome and exigir_nome:
        return 'sem nome nem código'
    if (loc.area_m2 or 0) < AREA_MINIMA_M2:
        return 'menos de %d m²' % AREA_MINIMA_M2
    if loc.tags.get('building') == 'roof':
        return 'só cobertura'
    if loc.tags.get('amenity') in AMENITY_FORA:
        return AMENITY_FORA[loc.tags['amenity']]
    nome = _norm(loc.nome)
    for termo, motivo in FORA:
        if termo in nome:
            return motivo
    return ''


def elegiveis(b):
    ocultos = cadastro.locais_ocultos()
    return [l for l in b.locais_ordenados() if not motivo_fora(l) and l.chave not in ocultos]


def perfil(loc):
    """Tipo do prédio pelos nomes (OSM e títulos do mapa oficial; o texto dos pontos oficiais lista cursos e serviços
    demais para isso), depois pela categoria do mapa; senão, bloco de ensino."""
    nome = _norm(' '.join([loc.nome] + loc.nomes() + [p.get('titulo', '') for p in loc.oficiais]))
    for chave, termos in PERFIS:
        if any(' %s' % t in nome for t in termos):
            return chave
    return CATEGORIA_PERFIL.get(loc.categoria, 'ensino')


def andares(b, loc, salas):
    """(número de andares, de onde veio, sugerido?) com no máximo MAX_ANDARES."""
    conhecidos = []
    try:
        osm = int(float(loc.tags.get('building:levels') or 0))
    except ValueError:
        osm = 0
    if osm >= 1:
        conhecidos.append((osm, 'OpenStreetMap (building:levels)'))
    equipe = cadastro.bloco(loc.chave).get('andares')
    if equipe:
        conhecidos.append((int(equipe), 'levantamento da equipe'))
    acima = [int(s['andar']) for s in salas if s.get('andar') is not None and int(s['andar']) >= 0]
    if acima and max(acima) > 0:
        conhecidos.append((max(acima) + 1, 'andar das salas (NURCA e cadastro)'))
    if conhecidos:
        n, fonte = max(conhecidos)
        return max(1, min(n, MAX_ANDARES)), fonte, False
    if (loc.area_m2 or 0) >= UM_ANDAR_ATE_M2 and perfil(loc) in ('ensino', 'administracao', 'laboratorio'):
        return 2, 'sugestão: bloco de ensino ou administração com %d m² ou mais' % UM_ANDAR_ATE_M2, True
    if (loc.area_m2 or 0) < UM_ANDAR_ATE_M2:
        return 1, 'sugestão: menos de %d m²' % UM_ANDAR_ATE_M2, True
    return 1, 'sugestão: salão (auditório, biblioteca, restaurante) ou serviço', True


# =============================================================================================== retângulos dentro do contorno
def _dentro_poligono(p, poli):
    """Ponto dentro do anel externo e fora dos buracos."""
    return ig.dentro(p, poli[0]) and not any(ig.dentro(p, buraco) for buraco in poli[1:])


def _poligonos(contorno):
    """Anéis soltos do contorno no plano -> polígonos [externo, buracos...]."""
    aneis = [[tuple(p) for p in a] for a in contorno if len(a) >= 3]

    def dentro_de(x, o):
        # buraco: o meio do anel menor fica dentro do maior (partes vizinhas que só encostam não são buraco)
        return ig.area(o) > ig.area(x) and ig.dentro(ig.ponto_interior(x), o)

    saida = []
    for anel in aneis:
        if any(o is not anel and dentro_de(anel, o) for o in aneis):
            continue
        saida.append([anel] + [x for x in aneis if x is not anel and dentro_de(x, anel)])
    return saida


def _intervalos(poligonos, y):
    """Trechos [x0, x1] dentro dos polígonos na linha horizontal y (regra par ou ímpar, buracos incluídos)."""
    saida = []
    for poli in poligonos:
        xs = []
        for anel in poli:
            n = len(anel)
            for i in range(n):
                (x1, y1), (x2, y2) = anel[i], anel[(i + 1) % n]
                if (y1 > y) != (y2 > y):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        saida += [(xs[k], xs[k + 1]) for k in range(0, len(xs) - 1, 2)]
    return saida


def _grade(poligonos, w, h):
    """Matriz de células (GRADE_M) inteiras dentro de algum polígono (linhas de cima e de baixo de cada célula)."""
    nx, ny = int(w / GRADE_M) + 1, int(h / GRADE_M) + 1
    folga = 0.04
    linhas = []
    for j in range(ny):
        de_cima = _intervalos(poligonos, j * GRADE_M + folga)
        de_baixo = _intervalos(poligonos, (j + 1) * GRADE_M - folga)
        linha = []
        for i in range(nx):
            x0, x1 = i * GRADE_M + folga, (i + 1) * GRADE_M - folga
            linha.append(any(a <= x0 and x1 <= b for a, b in de_cima) and any(a <= x0 and x1 <= b for a, b in de_baixo))
        linhas.append(linha)
    return linhas


def _maior_retangulo(grade):
    """Maior retângulo de células livres com os dois lados de pelo menos LADO_MIN_ALA_M (método do histograma).
    Devolve (i0, j0, i1, j1), com i1 e j1 exclusivos, ou None."""
    if not grade:
        return None
    nx = len(grade[0])
    alturas = [0] * nx
    melhor, area = None, 0
    minimo = LADO_MIN_ALA_M / GRADE_M
    for j, linha in enumerate(grade):
        for i in range(nx):
            alturas[i] = alturas[i] + 1 if linha[i] else 0
        pilha = []
        for i in range(nx + 1):
            h = alturas[i] if i < nx else 0
            inicio = i
            while pilha and pilha[-1][1] >= h:
                inicio, hp = pilha.pop()
                larg = i - inicio
                if larg >= minimo and hp >= minimo and larg * hp > area:
                    area, melhor = larg * hp, (inicio, j - hp + 1, i, j + 1)
            pilha.append((inicio, h))
    return melhor


def alas(contorno):
    """Até 3 retângulos (x0, y0, x1, y1) no quadro da planta, inteiros dentro do contorno, do maior para o menor."""
    poligonos = _poligonos(contorno)
    if not poligonos:
        return []
    w = max(p[0] for poli in poligonos for p in poli[0]) + 1
    h = max(p[1] for poli in poligonos for p in poli[0]) + 1
    grade = _grade(poligonos, w, h)
    saida = []
    for _ in range(3):
        r = _maior_retangulo(grade)
        if r is None:
            break
        i0, j0, i1, j1 = r
        ret = (i0 * GRADE_M, j0 * GRADE_M, i1 * GRADE_M, j1 * GRADE_M)
        if saida and (_area_ret(ret) < AREA_MIN_ALA_M2 or _area_ret(ret) < 0.12 * _area_ret(saida[0])):
            break
        saida.append(ret)
        for j in range(max(0, j0 - 1), min(len(grade), j1 + 1)):          # uma célula de parede entre as alas
            for i in range(max(0, i0 - 1), min(len(grade[0]), i1 + 1)):
                grade[j][i] = False
    return saida


def _area_ret(r):
    return (r[2] - r[0]) * (r[3] - r[1])


def _dentro_ret(p, r, folga=0.0):
    return r[0] - folga <= p[0] <= r[2] + folga and r[1] - folga <= p[1] <= r[3] + folga


# =============================================================================================== desenho de uma ala
class Ala:
    """Retângulo com eixo comprido u (0..L) e eixo curto v (0..S), ligado ao quadro da planta (x, y)."""

    def __init__(self, ret):
        self.ret = ret
        x0, y0, x1, y1 = ret
        self.horizontal = (x1 - x0) >= (y1 - y0)
        self.L = (x1 - x0) if self.horizontal else (y1 - y0)
        self.S = (y1 - y0) if self.horizontal else (x1 - x0)

    def xy(self, u, v):
        x0, y0, _, _ = self.ret
        return (round(x0 + u, 2), round(y0 + v, 2)) if self.horizontal else (round(x0 + v, 2), round(y0 + u, 2))

    def caixa(self, u0, v0, u1, v1):
        a, b = self.xy(u0, v0), self.xy(u1, v1)
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]

    def faixas(self, salao):
        """(lado A, corredor, lado B): intervalos em v. salao: o lado A fica inteiro para o salão."""
        S = self.S
        c = CORREDOR_LARGO_M if S >= 16 else CORREDOR_M
        if S < 6.5:                                # uma fileira de salas, corredor encostado na parede do lado A
            return None, (0.0, c), (c, S)
        if salao:
            prof_b = min(6.0, (S - c) / 2.0)
            return (0.0, S - c - prof_b), (S - c - prof_b, S - prof_b), (S - prof_b, S)
        meio = S / 2.0
        prof = min((S - c) / 2.0, PROFUNDIDADE_MAX_M)
        return (meio - c / 2.0 - prof, meio - c / 2.0), (meio - c / 2.0, meio + c / 2.0), (meio + c / 2.0, meio + c / 2.0 + prof)


class Fila:
    """Salas pedidas para um andar, com os nomes dados só quando a sala é desenhada (a numeração não pula)."""

    def __init__(self, reais, modelo, fixos, contador):
        self.itens = list(reais) + [{'rotulo': n, 'sala': '', 'uso': u, 'largura': l, 'real': False} for n, u, l in fixos]
        self.ciclo, self.k, self.contador = modelo['ciclo'], 0, contador

    def _do_ciclo(self):
        nome, uso, largura = self.ciclo[self.k % len(self.ciclo)]
        self.k += 1
        return {'modelo': nome, 'sala': '', 'uso': uso, 'largura': largura, 'real': False}

    def espiar(self):
        if not self.itens:
            self.itens.append(self._do_ciclo())
        return self.itens[0]

    def tirar(self):
        p = self.espiar()
        self.itens.pop(0)
        if 'modelo' in p:
            base = p['modelo'].split(' {n}')[0]
            n = self.contador.get(base, 0) + 1
            while base == 'Sala' and n in self.contador['_usados']:
                n += 1
            self.contador[base] = n
            p = dict(p, rotulo=p['modelo'].replace('{n}', str(n)))
            p.pop('modelo')
        return p

    def reais_sobrando(self):
        return [p for p in self.itens if p.get('real')]


def _dividir(inicio, fim, fila):
    """Divide [inicio, fim] em salas com as larguras pedidas; a sobra pequena vai para a última sala."""
    saida = []
    u = inicio
    while fim - u >= SALA_MIN_M:
        p = fila.espiar()
        largura = min(p['largura'], fim - u)
        if saida and largura < max(SALA_MIN_M, p['largura'] * 0.55):
            break                                  # não cabe a próxima: a última sala vai até o fim
        if fim - (u + largura) < SALA_MIN_M:      # sobra pequena: a sala vai até o fim
            largura = fim - u
        p = fila.tirar()
        saida.append(dict(p, u0=round(u, 2), u1=round(u + largura, 2)))
        u += largura
    if saida and fim - u > 0.01:
        saida[-1]['u1'] = round(fim, 2)
    return saida


class Gerador:
    """Monta os elementos de todos os andares de um prédio."""

    def __init__(self, b, loc, salas=None, qrs=None):
        self.b, self.loc = b, loc
        self.georef = interior.georef_novo(loc)
        self.contorno = interior.contorno_plano(loc, self.georef)
        self.salas = salas if salas is not None else list(interior.salas_do_predio(b, loc.chave).values())
        self.qrs = qrs if qrs is not None else interior.qrs_do_predio(b, loc.chave)
        self.perfil = perfil(loc)
        self.n_andares, self.fonte_andares, self.andares_sugeridos = andares(b, loc, self.salas)
        self.rets = alas(self.contorno)
        self.contagem = {'salas_reais': 0, 'salas_reais_fora': 0, 'salas': 0}
        self._ids = {}

    # ------------------------------------------------------------------ utilidades
    def _id(self, andar, prefixo):
        k = (andar, prefixo)
        self._ids[k] = self._ids.get(k, 0) + 1
        return '%s%d' % (prefixo, self._ids[k])

    def _salas_reais(self):
        """{andar: [pedido]} das salas do cadastro, na ordem do número; sem andar vai para o térreo."""
        por_andar = {}
        for s in sorted(self.salas, key=lambda s: (interior.texto_ordem(s.get('numero') or ''), interior.texto_ordem(s['nome']), s['chave'])):
            a = s.get('andar')
            a = 0 if a is None else max(0, min(int(a), self.n_andares - 1))
            base_uso = USO_DO_TIPO.get(s.get('tipo'), 'aula')          # a largura segue a regra da rodada 5
            # rodada 6: o uso da tabela comum, afinado pelo nome ("Coordenação de ...", "Laboratório de Informática")
            uso = interior.uso_pelo_nome(s.get('nome') or '', interior.USO_DO_TIPO.get(s.get('tipo'), 'aula'))
            por_andar.setdefault(a, []).append({'rotulo': '', 'sala': s['chave'], 'uso': uso, 'largura': 7.0 if base_uso == 'aula' else 5.0,
                                                'real': True})
        return por_andar

    def _numeros_usados(self):
        usados = set()
        for s in self.salas:
            m = re.search(r'(\d+)', s.get('numero') or s['nome'] or '')
            if m:
                usados.add(int(m.group(1)))
        return usados

    def _vias_xy(self):
        grafo = self.b.grafo if self.b.tem_osm else None
        coords = getattr(grafo, 'coords', None) or {}
        cache = _CACHE_VIAS.get(id(grafo))
        if cache is None or cache[0] is not grafo:
            cache = (grafo, [geo.xy(c) for c in coords.values()])
            _CACHE_VIAS.clear()
            _CACHE_VIAS[id(grafo)] = cache
        return cache[1]

    def _mais_perto_do_caminho(self, candidatos):
        """Índice do candidato (x, y) do plano mais perto de uma via a pé do OSM (a entrada principal)."""
        vias = self._vias_xy()
        if not vias:
            return 0
        melhor = None
        for k, (x, y) in enumerate(candidatos):
            m = self.georef.mundo(x, y)
            d = min((m[0] - v[0]) ** 2 + (m[1] - v[1]) ** 2 for v in vias)
            if melhor is None or d < melhor[0] - 0.01:
                melhor = (d, k)
        return melhor[1]

    def _saida(self, ala, u, v, sentido, outras):
        """Ponta do corredor andando no eixo u a partir de (u, v): na parede de fora (e True), ou antes de outra ala
        (e False). Nunca passa por dentro de outra ala."""
        p0 = ala.xy(u, v)
        dx, dy = (sentido, 0.0) if ala.horizontal else (0.0, sentido)
        recuo = 1.0                                # o raio sai de 1 m para dentro da ala (a parede pode estar a 0,04 m da ponta)
        pi = (p0[0] - dx * recuo, p0[1] - dy * recuo)
        alcance = ENTRADA_ALCANCE_M + recuo
        p1 = (pi[0] + dx * alcance, pi[1] + dy * alcance)
        parede = None
        for anel in self.contorno:
            for a, c in zip(anel, anel[1:] + anel[:1]):
                cruz = ig.interseccao(pi, p1, tuple(a), tuple(c))
                if cruz is not None and cruz[0] * alcance > 0.2:
                    t = cruz[0] * alcance
                    parede = t if parede is None else min(parede, t)
        limite = alcance
        t = recuo
        while t <= limite:                        # para antes de entrar em outra ala
            q = (pi[0] + dx * t, pi[1] + dy * t)
            if any(_dentro_ret(q, r, -0.05) for r in outras):
                limite = max(recuo, t - 0.4)
                break
            t += 0.25
        if parede is not None and parede <= limite + 0.01:
            t = max(recuo - 0.4, parede - 0.1)
            return (round(pi[0] + dx * t, 2), round(pi[1] + dy * t, 2)), True
        return p0, False

    def _nucleo(self, ala, A):
        """Peças junto da escada: (lado B, lado A, largura) com (tipo, nome, largura) cada; ou None se não couber."""
        banheiros = [('banheiro', 'Feminino', BANHEIRO_M), ('banheiro', 'Masculino', BANHEIRO_M), ('banheiro', 'Acessível', BANHEIRO_ACESSIVEL_M)]
        verticais = [('escada', 'Escada', ESCADA_M), ('elevador', 'Elevador', ELEVADOR_M)] if self.n_andares > 1 else []
        opcoes = [(verticais + banheiros, [])]
        if A:
            opcoes.append((verticais, banheiros))                         # banheiros em frente, do outro lado do corredor
        opcoes.append((verticais + [banheiros[-1]], []))                  # prédio pequeno: só o banheiro acessível
        for lado_b, lado_a in opcoes:
            largura = max(sum(p[2] for p in lado_b), sum(p[2] for p in lado_a))
            if ala.L >= largura + 2 * SALA_MIN_M or (not verticais and ala.L >= largura + SALA_MIN_M):
                return lado_b, lado_a, largura
        return None

    # ------------------------------------------------------------------ uma ala num andar
    def _ala(self, ala, andar, principal, fila, els, nucleo, ret_outras):
        salao = 'salao' in NOMES[self.perfil] and principal
        A, C, B = ala.faixas(salao)
        vc = (C[0] + C[1]) / 2.0
        (ini, ok_ini), (fim, ok_fim) = self._saida(ala, 0.0, vc, -1, ret_outras), self._saida(ala, ala.L, vc, 1, ret_outras)
        if not (ok_ini or ok_fim):
            return False                           # ala sem saída para fora: fica sem salas (nada inacessível)
        els.append({'id': self._id(andar, 'c'), 'tipo': 'corredor', 'pontos': [list(ini), list(fim)], 'sugerido': True})
        if andar == 0:
            pontas = [p for p, ok in ((ini, ok_ini), (fim, ok_fim)) if ok]
            k = self._mais_perto_do_caminho(pontas)
            for i, p in enumerate(pontas):
                if not principal and i != k:
                    continue                      # ala extra: uma entrada só, do lado do caminho
                els.append({'id': self._id(andar, 'e'), 'tipo': 'entrada', 'ponto': list(p), 'sugerido': True,
                            'rotulo': ('Entrada principal' if principal else 'Entrada') if i == k else 'Entrada lateral',
                            'acessivel': True if i == k else None, 'principal': bool(i == k and principal)})
        livres = {'B': [(0.0, ala.L)], 'A': [(0.0, ala.L)] if A else []}
        if principal and nucleo is not None:
            u0, (lado_b, lado_a, largura) = nucleo
            for lado, pecas, faixa in (('B', lado_b, B), ('A', lado_a, A)):
                if not pecas:
                    continue
                u = u0
                for tipo, nome, larg in pecas:
                    self._peca(ala, andar, faixa, tipo, nome, u, u + larg, els, lado)
                    u += larg
                livres[lado] = [(0.0, u0), (u, ala.L)]
        for lado, faixa in (('B', B), ('A', A)):
            if not faixa:
                continue
            if salao and lado == 'A':
                nome, uso = NOMES[self.perfil]['salao']
                self._sala(ala, andar, faixa, lado, 0.0, ala.L, {'rotulo': nome, 'sala': '', 'uso': uso, 'real': False}, els)
                continue
            for u_ini, u_fim in livres[lado]:
                for p in _dividir(u_ini, u_fim, fila):
                    self._sala(ala, andar, faixa, lado, p['u0'], p['u1'], p, els)
        return True

    def _sala(self, ala, andar, faixa, lado, u0, u1, p, els):
        v0, v1 = faixa
        e = {'id': self._id(andar, 's'), 'tipo': 'sala', 'pontos': ala.caixa(u0, v0, u1, v1), 'rotulo': p['rotulo'], 'sala': p['sala'],
             'uso': p['uso'], 'sugerido': True}
        els.append(e)
        self.contagem['salas'] += 1
        if p.get('real'):
            self.contagem['salas_reais'] += 1
        parede = v1 if lado == 'A' else v0          # parede da sala que dá para o corredor
        largura, meio = u1 - u0, (u0 + u1) / 2.0
        # porta perto da ponta da sala mais perto do meio do prédio (como nas salas de aula), longe dos cantos
        u_porta = meio if largura < 5 else (u0 + 1.4 if meio > ala.L / 2 else u1 - 1.4)
        els.append({'id': self._id(andar, 'p'), 'tipo': 'porta', 'ponto': list(ala.xy(u_porta, parede)), 'sugerido': True})

    def _peca(self, ala, andar, faixa, tipo, nome, u0, u1, els, lado):
        """Escada, elevador ou banheiro: o espaço desenhado e o ponto do serviço no corredor, na frente dele."""
        v0, v1 = faixa
        parede = v1 if lado == 'A' else v0
        no_corredor = parede + (0.45 if lado == 'A' else -0.45)
        meio = (u0 + u1) / 2.0
        if tipo == 'banheiro':
            els.append({'id': self._id(andar, 's'), 'tipo': 'sala', 'pontos': ala.caixa(u0, v0, u1, v1), 'rotulo': nome, 'sala': '',
                        'uso': 'banheiro', 'sugerido': True})
            els.append({'id': self._id(andar, 'p'), 'tipo': 'porta', 'ponto': list(ala.xy(meio, parede)), 'sugerido': True})
            els.append({'id': self._id(andar, 'b'), 'tipo': 'banheiro', 'ponto': list(ala.xy(meio, no_corredor)),
                        'rotulo': 'Banheiro %s' % nome.lower(), 'acessivel': True if nome == 'Acessível' else None, 'sugerido': True})
            return
        els.append({'id': self._id(andar, 's'), 'tipo': 'sala', 'pontos': ala.caixa(u0, v0, u1, v1), 'rotulo': nome, 'sala': '',
                    'uso': 'circulacao', 'sugerido': True})
        els.append({'id': 'es1' if tipo == 'escada' else 'el1', 'tipo': tipo, 'ponto': list(ala.xy(meio, no_corredor)),
                    'grupo': nome, 'sugerido': True})

    # ------------------------------------------------------------------ QR codes (âncoras de "você está aqui")
    def _qrs(self, por_andar):
        for codigo in sorted(self.qrs):
            q = self.qrs[codigo]
            if q.get('status') != 'ativo':
                continue                           # só a placa instalada vira âncora
            alvo, andar = None, 0
            if q['alvo_tipo'] == 'local':
                els = por_andar.get(0, [])
                ent = next((e for e in els if e['tipo'] == 'entrada' and e.get('principal')), None) or \
                    next((e for e in els if e['tipo'] == 'entrada'), None)
                if ent is not None:
                    alvo = self._no_corredor(els, ent['ponto'], 1.2)
            else:
                for andar, els in sorted(por_andar.items()):
                    sala = next((e for e in els if e['tipo'] == 'sala' and e.get('sala') == q['alvo_chave']), None)
                    if sala is None:
                        continue
                    poli = [tuple(p) for p in sala['pontos']]
                    porta = min((e for e in els if e['tipo'] == 'porta'), key=lambda e: ig.distancia_ao_contorno(tuple(e['ponto']), poli),
                                default=None)
                    if porta is not None:
                        alvo = self._no_corredor(els, porta['ponto'], 0.8)
                    break
            if alvo is not None:
                por_andar.setdefault(andar, []).append({'id': self._id(andar, 'q'), 'tipo': 'qr', 'ponto': alvo, 'codigo': codigo,
                                                        'sugerido': True})

    def _no_corredor(self, els, ponto, recuo):
        """Ponto no corredor ao lado de 'ponto' (a placa na parede, junto da porta ou da entrada)."""
        melhor = None
        for c in els:
            if c['tipo'] != 'corredor':
                continue
            for a, b in zip(c['pontos'], c['pontos'][1:]):
                d, t, q = ig.projetar(tuple(ponto), tuple(a), tuple(b))
                if melhor is None or d < melhor[0]:
                    melhor = (d, t, q, a, b)
        if melhor is None:
            return list(ponto)
        _, t, q, a, b = melhor
        comp = ig.distancia(tuple(a), tuple(b)) or 1.0
        ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
        lado = 1.0 if t < 0.5 else -1.0            # anda para dentro do prédio
        return [round(q[0] + ux * recuo * lado, 2), round(q[1] + uy * recuo * lado, 2)]

    # ------------------------------------------------------------------ tudo
    def gerar(self):
        """{andar: [elementos]}. Vazio quando o contorno não comporta nem uma ala."""
        if not self.rets:
            return {}
        reais = self._salas_reais()
        contador = {'_usados': self._numeros_usados()}
        principal = Ala(self.rets[0])
        A, _, _ = principal.faixas('salao' in NOMES[self.perfil])
        nucleo = None
        pecas = self._nucleo(principal, A)
        if self.n_andares > 1 and pecas is None:
            self.n_andares, self.fonte_andares = 1, 'sugestão: prédio curto demais para a escada'
            pecas = self._nucleo(principal, A)
        if pecas is not None:
            u0 = max(0.0, principal.L / 2.0 - pecas[2] / 2.0)
            nucleo = (round(round(u0 / GRADE_M) * GRADE_M, 2), pecas)
        modelo = NOMES[self.perfil]
        por_andar = {}
        for andar in range(self.n_andares):
            fixos = list(modelo['fixos'])
            if self.perfil == 'ensino' and self.n_andares > 1:
                fixos = fixos[:1] if andar == 0 else fixos[1:]
            fila = Fila(reais.get(andar, []), modelo, fixos, contador)
            els = []
            outras = [r for r in self.rets[1:]]
            if not self._ala(principal, andar, True, fila, els, nucleo, outras):
                if andar == 0:
                    return {}
                break
            if andar == 0:                         # alas extras só no térreo (sem escada até elas)
                for k, ret in enumerate(self.rets[1:], start=1):
                    self._ala(Ala(ret), andar, False, fila, els, None, [r for i, r in enumerate(self.rets) if i != k])
            self.contagem['salas_reais_fora'] += len(fila.reais_sobrando())
            por_andar[andar] = els
        self._qrs(por_andar)
        return por_andar


_CACHE_VIAS = {}


def gerar(b, loc, salas=None, qrs=None):
    """{andar: [elementos]} da planta sugerida do prédio (pode ser vazio)."""
    return Gerador(b, loc, salas, qrs).gerar()


# =============================================================================================== blocos do NURCA sem prédio
def sugestoes_nurca(b):
    """{bloco: {'local', 'motivo'}} só dos blocos que não têm prédio (nem pela equipe nem pela ligação automática)."""
    vinc = dict(cadastro.vinculos())
    saida = {}
    for chave, (alvo, motivo) in sorted(SUGESTOES_NURCA.items()):
        if chave not in b.blocos_nurca or chave in vinc:
            continue
        loc, _, _ = cadastro.local_do_bloco(b, chave, vinc)
        destino = b.local(alvo)
        if loc is not None or destino is None or destino.tipo != 'predio':
            continue
        saida[chave] = {'local': destino.chave, 'motivo': motivo}
    return saida


def gravar_sugestoes_nurca(b):
    """Só no banco da demonstração. Devolve quantas sugestões gravou (0 se já havia)."""
    import db
    if db.ler_config(CHAVE_CONFIG_NURCA, ''):
        return 0
    sug = sugestoes_nurca(b)
    db.gravar_config(CHAVE_CONFIG_NURCA, json.dumps(sug, ensure_ascii=False, sort_keys=True))
    return len(sug)


# =============================================================================================== gravação
def validar_tudo(b, loc, por_andar):
    """Valida cada andar pelo interior.validar (o mesmo do editor). Devolve {andar: dados limpos}."""
    georef = interior.georef_novo(loc)
    salas = set(interior.salas_do_predio(b, loc.chave))
    qrs = interior.qrs_do_predio(b, loc.chave)
    return {a: interior.validar({'elementos': els}, georef, salas, qrs) for a, els in por_andar.items() if els}


def publicar_demo(b, loc, quem_desenha, quem_publica, por_andar=None, como=None):
    """Grava, envia e publica a sugestão de cada andar (fluxo normal). Devolve {andar: linha publicada}."""
    por_andar = por_andar if por_andar is not None else gerar(b, loc)
    saida = {}
    for andar, dados in sorted(validar_tudo(b, loc, por_andar).items()):
        if como:
            como('equipe')
        linha = interior.salvar(loc, andar, dados, nota=NOTA, fonte=FONTE, quem=quem_desenha)
        interior.enviar(linha, quem_desenha)
        if como:
            como('admin')
        interior.publicar(interior.planta_por_id(linha['id']), quem_publica)
        saida[andar] = interior.planta_por_id(linha['id'])
    return saida


FONTE_RASCUNHO = 'Sugestão do app · conferir no levantamento em campo'


def motivo_sem_sugestao(loc, resumo=None):
    """Por que a equipe não pode começar este prédio pela sugestão ('' quando pode). Para a equipe vale também o prédio
    sem nome no mapa (ela sabe qual é); só o prédio sem planta nenhuma (os andares novos precisam da mesma escada)."""
    motivo = motivo_fora(loc, exigir_nome=False)
    if motivo:
        return motivo
    if resumo is None:
        resumo = interior.resumo()
    if resumo.get(loc.chave):
        return 'o prédio já tem planta'
    return ''


def candidatos(b, resumo=None):
    """Prédios que a equipe pode começar pela sugestão, os com nome primeiro."""
    resumo = interior.resumo() if resumo is None else resumo
    ocultos = cadastro.locais_ocultos()
    saida = [l for l in interior.predios_elegiveis(b) if l.chave not in ocultos and not motivo_sem_sugestao(l, resumo)]
    return sorted(saida, key=lambda l: (l.sem_nome, l.codigo == '', l.codigo, l.nome))


def rascunho(b, loc, quem):
    """"Começar pela sugestão" da equipe: rascunho de cada andar do prédio sem planta. Nunca publica: segue o fluxo de
    sempre (enviar para revisão, a coordenação publica). Devolve a lista de andares criados."""
    import db
    feitos = []
    for andar, dados in sorted(validar_tudo(b, loc, gerar(b, loc)).items()):
        if db.um("SELECT 1 FROM planta WHERE local_chave = ? AND andar = ? AND situacao IN ('rascunho', 'em_revisao', 'publicada')",
                 (loc.chave, andar)):
            continue
        interior.salvar(loc, andar, dados, nota='começou pela sugestão do app; conferir no levantamento', fonte=FONTE_RASCUNHO, quem=quem)
        feitos.append(andar)
    return feitos


def eh_sugerida(dados):
    """A planta tem peças sugeridas (o selo "Planta sugerida" aparece)."""
    return any(e.get('sugerido') for e in (dados or {}).get('elementos', ()))
