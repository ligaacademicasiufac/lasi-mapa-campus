"""Braille do português (grau 1, integral, sem abreviações) para as placas táteis (pacote C, Acervo).

Celas: "Grafia Braille para a Língua Portuguesa" (MEC/SEESP, Comissão Brasileira do Braille). As letras seguem a ordem
das séries do sistema: a 1ª série (a-j) usa os pontos 1, 2, 4 e 5; a 2ª soma o ponto 3 (k-t); a 3ª soma os pontos 3 e 6
(u, v, x, y, z, ç, é, á, è, ú); a 4ª soma o ponto 6 (â, ê, ì, ô, ù, à, ï, ü, õ, w); í, ó e ã usam 34, 346 e 345.
Sinais: maiúscula 46, palavra toda em maiúsculas 46 46, número 3456 (algarismos = letras a-j), letra minúscula a-j
logo depois de um número 5, hífen 36, ponto 3, vírgula 2.

Dimensões da cela: ABNT NBR 9050 (item 5.2.9.2.4 e Figuras 29 e 30 do texto de 2015, mantidas na edição de 2020):
ponto com diâmetro de 1,2 a 2,0 mm, altura de 0,6 a 0,8 mm, proporção diâmetro/altura de 2,0 a 2,5, formato esférico;
2,7 mm entre os centros dos pontos da cela (na horizontal e na vertical), 6,6 mm entre celas e 10,8 mm entre linhas.
O Braille fica abaixo do texto em relevo e, em sentenças longas, alinhado à esquerda com ele.
"""

# pontos de cada letra (números dos pontos da cela: 1 2 3 na coluna da esquerda, 4 5 6 na da direita)
LETRAS = {
    'a': (1,), 'b': (1, 2), 'c': (1, 4), 'd': (1, 4, 5), 'e': (1, 5), 'f': (1, 2, 4), 'g': (1, 2, 4, 5), 'h': (1, 2, 5),
    'i': (2, 4), 'j': (2, 4, 5),
    'k': (1, 3), 'l': (1, 2, 3), 'm': (1, 3, 4), 'n': (1, 3, 4, 5), 'o': (1, 3, 5), 'p': (1, 2, 3, 4), 'q': (1, 2, 3, 4, 5),
    'r': (1, 2, 3, 5), 's': (2, 3, 4), 't': (2, 3, 4, 5),
    'u': (1, 3, 6), 'v': (1, 2, 3, 6), 'x': (1, 3, 4, 6), 'y': (1, 3, 4, 5, 6), 'z': (1, 3, 5, 6),
    'ç': (1, 2, 3, 4, 6), 'é': (1, 2, 3, 4, 5, 6), 'á': (1, 2, 3, 5, 6), 'è': (2, 3, 4, 6), 'ú': (2, 3, 4, 5, 6),
    'â': (1, 6), 'ê': (1, 2, 6), 'ì': (1, 4, 6), 'ô': (1, 4, 5, 6), 'ù': (1, 5, 6), 'à': (1, 2, 4, 6), 'ï': (1, 2, 4, 5, 6),
    'ü': (1, 2, 5, 6), 'õ': (2, 4, 6), 'w': (2, 4, 5, 6),
    'í': (3, 4), 'ó': (3, 4, 6), 'ã': (3, 4, 5),
}
ALGARISMOS = {'1': 'a', '2': 'b', '3': 'c', '4': 'd', '5': 'e', '6': 'f', '7': 'g', '8': 'h', '9': 'i', '0': 'j'}
SINAL_MAIUSCULA = (4, 6)
SINAL_NUMERO = (3, 4, 5, 6)
SINAL_MINUSCULA = (5,)              # letra minúscula de a a j logo depois de um algarismo
PONTUACAO = {'-': (3, 6), '.': (3,), ',': (2,)}
ESPACO = ()

# ABNT NBR 9050, Figuras 29 e 30 (milímetros)
NBR9050 = {
    'diametro_mm': (1.2, 2.0),
    'altura_mm': (0.6, 0.8),
    'proporcao': (2.0, 2.5),         # diâmetro / altura
    'entre_pontos_mm': 2.7,          # centro a centro, na cela (horizontal e vertical)
    'entre_celas_mm': 6.6,           # ponto 1 de uma cela ao ponto 1 da seguinte
    'entre_linhas_mm': 10.8,
}
PADRAO = {'diametro_mm': 1.5, 'altura_mm': 0.7}     # proporção 2,14: dentro das três faixas


def dentro_da_norma(diametro, altura):
    """True quando diâmetro, altura e proporção do ponto estão nas faixas da NBR 9050."""
    d0, d1 = NBR9050['diametro_mm']
    h0, h1 = NBR9050['altura_mm']
    p0, p1 = NBR9050['proporcao']
    return d0 <= diametro <= d1 and h0 <= altura <= h1 and p0 <= diametro / altura <= p1


def _palavras(texto):
    """Divide em palavras mantendo um espaço entre elas (espaços repetidos viram um)."""
    return [p for p in (texto or '').split() if p]


def celas(texto):
    """Texto -> (lista de celas, caracteres sem correspondência). Cada cela é uma tupla de pontos; () é espaço."""
    saida, sem = [], []
    for n, palavra in enumerate(_palavras(texto)):
        if n:
            saida.append(ESPACO)
        letras = [c for c in palavra if c.isalpha()]
        caixa_alta = len(letras) >= 2 and all(c.isupper() for c in letras)
        if caixa_alta:
            saida += [SINAL_MAIUSCULA, SINAL_MAIUSCULA]
        em_numero = False
        for i, c in enumerate(palavra):
            if c in ALGARISMOS:
                if not em_numero:
                    saida.append(SINAL_NUMERO)
                    em_numero = True
                saida.append(LETRAS[ALGARISMOS[c]])
                continue
            if c in '.,' and em_numero and i + 1 < len(palavra) and palavra[i + 1] in ALGARISMOS:
                saida.append(PONTUACAO[c])          # separador dentro do número (ex.: 1.000): o número continua
                continue
            depois_de_numero = em_numero
            em_numero = False
            if c.isalpha():
                minuscula = c.lower()
                if minuscula not in LETRAS:
                    sem.append(c)
                    continue
                if c.isupper():
                    if not caixa_alta or depois_de_numero:
                        saida.append(SINAL_MAIUSCULA)
                elif depois_de_numero and minuscula in 'abcdefghij':
                    saida.append(SINAL_MINUSCULA)
                saida.append(LETRAS[minuscula])
            elif c in PONTUACAO:
                saida.append(PONTUACAO[c])
            else:
                sem.append(c)
    return saida, sem


def unicode_braille(lista):
    """Celas -> caracteres Unicode do bloco Braille (U+2800), para mostrar na tela."""
    return ''.join(chr(0x2800 + sum(1 << (p - 1) for p in cela)) for cela in lista)


def descrever(lista):
    """Celas -> '46 1 3456 10 7' (números dos pontos), para conferência por quem lê Braille."""
    return ' '.join(''.join(str(p) for p in cela) if cela else '/' for cela in lista)


def posicoes_pontos(cela, x, y, passo=None):
    """Centros (x, y) dos pontos de uma cela com o ponto 1 em (x, y); y cresce para cima."""
    passo = passo or NBR9050['entre_pontos_mm']
    coluna = {1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 1}
    linha = {1: 0, 2: 1, 3: 2, 4: 0, 5: 1, 6: 2}
    return [(x + coluna[p] * passo, y - linha[p] * passo) for p in cela]


def quebrar_linhas(lista, max_celas):
    """Quebra as celas em linhas de até max_celas, nos espaços. Palavra maior que a linha é cortada."""
    palavras, atual = [], []
    for cela in lista:
        if cela == ESPACO:
            palavras.append(atual)
            atual = []
        else:
            atual.append(cela)
    palavras.append(atual)
    linhas, linha = [], []
    for p in palavras:
        while len(p) > max_celas:
            if linha:
                linhas.append(linha)
                linha = []
            linhas.append(p[:max_celas])
            p = p[max_celas:]
        if not p:
            continue
        if linha and len(linha) + 1 + len(p) > max_celas:
            linhas.append(linha)
            linha = []
        linha = linha + [ESPACO] + p if linha else list(p)
    if linha:
        linhas.append(linha)
    return linhas


def largura_mm(n_celas):
    """Largura ocupada por n celas, da borda do primeiro ponto à borda do último (com o diâmetro padrão)."""
    if n_celas <= 0:
        return 0.0
    return (n_celas - 1) * NBR9050['entre_celas_mm'] + NBR9050['entre_pontos_mm'] + PADRAO['diametro_mm']
