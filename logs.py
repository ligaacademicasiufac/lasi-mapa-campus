"""Logs: saída padrão e arquivo com rotação (LOG_DIR/app.log, 5 MB x 5), uma linha de acesso por pedido.

A linha de acesso tem método, caminho sem a query string, status, tempo em ms e o id do pedido.
Nunca entram corpo de formulário, tokens ou senhas.
"""
import logging
import re
import secrets
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import g, has_request_context, request

NOME = 'mapa'
FORMATO = '%(asctime)s %(levelname)s %(name)s [%(pedido)s] %(message)s'
# caminhos que levam um token: o log guarda só o começo
RE_TOKEN = re.compile(r'^(/redefinir-senha/|/lembretes/sair/)[^/]+')


def caminho_seguro(caminho):
    return RE_TOKEN.sub(r'\1***', caminho or '')[:200]


class FiltroPedido(logging.Filter):
    def filter(self, registro):
        registro.pedido = getattr(g, 'pedido_id', '-') if has_request_context() else '-'
        return True


def configurar(app):
    nivel = getattr(logging, app.config.get('LOG_NIVEL', 'INFO'), logging.INFO)
    raiz = logging.getLogger(NOME)
    raiz.setLevel(nivel)
    raiz.propagate = False
    if not getattr(raiz, '_mapa_configurado', False) or app.config.get('TESTING'):
        for h in list(raiz.handlers):
            raiz.removeHandler(h)
            h.close()
        formato = logging.Formatter(FORMATO)
        filtro = FiltroPedido()
        saida = logging.StreamHandler(sys.stdout)
        saida.setFormatter(formato)
        saida.addFilter(filtro)
        raiz.addHandler(saida)
        pasta = Path(app.config.get('LOG_DIR') or Path(app.config['DATA_DIR']) / 'logs')
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            arquivo = RotatingFileHandler(pasta / 'app.log', maxBytes=5 * 1024 * 1024, backupCount=5, encoding='utf-8', delay=True)
            arquivo.setFormatter(formato)
            arquivo.addFilter(filtro)
            raiz.addHandler(arquivo)
        except OSError as erro:
            raiz.warning('não deu para abrir o log em arquivo (%s); só a saída padrão', erro.__class__.__name__)
        raiz._mapa_configurado = True
    # os erros do Flask (com traceback) vão para os mesmos destinos, sem token no caminho
    app.logger.handlers = raiz.handlers
    app.logger.setLevel(nivel)
    app.logger.propagate = False

    def log_exception(exc_info):
        app.logger.error('exceção no pedido %s (%s %s)', getattr(g, 'pedido_id', '-'), request.method, caminho_seguro(request.path),
                         exc_info=exc_info)
    app.log_exception = log_exception

    acesso = logging.getLogger(NOME + '.acesso')

    @app.before_request
    def _inicio():
        g.pedido_id = secrets.token_hex(6)
        g.t0 = time.perf_counter()

    @app.after_request
    def _fim(resposta):
        ms = (time.perf_counter() - getattr(g, 't0', time.perf_counter())) * 1000
        resposta.headers['X-Request-Id'] = getattr(g, 'pedido_id', '')
        if not request.path.startswith('/static/'):
            acesso.info('%s %s %d %.0fms', request.method, caminho_seguro(request.path), resposta.status_code, ms)
        return resposta

    return raiz


def logger(nome=''):
    return logging.getLogger(NOME + ('.' + nome if nome else ''))
