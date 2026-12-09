"""Contagem de acessos sem cookies e sem IP (indicador K5 do doc 09; doc 10 pede analytics sem rastreamento).

Para cada dia e página pública guardamos dois números:
- visualizações: páginas HTML abertas com sucesso;
- entradas: as visualizações que chegaram de fora do site (sem Referer deste endereço). Uma visita começa por uma
  entrada, então a soma das entradas no mês é a estimativa de sessões do K5.
Nada identifica a pessoa: não há cookie de contagem, IP, aparelho nem horário exato. Robôs que se declaram e
pré-carregamentos do navegador não contam. As somas ficam na memória e vão para o banco a cada 30 segundos.
"""
import atexit
import re
import threading
import time
from urllib.parse import urlsplit

from flask import current_app, request

import config
import db

PAGINAS = {'publico.mapa', 'publico.buscar', 'publico.lugares', 'publico.local', 'publico.sala', 'publico.rota',
           'publico.dados', 'publico.sobre', 'publico.dicionario', 'ocupacao.agora', 'ocupacao.piloto_publico'}
RE_ROBO = re.compile(r'bot|crawl|spider|slurp|preview|monitor|uptime|curl|wget|python-requests|headless|lighthouse', re.I)


class Contador:
    def __init__(self, intervalo=30):
        self.intervalo = intervalo
        self._somas = {}
        self._trava = threading.Lock()
        self._ultimo = time.monotonic()
        self._caminho = None
        atexit.register(self.descarregar)

    def contar(self, caminho_db, dia, pagina, entrada):
        with self._trava:
            self._caminho = caminho_db
            v = self._somas.setdefault((dia, pagina), [0, 0])
            v[0] += 1
            v[1] += 1 if entrada else 0
            vencido = time.monotonic() - self._ultimo >= self.intervalo
        if vencido:
            self.descarregar()

    def descarregar(self):
        with self._trava:
            somas, self._somas = self._somas, {}
            self._ultimo = time.monotonic()
            caminho = self._caminho
        if not somas or not caminho:
            return
        import sqlite3
        try:
            con = sqlite3.connect(str(caminho), timeout=15)
            try:
                con.executemany('INSERT INTO acesso_diario (dia, pagina, visualizacoes, entradas) VALUES (?, ?, ?, ?) '
                                'ON CONFLICT (dia, pagina) DO UPDATE SET visualizacoes = visualizacoes + excluded.visualizacoes, '
                                'entradas = entradas + excluded.entradas',
                                [(d, p, v[0], v[1]) for (d, p), v in somas.items()])
                con.commit()
            finally:
                con.close()
        except sqlite3.Error:
            with self._trava:                      # banco ocupado: tenta de novo no próximo pedido
                for k, v in somas.items():
                    atual = self._somas.setdefault(k, [0, 0])
                    atual[0] += v[0]
                    atual[1] += v[1]


def deve_contar(resposta):
    if request.method != 'GET' or resposta.status_code != 200 or request.endpoint not in PAGINAS:
        return False
    if resposta.mimetype != 'text/html':
        return False
    if RE_ROBO.search(request.headers.get('User-Agent', '')):
        return False
    if (request.headers.get('Sec-Purpose', '') + request.headers.get('Purpose', '')).lower().find('prefetch') >= 0:
        return False
    return True


def depois_do_pedido(resposta):
    try:
        if deve_contar(resposta):
            ref = request.headers.get('Referer', '')
            entrada = not ref or urlsplit(ref).netloc != request.host
            pagina = request.path[:160]
            current_app.extensions['uso'].contar(current_app.config['DB_PATH'], config.hoje().isoformat(), pagina, entrada)
    except Exception:  # noqa: BLE001 - a contagem nunca derruba a página
        pass
    return resposta


# ------------------------------------------------------------------ leitura para o painel
def resumo_mes(mes):
    """{'visualizacoes', 'entradas', 'dias'} do mês 'AAAA-MM'."""
    r = db.um('SELECT COALESCE(SUM(visualizacoes), 0) AS v, COALESCE(SUM(entradas), 0) AS e, COUNT(DISTINCT dia) AS d '
              'FROM acesso_diario WHERE dia LIKE ?', (mes + '%',))
    return {'visualizacoes': r['v'], 'entradas': r['e'], 'dias': r['d']}


def por_mes(limite=12):
    return db.todos('SELECT substr(dia, 1, 7) AS mes, SUM(visualizacoes) AS visualizacoes, SUM(entradas) AS entradas '
                    'FROM acesso_diario GROUP BY mes ORDER BY mes DESC LIMIT ?', (limite,))


def paginas_mais_vistas(mes, limite=10):
    return db.todos('SELECT pagina, SUM(visualizacoes) AS visualizacoes, SUM(entradas) AS entradas FROM acesso_diario '
                    'WHERE dia LIKE ? GROUP BY pagina ORDER BY visualizacoes DESC LIMIT ?', (mes + '%', limite))
