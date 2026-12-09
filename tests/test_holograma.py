"""Holograma (pedido da equipe LASI de 07/12/2026): guia 3D pelo QR code, vídeo de pessoa com termo, equipe e as contas
da camada 3D do guia com câmera (filtro do rumo e trilha). Os testes no navegador estão em test_holograma_e2e.py."""
import json
import math
import random
import struct

import pytest

import holograma
import test_holograma_dados as hd
import test_interior_dados as planta
from conftest import CSRF, criar_conta, entrar


def _json_da_pagina(html):
    marca = '<script type="application/json" id="holograma-dados">'
    if marca not in html:
        return None
    return json.loads(html.split(marca, 1)[1].split('</script>', 1)[0])


def _caixa(tipo, corpo):
    return struct.pack('>I4s', 8 + len(corpo), tipo) + corpo


def mp4_falso(codec=b'avc1', duracao=10, escala=1000, largura=640, altura=360):
    """MP4 mínimo com a estrutura que o app confere (ftyp, moov, mvhd, trak, mdia, hdlr, minf, stbl, stsd)."""
    ftyp = _caixa(b'ftyp', b'isom' + b'\x00\x00\x02\x00' + b'isomavc1')
    mvhd = _caixa(b'mvhd', b'\x00\x00\x00\x00' + b'\x00' * 8 + struct.pack('>II', escala, duracao * escala) + b'\x00' * 80)
    hdlr = _caixa(b'hdlr', b'\x00' * 8 + b'vide' + b'\x00' * 12 + b'video\x00')
    entrada = struct.pack('>I4s', 86, codec) + b'\x00' * 6 + b'\x00\x01' + b'\x00' * 16 + struct.pack('>HH', largura, altura) + b'\x00' * 50
    stsd = _caixa(b'stsd', b'\x00' * 4 + struct.pack('>I', 1) + entrada)
    trak = _caixa(b'trak', _caixa(b'mdia', hdlr + _caixa(b'minf', _caixa(b'stbl', stsd))))
    return ftyp + _caixa(b'moov', mvhd + trak) + _caixa(b'mdat', b'\x00' * 64)


# =============================================================================================== banco e conteúdo
def test_migracao_0008_cria_as_tabelas_vazias(app):
    with app.app_context():
        import db
        versoes = {r['versao'] for r in db.todos('SELECT versao FROM schema_migrations')}
        assert '0008' in versoes
        for tabela in ('holograma_guia', 'holograma_video', 'holograma_envio'):
            assert db.um('SELECT COUNT(*) AS n FROM %s' % tabela)['n'] == 0


def test_lugar_sem_historia_mostra_o_estado_vazio_e_os_fatos(app, cliente):
    planta.publicar_demo(app)
    r = cliente.get('/holograma/local/A07')
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'Este lugar ainda não tem história' in html
    assert _json_da_pagina(html) is None and 'js/holograma.js' not in html          # sem história, sem guia 3D
    assert 'Banheiro acessível (térreo)' in html and 'Planta publicada do prédio' in html   # fatos reais da planta
    assert cliente.get('/holograma/local/nao-existe').status_code == 404
    assert cliente.get('/holograma/planeta/A07').status_code == 404


def test_guia_automatico_conta_a_historia_publicada_com_voz_sintetica(app, cliente):
    hd.semear(app, com_guia=False)
    html = cliente.get('/holograma/local/A07').get_data(as_text=True)
    d = _json_da_pagina(html)
    assert d['narracao'] == 'sintetica' and d['audio'] == '' and d['video'] is None
    assert 'Voz sintética do navegador' in d['narrador'] and 'Voz sintética do navegador' in html
    assert d['legendas'][0]['texto'] == 'Demonstração LASI: o Bloco A07'                 # a voz lê o título primeiro
    assert [l['texto'] for l in d['legendas'][1:]] == [f for par in holograma.historias.frases(hd.TEXTO_BLOCO) for f in par]
    rotulos = [f['rotulo'] for f in d['fatos']]
    assert 'Banheiros' in rotulos and ('Salas e espaços' in rotulos or 'Salas por andar' in rotulos)
    assert d['urls']['rota'].startswith('/rota') and d['urls']['historia'] == '/historia/%d' % 1
    # modo texto, sem JavaScript: a história e os fatos na própria página
    texto = cliente.get('/holograma/local/A07?modo=texto').get_data(as_text=True)
    assert 'holo-texto is-foco' in texto and 'O guia conta a história frase por frase.' in texto and 'Fatos do lugar' in texto


def test_gravacao_da_pessoa_com_legendas_da_transcricao_e_fatos_da_equipe(app, cliente):
    ids = hd.semear(app)
    d = _json_da_pagina(cliente.get('/holograma/sala/%s' % hd.SALA).get_data(as_text=True))
    assert d['narracao'] == 'gravacao' and d['audio'].startswith('/historia/%d/midia/' % ids['h_sala'])
    assert d['narrador'] == 'Contada por Pessoa narradora · Demonstração LASI' and d['audio_duracao'] == 5.0
    assert [l['texto'] for l in d['legendas']] == ['Demonstração LASI.', 'Este é o tom de teste do navegador.',
                                                  'Ele está no lugar da voz de uma pessoa.']
    fatos = {f['rotulo']: f['texto'] for f in d['fatos']}
    assert fatos['Neste andar'] == 'Sala 3' or 'Sala 3' in fatos['Neste andar']
    assert fatos['Demonstração LASI'] == 'fato escrito pela equipe'
    assert 'Banheiro acessível (térreo)' in fatos['Banheiros']


def test_qr_da_porta_oferece_ver_o_guia(app, cliente):
    hd.semear(app)
    with app.app_context():
        import cadastro
        codigo = cadastro.gerar_qr('sala', hd.SALA)['codigo']
    destino = cliente.get('/q/%s' % codigo).headers['Location']
    html = cliente.get(destino).get_data(as_text=True)
    assert 'O guia 3D conta a história daqui' in html and 'href="/holograma/sala/%s"' % hd.SALA in html
    assert 'holo-convite is-qr' in html
    sem_qr = cliente.get('/sala/%s' % hd.SALA).get_data(as_text=True)
    # rodada 5: sem o QR, o convite some e o selo "Guia 3D" do topo leva ao guia (a mesma coisa não aparece duas vezes)
    assert 'holo-convite' not in sem_qr and 'class="selo-guia3d" href="/holograma/sala/%s"' % hd.SALA in sem_qr
    # sala sem história publicada: sem convite
    assert 'holo-convite' not in cliente.get('/sala/%s' % planta.SALAS['s4']).get_data(as_text=True)


# =============================================================================================== cabeçalhos por rota
def _politicas(r):
    return dict(p.strip().split('=', 1) for p in r.headers['Permissions-Policy'].split(',')), r.headers['Content-Security-Policy']


def test_camera_so_no_guia_3d_e_no_ar_microfone_so_no_gravador(app, cliente):
    ids = hd.semear(app)
    pp, csp = _politicas(cliente.get('/holograma/local/A07'))
    assert pp['camera'] == '(self)' and pp['xr-spatial-tracking'] == '(self)' and pp['gyroscope'] == '(self)'
    assert pp['microphone'] == '()' and pp['geolocation'] == '()'
    assert "script-src 'self'" in csp and 'unsafe-eval' not in csp and 'unsafe-inline' not in csp and 'blob:' not in csp
    assert "worker-src 'self'" in csp
    for url in ('/local/A07', '/sala/%s' % hd.SALA, '/historias', '/equipe/holograma'):
        pp, _ = _politicas(cliente.get(url))
        assert pp['camera'] == '()' and pp['microphone'] == '()', url
        assert 'xr-spatial-tracking' not in pp, url
    pp, csp = _politicas(cliente.get('/ar?para=sala:%s' % planta.SALAS['s5']))
    assert pp['camera'] == '(self)' and pp['geolocation'] == '(self)' and pp['xr-spatial-tracking'] == '(self)' and pp['microphone'] == '()'
    assert 'unsafe-eval' not in csp and 'worker-src \'self\'' in csp
    pp, _ = _politicas(cliente.get('/equipe/historias/%d/gravar' % ids['h_bloco']))
    assert pp['microphone'] == '(self)' and pp['camera'] == '()'
    # a página do erro não herda a câmera
    pp, _ = _politicas(cliente.get('/holograma/local/nao-existe'))
    assert pp['camera'] == '()'


# =============================================================================================== equipe
def _gid(app, tipo='local', chave='A07'):
    with app.app_context():
        import db
        r = db.um('SELECT id FROM holograma_guia WHERE alvo_tipo = ? AND alvo_chave = ?', (tipo, chave))
        return r['id'] if r else None


def _auditoria(app):
    with app.app_context():
        import db
        return [(r['acao'], r['usuario']) for r in db.todos("SELECT * FROM auditoria WHERE categoria = 'holograma' ORDER BY id")]


def test_papeis_ver_salvar_e_publicar(app, fabrica):
    ids = hd.semear(app)
    criar_conta(app, 'leitura@ufac.br', 'leitura')
    criar_conta(app, 'campo@ufac.br', 'equipe')
    criar_conta(app, 'coord@ufac.br', 'admin')
    visitante = app.test_client()
    visitante.environ_base.update({'REMOTE_ADDR': '192.0.2.10'})
    assert visitante.get('/equipe/holograma').status_code == 302                      # pede login
    leitura, campo, coord = entrar(app, 'leitura@ufac.br'), entrar(app, 'campo@ufac.br'), entrar(app, 'coord@ufac.br')
    assert leitura.get('/equipe/holograma').status_code == 200
    pagina = leitura.get('/equipe/holograma/lugar?lugar=local:A07').get_data(as_text=True)
    assert 'Salvar rascunho' not in pagina and 'Publicar o rascunho' not in pagina
    form = dict(CSRF, lugar='local:A07', historia=str(ids['h_bloco']), fato=['banheiros'], fatos_equipe='Atendimento: seg a sex, 8h às 17h')
    assert leitura.post('/equipe/holograma/lugar', data=form).status_code == 403
    assert campo.post('/equipe/holograma/lugar', data=form).status_code == 302
    gid = _gid(app)
    assert campo.post('/equipe/holograma/%d/publicar' % gid, data=CSRF).status_code == 403         # publica só a coordenação
    publico = app.test_client()
    publico.environ_base.update({'REMOTE_ADDR': '192.0.2.20'})
    antes = _json_da_pagina(publico.get('/holograma/local/A07').get_data(as_text=True))
    assert 'Atendimento' not in [f['rotulo'] for f in antes['fatos']]                 # rascunho não vai ao público
    assert coord.post('/equipe/holograma/%d/publicar' % gid, data=CSRF).status_code == 302
    depois = _json_da_pagina(publico.get('/holograma/local/A07').get_data(as_text=True))
    assert [f['rotulo'] for f in depois['fatos']] == ['Banheiros', 'Atendimento']
    # mudança depois de publicar: o público continua com a versão publicada; a prévia mostra o rascunho
    campo.post('/equipe/holograma/lugar', data=dict(form, fatos_equipe='Biblioteca: no térreo'))
    assert 'Atendimento' in [f['rotulo'] for f in _json_da_pagina(publico.get('/holograma/local/A07').get_data(as_text=True))['fatos']]
    previa = coord.get('/equipe/holograma/%d/previa' % gid)
    assert previa.headers['Cache-Control'] == 'no-store'
    assert 'Biblioteca' in [f['rotulo'] for f in _json_da_pagina(previa.get_data(as_text=True))['fatos']]
    assert publico.get('/equipe/holograma/%d/previa' % gid).status_code == 302
    assert 'o rascunho mudou depois da publicação' in coord.get('/equipe/holograma/lugar?lugar=local:A07').get_data(as_text=True)
    acoes = _auditoria(app)
    assert ('guia 3D salvo', 'campo@ufac.br') in acoes and ('guia 3D publicado', 'coord@ufac.br') in acoes


def test_retirar_do_ar_pede_motivo_e_tira_o_convite(app, cliente):
    hd.semear(app)
    gid = _gid(app, 'sala', hd.SALA)
    r = cliente.post('/equipe/holograma/%d/retirar' % gid, data=dict(CSRF, motivo='x'), follow_redirects=True)
    assert 'Escreva o motivo' in r.get_data(as_text=True)
    cliente.post('/equipe/holograma/%d/retirar' % gid, data=dict(CSRF, motivo='Vídeo com erro de legenda'))
    html = cliente.get('/holograma/sala/%s' % hd.SALA).get_data(as_text=True)
    assert 'O guia deste lugar está fora do ar' in html and _json_da_pagina(html) is None
    assert 'holo-convite' not in cliente.get('/sala/%s' % hd.SALA).get_data(as_text=True)
    assert 'selo-guia3d' not in cliente.get('/sala/%s' % hd.SALA).get_data(as_text=True)       # nem o selo (rodada 5)
    assert ('guia 3D retirado do ar', 'modo local sem contas') in _auditoria(app)


def test_fatos_da_equipe_sao_conferidos(app, cliente):
    hd.semear(app, com_guia=False)
    base = dict(CSRF, lugar='local:A07', historia='')
    for texto, erro in (('sem dois pontos', 'Linha 1 dos fatos: escreva'), ('Contato: fulano@ufac.br', 'tire e-mails'),
                        ('\n'.join('F%d: texto' % i for i in range(7)), 'no máximo 6')):
        r = cliente.post('/equipe/holograma/lugar', data=dict(base, fatos_equipe=texto), follow_redirects=True)
        assert erro in r.get_data(as_text=True), texto
    with pytest.raises(holograma.ErroHolograma):
        holograma.ler_fatos_equipe('Rótulo: ' + 'x' * 200)


# =============================================================================================== vídeo de pessoa
def _enviar_video(cliente, gid, dados, parte=8000, **campos):
    r = cliente.post('/equipe/holograma/%d/video/envio' % gid, data=dict(CSRF, total=str(len(dados)), nome='pessoa.mp4'))
    assert r.status_code == 200, r.get_data(as_text=True)
    token = r.get_json()['envio']
    for n in range(0, (len(dados) + parte - 1) // parte):
        rp = cliente.post('/equipe/holograma/%d/video/envio/%s/%d' % (gid, token, n), data=dados[n * parte:(n + 1) * parte],
                          content_type='application/octet-stream', headers={'X-CSRF-Token': 'token-teste'})
        assert rp.status_code == 200, rp.get_data(as_text=True)
    return cliente.post('/equipe/holograma/%d/video/envio/%s/fim' % (gid, token), data=dict(CSRF, **campos))


def test_conferencia_do_video_pelo_conteudo():
    real = hd.VIDEO.read_bytes()
    assert holograma.conferir_video(real) == {'mime': 'video/mp4', 'ext': 'mp4', 'codec': 'avc1', 'largura': 180, 'altura': 320, 'duracao': 3.0}
    assert holograma.conferir_video(mp4_falso())['duracao'] == 10
    for dados, erro in ((b'GIF89a nao e video' * 4, 'não é MP4 nem WebM'), (mp4_falso(b'hvc1'), 'HEVC'),
                        (mp4_falso(b'mp4v'), 'não é aceito'), (mp4_falso(duracao=400), 'limite é de 3 minutos'),
                        (b'\x00\x00\x00\x18ftypisom' + b'\x00' * 40, 'trilha de vídeo'),
                        (b'\x1a\x45\xdf\xa3' + b'\x00' * 20 + b'webm' + b'\x00' * 40, 'VP8, VP9 ou AV1')):
        with pytest.raises(holograma.ErroHolograma, match=erro):
            holograma.conferir_video(dados)
    assert holograma.conferir_video(b'\x1a\x45\xdf\xa3' + b'\x00' * 20 + b'webm' + b'V_VP9' + b'\x00' * 40)['codec'] == 'vp9'


def test_envio_em_partes_guarda_fora_de_static_e_recusa_o_que_nao_e_video(app, cliente, pasta_dados):
    hd.semear(app)
    gid = _gid(app, 'sala', hd.SALA)
    # começo: tamanho acima do limite; primeira parte que não é vídeo; parte grande demais
    r = cliente.post('/equipe/holograma/%d/video/envio' % gid, data=dict(CSRF, total=str(holograma.VIDEO_MAX + 1)))
    assert r.status_code == 400 and '30 MB' in r.get_json()['erro']
    token = cliente.post('/equipe/holograma/%d/video/envio' % gid, data=dict(CSRF, total='5000')).get_json()['envio']
    r = cliente.post('/equipe/holograma/%d/video/envio/%s/0' % (gid, token), data=b'%PDF-1.4' + b'\x00' * 100,
                     content_type='application/octet-stream', headers={'X-CSRF-Token': 'token-teste'})
    assert r.status_code == 400 and 'não é MP4 nem WebM' in r.get_json()['erro']
    r = cliente.post('/equipe/holograma/%d/video/envio/%s/0' % (gid, token), data=b'\x00' * (holograma.PARTE_MAX + 1),
                     content_type='application/octet-stream', headers={'X-CSRF-Token': 'token-teste'})
    assert r.status_code == 413
    sem_csrf = cliente.post('/equipe/holograma/%d/video/envio/%s/0' % (gid, token), data=b'\x00' * 10, content_type='application/octet-stream')
    assert sem_csrf.status_code == 400
    # o vídeo de teste em 3 partes
    r = _enviar_video(cliente, gid, hd.VIDEO.read_bytes(), transcricao='', cor='#00b140', tolerancia='0.12')
    assert r.status_code == 200 and r.get_json()['ok']
    with app.app_context():
        import db
        v = dict(db.um('SELECT * FROM holograma_video'))
    assert (v['codec'], v['largura_px'], v['altura_px'], v['duracao_s'], v['mime']) == ('avc1', 180, 320, 3.0, 'video/mp4')
    arquivo = pasta_dados / 'uploads' / 'holograma' / v['arquivo']
    assert arquivo.is_file() and arquivo.read_bytes() == hd.VIDEO.read_bytes()
    assert holograma.RE_ARQUIVO.match(v['arquivo']) and 'static' not in str(arquivo)
    assert len(list((pasta_dados / 'uploads' / 'holograma').glob('*.parte'))) == 1   # só o envio abandonado (sai em 24 h)
    # a equipe vê (prévia); o público não, enquanto não estiver publicado
    assert cliente.get('/holograma/video/%d' % v['id']).status_code == 200
    fora = app.test_client()
    fora.environ_base.update({'REMOTE_ADDR': '192.0.2.30'})
    assert fora.get('/holograma/video/%d' % v['id']).status_code == 404


def test_video_so_vai_ao_publico_com_autorizacao_assinada_e_sai_na_revogacao(app, cliente, pasta_dados):
    ids = hd.semear(app)
    gid = _gid(app, 'sala', hd.SALA)
    _enviar_video(cliente, gid, hd.VIDEO.read_bytes(), transcricao='', cor='#00b140', tolerancia='0.12')
    with app.app_context():
        import db
        vid = db.um('SELECT id FROM holograma_video')['id']
    cliente.post('/equipe/holograma/lugar', data=dict(CSRF, lugar='sala:%s' % hd.SALA, historia=str(ids['h_sala']), fato=['banheiros'],
                                                     video=str(vid)))
    r = cliente.post('/equipe/holograma/%d/publicar' % gid, data=CSRF, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'Escreva a transcrição do vídeo' in html and 'autorização assinada que cubra voz e imagem' in html
    # termo do pacote C com voz e imagem (a autorização da gravação já cobre os dois) e a transcrição
    cliente.post('/equipe/holograma/%d/video/%d' % (gid, vid), data=dict(CSRF, autorizacao=str(ids['autorizacao']), cor='#00b140',
                                                                        tolerancia='0.15', transcricao=hd.TRANSCRICAO_VIDEO))
    assert cliente.post('/equipe/holograma/%d/publicar' % gid, data=CSRF).status_code == 302
    fora = app.test_client()
    fora.environ_base.update({'REMOTE_ADDR': '192.0.2.40'})
    d = _json_da_pagina(fora.get('/holograma/sala/%s' % hd.SALA).get_data(as_text=True))
    assert d['narracao'] == 'video' and d['video']['url'] == '/holograma/video/%d' % vid and d['video']['tolerancia'] == 0.15
    assert d['video']['pessoa'] == 'Pessoa narradora · Demonstração LASI' and d['legendas'][1]['texto'] == 'Formas coloridas sobre fundo verde, no lugar de uma pessoa.'
    r = fora.get('/holograma/video/%d' % vid)
    assert r.status_code == 200 and r.mimetype == 'video/mp4'
    assert r.headers['X-Content-Type-Options'] == 'nosniff' and r.headers['Content-Security-Policy'] == "default-src 'none'; sandbox"
    assert r.headers['Cross-Origin-Resource-Policy'] == 'same-origin'
    parcial = fora.get('/holograma/video/%d' % vid, headers={'Range': 'bytes=0-99'})
    assert parcial.status_code == 206 and len(parcial.data) == 100                 # Safari pede o vídeo por partes
    r.close()
    parcial.close()                    # o cliente de teste segura o arquivo aberto até fechar a resposta (Windows)
    # revogação (pacote C): a autorização sai, o vídeo sai do disco e do ar
    with app.app_context():
        import db
        arquivo = pasta_dados / 'uploads' / 'holograma' / db.um('SELECT arquivo FROM holograma_video WHERE id = ?', (vid,))['arquivo']
    assert arquivo.is_file()
    r = cliente.post('/equipe/historias/autorizacoes/%d/revogar' % ids['autorizacao'], data=dict(CSRF, meio='e-mail de 07/12/2026', confirmo='1'))
    assert r.status_code == 302
    assert not arquivo.exists()
    assert fora.get('/holograma/video/%d' % vid).status_code == 404
    acoes = [a for a, _ in _auditoria(app)]
    assert 'vídeo de pessoa apagado: autorização revogada' in acoes and 'vídeo de pessoa enviado' in acoes
    assert 'holograma\\/video\\/' in cliente.get('/sw.js').get_data(as_text=True)       # o vídeo nunca entra no cache do PWA


# =============================================================================================== contas do guia com câmera
def test_filtro_do_rumo_suaviza_segue_viradas_e_trata_a_volta():
    f = holograma.FiltroRumo()
    assert f.passo(350.0, None, 0) == 350.0
    x = None
    for i in range(1, 30):
        x = f.passo(10.0 if i % 2 else 350.0, None, i * 16)         # tremendo em volta do norte
    assert min(x, 360 - x) < 8                                       # perto de 0, nunca perto de 180
    sorteio = random.Random(8)
    g = holograma.FiltroRumo()
    medidas = [120 + sorteio.gauss(0, 12) for _ in range(300)]
    saidas = [g.passo(z, None, i * 16) for i, z in enumerate(medidas)]
    desvio = lambda v: math.sqrt(sum((a - 120) ** 2 for a in v) / len(v))   # noqa: E731
    assert desvio(saidas[50:]) < 0.6 * desvio(medidas[50:])          # a seta treme menos que a bússola
    h = holograma.FiltroRumo()
    for i in range(20):
        h.passo(0.0, None, i * 16)
    passos = 0
    while abs(holograma.angulo_relativo(h.passo(90.0, None, (20 + passos) * 16), 90.0)) > 5:
        passos += 1
    assert passos <= 4                                               # uma virada de 90 graus aparece em poucos eventos
    # precisão do iPhone: bússola ruim pesa menos que bússola boa
    boa, ruim = holograma.FiltroRumo(), holograma.FiltroRumo()
    for fil, prec in ((boa, 5), (ruim, 40)):
        for i in range(10):
            fil.passo(0.0, prec, i * 16)
        fil.passo(20.0, prec, 10 * 16)
    assert boa.x > ruim.x


def test_marcas_da_trilha_e_aviso_antes_da_curva():
    reta = [(0.0, 0.0), (0.0, 30.0)]
    marcas = holograma.marcos_a_frente(reta, (0.0, 0.0), 0.0, 2.0, 10.0)
    assert [m[0] for m in marcas] == [2.0, 4.0, 6.0, 8.0, 10.0] and all(m[1] == 0 for m in marcas)
    assert all(m[1] == -90.0 for m in holograma.marcos_a_frente(reta, (0.0, 0.0), 90.0, 2.0, 10.0))    # olhando para o leste: à esquerda
    curva = [(0.0, 0.0), (0.0, 6.0), (10.0, 6.0)]                   # 6 m para o norte e vira à direita
    angulos = [m[1] for m in holograma.marcos_a_frente(curva, (0.0, 0.0), 0.0, 2.0, 30.0)]
    assert angulos[:3] == [0.0, 0.0, 0.0] and all(a > 0 for a in angulos[3:]) and len(angulos) == 8   # para na chegada
    assert holograma.aviso_de_curva(6, 'direita', False) == [40, 60, 40]
    assert holograma.aviso_de_curva(6, 'esquerda', False) == [160]
    assert holograma.aviso_de_curva(12, 'direita', False) is None and holograma.aviso_de_curva(6, 'direita', True) is None
    assert holograma.aviso_de_curva(6, 'frente', False) is None


def test_demonstracao_tem_guia_publicado(tmp_path, limpar_ambiente):
    """Modo demonstração: o Bloco A07 e a Sala 2 com o guia publicado (só no banco da demonstração)."""
    import config
    import demonstracao
    cfg = config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(tmp_path / 'data'), 'DB_PATH': str(tmp_path / 'demonstracao.db'),
                           'BACKUP_DIR': str(tmp_path / 'data' / 'backups'), 'LOG_DIR': str(tmp_path / 'data' / 'logs'),
                           'EMAIL_DIR': str(tmp_path / 'data' / 'outbox'), 'TESTING': True, 'SECRET_KEY': 'chave-de-teste-da-demonstracao',
                           'TILE_URL': '', 'HOST': '127.0.0.1'})
    criados = demonstracao.montar(cfg, novo=True, avisar=lambda *_: None)
    assert criados.get('holograma_guia') == 2
    from app import create_app
    app = create_app(cfg)
    c = app.test_client()
    c.environ_base.update({'REMOTE_ADDR': '127.0.0.1'})
    d = _json_da_pagina(c.get('/holograma/local/A07').get_data(as_text=True))
    assert d['narracao'] == 'sintetica' and 'Demonstração LASI' in d['titulo']
    sala = _json_da_pagina(c.get('/holograma/sala/%s' % demonstracao.SALAS_A07['s2']).get_data(as_text=True))
    assert sala['narracao'] == 'gravacao' and 'Demonstração LASI' in [f['rotulo'] for f in sala['fatos']]
    assert demonstracao.montar(cfg, avisar=lambda *_: None).get('holograma_guia') is None      # rodar de novo não duplica
