"""Banco SQLite do uso real (cadastro, vínculos, QR codes, avisos, contas, ocupação). SQL sempre com parâmetros (?)."""
import sqlite3
from pathlib import Path

from flask import current_app, g

import config
import migracoes


def conectar(caminho):
    con = sqlite3.connect(str(caminho), timeout=15)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys = ON')
    con.execute('PRAGMA busy_timeout = 15000')
    return con


def iniciar(caminho):
    """Cria o banco se não existir e aplica as migrações pendentes (inclusive num banco da fase 1)."""
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    return migracoes.aplicar(caminho)


def obter():
    if 'db' not in g:
        g.db = conectar(current_app.config['DB_PATH'])
    return g.db


def fechar(_erro=None):
    con = g.pop('db', None)
    if con is not None:
        con.close()


def todos(sql, params=()):
    return obter().execute(sql, params).fetchall()


def um(sql, params=()):
    return obter().execute(sql, params).fetchone()


def executar(sql, params=()):
    con = obter()
    cur = con.execute(sql, params)
    con.commit()
    return cur


def agora_iso():
    return config.agora().isoformat(timespec='seconds')


def registrar(acao, detalhe='', categoria='cadastro'):
    """Registro de mudanças da fase 1: agora vai para a auditoria, com a conta de quem fez."""
    import auditoria
    auditoria.registrar(acao, detalhe, categoria=categoria)


def ler_config(chave, padrao=''):
    linha = um('SELECT valor FROM config WHERE chave = ?', (chave,))
    return linha['valor'] if linha else padrao


def gravar_config(chave, valor):
    executar('INSERT INTO config (chave, valor) VALUES (?, ?) ON CONFLICT (chave) DO UPDATE SET valor = excluded.valor',
             (chave, valor))
