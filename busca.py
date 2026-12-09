"""Busca sem acento por prédio, serviço e código de sala (no servidor, sobre a base e o cadastro).

Cada item tem palavras (tokens). Toda palavra da consulta precisa casar com alguma palavra do item:
igual, ou como começo da palavra (prefixo). Números só casam inteiros ('sala 2' não acha 'sala 22').
"""
import re

import texto

PESO_TIPO = {'local': 3, 'sala': 2, 'ponto': 1}
SINONIMOS = {
    'ru': ['restaurante', 'universitario'], 'bandejao': ['restaurante'], 'banheiro': ['banheiro', 'sanitario'],
    'onibus': ['parada'], 'xerox': ['grafica'], 'prefcam': ['prefeitura'], 'biblio': ['biblioteca'],
}
VAZIAS_CONSULTA = {'de', 'do', 'da', 'dos', 'das', 'o', 'a', 'os', 'as', 'e', 'no', 'na', 'em', 'onde', 'fica', 'qual', 'ufac'}


class Item:
    __slots__ = ('tipo', 'chave', 'titulo', 'subtitulo', 'url', 'codigo', 'palavras', 'nome_norm', 'icone', 'extra')

    def __init__(self, tipo, chave, titulo, subtitulo, url, codigo='', textos=(), icone='map-pin', extra=None):
        self.tipo, self.chave, self.titulo, self.subtitulo, self.url = tipo, chave, titulo, subtitulo, url
        self.codigo = (codigo or '').lower()
        self.icone = icone
        self.extra = extra or {}
        palavras = set()
        for t in (titulo, codigo) + tuple(textos):
            palavras.update(texto.tokens(t or ''))
        self.palavras = palavras
        self.nome_norm = texto.normalizar(titulo)

    def como_dict(self):
        return {'tipo': self.tipo, 'chave': self.chave, 'titulo': self.titulo, 'subtitulo': self.subtitulo,
                'url': self.url, 'icone': self.icone, **self.extra}


def termos_da_consulta(consulta):
    ts = [t for t in texto.tokens(consulta, consulta=True) if t not in VAZIAS_CONSULTA]
    return ts[:8]


def _casa(termo, palavras):
    """3 = palavra igual; 1 = começo de palavra; 0 = não casa."""
    if termo in palavras:
        return 3
    if termo.isdigit() or len(termo) < 3:
        return 0
    return 1 if any(p.startswith(termo) for p in palavras) else 0


def pontuar(item, termos, consulta_norm):
    total = 0
    for termo in termos:
        opcoes = [termo] + SINONIMOS.get(termo, [])
        melhor = max(_casa(o, item.palavras) for o in opcoes)
        if not melhor:
            return 0
        total += melhor
    if item.codigo and item.codigo in termos:
        total += 20
    if consulta_norm and item.nome_norm.startswith(consulta_norm):
        total += 5
    # quem digita "sala", "lab" ou um número procura uma sala: as salas vêm antes do prédio (passada de interface)
    if item.tipo == 'sala' and any(t in TERMOS_DE_SALA or t.isdigit() for t in termos):
        total += 4
    return total + PESO_TIPO.get(item.tipo, 0)


TERMOS_DE_SALA = {'sala', 'salas', 'lab', 'labs', 'laboratorio', 'laboratorios', 'auditorio', 'coordenacao'}


def buscar(itens, consulta, tipo=None, limite=30):
    termos = termos_da_consulta(consulta)
    if not termos:
        return []
    cn = texto.normalizar(consulta)
    pontuados = []
    for it in itens:
        if tipo and it.tipo != tipo:
            continue
        p = pontuar(it, termos, cn)
        if p:
            pontuados.append((p, it))
    pontuados.sort(key=lambda x: (-x[0], x[1].tipo != 'local', texto.normalizar(x[1].titulo)))
    return [it for _, it in pontuados[:limite]]


def codigo_sala(consulta):
    """'A07 sala 2' -> ('a07', '2') quando a consulta parece um código de sala."""
    ts = texto.tokens(consulta, consulta=True)
    bloco = next((t for t in ts if re.fullmatch(r'[a-z]\d{2}', t)), '')
    numero = next((t for t in ts if t.isdigit()), '')
    return bloco, numero
