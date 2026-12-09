"""Indicadores K1 a K12 do doc 09, cada um com fórmula, meta, fonte e o registro que o alimenta."""
from datetime import timedelta

import cadastro
import config
import db
import ocupacao
import uso

FICHA = {
    'K1': ('Cobertura de prédios', 'prédios da lista oficial da PREFCAM com prédio no mapa / prédios da lista', '100% até jul/2027',
           'lista oficial de blocos importada em Dados (CSV da PREFCAM); sem a lista, aproximado pelo mapa oficial'),
    'K2': ('Salas cadastradas', 'salas de aula com cadastro completo / total de salas de aula', 'CCET 100% em mar/2027; campus 100% em dez/2027',
           'cadastro e levantamento em campo'),
    'K3': ('Qualidade do cadastro', 'registros com todos os campos obrigatórios / registros totais', '95% ou mais', 'validação automática do cadastro'),
    'K4': ('Atualidade', 'locais verificados nos últimos 6 meses / total de locais', '90% ou mais', 'campo "última verificação" de salas e prédios'),
    'K5': ('Acessos', 'sessões por mês (entradas no site, contadas sem cookies)', 'média de 2.000 em set–nov/2027', 'contagem própria sem cookies'),
    'K6': ('Uso dos QR codes', 'leituras no mês / QR codes instalados', '5 ou mais por QR por mês', 'endereço curto /q/ de cada QR'),
    'K7': ('Correções resolvidas', 'avisos resolvidos em até 15 dias / avisos que já contam', '80% ou mais', 'formulário "Informar erro"'),
    'K8': ('Acessibilidade do PWA', 'itens críticos WCAG 2.2 AA atendidos / itens críticos (auditoria do 3.2)', '100% dos itens críticos',
           'registro da auditoria do projeto 3.2'),
    'K9': ('Painel em uso', 'reuniões de gestão que usaram o painel no ano', '1 ou mais até nov/2027', 'registro das reuniões (atas)'),
    'K10': ('Piloto em tempo real', 'minutos com leitura / minutos de funcionamento (últimos 7 dias)', '95% ou mais', 'contador do piloto'),
    'K11': ('Privacidade', 'incidentes de dados pessoais no ano', '0', 'registro de incidentes'),
    'K12': ('Comunidade', 'participantes em mapathons no ano', '40 ou mais no ano', 'registro dos mapathons (só números)'),
}


def _razao(a, b):
    return (a / b) if b else None


def k1(base):
    oficiais = db.todos('SELECT * FROM bloco_oficial ORDER BY codigo')
    if not oficiais:
        return None
    blocos = cadastro.blocos_cadastrados()
    no_mapa = set(base.por_codigo) | {b['codigo'] for b in blocos.values() if b.get('codigo')}
    faltam = [r['codigo'] for r in oficiais if r['codigo'] not in no_mapa]
    return {'valor': _razao(len(oficiais) - len(faltam), len(oficiais)), 'num': len(oficiais) - len(faltam), 'den': len(oficiais), 'faltam': faltam}


def k4_locais(base, hoje):
    """Salas e prédios cadastrados pela equipe: verificados nos últimos 6 meses."""
    salas = cadastro.salas(base)
    limite = (hoje - timedelta(days=round(cadastro.MESES_K4 * 30.44))).isoformat()
    predios = [l for l in base.locais.values() if l.tipo in ('predio', 'area') and not l.sem_nome]
    blocos = cadastro.blocos_cadastrados()
    ok_salas = sum(1 for s in salas if cadastro.verificada_recentemente(s, hoje))
    ok_predios = sum(1 for l in predios if (blocos.get(l.chave) or {}).get('ultima_verificacao') and blocos[l.chave]['ultima_verificacao'] >= limite)
    den = len(salas) + len(predios)
    return {'valor': _razao(ok_salas + ok_predios, den), 'num': ok_salas + ok_predios, 'den': den, 'salas': ok_salas, 'predios': ok_predios,
            'n_salas': len(salas), 'n_predios': len(predios)}


def calcular(base, ind=None, hoje=None):
    """Dicionário K1..K12 com valor, numerador, denominador, meta e se já há dado."""
    hoje = hoje or config.hoje()
    ind = ind or cadastro.indicadores(base, hoje)
    ano = str(hoje.year)
    mes = hoje.strftime('%Y-%m')
    saida = {}
    k1_real = k1(base)
    if k1_real:
        saida['K1'] = dict(k1_real, aproximado=False)
    else:
        saida['K1'] = dict(ind['K1'], aproximado=True)
    saida['K2'] = ind['K2']
    saida['K3'] = ind['K3']
    saida['K4'] = k4_locais(base, hoje)
    acessos = uso.resumo_mes(mes)
    saida['K5'] = {'valor': acessos['entradas'], 'num': acessos['entradas'], 'den': None, 'visualizacoes': acessos['visualizacoes'],
                   'dias': acessos['dias'], 'mes': mes}
    saida['K6'] = ind['K6']
    saida['K7'] = ind['K7']
    aud = db.um('SELECT * FROM auditoria_acessibilidade ORDER BY data DESC, id DESC LIMIT 1')
    saida['K8'] = ({'valor': _razao(aud['itens_criticos_atendidos'], aud['itens_criticos']), 'num': aud['itens_criticos_atendidos'],
                    'den': aud['itens_criticos'], 'data': aud['data'], 'versao': aud['versao']} if aud else {'valor': None, 'num': 0, 'den': 0})
    reun = db.um('SELECT COUNT(*) AS n, SUM(usou_painel) AS u FROM reuniao_gestao WHERE data LIKE ?', (ano + '%',))
    saida['K9'] = {'valor': reun['u'] or 0, 'num': reun['u'] or 0, 'den': reun['n'] or 0, 'ano': ano}
    k10 = None
    sens = ocupacao.sensores(incluir_inativos=False)
    if sens:
        disp = [d for d in (ocupacao.disponibilidade(s) for s in sens) if d]
        if disp:
            k10 = {'valor': sum(d['com_leitura'] for d in disp) / sum(d['funcionamento'] for d in disp),
                   'num': sum(d['com_leitura'] for d in disp), 'den': sum(d['funcionamento'] for d in disp)}
    saida['K10'] = k10 or {'valor': None, 'num': 0, 'den': 0, 'estado': ocupacao.estado_piloto()['estado']}
    inc = db.um('SELECT COUNT(*) AS n FROM incidente WHERE data LIKE ?', (ano + '%',))['n']
    saida['K11'] = {'valor': inc, 'num': inc, 'den': None, 'ano': ano}
    mp = db.um('SELECT COUNT(*) AS n, COALESCE(SUM(participantes), 0) AS p FROM mapathon WHERE data LIKE ?', (ano + '%',))
    saida['K12'] = {'valor': mp['p'], 'num': mp['p'], 'den': mp['n'], 'ano': ano}
    for k, v in saida.items():
        v['ficha'] = FICHA[k]
        v['ok'] = atinge(k, v)
    return saida


def atinge(k, v):
    """True/False quando há dado para comparar com a meta; None quando ainda não há."""
    valor = v.get('valor')
    if valor is None:
        return None
    if k == 'K1':
        return valor >= 1.0
    if k == 'K2':
        return bool(v.get('ccet_den')) and v.get('ccet_num') == v.get('ccet_den')
    if k == 'K3':
        return valor >= 0.95
    if k == 'K4':
        return valor >= 0.90
    if k == 'K5':
        return valor >= 2000
    if k == 'K6':
        return valor >= 5 if v.get('ativos') else None
    if k == 'K7':
        return valor >= 0.8 if v.get('den') else None
    if k == 'K8':
        return valor >= 1.0
    if k == 'K9':
        return valor >= 1
    if k == 'K10':
        return valor >= 0.95
    if k == 'K11':
        return valor == 0
    if k == 'K12':
        return valor >= 40
    return None


def guardar_mes(base, hoje=None):
    """Guarda (ou atualiza) os valores do mês corrente em indicador_mensal."""
    hoje = hoje or config.hoje()
    mes = hoje.strftime('%Y-%m')
    valores = calcular(base, hoje=hoje)
    con = db.obter()
    with con:
        for k, v in valores.items():
            con.execute('INSERT INTO indicador_mensal (mes, indicador, valor, numerador, denominador, calculado_em) VALUES (?, ?, ?, ?, ?, ?) '
                        'ON CONFLICT (mes, indicador) DO UPDATE SET valor = excluded.valor, numerador = excluded.numerador, '
                        'denominador = excluded.denominador, calculado_em = excluded.calculado_em',
                        (mes, k, v.get('valor'), v.get('num'), v.get('den'), db.agora_iso()))
    return len(valores)


def historico(meses=12):
    linhas = db.todos('SELECT * FROM indicador_mensal ORDER BY mes DESC, indicador')
    por_mes = {}
    for r in linhas:
        por_mes.setdefault(r['mes'], {})[r['indicador']] = dict(r)
    return sorted(por_mes.items(), reverse=True)[:meses]
