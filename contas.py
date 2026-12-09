"""Contas individuais da equipe, papéis e permissões, bloqueio por tentativas e links de senha.

Papéis (doc 04, seção 3, matriz RACI):
- admin: contas, configurações, operação (líder do projeto ou gestor(a) ágil);
- equipe: cadastro, levantamento em campo, QR codes, avisos, ocupação planejada e registros (F1, F2 e F4);
- ocupacao: o que a equipe faz mais o piloto em tempo real, sensores e RIPD (F3);
- leitura: vê painéis e indicadores sem mudar nada (PREFCAM, PROGRAD, coordenação docente, diretoria).

Ponto de adaptação para o login institucional (doc 10, seção 8): `autenticar()` é o único lugar que confere senha.
Quando o NTI oferecer um provedor (LDAP ou SSO), ele entra ali e devolve a mesma linha de `usuarios`.
"""
import hashlib
import secrets
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

import auditoria
import config
import db

PAPEIS = {
    'admin': 'Administração (contas e configurações)',
    'equipe': 'Equipe (cadastro, campo, QR codes, avisos)',
    'ocupacao': 'Ocupação e IoT (piloto em tempo real)',
    'leitura': 'Só leitura (PREFCAM, PROGRAD, coordenação)',
}
PERMISSOES = {
    'admin': {'ver', 'editar', 'piloto', 'admin'},
    'ocupacao': {'ver', 'editar', 'piloto'},
    'equipe': {'ver', 'editar'},
    'leitura': {'ver'},
}
# pacote C (Acervo): papel de quem cuida do patrimônio (inventário por sala, uso interno; vê a área da equipe só para
# leitura). A administração também cuida do patrimônio e é a coordenação que publica histórias ("publicar").
PAPEIS['patrimonio'] = 'Patrimônio (inventário dos bens por sala)'
PERMISSOES['patrimonio'] = {'ver', 'patrimonio'}
PERMISSOES['admin'] |= {'patrimonio', 'publicar'}
SENHA_MINIMA = 10
MAX_FALHAS = 5
JANELA_BLOQUEIO_MIN = 15
SESSAO_HORAS = 8
LINK_HORAS = 24
RE_EMAIL = r'^[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}$'


class ErroConta(ValueError):
    """Erro de validação com mensagem em português."""


def _agora():
    return config.agora()


def pode(usuario_papel, permissao):
    return permissao in PERMISSOES.get(usuario_papel or '', set())


def validar_senha(senha, repetida=None):
    senha = senha or ''
    if len(senha) < SENHA_MINIMA:
        raise ErroConta('A senha precisa ter pelo menos %d caracteres.' % SENHA_MINIMA)
    if repetida is not None and senha != repetida:
        raise ErroConta('As duas senhas não são iguais.')
    if senha.strip() != senha or not senha.strip():
        raise ErroConta('A senha não pode começar ou terminar com espaço.')
    return senha


def normalizar_email(email):
    import re
    email = (email or '').strip().lower()
    if not re.match(RE_EMAIL, email) or len(email) > 120:
        raise ErroConta('Confira o e-mail.')
    return email


# ------------------------------------------------------------------ consulta
def existe_conta():
    return db.um('SELECT 1 FROM usuarios LIMIT 1') is not None


def por_email(email):
    return db.um('SELECT * FROM usuarios WHERE email = ?', ((email or '').strip().lower(),))


def por_id(uid):
    return db.um('SELECT * FROM usuarios WHERE id = ?', (uid,))


def listar():
    return db.todos('SELECT * FROM usuarios ORDER BY ativo DESC, papel, nome')


def emails_com_permissao(permissao):
    papeis = [p for p, perms in PERMISSOES.items() if permissao in perms]
    marcas = ','.join('?' for _ in papeis)
    return [r['email'] for r in db.todos('SELECT email FROM usuarios WHERE ativo = 1 AND papel IN (%s) ORDER BY email' % marcas, papeis)]


def admins_ativos():
    return db.um("SELECT COUNT(*) AS n FROM usuarios WHERE ativo = 1 AND papel = 'admin'")['n']


# ------------------------------------------------------------------ criação e mudanças
def criar(nome, email, papel, senha=None):
    """Cria a conta. Sem senha, a pessoa define a sua pelo link de convite (nunca há senha padrão)."""
    nome = ' '.join((nome or '').split())[:120]
    if not nome:
        raise ErroConta('Informe o nome.')
    email = normalizar_email(email)
    if papel not in PAPEIS:
        raise ErroConta('Papel desconhecido.')
    if por_email(email):
        raise ErroConta('Já existe uma conta com esse e-mail.')
    hash_ = None
    agora = _agora().isoformat(timespec='seconds')
    if senha is not None:
        hash_ = generate_password_hash(validar_senha(senha))
    cur = db.executar('INSERT INTO usuarios (nome, email, papel, senha_hash, ativo, criado_em, senha_definida_em) VALUES (?, ?, ?, ?, 1, ?, ?)',
                      (nome, email, papel, hash_, agora, agora if hash_ else None))
    return cur.lastrowid


def mudar_papel(uid, papel):
    if papel not in PAPEIS:
        raise ErroConta('Papel desconhecido.')
    u = por_id(uid)
    if not u:
        raise ErroConta('Conta não encontrada.')
    if u['papel'] == 'admin' and papel != 'admin' and u['ativo'] and admins_ativos() <= 1:
        raise ErroConta('Esta é a única conta de administração ativa. Crie outra antes de mudar o papel desta.')
    db.executar('UPDATE usuarios SET papel = ?, sessao_versao = sessao_versao + 1 WHERE id = ?', (papel, uid))


def mudar_ativo(uid, ativo):
    u = por_id(uid)
    if not u:
        raise ErroConta('Conta não encontrada.')
    if not ativo and u['papel'] == 'admin' and u['ativo'] and admins_ativos() <= 1:
        raise ErroConta('Esta é a única conta de administração ativa. Crie outra antes de desativar esta.')
    db.executar('UPDATE usuarios SET ativo = ?, sessao_versao = sessao_versao + 1 WHERE id = ?', (1 if ativo else 0, uid))


def definir_senha(uid, senha):
    db.executar('UPDATE usuarios SET senha_hash = ?, senha_definida_em = ?, sessao_versao = sessao_versao + 1 WHERE id = ?',
                (generate_password_hash(validar_senha(senha)), _agora().isoformat(timespec='seconds'), uid))


# ------------------------------------------------------------------ login e bloqueio
def _limite_bloqueio():
    return (_agora() - timedelta(minutes=JANELA_BLOQUEIO_MIN)).isoformat(timespec='seconds')


def bloqueado(email, ip):
    """True quando houve 5 falhas nos últimos 15 minutos para o e-mail ou para o IP."""
    desde = _limite_bloqueio()
    email = (email or '').strip().lower()
    n_email = db.um('SELECT COUNT(*) AS n FROM login_falhas WHERE email = ? AND quando >= ?', (email, desde))['n'] if email else 0
    n_ip = db.um('SELECT COUNT(*) AS n FROM login_falhas WHERE ip = ? AND quando >= ?', (ip, desde))['n'] if ip else 0
    return n_email >= MAX_FALHAS or n_ip >= MAX_FALHAS


def registrar_falha(email, ip):
    db.executar('INSERT INTO login_falhas (quando, email, ip) VALUES (?, ?, ?)',
                (_agora().isoformat(timespec='seconds'), (email or '').strip().lower()[:120], ip or ''))


def autenticar(email, senha, ip):
    """Devolve (usuario, erro). Único ponto que confere credenciais (adaptador do login institucional)."""
    ip = auditoria.ip_truncado(ip)
    email_n = (email or '').strip().lower()
    if bloqueado(email_n, ip):
        auditoria.registrar('login bloqueado', email_n, categoria='conta')
        return None, 'Muitas tentativas erradas. Espere %d minutos e tente de novo.' % JANELA_BLOQUEIO_MIN
    u = por_email(email_n)
    ok = bool(u and u['ativo'] and u['senha_hash'] and check_password_hash(u['senha_hash'], senha or ''))
    if not ok:
        registrar_falha(email_n, ip)
        auditoria.registrar('falha de login', email_n, categoria='conta')
        if bloqueado(email_n, ip):
            return None, 'Muitas tentativas erradas. Espere %d minutos e tente de novo.' % JANELA_BLOQUEIO_MIN
        return None, 'E-mail ou senha incorretos.'
    db.executar('DELETE FROM login_falhas WHERE email = ?', (email_n,))
    db.executar('UPDATE usuarios SET ultimo_acesso_em = ? WHERE id = ?', (_agora().isoformat(timespec='seconds'), u['id']))
    return u, ''


def sessao_valida(u, sessao):
    """Confere a versão da sessão (troca de senha ou desativação derrubam) e o limite de 8 horas desde o login."""
    if not u or not u['ativo'] or sessao.get('ver') != u['sessao_versao']:
        return False
    try:
        inicio = datetime.fromisoformat(sessao.get('login_em', ''))
    except ValueError:
        return False
    return _agora() - inicio < timedelta(hours=SESSAO_HORAS)


# ------------------------------------------------------------------ links de uso único
def _hash_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def novo_link(uid, motivo='redefinir', horas=LINK_HORAS):
    """Gera um token de uso único (só o hash fica no banco). Devolve o token."""
    token = secrets.token_urlsafe(32)
    agora = _agora()
    db.executar('UPDATE redefinicoes SET usado_em = ? WHERE usuario_id = ? AND usado_em IS NULL', (agora.isoformat(timespec='seconds'), uid))
    db.executar('INSERT INTO redefinicoes (usuario_id, token_hash, motivo, criado_em, expira_em) VALUES (?, ?, ?, ?, ?)',
                (uid, _hash_token(token), motivo, agora.isoformat(timespec='seconds'),
                 (agora + timedelta(hours=horas)).isoformat(timespec='seconds')))
    return token


def link_valido(token):
    """Linha de redefinicoes + usuário, ou None se o link não existe, venceu ou já foi usado."""
    if not token or len(token) > 100:
        return None
    r = db.um('SELECT r.*, u.email, u.nome, u.ativo FROM redefinicoes r JOIN usuarios u ON u.id = r.usuario_id WHERE r.token_hash = ?',
              (_hash_token(token),))
    if not r or r['usado_em'] or not r['ativo']:
        return None
    if r['expira_em'] < _agora().isoformat(timespec='seconds'):
        return None
    return r


def usar_link(token, senha):
    r = link_valido(token)
    if not r:
        raise ErroConta('Este link não vale mais. Peça um novo à administração do projeto.')
    definir_senha(r['usuario_id'], senha)
    db.executar('UPDATE redefinicoes SET usado_em = ? WHERE id = ?', (_agora().isoformat(timespec='seconds'), r['id']))
    db.executar('DELETE FROM login_falhas WHERE email = ?', (r['email'],))
    return r


def url_link(base_url, token):
    return '%s/redefinir-senha/%s' % ((base_url or '').rstrip('/'), token)
