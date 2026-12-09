"""Segurança: token CSRF, contas e permissões na área da equipe, limites por IP e cabeçalhos HTTP."""
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, current_app, g, redirect, request, session, url_for

import contas

LOOPBACK = {'127.0.0.1', '::1'}
# páginas que usam a localização do celular (Permissions-Policy libera geolocation só nelas)
COM_LOCALIZACAO = {'publico.rota', 'levantamento.sala', 'levantamento.bloco'}


# ---------------------------------------------------------------- CSRF
def token_csrf():
    """Token guardado na sessão e colocado em todo formulário POST (campo csrf_token)."""
    if 'csrf' not in session:
        session['csrf'] = secrets.token_urlsafe(32)
    return session['csrf']


def conferir_csrf():
    """Roda antes de toda requisição POST. Aceita o campo do formulário ou o cabeçalho X-CSRF-Token.
    A ingestão do piloto (/api/ocupacao/...) usa token do aparelho no cabeçalho Authorization, sem cookie."""
    if request.method != 'POST' or (request.endpoint or '').startswith('ocupacao.api_'):
        return
    enviado = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token', '')
    esperado = session.get('csrf', '')
    if not esperado or not enviado or not hmac.compare_digest(str(enviado), str(esperado)):
        abort(400, description='csrf')


# ---------------------------------------------------------------- contas e área da equipe
def eh_loopback():
    """Acesso direto do próprio computador, sem proxy no meio."""
    if (request.headers.get('X-Forwarded-For') or request.headers.get('Forwarded')) and not current_app.config.get('TRUST_PROXY'):
        return False
    return request.remote_addr in LOOPBACK


def modo_local_permitido():
    """Desenvolvimento, no próprio computador e sem nenhuma conta criada: a área da equipe abre sem login."""
    return (not current_app.config.get('PRODUCAO')) and eh_loopback() and not contas.existe_conta()


def carregar_usuario():
    """before_request: põe em g.usuario a conta da sessão (ou None) e em g.modo_local o modo sem contas."""
    g.usuario = None
    g.modo_local = False
    uid = session.get('uid')
    if uid:
        u = contas.por_id(uid)
        if contas.sessao_valida(u, session):
            g.usuario = u
        else:
            for k in ('uid', 'ver', 'login_em'):
                session.pop(k, None)
    if g.usuario is None and request.blueprint in ('equipe', 'admin', 'levantamento', 'registros', 'ocupacao_equipe'):
        g.modo_local = modo_local_permitido()


def papel_atual():
    u = getattr(g, 'usuario', None)
    if u:
        return u['papel']
    return 'admin' if getattr(g, 'modo_local', False) else ''


def pode(permissao):
    return contas.pode(papel_atual(), permissao)


def equipe_liberada():
    return pode('ver')


def modo_acesso():
    return 'local' if getattr(g, 'modo_local', False) else 'contas'


def requer(permissao=None):
    """Decorador das rotas da equipe. Sem permissão: login (sem sessão) ou 403 (sem o papel certo).
    Sem argumento: GET pede 'ver' e POST pede 'editar'."""
    def decorador(f):
        @wraps(f)
        def interno(*args, **kwargs):
            precisa = permissao or ('editar' if request.method == 'POST' else 'ver')
            if pode(precisa):
                return f(*args, **kwargs)
            if not getattr(g, 'usuario', None):
                if request.method == 'GET':
                    return redirect(url_for('acesso.entrar', proximo=request.full_path if request.query_string else request.path))
                abort(403, description='login')
            abort(403, description='papel')
        return interno
    if callable(permissao):            # usado como @requer sem parênteses
        f, permissao = permissao, None
        return decorador(f)
    return decorador


so_equipe = requer()


# ---------------------------------------------------------------- limite de tentativas (memória do processo)
class Limite:
    """No máximo `vezes` eventos por `janela` segundos para cada chave (ex.: o IP)."""

    def __init__(self, vezes, janela):
        self.vezes, self.janela = vezes, janela
        self._eventos = defaultdict(deque)
        self._trava = threading.Lock()

    def _limpar(self, fila, agora):
        while fila and agora - fila[0] > self.janela:
            fila.popleft()

    def estourou(self, chave):
        with self._trava:
            fila = self._eventos[chave]
            self._limpar(fila, time.monotonic())
            return len(fila) >= self.vezes

    def contar(self, chave):
        with self._trava:
            fila = self._eventos[chave]
            agora = time.monotonic()
            self._limpar(fila, agora)
            fila.append(agora)
            if len(self._eventos) > 5000:          # memória limitada: descarta chaves velhas
                for k in [k for k, v in self._eventos.items() if not v][:2500]:
                    del self._eventos[k]

    def zerar(self):
        with self._trava:
            self._eventos.clear()


LIMITE_AVISOS = Limite(5, 3600)        # 5 avisos de erro por hora por IP
LIMITE_LOGIN = Limite(20, 900)         # 20 envios do formulário de login em 15 min por IP (além do bloqueio por falhas)
LIMITE_SENHA = Limite(5, 3600)         # 5 pedidos de link de senha por hora por IP
LIMITE_ROTAS = Limite(60, 60)          # 60 cálculos de rota por minuto por IP
LIMITE_INGESTAO = Limite(240, 3600)    # 240 envios por hora por aparelho do piloto
LIMITES = (LIMITE_AVISOS, LIMITE_LOGIN, LIMITE_SENHA, LIMITE_ROTAS, LIMITE_INGESTAO)


def ip_cliente():
    return request.remote_addr or '?'


def limitar(limite, chave=None):
    """Conta o evento e devolve 429 se passou do limite."""
    chave = chave or ip_cliente()
    if limite.estourou(chave):
        abort(429)
    limite.contar(chave)


def destino_seguro(url, padrao):
    """Só aceita redirecionar para caminhos deste site (evita redirecionamento aberto)."""
    if not url:
        return padrao
    partes = urlsplit(url)
    if partes.scheme or partes.netloc or not url.startswith('/') or url.startswith('//') or '\\' in url:
        return padrao
    return url


# ---------------------------------------------------------------- cabeçalhos
def origem_tiles(tiles):
    if not tiles or not tiles.startswith(('http://', 'https://')):
        return ''
    p = urlsplit(tiles.replace('{s}', 'a'))
    return '%s://%s' % (p.scheme, p.netloc.replace('a.', '*.', 1) if '{s}' in tiles else p.netloc)


def cabecalhos(resposta):
    origem = origem_tiles(current_app.config.get('TILE_URL') or '')
    h = resposta.headers
    h.setdefault('X-Content-Type-Options', 'nosniff')
    h.setdefault('X-Frame-Options', 'DENY')
    h.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    h.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
    geo = '(self)' if request.endpoint in COM_LOCALIZACAO else '()'
    h.setdefault('Permissions-Policy', 'geolocation=%s, camera=(), microphone=(), payment=(), usb=()' % geo)
    h.setdefault(
        'Content-Security-Policy',
        "default-src 'self'; img-src 'self' data:%s; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "font-src 'self'; manifest-src 'self'; worker-src 'self'; form-action 'self'; frame-ancestors 'none'; "
        "base-uri 'self'; object-src 'none'" % ((' ' + origem) if origem else ''))
    if current_app.config.get('SESSION_COOKIE_SECURE'):
        h.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
    if request.path.startswith(('/equipe', '/entrar', '/redefinir-senha')):
        h.setdefault('Cache-Control', 'no-store')
    return resposta
