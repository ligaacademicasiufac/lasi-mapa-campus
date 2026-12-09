"""Páginas públicas da UFAC (www.ufac.br) com informação sobre blocos e salas.

1. Calendário Acadêmico: link do PDF do NURCA "Distribuição dos Cursos de Graduação por Bloco e Sala"
   (o mais recente) -> salas e uso planejado por turno (ver coleta/nurca.py).
2. Páginas dos cursos do CCET na PROGRAD: "Localização da coordenação" e horário de funcionamento.
3. Página "Cursos de Graduação": qual curso pertence a qual centro (para marcar as salas do CCET).
4. Comunicado da Reitoria de 06/11/2026: denominação antiga e atual de alguns blocos.

O robots.txt de www.ufac.br permite a coleta. O cliente espera 1,1 s entre requisições.
Não guardamos nomes, e-mails nem telefones de pessoas.
"""
import re
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from coleta import nurca
from coleta.cliente import ErroColeta

CALENDARIO = 'https://www.ufac.br/site/academico/calendario-academico'
CURSOS = 'https://www.ufac.br/site/cursos'
COMUNICADO_BLOCOS = 'https://www.ufac.br/site/comunicados-informes/2026/comunicado-reitoria-8'
PROGRAD = 'https://www.ufac.br/site/ufac/prograd/cursos/rio-branco/'
CURSOS_CCET = [
    ('Sistemas de Informação', PROGRAD + 'bacharelado/sistemas-de-informacao'),
    ('Engenharia Civil', PROGRAD + 'bacharelado/engenharia-civil'),
    ('Engenharia Elétrica', PROGRAD + 'bacharelado/engenharia-eletrica'),
    ('Matemática', PROGRAD + 'licenciatura/matematica'),
]
RE_LOCAL = re.compile(r'Bloco\s+([A-Z])\s*-?\s*(\d{1,2})\s*(?:-\s*(T[ée]rreo|\d+\s*[º°]?\s*(?:piso|andar)))?\s*,?\s*(.*)$', re.I)


def _soup(html):
    return BeautifulSoup(html, 'lxml')


def _url_arquivo(url):
    """No Plone, o endereço que termina em 'arquivo.pdf/view' é a página de visualização; o arquivo fica sem o '/view'."""
    return re.sub(r'/view/?$', '', url)


def achar_pdf_nurca(html, base=CALENDARIO):
    """Procura no Calendário Acadêmico os links "Distribuição ... por Bloco" e escolhe o semestre mais recente."""
    achados = []
    for a in _soup(html).find_all('a', href=True):
        texto = ' '.join(a.get_text(' ').split())
        if not re.search(r'distribui\S+\s.*\bbloco', texto, re.I):
            continue
        m = re.search(r'(\d)º\s+Semestre\s+Letivo\s*(?:de\s*)?[–-]?\s*(\d{4})', texto, re.I) or \
            re.search(r'(\d)º\s+Semestre.*?(\d{4})', texto, re.I)
        ordem = (int(m.group(2)), int(m.group(1))) if m else (0, 0)
        pub = re.search(r'Publicado em:?\s*(\d{2})/(\d{2})/(\d{4})', texto, re.I)
        achados.append({'titulo': texto, 'url': _url_arquivo(urljoin(base, a['href'])), 'ordem': ordem,
                        'semestre': '%d.%d' % ordem if m else '',
                        'publicado_em': '%s-%s-%s' % (pub.group(3), pub.group(2), pub.group(1)) if pub else ''})
    if not achados:
        return None
    return max(achados, key=lambda x: x['ordem'])


def ler_coordenacao(html):
    """Extrai 'Localização da coordenação' e 'Horário de funcionamento da coordenação' da página do curso."""
    soup = _soup(html)
    titulo = (soup.title.get_text() if soup.title else '').split('—')[0].strip()

    def valor_antes(rotulo):
        alvo = soup.find(string=re.compile(rotulo, re.I))
        if not alvo:
            return ''
        bloco = alvo.find_parent('div')
        partes = []
        anterior = bloco.find_previous_sibling('div') if bloco else None
        # o valor fica nas divs logo antes do rótulo (em negrito)
        while anterior is not None and anterior.get_text(strip=True) and not re.search(r'coordena', anterior.get_text(), re.I):
            partes.insert(0, ' '.join(anterior.get_text(' ').split()))
            anterior = anterior.find_previous_sibling('div')
        return ' '.join(partes).strip()

    local = valor_antes(r'Localiza\S+ da coordena')
    horario = valor_antes(r'Hor\S+ de funcionamento da coordena')
    return {'curso_pagina': titulo, 'local_texto': local, 'horario_texto': horario}


def interpretar_local(texto):
    """'Bloco A06 - Térreo, sala 04' -> {'bloco': 'A06', 'andar': 0, 'sala': '04'}."""
    m = RE_LOCAL.search(texto or '')
    if not m:
        return {'bloco': '', 'andar': None, 'sala': ''}
    andar = nurca.andar_de(m.group(3)) if m.group(3) else None
    sala = re.search(r'sala\s+(\d+[A-Za-z]?)', m.group(4) or '', re.I)
    return {'bloco': '%s%02d' % (m.group(1).upper(), int(m.group(2))), 'andar': andar, 'sala': sala.group(1) if sala else ''}


def ler_centros(html):
    """Página 'Cursos de Graduação': {centro: [cursos]} do campus Rio Branco."""
    soup = _soup(html)
    corpo = soup.find(id='content') or soup
    linhas = [' '.join(x.split()) for x in corpo.get_text('\n').splitlines()]
    centros, atual = {}, None
    for linha in linhas:
        if not linha:
            continue
        if linha.lower().startswith('campus floresta'):
            break
        m = re.match(r'^([A-Z]{3,6})\s*[–-]\s*Centro', linha)
        if m:
            atual = m.group(1)
            centros[atual] = []
            continue
        if atual and len(linha) < 60 and not linha.lower().startswith('campus'):
            centros[atual].append(linha)
    return centros


def ler_comunicado_blocos(html):
    """Itens 'Omar Sabino: Estacionamento G - Bloco G1 - Salas de Engenharia Civil'."""
    soup = _soup(html)
    corpo = soup.find(id='content') or soup
    itens = []
    for el in corpo.find_all(['li', 'p']):
        texto = ' '.join(el.get_text(' ').split()).lstrip('-–• ').strip()
        m = re.match(r'^(.+?):\s*Estacionamento\s+([A-Z])\s*[-–]\s*Bloco\s+([A-Z])\s*(\d{1,2})\s*[-–]\s*(.+)$', texto)
        if m:
            itens.append({'nome_antigo': m.group(1).strip(), 'estacionamento': m.group(2),
                          'bloco': '%s%02d' % (m.group(3), int(m.group(4))), 'uso': m.group(5).strip()})
    publicado = ''
    m = re.search(r'publicado\s*:?\s*(\d{2})/(\d{2})/(\d{4})', corpo.get_text(' '), re.I)
    if m:
        publicado = '%s-%s-%s' % (m.group(3), m.group(2), m.group(1))
    return itens, publicado


def coletar(cliente, registrar=print, agora=None):
    """Devolve o dicionário salvo em data/ufac_espacos.json."""
    agora = agora or datetime.now().astimezone().isoformat(timespec='seconds')
    saida = {'coletado_em': agora, 'nurca': None, 'coordenacoes': [], 'centros': {}, 'blocos_reitoria': None, 'avisos': []}

    # 1. PDF do NURCA
    cal = cliente.texto(CALENDARIO)
    link = achar_pdf_nurca(cal)
    if not link:
        raise ErroColeta('Não achei o link da distribuição de salas no Calendário Acadêmico.')
    registrar('  NURCA: %s' % link['titulo'])
    pdf = cliente.baixar(link['url'], timeout=90)
    if not pdf.startswith(b'%PDF'):
        raise ErroColeta('O link da distribuição de salas não devolveu um PDF.')
    lido = nurca.ler_pdf(pdf)
    if not lido['salas']:
        raise ErroColeta('O PDF do NURCA não tem salas que o leitor reconheça (o formato pode ter mudado).')
    lido.update({'fonte_url': link['url'], 'pagina_url': CALENDARIO, 'titulo_link': link['titulo'],
                 'publicado_em': link['publicado_em'], 'semestre': lido['semestre'] or link['semestre']})
    saida['nurca'] = lido
    registrar('  NURCA: %d blocos e %d salas lidos.' % (len(lido['blocos']), len(lido['salas'])))
    for aviso in lido['avisos_leitura']:
        saida['avisos'].append(aviso)

    # 2. Centros e cursos
    try:
        saida['centros'] = ler_centros(cliente.texto(CURSOS))
        saida['centros_url'] = CURSOS
    except ErroColeta as erro:
        saida['avisos'].append('Lista de cursos por centro: %s' % erro)

    # 3. Coordenações dos cursos do CCET
    for curso, url in CURSOS_CCET:
        try:
            dados = ler_coordenacao(cliente.texto(url))
        except ErroColeta as erro:
            saida['avisos'].append('Coordenação de %s: %s' % (curso, erro))
            continue
        local = interpretar_local(dados['local_texto'])
        saida['coordenacoes'].append({'curso': curso, 'centro': 'CCET', 'fonte_url': url, **dados, **local})
    registrar('  Coordenações do CCET: %d páginas lidas.' % len(saida['coordenacoes']))

    # 4. Comunicado com nomes antigos e atuais dos blocos
    try:
        itens, publicado = ler_comunicado_blocos(cliente.texto(COMUNICADO_BLOCOS))
        saida['blocos_reitoria'] = {'fonte_url': COMUNICADO_BLOCOS, 'publicado_em': publicado, 'itens': itens}
    except ErroColeta as erro:
        saida['avisos'].append('Comunicado da Reitoria sobre os blocos: %s' % erro)
    return saida
