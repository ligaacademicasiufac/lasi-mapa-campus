"""Pacote C (Acervo): histórias dos lugares, autorizações, arquivos do acervo e a migração 0007."""
import io
import json
import re
import shutil
import sqlite3
import struct
from pathlib import Path

import pytest

import historias
import migracoes

CSRF = {'csrf_token': 'token-teste'}
LOCAL = {'REMOTE_ADDR': '127.0.0.1'}
FORA = {'REMOTE_ADDR': '192.0.2.10'}
PASTA = Path(__file__).resolve().parent.parent

# arquivos mínimos com a assinatura certa de cada formato
WEBM = b'\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\xf7\x81\x01\x42\xf2\x81\x04\x42\xf3\x81\x08\x42\x82\x84webm\x42\x87\x81\x04' + b'\x00' * 200
OGG = b'OggS\x00\x02' + b'\x00' * 200
MP3_ID3 = b'ID3\x04\x00\x00\x00\x00\x00\x00' + b'\x00' * 200
MP3_QUADRO = b'\xff\xfb\x90\x64' + b'\x00' * 200
M4A = b'\x00\x00\x00\x20ftypM4A \x00\x00\x02\x00M4A isommp42' + b'\x00' * 200
PDF = b'%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n'


def jpeg_com_gps(largura=640, altura=480):
    app0 = b'\xff\xe0' + struct.pack('>H', 16) + b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    exif = b'Exif\x00\x00' + b'GPSLatitude -9.95 GPSLongitude -67.86 Canon'
    app1 = b'\xff\xe1' + struct.pack('>H', len(exif) + 2) + exif
    com = b'\xff\xfe' + struct.pack('>H', 9) + b'Autor X'
    sof = b'\xff\xc0' + struct.pack('>HBHHB', 11, 8, altura, largura, 1) + b'\x01\x11\x00'
    sos = b'\xff\xda' + struct.pack('>H', 8) + b'\x01\x01\x00\x00\x3f\x00'
    return b'\xff\xd8' + app0 + app1 + com + sof + sos + b'\x12\x34\x56' * 50 + b'\xff\xd9'


def png_com_texto(largura=320, altura=200):
    def bloco(tipo, dados):
        return struct.pack('>I', len(dados)) + tipo + dados + b'\x00\x00\x00\x00'
    return (b'\x89PNG\r\n\x1a\n' + bloco(b'IHDR', struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, 0))
            + bloco(b'tEXt', b'Author\x00Fulano de Tal') + bloco(b'eXIf', b'MM\x00*GPS') + bloco(b'IDAT', b'\x78\x9c' + b'\x00' * 30)
            + bloco(b'IEND', b''))


def webp_com_exif():
    vp8x = b'VP8X' + struct.pack('<I', 10) + bytes([0x0C, 0, 0, 0]) + (99).to_bytes(3, 'little') + (49).to_bytes(3, 'little')
    exif = b'EXIF' + struct.pack('<I', 8) + b'GPS12345'
    vp8 = b'VP8 ' + struct.pack('<I', 10) + b'\x00' * 10
    corpo = b'WEBP' + vp8x + exif + vp8
    return b'RIFF' + struct.pack('<I', len(corpo)) + corpo


# ------------------------------------------------------------------ migração
def test_migracao_aplica_toda_versao_pendente_mesmo_abaixo_da_maior(tmp_path):
    """Conjunto, não "maior versão": uma migração com número menor que chega depois também é aplicada."""
    pasta = tmp_path / 'migracoes'
    pasta.mkdir()
    for arq in sorted((PASTA / 'migracoes').glob('*.sql')):
        if arq.name[:4] in ('0001', '0002', '0003', '0004', '0007'):
            shutil.copy(arq, pasta / arq.name)
    banco = tmp_path / 'm.db'
    assert migracoes.aplicar(banco, pasta=pasta) == ['0001', '0002', '0003', '0004', '0007']
    (pasta / '0005_chegou_depois.sql').write_text('CREATE TABLE chegou_depois (x INTEGER);\n', encoding='utf-8')
    assert migracoes.pendentes(banco, pasta=pasta) == ['0005']
    assert migracoes.aplicar(banco, pasta=pasta) == ['0005']
    con = sqlite3.connect(banco)
    assert con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'chegou_depois'").fetchone()[0] == 1
    assert migracoes.aplicar(banco, pasta=pasta) == []


def test_migracao_0007_preserva_contas_e_aceita_o_papel_patrimonio(tmp_path):
    pasta = tmp_path / 'migracoes'
    pasta.mkdir()
    for arq in sorted((PASTA / 'migracoes').glob('*.sql')):
        if arq.name[:4] != '0007':
            shutil.copy(arq, pasta / arq.name)
    banco = tmp_path / 'm.db'
    migracoes.aplicar(banco, pasta=pasta)
    con = sqlite3.connect(banco)
    con.execute("INSERT INTO usuarios (id, nome, email, papel, senha_hash, criado_em) VALUES (7, 'A', 'a@ufac.br', 'admin', 'h', '2026-12-01')")
    con.execute("INSERT INTO redefinicoes (usuario_id, token_hash, criado_em, expira_em) VALUES (7, 'x', '2026-12-01', '2026-12-02')")
    con.execute('DELETE FROM usuarios WHERE id = 7 AND 0')       # nada; só para o AUTOINCREMENT ter passado do 7
    con.commit()
    con.close()
    shutil.copy(PASTA / 'migracoes' / '0007_acervo.sql', pasta / '0007_acervo.sql')
    assert migracoes.aplicar(banco, pasta=pasta) == ['0007']
    con = sqlite3.connect(banco)
    con.execute('PRAGMA foreign_keys = ON')
    assert con.execute('SELECT email, papel, senha_hash FROM usuarios WHERE id = 7').fetchone() == ('a@ufac.br', 'admin', 'h')
    assert con.execute('SELECT COUNT(*) FROM redefinicoes WHERE usuario_id = 7').fetchone()[0] == 1
    assert con.execute('PRAGMA foreign_key_check').fetchall() == []
    con.execute("INSERT INTO usuarios (nome, email, papel, criado_em) VALUES ('P', 'p@ufac.br', 'patrimonio', '2026-12-06')")
    assert con.execute("SELECT id FROM usuarios WHERE email = 'p@ufac.br'").fetchone()[0] > 7
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO usuarios (nome, email, papel, criado_em) VALUES ('X', 'x@ufac.br', 'chefe', '2026-12-06')")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO usuarios (nome, email, papel, criado_em) VALUES ('Y', 'A@UFAC.BR', 'equipe', '2026-12-06')")   # e-mail único sem caixa


def test_todo_papel_do_app_cabe_no_banco(app):
    """Quem acrescentar um papel em contas.PAPEIS precisa acrescentar também no CHECK da tabela usuarios."""
    import contas
    with app.app_context():
        for i, papel in enumerate(contas.PAPEIS):
            contas.criar('Conta %d' % i, 'papel%d@ufac.br' % i, papel, senha='senha-bem-comprida-1')
    assert contas.pode('patrimonio', 'patrimonio') and contas.pode('admin', 'patrimonio') and contas.pode('admin', 'publicar')
    assert not contas.pode('equipe', 'patrimonio') and not contas.pode('equipe', 'publicar') and not contas.pode('patrimonio', 'editar')


def test_banco_da_fase_1_recebe_a_0007(tmp_path):
    banco = tmp_path / 'antigo.db'
    shutil.copy(PASTA / 'tests' / 'dados' / 'mapa_antes_fase2.db', banco)
    migracoes.aplicar(banco)
    con = sqlite3.connect(banco)
    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {'historia', 'historia_autorizacao', 'historia_midia', 'patrimonio_bem', 'patrimonio_conferencia', 'usuarios'} <= tabelas
    assert '0007' in migracoes.aplicadas(con)


# ------------------------------------------------------------------ arquivos: tipo pelo conteúdo e metadados
@pytest.mark.parametrize('dados, mime', [(WEBM, 'audio/webm'), (OGG, 'audio/ogg'), (MP3_ID3, 'audio/mpeg'), (MP3_QUADRO, 'audio/mpeg'),
                                         (M4A, 'audio/mp4')])
def test_audio_reconhecido_pelo_conteudo(dados, mime):
    assert historias.tipo_audio(dados)[0] == mime


@pytest.mark.parametrize('dados', [b'<html><script>alert(1)</script></html>' + b' ' * 100, b'\xff\xd8\xff\xe0' + b'\x00' * 100, PDF + b' ' * 50,
                                   b'MZ\x90\x00' + b'\x00' * 100, b''])
def test_audio_falso_e_recusado(dados):
    assert historias.tipo_audio(dados) is None


def test_fotos_sem_metadados():
    j = jpeg_com_gps()
    assert historias.tipo_imagem(j) == ('image/jpeg', 'jpg', 640, 480)
    limpo = historias.sem_metadados(j, 'image/jpeg')
    assert b'GPSLatitude' not in limpo and b'Exif' not in limpo and b'Autor X' not in limpo and b'JFIF' in limpo
    assert limpo.endswith(b'\xff\xd9') and historias.tipo_imagem(limpo)[2:] == (640, 480)
    p = png_com_texto()
    assert historias.tipo_imagem(p) == ('image/png', 'png', 320, 200)
    limpo = historias.sem_metadados(p, 'image/png')
    assert b'Fulano' not in limpo and b'GPS' not in limpo and b'IDAT' in limpo and limpo.endswith(b'IEND\x00\x00\x00\x00')
    w = webp_com_exif()
    assert historias.tipo_imagem(w) == ('image/webp', 'webp', 100, 50)
    limpo = historias.sem_metadados(w, 'image/webp')
    assert b'GPS12345' not in limpo and limpo[20] & 0x0C == 0
    assert struct.unpack('<I', limpo[4:8])[0] == len(limpo) - 8
    assert historias.tipo_termo(PDF) == ('application/pdf', 'pdf') and historias.tipo_termo(b'GIF89a' + b'\x00' * 20) is None


def test_frases_para_a_voz_sintetica():
    f = historias.frases('A Ufac nasceu em 1964. Em 1974 virou federal!\n\nNeste prédio fica a Reitoria.')
    assert f == [['A Ufac nasceu em 1964.', 'Em 1974 virou federal!'], ['Neste prédio fica a Reitoria.']]


# ------------------------------------------------------------------ fluxo da história
def _nova(cliente, lugar='local:A07', titulo='Como nasceu o bloco'):
    r = cliente.post('/equipe/historias/nova', data=dict(CSRF, lugar=lugar, titulo=titulo))
    assert r.status_code == 302, r.get_data(as_text=True)[:800]
    return int(r.headers['Location'].rsplit('/', 1)[1])


def _texto(cliente, hid, **extra):
    dados = dict(CSRF, lugar='local:A07', titulo='Como nasceu o bloco', resumo='O bloco foi erguido para os cursos de exatas.',
                 texto='O Bloco A07 recebe aulas de Matemática e de Sistemas de Informação. A distribuição do NURCA mostra as turmas.',
                 fontes='Distribuição dos cursos por bloco e sala, NURCA | https://www.ufac.br/site/academico/calendario-academico | 30/11/2026',
                 narracao='sintetica')
    dados.update(extra)
    return cliente.post('/equipe/historias/%d' % hid, data=dados, follow_redirects=True)


def test_historia_de_rascunho_ate_publicada(app, cliente):
    from conftest import criar_conta, entrar
    hid = _nova(cliente)
    html = cliente.get('/equipe/historias/%d' % hid).get_data(as_text=True)
    assert 'Escreva o resumo' in html and 'Cite pelo menos uma fonte' in html
    r = cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='enviar'), follow_redirects=True)
    assert 'Ainda falta' in r.get_data(as_text=True)
    assert 'Texto salvo.' in _texto(cliente, hid).get_data(as_text=True)
    r = cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='enviar'), follow_redirects=True)
    assert 'em revisão' in r.get_data(as_text=True)
    # rascunho e revisão não aparecem para o público (aparelho de fora, sem sessão)
    visitante = app.test_client()
    assert visitante.get('/historia/%d' % hid, environ_base=FORA).status_code == 404
    assert cliente.get('/api/historias.json').get_json()['historias'] == []
    # a equipe não publica: só a coordenação (admin)
    criar_conta(app, email='admin@ufac.br', papel='admin')
    criar_conta(app, email='equipe@ufac.br', papel='equipe')
    eq = entrar(app, email='equipe@ufac.br')
    assert eq.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='publicar')).status_code == 403
    adm = entrar(app, email='admin@ufac.br')
    r = adm.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='publicar'), follow_redirects=True)
    assert 'publicada' in r.get_data(as_text=True)
    pub = visitante.get('/historia/%d' % hid, environ_base=FORA)
    html = pub.get_data(as_text=True)
    assert pub.status_code == 200 and 'Como nasceu o bloco' in html and 'Voz sintética do navegador' in html
    assert 'data-tocador="voz"' in html and 'data-frase' in html and 'calendario-academico' in html
    assert "media-src 'self' blob:" in pub.headers['Content-Security-Policy'] and 'microphone=()' in pub.headers['Permissions-Policy']
    # a página do prédio mostra a faixa com o tocador
    predio = visitante.get('/local/A07', environ_base=FORA).get_data(as_text=True)
    assert 'historia-faixa' in predio and 'Ouvir' in predio
    assert any(h['id'] == hid for h in visitante.get('/api/historias.json').get_json()['historias'])
    assert 'Como nasceu o bloco' in visitante.get('/historias').get_data(as_text=True)
    assert 'Como nasceu o bloco' in visitante.get('/historias/local/A07').get_data(as_text=True)
    # publicada não se edita: retira do ar primeiro
    r = adm.post('/equipe/historias/%d' % hid, data=dict(CSRF, titulo='Outro título', lugar='local:A07'))
    assert r.status_code == 400 and 'retire do ar' in r.get_data(as_text=True)
    r = eq.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='retirar', nota='Erro de data no texto'), follow_redirects=True)
    assert 'retirada' in r.get_data(as_text=True).lower()
    assert visitante.get('/historia/%d' % hid, environ_base=FORA).status_code == 404
    with app.app_context():
        import db
        acoes = [r['acao'] for r in db.todos("SELECT acao FROM auditoria WHERE categoria = 'historia' ORDER BY id")]
    assert acoes[:1] == ['história criada'] and 'história: publicada' in acoes and 'história: retirada do ar' in acoes


def test_historia_de_sala_aparece_na_pagina_do_qr(cliente):
    hid = _nova(cliente, lugar='sala:jersey-nazareno-sala-2', titulo='A sala dos calouros')
    _texto(cliente, hid, lugar='sala:jersey-nazareno-sala-2', titulo='A sala dos calouros')
    cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='enviar'))
    cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='publicar'))   # modo local: papel admin
    cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['sala:jersey-nazareno-sala-2']))
    destino = cliente.get('/q/Q0001').headers['Location']
    html = cliente.get(destino).get_data(as_text=True)
    assert 'A história deste lugar' in html and 'A sala dos calouros' in html and 'js/historia.js' in html
    assert 'Ver em 3D' in html or 'vista.vista' not in cliente.application.view_functions


def _envio(cliente, hid, dados, partes=1024 * 1024, **extra):
    r = cliente.post('/equipe/historias/%d/envio' % hid, data=dict(CSRF, total=str(len(dados)), nome='g.webm', duracao='12.5', **extra))
    assert r.status_code == 200, r.get_data(as_text=True)
    token = r.get_json()['envio']
    for n, i in enumerate(range(0, len(dados), partes)):
        rp = cliente.post('/equipe/historias/%d/envio/%s/%d' % (hid, token, n), data=dados[i:i + partes],
                          headers={'X-CSRF-Token': 'token-teste', 'Content-Type': 'application/octet-stream'})
        assert rp.status_code == 200, rp.get_data(as_text=True)
    return cliente.post('/equipe/historias/%d/envio/%s/fim' % (hid, token), headers={'X-CSRF-Token': 'token-teste'}), token


def test_gravacao_em_partes_autorizacao_e_revogacao(app, cliente):
    hid = _nova(cliente)
    _texto(cliente, hid, narracao='gravacao')
    grande = WEBM + b'\x00' * (2 * 1024 * 1024 + 300000)          # 2,3 MB em 3 partes (passa dos limites de um pedido só)
    r, token = _envio(cliente, hid, grande)
    assert r.status_code == 200 and r.get_json()['ok']
    with app.app_context():
        m = dict(historias.db.um("SELECT * FROM historia_midia WHERE historia_id = ? AND tipo = 'audio'", (hid,)))
        arquivo = historias.caminho('historias', m['arquivo'])
    assert m['mime'] == 'audio/webm' and m['bytes'] == len(grande) and m['duracao_s'] == 12.5 and arquivo.is_file()
    assert 'static' not in str(arquivo) and arquivo.read_bytes() == grande
    # sem autorização assinada, não publica
    html = cliente.get('/equipe/historias/%d' % hid).get_data(as_text=True)
    assert 'autorização assinada de quem narra' in html and 'Escreva a transcrição' in html
    # termo gerado a partir do caso, impresso, assinado e guardado
    r = cliente.post('/equipe/historias/%d/autorizacoes/nova' % hid, data=dict(CSRF, pessoa_nome='Demonstração LASI', usa_voz='1', usa_texto='1',
                                                                              usa_nome='1', contato='demonstracao@example.org'))
    aid = int(r.headers['Location'].rsplit('/', 1)[1])
    termo = cliente.get('/equipe/historias/autorizacoes/%d/termo' % aid).get_data(as_text=True)
    assert 'Demonstração LASI' in termo and 'Como nasceu o bloco' in termo and 'art. 20' in termo and '9.610/1998' in termo
    assert 'arts. 8º, § 5º, e 18' in termo and 'LGPD' in termo
    r = cliente.post('/equipe/historias/autorizacoes/%d/assinar' % aid,
                     data=dict(CSRF, assinada_em='2026-12-05', referencia='Pasta LASI 2026', arquivo=(io.BytesIO(PDF), 'termo.pdf')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'Assinatura registrada' in r.get_data(as_text=True)
    t = cliente.get('/equipe/historias/autorizacoes/%d/arquivo' % aid)
    assert t.mimetype == 'application/pdf' and 'attachment' in t.headers['Content-Disposition'] and 'no-store' in t.headers['Cache-Control']
    cliente.post('/equipe/historias/%d/midia/%d/autorizacao' % (hid, m['id']), data=dict(CSRF, autorizacoes=[str(aid)]))
    _texto(cliente, hid, narracao='gravacao', transcricao='Eu cheguei aqui em 1998, quando o bloco ainda era novo e tinha poucas salas.')
    assert cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='enviar')).status_code == 302
    cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='publicar'))
    visitante = app.test_client()
    pagina = visitante.get('/historia/%d' % hid, environ_base=FORA).get_data(as_text=True)
    assert 'Contada por Demonstração LASI' in pagina and 'data-tocador="audio"' in pagina and 'Eu cheguei aqui em 1998' in pagina
    a = visitante.get('/historia/%d/midia/%d' % (hid, m['id']), environ_base=FORA)
    assert a.status_code == 200 and a.mimetype == 'audio/webm' and a.headers['X-Content-Type-Options'] == 'nosniff'
    assert a.headers['Cross-Origin-Resource-Policy'] == 'same-origin' and 'sandbox' in a.headers['Content-Security-Policy']
    parcial = visitante.get('/historia/%d/midia/%d' % (hid, m['id']), environ_base=FORA, headers={'Range': 'bytes=0-99'})
    assert parcial.status_code == 206 and len(parcial.data) == 100
    a.close()
    parcial.close()
    assert 'demonstracao@example.org' not in pagina
    # revogação: sai do ar e o arquivo some do disco
    r = cliente.post('/equipe/historias/autorizacoes/%d/revogar' % aid, data=dict(CSRF, meio='e-mail de 06/12/2026', confirmo='1'),
                     follow_redirects=True)
    assert '1 arquivo(s) apagado(s)' in r.get_data(as_text=True) and 'saiu do ar' in r.get_data(as_text=True)
    assert not arquivo.exists() or arquivo.stat().st_size == 0         # Windows: se outro processo o prende, fica zerado
    assert visitante.get('/historia/%d' % hid, environ_base=FORA).status_code == 404
    assert visitante.get('/historia/%d/midia/%d' % (hid, m['id']), environ_base=FORA).status_code == 404
    with app.app_context():
        a2 = historias.db.um('SELECT * FROM historia_autorizacao WHERE id = ?', (aid,))
        assert a2['situacao'] == 'revogada' and a2['contato'] == '' and a2['termo_arquivo']       # o termo fica como registro
        assert historias.db.um('SELECT situacao FROM historia WHERE id = ?', (hid,))['situacao'] == 'retirada'


def test_envio_em_partes_recusa_o_que_nao_e_audio_e_partes_erradas(cliente):
    hid = _nova(cliente)
    r = cliente.post('/equipe/historias/%d/envio' % hid, data=dict(CSRF, total=str(16 * 1024 * 1024)))
    assert r.status_code == 400 and '15 MB' in r.get_json()['erro']
    r = cliente.post('/equipe/historias/%d/envio' % hid, data=dict(CSRF, total='300'))
    token = r.get_json()['envio']
    falso = b'<html>' + b'x' * 294
    rp = cliente.post('/equipe/historias/%d/envio/%s/0' % (hid, token), data=falso, headers={'X-CSRF-Token': 'token-teste'})
    assert rp.status_code == 400 and 'MP3, M4A' in rp.get_json()['erro']
    rp = cliente.post('/equipe/historias/%d/envio/%s/3' % (hid, token), data=OGG[:300], headers={'X-CSRF-Token': 'token-teste'})
    assert rp.status_code == 400 and 'fora de ordem' in rp.get_json()['erro']
    assert cliente.post('/equipe/historias/%d/envio/%s/0' % (hid, token), data=OGG[:100]).status_code == 400       # sem CSRF
    assert cliente.post('/equipe/historias/%d/envio/%s/0' % (hid, 'x' * 32), data=OGG[:100],
                        headers={'X-CSRF-Token': 'token-teste'}).status_code == 404
    fim = cliente.post('/equipe/historias/%d/envio/%s/fim' % (hid, token), headers={'X-CSRF-Token': 'token-teste'})
    assert fim.status_code == 400 and 'faltam' in fim.get_json()['erro']
    # envio simples (sem JavaScript) também confere o conteúdo
    r = cliente.post('/equipe/historias/%d/audio' % hid, data=dict(CSRF, arquivo=(io.BytesIO(b'MZ' + b'\x00' * 300), 'virus.mp3')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'não é MP3' in r.get_data(as_text=True)
    r = cliente.post('/equipe/historias/%d/audio' % hid, data=dict(CSRF, arquivo=(io.BytesIO(MP3_ID3), 'relato.mp3')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'Gravação guardada.' in r.get_data(as_text=True)


def test_foto_com_pessoa_precisa_de_autorizacao_e_perde_o_gps(app, cliente):
    hid = _nova(cliente)
    _texto(cliente, hid)
    r = cliente.post('/equipe/historias/%d/foto' % hid, data=dict(CSRF, legenda='Fachada do bloco', credito='Demonstração LASI',
                                                                   licenca='CC BY 4.0', com_pessoas='1', arquivo=(io.BytesIO(jpeg_com_gps()), 'f.jpg')),
                     content_type='multipart/form-data', follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'Foto guardada' in html and 'falta a autorização assinada de imagem' in html
    with app.app_context():
        f = historias.db.um("SELECT * FROM historia_midia WHERE historia_id = ? AND tipo = 'foto'", (hid,))
        assert b'GPSLatitude' not in historias.caminho('historias', f['arquivo']).read_bytes()
    r = cliente.post('/equipe/historias/%d/foto' % hid, data=dict(CSRF, legenda='x', credito='y', licenca='z',
                                                                   arquivo=(io.BytesIO(b'<svg onload=alert(1)>'), 'f.jpg')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'JPEG, PNG ou WebP' in r.get_data(as_text=True)
    assert cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='enviar'), follow_redirects=True).get_data(as_text=True).count('autorização assinada de imagem')


def test_pedido_de_retirada_pelo_publico(app, cliente):
    hid = _nova(cliente)
    _texto(cliente, hid)
    cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='enviar'))
    cliente.post('/equipe/historias/%d/situacao' % hid, data=dict(CSRF, acao='publicar'))
    v = app.test_client()
    v.environ_base.update(FORA)
    with v.session_transaction() as s:
        s['csrf'] = 'token-teste'
    r = v.post('/historia/%d/pedido' % hid, data=dict(CSRF, tipo='retirada', descricao='Quero tirar minha voz, me liga 68 99999-1234'),
               follow_redirects=True)
    assert 'Tire e-mails, telefones ou CPF' in r.get_data(as_text=True)
    r = v.post('/historia/%d/pedido' % hid, data=dict(CSRF, tipo='retirada', descricao='Sou a pessoa da gravação e quero retirar.',
                                                      contato='demonstracao@example.org'), follow_redirects=True)
    assert re.search(r'Pedido H-\d{4}-0001 recebido', r.get_data(as_text=True))
    v.post('/historia/%d/pedido' % hid, data=dict(CSRF, tipo='correcao', descricao='Robô escrevendo coisas.', site='http://spam'))
    lista = cliente.get('/equipe/historias').get_data(as_text=True)
    assert 'Sou a pessoa da gravação' in lista and 'Robô escrevendo' not in lista and 'demonstracao@example.org' in lista
    with app.app_context():
        import db
        assert db.um("SELECT COUNT(*) AS n FROM emails WHERE assunto LIKE '%pedido H-%'")['n'] >= 1
        pid = db.um('SELECT id FROM historia_pedido')['id']
    cliente.post('/equipe/historias/pedidos/%d' % pid, data=dict(CSRF, nota='Retirada feita.'))
    with app.app_context():
        assert historias.db.um('SELECT contato, situacao FROM historia_pedido WHERE id = ?', (pid,))['contato'] == ''


def test_historias_de_fontes_publicas_entram_em_revisao(app, cliente, pasta_dados):
    shutil.copy(PASTA / 'data' / 'historias_fontes.json', pasta_dados / 'historias_fontes.json')
    sementes = json.loads((PASTA / 'data' / 'historias_fontes.json').read_text(encoding='utf-8'))['historias']
    for s in sementes:
        assert s['fontes'] and all(f['url'].startswith('https://') for f in s['fontes'])
        assert any('ufac.br' in f['url'] or 'senado.leg.br' in f['url'] or 'scielo' in f['url'] or 'planalto' in f['url'] for f in s['fontes'])
    assert 'Histórias de fontes públicas para revisar' in cliente.get('/equipe/historias').get_data(as_text=True)
    cliente.post('/equipe/historias/sementes', data=CSRF)
    cliente.post('/equipe/historias/sementes', data=CSRF)                 # não duplica
    with app.test_request_context():
        linhas = historias.db.todos("SELECT * FROM historia WHERE origem = 'fonte_publica'")
        assert len(linhas) == len(sementes) and {r['situacao'] for r in linhas} == {'revisao'}
        for r in linhas:
            assert historias.lugar(r['alvo_tipo'], r['alvo_chave'])['publico']
            assert historias.pendencias(historias.historia(r['id'])) == []       # prontas para a coordenação conferir e publicar
    html = cliente.get('/equipe/historias/%d' % linhas[0]['id']).get_data(as_text=True)
    assert 'De fonte pública' in html and 'Publicar' in html


def test_permissoes_por_pagina(app, cliente):
    hid = _nova(cliente)
    gravar = cliente.get('/equipe/historias/%d/gravar' % hid)
    assert 'microphone=(self)' in gravar.headers['Permissions-Policy'] and "media-src 'self' blob:" in gravar.headers['Content-Security-Policy']
    assert gravar.headers['Cache-Control'] == 'no-store'
    editar = cliente.get('/equipe/historias/%d' % hid)
    assert 'microphone=()' in editar.headers['Permissions-Policy'] and 'camera=()' in editar.headers['Permissions-Policy']
    assert 'microphone=()' in cliente.get('/historias').headers['Permissions-Policy']
    assert 'microphone=()' in cliente.get('/sala/jersey-nazareno-sala-2').headers['Permissions-Policy']


def test_area_da_equipe_das_historias_pede_login_em_producao(fabrica):
    from conftest import criar_conta, entrar
    app = fabrica(AMBIENTE='producao', BASE_URL='https://mapa.exemplo.org')
    c = app.test_client()
    r = c.get('/equipe/historias', environ_base=LOCAL)
    assert r.status_code == 302 and '/entrar' in r.headers['Location']
    criar_conta(app, email='leitura@ufac.br', papel='leitura')
    leitor = entrar(app, email='leitura@ufac.br')
    assert leitor.get('/equipe/historias').status_code == 200
    assert leitor.post('/equipe/historias/nova', data=dict(CSRF, lugar='local:A07', titulo='Teste')).status_code == 403
