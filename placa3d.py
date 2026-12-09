"""Placa 3D do QR code (pacote C, Acervo): STL binário em milímetros para imprimir no makerspace da LASI.

Peças, todas num arquivo só (a troca de filamento na altura do topo da base dá o contraste):
- base de cantos arredondados (NBR 9050, 5.4.1 e: sem cantos vivos) com dois furos opcionais para parafuso;
- QR code em relevo: módulo de 2 mm ou mais e zona de silêncio de 4 módulos (base lisa em volta);
- nome do lugar em letras em relevo, caixa alta e sem serifa (NBR 9050, 5.2.9.1.3 e 5.2.9.2.2: altura de 15 a 50 mm,
  relevo de 0,8 a 1,2 mm, espaço entre letras de pelo menos 1/5 da altura, 8 mm entre linhas);
- o mesmo nome em Braille grau 1 abaixo das letras, alinhado à esquerda com elas (NBR 9050, 5.2.9.2.4; braille.py).
Módulos escuros vizinhos viram uma caixa só (retângulos máximos), para a malha ficar pequena. A base é uma casca
fechada (cada aresta em exatamente dois triângulos); cada relevo é outra casca fechada que entra 0,2 mm na base,
e o fatiador junta as peças.
"""
import math
import re
import struct

import segno

import braille

OPCOES_MODULO = (2.0, 2.5, 3.0)       # mm por módulo do QR code (mínimo 2 mm)
OPCOES_LETRA = (15, 20, 25)           # mm, altura das maiúsculas
ZONA_SILENCIO = 4                     # módulos
ESPESSURA_BASE = 3.0
RELEVO = 1.0                          # letras e QR (NBR 9050: 0,8 a 1,2 mm)
ENTERRADO = 0.2                       # quanto cada relevo entra na base
RAIO_CANTO = 3.0
FURO_DIAMETRO = 4.5                   # parafuso de 4 mm
FURO_CENTRO = 8.0                     # do centro do furo às bordas de cima e do lado
FURO_QUADRO = 4.0                     # meia largura do quadro em volta do furo (malha da base)
MARGEM = 6.0
LARGURA_MAXIMA = 200.0                # cabe na mesa de 220 mm das impressoras comuns
DISTANCIA_LINHAS = 8.0                # NBR 9050, 5.2.9.2.2 e
ESPACO_TEXTO_BRAILLE = 8.0
SEGMENTOS_CANTO = 6
SEGMENTOS_FURO = 16                   # múltiplo de 8: os cantos do quadro coincidem com raios da malha
SEGMENTOS_PONTO = 12
DENSIDADE_PLA = 1.24                  # g/cm³
PREENCHIMENTO_EFETIVO = 0.63          # premissa: 4 camadas em cima e embaixo de 0,2 mm, 20% de preenchimento numa base de 3 mm
GRAMAS_POR_HORA = 12.0                # premissa de velocidade de uma impressora FDM comum com bico de 0,4 mm
MINUTOS_EXTRAS = 10                   # premissa: aquecimento e troca de filamento
PRECO_PLA_KG = 113.90                 # Voolt3D PLA 1 kg 1,75 mm na Amazon.com.br, consulta de 06/12/2026
FONTE_PRECO_PLA = 'https://www.amazon.com.br/Filamento-PLA-Azul-1kg-Impressora/dp/B09HMYG69F'


class ErroPlaca(ValueError):
    """Texto ou opção que não cabe na placa; a mensagem vai para a tela."""


# --------------------------------------------------------------------------------------------- letras em relevo
# Fonte de traços retos (cantos chanfrados no lugar das curvas), sem serifa. Grade: altura 6, largura indicada.
FONTE = {
    'A': (4, [[(0, 0), (2, 6), (4, 0)], [(0.7, 2.1), (3.3, 2.1)]]),
    'B': (4, [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (0, 0)]]),
    'C': (4, [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]]),
    'D': (4, [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]]),
    'E': (4, [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]]),
    'F': (4, [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]]),
    'G': (4, [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2, 3)]]),
    'H': (4, [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]]),
    'I': (0, [[(0, 0), (0, 6)]]),
    'J': (4, [[(4, 6), (4, 1), (3, 0), (1, 0), (0, 1)]]),
    'K': (4, [[(0, 0), (0, 6)], [(4, 6), (0, 2)], [(1.4, 3.4), (4, 0)]]),
    'L': (4, [[(0, 6), (0, 0), (4, 0)]]),
    'M': (5, [[(0, 0), (0, 6), (2.5, 2.5), (5, 6), (5, 0)]]),
    'N': (4, [[(0, 0), (0, 6), (4, 0), (4, 6)]]),
    'O': (4, [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]]),
    'P': (4, [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]]),
    'Q': (4, [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)], [(2.6, 1.6), (4.3, -0.5)]]),
    'R': (4, [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]]),
    'S': (4, [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]]),
    'T': (4, [[(0, 6), (4, 6)], [(2, 6), (2, 0)]]),
    'U': (4, [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]]),
    'V': (4, [[(0, 6), (2, 0), (4, 6)]]),
    'W': (5, [[(0, 6), (1.25, 0), (2.5, 4), (3.75, 0), (5, 6)]]),
    'X': (4, [[(0, 0), (4, 6)], [(0, 6), (4, 0)]]),
    'Y': (4, [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]]),
    'Z': (4, [[(0, 6), (4, 6), (0, 0), (4, 0)]]),
    '0': (3, [[(1, 0), (0, 1), (0, 5), (1, 6), (2, 6), (3, 5), (3, 1), (2, 0), (1, 0)]]),
    '1': (2.4, [[(0, 4.8), (1.2, 6), (1.2, 0)], [(0, 0), (2.4, 0)]]),
    '2': (4, [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)]]),
    '3': (4, [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1.5, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]]),
    '4': (4, [[(3, 0), (3, 6), (0, 2), (4, 2)]]),
    '5': (4, [[(4, 6), (0, 6), (0, 3.5), (3, 3.5), (4, 2.5), (4, 1), (3, 0), (1, 0), (0, 1)]]),
    '6': (4, [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.5), (3, 3.5), (0, 3.5)]]),
    '7': (4, [[(0, 6), (4, 6), (1.5, 0)]]),
    '8': (4, [[(1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1),
               (4, 2), (3, 3)]]),
    '9': (4, [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 3.5), (1, 2.5), (4, 2.5)]]),
    '-': (2.5, [[(0, 3), (2.5, 3)]]),
    '.': (0, [[(0, 0), (0, 0)]]),
    '/': (3, [[(0, 0), (3, 6)]]),
}
ACENTUADAS = {'Á': ('A', 'agudo'), 'À': ('A', 'grave'), 'Â': ('A', 'circunflexo'), 'Ã': ('A', 'til'), 'É': ('E', 'agudo'),
              'Ê': ('E', 'circunflexo'), 'Í': ('I', 'agudo'), 'Ó': ('O', 'agudo'), 'Ô': ('O', 'circunflexo'), 'Õ': ('O', 'til'),
              'Ú': ('U', 'agudo'), 'Ü': ('U', 'trema'), 'Ç': ('C', 'cedilha')}


def _marca(tipo, cx):
    if tipo == 'agudo':
        return [[(cx - 0.6, 7.0), (cx + 0.8, 8.2)]]
    if tipo == 'grave':
        return [[(cx + 0.6, 7.0), (cx - 0.8, 8.2)]]
    if tipo == 'circunflexo':
        return [[(cx - 1.3, 7.0), (cx, 8.2), (cx + 1.3, 7.0)]]
    if tipo == 'til':
        return [[(cx - 1.6, 7.2), (cx - 0.8, 8.0), (cx + 0.8, 7.2), (cx + 1.6, 8.0)]]
    if tipo == 'trema':
        return [[(cx - 1.0, 7.6), (cx - 1.0, 7.6)], [(cx + 1.0, 7.6), (cx + 1.0, 7.6)]]
    return [[(cx, 0), (cx, -1.3)]]                      # cedilha


def glifo(c):
    """(largura na grade, traços, tem acento em cima, desce da linha de base) ou None."""
    if c in FONTE:
        largura, tracos = FONTE[c]
        return largura, tracos, False, c == 'Q'
    if c in ACENTUADAS:
        base_c, tipo = ACENTUADAS[c]
        largura, tracos = FONTE[base_c]
        return largura, tracos + _marca(tipo, largura / 2), tipo != 'cedilha', tipo == 'cedilha'
    return None


class Letreiro:
    """Medidas das letras em relevo para uma altura de maiúscula."""

    def __init__(self, altura):
        self.altura = float(altura)
        self.u = self.altura / 6.0
        self.traco = 0.8 * self.u
        self.espaco = self.altura / 4.0             # entre letras (NBR 9050: no mínimo 1/5 da altura)
        self.palavra = 2.5 * self.u

    def largura(self, texto):
        x, ultimo = 0.0, False
        for c in texto:
            if c == ' ':
                x += self.palavra
                ultimo = False
                continue
            g = glifo(c)
            if g is None:
                continue
            x += g[0] * self.u + self.traco + self.espaco
            ultimo = True
        return max(0.0, x - (self.espaco if ultimo else 0.0))

    def extensao(self, texto):
        """(quanto sobe acima da base da linha, quanto desce abaixo dela), em mm, incluindo meio traço."""
        acento = any((glifo(c) or (0, [], False, False))[2] for c in texto)
        desce = any((glifo(c) or (0, [], False, False))[3] for c in texto)
        topo = (8.2 if acento else 6.0) * self.u + self.traco / 2
        fundo = (1.3 if desce else 0.0) * self.u + self.traco / 2
        return topo, fundo

    def segmentos(self, texto, x0, y_base):
        """(segmentos (p, q) dos traços, juntas) em mm, com a linha começando em x0. As juntas são os vértices
        dos traços (cada um vira um octógono: junta e ponta arredondadas, sem quina viva)."""
        saida, juntas = [], []
        x = x0
        for c in texto:
            if c == ' ':
                x += self.palavra
                continue
            g = glifo(c)
            if g is None:
                continue
            largura, tracos = g[0], g[1]
            ox = x + self.traco / 2
            vistos = set()
            for linha in tracos:
                pts = [(ox + px * self.u, y_base + py * self.u) for px, py in linha]
                saida += [(p, q) for p, q in zip(pts, pts[1:]) if p != q]
                for p in pts:
                    if p not in vistos:
                        vistos.add(p)
                        juntas.append(p)
            x += largura * self.u + self.traco + self.espaco
        return saida, juntas


def sem_suporte(texto):
    """Caracteres que a fonte das letras em relevo não tem."""
    return sorted({c for c in texto.upper() if c != ' ' and glifo(c) is None})


def retangulo_traco(p, q, largura):
    """Quatro cantos (anti-horário) do traço de p a q, de pontas retas (as juntas octogonais cobrem as pontas)."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    comprimento = math.hypot(dx, dy)
    m = largura / 2
    ux, uy = dx / comprimento, dy / comprimento
    nx, ny = -uy, ux
    return [(x0 - nx * m, y0 - ny * m), (x1 - nx * m, y1 - ny * m), (x1 + nx * m, y1 + ny * m), (x0 + nx * m, y0 + ny * m)]


def octogono(p, largura):
    """Octógono (anti-horário) com as faces a meia largura do centro: junta e ponta do traço."""
    raio = largura / 2 / math.cos(math.pi / 8)
    return [(p[0] + raio * math.cos(math.pi / 8 + k * math.pi / 4), p[1] + raio * math.sin(math.pi / 8 + k * math.pi / 4))
            for k in range(8)]


# --------------------------------------------------------------------------------------------- QR code
def matriz_qr(texto):
    """Matriz do QR code (lista de linhas de booleanos, sem a zona de silêncio). Nível M, reforçado se couber."""
    codigo = segno.make(texto, error='m', boost_error=True)
    return [[bool(v) for v in linha] for linha in codigo.matrix_iter(scale=1, border=0)], codigo


def retangulos(matriz):
    """Junta módulos escuros vizinhos em retângulos máximos (gulosos): [(linha0, coluna0, linha1, coluna1)], inclusivos."""
    n_lin = len(matriz)
    n_col = len(matriz[0]) if n_lin else 0
    usado = [[False] * n_col for _ in range(n_lin)]
    saida = []
    for i in range(n_lin):
        for j in range(n_col):
            if not matriz[i][j] or usado[i][j]:
                continue
            k = j
            while k + 1 < n_col and matriz[i][k + 1] and not usado[i][k + 1]:
                k += 1
            m = i
            while m + 1 < n_lin and all(matriz[m + 1][x] and not usado[m + 1][x] for x in range(j, k + 1)):
                m += 1
            for a in range(i, m + 1):
                for b in range(j, k + 1):
                    usado[a][b] = True
            saida.append((i, j, m, k))
    return saida


# --------------------------------------------------------------------------------------------- malha
class Malha:
    """Triângulos (sentido anti-horário visto de fora) e escrita em STL binário."""

    def __init__(self):
        self.triangulos = []

    def tri(self, a, b, c):
        self.triangulos.append((a, b, c))

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(a, c, d)

    def prisma(self, poligono, z0, z1, centro=None):
        """Polígono convexo anti-horário extrudado de z0 a z1. Com centro, topo e fundo saem em leque a partir dele
        (serve para polígonos com pontos alinhados nas bordas)."""
        n = len(poligono)
        if centro is None:
            for i in range(1, n - 1):
                a, b, c = poligono[0], poligono[i], poligono[i + 1]
                self.tri((a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1))
                self.tri((a[0], a[1], z0), (c[0], c[1], z0), (b[0], b[1], z0))
        else:
            self.leque(poligono, centro, z1, para_cima=True)
            self.leque(poligono, centro, z0, para_cima=False)
        for i in range(n):
            a, b = poligono[i], poligono[(i + 1) % n]
            self.quad((a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1))

    def leque(self, poligono, centro, z, para_cima=True):
        c = (centro[0], centro[1], z)
        n = len(poligono)
        for i in range(n):
            a, b = poligono[i], poligono[(i + 1) % n]
            if para_cima:
                self.tri(c, (a[0], a[1], z), (b[0], b[1], z))
            else:
                self.tri(c, (b[0], b[1], z), (a[0], a[1], z))

    def calota(self, cx, cy, z_base, diametro, altura, enterrado=ENTERRADO, segmentos=SEGMENTOS_PONTO, aneis=3):
        """Ponto Braille: calota esférica sobre a base, com uma saia que entra na base."""
        r = diametro / 2
        raio = (r * r + altura * altura) / (2 * altura)
        zc = z_base + altura - raio
        teta_max = math.asin(r / raio)
        angulos = [2 * math.pi * j / segmentos for j in range(segmentos)]
        topo = (cx, cy, z_base + altura)
        lista_aneis = []
        for k in range(1, aneis + 1):
            t = teta_max * k / aneis
            rho = raio * math.sin(t)
            z = z_base if k == aneis else zc + raio * math.cos(t)
            lista_aneis.append([(cx + rho * math.cos(a), cy + rho * math.sin(a), z) for a in angulos])
        fundo_z = z_base - enterrado
        lista_aneis.append([(p[0], p[1], fundo_z) for p in lista_aneis[-1]])
        primeiro = lista_aneis[0]
        for j in range(segmentos):
            self.tri(topo, primeiro[j], primeiro[(j + 1) % segmentos])
        for cima, baixo in zip(lista_aneis, lista_aneis[1:]):
            for j in range(segmentos):
                j2 = (j + 1) % segmentos
                self.quad(baixo[j], baixo[j2], cima[j2], cima[j])
        centro = (cx, cy, fundo_z)
        ultimo = lista_aneis[-1]
        for j in range(segmentos):
            self.tri(centro, ultimo[(j + 1) % segmentos], ultimo[j])

    def limites(self):
        xs = [p[0] for t in self.triangulos for p in t]
        ys = [p[1] for t in self.triangulos for p in t]
        zs = [p[2] for t in self.triangulos for p in t]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def stl(self, titulo='Placa LASI UFAC'):
        cabecalho = ('LASI UFAC placa 3D mm ' + re.sub(r'[^ -~]', '?', titulo or ''))[:80].encode('ascii', 'replace').ljust(80, b' ')
        partes = [cabecalho, struct.pack('<I', len(self.triangulos))]
        empacotar = struct.Struct('<12fH').pack
        for a, b, c in self.triangulos:
            n = _normal(a, b, c)
            partes.append(empacotar(n[0], n[1], n[2], a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], 0))
        return b''.join(partes)


def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    m = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return nx / m, ny / m, nz / m


def area_poligono(pontos):
    return sum(pontos[i][0] * pontos[(i + 1) % len(pontos)][1] - pontos[(i + 1) % len(pontos)][0] * pontos[i][1]
               for i in range(len(pontos))) / 2


def _arco(cx, cy, r, a0, a1, n, inicio, fim):
    pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    pts[0], pts[-1] = inicio, fim
    return pts


def _pontos_quadro(cx, cy, a, segmentos):
    """Pontos do quadro (lado 2a) em volta do furo, nas mesmas direções dos pontos do círculo."""
    saida = []
    for k in range(segmentos):
        t = 2 * math.pi * k / segmentos
        dx, dy = math.cos(t), math.sin(t)
        if abs(dx) >= abs(dy):
            x, y = math.copysign(a, dx), a * dy / abs(dx)
        else:
            x, y = a * dx / abs(dy), math.copysign(a, dy)
        x = math.copysign(a, x) if abs(abs(x) - a) < 1e-9 else (0.0 if abs(x) < 1e-12 else x)
        y = math.copysign(a, y) if abs(abs(y) - a) < 1e-9 else (0.0 if abs(y) < 1e-12 else y)
        saida.append((cx + x, cy + y))
    return saida


def base_placa(malha, largura, altura, espessura=ESPESSURA_BASE, furos=True, raio=RAIO_CANTO):
    """Base fechada: contorno de cantos arredondados e, se pedido, dois furos no alto. Devolve a área do topo (mm²)."""
    W, H, r, n = float(largura), float(altura), float(raio), SEGMENTOS_CANTO
    canto_bd = _arco(W - r, r, r, -math.pi / 2, 0, n, (W - r, 0.0), (W, r))
    canto_sd = _arco(W - r, H - r, r, 0, math.pi / 2, n, (W, H - r), (W - r, H))
    canto_se = _arco(r, H - r, r, math.pi / 2, math.pi, n, (r, H), (0.0, H - r))
    canto_be = _arco(r, r, r, math.pi, 3 * math.pi / 2, n, (0.0, r), (r, 0.0))
    if not furos:
        contorno = canto_bd + canto_sd + canto_se + canto_be
        contorno = [p for i, p in enumerate(contorno) if i == 0 or p != contorno[i - 1]]
        if contorno[0] == contorno[-1]:
            contorno.pop()
        malha.prisma(contorno, 0.0, espessura, centro=(W / 2, H / 2))
        return area_poligono(contorno)
    a = FURO_QUADRO
    cy = H - FURO_CENTRO
    y0, y1 = cy - a, cy + a
    centros = [FURO_CENTRO, W - FURO_CENTRO]
    quadros = [_pontos_quadro(cx, cy, a, SEGMENTOS_FURO) for cx in centros]
    circulos = [[(cx + FURO_DIAMETRO / 2 * math.cos(2 * math.pi * k / SEGMENTOS_FURO),
                  cy + FURO_DIAMETRO / 2 * math.sin(2 * math.pi * k / SEGMENTOS_FURO)) for k in range(SEGMENTOS_FURO)]
                for cx in centros]
    oitavo = SEGMENTOS_FURO // 8

    def lado(q, de, ate):
        return [q[k % SEGMENTOS_FURO] for k in range(de, ate + 1)]
    # lados de cada quadro, na ordem do ângulo (anti-horário): k = 0 é o meio do lado direito
    direito = [lado(q, -oitavo, oitavo) for q in quadros]                 # de baixo para cima
    topo = [lado(q, oitavo, 3 * oitavo) for q in quadros]                 # da direita para a esquerda
    esquerdo = [lado(q, 3 * oitavo, 5 * oitavo) for q in quadros]         # de cima para baixo
    baixo = [lado(q, 5 * oitavo, 7 * oitavo) for q in quadros]            # da esquerda para a direita
    # peça de baixo: cantos de baixo, laterais até y0 e a borda y0 da direita para a esquerda (com os pontos dos quadros)
    borda_y0 = [(W, y0)] + baixo[1][::-1] + baixo[0][::-1] + [(0.0, y0)]
    peca_baixo = _sem_repetidos(canto_bd + borda_y0 + canto_be)
    # peça de cima: borda y1 da esquerda para a direita, laterais e cantos de cima
    borda_y1 = [(0.0, y1)] + topo[0][::-1] + topo[1][::-1] + [(W, y1)]
    peca_cima = _sem_repetidos(borda_y1 + canto_sd + canto_se)
    # faixa dos furos: três retângulos (anti-horários) entre os quadros, com os pontos dos lados dos quadros
    ret_esq = _sem_repetidos([(0.0, y0)] + esquerdo[0][::-1] + [(0.0, y1)])
    ret_meio = _sem_repetidos([baixo[0][-1]] + esquerdo[1][::-1] + direito[0][::-1])
    ret_dir = _sem_repetidos([baixo[1][-1], (W, y0), (W, y1)] + direito[1][::-1])
    pecas = [peca_baixo, peca_cima, ret_esq, ret_meio, ret_dir]
    area = 0.0
    for p in pecas:
        cx_p = sum(x for x, _ in p) / len(p)
        cy_p = sum(y for _, y in p) / len(p)
        malha.leque(p, (cx_p, cy_p), espessura, para_cima=True)
        malha.leque(p, (cx_p, cy_p), 0.0, para_cima=False)
        area += area_poligono(p)
    # anel entre o quadro e o furo, em cima e embaixo, e a parede do furo
    for q, c in zip(quadros, circulos):
        for k in range(SEGMENTOS_FURO):
            k2 = (k + 1) % SEGMENTOS_FURO
            s0, s1, c0, c1 = q[k], q[k2], c[k], c[k2]
            malha.tri((s0[0], s0[1], espessura), (s1[0], s1[1], espessura), (c1[0], c1[1], espessura))
            malha.tri((s0[0], s0[1], espessura), (c1[0], c1[1], espessura), (c0[0], c0[1], espessura))
            malha.tri((s0[0], s0[1], 0.0), (c1[0], c1[1], 0.0), (s1[0], s1[1], 0.0))
            malha.tri((s0[0], s0[1], 0.0), (c0[0], c0[1], 0.0), (c1[0], c1[1], 0.0))
            malha.quad((c1[0], c1[1], 0.0), (c0[0], c0[1], 0.0), (c0[0], c0[1], espessura), (c1[0], c1[1], espessura))
        area += area_poligono(q) - area_poligono(c)
    # parede externa
    contorno = _sem_repetidos(canto_bd + [(W, y0), (W, y1)] + canto_sd + canto_se + [(0.0, y1), (0.0, y0)] + canto_be)
    m = len(contorno)
    for i in range(m):
        a_, b_ = contorno[i], contorno[(i + 1) % m]
        malha.quad((a_[0], a_[1], 0.0), (b_[0], b_[1], 0.0), (b_[0], b_[1], espessura), (a_[0], a_[1], espessura))
    return area


def _sem_repetidos(pontos):
    saida = []
    for p in pontos:
        if not saida or p != saida[-1]:
            saida.append(p)
    if len(saida) > 1 and saida[0] == saida[-1]:
        saida.pop()
    return saida


# --------------------------------------------------------------------------------------------- projeto da placa
def quebrar_texto(texto, letreiro, largura_max, max_linhas=3):
    palavras = texto.split()
    linhas, atual = [], ''
    for p in palavras:
        tentativa = (atual + ' ' + p).strip()
        if letreiro.largura(tentativa) <= largura_max:
            atual = tentativa
            continue
        if atual:
            linhas.append(atual)
        if letreiro.largura(p) > largura_max:
            raise ErroPlaca('A palavra "%s" não cabe na largura da placa com letras de %d mm. Use um texto mais curto '
                            'ou letras menores.' % (p, letreiro.altura))
        atual = p
    if atual:
        linhas.append(atual)
    if len(linhas) > max_linhas:
        raise ErroPlaca('O texto precisa de %d linhas e a placa aceita até %d. Use um texto mais curto (o código da sala, '
                        'por exemplo) ou letras menores.' % (len(linhas), max_linhas))
    return linhas


def projetar(url, texto, modulo=2.0, letra=15, furos=True):
    """Calcula a placa inteira. Devolve um dicionário com a malha, as peças para a prévia e os números."""
    if modulo not in OPCOES_MODULO:
        raise ErroPlaca('Módulo do QR code fora das opções.')
    if letra not in OPCOES_LETRA:
        raise ErroPlaca('Altura das letras fora das opções.')
    texto = ' '.join((texto or '').split())
    if not texto:
        raise ErroPlaca('Escreva o texto da placa.')
    if len(texto) > 40:
        raise ErroPlaca('Use no máximo 40 caracteres no texto da placa.')
    faltam = sem_suporte(texto)
    if faltam:
        raise ErroPlaca('As letras em relevo não têm estes caracteres: %s. Tire do texto.' % ' '.join(faltam))
    celas, sem_braille = braille.celas(texto)
    if sem_braille:
        raise ErroPlaca('A tabela Braille usada aqui não tem estes caracteres: %s. Tire do texto.' % ' '.join(sorted(set(sem_braille))))
    matriz, codigo = matriz_qr(url)
    n = len(matriz)
    lado_qr = n * modulo
    bloco_qr = lado_qr + 2 * ZONA_SILENCIO * modulo
    letreiro = Letreiro(letra)
    util_max = LARGURA_MAXIMA - 2 * MARGEM
    linhas = quebrar_texto(texto.upper(), letreiro, util_max)
    larg_texto = max(letreiro.largura(l) for l in linhas)
    diametro, altura_ponto = braille.PADRAO['diametro_mm'], braille.PADRAO['altura_mm']
    passo, entre_celas, entre_linhas = (braille.NBR9050['entre_pontos_mm'], braille.NBR9050['entre_celas_mm'],
                                        braille.NBR9050['entre_linhas_mm'])
    util = min(util_max, max(bloco_qr - 2 * MARGEM, larg_texto, braille.largura_mm(len(celas))))
    max_celas = max(1, int((util - passo - diametro) // entre_celas) + 1)
    linhas_braille = braille.quebrar_linhas(celas, max_celas)
    if len(linhas_braille) > 3:
        raise ErroPlaca('O Braille precisa de mais de 3 linhas. Use um texto mais curto.')
    larg_braille = max(braille.largura_mm(len(l)) for l in linhas_braille)
    largura = round(max(bloco_qr, max(larg_texto, larg_braille) + 2 * MARGEM), 2)
    if largura > LARGURA_MAXIMA + 1e-6:
        raise ErroPlaca('A placa ficaria com %.0f mm de largura (máximo %d mm). Escolha um módulo menor ou um texto mais curto.'
                        % (largura, LARGURA_MAXIMA))
    topo_margem = (FURO_CENTRO + FURO_QUADRO + 2.0) if furos else MARGEM
    extensoes = [letreiro.extensao(l) for l in linhas]
    altura_texto = sum(t + f for t, f in extensoes) + DISTANCIA_LINHAS * (len(linhas) - 1)
    altura_braille = 2 * passo + diametro + entre_linhas * (len(linhas_braille) - 1)
    altura = round(topo_margem + bloco_qr + MARGEM + altura_texto + ESPACO_TEXTO_BRAILLE + altura_braille + MARGEM, 2)
    T = ESPESSURA_BASE
    malha = Malha()
    area_base = base_placa(malha, largura, altura, T, furos)
    # QR code: canto de cima à esquerda dos módulos
    qx = (largura - lado_qr) / 2
    qy = altura - topo_margem - ZONA_SILENCIO * modulo
    rets = retangulos(matriz)
    pecas_qr = []
    area_relevo = 0.0
    for i, j, m, k in rets:
        x0, x1 = qx + j * modulo, qx + (k + 1) * modulo
        y1, y0 = qy - i * modulo, qy - (m + 1) * modulo
        malha.prisma([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], T - ENTERRADO, T + RELEVO)
        pecas_qr.append((x0, y0, x1, y1))
        area_relevo += (x1 - x0) * (y1 - y0)
    # letras: bloco de texto e Braille alinhados à esquerda, o conjunto centrado
    x_texto = (largura - max(larg_texto, larg_braille)) / 2
    y = altura - topo_margem - bloco_qr - MARGEM
    tracos = []
    for (topo_l, fundo_l), linha in zip(extensoes, linhas):
        y_base = y - topo_l                       # linha de base = eixo do traço de baixo das letras
        segmentos, juntas = letreiro.segmentos(linha, x_texto, y_base)
        for poligono in [retangulo_traco(p, q, letreiro.traco) for p, q in segmentos] + \
                [octogono(p, letreiro.traco) for p in juntas]:
            malha.prisma(poligono, T - ENTERRADO, T + RELEVO)
            tracos.append(poligono)
            area_relevo += abs(area_poligono(poligono))
        y = y_base - fundo_l - DISTANCIA_LINHAS
    y += DISTANCIA_LINHAS
    # Braille: centro do ponto 1 da primeira cela
    pontos = []
    y_cela = y - ESPACO_TEXTO_BRAILLE - diametro / 2
    for linha in linhas_braille:
        x_cela = x_texto + diametro / 2
        for cela in linha:
            for px, py in braille.posicoes_pontos(cela, x_cela, y_cela, passo):
                malha.calota(px, py, T, diametro, altura_ponto)
                pontos.append((px, py))
            x_cela += entre_celas
        y_cela -= entre_linhas
    r = diametro / 2
    vol_ponto = math.pi * altura_ponto * (3 * r * r + altura_ponto * altura_ponto) / 6
    volume_mm3 = area_base * T + area_relevo * RELEVO + len(pontos) * vol_ponto
    massa = (area_base * T * PREENCHIMENTO_EFETIVO + area_relevo * RELEVO + len(pontos) * vol_ponto) / 1000 * DENSIDADE_PLA
    minutos = round(massa / GRAMAS_POR_HORA * 60 + MINUTOS_EXTRAS)
    return {
        'malha': malha, 'largura': largura, 'altura': altura, 'espessura': T, 'relevo': RELEVO, 'furos': furos,
        'modulo': modulo, 'letra': letra, 'texto': texto, 'linhas': linhas, 'url': url,
        'qr_versao': codigo.version, 'qr_erro': codigo.error, 'qr_lado': n, 'qr_bloco': bloco_qr,
        'modulos_escuros': sum(sum(1 for v in linha if v) for linha in matriz), 'caixas_qr': len(rets),
        'pecas_qr': pecas_qr, 'tracos': tracos, 'pontos': pontos, 'celas': celas, 'linhas_braille': linhas_braille,
        'braille_unicode': braille.unicode_braille(celas), 'braille_pontos': braille.descrever(celas),
        'diametro_ponto': diametro, 'altura_ponto': altura_ponto,
        'triangulos': len(malha.triangulos), 'bytes_stl': 84 + 50 * len(malha.triangulos),
        'volume_cm3': volume_mm3 / 1000, 'massa_g': massa, 'minutos': minutos,
        'custo_pla': massa / 1000 * PRECO_PLA_KG,
    }


def svg(projeto, titulo=''):
    """Vista de cima (prévia) em SVG, em milímetros. Base clara e relevo escuro, como na impressão com duas cores."""
    W, H = projeto['largura'], projeto['altura']

    def py(y):
        return round(H - y, 3)

    partes = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 %.3f %.3f" width="%.1fmm" height="%.1fmm" role="img">'
              % (W + 4, H + 4, W + 4, H + 4)]
    if titulo:
        partes.append('<title>%s</title>' % _escapar(titulo))
    partes.append('<rect x="0" y="0" width="%.3f" height="%.3f" rx="%.1f" fill="#ffffff" stroke="#8f91e6" stroke-width="0.6"/>'
                  % (W, H, RAIO_CANTO))
    if projeto['furos']:
        for cx in (FURO_CENTRO, W - FURO_CENTRO):
            partes.append('<circle cx="%.3f" cy="%.3f" r="%.3f" fill="#f4f4f9" stroke="#8f91e6" stroke-width="0.4"/>'
                          % (cx, FURO_CENTRO, FURO_DIAMETRO / 2))
    cor = '#1c1c1f'
    caminho = []
    for x0, y0, x1, y1 in projeto['pecas_qr']:
        caminho.append('M%.3f %.3fH%.3fV%.3fH%.3fZ' % (x0, py(y1), x1, py(y0), x0))
    partes.append('<path d="%s" fill="%s"/>' % (''.join(caminho), cor))
    for canto in projeto['tracos']:
        partes.append('<polygon points="%s" fill="%s"/>' % (' '.join('%.3f,%.3f' % (x, py(y)) for x, y in canto), cor))
    r = projeto['diametro_ponto'] / 2
    for x, y in projeto['pontos']:
        partes.append('<circle cx="%.3f" cy="%.3f" r="%.3f" fill="%s"/>' % (x, py(y), r, cor))
    partes.append('</svg>')
    return '\n'.join(partes).encode('utf-8')


def _escapar(t):
    return (t or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


# --------------------------------------------------------------------------------------------- telas (equipe)
def registrar_rotas(bp):
    """Rotas da placa 3D no blueprint do pacote C (área da equipe)."""
    from flask import Response, abort, current_app, render_template, request

    import auditoria
    import cadastro
    import seguranca

    def qr_ou_404(codigo):
        q = cadastro.qr_por_codigo((codigo or '').strip().upper())
        if not q:
            abort(404)
        return q

    def texto_padrao(q):
        b = current_app.extensions['repositorio'].atual()
        if q['alvo_tipo'] == 'sala':
            s = cadastro.sala(b, q['alvo_chave'])
            return (s['codigo'] or s['nome']) if s else q['codigo']
        loc = b.local(q['alvo_chave'])
        return (loc.codigo or loc.nome) if loc else q['codigo']

    def opcoes(q):
        a = request.args
        try:
            modulo = float(a.get('modulo', '2'))
        except ValueError:
            modulo = 2.0
        try:
            letra = int(a.get('letra', '15'))
        except ValueError:
            letra = 15
        modulo = modulo if modulo in OPCOES_MODULO else 2.0
        letra = letra if letra in OPCOES_LETRA else 15
        texto = (a.get('texto') or '').strip()[:60] or texto_padrao(q)
        furos = ('1' in a.getlist('furos')) if 'furos' in a else True      # o formulário manda "0" e, marcado, também "1"
        return {'modulo': modulo, 'letra': letra, 'texto': texto, 'furos': furos}

    def url_qr(q):
        from equipe import base_url
        return cadastro.url_publica(base_url(), q['alvo_tipo'], q['alvo_chave'], q['codigo'])

    @bp.get('/equipe/placas/<codigo>')
    @seguranca.so_equipe
    def placa(codigo):
        q = qr_ou_404(codigo)
        op = opcoes(q)
        projeto, erro = None, ''
        try:
            projeto = projetar(url_qr(q), op['texto'], op['modulo'], op['letra'], op['furos'])
        except ErroPlaca as e:
            erro = str(e)
        from equipe import _nomes_alvos
        b = current_app.extensions['repositorio'].atual()
        return render_template('placa_ver.html', q=q, op=op, projeto=projeto, erro=erro, nome=_nomes_alvos(b, [q]).get(q['codigo'], ''),
                               OPCOES_MODULO=OPCOES_MODULO, OPCOES_LETRA=OPCOES_LETRA, NBR=braille.NBR9050,
                               PREMISSAS={'g_h': GRAMAS_POR_HORA, 'extras': MINUTOS_EXTRAS, 'preenchimento': PREENCHIMENTO_EFETIVO,
                                          'preco': PRECO_PLA_KG, 'fonte_preco': FONTE_PRECO_PLA},
                               ESPESSURA=ESPESSURA_BASE, RELEVO=RELEVO, FURO=FURO_DIAMETRO)

    def _arquivo(codigo, tipo):
        q = qr_ou_404(codigo)
        op = opcoes(q)
        try:
            projeto = projetar(url_qr(q), op['texto'], op['modulo'], op['letra'], op['furos'])
        except ErroPlaca as e:
            return Response(str(e), status=400, mimetype='text/plain')
        if tipo == 'stl':
            auditoria.registrar('placa 3D baixada', '%s: "%s", módulo %.1f mm, letras %d mm' % (q['codigo'], op['texto'], op['modulo'], op['letra']),
                                categoria='qr')
            resp = Response(projeto['malha'].stl('%s %s' % (q['codigo'], op['texto'])), mimetype='model/stl')
            resp.headers['Content-Disposition'] = 'attachment; filename="placa-%s.stl"' % q['codigo']
            return resp
        resp = Response(svg(projeto, 'Prévia da placa %s' % q['codigo']), mimetype='image/svg+xml')
        resp.headers['Content-Disposition'] = 'inline; filename="placa-%s.svg"' % q['codigo']
        return resp

    @bp.get('/equipe/placas/<codigo>/placa.stl')
    @seguranca.so_equipe
    def placa_stl(codigo):
        return _arquivo(codigo, 'stl')

    @bp.get('/equipe/placas/<codigo>/placa.svg')
    @seguranca.so_equipe
    def placa_svg(codigo):
        return _arquivo(codigo, 'svg')
