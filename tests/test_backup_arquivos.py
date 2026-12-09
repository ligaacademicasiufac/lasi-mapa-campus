"""Backup e restauração dos arquivos enviados (integração de 06/12/2026).

Os pacotes da expansão gravam arquivos fora do banco: fotos dos pontos (DATA_DIR/uploads/pontos, pacote A), imagens de
fundo das plantas (DATA_DIR/plantas_fundo, pacote B) e o acervo (DATA_DIR/acervo/historias, termos e patrimonio, pacote
C). `tarefas.py backup` copia esses arquivos de forma incremental para BACKUP_DIR/arquivos e grava a lista deles ao lado
da cópia do banco; `gerenciar.py restaurar` devolve banco e arquivos juntos e guarda antes o estado atual.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import operacao

MVP = Path(__file__).resolve().parent.parent
ARQUIVOS = {
    'uploads/pontos/aa11.jpg': b'\xff\xd8\xff foto do ponto',
    'plantas_fundo/bb22.png': b'\x89PNG\r\n\x1a\n fundo da planta',
    'acervo/historias/cc33.webm': b'\x1a\x45\xdf\xa3 gravacao' * 50,
    'acervo/termos/dd44.pdf': b'%PDF-1.4 termo assinado',
    'acervo/patrimonio/ee55.jpg': b'\xff\xd8\xff foto do bem',
}


def _gravar(dados, rel, conteudo):
    p = Path(dados) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(conteudo)
    return p


def _semear(app):
    dados = Path(app.config['DATA_DIR'])
    for rel, conteudo in ARQUIVOS.items():
        _gravar(dados, rel, conteudo)
    _gravar(dados, 'acervo/tmp/envio.parte', b'envio pela metade')          # fica fora do backup
    _gravar(dados, 'acervo/historias/ff66.webm.parte', b'escrita em andamento')
    return dados


def _lista(app, r):
    return json.loads((Path(app.config['BACKUP_DIR']) / r['arquivo'].replace('.db', '.arquivos.json')).read_text(encoding='utf-8'))


def test_backup_copia_os_arquivos_enviados_e_a_restauracao_devolve_banco_e_arquivos(app):
    dados = _semear(app)
    with app.app_context():
        import cadastro
        cadastro.gerar_qr('local', 'A06')
    r = operacao.fazer_backup(app.config)
    assert r['arquivos'] == 5 and r['arquivos_novos'] == 5 and r['arquivos_bytes'] == sum(len(v) for v in ARQUIVOS.values())
    lista = _lista(app, r)
    assert sorted(lista['arquivos']) == sorted(ARQUIVOS)                # nada de acervo/tmp nem de arquivo .parte
    copias = Path(app.config['BACKUP_DIR']) / 'arquivos'
    for info in lista['arquivos'].values():
        assert (copias / info['sha256'][:2] / info['sha256']).is_file()
    # depois do backup: um arquivo some, outro muda, um novo aparece e o banco perde o QR code
    (dados / 'acervo/historias/cc33.webm').unlink()
    (dados / 'uploads/pontos/aa11.jpg').write_bytes(b'outra foto')
    _gravar(dados, 'acervo/patrimonio/gg77.jpg', b'\xff\xd8\xff foto nova')
    with app.app_context():
        import db
        db.executar('DELETE FROM qr_code')
    res = operacao.restaurar(app.config, Path(app.config['BACKUP_DIR']) / r['arquivo'])
    assert res['arquivos'] == {'restaurados': 2, 'mantidos': 3, 'removidos': 1, 'reserva': res['arquivos']['reserva']}
    for rel, conteudo in ARQUIVOS.items():
        assert (dados / rel).read_bytes() == conteudo, rel
    assert not (dados / 'acervo/patrimonio/gg77.jpg').exists()
    assert (dados / 'acervo/tmp/envio.parte').is_file()                  # temporários ficam como estavam
    with app.app_context():
        import db
        assert db.um('SELECT COUNT(*) AS n FROM qr_code')['n'] == 1
    # o estado de antes da restauração ficou guardado: a foto nova e a foto trocada podem voltar
    reserva = json.loads((Path(app.config['BACKUP_DIR']) / res['arquivos']['reserva']).read_text(encoding='utf-8'))
    assert 'acervo/patrimonio/gg77.jpg' in reserva['arquivos'] and Path(res['reserva']).is_file()
    sha = reserva['arquivos']['uploads/pontos/aa11.jpg']['sha256']
    assert (copias / sha[:2] / sha).read_bytes() == b'outra foto'


def test_backup_dos_arquivos_e_incremental_e_as_copias_vencem_com_os_bancos(app):
    dados = _semear(app)
    pasta = Path(app.config['BACKUP_DIR'])
    primeiro = operacao.fazer_backup(app.config)
    segundo = operacao.fazer_backup(app.config)
    assert primeiro['arquivos_novos'] == 5 and segundo['arquivos'] == 5 and segundo['arquivos_novos'] == 0
    # um arquivo apagado (ex.: autorização revogada) continua só na cópia antiga; quando ela vence, a cópia some
    sha = _lista(app, primeiro)['arquivos']['acervo/historias/cc33.webm']['sha256']
    (dados / 'acervo/historias/cc33.webm').unlink()
    antigo = (pasta / primeiro['arquivo']).stat().st_mtime - 30 * 86400
    for nome in (primeiro['arquivo'], segundo['arquivo']):
        for arq in (pasta / nome, pasta / nome.replace('.db', '.arquivos.json')):
            os.utime(arq, (antigo, antigo))
    terceiro = operacao.fazer_backup(app.config)
    assert terceiro['apagados'] == 2 and terceiro['arquivos'] == 4 and terceiro['copias_apagadas'] == 1
    assert not (pasta / 'arquivos' / sha[:2] / sha).exists()
    assert sorted(a.name for a in pasta.glob('*.arquivos.json')) == [terceiro['arquivo'].replace('.db', '.arquivos.json')]


def test_restaurar_backup_so_do_banco_deixa_os_arquivos_como_estao(app):
    dados = _semear(app)
    pasta = Path(app.config['BACKUP_DIR'])
    pasta.mkdir(parents=True, exist_ok=True)
    antigo = pasta / 'mapa-20261201-020000.db'                           # backup de antes de 06/12/2026: sem a lista
    shutil.copy(app.config['DB_PATH'], antigo)
    res = operacao.restaurar(app.config, antigo)
    assert res['arquivos'] is None
    assert all((dados / rel).read_bytes() == conteudo for rel, conteudo in ARQUIVOS.items())


def test_restaurar_recusa_copia_incompleta_antes_de_mexer_no_banco(app):
    _semear(app)
    with app.app_context():
        import cadastro
        cadastro.gerar_qr('local', 'A06')
    r = operacao.fazer_backup(app.config)
    info = _lista(app, r)['arquivos']['acervo/termos/dd44.pdf']
    (Path(app.config['BACKUP_DIR']) / 'arquivos' / info['sha256'][:2] / info['sha256']).unlink()
    with app.app_context():
        import db
        db.executar('DELETE FROM qr_code')
    with pytest.raises(RuntimeError, match='faltam 1 arquivo'):
        operacao.restaurar(app.config, Path(app.config['BACKUP_DIR']) / r['arquivo'])
    with app.app_context():
        import db
        assert db.um('SELECT COUNT(*) AS n FROM qr_code')['n'] == 0      # o banco em uso não foi trocado


def test_restaurar_avisa_quando_uma_revogacao_volta_a_valer(app):
    agora = '2026-12-06T10:00:00-05:00'
    with app.app_context():
        import db
        hid = db.executar("INSERT INTO historia (alvo_tipo, alvo_chave, titulo, criado_em, atualizado_em) VALUES ('local', 'A07', 'Teste', ?, ?)",
                          (agora, agora)).lastrowid
        aid = db.executar("INSERT INTO historia_autorizacao (historia_id, pessoa_nome, usa_voz, situacao, criado_em) VALUES (?, 'Demonstração LASI', 1, "
                          "'assinada', ?)", (hid, agora)).lastrowid
    r = operacao.fazer_backup(app.config)
    with app.app_context():
        import db
        db.executar("UPDATE historia_autorizacao SET situacao = 'revogada', revogada_em = ? WHERE id = ?", (agora, aid))
    res = operacao.restaurar(app.config, Path(app.config['BACKUP_DIR']) / r['arquivo'])
    assert res['revogacoes_perdidas'] == [aid]


def test_verificar_mostra_os_arquivos_e_avisa_backup_so_do_banco(app):
    _semear(app)
    pasta = Path(app.config['BACKUP_DIR'])
    pasta.mkdir(parents=True, exist_ok=True)
    shutil.copy(app.config['DB_PATH'], pasta / 'mapa-20261206-010000.db')
    itens = {(n, i): m for n, i, m in operacao.verificar(app.config)}
    assert '5 arquivo(s) enviado(s)' in itens[('OK', 'Arquivos')]
    assert 'só o banco' in itens[('AVISO', 'Backup')]
    operacao.fazer_backup(app.config)
    assert ('AVISO', 'Backup') not in {(n, i) for n, i, _ in operacao.verificar(app.config)}


def test_tarefas_backup_e_gerenciar_restaurar_pela_linha_de_comando(tmp_path):
    dados = tmp_path / 'data'
    dados.mkdir()
    for nome in ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json'):
        shutil.copy(MVP / 'data' / nome, dados / nome)
    for rel, conteudo in ARQUIVOS.items():
        _gravar(dados, rel, conteudo)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_', 'DB_', 'DATA_'))
           and k not in ('AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'HOST', 'PORT')}
    env.update({'DATA_DIR': str(dados), 'AMBIENTE': 'desenvolvimento', 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off',
                'PYTHONIOENCODING': 'utf-8'})
    r = subprocess.run([sys.executable, '-B', 'tarefas.py', 'backup'], cwd=MVP, env=env, capture_output=True, text=True,
                       encoding='utf-8', timeout=120)
    assert r.returncode == 0 and '5 arquivo(s) enviado(s), 5 copiado(s) agora' in r.stdout, r.stdout + r.stderr
    copia = sorted((dados / 'backups').glob('mapa-*.db'))[-1]
    (dados / 'acervo/termos/dd44.pdf').unlink()
    r = subprocess.run([sys.executable, '-B', 'gerenciar.py', 'restaurar', str(copia)], cwd=MVP, env=env, capture_output=True,
                       text=True, encoding='utf-8', timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'Arquivos enviados: 1 restaurado(s), 4 já estavam iguais, 0 tirado(s) da pasta' in r.stdout, r.stdout
    assert (dados / 'acervo/termos/dd44.pdf').read_bytes() == ARQUIVOS['acervo/termos/dd44.pdf']
    con = sqlite3.connect(dados / 'mapa.db')
    assert con.execute("SELECT COUNT(*) FROM auditoria WHERE acao = 'backup restaurado'").fetchone()[0] == 1
    con.close()
