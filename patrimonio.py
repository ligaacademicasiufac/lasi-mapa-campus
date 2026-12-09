"""Patrimônio por sala (pacote C, Acervo; pedido da equipe LASI de 05/12/2026). Uso interno.

Para quem cuida do patrimônio (papel "patrimonio" e a administração): bens por sala com número de tombamento,
descrição, categoria, marca, modelo, número de série, estado de conservação, situação (em uso, ocioso, em manutenção,
baixado), setor responsável, data de aquisição, valor (opcional), fotos, observações e última conferência.

- Importação do CSV exportado pelo sistema de patrimônio da UFAC, com um passo para dizer qual coluna é qual e em
  qual sala do mapa fica cada localização do arquivo. É o ponto de troca para uma integração direta no futuro.
- Conferência no celular: abre a sala (ou lê o QR da porta), lista os bens esperados e marca encontrado, não
  encontrado, achado aqui mas registrado em outra sala, estado mudou ou bem sem cadastro; lê o código de barras da
  plaqueta com o BarcodeDetector do navegador, quando existe (foto pela câmera do celular, sem liberar a câmera na página).
- Relatório por sala e por bloco com as divergências, para imprimir e assinar.

Nada daqui vai para páginas públicas nem para os dados abertos. A página pública da sala só mostra o resumo de
recursos que a equipe escolhe (ex.: "Projetor: sim"), por categoria, sem dado de bem nenhum.
"""
import csv
import hashlib
import io
import json
import re
import secrets
from datetime import datetime

from flask import Response, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for

import auditoria
import cadastro
import config
import db
import seguranca
import texto as texto_mod

ESTADOS = {'novo': 'Novo', 'bom': 'Bom', 'regular': 'Regular', 'ruim': 'Ruim', 'inservivel': 'Inservível'}
SITUACOES = {'em_uso': 'Em uso', 'ocioso': 'Ocioso', 'em_manutencao': 'Em manutenção', 'baixado': 'Baixado'}
RESULTADOS = {'encontrado': 'Encontrado', 'nao_encontrado': 'Não encontrado', 'outra_sala': 'Achado aqui, registrado em outra sala',
              'estado_mudou': 'Estado mudou', 'novo': 'Bem sem cadastro'}
CAMPOS = [  # campo do app, rótulo, obrigatório, sinônimos no cabeçalho do arquivo (sem acento, minúsculas)
    ('tombamento', 'Número de tombamento', True, ['tombamento', 'tombo', 'patrimonio', 'numero patrimonio', 'n patrimonio', 'plaqueta',
                                                  'numero tombamento', 'nr tombamento', 'n tombamento', 'codigo bem', 'num tombamento']),
    ('descricao', 'Descrição', True, ['descricao', 'denominacao', 'descricao do bem', 'material', 'bem', 'item', 'especificacao']),
    ('categoria', 'Categoria', False, ['categoria', 'classe', 'grupo', 'grupo material', 'conta contabil', 'natureza', 'tipo']),
    ('marca', 'Marca', False, ['marca', 'fabricante']),
    ('modelo', 'Modelo', False, ['modelo']),
    ('numero_serie', 'Número de série', False, ['numero de serie', 'numero serie', 'n serie', 'serie', 'serial']),
    ('estado', 'Estado de conservação', False, ['estado de conservacao', 'estado', 'conservacao']),
    ('situacao', 'Situação', False, ['situacao', 'status']),
    ('setor_responsavel', 'Setor responsável', False, ['setor responsavel', 'setor', 'unidade responsavel', 'unidade', 'lotacao',
                                                         'responsavel']),
    ('data_aquisicao', 'Data de aquisição', False, ['data de aquisicao', 'data aquisicao', 'aquisicao', 'data de entrada',
                                                     'data entrada', 'data tombamento', 'data incorporacao']),
    ('valor', 'Valor (R$)', False, ['valor de aquisicao', 'valor aquisicao', 'valor', 'valor atual', 'valor unitario']),
    ('local_texto', 'Localização (como está no sistema)', False, ['localizacao', 'local', 'ambiente', 'sala', 'localidade',
                                                                   'endereco']),
    ('observacoes', 'Observações', False, ['observacoes', 'observacao', 'obs']),
]
ARQUIVO_MAX = int(2.5 * 1024 * 1024)
LINHAS_MAX = 20000
LOCAIS_MAX = 400
RE_TOMBAMENTO = re.compile(r'^[0-9A-Za-z./-]{1,40}$')
RE_TOKEN = re.compile(r'^[A-Za-z0-9_-]{16,64}$')
so_patrimonio = seguranca.requer('patrimonio')


class ErroPatrimonio(ValueError):
    """Erro de validação com mensagem em português."""


def base():
    return current_app.extensions['repositorio'].atual()


def agora_iso():
    return config.agora().isoformat(timespec='seconds')


def quem():
    return auditoria.quem()[1]


def registrar(acao, detalhe, categoria='patrimonio'):
    auditoria.registrar(acao, detalhe, categoria=categoria)


def limpar_tombamento(valor):
    t = re.sub(r'\s+', '', (valor or '').strip())
    if not t or not RE_TOMBAMENTO.match(t):
        return ''
    return t


# =============================================================================================== salas e blocos
def todas_salas():
    """Todas as salas (inclusive restritas: o patrimônio é interno), por chave."""
    return {s['chave']: s for s in cadastro.salas(base(), incluir_ocultas=True)}


def sala_ou_404(chave):
    s = cadastro.sala(base(), chave)
    if s is None:
        abort(404)
    return s


def bens(sala_chave=None, incluir_baixados=True):
    sql, params = 'SELECT * FROM patrimonio_bem', []
    if sala_chave is not None:
        sql += ' WHERE sala_chave = ?'
        params.append(sala_chave)
        if not incluir_baixados:
            sql += " AND situacao != 'baixado'"
    return [dict(r) for r in db.todos(sql + ' ORDER BY tombamento', params)]


def bem(bid):
    r = db.um('SELECT * FROM patrimonio_bem WHERE id = ?', (bid,))
    return dict(r) if r else None


def por_tombamento(t):
    r = db.um('SELECT * FROM patrimonio_bem WHERE tombamento = ?', (t,))
    return dict(r) if r else None


def conferencias(sala_chave, so_concluidas=False):
    sql = 'SELECT * FROM patrimonio_conferencia WHERE sala_chave = ?' + (" AND situacao = 'concluida'" if so_concluidas else '')
    return [dict(r) for r in db.todos(sql + ' ORDER BY id DESC', (sala_chave,))]


def itens_conferencia(cid):
    return [dict(r) for r in db.todos('SELECT * FROM patrimonio_conferencia_item WHERE conferencia_id = ? ORDER BY id', (cid,))]


def resumo_blocos():
    """Blocos com bens: salas, bens, última conferência concluída e divergências da última de cada sala."""
    salas = todas_salas()
    blocos = {}
    contagem = {r['sala_chave']: r['n'] for r in db.todos("SELECT sala_chave, COUNT(*) AS n FROM patrimonio_bem WHERE situacao != 'baixado' "
                                                         'GROUP BY sala_chave')}
    for chave, n in contagem.items():
        s = salas.get(chave)
        loc = s['local'] if s else None
        k = loc.chave if loc is not None else ('' if s else '-')
        b = blocos.setdefault(k, {'chave': k, 'nome': loc.nome if loc is not None else ('Prédio não localizado no mapa' if s else 'Sem sala ligada'),
                                  'salas': 0, 'bens': 0, 'conferidas': 0, 'divergencias': 0, 'ultima': ''})
        b['bens'] += n
        if not chave:
            continue
        b['salas'] += 1
        ultima = next(iter(conferencias(chave, so_concluidas=True)), None)
        if ultima:
            b['conferidas'] += 1
            b['ultima'] = max(b['ultima'], ultima['concluida_em'] or '')
            b['divergencias'] += sum(1 for i in itens_conferencia(ultima['id']) if i['resultado'] != 'encontrado')
    return sorted(blocos.values(), key=lambda b: (b['chave'] in ('', '-'), b['nome'].lower()))


# =============================================================================================== cadastro de bens
def _data(valor):
    valor = (valor or '').strip()
    for formato in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d/%m/%y'):
        try:
            return datetime.strptime(valor[:10], formato).date().isoformat()
        except ValueError:
            continue
    return None


def _valor(valor):
    v = re.sub(r'[^0-9,.-]', '', (valor or '').strip())
    if not v:
        return None
    if ',' in v:
        v = v.replace('.', '').replace(',', '.')
    try:
        n = float(v)
    except ValueError:
        return None
    return n if 0 <= n < 1e9 else None


def _estado(valor):
    t = texto_mod.normalizar(valor)
    if not t:
        return ''
    for chave, palavras in (('inservivel', ('inservivel', 'irrecuperavel', 'sucata')), ('novo', ('novo',)),
                            ('ruim', ('ruim', 'pessimo', 'precario')), ('regular', ('regular',)), ('bom', ('bom', 'otimo'))):
        if any(p in t.split() for p in palavras):
            return chave
    return None


def _situacao(valor):
    t = texto_mod.normalizar(valor)
    if not t:
        return ''
    for chave, palavras in (('baixado', ('baixado', 'baixa', 'alienado', 'descartado')), ('em_manutencao', ('manutencao', 'conserto')),
                            ('ocioso', ('ocioso',)), ('em_uso', ('uso', 'ativo', 'utilizacao'))):
        if any(p in t.split() for p in palavras):
            return chave
    return None


def ler_form_bem(form, atual=None):
    tomb = limpar_tombamento(form.get('tombamento'))
    if not tomb:
        raise ErroPatrimonio('Número de tombamento: use letras, números, ponto, barra ou hífen (até 40).')
    outro = por_tombamento(tomb)
    if outro and (atual is None or outro['id'] != atual['id']):
        raise ErroPatrimonio('Já existe um bem com o tombamento %s.' % tomb)
    descricao = ' '.join((form.get('descricao') or '').split())[:300]
    if len(descricao) < 3:
        raise ErroPatrimonio('Escreva a descrição do bem.')
    estado = form.get('estado', '')
    situacao = form.get('situacao', 'em_uso')
    if estado and estado not in ESTADOS:
        raise ErroPatrimonio('Estado de conservação fora da lista.')
    if situacao not in SITUACOES:
        raise ErroPatrimonio('Situação fora da lista.')
    sala_chave = form.get('sala_chave', '')
    if sala_chave and cadastro.sala(base(), sala_chave) is None:
        raise ErroPatrimonio('Escolha a sala na lista.')
    data = form.get('data_aquisicao', '').strip()
    data_iso = _data(data) if data else None
    if data and not data_iso:
        raise ErroPatrimonio('Data de aquisição: use DD/MM/AAAA.')
    if data_iso and data_iso > config.hoje().isoformat():
        raise ErroPatrimonio('A data de aquisição não pode ser no futuro.')
    valor = form.get('valor', '').strip()
    valor_n = _valor(valor) if valor else None
    if valor and valor_n is None:
        raise ErroPatrimonio('Valor: use números (ex.: 1.234,56).')
    curto = lambda k, n: ' '.join((form.get(k) or '').split())[:n]  # noqa: E731
    return {'tombamento': tomb, 'descricao': descricao, 'categoria': curto('categoria', 120), 'marca': curto('marca', 80),
            'modelo': curto('modelo', 80), 'numero_serie': curto('numero_serie', 80), 'estado': estado, 'situacao': situacao,
            'setor_responsavel': curto('setor_responsavel', 160), 'data_aquisicao': data_iso, 'valor': valor_n,
            'sala_chave': sala_chave, 'local_texto': curto('local_texto', 200), 'observacoes': (form.get('observacoes') or '').strip()[:1000]}


COLUNAS_BEM = ('tombamento', 'descricao', 'categoria', 'marca', 'modelo', 'numero_serie', 'estado', 'situacao', 'setor_responsavel',
               'data_aquisicao', 'valor', 'sala_chave', 'local_texto', 'observacoes')


def gravar_bem(dados, atual=None, origem='equipe', importacao_id=None):
    agora = agora_iso()
    if atual:
        campos = [c for c in COLUNAS_BEM if c in dados]
        db.executar('UPDATE patrimonio_bem SET %s, atualizado_em = ?, atualizado_por = ? WHERE id = ?' % ', '.join('%s = ?' % c for c in campos),
                    [dados[c] for c in campos] + [agora, quem(), atual['id']])
        return atual['id']
    valores = [dados.get(c, '' if c not in ('data_aquisicao', 'valor') else None) for c in COLUNAS_BEM]
    valores[COLUNAS_BEM.index('situacao')] = dados.get('situacao') or 'em_uso'
    cur = db.executar('INSERT INTO patrimonio_bem (%s, origem, importacao_id, criado_em, atualizado_em, atualizado_por) VALUES (%s, ?, ?, ?, ?, ?)'
                      % (', '.join(COLUNAS_BEM), ', '.join('?' for _ in COLUNAS_BEM)), valores + [origem, importacao_id, agora, agora, quem()])
    return cur.lastrowid


def resumo_publico(sala_chave):
    """Rótulos que a equipe escolheu mostrar na página pública da sala (ex.: ["Projetor"]), e de quando é a informação."""
    if not sala_chave:
        return None
    linhas = db.todos("SELECT DISTINCT r.rotulo FROM patrimonio_resumo_publico r JOIN patrimonio_bem b ON b.categoria = r.categoria "
                      "WHERE b.sala_chave = ? AND b.situacao = 'em_uso' ORDER BY r.rotulo", (sala_chave,))
    if not linhas:
        return None
    ultima = db.um("SELECT MAX(concluida_em) AS q FROM patrimonio_conferencia WHERE sala_chave = ? AND situacao = 'concluida'", (sala_chave,))
    importado = db.um('SELECT MAX(i.importado_em) AS q FROM patrimonio_importacao i JOIN patrimonio_bem b ON b.importacao_id = i.id '
                      'WHERE b.sala_chave = ?', (sala_chave,))
    return {'rotulos': [r['rotulo'] for r in linhas], 'conferido_em': ultima['q'] if ultima else None,
            'importado_em': importado['q'] if importado else None}


# =============================================================================================== importação do CSV
def ler_csv(dados):
    """Bytes do CSV -> (cabeçalho, linhas). Aceita UTF-8 (com ou sem BOM) e Windows-1252; ponto e vírgula, vírgula ou tab."""
    texto = None
    for codificacao in ('utf-8-sig', 'cp1252'):
        try:
            texto = dados.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    if texto is None or '\x00' in texto:
        raise ErroPatrimonio('O arquivo não é um CSV de texto (UTF-8 ou Windows-1252).')
    try:
        dialeto = csv.Sniffer().sniff(texto[:4096], delimiters=';,\t|')
        delimitador = dialeto.delimiter
    except csv.Error:
        delimitador = ';'
    linhas = [l for l in csv.reader(io.StringIO(texto), delimiter=delimitador) if any(c.strip() for c in l)]
    if len(linhas) < 2:
        raise ErroPatrimonio('O arquivo precisa ter o cabeçalho e pelo menos uma linha.')
    if len(linhas) > LINHAS_MAX + 1:
        raise ErroPatrimonio('O arquivo tem mais de %d linhas. Divida por unidade ou bloco.' % LINHAS_MAX)
    cabecalho = [c.strip()[:80] for c in linhas[0]][:60]
    return cabecalho, [l[:len(cabecalho)] + [''] * (len(cabecalho) - len(l)) for l in linhas[1:]]


def adivinhar(cabecalho):
    """Campo do app -> índice da coluna, pelo nome do cabeçalho: primeiro nomes iguais (em todos os campos), depois
    cabeçalhos que contêm um sinônimo, do sinônimo mais longo (mais específico) para o mais curto."""
    norm = [texto_mod.normalizar(c) for c in cabecalho]
    saida, usados = {}, set()
    for campo, _, _, sinonimos in CAMPOS:
        achou = next((i for s in sinonimos for i, n in enumerate(norm) if n == s and i not in usados), None)
        if achou is not None:
            saida[campo] = achou
            usados.add(achou)
    pares = sorted(((len(s), campo, s) for campo, _, _, sinonimos in CAMPOS if campo not in saida for s in sinonimos), reverse=True)
    for _, campo, s in pares:
        if campo in saida:
            continue
        achou = next((i for i, n in enumerate(norm) if i not in usados and (' %s ' % s) in (' %s ' % n)), None)
        if achou is not None:
            saida[campo] = achou
            usados.add(achou)
    return saida


def sala_para_local(texto_local, salas):
    """Sala do mapa para uma localização do arquivo, só quando o código ou o nome completo da sala bate (sem chute)."""
    n = texto_mod.normalizar(texto_local)
    if not n:
        return ''
    for s in salas.values():
        if s['codigo'] and texto_mod.normalizar(s['codigo']) == n:
            return s['chave']
    for s in salas.values():
        if texto_mod.normalizar(s['titulo']) == n:
            return s['chave']
    for s in salas.values():
        if s['codigo'] and (' %s ' % texto_mod.normalizar(s['codigo'])) in (' %s ' % n):
            return s['chave']
    return ''


def guardar_importacao(dados, nome):
    cabecalho, linhas = ler_csv(dados)
    token = secrets.token_urlsafe(18)
    from historias import pasta
    (pasta('tmp') / ('importacao-%s.json' % token)).write_text(
        json.dumps({'nome': nome[:120], 'cabecalho': cabecalho, 'linhas': linhas, 'por': quem(), 'em': agora_iso()}, ensure_ascii=False),
        encoding='utf-8')
    return token


def carregar_importacao(token):
    if not RE_TOKEN.match(token or ''):
        abort(404)
    from historias import pasta
    arquivo = pasta('tmp') / ('importacao-%s.json' % token)
    if not arquivo.is_file():
        abort(404)
    d = json.loads(arquivo.read_text(encoding='utf-8'))
    if d.get('por') != quem():
        abort(404)
    return d, arquivo


def locais_do_arquivo(d, mapa):
    i = mapa.get('local_texto')
    if i is None:
        return []
    vistos = []
    for l in d['linhas']:
        v = ' '.join(l[i].split()) if i < len(l) else ''
        if v and v not in vistos:
            vistos.append(v)
        if len(vistos) >= LOCAIS_MAX:
            break
    return vistos


def importar(d, mapa, salas_por_local):
    """Cria ou atualiza os bens pelo tombamento. Só as colunas escolhidas mudam um bem que já existe."""
    if 'tombamento' not in mapa or 'descricao' not in mapa:
        raise ErroPatrimonio('Escolha as colunas do número de tombamento e da descrição.')
    cur = db.executar('INSERT INTO patrimonio_importacao (arquivo_nome, linhas, criados, atualizados, ignorados, mapeamento, importado_em, '
                      'importado_por) VALUES (?, 0, 0, 0, 0, ?, ?, ?)',
                      (d['nome'], json.dumps({c: d['cabecalho'][i] for c, i in mapa.items()}, ensure_ascii=False), agora_iso(), quem()))
    iid = cur.lastrowid
    criados = atualizados = 0
    ignorados = []
    vistos = set()
    con = db.obter()
    for n, linha in enumerate(d['linhas'], 2):
        def col(campo):
            i = mapa.get(campo)
            return linha[i].strip() if i is not None and i < len(linha) else ''
        tomb = limpar_tombamento(col('tombamento'))
        descricao = ' '.join(col('descricao').split())[:300]
        if not tomb:
            ignorados.append('linha %d: sem número de tombamento válido' % n)
            continue
        if not descricao:
            ignorados.append('linha %d (%s): sem descrição' % (n, tomb))
            continue
        if tomb in vistos:
            ignorados.append('linha %d (%s): tombamento repetido no arquivo' % (n, tomb))
            continue
        vistos.add(tomb)
        dados = {'tombamento': tomb, 'descricao': descricao}
        notas = []
        for campo in ('categoria', 'marca', 'modelo', 'numero_serie', 'setor_responsavel', 'local_texto', 'observacoes'):
            if campo in mapa:
                dados[campo] = ' '.join(col(campo).split())[:200 if campo != 'observacoes' else 1000]
        if 'estado' in mapa:
            e = _estado(col('estado'))
            if e is None:
                notas.append('estado no sistema: %s' % col('estado')[:60])
                e = ''
            dados['estado'] = e
        if 'situacao' in mapa:
            s = _situacao(col('situacao'))
            if s is None:
                notas.append('situação no sistema: %s' % col('situacao')[:60])
                s = ''
            if s:
                dados['situacao'] = s
        if 'data_aquisicao' in mapa and col('data_aquisicao'):
            dados['data_aquisicao'] = _data(col('data_aquisicao'))
            if dados['data_aquisicao'] is None:
                notas.append('data de aquisição no sistema: %s' % col('data_aquisicao')[:30])
        if 'valor' in mapa and col('valor'):
            dados['valor'] = _valor(col('valor'))
        if 'local_texto' in mapa:
            sala = salas_por_local.get(' '.join(col('local_texto').split()), '')
            if sala:
                dados['sala_chave'] = sala
        if notas:
            dados['observacoes'] = ('%s %s' % (dados.get('observacoes', ''), '(%s)' % '; '.join(notas))).strip()[:1000]
        atual = por_tombamento(tomb)
        gravar_bem(dados, atual, origem='importacao', importacao_id=iid)
        if atual:
            atualizados += 1
        else:
            criados += 1
    con.execute('UPDATE patrimonio_importacao SET linhas = ?, criados = ?, atualizados = ?, ignorados = ? WHERE id = ?',
                (len(d['linhas']), criados, atualizados, len(ignorados), iid))
    con.commit()
    registrar('patrimônio importado (CSV)', '%s: %d linhas, %d criados, %d atualizados, %d ignorados' % (
        d['nome'], len(d['linhas']), criados, atualizados, len(ignorados)))
    return {'id': iid, 'linhas': len(d['linhas']), 'criados': criados, 'atualizados': atualizados, 'ignorados': ignorados}


CABECALHO_EXPORTACAO = ['tombamento', 'descricao', 'categoria', 'marca', 'modelo', 'numero_serie', 'estado_conservacao', 'situacao',
                        'setor_responsavel', 'data_aquisicao', 'valor', 'sala_chave', 'sala', 'predio', 'localizacao_no_sistema',
                        'ultima_conferencia', 'observacoes']


def linhas_exportacao():
    salas = todas_salas()
    for b in bens():
        s = salas.get(b['sala_chave'])
        yield [b['tombamento'], b['descricao'], b['categoria'], b['marca'], b['modelo'], b['numero_serie'], ESTADOS.get(b['estado'], ''),
               SITUACOES.get(b['situacao'], b['situacao']), b['setor_responsavel'], b['data_aquisicao'] or '',
               ('%.2f' % b['valor']).replace('.', ',') if b['valor'] is not None else '', b['sala_chave'], s['titulo'] if s else '',
               s['local'].nome if s and s['local'] is not None else '', b['local_texto'], b['ultima_conferencia'] or '', b['observacoes']]


# =============================================================================================== conferência
def conferencia(cid):
    r = db.um('SELECT * FROM patrimonio_conferencia WHERE id = ?', (cid,))
    if r is None:
        abort(404)
    return dict(r)


def abrir_conferencia(sala_chave):
    aberta = db.um("SELECT id FROM patrimonio_conferencia WHERE sala_chave = ? AND situacao = 'aberta' ORDER BY id DESC LIMIT 1", (sala_chave,))
    if aberta:
        return aberta['id'], False
    cur = db.executar('INSERT INTO patrimonio_conferencia (sala_chave, iniciada_em, iniciada_por) VALUES (?, ?, ?)',
                      (sala_chave, agora_iso(), quem()))
    registrar('conferência de patrimônio iniciada', 'conferência #%d na sala %s' % (cur.lastrowid, sala_chave))
    return cur.lastrowid, True


def marcar(c, tombamento, resultado=None, estado_novo='', descricao='', observacao=''):
    """Marca um bem na conferência. Sem resultado, decide pelo cadastro: desta sala, de outra sala ou sem cadastro."""
    if c['situacao'] != 'aberta':
        raise ErroPatrimonio('Esta conferência já foi concluída.')
    tomb = limpar_tombamento(tombamento)
    if not tomb:
        raise ErroPatrimonio('Número de tombamento inválido.')
    b = por_tombamento(tomb)
    if resultado is None or resultado == '':
        if b is None:
            resultado = 'novo'
        elif b['sala_chave'] == c['sala_chave']:
            resultado = 'encontrado'
        else:
            resultado = 'outra_sala'
    if resultado not in RESULTADOS:
        raise ErroPatrimonio('Resultado fora da lista.')
    if resultado in ('encontrado', 'nao_encontrado', 'estado_mudou') and (b is None or b['sala_chave'] != c['sala_chave']):
        if b is None:
            raise ErroPatrimonio('O tombamento %s não está no cadastro: marque como bem sem cadastro.' % tomb)
        resultado = 'outra_sala' if resultado != 'nao_encontrado' else resultado
    if resultado == 'estado_mudou' and estado_novo not in ESTADOS:
        raise ErroPatrimonio('Escolha o estado de conservação que você viu.')
    descricao = ' '.join((descricao or '').split())[:300]
    if resultado == 'novo' and len(descricao) < 3:
        raise ErroPatrimonio('Bem sem cadastro: escreva o que é (ex.: cadeira giratória preta).')
    db.executar('INSERT INTO patrimonio_conferencia_item (conferencia_id, bem_id, tombamento, resultado, estado_novo, descricao, observacao, '
                'marcado_em, marcado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (conferencia_id, tombamento) DO UPDATE SET '
                'bem_id = excluded.bem_id, resultado = excluded.resultado, estado_novo = excluded.estado_novo, descricao = excluded.descricao, '
                'observacao = excluded.observacao, marcado_em = excluded.marcado_em, marcado_por = excluded.marcado_por',
                (c['id'], b['id'] if b else None, tomb, resultado, estado_novo if resultado == 'estado_mudou' else '', descricao,
                 ' '.join((observacao or '').split())[:300], agora_iso(), quem()))
    return resultado, b


def desmarcar(c, tombamento):
    if c['situacao'] != 'aberta':
        raise ErroPatrimonio('Esta conferência já foi concluída.')
    db.executar('DELETE FROM patrimonio_conferencia_item WHERE conferencia_id = ? AND tombamento = ?', (c['id'], limpar_tombamento(tombamento)))


def estado_conferencia(c):
    """Esperados (bens da sala, menos os baixados) com a marca de cada um, e os extras (outra sala e sem cadastro)."""
    marcas = {i['tombamento']: i for i in itens_conferencia(c['id'])}
    esperados = []
    for b in bens(c['sala_chave'], incluir_baixados=False):
        esperados.append({'bem': b, 'marca': marcas.pop(b['tombamento'], None)})
    extras = list(marcas.values())
    feitos = sum(1 for e in esperados if e['marca'])
    return {'esperados': esperados, 'extras': extras, 'feitos': feitos, 'total': len(esperados),
            'pct': round(100 * feitos / len(esperados)) if esperados else 100}


def concluir(c, form):
    if c['situacao'] != 'aberta':
        raise ErroPatrimonio('Esta conferência já foi concluída.')
    nome = ' '.join((form.get('conferente_nome') or '').split())[:120]
    if len(nome) < 3:
        raise ErroPatrimonio('Escreva o nome de quem conferiu (vai no relatório para assinatura).')
    if form.get('declaro') != '1':
        raise ErroPatrimonio('Marque a declaração de que você conferiu a sala.')
    setor = ' '.join((form.get('conferente_setor') or '').split())[:120]
    obs = (form.get('observacoes') or '').strip()[:1000]
    estado = estado_conferencia(c)
    agora = agora_iso()
    hoje = config.hoje().isoformat()
    for e in estado['esperados']:
        if not e['marca']:
            db.executar('INSERT INTO patrimonio_conferencia_item (conferencia_id, bem_id, tombamento, resultado, observacao, marcado_em, '
                        "marcado_por) VALUES (?, ?, ?, 'nao_encontrado', 'não marcado até a conclusão', ?, ?)",
                        (c['id'], e['bem']['id'], e['bem']['tombamento'], agora, quem()))
    for i in itens_conferencia(c['id']):
        if i['bem_id'] and i['resultado'] in ('encontrado', 'estado_mudou', 'outra_sala'):
            db.executar('UPDATE patrimonio_bem SET ultima_conferencia = ? WHERE id = ?', (hoje, i['bem_id']))
        if i['bem_id'] and i['resultado'] == 'estado_mudou' and i['estado_novo'] in ESTADOS:
            db.executar('UPDATE patrimonio_bem SET estado = ?, atualizado_em = ?, atualizado_por = ? WHERE id = ?',
                        (i['estado_novo'], agora, quem(), i['bem_id']))
    db.executar("UPDATE patrimonio_conferencia SET situacao = 'concluida', concluida_em = ?, concluida_por = ?, conferente_nome = ?, "
                'conferente_setor = ?, observacoes = ? WHERE id = ?', (agora, quem(), nome, setor, obs, c['id']))
    itens = itens_conferencia(c['id'])
    registrar('conferência de patrimônio concluída', 'conferência #%d na sala %s por %s: %d divergência(s)' % (
        c['id'], c['sala_chave'], nome, sum(1 for i in itens if i['resultado'] != 'encontrado')))


def relatorio(c):
    s = cadastro.sala(base(), c['sala_chave'])
    itens = itens_conferencia(c['id'])
    salas = todas_salas()
    por_bem = {b['id']: b for b in bens()} if itens else {}
    linhas = []
    for i in itens:
        b = por_bem.get(i['bem_id']) if i['bem_id'] else None
        registrada = salas.get(b['sala_chave']) if b and b['sala_chave'] else None
        linhas.append({'i': i, 'bem': b, 'sala_registrada': registrada})
    contagem = {k: sum(1 for x in itens if x['resultado'] == k) for k in RESULTADOS}
    return {'c': c, 's': s, 'linhas': linhas, 'contagem': contagem,
            'divergencias': [l for l in linhas if l['i']['resultado'] != 'encontrado'],
            'encontrados': [l for l in linhas if l['i']['resultado'] == 'encontrado']}


# =============================================================================================== rotas
def registrar_rotas(bp):
    """Rotas do patrimônio no blueprint do pacote C. Todas pedem a permissão "patrimonio" (papel patrimonio ou admin)."""
    from historias import ARQUIVO_MAX as FOTO_MAX, apagar_arquivo, guardar, politicas, servir, sem_metadados, tipo_imagem

    @bp.record_once
    def _jinja(estado):
        estado.app.jinja_env.globals.update(resumo_patrimonio_publico=resumo_publico)

    @bp.get('/equipe/patrimonio')
    @so_patrimonio
    def patrimonio_inicio():
        q = (request.args.get('q') or '').strip()[:80]
        resultados = []
        if q:
            like = '%' + q + '%'
            resultados = [dict(r) for r in db.todos('SELECT * FROM patrimonio_bem WHERE tombamento LIKE ? OR descricao LIKE ? OR numero_serie LIKE ? '
                                                     'ORDER BY tombamento LIMIT 60', (like, like, like))]
        salas = todas_salas()
        total = db.um('SELECT COUNT(*) AS n FROM patrimonio_bem')['n']
        sem_sala = db.um("SELECT COUNT(*) AS n FROM patrimonio_bem WHERE sala_chave = '' AND situacao != 'baixado'")['n']
        abertas = [dict(r) for r in db.todos("SELECT * FROM patrimonio_conferencia WHERE situacao = 'aberta' ORDER BY id DESC LIMIT 10")]
        ultimas = [dict(r) for r in db.todos("SELECT * FROM patrimonio_conferencia WHERE situacao = 'concluida' ORDER BY concluida_em DESC LIMIT 8")]
        importacoes = [dict(r) for r in db.todos('SELECT * FROM patrimonio_importacao ORDER BY id DESC LIMIT 5')]
        opcoes = sorted(salas.values(), key=lambda s: ((s['local'].nome if s['local'] is not None else 'zzz').lower(), s['titulo'].lower()))
        return render_template('patrimonio_inicio.html', q=q, resultados=resultados, salas=salas, total=total, sem_sala=sem_sala,
                               blocos=resumo_blocos(), abertas=abertas, ultimas=ultimas, importacoes=importacoes, opcoes=opcoes,
                               ESTADOS=ESTADOS, SITUACOES=SITUACOES)

    @bp.get('/equipe/patrimonio/qr')
    @so_patrimonio
    def patrimonio_qr():
        """QR da porta lido pelo celular: /q/Q0001 (ou só Q0001) -> página do patrimônio da sala."""
        valor = (request.args.get('codigo') or '').strip()
        m = re.search(r'(Q\d{4,6})\s*$', valor.upper())
        q = cadastro.qr_por_codigo(m.group(1)) if m else None
        if q is None or q['status'] == 'removido':
            flash('Este QR code não é de uma sala do Mapa do Campus.', 'erro')
            return redirect(url_for('acervo.patrimonio_inicio'))
        if q['alvo_tipo'] == 'sala':
            return redirect(url_for('acervo.patrimonio_sala', chave=q['alvo_chave']))
        return redirect(url_for('acervo.patrimonio_bloco', chave=q['alvo_chave']))

    @bp.get('/equipe/patrimonio/sala/<chave>')
    @so_patrimonio
    def patrimonio_sala(chave):
        s = sala_ou_404(chave)
        lista = bens(chave)
        return render_template('patrimonio_sala.html', s=s, bens=lista, conferencias=conferencias(chave), resumo=resumo_publico(chave),
                               ESTADOS=ESTADOS, SITUACOES=SITUACOES)

    @bp.post('/equipe/patrimonio/sala/<chave>/conferir')
    @so_patrimonio
    def patrimonio_conferir(chave):
        sala_ou_404(chave)
        cid, nova = abrir_conferencia(chave)
        if not nova:
            flash('Já havia uma conferência aberta nesta sala: continue de onde parou.', 'aviso')
        return redirect(url_for('acervo.patrimonio_conferencia', cid=cid))

    @bp.get('/equipe/patrimonio/conferencia/<int:cid>')
    @so_patrimonio
    def patrimonio_conferencia(cid):
        c = conferencia(cid)
        if c['situacao'] == 'concluida':
            return redirect(url_for('acervo.patrimonio_relatorio', cid=cid))
        s = sala_ou_404(c['sala_chave'])
        return render_template('patrimonio_conferencia.html', c=c, s=s, e=estado_conferencia(c), ESTADOS=ESTADOS, RESULTADOS=RESULTADOS)

    def _resposta_marca(c, mensagem, ok=True, codigo=200, extra=None):
        if request.headers.get('Accept', '').startswith('application/json'):
            e = estado_conferencia(c)
            corpo = {'ok': ok, 'mensagem': mensagem, 'feitos': e['feitos'], 'total': e['total'], 'pct': e['pct']}
            corpo.update(extra or {})
            return jsonify(corpo), codigo
        flash(mensagem, 'ok' if ok else 'erro')
        return redirect(url_for('acervo.patrimonio_conferencia', cid=c['id']) + '#marcar')

    @bp.post('/equipe/patrimonio/conferencia/<int:cid>/marcar')
    @so_patrimonio
    def patrimonio_marcar(cid):
        c = conferencia(cid)
        try:
            resultado, b = marcar(c, request.form.get('tombamento', ''), request.form.get('resultado') or None,
                                  request.form.get('estado_novo', ''), request.form.get('descricao', ''), request.form.get('observacao', ''))
        except ErroPatrimonio as e:
            return _resposta_marca(c, str(e), ok=False, codigo=400)
        tomb = limpar_tombamento(request.form.get('tombamento'))
        texto_ = '%s: %s.' % (tomb, RESULTADOS[resultado])
        if resultado == 'outra_sala' and b:
            s = cadastro.sala(base(), b['sala_chave']) if b['sala_chave'] else None
            texto_ = '%s: registrado em %s.' % (tomb, s['titulo'] if s else 'nenhuma sala do mapa')
        return _resposta_marca(c, texto_, extra={'tombamento': tomb, 'resultado': resultado, 'rotulo': RESULTADOS[resultado],
                                                 'descricao': (b or {}).get('descricao') or request.form.get('descricao', '')[:300]})

    @bp.post('/equipe/patrimonio/conferencia/<int:cid>/desmarcar')
    @so_patrimonio
    def patrimonio_desmarcar(cid):
        c = conferencia(cid)
        try:
            desmarcar(c, request.form.get('tombamento', ''))
        except ErroPatrimonio as e:
            return _resposta_marca(c, str(e), ok=False, codigo=400)
        return _resposta_marca(c, 'Marca desfeita.')

    @bp.post('/equipe/patrimonio/conferencia/<int:cid>/concluir')
    @so_patrimonio
    def patrimonio_concluir(cid):
        c = conferencia(cid)
        try:
            concluir(c, request.form)
        except ErroPatrimonio as e:
            flash(str(e), 'erro')
            return redirect(url_for('acervo.patrimonio_conferencia', cid=cid) + '#concluir')
        flash('Conferência concluída. Imprima o relatório e colha as assinaturas.', 'ok')
        return redirect(url_for('acervo.patrimonio_relatorio', cid=cid))

    @bp.get('/equipe/patrimonio/conferencia/<int:cid>/relatorio')
    @so_patrimonio
    def patrimonio_relatorio(cid):
        c = conferencia(cid)
        return render_template('patrimonio_relatorio.html', r=relatorio(c), ESTADOS=ESTADOS, RESULTADOS=RESULTADOS, SITUACOES=SITUACOES)

    @bp.get('/equipe/patrimonio/bloco/<chave>')
    @so_patrimonio
    def patrimonio_bloco(chave):
        b = base()
        loc = b.local(chave)
        if loc is None:
            abort(404)
        salas = [s for s in todas_salas().values() if s['local'] is not None and s['local'].chave == loc.chave]
        linhas = []
        for s in sorted(salas, key=lambda x: (x['andar'] if x['andar'] is not None else 99, x['titulo'].lower())):
            ultima = next(iter(conferencias(s['chave'], so_concluidas=True)), None)
            linhas.append({'s': s, 'bens': len(bens(s['chave'], incluir_baixados=False)),
                           'ultima': ultima, 'r': relatorio(ultima) if ultima else None})
        return render_template('patrimonio_bloco.html', loc=loc, linhas=linhas, RESULTADOS=RESULTADOS, ESTADOS=ESTADOS)

    @bp.route('/equipe/patrimonio/bem/novo', methods=['GET', 'POST'])
    @so_patrimonio
    def patrimonio_bem_novo():
        erro = ''
        if request.method == 'POST':
            try:
                dados = ler_form_bem(request.form)
            except ErroPatrimonio as e:
                erro = str(e)
            else:
                bid = gravar_bem(dados)
                registrar('bem cadastrado', '%s: %s (sala %s)' % (dados['tombamento'], dados['descricao'], dados['sala_chave'] or '-'))
                flash('Bem %s cadastrado.' % dados['tombamento'], 'ok')
                return redirect(url_for('acervo.patrimonio_bem_ver', bid=bid))
        return render_template('patrimonio_bem.html', b=None, erro=erro, form=request.form if erro else {'sala_chave': request.args.get('sala', '')},
                               opcoes=_opcoes_salas(), fotos=[], ESTADOS=ESTADOS, SITUACOES=SITUACOES, FOTO_MAX=FOTO_MAX), (400 if erro else 200)

    def _opcoes_salas():
        return sorted(todas_salas().values(), key=lambda s: ((s['local'].nome if s['local'] is not None else 'zzz').lower(), s['titulo'].lower()))

    @bp.route('/equipe/patrimonio/bem/<int:bid>', methods=['GET', 'POST'])
    @so_patrimonio
    def patrimonio_bem_ver(bid):
        atual = bem(bid)
        if atual is None:
            abort(404)
        erro = ''
        if request.method == 'POST':
            try:
                dados = ler_form_bem(request.form, atual)
            except ErroPatrimonio as e:
                erro = str(e)
            else:
                gravar_bem(dados, atual)
                mudou = [c for c in COLUNAS_BEM if str(dados.get(c) or '') != str(atual.get(c) or '')]
                registrar('bem alterado', '%s: %s' % (dados['tombamento'], ', '.join(mudou) or 'sem mudança'))
                flash('Bem %s salvo.' % dados['tombamento'], 'ok')
                return redirect(url_for('acervo.patrimonio_bem_ver', bid=bid))
        fotos = [dict(r) for r in db.todos('SELECT * FROM patrimonio_foto WHERE bem_id = ? ORDER BY id', (bid,))]
        historico = [dict(r) for r in db.todos('SELECT i.*, c.sala_chave, c.concluida_em, c.conferente_nome FROM patrimonio_conferencia_item i '
                                               'JOIN patrimonio_conferencia c ON c.id = i.conferencia_id WHERE i.bem_id = ? ORDER BY i.id DESC LIMIT 20',
                                               (bid,))]
        return render_template('patrimonio_bem.html', b=atual, erro=erro, form=request.form if erro else atual, opcoes=_opcoes_salas(),
                               fotos=fotos, historico=historico, ESTADOS=ESTADOS, SITUACOES=SITUACOES, RESULTADOS=RESULTADOS,
                               FOTO_MAX=FOTO_MAX), (400 if erro else 200)

    @bp.post('/equipe/patrimonio/bem/<int:bid>/foto')
    @so_patrimonio
    def patrimonio_foto_enviar(bid):
        b = bem(bid)
        if b is None:
            abort(404)
        arquivo = request.files.get('arquivo')
        dados = arquivo.read(FOTO_MAX + 1) if arquivo else b''
        tipo = tipo_imagem(dados) if dados else None
        if not dados or len(dados) > FOTO_MAX or tipo is None:
            mensagem = 'A foto precisa ser JPEG, PNG ou WebP de até 2,5 MB (conferimos o conteúdo).'
            if request.headers.get('Accept', '').startswith('application/json'):
                return jsonify({'erro': mensagem}), 400
            flash(mensagem, 'erro')
            return redirect(url_for('acervo.patrimonio_bem_ver', bid=bid) + '#fotos')
        mime, ext, largura, altura = tipo
        limpo = sem_metadados(dados, mime)
        nome = guardar('patrimonio', limpo, ext)
        db.executar('INSERT INTO patrimonio_foto (bem_id, arquivo, mime, bytes, sha256, largura_px, altura_px, criado_em, criado_por) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (bid, nome, mime, len(limpo), hashlib.sha256(limpo).hexdigest(), largura, altura,
                                                          agora_iso(), quem()))
        registrar('foto do bem enviada', '%s (%s)' % (b['tombamento'], mime))
        if request.headers.get('Accept', '').startswith('application/json'):
            return jsonify({'ok': True, 'proximo': url_for('acervo.patrimonio_bem_ver', bid=bid) + '#fotos'})
        flash('Foto guardada (sem os metadados do arquivo).', 'ok')
        return redirect(url_for('acervo.patrimonio_bem_ver', bid=bid) + '#fotos')

    @bp.get('/equipe/patrimonio/foto/<int:fid>')
    @so_patrimonio
    def patrimonio_foto(fid):
        f = db.um('SELECT * FROM patrimonio_foto WHERE id = ?', (fid,))
        if f is None:
            abort(404)
        return servir('patrimonio', f['arquivo'], f['mime'], 'bem-%d-foto-%d.%s' % (f['bem_id'], fid, f['arquivo'].rsplit('.', 1)[1]),
                      privado=True)

    @bp.post('/equipe/patrimonio/foto/<int:fid>/apagar')
    @so_patrimonio
    def patrimonio_foto_apagar(fid):
        f = db.um('SELECT f.*, b.tombamento FROM patrimonio_foto f JOIN patrimonio_bem b ON b.id = f.bem_id WHERE f.id = ?', (fid,))
        if f is None:
            abort(404)
        apagar_arquivo('patrimonio', f['arquivo'])
        db.executar('DELETE FROM patrimonio_foto WHERE id = ?', (fid,))
        registrar('foto do bem apagada', f['tombamento'])
        flash('Foto apagada.', 'ok')
        return redirect(url_for('acervo.patrimonio_bem_ver', bid=f['bem_id']) + '#fotos')

    @bp.route('/equipe/patrimonio/importar', methods=['GET', 'POST'])
    @so_patrimonio
    def patrimonio_importar():
        erro = ''
        if request.method == 'POST':
            arquivo = request.files.get('arquivo')
            dados = arquivo.read(ARQUIVO_MAX + 1) if arquivo else b''
            try:
                if not dados:
                    raise ErroPatrimonio('Escolha o arquivo CSV.')
                if len(dados) > ARQUIVO_MAX:
                    raise ErroPatrimonio('O arquivo passa de 2,5 MB. Divida por unidade ou bloco.')
                token = guardar_importacao(dados, arquivo.filename or 'patrimonio.csv')
            except ErroPatrimonio as e:
                erro = str(e)
            else:
                return redirect(url_for('acervo.patrimonio_mapear', token=token))
        return render_template('patrimonio_importar.html', erro=erro, CAMPOS=CAMPOS), (400 if erro else 200)

    @bp.get('/equipe/patrimonio/modelo.csv')
    @so_patrimonio
    def patrimonio_modelo():
        cab = [rotulo for _, rotulo, _, _ in CAMPOS]
        return Response('\ufeff' + ';'.join(cab) + '\r\n', mimetype='text/csv',          # o Werkzeug põe "; charset=utf-8"
                        headers={'Content-Disposition': 'attachment; filename="modelo-importacao-patrimonio.csv"'})

    @bp.route('/equipe/patrimonio/importar/<token>', methods=['GET', 'POST'])
    @so_patrimonio
    def patrimonio_mapear(token):
        d, arquivo = carregar_importacao(token)
        mapa = adivinhar(d['cabecalho'])
        erro = ''
        if request.method == 'POST':
            mapa = {}
            for campo, _, _, _ in CAMPOS:
                v = request.form.get('campo_' + campo, '')
                if v.isdigit() and int(v) < len(d['cabecalho']):
                    mapa[campo] = int(v)
            locais = locais_do_arquivo(d, mapa)
            salas = todas_salas()
            por_local = {}
            for i, l in enumerate(locais):
                v = request.form.get('sala_%d' % i, '')
                if v and v in salas:
                    por_local[l] = v
            if request.form.get('passo') == 'importar':
                try:
                    r = importar(d, mapa, por_local)
                except ErroPatrimonio as e:
                    erro = str(e)
                else:
                    arquivo.unlink(missing_ok=True)
                    return render_template('patrimonio_importado.html', r=r)
        locais = locais_do_arquivo(d, mapa)
        salas = todas_salas()
        sugestoes = [(l, request.form.get('sala_%d' % i) if request.method == 'POST' else sala_para_local(l, salas)) for i, l in enumerate(locais)]
        exemplos = d['linhas'][:5]
        return render_template('patrimonio_mapear.html', d=d, token=token, mapa=mapa, erro=erro, CAMPOS=CAMPOS, exemplos=exemplos,
                               sugestoes=sugestoes, opcoes=_opcoes_salas(), total=len(d['linhas']),
                               ja_existem=sum(1 for l in d['linhas'] if 'tombamento' in mapa and mapa['tombamento'] < len(l)
                                              and por_tombamento(limpar_tombamento(l[mapa['tombamento']])))), (400 if erro else 200)

    @bp.get('/equipe/patrimonio/exportar.csv')
    @so_patrimonio
    def patrimonio_exportar():
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=';')
        w.writerow(CABECALHO_EXPORTACAO)
        n = 0
        for linha in linhas_exportacao():
            w.writerow(linha)
            n += 1
        registrar('patrimônio exportado (CSV, uso interno)', '%d bens' % n, categoria='exportacao')
        resp = Response('\ufeff' + buf.getvalue(), mimetype='text/csv')
        resp.headers['Content-Disposition'] = 'attachment; filename="patrimonio-uso-interno-%s.csv"' % config.hoje().isoformat()
        return resp

    @bp.route('/equipe/patrimonio/resumo-publico', methods=['GET', 'POST'])
    @so_patrimonio
    def patrimonio_resumo():
        categorias = [r['categoria'] for r in db.todos("SELECT DISTINCT categoria FROM patrimonio_bem WHERE categoria != '' ORDER BY categoria")]
        atuais = {r['categoria']: r['rotulo'] for r in db.todos('SELECT * FROM patrimonio_resumo_publico')}
        if request.method == 'POST':
            mudancas = []
            for i, cat in enumerate(categorias):
                rotulo = ' '.join((request.form.get('rotulo_%d' % i) or '').split())[:40]
                if rotulo and rotulo != atuais.get(cat):
                    db.executar('INSERT INTO patrimonio_resumo_publico (categoria, rotulo, definido_em, definido_por) VALUES (?, ?, ?, ?) '
                                'ON CONFLICT (categoria) DO UPDATE SET rotulo = excluded.rotulo, definido_em = excluded.definido_em, '
                                'definido_por = excluded.definido_por', (cat, rotulo, agora_iso(), quem()))
                    mudancas.append('%s -> %s' % (cat, rotulo))
                elif not rotulo and cat in atuais:
                    db.executar('DELETE FROM patrimonio_resumo_publico WHERE categoria = ?', (cat,))
                    mudancas.append('%s fora do público' % cat)
            if mudancas:
                registrar('resumo público de recursos alterado', '; '.join(mudancas)[:500])
            flash('Resumo público salvo.' if mudancas else 'Nada mudou.', 'ok')
            return redirect(url_for('acervo.patrimonio_resumo'))
        return render_template('patrimonio_resumo.html', categorias=categorias, atuais=atuais)

    @bp.after_request
    def _politicas_patrimonio(resp):
        # páginas do patrimônio: nada de cache (dado interno) e sem câmera na página (a leitura usa a foto do celular)
        if request.path.startswith('/equipe/patrimonio'):
            resp.headers['Cache-Control'] = 'no-store'
            resp.headers.setdefault('X-Robots-Tag', 'noindex, nofollow')
        return resp
