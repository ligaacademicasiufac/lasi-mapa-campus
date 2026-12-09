"""Holograma (guia 3D): dados de teste usados pelos testes e pelas telas (este arquivo não tem testes).

Tudo marcado "Demonstração LASI" e só em bancos temporários:
- a planta de demonstração do Bloco A07 (pacote B, test_interior_dados) para os fatos de banheiros e o guia com câmera;
- uma história do Bloco A07 lida pela voz sintética (publicada);
- uma história da Sala 2 com a gravação de teste (o tom do microfone falso do Chromium) e autorização assinada (publicada);
- o guia da Sala 2 configurado e publicado (fatos automáticos e um fato da equipe).
O vídeo tests/dados/holograma_teste.mp4 (3 s, 180 x 320, H.264 e AAC) foi gerado pelo ffmpeg com formas coloridas
sobre fundo verde e um tom de 330 Hz: não é uma pessoa. Serve para testar o envio e o fundo verde.
"""
from pathlib import Path

import test_interior_dados as planta

MVP = Path(__file__).resolve().parent.parent
VIDEO = Path(__file__).resolve().parent / 'dados' / 'holograma_teste.mp4'
GRAVACAO = MVP / 'demonstracao_arquivos' / 'gravacao-demonstracao.webm'
SALA = planta.SALAS['s2']
MARCA = 'Demonstração LASI'
TEXTO_BLOCO = ('Este é um texto de demonstração sobre o Bloco A07. O guia conta a história frase por frase. '
               'As legendas acompanham a voz. No fim aparecem os fatos do lugar.')
TRANSCRICAO_SALA = ('Demonstração LASI. Este é o tom de teste do navegador. Ele está no lugar da voz de uma pessoa.')


def pdf_minimo():
    return b'%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n'


SALA_VIDEO = planta.SALAS['s3']


def semear(app, com_planta=True, com_guia=True, com_video=False):
    """Cria a planta, as duas histórias e o guia da Sala 2 (como a equipe faria); com_video: também a Sala 3 com o vídeo
    de teste (fundo verde) publicado no guia. Devolve os ids e os QR codes."""
    import db
    import historias
    import holograma
    from flask import g
    qrs = planta.publicar_demo(app) if com_planta else {}
    with app.test_request_context('/'):
        g.usuario = None
        g.modo_local = True                   # papel admin, como no modo local sem contas
        fonte = 'Texto de demonstração da equipe LASI | | 07/12/2026'
        h1 = historias.criar('local', planta.PREDIO, '%s: o Bloco A07' % MARCA)
        historias.salvar_texto(historias.historia(h1), {'titulo': '%s: o Bloco A07' % MARCA, 'resumo': 'História de demonstração lida pela voz sintética.',
                                                      'texto': TEXTO_BLOCO, 'transcricao': '', 'periodo': '2026', 'fontes': fonte,
                                                      'narracao': 'sintetica'})
        historias.mudar_situacao(historias.historia(h1), 'enviar')
        historias.mudar_situacao(historias.historia(h1), 'publicar')
        h2 = historias.criar('sala', SALA, '%s: a Sala 2' % MARCA)
        historias.salvar_texto(historias.historia(h2), {'titulo': '%s: a Sala 2' % MARCA, 'resumo': 'Relato de demonstração com a gravação de teste.',
                                                      'texto': 'Texto de demonstração da Sala 2.', 'transcricao': TRANSCRICAO_SALA,
                                                      'periodo': '2026', 'fontes': fonte, 'narracao': 'gravacao'})
        aid = historias.criar_autorizacao(historias.historia(h2), {'pessoa_nome': 'Pessoa narradora · %s' % MARCA, 'usa_voz': '1',
                                                                 'usa_imagem': '1', 'usa_texto': '1', 'usa_nome': '1'})
        historias.assinar(dict(historias.autorizacao(aid)), {'assinada_em': '2026-12-07', 'referencia': MARCA}, pdf_minimo())
        historias.salvar_audio(historias.historia(h2), GRAVACAO.read_bytes(), GRAVACAO.name, 5.0, True, aid)
        historias.mudar_situacao(historias.historia(h2), 'enviar')
        historias.mudar_situacao(historias.historia(h2), 'publicar')
        gid = None
        if com_guia:
            lg = historias.lugar('sala', SALA)
            linha = holograma.salvar_rascunho(lg, _Form({'historia': str(h2), 'fato': list(holograma.FATOS_AUTO),
                                                         'fatos_equipe': '%s: fato escrito pela equipe' % MARCA}))
            gid = linha['id']
            pubs = historias.publicadas('sala', SALA)
            copia = {'historia_id': h2, 'fatos': linha['fatos'], 'video_id': None}
            import json
            db.executar("UPDATE holograma_guia SET situacao = 'publicado', publicado = ?, publicado_em = ?, publicado_por = ? WHERE id = ?",
                        (json.dumps(copia, ensure_ascii=False), db.agora_iso(), 'teste', gid))
            assert pubs
        h3 = vid = None
        if com_video:
            h3 = historias.criar('sala', SALA_VIDEO, '%s: a Sala 3 em vídeo' % MARCA)
            historias.salvar_texto(historias.historia(h3), {'titulo': '%s: a Sala 3 em vídeo' % MARCA, 'resumo': 'História de demonstração com o vídeo de teste.',
                                                          'texto': 'Texto de demonstração da Sala 3.', 'transcricao': '', 'periodo': '2026',
                                                          'fontes': fonte, 'narracao': 'sintetica'})
            historias.mudar_situacao(historias.historia(h3), 'enviar')
            historias.mudar_situacao(historias.historia(h3), 'publicar')
            a3 = historias.criar_autorizacao(historias.historia(h3), {'pessoa_nome': 'Figura de teste · %s' % MARCA, 'usa_voz': '1',
                                                                    'usa_imagem': '1', 'usa_nome': '1'})
            historias.assinar(dict(historias.autorizacao(a3)), {'assinada_em': '2026-12-07', 'referencia': MARCA}, pdf_minimo())
            lg3 = historias.lugar('sala', SALA_VIDEO)
            linha3 = holograma.salvar_rascunho(lg3, _Form({'historia': str(h3), 'fato': list(holograma.FATOS_AUTO), 'fatos_equipe': ''}))
            vid = holograma.salvar_video(linha3, lg3, VIDEO.read_bytes(), _Form({'autorizacao': str(a3), 'cor': '#00b140', 'tolerancia': '0.12',
                                                                                'transcricao': TRANSCRICAO_VIDEO}), VIDEO.name)
            linha3 = holograma.guia_por_id(linha3['id'])
            import json
            db.executar("UPDATE holograma_guia SET situacao = 'publicado', publicado = ?, publicado_em = ?, publicado_por = ? WHERE id = ?",
                        (json.dumps({'historia_id': h3, 'fatos': linha3['fatos'], 'video_id': vid}, ensure_ascii=False), db.agora_iso(),
                         'teste', linha3['id']))
        db.fechar()
    return {'h_bloco': h1, 'h_sala': h2, 'autorizacao': aid, 'guia_sala': gid, 'qrs': qrs, 'h_video': h3, 'video': vid}


TRANSCRICAO_VIDEO = 'Demonstração LASI. Formas coloridas sobre fundo verde, no lugar de uma pessoa. O verde sai no celular.'


class _Form(dict):
    """Formulário mínimo (get e getlist) para chamar as funções da equipe sem passar pela tela."""

    def getlist(self, chave):
        v = self.get(chave)
        return v if isinstance(v, list) else ([] if v is None else [v])


def servidor(pasta, porta):
    """Para os testes no navegador: o servidor de produção do pacote B com a planta, mais as histórias e o guia.
    Devolve (processo, endereço)."""
    import os
    import subprocess
    import sys
    import time
    import urllib.request
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    import shutil
    for nome in planta.EXTRATOS:
        if (MVP / 'data' / nome).is_file():
            shutil.copy(MVP / 'data' / nome, pasta / nome)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_', 'ORTOFOTO_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'ADMIN_PASSWORD', 'TRUST_PROXY', 'COOKIE_SECURE')}
    env.update({'AMBIENTE': 'producao', 'SECRET_KEY': 'holograma-e2e-' + 'k' * 52, 'BASE_URL': 'https://mapa.teste.invalid', 'DATA_DIR': str(pasta),
                'HOST': '127.0.0.1', 'PORT': str(porta), 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off', 'WAITRESS_THREADS': '4',
                'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'})
    codigo = ('import sys\nsys.path.insert(0, %r)\nsys.path.insert(0, %r)\nfrom app import create_app\nimport test_holograma_dados as d\n'
              'print(d.semear(create_app({"DATA_DIR": %r, "DB_PATH": %r}), com_video=True))\n') % (
        str(MVP), str(MVP / 'tests'), str(pasta), str(pasta / 'mapa.db'))
    subprocess.run([sys.executable, '-B', '-c', codigo], cwd=MVP, env=env, check=True, capture_output=True)
    senha = pasta.parent / 'senha-holograma.txt'
    senha.write_text(planta.SENHA + '\n', encoding='utf-8')
    subprocess.run([sys.executable, '-B', 'gerenciar.py', 'usuario-criar', '--email', planta.EMAIL, '--nome', MARCA, '--papel', 'admin',
                    '--senha-arquivo', str(senha)], cwd=MVP, env=env, check=True, capture_output=True)
    log = open(pasta.parent / 'servidor-holograma.log', 'wb')
    proc = subprocess.Popen([sys.executable, '-B', 'servir.py'], cwd=MVP, env=env, stdout=log, stderr=subprocess.STDOUT)
    proc.log = log
    base = 'http://localhost:%d' % porta
    for _ in range(160):
        try:
            with urllib.request.urlopen(base + '/saude', timeout=2) as r:
                if r.status == 200:
                    return proc, base
        except OSError:
            if proc.poll() is not None:
                break
            time.sleep(0.25)
    planta.parar_servidor(proc)
    raise RuntimeError('o servidor não subiu: %s' % (pasta.parent / 'servidor-holograma.log').read_text(encoding='utf-8', errors='replace')[-2000:])
