"""Registro de auditoria: quem fez o quê e quando. IP sempre truncado (último octeto zerado)."""
import ipaddress

from flask import g, has_request_context, request

import db

CATEGORIAS = {
    'conta': 'Contas e acesso', 'cadastro': 'Cadastro de espaços', 'levantamento': 'Levantamento em campo',
    'qr': 'QR codes', 'aviso': 'Avisos de erro', 'ocupacao': 'Ocupação planejada', 'piloto': 'Piloto em tempo real',
    'registro': 'Registros e aprovações', 'dados': 'Dados públicos', 'config': 'Configurações',
    'exportacao': 'Exportações', 'operacao': 'Operação',
}


def ip_truncado(ip):
    """203.0.113.57 -> 203.0.113.0; IPv6 fica só com o prefixo /48."""
    try:
        end = ipaddress.ip_address((ip or '').strip())
    except ValueError:
        return ''
    if end.version == 4:
        return str(ipaddress.ip_network('%s/24' % end, strict=False).network_address)
    return str(ipaddress.ip_network('%s/48' % end, strict=False).network_address)


def quem():
    """(id, rótulo) de quem está agindo neste pedido."""
    if has_request_context():
        u = getattr(g, 'usuario', None)
        if u:
            return u['id'], u['email']
        if getattr(g, 'modo_local', False):
            return None, 'modo local sem contas'
        return None, 'visitante'
    return None, 'sistema'


def registrar(acao, detalhe='', categoria='cadastro', usuario=None):
    uid, rotulo = quem()
    if usuario is not None:
        uid, rotulo = usuario
    # IP truncado só para ações da equipe e para o login (segurança). Visitantes que avisam um erro: sem IP nenhum.
    guardar_ip = has_request_context() and (rotulo != 'visitante' or categoria == 'conta')
    ip = ip_truncado(request.remote_addr) if guardar_ip else ''
    db.executar('INSERT INTO auditoria (quando, usuario_id, usuario, categoria, acao, detalhe, ip) VALUES (?, ?, ?, ?, ?, ?, ?)',
                (db.agora_iso(), uid, rotulo[:200], categoria if categoria in CATEGORIAS else 'cadastro', acao[:120],
                 (detalhe or '')[:500], ip))


def consultar(categoria='', usuario='', texto='', de='', ate='', limite=200):
    sql, params = ['SELECT * FROM auditoria WHERE 1 = 1'], []
    if categoria:
        sql.append('AND categoria = ?')
        params.append(categoria)
    if usuario:
        sql.append('AND usuario = ?')
        params.append(usuario)
    if texto:
        sql.append('AND (acao LIKE ? OR detalhe LIKE ?)')
        params += ['%' + texto + '%'] * 2
    if de:
        sql.append('AND quando >= ?')
        params.append(de)
    if ate:
        sql.append('AND quando < ?')
        params.append(ate + 'T99')        # inclui o dia inteiro (ISO ordena como texto)
    sql.append('ORDER BY id DESC LIMIT ?')
    params.append(int(limite))
    return db.todos(' '.join(sql), params)


def usuarios_no_registro():
    return [r['usuario'] for r in db.todos('SELECT DISTINCT usuario FROM auditoria ORDER BY usuario')]


def mudancas_recentes(limite=12):
    """Registro de mudanças do painel: só o que muda os dados do mapa (sem logins nem exportações)."""
    return db.todos("SELECT * FROM auditoria WHERE categoria IN ('cadastro', 'levantamento', 'qr', 'aviso', 'ocupacao', 'dados', 'registro', 'piloto') "
                    'ORDER BY id DESC LIMIT ?', (limite,))
