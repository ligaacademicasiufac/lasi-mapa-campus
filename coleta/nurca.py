"""Leitura do PDF do NURCA "Distribuição dos Cursos de Graduação por Bloco e Sala" (campus Rio Branco).

O PDF é publicado a cada semestre na página do Calendário Acadêmico. Cada bloco tem uma tabela:
uma coluna por sala e uma linha por turno, com o curso (código) e o período que usa a sala.
Aqui o texto extraído pelo pypdf vira uma lista de blocos e salas com o uso planejado por turno.
Nenhum dado pessoal é guardado (a assinatura do documento é descartada).
"""
import io
import re
import unicodedata

from pypdf import PdfReader

TURNOS = ('Matutino', 'Vespertino', 'Noturno', 'Sábado')
RE_TURNO = re.compile(r'^(Matutino|Vespertino|Noturno|S[áa]bado)(?:\s*/\s*(\w+))?\s*(?:\(([^)]*)\))?\s*(.*)$')
RE_PERIODO = re.compile(r'^(\d{1,2}[º°ª]|-)$')
RE_SALA = re.compile(r'Sala\s+(\d+)\s*([¹²³])?')
RE_ANDAR = re.compile(r'\s*(?:\(\s*(T[ée]rreo|\d+\s*[º°]?\s*[Pp]iso)\s*\)|-\s*(T[ée]rreo|\d+\s*[º°]?\s*[Pp]iso))\s*$')
RE_CURSO = re.compile(r'^(.*?)\s*\((\d+)\)\s*$')
MESES = {'janeiro': 1, 'fevereiro': 2, 'março': 3, 'marco': 3, 'abril': 4, 'maio': 5, 'junho': 6, 'julho': 7,
         'agosto': 8, 'setembro': 9, 'outubro': 10, 'novembro': 11, 'dezembro': 12}
RODAPE = ('campus universitário, br 364', 'rio branco–ac', 'rio branco-ac', 'e-mail: nurca@')
CABECALHO = {'universidade federal do acre', 'núcleo de registro e controle acadêmico', 'coordenadoria de programação acadêmica'}


def slug(texto):
    t = unicodedata.normalize('NFKD', texto or '')
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


def chave_bloco(nome):
    """'Bloco do Centro de ... (CCJSA)' e 'Bloco do CCJSA' -> 'ccjsa'; 'Bloco Jersey Nazareno' -> 'jersey-nazareno'."""
    sigla = re.search(r'\(([A-ZÀ-Ú]{3,})\)', nome or '')
    if sigla:
        return slug(sigla.group(1))
    resto = re.sub(r'^\s*bloco\s+', '', nome or '', flags=re.I)
    resto = re.sub(r'^(do|da|de|dos|das)\s+', '', resto, flags=re.I)
    if re.fullmatch(r'[A-ZÀ-Ú]{3,}', resto.strip()):
        return slug(resto)
    if re.fullmatch(r'\d+', resto.strip()):
        return 'bloco-' + resto.strip()
    return slug(resto) or slug(nome)


def andar_de(texto):
    """'Térreo' -> 0; '1º Piso' -> 1; None se não houver."""
    if not texto:
        return None
    if texto.lower().startswith('t'):
        return 0
    m = re.match(r'(\d+)', texto)
    return int(m.group(1)) if m else None


def separar_andar(nome):
    """Tira o andar do fim do nome do bloco: 'Bloco Multidisciplinar (Térreo)' -> ('Bloco Multidisciplinar', 0)."""
    m = RE_ANDAR.search(nome)
    if not m:
        return nome.strip(), None
    return nome[:m.start()].strip(), andar_de(m.group(1) or m.group(2))


def ler_celulas(texto):
    """'Sist. de Informação (30) 8º - - Física 2º' -> [('Sist. de Informação (30)', '8º'), ('-', '-'), ('Física', '2º')]."""
    celulas, nome = [], []
    for tok in texto.split():
        if tok == '-' and not nome:
            nome = ['-']          # célula vazia: "- -" (sem curso, sem período)
        elif RE_PERIODO.match(tok):
            celulas.append((' '.join(nome), tok))
            nome = []
        else:
            nome.append(tok)
    if nome:
        celulas.append((' '.join(nome), ''))
    return celulas


def ler_curso(nome):
    """'Sist. de Informação (30)' -> ('Sist. de Informação', '30')."""
    nome = re.sub(r'[¹²³]', '', nome).strip()
    m = RE_CURSO.match(nome)
    return (m.group(1).strip(), m.group(2)) if m else (nome, '')


def _limpar_obs(texto):
    texto = re.sub(r'Curso \(Código\) Período.*$', '', texto).strip()
    return re.sub(r'\s+', ' ', texto)


def ler_texto(paginas):
    """paginas: lista de textos (um por página). Devolve o dicionário com blocos, salas e notas."""
    resultado = {'titulo': '', 'semestre': '', 'data_documento': '', 'blocos': [], 'salas': [], 'notas_gerais': [],
                 'avisos_leitura': []}
    blocos, salas = {}, {}
    bloco = None          # bloco atual (dict)
    andar = None
    colunas = []          # salas da tabela atual: [(numero, nota)]
    final = False         # chegou nas notas gerais do fim do documento
    for num_pag, texto in enumerate(paginas, start=1):
        for bruta in texto.splitlines():
            linha = bruta.strip()
            if not linha or re.fullmatch(r'\d+', linha):
                continue
            baixa = linha.lower()
            if any(baixa.startswith(r) for r in RODAPE) or baixa in CABECALHO:
                continue
            if baixa.startswith('distribuição dos cursos'):
                resultado['titulo'] = re.sub(r'\s+', ' ', linha)
                m = re.search(r'(\d)º\s+SEMESTRE\s+LETIVO\s*[–-]\s*(\d{4})', linha, re.I)
                if m:
                    resultado['semestre'] = '%s.%s' % (m.group(2), m.group(1))
                continue
            m = re.match(r'^Rio Branco,\s*Acre,\s*(\d{1,2})\s+de\s+(\w+)\s+de\s+(\d{4})', linha)
            if m:
                mes = MESES.get(m.group(2).lower())
                if mes:
                    resultado['data_documento'] = '%s-%02d-%02d' % (m.group(3), mes, int(m.group(1)))
                final = 'assinatura'
                continue
            if final == 'assinatura':
                continue  # nome e cargo de quem assinou: não guardamos
            if baixa.startswith('o ensalamento de cursos com laboratórios'):
                final = True
            if final:
                if resultado['notas_gerais'] and not re.match(r'^(distribuição|horários|o ensalamento)', baixa):
                    resultado['notas_gerais'][-1] += ' ' + linha
                else:
                    resultado['notas_gerais'].append(linha)
                continue

            # cabeçalho de bloco
            if re.match(r'^(antigo\s+)?bloco\b', baixa):
                nome = re.split(r'\s*Observa[çc][õo]es:', linha)[0].strip()
                obs = linha[len(nome):]
                nome, andar = separar_andar(nome)
                chave = chave_bloco(nome)
                if chave not in blocos:
                    blocos[chave] = {'chave': chave, 'nome': nome, 'nomes': [nome], 'observacoes': [], 'pagina': num_pag}
                elif nome not in blocos[chave]['nomes']:
                    blocos[chave]['nomes'].append(nome)
                bloco = blocos[chave]
                colunas = []
                resto = _limpar_obs(re.sub(r'^\s*Observa[çc][õo]es:\s*', '', obs))
                if resto:
                    bloco['observacoes'].append(resto)
                continue

            if bloco is None:
                continue

            if baixa.startswith('turno'):
                colunas = RE_SALA.findall(linha)
                partes = re.split(r'Observa[çc][õo]es:', linha, maxsplit=1)
                if len(partes) == 2 and _limpar_obs(partes[1]):
                    bloco['observacoes'].append(_limpar_obs(partes[1]))
                continue

            mt = RE_TURNO.match(linha)
            if mt and colunas:
                turno = 'Sábado' if mt.group(1).lower().startswith('s') else mt.group(1)
                horario = (mt.group(3) or '').strip()
                if mt.group(2):
                    horario = horario or mt.group(2).lower()
                celulas = ler_celulas(mt.group(4))
                if len(celulas) != len(colunas):
                    if all(c[0] == '-' for c in celulas):
                        celulas = [('-', '-')] * len(colunas)
                    else:
                        resultado['avisos_leitura'].append('Página %d, %s, %s: %d células para %d salas.' % (
                            num_pag, bloco['nome'], turno, len(celulas), len(colunas)))
                        continue
                for (numero, nota), (curso_txt, periodo) in zip(colunas, celulas):
                    chave = '%s-%ssala-%s' % (bloco['chave'], '' if andar is None else ('terreo-' if andar == 0 else 'piso-%d-' % andar), numero)
                    sala = salas.get(chave)
                    if not sala:
                        sala = salas[chave] = {'chave': chave, 'bloco': bloco['chave'], 'andar': andar, 'numero': numero,
                                               'nota': nota or '', 'uso': [], 'pagina': num_pag}
                    if curso_txt == '-':
                        continue
                    curso, codigo = ler_curso(curso_txt)
                    sala['uso'].append({'turno': turno, 'horario': horario, 'curso': curso, 'codigo_curso': codigo,
                                        'periodo': '' if periodo in ('-', '') else periodo.replace('°', 'º')})
                continue

            if baixa.startswith('curso (código)'):
                continue
            # texto solto entre tabelas: observação do bloco atual
            texto_obs = _limpar_obs(re.sub(r'^\s*Observa[çc][õo]es:\s*', '', linha))
            if texto_obs:
                anterior = bloco['observacoes'][-1].rstrip() if bloco['observacoes'] else ''
                if anterior and not re.match(r'^\d+\.', texto_obs) and not anterior.endswith(('.', ':')):
                    bloco['observacoes'][-1] = anterior + ' ' + texto_obs
                else:
                    bloco['observacoes'].append(texto_obs)
    resultado['blocos'] = list(blocos.values())
    resultado['salas'] = sorted(salas.values(), key=lambda s: (s['bloco'], -1 if s['andar'] is None else s['andar'], int(s['numero'])))
    return resultado


def ler_pdf(conteudo):
    leitor = PdfReader(io.BytesIO(conteudo))
    paginas = [(p.extract_text() or '') for p in leitor.pages]
    return ler_texto(paginas)
