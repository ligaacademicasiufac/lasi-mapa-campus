"""Pacote A (Mapa): pontos da equipe (o que o OSM não tem), fotos validadas pelo conteúdo e "No campus"."""
import io
import shutil
import struct
import zlib
from pathlib import Path

import pytest

from conftest import CSRF, DADOS, FORA, LOCAL

NOME = 'Reprografia Demonstração LASI'


@pytest.fixture
def app_pontos(fabrica, pasta_dados):
    for nome in ('osm_extra.json', 'proppi_laboratorios.json'):
        shutil.copy(DADOS / nome, pasta_dados / nome)
    return fabrica()


def cliente(app, environ):
    c = app.test_client()
    c.environ_base.update(environ)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


# ------------------------------------------------------------------------------------------- imagens de teste
def png(largura=64, altura=48, texto=b''):
    def pedaco(nome, dados):
        return struct.pack('>I', len(dados)) + nome + dados + struct.pack('>I', zlib.crc32(nome + dados) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, 0)
    corpo = b''.join(b'\x00' + b''.join(bytes([(x * 4) % 256, (y * 5) % 256, 180]) for x in range(largura)) for y in range(altura))
    extra = pedaco(b'tEXt', b'Comment\x00' + texto) if texto else b''
    return b'\x89PNG\r\n\x1a\n' + pedaco(b'IHDR', ihdr) + extra + pedaco(b'IDAT', zlib.compress(corpo)) + pedaco(b'IEND', b'')


def jpeg_com_metadados():
    """JPEG mínimo com EXIF (orientação 6, fabricante), XMP com GPS, comentário e SOF0 de 640x480."""
    entradas = struct.pack('<HHIHH', 0x0112, 3, 1, 6, 0) + struct.pack('<HHII', 0x010F, 2, 8, 38)
    tiff = b'II*\x00' + struct.pack('<I', 8) + struct.pack('<H', 2) + entradas + struct.pack('<I', 0) + b'CameraX\x00'
    exif = b'Exif\x00\x00' + tiff
    xmp = b'http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta>GPSLatitude=9,9S GPSLongitude=67,8W</x:xmpmeta>'
    com = b'comentario com dado pessoal'
    sof = b'\x08' + struct.pack('>HH', 480, 640) + b'\x03' + b'\x01\x22\x00\x02\x11\x01\x03\x11\x01'
    sos = b'\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00'

    def seg(marca, dados):
        return b'\xff' + bytes([marca]) + struct.pack('>H', len(dados) + 2) + dados
    return (b'\xff\xd8' + seg(0xe0, b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00') + seg(0xe1, exif) + seg(0xe1, xmp) +
            seg(0xfe, com) + seg(0xc0, sof) + seg(0xda, sos) + b'\x12\x34\x56\x78' * 50 + b'\xff\xd9')


# ------------------------------------------------------------------------------------------- validação das fotos
def test_foto_conferida_pelo_conteudo_e_sem_metadados():
    import pontos
    tipo, w, h, limpo = pontos.validar_foto(jpeg_com_metadados())
    assert (tipo, w, h) == ('image/jpeg', 640, 480)
    for segredo in (b'CameraX', b'GPSLatitude', b'comentario'):
        assert segredo not in limpo
    seg_exif = limpo[limpo.index(b'Exif\x00\x00'):]
    assert pontos._orientacao_exif(seg_exif) == 6                       # a orientação fica, para a foto não aparecer deitada
    assert pontos.dimensoes(limpo, 'image/jpeg') == (640, 480)
    tipo, w, h, limpo = pontos.validar_foto(png(texto=b'GPS -9.95 -67.86'))
    assert (tipo, w, h) == ('image/png', 64, 48) and b'tEXt' not in limpo and b'GPS' not in limpo and limpo.endswith(b'IEND\xaeB`\x82')
    for falso, motivo in ((b'<?php echo 1; ?>', 'não é JPEG'), (b'\xff\xd8\xff<script>alert(1)</script>', 'dimensões'),
                          (b'GIF89a' + b'\x00' * 100, 'não é JPEG'), (b'', 'Escolha')):
        with pytest.raises(pontos.FotoInvalida) as erro:
            pontos.validar_foto(falso)
        assert motivo in str(erro.value)
    with pytest.raises(pontos.FotoInvalida) as erro:
        pontos.validar_foto(b'\x89PNG\r\n\x1a\n' + b'\x00' * (pontos.FOTO_MAX_BYTES + 1))
    assert '2,5 MB' in str(erro.value)
    with pytest.raises(pontos.FotoInvalida):
        pontos.validar_foto(png(largura=10, altura=10))                 # pequena demais (menos de 32 pixels)


def test_webp_sem_exif():
    import pontos
    vp8x = b'VP8X' + struct.pack('<I', 10) + bytes([0x08 | 0x04, 0, 0, 0]) + (99).to_bytes(3, 'little') + (49).to_bytes(3, 'little')
    exif = b'EXIF' + struct.pack('<I', 8) + b'GPS12345'
    vp8l = b'VP8L' + struct.pack('<I', 5) + b'\x2f' + struct.pack('<I', (99) | (49 << 14)) + b'\x00'   # + 1 byte de preenchimento
    corpo = b'WEBP' + vp8x + exif + vp8l
    dados = b'RIFF' + struct.pack('<I', len(corpo)) + corpo
    tipo, w, h, limpo = pontos.validar_foto(dados)
    assert (tipo, w, h) == ('image/webp', 100, 50) and b'GPS12345' not in limpo and b'EXIF' not in limpo
    assert struct.unpack('<I', limpo[4:8])[0] == len(limpo) - 8 and limpo[20] & 0x0c == 0


# ------------------------------------------------------------------------------------------- fluxo do ponto
def test_ponto_rascunho_publicado_retirado_com_foto(app_pontos, pasta_dados):
    equipe = cliente(app_pontos, LOCAL)                                   # modo local sem contas (desenvolvimento)
    publico = cliente(app_pontos, FORA)
    assert equipe.post('/equipe/pontos/novo', data={'categoria': 'reprografia', 'nome': NOME}).status_code == 400   # sem CSRF
    r = equipe.post('/equipe/pontos/novo', data=dict(CSRF, categoria='reprografia', nome=NOME, local_chave='B05', horario='seg a sex, 7h às 21h',
                                                     fonte='levantamento em campo em 06/12/2026', verificado_em='2026-12-06', acessivel='sim'))
    assert r.status_code == 302 and '/equipe/pontos/1' in r.headers['Location']
    # rascunho: fora do público
    assert NOME not in publico.get('/campus').get_data(as_text=True)
    assert publico.get('/campus/ponto/1').status_code == 404
    assert equipe.get('/campus/ponto/1').status_code == 404              # rota pública: só publicado (o PWA guarda páginas públicas)
    assert equipe.get('/equipe/pontos/1').status_code == 200             # a equipe vê o rascunho pela tela de edição
    # foto
    r = equipe.post('/equipe/pontos/1/foto', data=dict(CSRF, descricao='balcão da reprografia', credito='Equipe LASI', licenca='CC BY 4.0',
                                                       sem_pessoas='1', foto=(io.BytesIO(png(texto=b'GPS -9.95')), 'qualquer-nome.php')),
                    content_type='multipart/form-data')
    assert r.status_code == 302
    gravados = list((pasta_dados / 'uploads' / 'pontos').iterdir())
    assert len(gravados) == 1 and gravados[0].suffix == '.png' and b'GPS' not in gravados[0].read_bytes()
    assert not any(Path(app_pontos.static_folder).rglob(gravados[0].name))       # nada dentro de static/
    assert publico.get('/campus/foto/1').status_code == 404 and equipe.get('/campus/foto/1').status_code == 404   # rascunho
    assert publico.get('/equipe/pontos/foto/1').status_code == 302                                              # pede login
    f = equipe.get('/equipe/pontos/foto/1')
    assert f.status_code == 200 and f.mimetype == 'image/png' and f.headers['X-Content-Type-Options'] == 'nosniff'
    assert "default-src 'none'" in f.headers['Content-Security-Policy'] and 'sandbox' in f.headers['Content-Security-Policy']
    # foto sem a confirmação de que não há pessoas: recusada
    r = equipe.post('/equipe/pontos/1/foto', data=dict(CSRF, descricao='outra foto', credito='Equipe LASI', licenca='CC BY 4.0',
                                                       foto=(io.BytesIO(png()), 'b.png')), content_type='multipart/form-data', follow_redirects=True)
    assert 'pessoas identificáveis' in r.get_data(as_text=True) and len(list((pasta_dados / 'uploads' / 'pontos').iterdir())) == 1
    # publicar: aparece no "No campus", na busca, no mapa e a foto abre para todos
    assert equipe.post('/equipe/pontos/1/situacao', data=dict(CSRF, situacao='publicado')).status_code == 302
    html = publico.get('/campus').get_data(as_text=True)
    assert NOME in html and 'Equipe' in html
    assert publico.get('/campus/ponto/1').status_code == 200 and publico.get('/campus/foto/1').status_code == 200
    resultados = publico.get('/api/busca?q=reprografia').get_json()['resultados']
    assert any(r['titulo'] == NOME for r in resultados)
    ids = [f['properties']['id'] for f in publico.get('/api/vista.json').get_json()['camadas']['pontos']['features']]
    assert 'eq:1' in ids
    painel = publico.get('/vista/painel?ponto=eq:1').get_data(as_text=True)
    assert NOME in painel and 'seg a sex' in painel
    assert 'Reprografia' in publico.get('/vista/painel?predio=B05').get_data(as_text=True)     # "Aqui tem" no painel do prédio
    # retirar: sai de tudo
    equipe.post('/equipe/pontos/1/situacao', data=dict(CSRF, situacao='retirado'))
    assert NOME not in publico.get('/campus').get_data(as_text=True)
    assert publico.get('/campus/foto/1').status_code == 404
    # apagar a foto apaga o arquivo
    equipe.post('/equipe/pontos/1/foto/1/apagar', data=CSRF)
    assert not list((pasta_dados / 'uploads' / 'pontos').iterdir())
    with app_pontos.app_context():
        import db
        acoes = [r['acao'] for r in db.todos("SELECT acao FROM auditoria WHERE categoria = 'cadastro' ORDER BY id")]
    assert acoes == ['ponto cadastrado', 'foto de ponto enviada', 'ponto publicado', 'ponto retirado', 'foto de ponto apagada']


def test_ponto_precisa_de_posicao_no_campus(app_pontos):
    equipe = cliente(app_pontos, LOCAL)
    base = dict(CSRF, categoria='taxi', nome='Ponto de táxi Demonstração LASI', fonte='levantamento em campo em 06/12/2026')
    html = equipe.post('/equipe/pontos/novo', data=base).get_data(as_text=True)
    assert 'Marque a posição' in html
    html = equipe.post('/equipe/pontos/novo', data=dict(base, lat='-9.9000', lon='-67.8000')).get_data(as_text=True)
    assert 'fora do campus' in html
    html = equipe.post('/equipe/pontos/novo', data=dict(base, lat='abc', lon='-67.86')).get_data(as_text=True)
    assert 'precisam ser números' in html
    r = equipe.post('/equipe/pontos/novo', data=dict(base, lat='-9.95349', lon='-67.86285', publicar='1'))
    assert r.status_code == 302
    html = cliente(app_pontos, FORA).get('/campus?tipo=taxi').get_data(as_text=True)
    assert 'Ponto de táxi Demonstração LASI' in html


def test_no_campus_mostra_os_pontos_do_osm_com_fonte(app_pontos):
    c = cliente(app_pontos, FORA)
    html = c.get('/campus').get_data(as_text=True)
    assert 'OpenStreetMap (ODbL), coleta de 06/12/2026' in html
    assert 'Convivência' in html and 'Natureza' in html and 'estacionamentos' in html
    assert 'Banco para sentar' in c.get('/campus?tipo=assento').get_data(as_text=True)
    assert c.get('/campus?tipo=nao-existe').status_code == 200                  # tipo desconhecido: lista tudo
    assert c.get('/campus/ponto/abc').status_code == 404 and c.get('/campus/ponto/999').status_code == 404
