"""Normalização de texto para busca e comparação de nomes (sem acento, minúsculas, códigos de bloco)."""
import difflib
import re
import unicodedata

PALAVRAS_VAZIAS = {'de', 'do', 'da', 'dos', 'das', 'e', 'a', 'o', 'as', 'os', 'ao', 'em', 'no', 'na', 'para', 'com', 'prof',
                   'profa', 'professor', 'professora', 'ministro', 'senador', 'mestre'}
RE_CODIGO = re.compile(r'^([a-z])-?(\d{1,2})$')


def sem_acento(texto):
    t = unicodedata.normalize('NFKD', texto or '')
    return ''.join(c for c in t if not unicodedata.combining(c))


def normalizar(texto):
    """'Bloco A-06: Sistemas da Informação' -> 'bloco a 06 sistemas da informacao'."""
    t = sem_acento(texto).lower()
    t = re.sub(r'[^a-z0-9]+', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()


def slug(texto):
    return normalizar(texto).replace(' ', '-')


def codigo_bloco(token):
    """'a6', 'a06', 'a-06' -> 'a06'. Outros tokens voltam como estão."""
    m = RE_CODIGO.match(token)
    return '%s%02d' % (m.group(1), int(m.group(2))) if m else token


def tokens(texto, consulta=False):
    """Lista de palavras normalizadas, com códigos de bloco juntos: 'Bloco A-06' -> ['bloco', 'a06'].

    'A 06' (letra, espaço, número) só vira código depois da palavra 'bloco' ou numa consulta digitada
    (consulta=True), para não transformar 'salas 2 a 4' em 'a04'."""
    t = sem_acento(texto).lower()
    junta = (lambda m: ' %s%02d' % (m.group(1), int(m.group(2))))
    t = re.sub(r'\bbloco\s+([a-z])\s*-?\s*(\d{1,2})\b', lambda m: 'bloco' + junta(m), t)
    t = re.sub(r'\b([a-z])-(\d{1,2})\b', junta, t)
    if consulta:
        t = re.sub(r'(?:^|\s)([a-z])\s+(\d{1,2})\b', junta, t)
    return [codigo_bloco(x) for x in re.findall(r'[a-z0-9]+', t)]


def eh_codigo(token):
    return bool(re.fullmatch(r'[a-z]\d{2}', token))


def significativas(texto, tirar=('bloco',)):
    """Palavras que identificam um nome: sem 'bloco', artigos, títulos e códigos de bloco."""
    return [t for t in tokens(texto) if t not in PALAVRAS_VAZIAS and t not in tirar and not eh_codigo(t)]


def parecidas(a, b, limite=0.85):
    """Palavras iguais, ou quase iguais quando são longas ('mangabeira' e 'magabeira')."""
    if a == b:
        return True
    if len(a) < 5 or len(b) < 5:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= limite


def mesmas_palavras(a, b):
    """Cada palavra de a tem uma parecida em b e vice-versa (comparação de nomes de blocos)."""
    if not a or not b or len(a) != len(b):
        return False
    resto = list(b)
    for x in a:
        par = next((y for y in resto if parecidas(x, y)), None)
        if par is None:
            return False
        resto.remove(par)
    return True


def contidas(a, b):
    """Todas as palavras de a aparecem (iguais ou quase iguais) em b."""
    return bool(a) and all(any(parecidas(x, y) for y in b) for x in a)
