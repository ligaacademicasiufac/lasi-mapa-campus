"""Laboratórios multiusuário da PROPPI (lista pública da UFAC).

Fonte: https://www.ufac.br/site/ufac/proppi/laboratorio-multiusuario (o robots.txt de www.ufac.br permite a coleta;
o cliente espera 1,1 s entre pedidos). Para cada laboratório do campus Rio Branco o coletor abre a página dele e guarda:
nome, sigla, descrição curta, áreas de atuação, o texto de localização (quando a página diz onde fica) e o link.
Os laboratórios do Campus Floresta (Cruzeiro do Sul) ficam só com o nome e o link: não estão neste mapa.

Privacidade: as páginas trazem o nome e o telefone de quem responde pelo laboratório. Nada disso é guardado: frases com
"coordenação", "responsável" ou "professor(a)", telefones e e-mails são tirados da descrição.

A ligação com um prédio do mapa só acontece quando o texto de localização nomeia o prédio (código "Bloco A06" ou o nome
dele). Sem isso o laboratório fica "localização a conferir" até o levantamento em campo.
"""
import re
from datetime import datetime
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

import texto
from coleta.cliente import ErroColeta

LISTA = 'https://www.ufac.br/site/ufac/proppi/laboratorio-multiusuario'
ARQUIVO = 'proppi_laboratorios.json'
RE_FONE = re.compile(r'\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b')
RE_EMAIL = re.compile(r'[\w.+-]+\s*@\s*[\w-]+(?:\.[\w-]+)*')
RE_URL = re.compile(r'\(?\s*https?://\S+\s*\)?')
RE_TITULO = re.compile(r'\b(?:prof(?:essor|essora)?a?|dra?|me|msc|esp)\.\s*', re.I)
RE_CLAUSULA_PESSOA = re.compile(r',?\s*(?:e\s+)?(?:est[áa]\s+)?sob\s+(?:a\s+)?coordena[çc][ãa]o\s+[^.;]*', re.I)
RE_FRASE_PESSOA = re.compile(r'coordena[çc][ãa]o\s+d|respons[áa]ve|\bprofessor|\bcoordenador|\btelefone|\be-?mail', re.I)
RE_LOCAL = re.compile(r'\b(?:se\s+)?(?:encontra|localiza|situa|fica)\w*\s+(?:no|na|nos|nas|em|ao\s+lado)\b', re.I)
SECOES = {'sobre este laboratorio': 'sobre', 'endereco': 'endereco', 'area de atuacao': 'areas', 'areas de atuacao': 'areas',
          'principais tecnicas': 'tecnicas', 'equipamentos': 'equipamentos', 'contato': 'contato'}
GENERICAS = {'universidade', 'federal', 'acre', 'campus', 'sede', 'rio', 'branco', 'ufac', 'laboratorio', 'laboratorios'}


def _soup(html):
    return BeautifulSoup(html, 'lxml')


def _limpo(t):
    return ' '.join((t or '').split())


def sigla_do_nome(nome):
    """'Laboratório de Fitotecnia (LabFitoTec)' -> 'LabFitoTec'."""
    m = re.search(r'\(([^)]{2,20})\)\s*$', nome or '')
    return m.group(1).strip() if m else ''


def ler_lista(html, base=LISTA):
    """[{'nome', 'sigla', 'url', 'campus'}] na ordem da página; 'campus' vem do título da seção (Campus Rio Branco...)."""
    soup = _soup(html)
    corpo = soup.find(id='content') or soup
    campus = ''
    vistos, saida = set(), []
    prefixo = base.rstrip('/') + '/'
    for el in corpo.find_all(['h2', 'h3', 'a']):
        if el.name in ('h2', 'h3'):
            t = _limpo(el.get_text(' '))
            if t.lower().startswith('campus'):
                campus = t.split(' ', 1)[1].strip() if ' ' in t else t
            continue
        url = urljoin(base, el.get('href', ''))
        if not url.startswith(prefixo) or url.lower().endswith(('.pdf', '/view')):
            continue
        nome = _limpo(el.get_text(' '))
        if not nome or (url, campus) in vistos:
            continue
        vistos.add((url, campus))
        chave = texto.slug(urlsplit(url).path.rstrip('/').rsplit('/', 1)[-1])[:60]
        if campus and texto.normalizar(campus) != 'rio branco':
            chave = '%s-%s' % (chave, texto.slug(campus))      # o mesmo laboratório pode aparecer nos dois campi
        saida.append({'nome': nome, 'sigla': sigla_do_nome(nome), 'url': url, 'campus': campus or 'Rio Branco', 'chave': chave})
    return saida


BLOCOS_HTML = ['p', 'li', 'h1', 'h2', 'h3', 'h4', 'dd', 'dt', 'div', 'td', 'th']


def _blocos(html):
    """[(seção, [textos])] na ordem da página. Um bloco de texto com o nome de uma seção conhecida ("Sobre este
    laboratório", "Endereço", "Área de atuação"...) muda a seção dos textos que vêm depois. Vale para os dois formatos
    de página da PROPPI (com quadros e com texto corrido)."""
    soup = _soup(html)
    corpo = soup.find(id='content') or soup
    for lixo in corpo.find_all(['script', 'style', 'img', 'table']):
        lixo.decompose()
    secao, saida = '', []
    for el in corpo.find_all(BLOCOS_HTML):
        if el.find(BLOCOS_HTML):
            continue                                  # só blocos sem outros blocos dentro (o texto sai uma vez só)
        t = _limpo(el.get_text(' '))
        if not t or t.lower().startswith('figura'):
            continue
        n = texto.normalizar(t)
        if n in SECOES:
            secao = SECOES[n]
            continue
        if el.name == 'h1' or 'outstanding-title' in (el.get('class') or []):
            secao = 'titulo'
            continue
        if saida and saida[-1][0] == secao:
            saida[-1][1].append(t)
        else:
            saida.append((secao, [t]))
    return saida


def frases(t):
    t = RE_TITULO.sub('', t)
    return [f.strip() for f in re.split(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ])', t) if f.strip()]


def sem_pessoas(t):
    """Tira nomes de responsáveis, telefones, e-mails e links do texto."""
    t = RE_URL.sub(' ', RE_TITULO.sub('', t or ''))
    t = RE_CLAUSULA_PESSOA.sub('', t)
    t = RE_EMAIL.sub('', RE_FONE.sub('', t))
    t = re.sub(r'\(\s*\)', '', t)
    # frases que citam pessoas saem inteiras; o que sobrou de uma frase cortada (menos de 4 palavras) também
    ok = [f for f in frases(_limpo(t)) if not RE_FRASE_PESSOA.search(f) and len(f.split()) >= 4]
    return _limpo(' '.join(ok)).replace(' ,', ',').replace(' .', '.')


def ler_laboratorio(html, nome='', sigla=''):
    """{'descricao', 'areas', 'local_texto', 'endereco'} da página de um laboratório."""
    blocos = _blocos(html)
    por_secao = {}
    for secao, partes in blocos:
        por_secao.setdefault(secao, []).extend(partes)
    livres = [p for s, ps in blocos if s in ('', 'titulo') for p in ps]
    descricao = ''
    for f in frases(sem_pessoas(' '.join(por_secao.get('sobre') or livres[:2]))):
        if len(descricao) + len(f) > 420 and descricao:
            break
        descricao = (descricao + ' ' + f).strip()
    areas = [a for a in (por_secao.get('areas') or []) if 2 < len(a) < 90 and not RE_FRASE_PESSOA.search(a)][:8]
    local = ''
    marcas = [m for m in (texto.normalizar(sigla), texto.normalizar(nome)) if m]
    for f in frases(sem_pessoas(' '.join(livres + (por_secao.get('sobre') or [])))):
        achado = RE_LOCAL.search(f)
        if not achado:
            continue
        fn = texto.normalizar(f)
        # só a frase sobre o próprio laboratório (cita a sigla ou o nome, ou começa com "O laboratório ... fica")
        sobre_ele = any(m and m in fn for m in marcas) or re.match(
            r'^(?:o|este|esse)\s+laborat[óo]rio\s+(?:multiusu[áa]rio\s+)?(?:\S+\s+)?(?:se\s+)?(?:encontra|localiza|situa|fica)', f, re.I)
        if sobre_ele:
            local = f[achado.start():].rstrip('.').strip()
            break
    endereco = ', '.join(por_secao.get('endereco') or [])
    return {'descricao': descricao, 'areas': areas, 'local_texto': local, 'endereco': sem_pessoas(endereco)}


def coletar(cliente, registrar=print, agora=None):
    """Devolve o dicionário gravado em data/proppi_laboratorios.json."""
    agora = agora or datetime.now().astimezone().isoformat(timespec='seconds')
    lista = ler_lista(cliente.texto(LISTA))
    if not lista:
        raise ErroColeta('A página da PROPPI não tem a lista de laboratórios que o leitor reconhece (o formato pode ter mudado).')
    saida = {'fonte': {'nome': 'PROPPI/UFAC, Laboratórios multiusuário', 'url': LISTA, 'coletado_em': agora},
             'laboratorios': [], 'avisos': []}
    for item in lista:
        lab = dict(item, descricao='', areas=[], local_texto='', endereco='')
        if texto.normalizar(item['campus']) == 'rio branco':
            try:
                lab.update(ler_laboratorio(cliente.texto(item['url']), item['nome'], item['sigla']))
            except ErroColeta as erro:
                saida['avisos'].append('%s: %s' % (item['nome'], erro))
        saida['laboratorios'].append(lab)
    rb = [x for x in saida['laboratorios'] if texto.normalizar(x['campus']) == 'rio branco']
    registrar('  PROPPI: %d laboratórios multiusuário (%d no campus Rio Branco, %d com texto de localização).' % (
        len(saida['laboratorios']), len(rb), sum(1 for x in rb if x['local_texto'])))
    return saida


# ------------------------------------------------------------------------------------------- ligação com o mapa
def _sig(t):
    return [w for w in texto.significativas(t) if w not in GENERICAS]


def ligar_local(base, local_texto):
    """(chave do local, motivo) quando o texto de localização nomeia um prédio do mapa; senão (None, motivo)."""
    if not local_texto:
        return None, 'a página não diz em qual prédio fica'
    for m in re.finditer(r'\bbloco\s+([a-z])\s*-?\s*(\d{1,2})\b', local_texto, re.I):
        codigo = '%s%02d' % (m.group(1).upper(), int(m.group(2)))
        chave = base.por_codigo.get(codigo)
        if chave:
            return chave, 'o texto da PROPPI diz Bloco %s' % codigo
    alvo = _sig(local_texto)
    achados = {}
    for l in base.locais.values():
        if l.tipo not in ('predio', 'area', 'ponto'):
            continue
        for nome in l.nomes():
            sig = _sig(nome)
            if len(sig) >= 2 and texto.contidas(sig, alvo):
                achados.setdefault(l.chave, nome)
    if len(achados) == 1:
        chave, nome = achados.popitem()
        return chave, 'o texto da PROPPI cita "%s"' % nome
    if len(achados) > 1:
        return None, 'o texto cita mais de um prédio (%s)' % ', '.join(sorted(achados.values()))
    return None, 'o prédio citado ("%s") não está no mapa com esse nome' % local_texto[:120]


def sugestoes(base, lab):
    """Prédios com nome parecido com o do laboratório (só para ajudar a equipe no levantamento; não liga sozinho)."""
    alvo = _sig(lab.get('nome', ''))
    chave_lab = texto.normalizar(lab.get('chave', ''))
    saida = []
    for l in base.locais.values():
        if l.tipo not in ('predio', 'area', 'ponto'):
            continue
        for nome in l.nomes():
            sig = _sig(nome)
            if (len(sig) >= 2 and texto.contidas(sig, alvo)) or (chave_lab and texto.normalizar(nome) == chave_lab):
                saida.append((l.chave, nome))
                break
    return saida[:5]
