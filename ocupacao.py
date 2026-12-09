"""Ocupação planejada (doc 10, seção 6) e piloto de ocupação em tempo real (doc 10, seção 7).

Planejada
- Fonte padrão: a distribuição do NURCA por turno (PDF público), convertida em ocupacao_planejada: cada uso de turno
  vira uma linha por dia da semana do turno (Matutino, Vespertino e Noturno de segunda a sexta; Sábado no sábado), com
  o horário que o próprio PDF dá. É uma aproximação: a sala reservada num turno pode estar livre em parte dele.
- Quando o NURCA/PROGRAD exportar a grade (sala, dia, início, fim) em CSV, a equipe importa e ela passa a valer para
  aquele período no lugar da distribuição por turno. Nenhuma das duas fontes tem nomes de pessoas.
- Taxa de reserva por sala = horas reservadas na semana / horas disponíveis (janela dos turnos do NURCA).
- O dado é informativo: a alocação oficial continua no sistema acadêmico (doc 10, seção 6, item 4).

Tempo real (piloto em 1 espaço)
- Contadores (ESP32 com PIR ou ToF, exportação agregada de Wi-Fi do NTI, check-in) enviam só o valor agregado de cada
  janela. Não aceitamos nem guardamos identificador de dispositivo (regra 1).
- O público vê só a faixa (vazio, baixo, médio, alto; PIR: vazio ou ocupado), nunca a contagem (regra 2).
- Contagens brutas ficam 90 dias; a série por hora fica (regra 4; rotina limpeza).
- Nada é recebido antes de registrar o RIPD aprovado e a autorização de instalação (regra 5; doc 03, "dicas").
"""
import csv
import hashlib
import io
import json
import re
import secrets
from datetime import date, datetime, time, timedelta

import config
import db
import texto

DIAS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']
DIAS_CURTOS = ['seg', 'ter', 'qua', 'qui', 'sex', 'sab', 'dom']
SEMANA = (0, 1, 2, 3, 4)
TURNOS = {                     # janela padrão de cada turno na distribuição do NURCA 2026.2
    'Matutino': (SEMANA, '07:30', '12:50'),
    'Vespertino': (SEMANA, '13:30', '18:50'),
    'Noturno': (SEMANA, '19:00', '22:30'),
    'Sábado': ((5,), '08:00', '11:30'),
}
# horas disponíveis = janelas dos turnos do NURCA (dias úteis e sábado)
JANELAS = [(d, '07:30', '12:50') for d in SEMANA] + [(d, '13:30', '18:50') for d in SEMANA] + \
          [(d, '19:00', '22:30') for d in SEMANA] + [(5, '08:00', '11:30'), (5, '14:00', '17:30')]
COLUNAS = [('Seg–Sex', 'Matutino', SEMANA, '07:30', '12:50'), ('Seg–Sex', 'Vespertino', SEMANA, '13:30', '18:50'),
           ('Seg–Sex', 'Noturno', SEMANA, '19:00', '22:30'), ('Sábado', 'manhã', (5,), '08:00', '11:30'),
           ('Sábado', 'tarde', (5,), '14:00', '17:30')]
LIMIAR_BAIXA = 0.30            # proposta da equipe LASI, a validar com PREFCAM e PROGRAD
LIMIAR_ALTA = 0.80
FAIXAS = {'vazio': 'Vazio', 'baixo': 'Baixo', 'medio': 'Médio', 'alto': 'Alto', 'ocupado': 'Em uso'}
METODOS = {'wifi_agregado': 'Wi-Fi agregado (NTI)', 'pir': 'Sensor PIR + ESP32 (presença)', 'tof': 'Sensor ToF + ESP32 (contagem na porta)',
           'checkin': 'Check-in sem identificação'}
CAMPOS_PROIBIDOS = re.compile(r'mac|^ip$|ip_|endereco|bssid|usuario|login|e-?mail|nome|imei|cpf|matricula|dispositivo_id|device|uuid|serial',
                              re.I)
PERSONAIS_CSV = re.compile(r'docente|professor|aluno|estudante|discente|matr[ií]cula|cpf|e-?mail|telefone|nome_pessoa', re.I)
APROVACOES_PILOTO = ('ripd', 'instalacao_sensor')
TIPOS_APROVACAO = {
    'dicionario': 'Dicionário de dados de espaços aprovado pela PREFCAM (doc 03, passo 17)',
    'qr_ccet': 'Autorização da direção do CCET e da PREFCAM para instalar QR codes (doc 03, passo 20)',
    'exclusoes': 'Lista de exclusões validada pela segurança do campus (doc 10, seção 8)',
    'ripd': 'RIPD e FAQ do piloto aprovados (Procuradoria/encarregado de dados e coordenação; doc 10, seção 7)',
    'instalacao_sensor': 'Autorização para instalar o contador no espaço do piloto (direção do centro, PREFCAM e NTI)',
}


# ============================================================================ utilidades de horário
def hm(texto_hora):
    """'7:30' -> '07:30'; inválido -> ''."""
    m = re.fullmatch(r'\s*(\d{1,2})[:h](\d{2})\s*', texto_hora or '')
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return ''
    return '%02d:%s' % (int(m.group(1)), m.group(2))


def minutos(hhmm):
    h, m = hhmm.split(':')
    return int(h) * 60 + int(m)


def ler_horario(texto_horario):
    """'7:30 às 12:50' -> ('07:30', '12:50') ou None."""
    partes = re.split(r'\s*(?:às|as|a|-|–)\s*', (texto_horario or '').strip())
    if len(partes) != 2:
        return None
    ini, fim = hm(partes[0]), hm(partes[1])
    if not ini or not fim or minutos(fim) <= minutos(ini):
        return None
    return ini, fim


def horas_janelas(janelas):
    return sum(minutos(f) - minutos(i) for _, i, f in janelas) / 60


HORAS_DISPONIVEIS = horas_janelas(JANELAS)


def ler_dia(valor):
    """'seg', 'Segunda-feira', '1' (segunda) ... -> 0..6 ou None."""
    v = texto.normalizar(str(valor or '')).replace('-feira', '').replace(' feira', '').strip()
    if v.isdigit():
        n = int(v)
        return n - 1 if 1 <= n <= 7 else None
    for i, (curto, longo) in enumerate(zip(DIAS_CURTOS, DIAS)):
        if v == curto or v == texto.normalizar(longo) or (len(v) >= 3 and texto.normalizar(longo).startswith(v)):
            return i
    return None


def para_datetime(valor):
    """ISO com ou sem fuso -> datetime no horário do Acre."""
    d = datetime.fromisoformat(str(valor).strip().replace('Z', '+00:00'))
    if d.tzinfo is None:
        d = d.replace(tzinfo=config.FUSO_ACRE)
    return d.astimezone(config.FUSO_ACRE)


# ============================================================================ planejada: importação
def periodo_da_base(base):
    return (((base.ufac or {}).get('nurca')) or {}).get('semestre') or ''


def linhas_nurca(base):
    """Linhas de ocupacao_planejada a partir dos usos por turno das salas da distribuição do NURCA."""
    linhas = []
    for s in base.salas_importadas:
        if s['origem'] != 'nurca':
            continue
        for u in s.get('uso') or []:
            padrao = TURNOS.get(u.get('turno'))
            if not padrao:
                continue
            dias, ini, fim = padrao
            lido = ler_horario(u.get('horario'))
            if lido:
                ini, fim = lido
            curso = ('%s %s' % (u.get('curso', ''), u.get('periodo', ''))).strip()
            for d in dias:
                linhas.append({'sala_chave': s['chave'], 'bloco': s.get('bloco_nome', ''), 'dia_semana': d, 'inicio': ini,
                               'fim': fim, 'turno': u.get('turno', ''), 'curso': curso[:120]})
    return linhas


def sincronizar_nurca(base):
    """Guarda (ou atualiza) a distribuição do semestre atual em ocupacao_planejada. Os semestres anteriores ficam,
    para a comparação entre semestres. Devolve quantas linhas entraram (0 se já estava em dia)."""
    nurca = ((base.ufac or {}).get('nurca')) or {}
    periodo = nurca.get('semestre')
    if not periodo:
        return 0
    doc = nurca.get('data_documento') or ''
    atual = db.um('SELECT * FROM periodo_letivo WHERE periodo = ?', (periodo,))
    ja = db.um("SELECT COUNT(*) AS n FROM ocupacao_planejada WHERE periodo = ? AND origem = 'nurca_turno'", (periodo,))['n']
    if atual and (atual['data_documento'] or '') == doc and ja:
        return 0
    linhas = linhas_nurca(base)
    con = db.obter()
    with con:
        con.execute("DELETE FROM ocupacao_planejada WHERE periodo = ? AND origem = 'nurca_turno'", (periodo,))
        con.executemany('INSERT INTO ocupacao_planejada (periodo, sala_chave, bloco, dia_semana, inicio, fim, turno, curso, origem) '
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'nurca_turno')",
                        [(periodo, l['sala_chave'], l['bloco'], l['dia_semana'], l['inicio'], l['fim'], l['turno'], l['curso']) for l in linhas])
        titulo = 'NURCA: %s (documento de %s)' % (nurca.get('titulo', 'distribuição dos cursos por bloco e sala'), doc)
        if atual:
            con.execute('UPDATE periodo_letivo SET documento = ?, data_documento = ?, importado_em = ? WHERE periodo = ?',
                        (titulo[:300], doc, db.agora_iso(), periodo))
        else:
            con.execute('INSERT INTO periodo_letivo (periodo, documento, data_documento, importado_em) VALUES (?, ?, ?, ?)',
                        (periodo, titulo[:300], doc, db.agora_iso()))
    return len(linhas)


def periodos():
    return db.todos('SELECT * FROM periodo_letivo ORDER BY periodo DESC')


def periodo_atual(base):
    p = periodo_da_base(base)
    if p:
        return p
    r = db.um('SELECT periodo FROM periodo_letivo ORDER BY periodo DESC LIMIT 1')
    return r['periodo'] if r else ''


def origem_ativa(periodo):
    tem_grade = db.um("SELECT 1 FROM ocupacao_planejada WHERE periodo = ? AND origem = 'grade_csv' LIMIT 1", (periodo,))
    return 'grade_csv' if tem_grade else 'nurca_turno'


def reservas(periodo, origem=None):
    origem = origem or origem_ativa(periodo)
    return [dict(r) for r in db.todos('SELECT * FROM ocupacao_planejada WHERE periodo = ? AND origem = ? ORDER BY sala_chave, dia_semana, inicio',
                                      (periodo, origem))]


def gravar_datas_periodo(periodo, inicio, fim):
    db.executar('UPDATE periodo_letivo SET inicio = ?, fim = ? WHERE periodo = ?', (inicio or None, fim or None, periodo))


def _chaves_salas(base):
    """Índice para casar a coluna 'sala' do CSV: chave do app, código da porta ou 'bloco sala N'."""
    import cadastro
    indice = {}
    for s in cadastro.salas(base, incluir_ocultas=True):
        indice[s['chave'].lower()] = s
        if s.get('codigo'):
            indice[texto.normalizar(s['codigo'])] = s
        if s['origem'] == 'nurca':
            indice[texto.normalizar('%s sala %s' % (s['bloco_nome'], s.get('numero', '')))] = s
    return indice


def importar_grade(conteudo, periodo, base):
    """Importa a grade (CSV com sala, dia, inicio, fim e, opcional, curso). Substitui a grade anterior do período.
    Devolve (linhas importadas, lista de problemas)."""
    periodo = (periodo or '').strip()
    if not re.fullmatch(r'\d{4}\.[12]', periodo):
        raise ValueError('Informe o período no formato 2027.1.')
    texto_csv = conteudo.lstrip('\ufeff')
    amostra = texto_csv[:2000]
    sep = ';' if amostra.count(';') >= amostra.count(',') else ','
    leitor = csv.DictReader(io.StringIO(texto_csv), delimiter=sep)
    cab = [texto.normalizar(c or '').replace(' ', '_') for c in (leitor.fieldnames or [])]
    if not cab:
        raise ValueError('O arquivo está vazio.')
    proibidas = [c for c in (leitor.fieldnames or []) if PERSONAIS_CSV.search(texto.normalizar(c or ''))]
    if proibidas:
        raise ValueError('A grade não pode ter dados de pessoas (colunas: %s). Tire essas colunas e envie de novo.' % ', '.join(proibidas))
    falta = [c for c in ('sala', 'dia', 'inicio', 'fim') if c not in cab]
    if falta:
        raise ValueError('Faltam as colunas: %s. Use o modelo (sala;dia;inicio;fim;curso).' % ', '.join(falta))
    leitor.fieldnames = cab
    indice = _chaves_salas(base)
    boas, problemas = [], []
    for n, linha in enumerate(leitor, start=2):
        if n > 20001:
            problemas.append('Arquivo com mais de 20.000 linhas: o resto foi ignorado.')
            break
        if not any((v or '').strip() for v in linha.values() if isinstance(v, str)):
            continue
        bruto = (linha.get('sala') or '').strip()
        s = indice.get(bruto.lower()) or indice.get(texto.normalizar(bruto))
        dia = ler_dia(linha.get('dia'))
        ini, fim = hm(linha.get('inicio')), hm(linha.get('fim'))
        if not s:
            problemas.append('Linha %d: sala "%s" não encontrada (use a coluna sala_chave do modelo).' % (n, bruto[:40]))
            continue
        if dia is None:
            problemas.append('Linha %d: dia "%s" não reconhecido (use seg, ter, qua, qui, sex, sab ou 1 a 7).' % (n, (linha.get('dia') or '')[:20]))
            continue
        if not ini or not fim or minutos(fim) <= minutos(ini):
            problemas.append('Linha %d: horário inválido (use HH:MM, com o fim depois do início).' % n)
            continue
        boas.append((periodo, s['chave'], s.get('bloco_nome') or (s['local'].nome if s.get('local') is not None else ''), dia, ini, fim,
                     '', (linha.get('curso') or linha.get('turma') or '').strip()[:120]))
    if not boas:
        raise ValueError('Nenhuma linha válida. ' + (' '.join(problemas[:3]) if problemas else ''))
    con = db.obter()
    with con:
        con.execute("DELETE FROM ocupacao_planejada WHERE periodo = ? AND origem = 'grade_csv'", (periodo,))
        con.executemany('INSERT INTO ocupacao_planejada (periodo, sala_chave, bloco, dia_semana, inicio, fim, turno, curso, origem) '
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'grade_csv')", boas)
        if not con.execute('SELECT 1 FROM periodo_letivo WHERE periodo = ?', (periodo,)).fetchone():
            con.execute('INSERT INTO periodo_letivo (periodo, documento, importado_em) VALUES (?, ?, ?)',
                        (periodo, 'Grade de horários importada em CSV pela equipe', db.agora_iso()))
    return len(boas), problemas


def modelo_csv(base):
    import cadastro
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['sala', 'dia', 'inicio', 'fim', 'curso', 'bloco_na_fonte', 'nome_da_sala', 'predio_no_mapa'])
    for s in sorted(cadastro.salas(base), key=lambda x: (x['bloco_nome'], x['nome'])):
        if s['tipo'] not in ('sala_aula', 'laboratorio', 'auditorio'):
            continue
        w.writerow([s['chave'], '', '', '', '', s['bloco_nome'], s['nome'], s['local'].nome if s['local'] is not None else ''])
    return '\ufeff' + buf.getvalue()


# ============================================================================ planejada: cálculo
def _uniao(intervalos):
    """[(ini_min, fim_min)] -> lista sem sobreposição."""
    saida = []
    for a, b in sorted(intervalos):
        if saida and a <= saida[-1][1]:
            saida[-1] = (saida[-1][0], max(saida[-1][1], b))
        else:
            saida.append((a, b))
    return saida


def taxas_por_sala(periodo, origem=None):
    """{sala_chave: {'horas': h por semana, 'taxa': h / horas disponíveis, 'bloco'}}."""
    por = {}
    for r in reservas(periodo, origem):
        por.setdefault(r['sala_chave'], {'bloco': r['bloco'], 'dias': {}})['dias'].setdefault(r['dia_semana'], []).append(
            (minutos(r['inicio']), minutos(r['fim'])))
    saida = {}
    for chave, v in por.items():
        total = sum(b - a for dia in v['dias'].values() for a, b in _uniao(dia))
        saida[chave] = {'horas': total / 60, 'taxa': min(1.0, (total / 60) / HORAS_DISPONIVEIS), 'bloco': v['bloco']}
    return saida


def _ocupa(intervalos_dia, ini, fim):
    """Minutos da janela [ini, fim) cobertos por reservas do dia."""
    a0, b0 = minutos(ini), minutos(fim)
    return sum(max(0, min(b, b0) - max(a, a0)) for a, b in _uniao(intervalos_dia))


def mapa_calor(periodo, base, origem=None):
    """Por bloco: fração das salas reservadas em cada coluna (turnos de seg a sex e sábado).
    Com a grade em CSV, cada dia útil vira uma coluna."""
    import cadastro
    origem = origem or origem_ativa(periodo)
    linhas = reservas(periodo, origem)
    salas_todas = [s for s in cadastro.salas(base) if s['origem'] == 'nurca' or any(r['sala_chave'] == s['chave'] for r in linhas)]
    por_sala = {}
    for r in linhas:
        por_sala.setdefault(r['sala_chave'], {}).setdefault(r['dia_semana'], []).append((minutos(r['inicio']), minutos(r['fim'])))
    colunas = list(COLUNAS)
    if origem == 'grade_csv':
        colunas = [(DIAS[d][:3], t, (d,), i, f) for d in SEMANA for (_, t, _, i, f) in COLUNAS[:3]] + COLUNAS[3:]
    blocos = {}
    for s in salas_todas:
        nome = s.get('bloco_nome') or (s['local'].nome if s['local'] is not None else 'Sem bloco')
        blocos.setdefault(nome, {'salas': [], 'local': s['local']})['salas'].append(s['chave'])
    tabela = []
    for nome in sorted(blocos, key=texto.normalizar):
        b = blocos[nome]
        celulas = []
        for (dia_rot, turno, dias, ini, fim) in colunas:
            dur = minutos(fim) - minutos(ini)
            usado = 0.0
            for chave in b['salas']:
                usado += sum(_ocupa(por_sala.get(chave, {}).get(d, []), ini, fim) for d in dias) / (dur * len(dias))
            celulas.append(usado / len(b['salas']) if b['salas'] else 0.0)
        tabela.append({'bloco': nome, 'local': b['local'], 'salas': len(b['salas']), 'celulas': celulas})
    return {'colunas': [(c[0], c[1]) for c in colunas], 'linhas': tabela, 'origem': origem}


def comparacao_periodos(base):
    saida = []
    for p in periodos():
        origem = origem_ativa(p['periodo'])
        t = taxas_por_sala(p['periodo'], origem)
        if not t:
            continue
        taxas = [v['taxa'] for v in t.values()]
        saida.append({'periodo': p['periodo'], 'origem': origem, 'salas': len(t), 'horas': sum(v['horas'] for v in t.values()),
                      'media': sum(taxas) / len(taxas), 'baixa': sum(1 for x in taxas if x < LIMIAR_BAIXA),
                      'alta': sum(1 for x in taxas if x >= LIMIAR_ALTA), 'documento': p['documento']})
    return saida


def situacao_agora(base, quando=None):
    """Ocupação planejada agora: em uso ou livre no plano, sala por sala, agrupado por bloco."""
    import cadastro
    quando = quando or config.agora()
    periodo = periodo_atual(base)
    dia, hora = quando.weekday(), quando.strftime('%H:%M')
    info = {'quando': quando, 'dia': DIAS[dia], 'hora': hora, 'periodo': periodo, 'situacao': 'aula', 'turno': '', 'blocos': [],
            'em_uso': 0, 'livres': 0, 'origem': origem_ativa(periodo) if periodo else ''}
    if not periodo:
        info['situacao'] = 'sem_dados'
        return info
    p = db.um('SELECT * FROM periodo_letivo WHERE periodo = ?', (periodo,))
    if p and p['inicio'] and p['fim'] and not (p['inicio'] <= quando.date().isoformat() <= p['fim']):
        info['situacao'] = 'fora_periodo'
        info['periodo_inicio'], info['periodo_fim'] = p['inicio'], p['fim']
        return info
    janela = next(((i, f) for d, i, f in JANELAS if d == dia and i <= hora < f), None)
    if janela is None:
        info['situacao'] = 'fora' if dia == 6 or hora < '07:30' or hora >= '22:30' or (dia == 5 and hora >= '17:30') else 'intervalo'
        return info
    info['turno'] = next((t for t, (dias, i, f) in TURNOS.items() if dia in dias and i <= hora < f), 'Sábado tarde' if dia == 5 else '')
    agora_res = {}
    for r in db.todos('SELECT * FROM ocupacao_planejada WHERE periodo = ? AND origem = ? AND dia_semana = ? AND inicio <= ? AND fim > ?',
                      (periodo, info['origem'], dia, hora, hora)):
        agora_res.setdefault(r['sala_chave'], []).append(dict(r))
    blocos = {}
    for s in cadastro.salas(base, so_publicas=True):
        if s['origem'] != 'nurca' and s['chave'] not in agora_res:
            continue
        nome = s.get('bloco_nome') or (s['local'].nome if s['local'] is not None else 'Sem bloco')
        uso = agora_res.get(s['chave'], [])
        blocos.setdefault(nome, {'nome': nome, 'local': s['local'], 'salas': []})['salas'].append({
            'sala': s, 'em_uso': bool(uso), 'cursos': sorted({u['curso'] for u in uso if u['curso']}),
            'ate': max((u['fim'] for u in uso), default='')})
    for b in blocos.values():
        b['salas'].sort(key=lambda x: (not x['em_uso'], texto.normalizar(x['sala']['nome'])))
        b['em_uso'] = sum(1 for x in b['salas'] if x['em_uso'])
        info['em_uso'] += b['em_uso']
        info['livres'] += len(b['salas']) - b['em_uso']
    info['blocos'] = sorted(blocos.values(), key=lambda b: texto.normalizar(b['nome']))
    return info


def agora_da_sala(chave, base, quando=None):
    """Para a página da sala: ('em_uso', cursos, até) ou ('livre', ...), ('fora', ...)."""
    quando = quando or config.agora()
    periodo = periodo_atual(base)
    if not periodo:
        return None
    dia, hora = quando.weekday(), quando.strftime('%H:%M')
    janela = next(((i, f) for d, i, f in JANELAS if d == dia and i <= hora < f), None)
    if janela is None:
        return {'situacao': 'fora', 'dia': DIAS[dia], 'hora': hora}
    uso = db.todos('SELECT * FROM ocupacao_planejada WHERE periodo = ? AND origem = ? AND sala_chave = ? AND dia_semana = ? AND inicio <= ? AND fim > ?',
                   (periodo, origem_ativa(periodo), chave, dia, hora, hora))
    return {'situacao': 'em_uso' if uso else 'livre', 'cursos': sorted({u['curso'] for u in uso if u['curso']}),
            'ate': max((u['fim'] for u in uso), default=''), 'dia': DIAS[dia], 'hora': hora}


# ============================================================================ piloto: estado e aprovações
def aprovacoes_validas(tipo):
    return db.todos('SELECT * FROM aprovacao WHERE tipo = ? AND revogada_em IS NULL ORDER BY data DESC, id DESC', (tipo,))


def ultima_aprovacao(tipo):
    lista = aprovacoes_validas(tipo)
    return lista[0] if lista else None


def registrar_aprovacao(tipo, data, quem_aprovou, referencia, observacao, por):
    if tipo not in TIPOS_APROVACAO:
        raise ValueError('Tipo de aprovação desconhecido.')
    try:
        dia = date.fromisoformat(data or '')
    except ValueError:
        raise ValueError('Informe a data da aprovação.')
    if dia > config.hoje():
        raise ValueError('A data não pode ser no futuro.')
    quem_aprovou = ' '.join((quem_aprovou or '').split())[:160]
    referencia = ' '.join((referencia or '').split())[:200]
    if not quem_aprovou or not referencia:
        raise ValueError('Diga quem aprovou (setor ou instância) e a referência (processo SEI, despacho, ata ou e-mail).')
    # registrado_em com microssegundos: decide se a lista de exclusões mudou depois da validação
    return db.executar('INSERT INTO aprovacao (tipo, data, quem_aprovou, referencia, observacao, registrado_em, registrado_por) '
                       'VALUES (?, ?, ?, ?, ?, ?, ?)', (tipo, dia.isoformat(), quem_aprovou, referencia, (observacao or '').strip()[:600],
                                                        config.agora().isoformat(), por)).lastrowid


def estado_piloto():
    estado = db.ler_config('piloto_estado', 'aguardando')
    suspenso_em = db.ler_config('piloto_suspenso_em', '')
    ripd = ultima_aprovacao('ripd')
    inst = ultima_aprovacao('instalacao_sensor')
    faltando = []
    if not ripd:
        faltando.append('RIPD e FAQ aprovados')
    elif suspenso_em and ripd['registrado_em'] < suspenso_em:
        faltando.append('nova aprovação do RIPD depois da suspensão de %s' % suspenso_em[:10])
    if not inst:
        faltando.append('autorização de instalação do contador')
    return {'estado': estado, 'ripd': ripd, 'instalacao': inst, 'faltando': faltando, 'pode_ativar': not faltando and estado != 'ativo',
            'suspenso_em': suspenso_em, 'motivo': db.ler_config('piloto_suspenso_motivo', ''),
            'ativado_em': db.ler_config('piloto_ativado_em', '')}


def ativar_piloto():
    e = estado_piloto()
    if e['faltando']:
        raise ValueError('Para ligar o piloto falta: %s.' % '; '.join(e['faltando']))
    db.gravar_config('piloto_estado', 'ativo')
    db.gravar_config('piloto_ativado_em', db.agora_iso())
    db.gravar_config('piloto_suspenso_motivo', '')


def suspender_piloto(motivo):
    db.gravar_config('piloto_estado', 'suspenso')
    db.gravar_config('piloto_suspenso_em', config.agora().isoformat())     # microssegundos: compara com o RIPD novo
    db.gravar_config('piloto_suspenso_motivo', (motivo or '')[:300])


def piloto_ativo():
    return db.ler_config('piloto_estado', 'aguardando') == 'ativo'


# ============================================================================ piloto: sensores e leituras
def _hash(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def sensores(incluir_inativos=True):
    sql = 'SELECT * FROM sensor' + ('' if incluir_inativos else ' WHERE ativo = 1') + ' ORDER BY ativo DESC, id'
    return [dict(r) for r in db.todos(sql)]


def sensor(id_sensor):
    r = db.um('SELECT * FROM sensor WHERE id = ?', (id_sensor,))
    return dict(r) if r else None


def sensor_da_sala(sala_chave):
    r = db.um('SELECT * FROM sensor WHERE sala_chave = ? AND ativo = 1 ORDER BY id DESC LIMIT 1', (sala_chave,))
    return dict(r) if r else None


def ler_funcionamento(textof):
    """'seg-sex 07:00-22:30; sab 08:00-12:00' -> [(dia, 'HH:MM', 'HH:MM')]."""
    saida = []
    for parte in (textof or '').split(';'):
        limpo = texto.sem_acento(parte).strip().lower()
        m = re.fullmatch(r'([a-z]{3})(?:\s*-\s*([a-z]{3}))?\s+(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})', limpo)
        if not m:
            continue
        d1 = ler_dia(m.group(1))
        d2 = ler_dia(m.group(2)) if m.group(2) else d1
        ini, fim = hm(m.group(3)), hm(m.group(4))
        if d1 is None or d2 is None or not ini or not fim or minutos(fim) <= minutos(ini):
            continue
        for d in range(d1, d2 + 1):
            saida.append((d, ini, fim))
    return saida


def criar_sensor(nome, sala_chave, metodo, capacidade_ref, fator, janela_min, funcionamento, base):
    import cadastro
    nome = ' '.join((nome or '').split())[:80]
    if not nome:
        raise ValueError('Dê um nome ao contador (ex.: Porta principal da biblioteca).')
    s = cadastro.sala(base, sala_chave)
    if s is None:
        raise ValueError('Escolha o espaço do piloto na lista.')
    if metodo not in METODOS:
        raise ValueError('Escolha o método.')
    cap = None
    if capacidade_ref not in (None, ''):
        try:
            cap = int(capacidade_ref)
        except (TypeError, ValueError):
            raise ValueError('Capacidade de referência: use só números.')
        if not 1 <= cap <= 5000:
            raise ValueError('Capacidade de referência fora do esperado (1 a 5000).')
    if metodo != 'pir' and not cap and not s.get('capacidade'):
        raise ValueError('Para contar pessoas o contador precisa de uma capacidade de referência (o espaço ainda não tem capacidade cadastrada).')
    try:
        fator = float(str(fator or '1').replace(',', '.'))
    except ValueError:
        raise ValueError('Fator de calibração: use um número (ex.: 1,3 dispositivos por pessoa).')
    if not 0.2 <= fator <= 10:
        raise ValueError('Fator de calibração fora do esperado (0,2 a 10).')
    try:
        janela_min = int(janela_min or 15)
    except ValueError:
        janela_min = 15
    janela_min = max(1, min(60, janela_min))
    if not ler_funcionamento(funcionamento):
        raise ValueError('Horário de funcionamento: use o formato "seg-sex 07:00-22:30; sab 08:00-12:00".')
    token = 'mc_' + secrets.token_urlsafe(32)
    cur = db.executar('INSERT INTO sensor (nome, sala_chave, metodo, capacidade_ref, fator, janela_min, funcionamento, token_hash, token_criado_em, '
                      'ativo, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)',
                      (nome, s['chave'], metodo, cap, fator, janela_min, funcionamento.strip()[:120], _hash(token), db.agora_iso(), db.agora_iso()))
    return cur.lastrowid, token


def novo_token(id_sensor):
    token = 'mc_' + secrets.token_urlsafe(32)
    db.executar('UPDATE sensor SET token_hash = ?, token_criado_em = ? WHERE id = ?', (_hash(token), db.agora_iso(), id_sensor))
    return token


def desativar_sensor(id_sensor):
    db.executar("UPDATE sensor SET ativo = 0, token_hash = '' WHERE id = ?", (id_sensor,))


def sensor_pelo_token(token):
    if not token or not token.startswith('mc_') or len(token) > 80:
        return None
    r = db.um('SELECT * FROM sensor WHERE token_hash = ? AND ativo = 1', (_hash(token),))
    return dict(r) if r else None


def capacidade_do(sens, base):
    if sens.get('capacidade_ref'):
        return sens['capacidade_ref']
    import cadastro
    s = cadastro.sala(base, sens['sala_chave'])
    return (s or {}).get('capacidade')


def faixa(valor, capacidade, metodo, fator=1.0):
    """Faixa publicada (doc 10, seção 7, regra 2)."""
    if valor <= 0:
        return 'vazio'
    if metodo == 'pir':
        return 'ocupado'
    pessoas = valor / (fator or 1.0)
    if not capacidade:
        return 'medio'
    proporcao = pessoas / capacidade
    if proporcao <= 0.30:
        return 'baixo'
    if proporcao <= 0.70:
        return 'medio'
    return 'alto'


class LeituraInvalida(ValueError):
    pass


def validar_leitura(item, sens):
    """Item da API ou do CSV -> (inicio, fim, valor). Recusa campos que identificam pessoa ou aparelho."""
    if not isinstance(item, dict):
        raise LeituraInvalida('cada leitura é um objeto JSON')
    proibidos = [k for k in item if CAMPOS_PROIBIDOS.search(str(k))]
    if proibidos:
        raise LeituraInvalida('campos não aceitos (podem identificar pessoas ou aparelhos): %s' % ', '.join(sorted(proibidos)))
    ini = item.get('inicio') or item.get('janela_inicio')
    fim = item.get('fim') or item.get('janela_fim')
    valor = item.get('valor', item.get('contagem', item.get('presenca')))
    if isinstance(valor, bool):
        valor = 1 if valor else 0
    try:
        valor = int(valor)
    except (TypeError, ValueError):
        raise LeituraInvalida('valor precisa ser um número inteiro (contagem agregada ou 0/1 de presença)')
    if valor < 0 or valor > 20000:
        raise LeituraInvalida('valor fora do esperado')
    try:
        ini_d = para_datetime(ini)
        fim_d = para_datetime(fim) if fim else ini_d + timedelta(minutes=sens['janela_min'])
    except (TypeError, ValueError):
        raise LeituraInvalida('inicio e fim precisam estar no formato ISO 8601 (ex.: 2027-10-05T10:00:00-05:00)')
    if fim_d <= ini_d or fim_d - ini_d > timedelta(hours=2):
        raise LeituraInvalida('janela inválida (o fim vem depois do início e a janela tem no máximo 2 horas)')
    if ini_d > config.agora() + timedelta(minutes=5):
        raise LeituraInvalida('janela no futuro')
    return ini_d, fim_d, valor


def registrar_leituras(sens, itens, base, origem='api'):
    """Grava as leituras válidas. Devolve (gravadas, problemas)."""
    if not piloto_ativo():
        raise PermissionError('o piloto não está ativo (falta aprovação do RIPD e autorização, ou a coleta foi suspensa)')
    cap = capacidade_do(sens, base)
    gravadas, problemas = 0, []
    con = db.obter()
    agora = db.agora_iso()
    with con:
        for n, item in enumerate(itens[:500], start=1):
            try:
                ini, fim, valor = validar_leitura(item, sens)
            except LeituraInvalida as e:
                problemas.append('leitura %d: %s' % (n, e))
                continue
            fx = faixa(valor, cap, sens['metodo'], sens.get('fator') or 1.0)
            con.execute('INSERT INTO ocupacao_observada (sensor_id, sala_chave, janela_inicio, janela_fim, metodo, valor, faixa, recebido_em, origem) '
                        'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (sensor_id, janela_inicio) DO UPDATE SET janela_fim = excluded.janela_fim, '
                        'valor = excluded.valor, faixa = excluded.faixa, recebido_em = excluded.recebido_em',
                        (sens['id'], sens['sala_chave'], ini.isoformat(timespec='seconds'), fim.isoformat(timespec='seconds'),
                         sens['metodo'], valor, fx, agora, origem))
            gravadas += 1
        if gravadas:
            con.execute('UPDATE sensor SET ultimo_envio_em = ?, alerta_offline_em = NULL WHERE id = ?', (agora, sens['id']))
    if len(itens) > 500:
        problemas.append('só as primeiras 500 leituras de cada envio são aceitas')
    return gravadas, problemas


def importar_leituras_csv(conteudo, sens, base):
    """Exportação do NTI ou do contador: colunas inicio;fim;valor (ou dispositivos/contagem)."""
    texto_csv = conteudo.lstrip('\ufeff')
    sep = ';' if texto_csv[:2000].count(';') >= texto_csv[:2000].count(',') else ','
    leitor = csv.DictReader(io.StringIO(texto_csv), delimiter=sep)
    cab = [texto.normalizar(c or '').replace(' ', '_') for c in (leitor.fieldnames or [])]
    proibidos = [c for c in cab if CAMPOS_PROIBIDOS.search(c)]
    if proibidos:
        raise ValueError('O arquivo tem colunas que podem identificar pessoas ou aparelhos (%s). O piloto só aceita contagens.' % ', '.join(proibidos))
    leitor.fieldnames = cab
    itens = []
    for linha in leitor:
        valor = linha.get('valor') or linha.get('dispositivos') or linha.get('contagem') or linha.get('presenca')
        itens.append({'inicio': linha.get('inicio') or linha.get('janela_inicio'), 'fim': linha.get('fim') or linha.get('janela_fim'),
                      'valor': valor})
    if not itens:
        raise ValueError('Nenhuma linha no arquivo.')
    total, problemas = 0, []
    for i in range(0, len(itens), 500):
        g, p = registrar_leituras(sens, itens[i:i + 500], base, origem='importacao')
        total += g
        problemas += p
    return total, problemas


def ultima_leitura(sala_chave):
    r = db.um('SELECT * FROM ocupacao_observada WHERE sala_chave = ? ORDER BY janela_fim DESC LIMIT 1', (sala_chave,))
    return dict(r) if r else None


def situacao_publica(sala_chave):
    """O que a página pública mostra do piloto para esta sala (só a faixa)."""
    sens = sensor_da_sala(sala_chave)
    if not sens:
        return None
    e = estado_piloto()
    saida = {'estado': e['estado'], 'metodo': METODOS.get(sens['metodo'], sens['metodo']), 'faixa': None, 'atualizado_em': None,
             'idade_min': None}
    if e['estado'] != 'ativo':
        return saida
    ult = ultima_leitura(sala_chave)
    if not ult:
        saida['estado'] = 'aguardando_sensor'
        return saida
    idade = (config.agora() - para_datetime(ult['janela_fim'])).total_seconds() / 60
    saida.update({'faixa': ult['faixa'], 'atualizado_em': ult['janela_fim'], 'idade_min': max(0, round(idade))})
    if idade > max(60, 3 * sens['janela_min']):
        saida['estado'] = 'sem_leitura_recente'
    return saida


# ============================================================================ piloto: agregação, K10 e alertas
def agregar_horas(dias=3):
    """Recalcula ocupacao_hora para as horas com contagens brutas nos últimos dias."""
    desde = (config.agora() - timedelta(days=dias)).isoformat(timespec='seconds')
    linhas = db.todos('SELECT * FROM ocupacao_observada WHERE janela_inicio >= ? ORDER BY sala_chave, janela_inicio', (desde,))
    grupos = {}
    for r in linhas:
        ini = para_datetime(r['janela_inicio'])
        fim = para_datetime(r['janela_fim'])
        grupos.setdefault((r['sala_chave'], ini.strftime('%Y-%m-%dT%H')), []).append((r, max(1, round((fim - ini).total_seconds() / 60))))
    ordem = ['vazio', 'baixo', 'medio', 'ocupado', 'alto']
    con = db.obter()
    with con:
        for (sala, hora), itens in grupos.items():
            valores = [r['valor'] for r, _ in itens]
            minutos_dado = min(60, sum(m for _, m in itens))
            faixas = {}
            for r, m in itens:
                faixas[r['faixa']] = faixas.get(r['faixa'], 0) + m
            predominante = max(faixas.items(), key=lambda kv: (kv[1], ordem.index(kv[0])))[0]
            con.execute('INSERT INTO ocupacao_hora (sala_chave, hora, leituras, media, maximo, minutos_com_dado, faixa) VALUES (?, ?, ?, ?, ?, ?, ?) '
                        'ON CONFLICT (sala_chave, hora) DO UPDATE SET leituras = excluded.leituras, media = excluded.media, '
                        'maximo = excluded.maximo, minutos_com_dado = excluded.minutos_com_dado, faixa = excluded.faixa',
                        (sala, hora, len(itens), sum(valores) / len(valores), max(valores), minutos_dado, predominante))
    return len(grupos)


def _minutos_funcionamento(func, inicio, fim):
    """Conjunto de minutos (desde a época) de funcionamento entre inicio e fim (datetimes do Acre)."""
    saida = set()
    dia = inicio.date()
    while dia <= fim.date():
        for d, i, f in func:
            if d == dia.weekday():
                a = datetime.combine(dia, time.fromisoformat(i), config.FUSO_ACRE)
                b = datetime.combine(dia, time.fromisoformat(f), config.FUSO_ACRE)
                a, b = max(a, inicio), min(b, fim)
                if b > a:
                    base_min = int(a.timestamp() // 60)
                    saida.update(range(base_min, int(b.timestamp() // 60)))
        dia += timedelta(days=1)
    return saida


def disponibilidade(sens, dias=7, agora=None):
    """K10: minutos com leitura / minutos de funcionamento, na janela dos últimos `dias` desde que o piloto foi ligado."""
    agora = agora or config.agora()
    inicio = agora - timedelta(days=dias)
    ativado = db.ler_config('piloto_ativado_em', '')
    if not ativado:
        return None
    inicio = max(inicio, para_datetime(ativado), para_datetime(sens['criado_em']))
    fim = agora
    e = db.ler_config('piloto_estado', '')
    if e == 'suspenso' and db.ler_config('piloto_suspenso_em', ''):
        fim = min(fim, para_datetime(db.ler_config('piloto_suspenso_em')))
    if fim <= inicio:
        return None
    func = ler_funcionamento(sens['funcionamento'])
    operacao = _minutos_funcionamento(func, inicio, fim)
    if not operacao:
        return None
    cobertos = set()
    for r in db.todos('SELECT janela_inicio, janela_fim FROM ocupacao_observada WHERE sensor_id = ? AND janela_fim > ? AND janela_inicio < ?',
                      (sens['id'], inicio.isoformat(timespec='seconds'), fim.isoformat(timespec='seconds'))):
        a = int(para_datetime(r['janela_inicio']).timestamp() // 60)
        b = int(para_datetime(r['janela_fim']).timestamp() // 60)
        cobertos.update(range(a, b))
    return {'valor': len(operacao & cobertos) / len(operacao), 'com_leitura': len(operacao & cobertos), 'funcionamento': len(operacao)}


def em_funcionamento(sens, quando=None):
    quando = quando or config.agora()
    h = quando.strftime('%H:%M')
    return any(d == quando.weekday() and i <= h < f for d, i, f in ler_funcionamento(sens['funcionamento']))


def verificar_sensores(cfg):
    """Alerta (uma vez por parada) quando um contador fica sem enviar durante o funcionamento (risco R8)."""
    import contas
    import emails
    if not piloto_ativo():
        return 0
    limite = timedelta(minutes=int(cfg.get('SENSOR_OFFLINE_MIN', 30)))
    agora = config.agora()
    alertas = 0
    for sens in sensores(incluir_inativos=False):
        if not em_funcionamento(sens, agora):
            continue
        referencia = sens['ultimo_envio_em'] or db.ler_config('piloto_ativado_em', '') or sens['criado_em']
        if agora - para_datetime(referencia) < limite or sens['alerta_offline_em']:
            continue
        destinos = set(contas.emails_com_permissao('piloto'))
        if cfg.get('EMAIL_EQUIPE'):
            destinos.add(cfg['EMAIL_EQUIPE'])
        for para in sorted(destinos):
            emails.enfileirar(para, 'Mapa do Campus: contador "%s" sem leitura' % sens['nome'],
                              'O contador "%s" (%s) não envia leitura desde %s, durante o horário de funcionamento.\n'
                              'Confira energia, rede e o token do aparelho. Enquanto isso, a página pública mostra "sem leitura recente".'
                              % (sens['nome'], METODOS.get(sens['metodo'], sens['metodo']), (sens['ultimo_envio_em'] or 'a ativação')[:16]),
                              referencia='sensor:%d' % sens['id'])
        db.executar('UPDATE sensor SET alerta_offline_em = ? WHERE id = ?', (db.agora_iso(), sens['id']))
        alertas += 1
    return alertas


def planejado_x_real(sala_chave, base, dias=28, agora=None):
    """Compara, turno a turno nos últimos dias, a ocupação planejada com a observada (pergunta central da UNSW)."""
    agora = agora or config.agora()
    periodo = periodo_atual(base)
    if not periodo:
        return None
    res = {}
    for r in reservas(periodo):
        if r['sala_chave'] == sala_chave:
            res.setdefault(r['dia_semana'], []).append((minutos(r['inicio']), minutos(r['fim'])))
    horas = {r['hora']: dict(r) for r in db.todos('SELECT * FROM ocupacao_hora WHERE sala_chave = ? AND hora >= ?',
                                                   (sala_chave, (agora - timedelta(days=dias)).strftime('%Y-%m-%dT%H')))}
    if not horas:
        return {'linhas': [], 'resumo': None}
    linhas = []
    resumo = {'planejado_usado': 0, 'planejado_vazio': 0, 'livre_usado': 0, 'livre_vazio': 0, 'sem_dado': 0}
    dia = (agora - timedelta(days=dias)).date()
    while dia < agora.date():
        for (rot, turno, dias_col, ini, fim) in COLUNAS:
            if dia.weekday() not in dias_col:
                continue
            planejado = _ocupa(res.get(dia.weekday(), []), ini, fim) > 0
            hs = [horas.get('%sT%02d' % (dia.isoformat(), h)) for h in range(int(ini[:2]), int(fim[:2]) + (1 if fim[3:] != '00' else 0))]
            hs = [h for h in hs if h]
            if not hs:
                resumo['sem_dado'] += 1
                continue
            usado = sum(h['minutos_com_dado'] for h in hs if h['faixa'] != 'vazio') / max(1, sum(h['minutos_com_dado'] for h in hs))
            chave = ('planejado_' if planejado else 'livre_') + ('usado' if usado >= 0.25 else 'vazio')
            resumo[chave] += 1
            linhas.append({'dia': dia, 'turno': turno if rot.startswith('Seg') else 'Sábado ' + turno, 'planejado': planejado, 'usado': usado})
        dia += timedelta(days=1)
    return {'linhas': linhas[-40:], 'resumo': resumo}


def serie_horaria_csv(sala_chave=None):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['sala', 'hora', 'leituras', 'media', 'maximo', 'minutos_com_dado', 'faixa'])
    sql = 'SELECT * FROM ocupacao_hora' + (' WHERE sala_chave = ?' if sala_chave else '') + ' ORDER BY sala_chave, hora'
    for r in db.todos(sql, (sala_chave,) if sala_chave else ()):
        w.writerow([r['sala_chave'], r['hora'], r['leituras'], '%.1f' % r['media'], r['maximo'], r['minutos_com_dado'], r['faixa']])
    return '\ufeff' + buf.getvalue()


def json_resposta(ok, **extra):
    return json.dumps(dict({'ok': ok}, **extra), ensure_ascii=False)
