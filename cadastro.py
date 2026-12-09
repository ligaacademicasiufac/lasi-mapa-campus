"""Cadastro de espaços: junta o que veio das fontes públicas (base.py) com o que a equipe conferiu (SQLite).

Regras do planejamento (Projetos_LASI_UFAC/07, docs 02, 09 e 10):
- modelo de dados do doc 10 (espaco, bloco, qr_code, correcao);
- K2, K3, K4, K6 e K7 do doc 09, calculados com os dados reais deste sistema;
- meta O3: cerca de 30 QR codes nas portas do CCET; prazo de 15 dias para resolver avisos (K7);
- espaços com visibilidade "restrita" (lista de exclusões) ficam fora do mapa, da busca e dos arquivos abertos.
"""
import json
import secrets
from datetime import date, timedelta

import config
import db
import texto

TIPOS = {
    'sala_aula': {'nome': 'Sala de aula', 'capacidade': True, 'icone': 'presentation'},
    'laboratorio': {'nome': 'Laboratório', 'capacidade': True, 'icone': 'flask-conical'},
    'pesquisa': {'nome': 'Sala de pesquisa', 'capacidade': True, 'icone': 'flask-conical'},   # pacote A (Mapa): /pesquisa
    'auditorio': {'nome': 'Auditório', 'capacidade': True, 'icone': 'theater'},
    'setor': {'nome': 'Setor', 'capacidade': False, 'icone': 'briefcase'},
    'servico': {'nome': 'Serviço', 'capacidade': False, 'icone': 'door-open'},
}
# doc 10: recursos (projetor, ar-condicionado, computadores, tomadas)
RECURSOS = {'projetor': 'Projetor', 'ar_condicionado': 'Ar-condicionado', 'computadores': 'Computadores', 'tomadas': 'Tomadas'}
# acessibilidade do espaço: rascunho do dicionário (a aprovar pela PREFCAM), a partir dos itens do bloco no doc 10
ACESSIBILIDADE_SALA = {
    'sem_degrau': 'Acesso sem degrau desde a entrada do prédio',
    'elevador': 'Elevador ou rampa até o andar',
    'porta_80': 'Porta com vão livre de 80 cm ou mais (NBR 9050)',
    'banheiro_andar': 'Banheiro acessível no mesmo andar',
    'piso_tatil': 'Piso tátil até a porta',
}
# doc 10, entidade bloco: rampa, elevador, banheiro acessível, piso tátil
ACESSIBILIDADE_BLOCO = {'rampa': 'Rampa na entrada', 'elevador': 'Elevador', 'banheiro_acessivel': 'Banheiro acessível', 'piso_tatil': 'Piso tátil'}
CAMPOS = {'codigo': 'código', 'nome': 'nome', 'local': 'prédio no mapa', 'andar': 'andar', 'tipo': 'tipo', 'capacidade': 'capacidade',
          'recursos': 'recursos', 'acessibilidade': 'acessibilidade', 'setor_responsavel': 'setor responsável',
          'horario_funcionamento': 'horário', 'visibilidade': 'visibilidade', 'fonte': 'fonte', 'ultima_verificacao': 'última verificação'}
TIPOS_AVISO = {
    'nome': 'Nome, número ou código', 'local': 'Lugar no mapa', 'acessibilidade': 'Acessibilidade', 'capacidade': 'Capacidade',
    'recursos': 'Recursos (projetor, ar, computadores)', 'horario': 'Horário', 'uso': 'Curso ou turno da sala',
    'rota': 'Caminho ou rota', 'qr': 'QR code danificado', 'outro': 'Outro',
}
STATUS_AVISO = {'novo': 'Recebido', 'em_analise': 'Em análise', 'resolvido': 'Resolvido', 'descartado': 'Descartado'}
STATUS_QR = {'gerado': 'Gerado (falta instalar)', 'ativo': 'Instalado', 'danificado': 'Danificado', 'removido': 'Removido'}
META_QR_CCET = 30          # doc 02, meta SMART 3: 30 QR codes no CCET até 30/04/2027
PRAZO_QR = date(2027, 4, 30)
DIAS_K7 = 15               # doc 09, K7: resolvidos em até 15 dias
MESES_K4 = 6               # doc 09, K4: verificados nos últimos 6 meses
META = {'K2': 1.0, 'K3': 0.95, 'K4': 0.9, 'K6': 5, 'K7': 0.8}


def _json(valor, padrao=None):
    if valor in (None, ''):
        return padrao
    try:
        return json.loads(valor)
    except (TypeError, ValueError):
        return padrao


def andar_nome(andar):
    if andar is None or andar == '':
        return 'Andar não informado'
    andar = int(andar)
    return 'Térreo' if andar == 0 else '%dº andar' % andar


# ---------------------------------------------------------------------------- vínculos bloco NURCA -> local
class Vinculos(dict):
    """Vínculos bloco do NURCA -> prédio feitos pela equipe. sugeridos (rodada 5, agente Salas): localizações
    sugeridas para a demonstração ({bloco: {'local', 'motivo'}}), só no banco da demonstração (plantas_sugeridas)."""
    sugeridos = {}


COMO_SUGERIDO = 'localização sugerida para a demonstração'


def vinculos():
    v = Vinculos({r['bloco_nurca']: r['local_chave'] for r in db.todos('SELECT bloco_nurca, local_chave FROM vinculo_bloco')})
    v.sugeridos = _json(db.ler_config('nurca_sugestoes', ''), {}) or {}
    return v


def local_do_bloco(base, chave_bloco, vinc=None):
    """(Local ou None, texto de como foi ligado, confirmado pela equipe?)."""
    vinc = vinculos() if vinc is None else vinc
    b = base.blocos_nurca.get(chave_bloco)
    if chave_bloco in vinc:
        alvo = vinc[chave_bloco]
        if not alvo:
            return None, 'a equipe marcou que este bloco ainda não tem prédio no mapa', True
        loc = base.local(alvo)
        return loc, 'ligado pela equipe', True
    if b and b.get('auto_local'):
        return base.local(b['auto_local']), 'ligação automática, a conferir: %s' % b['auto_motivo'], False
    sugestao = (getattr(vinc, 'sugeridos', None) or {}).get(chave_bloco)
    if b and sugestao and base.local(sugestao.get('local')) is not None:
        return base.local(sugestao['local']), '%s: %s' % (COMO_SUGERIDO, sugestao.get('motivo', '')), False
    return None, 'sem ligação: %s' % (b or {}).get('auto_motivo', 'bloco desconhecido'), False


# ---------------------------------------------------------------------------- salas
def _linhas_sala():
    return {r['chave']: dict(r) for r in db.todos('SELECT * FROM sala')}


def locais_ocultos():
    """Lista de exclusões (doc 10, seção 8): prédios e pontos que saem do mapa público, da busca e dos arquivos abertos."""
    return {r['local_chave'] for r in db.todos('SELECT local_chave FROM local_oculto')}


def ultima_mudanca_exclusoes():
    """Quando a lista de exclusões mudou pela última vez (para saber se a validação da segurança ainda vale)."""
    datas = [db.ler_config('exclusoes_mudou_em', '')]
    r = db.um('SELECT MAX(criado_em) AS m FROM local_oculto')
    datas.append(r['m'] if r else '')
    r = db.um("SELECT MAX(atualizado_em) AS m FROM sala WHERE visibilidade = 'restrita'")
    datas.append(r['m'] if r else '')
    datas = [d for d in datas if d]
    return max(datas) if datas else ''


def montar_sala(base, imp, linha, vinc, qrs, ocultos=None):
    """imp: sala importada (dict da base) ou None; linha: registro do SQLite ou None."""
    s = {
        'chave': (imp or linha)['chave'], 'origem': (imp or linha)['origem'],
        'codigo': '', 'nome': '', 'tipo': 'sala_aula', 'andar': None, 'capacidade': None, 'area_m2': None,
        'recursos': None, 'acessibilidade': {}, 'setor_responsavel': '', 'horario_funcionamento': '',
        'visibilidade': 'publica', 'fonte': '', 'fonte_url': '', 'observacoes': '', 'ultima_verificacao': None,
        'oculta': False, 'uso': [], 'cursos': [], 'centros': [], 'ccet': False, 'bloco_nome': '', 'bloco_nurca': '',
        'observacoes_fonte': [], 'conferida': linha is not None, 'local_chave_equipe': '',
    }
    if imp:
        s.update({k: imp.get(k, s.get(k)) for k in ('nome', 'tipo', 'andar', 'setor_responsavel', 'horario_funcionamento',
                                                     'fonte', 'fonte_url', 'uso', 'cursos', 'centros', 'ccet', 'bloco_nome',
                                                     'bloco_nurca') if imp.get(k) is not None})
        s['observacoes_fonte'] = list(imp.get('observacoes') or [])
        s['numero'] = imp.get('numero', '')
        s['andar_fonte'] = imp.get('andar')
        s['codigo_bloco_fonte'] = imp.get('codigo_bloco', '')
        s['local_texto'] = imp.get('local_texto', '')
    if linha:
        for k in ('codigo', 'nome', 'tipo', 'setor_responsavel', 'horario_funcionamento', 'visibilidade', 'observacoes', 'ultima_verificacao'):
            if linha.get(k) not in (None, ''):
                s[k] = linha[k]
        for k in ('andar', 'capacidade', 'area_m2'):
            if linha.get(k) is not None:
                s[k] = linha[k]
        if linha.get('fonte'):
            s['fonte_equipe'] = linha['fonte']
            if not imp:
                s['fonte'] = linha['fonte']
        if linha.get('bloco_texto'):
            s['bloco_nome'] = linha['bloco_texto'] if not imp else s['bloco_nome']
            s['bloco_texto'] = linha['bloco_texto']
        s['recursos'] = _json(linha.get('recursos'), None)
        s['acessibilidade'] = _json(linha.get('acessibilidade'), {}) or {}
        s['oculta'] = bool(linha.get('oculta'))
        s['local_chave_equipe'] = linha.get('local_chave') or ''
        if linha.get('porta_lon') is not None and linha.get('porta_lat') is not None:
            s['porta'] = (linha['porta_lon'], linha['porta_lat'])
        s['levantado_por'] = linha.get('levantado_por') or ''
    # prédio no mapa
    loc, como, confirmado = None, '', False
    if s['local_chave_equipe']:
        loc, como, confirmado = base.local(s['local_chave_equipe']), 'definido pela equipe', True
    elif s['origem'] == 'nurca':
        loc, como, confirmado = local_do_bloco(base, s['bloco_nurca'], vinc)
    elif s['origem'] == 'coordenacao' and s.get('codigo_bloco_fonte'):
        loc = base.local(s['codigo_bloco_fonte'])
        como = ('código %s na página do curso' % s['codigo_bloco_fonte']) if loc else \
            'a página do curso diz Bloco %s, mas esse código ainda não está no mapa' % s['codigo_bloco_fonte']
        confirmado = bool(loc)
    s['local'] = loc
    s['local_como'] = como
    s['local_confirmado'] = confirmado
    bl = base.blocos_nurca.get(s['bloco_nurca']) if s['origem'] == 'nurca' else None
    s['local_motivo'] = (bl or {}).get('auto_motivo', '') if not confirmado else ''
    s['local_sugerido'] = bool(loc is not None and como.startswith(COMO_SUGERIDO))     # rodada 5: só na demonstração
    if s['local_sugerido']:
        s['local_motivo'] = como[len(COMO_SUGERIDO) + 2:]
    if not s['nome']:
        s['nome'] = 'Espaço sem nome'
    s['titulo'] = titulo_sala(s)
    s['qr'] = qrs.get(('sala', s['chave']))
    s['faltando'] = faltando(s)
    s['preenchimento'] = preenchimento(s)
    s.setdefault('porta', None)
    ocultos = locais_ocultos() if ocultos is None else ocultos
    s['predio_oculto'] = loc is not None and loc.chave in ocultos
    s['publica'] = s['visibilidade'] == 'publica' and not s['oculta'] and not s['predio_oculto']
    return s


def titulo_sala(s):
    """'A07-02 · Sala 2 · Bloco Jersey Nazareno': código (se a equipe definiu), nome e o bloco como a fonte chama."""
    partes = [s['codigo']] if s.get('codigo') else []
    partes.append(s['nome'])
    if s['origem'] != 'coordenacao':
        onde = s.get('bloco_nome') or ''
        if not onde and s.get('local') is not None:
            onde = ('Bloco %s' % s['local'].codigo) if s['local'].codigo else s['local'].nome
        if onde:
            partes.append(onde)
        # o andar entra no título só quando a própria fonte separa o bloco por andar (ex.: Multidisciplinar térreo e 1º piso)
        if s['origem'] == 'nurca' and s.get('andar_fonte') is not None:
            partes.append(andar_nome(s['andar_fonte']).lower() if s['andar_fonte'] else 'térreo')
    return ' · '.join(partes)


def salas(base, incluir_ocultas=False, so_publicas=False):
    linhas = _linhas_sala()
    vinc = vinculos()
    qrs = qrs_ativos()
    ocultos = locais_ocultos()
    lista = []
    vistos = set()
    for imp in base.salas_importadas:
        lista.append(montar_sala(base, imp, linhas.get(imp['chave']), vinc, qrs, ocultos))
        vistos.add(imp['chave'])
    for chave, linha in linhas.items():
        if chave not in vistos and linha['origem'] == 'equipe':
            lista.append(montar_sala(base, None, linha, vinc, qrs, ocultos))
    if not incluir_ocultas:
        lista = [s for s in lista if not s['oculta']]
    if so_publicas:
        lista = [s for s in lista if s['publica']]
    return lista


def sala(base, chave):
    linha = db.um('SELECT * FROM sala WHERE chave = ?', (chave,))
    linha = dict(linha) if linha else None
    imp = next((s for s in base.salas_importadas if s['chave'] == chave), None)
    if not imp and not (linha and linha['origem'] == 'equipe'):
        return None
    return montar_sala(base, imp, linha, vinculos(), qrs_ativos())


def salas_do_local(base, chave_local, so_publicas=True):
    return sorted([s for s in salas(base, so_publicas=so_publicas) if s['local'] is not None and s['local'].chave == chave_local],
                  key=lambda s: (s['andar'] if s['andar'] is not None else 99, texto.normalizar(s['nome'])))


def faltando(s):
    falta = []
    tipo = TIPOS.get(s['tipo'], {})
    for campo in CAMPOS:
        if campo == 'capacidade':
            if tipo.get('capacidade') and not (s.get('capacidade') or 0) > 0:
                falta.append(campo)
        elif campo == 'local':
            if s.get('local') is None or not s.get('local_confirmado'):
                falta.append(campo)
        elif campo == 'recursos':
            if s.get('recursos') is None:
                falta.append(campo)
        elif campo == 'acessibilidade':
            itens = [k for k in ACESSIBILIDADE_SALA if k != 'elevador' or (s.get('andar') or 0) > 0]
            if not all(isinstance((s.get('acessibilidade') or {}).get(k), bool) for k in itens):
                falta.append(campo)
        elif campo == 'andar':
            if s.get('andar') is None:
                falta.append(campo)
        elif campo == 'fonte':
            if not (s.get('fonte') or s.get('fonte_equipe')):
                falta.append(campo)
        elif not s.get(campo):
            falta.append(campo)
    return falta


def preenchimento(s):
    total = len(CAMPOS) - (0 if TIPOS.get(s['tipo'], {}).get('capacidade') else 1)
    return (total - len(s['faltando'])) / total if total else 1.0


def verificada_recentemente(s, hoje=None):
    if not s.get('ultima_verificacao'):
        return False
    hoje = hoje or config.hoje()
    try:
        d = date.fromisoformat(s['ultima_verificacao'][:10])
    except ValueError:
        return False
    return d >= hoje - timedelta(days=round(MESES_K4 * 30.44))


def gravar_sala(chave, origem, dados):
    """Cria ou atualiza a linha da sala no SQLite. dados: campos já validados."""
    agora = config.agora().isoformat(timespec='seconds')
    existe = db.um('SELECT chave FROM sala WHERE chave = ?', (chave,))
    campos = ('codigo', 'nome', 'tipo', 'local_chave', 'bloco_texto', 'andar', 'capacidade', 'area_m2', 'recursos', 'acessibilidade',
              'setor_responsavel', 'horario_funcionamento', 'visibilidade', 'fonte', 'observacoes', 'ultima_verificacao')
    valores = [dados.get(c) for c in campos]
    valores[campos.index('recursos')] = None if dados.get('recursos') is None else json.dumps(dados['recursos'], ensure_ascii=False)
    valores[campos.index('acessibilidade')] = json.dumps(dados.get('acessibilidade') or {}, ensure_ascii=False)
    for i, c in enumerate(campos):
        if valores[i] is None and c in ('codigo', 'nome', 'local_chave', 'bloco_texto', 'setor_responsavel', 'horario_funcionamento',
                                        'fonte', 'observacoes'):
            valores[i] = ''
    if existe:
        db.executar('UPDATE sala SET %s, atualizado_em = ? WHERE chave = ?' % ', '.join('%s = ?' % c for c in campos),
                    valores + [agora, chave])
    else:
        db.executar('INSERT INTO sala (chave, origem, %s, criado_em, atualizado_em) VALUES (?, ?, %s, ?, ?)' % (
            ', '.join(campos), ', '.join('?' for _ in campos)), [chave, origem] + valores + [agora, agora])


def nova_chave_sala(nome, local_chave):
    base = texto.slug('%s %s' % (local_chave or '', nome))[:50] or 'espaco'
    chave = 'eq-' + base
    while db.um('SELECT 1 FROM sala WHERE chave = ?', (chave,)):
        chave = 'eq-%s-%s' % (base, secrets.token_hex(2))
    return chave


# ---------------------------------------------------------------------------- blocos (cadastro próprio)
def bloco(chave_local):
    linha = db.um('SELECT * FROM bloco WHERE local_chave = ?', (chave_local,))
    if not linha:
        return {'local_chave': chave_local, 'codigo': '', 'centro': '', 'andares': None, 'acessibilidade': {},
                'responsavel_atualizacao': '', 'observacoes': '', 'ultima_verificacao': None, 'existe': False}
    d = dict(linha)
    d['acessibilidade'] = _json(d.get('acessibilidade'), {}) or {}
    d['existe'] = True
    return d


def blocos_cadastrados():
    return {r['local_chave']: r for r in (bloco(x['local_chave']) for x in db.todos('SELECT local_chave FROM bloco'))}


def gravar_bloco(chave_local, dados):
    agora = config.agora().isoformat(timespec='seconds')
    db.executar(
        'INSERT INTO bloco (local_chave, codigo, centro, andares, acessibilidade, responsavel_atualizacao, observacoes, ultima_verificacao, atualizado_em) '
        'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (local_chave) DO UPDATE SET codigo = excluded.codigo, centro = excluded.centro, '
        'andares = excluded.andares, acessibilidade = excluded.acessibilidade, responsavel_atualizacao = excluded.responsavel_atualizacao, '
        'observacoes = excluded.observacoes, ultima_verificacao = excluded.ultima_verificacao, atualizado_em = excluded.atualizado_em',
        (chave_local, dados.get('codigo', ''), dados.get('centro', ''), dados.get('andares'),
         json.dumps(dados.get('acessibilidade') or {}, ensure_ascii=False), dados.get('responsavel_atualizacao', ''),
         dados.get('observacoes', ''), dados.get('ultima_verificacao'), agora))


def codigo_local(base, local, blocos=None):
    """Código do bloco: o das fontes ou, se não houver, o que a equipe informou."""
    if local is None:
        return ''
    if local.codigo:
        return local.codigo
    b = (blocos or {}).get(local.chave) if blocos is not None else bloco(local.chave)
    return (b or {}).get('codigo', '') if b else ''


# ---------------------------------------------------------------------------- QR codes
def qrs_ativos():
    """{(alvo_tipo, alvo_chave): linha} com o QR mais recente que não foi removido."""
    saida = {}
    for r in db.todos("SELECT * FROM qr_code WHERE status != 'removido' ORDER BY criado_em"):
        saida[(r['alvo_tipo'], r['alvo_chave'])] = dict(r)
    return saida


def qr_de(alvo_tipo, alvo_chave):
    return qrs_ativos().get((alvo_tipo, alvo_chave))


def gerar_qr(alvo_tipo, alvo_chave):
    atual = qr_de(alvo_tipo, alvo_chave)
    if atual:
        return atual
    n = (db.um("SELECT COUNT(*) AS n FROM qr_code")['n'] or 0) + 1
    codigo = 'Q%04d' % n
    while db.um('SELECT 1 FROM qr_code WHERE codigo = ?', (codigo,)):
        n += 1
        codigo = 'Q%04d' % n
    agora = config.agora().isoformat(timespec='seconds')
    db.executar('INSERT INTO qr_code (codigo, alvo_tipo, alvo_chave, status, criado_em, atualizado_em) VALUES (?, ?, ?, ?, ?, ?)',
                (codigo, alvo_tipo, alvo_chave, 'gerado', agora, agora))
    return dict(db.um('SELECT * FROM qr_code WHERE codigo = ?', (codigo,)))


def mudar_status_qr(codigo, status):
    if status not in STATUS_QR:
        raise ValueError(status)
    agora = config.agora()
    if status == 'ativo':
        db.executar("UPDATE qr_code SET status = ?, instalado_em = COALESCE(instalado_em, ?), atualizado_em = ? WHERE codigo = ?",
                    (status, agora.date().isoformat(), agora.isoformat(timespec='seconds'), codigo))
    else:
        db.executar('UPDATE qr_code SET status = ?, atualizado_em = ? WHERE codigo = ?', (status, agora.isoformat(timespec='seconds'), codigo))


def contar_leitura(codigo, alvo_tipo, alvo_chave):
    """Soma uma leitura do QR no dia (sem guardar IP, aparelho ou cookie de rastreamento)."""
    linha = db.um("SELECT codigo FROM qr_code WHERE codigo = ? AND alvo_tipo = ? AND alvo_chave = ? AND status != 'removido'",
                  (codigo, alvo_tipo, alvo_chave))
    if not linha:
        return False
    dia = config.hoje().isoformat()
    db.executar('INSERT INTO leitura_qr (qr_codigo, dia, leituras) VALUES (?, ?, 1) '
                'ON CONFLICT (qr_codigo, dia) DO UPDATE SET leituras = leituras + 1', (codigo, dia))
    return True


def url_publica(base_url, alvo_tipo, alvo_chave, qr=None):
    """Endereço que vai no QR code: o curto /q/Q0001 (não muda se a sala trocar de chave na próxima
    distribuição do NURCA; a equipe só aponta o QR para o destino novo). Sem QR: a página da sala ou do prédio."""
    if qr:
        return '%s/q/%s' % (base_url.rstrip('/'), qr)
    caminho = '/sala/%s' % alvo_chave if alvo_tipo == 'sala' else '/local/%s' % alvo_chave
    return base_url.rstrip('/') + caminho


def qr_por_codigo(codigo):
    linha = db.um('SELECT * FROM qr_code WHERE codigo = ?', (codigo,))
    return dict(linha) if linha else None


def mudar_destino_qr(codigo, alvo_tipo, alvo_chave):
    """Aponta um QR já impresso para outra sala ou prédio (a plaquinha continua a mesma)."""
    if alvo_tipo not in ('sala', 'local'):
        raise ValueError(alvo_tipo)
    db.executar('UPDATE qr_code SET alvo_tipo = ?, alvo_chave = ?, atualizado_em = ? WHERE codigo = ?',
                (alvo_tipo, alvo_chave, config.agora().isoformat(timespec='seconds'), codigo))


# ---------------------------------------------------------------------------- avisos (correcao)
def novo_protocolo():
    ano = config.hoje().year
    ultimo = db.um("SELECT protocolo FROM correcao WHERE protocolo LIKE ? ORDER BY id DESC LIMIT 1", ('E-%d-%%' % ano,))
    n = int(ultimo['protocolo'].rsplit('-', 1)[1]) + 1 if ultimo else 1
    return 'E-%d-%04d' % (ano, n)


def registrar_aviso(alvo_tipo, alvo_chave, alvo_nome, tipo, descricao, contato, pelo_qr=False):
    agora = config.agora().isoformat(timespec='seconds')
    protocolo = novo_protocolo()
    db.executar('INSERT INTO correcao (protocolo, alvo_tipo, alvo_chave, alvo_nome, tipo, descricao, contato, pelo_qr, status, criado_em, atualizado_em) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (protocolo, alvo_tipo, alvo_chave, alvo_nome[:200], tipo, descricao, contato, int(bool(pelo_qr)), 'novo', agora, agora))
    return protocolo


def email_aviso_recebido(protocolo, contato, alvo_nome, url):
    """Confirmação para quem avisou (só se deixou e-mail). Vai pela caixa de saída."""
    import emails
    if not contato:
        return None
    return emails.enfileirar(
        contato, 'Mapa do Campus: aviso %s recebido' % protocolo,
        'Recebemos o seu aviso sobre "%s" (protocolo %s).\n\nA equipe do Mapa do Campus confere em até %d dias e responde por este e-mail '
        'quando o aviso for encerrado.\nPágina do lugar: %s\n\nPrivacidade: o seu e-mail serve só para esta resposta e é apagado do aviso quando ele é '
        'encerrado.' % (alvo_nome, protocolo, DIAS_K7, url), referencia='aviso:%s' % protocolo)


def email_aviso_status(aviso, status, nota, url):
    """Mudança de situação (em análise, resolvido, descartado) para quem deixou e-mail."""
    import emails
    if not aviso['contato'] or status == aviso['status'] or status == 'novo':
        return None
    frases = {'em_analise': 'está em análise pela equipe', 'resolvido': 'foi resolvido', 'descartado': 'foi encerrado sem mudança no mapa'}
    texto_nota = ('\n\nNota da equipe: %s' % nota) if nota else ''
    fim = ('\n\nEste aviso foi encerrado e o seu e-mail foi apagado dele.' if status in ('resolvido', 'descartado') else '')
    return emails.enfileirar(
        aviso['contato'], 'Mapa do Campus: aviso %s %s' % (aviso['protocolo'], STATUS_AVISO[status].lower()),
        'O seu aviso %s sobre "%s" %s.%s\nPágina do lugar: %s%s' % (aviso['protocolo'], aviso['alvo_nome'], frases.get(status, ''), texto_nota, url, fim),
        referencia='aviso:%s' % aviso['protocolo'])


def mudar_status_aviso(id_aviso, status, nota=''):
    if status not in STATUS_AVISO:
        raise ValueError(status)
    agora = config.agora()
    if status in ('resolvido', 'descartado'):
        # ao encerrar, o e-mail de contato é apagado (só servia para responder)
        db.executar("UPDATE correcao SET status = ?, nota_equipe = ?, resolvido_em = COALESCE(resolvido_em, ?), contato = '', "
                    "atualizado_em = ? WHERE id = ?", (status, nota, agora.date().isoformat(), agora.isoformat(timespec='seconds'), id_aviso))
    else:
        db.executar('UPDATE correcao SET status = ?, nota_equipe = ?, resolvido_em = NULL, atualizado_em = ? WHERE id = ?',
                    (status, nota, agora.isoformat(timespec='seconds'), id_aviso))


def dias_entre(inicio, fim):
    return (date.fromisoformat(fim[:10]) - date.fromisoformat(inicio[:10])).days


# ---------------------------------------------------------------------------- indicadores (doc 09)
def indicadores(base, hoje=None):
    hoje = hoje or config.hoje()
    lista = salas(base)
    aulas = [s for s in lista if s['tipo'] == 'sala_aula']
    aulas_ccet = [s for s in aulas if s['ccet']]
    completos = [s for s in lista if not s['faltando']]
    qrs = [dict(r) for r in db.todos('SELECT * FROM qr_code')]
    ativos = [q for q in qrs if q['status'] == 'ativo']
    ccet = {s['chave'] for s in lista if s['ccet']}
    ativos_ccet = [q for q in ativos if q['alvo_tipo'] == 'sala' and q['alvo_chave'] in ccet]
    mes = hoje.strftime('%Y-%m')
    leituras_mes = db.um('SELECT COALESCE(SUM(leituras), 0) AS n FROM leitura_qr WHERE dia LIKE ?', (mes + '%',))['n']
    avisos = [dict(r) for r in db.todos('SELECT * FROM correcao')]
    elegiveis, no_prazo = 0, 0
    for a in avisos:
        idade = (hoje - date.fromisoformat(a['criado_em'][:10])).days
        if a['status'] == 'resolvido':
            elegiveis += 1
            if a['resolvido_em'] and dias_entre(a['criado_em'], a['resolvido_em']) <= DIAS_K7:
                no_prazo += 1
        elif a['status'] in ('novo', 'em_analise') and idade > DIAS_K7:
            elegiveis += 1
    oficiais = [p for l in base.locais.values() for p in l.oficiais]
    oficiais_com_predio = [p for l in base.locais.values() if l.tipo != 'ponto' for p in l.oficiais]

    def razao(a, b):
        return (a / b) if b else None

    return {
        'K1': {'valor': razao(len(oficiais_com_predio), len(oficiais)), 'num': len(oficiais_com_predio), 'den': len(oficiais)},
        'K2': {'valor': razao(sum(1 for s in aulas if not s['faltando']), len(aulas)), 'num': sum(1 for s in aulas if not s['faltando']),
               'den': len(aulas), 'ccet_num': sum(1 for s in aulas_ccet if not s['faltando']), 'ccet_den': len(aulas_ccet)},
        'K3': {'valor': razao(len(completos), len(lista)), 'num': len(completos), 'den': len(lista)},
        'K4': {'valor': razao(sum(1 for s in lista if verificada_recentemente(s, hoje)), len(lista)),
               'num': sum(1 for s in lista if verificada_recentemente(s, hoje)), 'den': len(lista)},
        'K6': {'valor': (leituras_mes / len(ativos)) if ativos else None, 'leituras': leituras_mes, 'ativos': len(ativos), 'mes': mes},
        'K7': {'valor': razao(no_prazo, elegiveis), 'num': no_prazo, 'den': elegiveis,
               'abertos': sum(1 for a in avisos if a['status'] in ('novo', 'em_analise')),
               'atrasados': sum(1 for a in avisos if a['status'] in ('novo', 'em_analise') and (hoje - date.fromisoformat(a['criado_em'][:10])).days > DIAS_K7)},
        'O3': {'ativos_ccet': len(ativos_ccet), 'meta': META_QR_CCET, 'prazo': PRAZO_QR.isoformat(),
               'dias_para_prazo': (PRAZO_QR - hoje).days, 'gerados': len([q for q in qrs if q['status'] == 'gerado'])},
        'salas': {'total': len(lista), 'ccet': len(ccet), 'com_local': sum(1 for s in lista if s['local'] is not None),
                  'local_confirmado': sum(1 for s in lista if s['local_confirmado'])},
    }
