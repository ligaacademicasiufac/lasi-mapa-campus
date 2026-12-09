"""Migrações do banco: arquivos migracoes/NNNN_descricao.sql aplicados em ordem.

- A tabela schema_migrations(versao, aplicada_em) guarda o que já foi aplicado.
- Um banco criado pelo antigo schema.sql (tabelas da fase 1, sem schema_migrations) é reconhecido: a 0001 é marcada
  como aplicada e as seguintes rodam por cima, sem perder linhas.
- Cada migração roda numa transação (BEGIN IMMEDIATE): se uma instrução falha, nada daquela migração fica pela metade.
"""
import re
import sqlite3
from pathlib import Path

PASTA = Path(__file__).resolve().parent / 'migracoes'
RE_ARQUIVO = re.compile(r'^(\d{4})_[a-z0-9_]+\.sql$')
TABELAS_FASE1 = ('sala', 'bloco', 'qr_code', 'correcao')


def disponiveis(pasta=PASTA):
    """[(versao, caminho)] em ordem."""
    saida = []
    for arq in sorted(Path(pasta).glob('*.sql')):
        m = RE_ARQUIVO.match(arq.name)
        if m:
            saida.append((m.group(1), arq))
    return saida


def _instrucoes(sql):
    """Separa o script em instruções completas (sqlite3.complete_statement), sem perder ponto e vírgula em texto."""
    buf, saida = '', []
    for linha in sql.splitlines(keepends=True):
        if not buf and linha.strip().startswith('--'):
            continue
        buf += linha
        if sqlite3.complete_statement(buf):
            if buf.strip():
                saida.append(buf.strip())
            buf = ''
    if buf.strip() and not all(l.strip().startswith('--') or not l.strip() for l in buf.splitlines()):
        raise ValueError('instrução incompleta no fim do arquivo de migração')
    return saida


def _tabelas(con):
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def aplicadas(con):
    if 'schema_migrations' not in _tabelas(con):
        return set()
    return {r[0] for r in con.execute('SELECT versao FROM schema_migrations')}


def pendentes(caminho, pasta=PASTA):
    con = sqlite3.connect(str(caminho), timeout=30)
    try:
        feitas = aplicadas(con)
        legado = not feitas and all(t in _tabelas(con) for t in TABELAS_FASE1)
        return [v for v, _ in disponiveis(pasta) if v not in feitas and not (legado and v == '0001')]
    finally:
        con.close()


def aplicar(caminho, agora_iso=None, pasta=PASTA):
    """Aplica as migrações pendentes. Devolve a lista de versões aplicadas agora."""
    from config import agora
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    quando = agora_iso or agora().isoformat(timespec='seconds')
    con = sqlite3.connect(str(caminho), timeout=30, isolation_level=None)
    feitas_agora = []
    try:
        con.execute('PRAGMA foreign_keys = OFF')     # ALTER/DROP em migração; volta a ON nas conexões do app
        con.execute('BEGIN IMMEDIATE')
        try:
            tabelas = _tabelas(con)
            if 'schema_migrations' not in tabelas:
                con.execute('CREATE TABLE schema_migrations (versao TEXT PRIMARY KEY, aplicada_em TEXT NOT NULL)')
                if all(t in tabelas for t in TABELAS_FASE1):
                    # banco da fase 1 (schema.sql): as tabelas da 0001 já existem com dados
                    con.execute('INSERT INTO schema_migrations (versao, aplicada_em) VALUES (?, ?)', ('0001', quando))
            con.execute('COMMIT')
        except Exception:
            con.execute('ROLLBACK')
            raise
        for versao, arq in disponiveis(pasta):
            con.execute('BEGIN IMMEDIATE')
            try:
                if con.execute('SELECT 1 FROM schema_migrations WHERE versao = ?', (versao,)).fetchone():
                    con.execute('COMMIT')
                    continue
                for instrucao in _instrucoes(arq.read_text(encoding='utf-8')):
                    con.execute(instrucao)
                con.execute('INSERT INTO schema_migrations (versao, aplicada_em) VALUES (?, ?)', (versao, quando))
                con.execute('COMMIT')
                feitas_agora.append(versao)
            except Exception:
                con.execute('ROLLBACK')
                raise
    finally:
        con.close()
    return feitas_agora
