"""Histórias dos lugares (pacote C, Acervo; pedido da equipe LASI de 05/12/2026) e o blueprint do pacote C.

Uma história é de um prédio, de uma sala ou de um ponto do mapa: título, resumo, texto, transcrição, fontes, fotos com
crédito e licença e, quando há, a gravação de uma pessoa (enviada ou gravada no navegador). Sem gravação, o navegador
lê o texto com a própria voz sintética (Web Speech API, pt-BR) e a página diz isso.

Fluxo: rascunho -> em revisão -> publicada (só a coordenação, permissão "publicar" do papel admin). Voz e foto de
pessoa exigem autorização por escrito (Código Civil, art. 20; LGPD, arts. 7, 8, 11 e 14; Lei nº 9.610/1998, arts. 29
e 49, para o texto narrado): o app gera o termo a partir do caso, a equipe registra a assinatura com o termo
digitalizado, e a revogação tira a história do ar e apaga do disco a gravação e as fotos ligadas a ela.

Arquivos: DATA_DIR/acervo/<historias|termos|patrimonio|tmp>, fora de static/, com nome aleatório; tipo conferido pelo
conteúdo (assinatura do arquivo), metadados das fotos removidos (EXIF, GPS), servidos por rota com o tipo gravado e
nosniff. Gravações chegam em partes de até 1 MB (até 15 MB no total), para os limites de 3 MB do app e de 4 MB do
waitress e do proxy continuarem valendo.

O mesmo blueprint ("acervo") leva as rotas da placa 3D (placa3d.py) e do patrimônio (patrimonio.py), para o app.py
registrar o pacote C com uma linha.
"""
import hashlib
import json
import os
import re
import secrets
import struct
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import (Blueprint, Response, abort, current_app, flash, g, jsonify, redirect, render_template, request, send_file,
                   session, url_for)

import auditoria
import cadastro
import config
import contas
import db
import icones
import seguranca

bp = Blueprint('acervo', __name__)

# categorias da auditoria e ícones deste pacote (registrados aqui para não mexer nos módulos de outros pacotes)
auditoria.CATEGORIAS.setdefault('historia', 'Histórias e autorizações')
auditoria.CATEGORIAS.setdefault('patrimonio', 'Patrimônio')
icones.SVG.setdefault('mic', "<path d='M12 19v3'/><path d='M19 10v2a7 7 0 0 1-14 0v-2'/><rect x='9' y='2' width='6' height='13' rx='3'/>")
icones.SVG.setdefault('square', "<rect width='18' height='18' x='3' y='3' rx='2'/>")
icones.SVG.setdefault('volume-2', "<path d='M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z'/><path d='M16 9a5 5 0 0 1 0 6'/><path d='M19.364 18.364a9 9 0 0 0 0-12.728'/>")
icones.SVG.setdefault('image', "<rect width='18' height='18' x='3' y='3' rx='2' ry='2'/><circle cx='9' cy='9' r='2'/><path d='m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21'/>")
icones.SVG.setdefault('package', "<path d='M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z'/><path d='M12 22V12'/><path d='m3.3 7 7.703 4.734a2 2 0 0 0 1.994 0L20.7 7'/><path d='m7.5 4.27 9 5.15'/>")
icones.SVG.setdefault('scan-barcode', "<path d='M3 7V5a2 2 0 0 1 2-2h2'/><path d='M17 3h2a2 2 0 0 1 2 2v2'/><path d='M21 17v2a2 2 0 0 1-2 2h-2'/><path d='M7 21H5a2 2 0 0 1-2-2v-2'/><path d='M8 7v10'/><path d='M12 7v10'/><path d='M17 7v10'/>")
icones.SVG.setdefault('box', "<path d='M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z'/><path d='m3.3 7 8.7 5 8.7-5'/><path d='M12 22V12'/>")
icones.SVG.setdefault('file-signature', "<path d='M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z'/><path d='M14 2v5a1 1 0 0 0 1 1h5'/><path d='M8 18h1'/><path d='M12 18c1-2 2-3 3-3s1 2 2 2'/>")
icones.SVG.setdefault('trash-2', "<path d='M10 11v6'/><path d='M14 11v6'/><path d='M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6'/><path d='M3 6h18'/><path d='M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2'/>")
icones.SVG.setdefault('rotate-ccw', "<path d='M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8'/><path d='M3 3v5h5'/>")
icones.SVG.setdefault('layers', "<path d='M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z'/><path d='M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12'/><path d='M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17'/>")
icones.SVG.setdefault('camera', "<path d='M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z'/><circle cx='12' cy='13' r='3'/>")

SITUACOES = {'rascunho': 'Rascunho', 'revisao': 'Em revisão', 'publicada': 'Publicada', 'retirada': 'Retirada'}
CLASSE_SITUACAO = {'rascunho': '', 'revisao': 'badge-warn', 'publicada': 'badge-ok', 'retirada': 'badge-danger'}
NARRACOES = {'sintetica': 'Voz sintética do navegador', 'gravacao': 'Gravação de uma pessoa'}
LICENCAS = ['Foto da equipe do Mapa do Campus (CC BY 4.0)', 'Cedida pelo autor, com autorização por escrito', 'CC BY 4.0',
            'CC BY-SA 4.0', 'Domínio público']
TIPOS_PEDIDO = {'retirada': 'Quero retirar minha autorização (voz, foto ou nome)', 'correcao': 'Há um erro na história'}
LIMITE = {'titulo': 120, 'resumo': 240, 'texto': 12000, 'transcricao': 20000, 'periodo': 60, 'fontes': 4000,
          'legenda': 200, 'credito': 160, 'licenca': 160, 'nome': 120, 'referencia': 200, 'meio': 200, 'nota': 600}
AUDIO_MAX = 15 * 1024 * 1024
PARTE_MAX = 1024 * 1024
ARQUIVO_MAX = int(2.5 * 1024 * 1024)            # foto e termo digitalizado (cabe nos 3 MB por pedido do app)
GRAVACAO_MAX_MIN = 20
ENVIO_VALIDADE_H = 24
SUBPASTAS = ('historias', 'termos', 'patrimonio', 'tmp')
RE_ARQUIVO = re.compile(r'^[0-9a-f]{32}\.(mp3|m4a|ogg|webm|jpg|png|webp|pdf)$')
RE_TOKEN = re.compile(r'^[A-Za-z0-9_-]{20,64}$')
RE_EMAIL = re.compile(r'^[^@\s]{1,64}@[^@\s]+\.[a-z]{2,}$', re.I)
RE_DADO_PESSOAL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b|\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b')
RE_URL = re.compile(r'^https?://[^\s<>"]{3,500}$')


class ErroAcervo(ValueError):
    """Erro de validação com mensagem em português (vai para a tela)."""


def base():
    return current_app.extensions['repositorio'].atual()


def agora_iso():
    return config.agora().isoformat(timespec='seconds')


def quem():
    return auditoria.quem()[1]


def registrar(acao, detalhe, categoria='historia'):
    auditoria.registrar(acao, detalhe, categoria=categoria)


# =============================================================================================== arquivos do acervo
def pasta(sub):
    """DATA_DIR/acervo/<sub> (criada na hora). Nada daqui é servido por static/."""
    if sub not in SUBPASTAS:
        raise ValueError(sub)
    p = Path(current_app.config.get('ACERVO_DIR') or Path(current_app.config['DATA_DIR']) / 'acervo') / sub
    p.mkdir(parents=True, exist_ok=True)
    return p


def caminho(sub, nome):
    """Caminho de um arquivo do acervo, só para nomes gerados pelo app (sem barra, sem ..)."""
    if not nome or not RE_ARQUIVO.match(nome):
        return None
    p = pasta(sub) / nome
    return p if p.parent == pasta(sub) else None


def guardar(sub, dados, ext):
    """Grava os bytes com nome aleatório (escrita atômica). Devolve o nome."""
    nome = '%s.%s' % (secrets.token_hex(16), ext)
    destino = pasta(sub) / nome
    temporario = destino.with_name(destino.name + '.parte')
    with open(temporario, 'wb') as f:
        f.write(dados)
    os.replace(temporario, destino)
    return nome


def apagar_arquivo(sub, nome):
    import time
    p = caminho(sub, nome)
    if p is None or not p.is_file():
        return False
    for _ in range(5):
        try:
            p.unlink()
            return True
        except PermissionError:
            # Windows: o arquivo pode estar aberto por um instante (envio em andamento, antivírus, indexador)
            time.sleep(0.1)
    # continua aberto: o conteúdo some agora (arquivo zerado) e o arquivo vazio sai na próxima limpeza (limpar_orfaos)
    try:
        with open(p, 'r+b') as f:
            f.truncate(0)
    except OSError:
        current_app.logger.warning('acervo: não foi possível apagar nem zerar %s/%s agora; sai em limpar_orfaos', sub, nome)
    return True


def limpar_orfaos(idade_min=60):
    """Apaga arquivos do acervo que nenhuma linha do banco usa (ex.: zerados numa revogação), com mais de idade_min minutos."""
    import time
    usados = {'historias': {r['arquivo'] for r in db.todos('SELECT arquivo FROM historia_midia WHERE apagado_em IS NULL')},
              'termos': {r['termo_arquivo'] for r in db.todos('SELECT termo_arquivo FROM historia_autorizacao WHERE termo_arquivo IS NOT NULL')},
              'patrimonio': {r['arquivo'] for r in db.todos('SELECT arquivo FROM patrimonio_foto')}}
    corte = time.time() - idade_min * 60
    apagados = 0
    for sub, nomes in usados.items():
        for arq in pasta(sub).iterdir():
            if arq.is_file() and arq.name not in nomes and arq.stat().st_mtime < corte:
                try:
                    arq.unlink()
                    apagados += 1
                except OSError:
                    continue
    return apagados


def tipo_audio(d):
    """(mime, extensão) pelo conteúdo: MP3 (ID3 ou quadro MPEG), M4A (ftyp), Ogg ou WebM. None se não for áudio aceito."""
    if len(d) < 12:
        return None
    if d[:3] == b'ID3':
        return 'audio/mpeg', 'mp3'
    if d[0] == 0xFF and (d[1] & 0xE0) == 0xE0 and (d[1] & 0x18) != 0x08 and (d[1] & 0x06) != 0:
        return 'audio/mpeg', 'mp3'
    if d[4:8] == b'ftyp' and d[8:12] in (b'M4A ', b'M4B ', b'mp41', b'mp42', b'isom', b'iso2', b'iso5', b'iso6', b'dash', b'3gp4',
                                         b'3gp5', b'3gp6', b'MSNV'):
        return 'audio/mp4', 'm4a'
    if d[:4] == b'OggS':
        return 'audio/ogg', 'ogg'
    if d[:4] == b'\x1a\x45\xdf\xa3' and b'webm' in d[:64]:
        return 'audio/webm', 'webm'
    return None


def tipo_imagem(d):
    """(mime, extensão, largura, altura) pelo conteúdo: JPEG, PNG ou WebP. None se não for imagem aceita."""
    if d[:3] == b'\xff\xd8\xff':
        w, h = _tamanho_jpeg(d)
        return 'image/jpeg', 'jpg', w, h
    if d[:8] == b'\x89PNG\r\n\x1a\n' and len(d) >= 24 and d[12:16] == b'IHDR':
        w, h = struct.unpack('>II', d[16:24])
        return 'image/png', 'png', w, h
    if d[:4] == b'RIFF' and d[8:12] == b'WEBP':
        w, h = _tamanho_webp(d)
        return 'image/webp', 'webp', w, h
    return None


def tipo_termo(d):
    """Termo digitalizado: PDF ou foto da folha assinada."""
    if d[:5] == b'%PDF-':
        return 'application/pdf', 'pdf'
    t = tipo_imagem(d)
    return (t[0], t[1]) if t else None


def _tamanho_jpeg(d):
    i = 2
    while i + 9 < len(d):
        if d[i] != 0xFF:
            i += 1
            continue
        marca = d[i + 1]
        if marca in (0xD8, 0x01) or 0xD0 <= marca <= 0xD7 or marca == 0xFF:
            i += 1 if marca == 0xFF else 2
            continue
        tamanho = struct.unpack('>H', d[i + 2:i + 4])[0]
        if marca in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack('>HH', d[i + 5:i + 9])
            return w, h
        if marca == 0xDA:
            break
        i += 2 + tamanho
    return None, None


def _tamanho_webp(d):
    try:
        bloco = d[12:16]
        if bloco == b'VP8 ':
            w, h = struct.unpack('<HH', d[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if bloco == b'VP8L':
            b = d[21:25]
            w = 1 + (((b[1] & 0x3F) << 8) | b[0])
            h = 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
            return w, h
        if bloco == b'VP8X':
            w = 1 + int.from_bytes(d[24:27], 'little')
            h = 1 + int.from_bytes(d[27:30], 'little')
            return w, h
    except (struct.error, IndexError):
        pass
    return None, None


def sem_metadados(d, mime):
    """Tira EXIF (inclusive GPS), XMP, IPTC e comentários das fotos. O resto do arquivo fica igual."""
    if mime == 'image/jpeg':
        return _jpeg_sem_metadados(d)
    if mime == 'image/png':
        return _png_sem_metadados(d)
    if mime == 'image/webp':
        return _webp_sem_metadados(d)
    return d


def _jpeg_sem_metadados(d):
    saida = bytearray(d[:2])
    i = 2
    while i + 4 <= len(d):
        if d[i] != 0xFF:
            return bytes(d)                       # estrutura inesperada: não mexe
        marca = d[i + 1]
        if marca == 0xFF:
            i += 1
            continue
        if marca == 0xDA:                         # início dos dados da imagem: copia o resto como está
            saida += d[i:]
            return bytes(saida)
        tamanho = struct.unpack('>H', d[i + 2:i + 4])[0]
        segmento = d[i:i + 2 + tamanho]
        if not (marca == 0xE1 or marca == 0xED or marca == 0xFE):   # APP1 (EXIF, XMP), APP13 (IPTC), COM
            saida += segmento
        i += 2 + tamanho
    return bytes(d)


def _png_sem_metadados(d):
    saida = bytearray(d[:8])
    i = 8
    while i + 12 <= len(d):
        tamanho = struct.unpack('>I', d[i:i + 4])[0]
        tipo = d[i + 4:i + 8]
        bloco = d[i:i + 12 + tamanho]
        if tipo not in (b'tEXt', b'zTXt', b'iTXt', b'eXIf', b'tIME'):
            saida += bloco
        i += 12 + tamanho
        if tipo == b'IEND':
            break
    return bytes(saida)


def _webp_sem_metadados(d):
    saida = bytearray()
    i = 12
    while i + 8 <= len(d):
        tipo = d[i:i + 4]
        tamanho = struct.unpack('<I', d[i + 4:i + 8])[0]
        bloco = bytearray(d[i:i + 8 + tamanho + (tamanho & 1)])
        if tipo == b'VP8X' and len(bloco) > 8:
            bloco[8] &= ~0x0C & 0xFF               # desliga os bits de EXIF e XMP
        if tipo not in (b'EXIF', b'XMP '):
            saida += bloco
        i += 8 + tamanho + (tamanho & 1)
    return b'RIFF' + struct.pack('<I', len(saida) + 4) + b'WEBP' + bytes(saida)


def servir(sub, nome, mime, download, privado):
    """Envia um arquivo do acervo com o tipo gravado, nosniff, Range (para o áudio no Safari) e sem cache compartilhado."""
    p = caminho(sub, nome)
    if p is None or not p.is_file():
        abort(404)
    resp = send_file(p, mimetype=mime, conditional=True, etag=True, max_age=0, download_name=download,
                     as_attachment=privado and not mime.startswith(('image/', 'audio/')))
    resp.headers['Cache-Control'] = 'private, no-store' if privado else 'no-cache'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    resp.headers['Content-Security-Policy'] = "default-src 'none'; sandbox"
    return resp


def politicas(resp, microfone=False, midia=False):
    """CSP e Permissions-Policy por rota: microfone só no gravador; media-src 'self' blob: onde há áudio."""
    if microfone:
        resp.headers['Permissions-Policy'] = 'geolocation=(), camera=(), microphone=(self), payment=(), usb=()'
    seguranca.cabecalhos(resp)
    if midia:
        csp = resp.headers.get('Content-Security-Policy', '')
        if 'media-src' not in csp:
            resp.headers['Content-Security-Policy'] = csp + "; media-src 'self' blob:"
    return resp


# =============================================================================================== lugares
def lugar(tipo, chave):
    """O lugar de uma história: {'tipo', 'chave', 'nome', 'url', 'predio' (Local ou None), 'publico'} ou None."""
    b = base()
    if tipo == 'local':
        l = b.local(chave)
        if l is None:
            return None
        return {'tipo': 'local', 'chave': l.chave, 'nome': l.nome, 'url': url_for('publico.local', chave=l.chave), 'predio': l,
                'publico': l.chave not in cadastro.locais_ocultos(), 'tipo_nome': 'Prédio'}
    if tipo == 'sala':
        s = cadastro.sala(b, chave)
        if s is None:
            return None
        return {'tipo': 'sala', 'chave': s['chave'], 'nome': s['titulo'], 'url': url_for('publico.sala', chave=s['chave']),
                'predio': s['local'], 'publico': s['publica'], 'tipo_nome': cadastro.TIPOS.get(s['tipo'], {}).get('nome', 'Sala')}
    if tipo == 'ponto':
        p = next((x for x in b.pontos if x['osm'] == chave), None)
        if p is None:
            return None
        from base import TIPOS_PONTO
        from publico import local_mais_perto
        perto = local_mais_perto(b, p['lonlat'])
        nome = p.get('nome') or TIPOS_PONTO.get(p['tipo'], 'Ponto')
        if perto is not None and not p.get('nome'):
            nome = '%s perto de %s' % (nome, perto.nome)
        return {'tipo': 'ponto', 'chave': p['osm'], 'nome': nome, 'url': url_for('publico.mapa', ponto=p['osm']), 'predio': perto,
                'publico': True, 'tipo_nome': 'Ponto do mapa'}
    return None


def opcoes_lugares():
    """Prédios com nome, salas públicas e pontos do mapa, para o campo "lugar" da história."""
    b = base()
    ocultos = cadastro.locais_ocultos()
    locais = [('local:%s' % l.chave, l.nome) for l in b.locais_ordenados()
              if not l.sem_nome and l.chave not in ocultos and l.tipo != 'estacionamento']
    salas = sorted([('sala:%s' % s['chave'], s['titulo']) for s in cadastro.salas(b, so_publicas=True)], key=lambda x: x[1].lower())
    pontos = []
    for p in b.pontos:
        lg = lugar('ponto', p['osm'])
        if lg:
            pontos.append(('ponto:%s' % p['osm'], lg['nome']))
    return {'Prédios': locais, 'Salas e espaços': salas, 'Pontos do mapa': pontos}


def links_lugar(predio):
    """Ver em 3D (pacote A) e planta interna (pacote B), só quando essas rotas existem neste app."""
    if predio is None:
        return []
    saida = []
    funcoes = current_app.view_functions
    if 'vista.vista' in funcoes:                     # o pacote A abre o prédio pelo endereço /vista#predio=<chave>
        saida.append({'rotulo': 'Ver em 3D', 'url': url_for('vista.vista') + '#predio=' + predio.chave, 'icone': 'box'})
    if 'interior.ver' in funcoes:
        saida.append({'rotulo': 'Planta do prédio', 'url': url_for('interior.ver', chave=predio.chave), 'icone': 'layers'})
    return saida


# =============================================================================================== consultas
def _h(linha):
    if linha is None:
        return None
    h = dict(linha)
    try:
        h['fontes'] = json.loads(h.get('fontes') or '[]')
    except ValueError:
        h['fontes'] = []
    return h


def historia(hid):
    return _h(db.um('SELECT * FROM historia WHERE id = ?', (hid,)))


def midias(hid, tipo=None, incluir_apagadas=False):
    sql = 'SELECT * FROM historia_midia WHERE historia_id = ?'
    params = [hid]
    if tipo:
        sql += ' AND tipo = ?'
        params.append(tipo)
    if not incluir_apagadas:
        sql += ' AND apagado_em IS NULL'
    lista = [dict(r) for r in db.todos(sql + ' ORDER BY ordem, id', params)]
    for m in lista:
        m['autorizacoes'] = [dict(r) for r in db.todos(
            'SELECT a.* FROM historia_autorizacao a JOIN historia_midia_autorizacao x ON x.autorizacao_id = a.id '
            'WHERE x.midia_id = ? ORDER BY a.id', (m['id'],))]
    return lista


def autorizacoes(hid):
    return [dict(r) for r in db.todos('SELECT * FROM historia_autorizacao WHERE historia_id = ? ORDER BY id', (hid,))]


def autorizacao(aid):
    r = db.um('SELECT * FROM historia_autorizacao WHERE id = ?', (aid,))
    return dict(r) if r else None


def audio(hid):
    lista = midias(hid, 'audio')
    return lista[-1] if lista else None


def narrador(h, gravacao=None):
    """Como a página diz quem conta a história."""
    if gravacao is None:
        return {'tipo': 'sintetica', 'rotulo': 'Voz sintética do navegador', 'nome': ''}
    assinadas = [a for a in gravacao['autorizacoes'] if a['situacao'] == 'assinada' and a['usa_voz']]
    if assinadas:
        a = assinadas[0]
        nome = a['pessoa_nome'] if a['usa_nome'] else 'Pessoa entrevistada (nome não divulgado)'
        return {'tipo': 'pessoa', 'rotulo': 'Contada por %s' % nome, 'nome': nome}
    return {'tipo': 'pessoa', 'rotulo': 'Gravação sem autorização assinada', 'nome': ''}


def frases(texto):
    """Divide o texto em frases (para a voz sintética ler uma a uma e a página marcar a frase lida)."""
    saida = []
    for paragrafo in re.split(r'\n\s*\n|\r\n\s*\r\n', (texto or '').strip()):
        paragrafo = ' '.join(paragrafo.split())
        if not paragrafo:
            continue
        partes = re.split(r'(?<=[.!?…])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9"“(])', paragrafo)
        saida.append([p for p in partes if p.strip()])
    return saida


def para_pagina(h, com_texto=True):
    """Tudo que a página pública e o tocador precisam."""
    lg = lugar(h['alvo_tipo'], h['alvo_chave'])
    gravacao = audio(h['id'])
    fotos = midias(h['id'], 'foto')
    leitura = h['transcricao'] if gravacao else h['texto']
    return {
        'h': h, 'lugar': lg, 'audio': gravacao, 'fotos': fotos, 'capa': fotos[0] if fotos else None,
        'narrador': narrador(h, gravacao), 'frases': frases(leitura) if com_texto else [],
        'texto_frases': frases(h['texto']) if (com_texto and gravacao and h['texto']) else [],
        'links': links_lugar(lg['predio']) if lg else [],
        'minutos': max(1, round(len((leitura or '').split()) / 150)),
    }


def publicadas(tipo=None, chave=None):
    sql = "SELECT * FROM historia WHERE situacao = 'publicada'"
    params = []
    if tipo:
        sql += ' AND alvo_tipo = ? AND alvo_chave = ?'
        params += [tipo, chave]
    lista = []
    for linha in db.todos(sql + ' ORDER BY publicado_em DESC, id DESC', params):
        h = _h(linha)
        lg = lugar(h['alvo_tipo'], h['alvo_chave'])
        if lg and lg['publico']:
            lista.append(h)
    return lista


def do_lugar(tipo, chave, incluir_salas=False):
    """Histórias publicadas do lugar (no prédio, também as das salas dele), prontas para a página."""
    lista = publicadas(tipo, chave)
    if tipo == 'local' and incluir_salas:
        salas = {s['chave'] for s in cadastro.salas_do_local(base(), chave)}
        lista += [h for h in publicadas() if h['alvo_tipo'] == 'sala' and h['alvo_chave'] in salas]
    return [para_pagina(h) for h in lista]


# =============================================================================================== validação e fluxo
def _texto(valor, campo, minimo=0, obrigatorio=False, nome=''):
    t = (valor or '').replace('\r\n', '\n').strip()
    if campo in ('titulo', 'resumo', 'periodo', 'legenda', 'credito', 'licenca', 'nome', 'referencia', 'meio'):
        t = ' '.join(t.split())
    if obrigatorio and len(t) < max(1, minimo):
        raise ErroAcervo('Preencha %s%s.' % (nome or campo, (' (pelo menos %d caracteres)' % minimo) if minimo > 1 else ''))
    if len(t) > LIMITE[campo]:
        raise ErroAcervo('%s: use no máximo %d caracteres.' % ((nome or campo).capitalize(), LIMITE[campo]))
    return t


def ler_fontes(texto):
    """Uma fonte por linha: "título | endereço | data de acesso". O endereço e a data são opcionais."""
    fontes = []
    for n, linha in enumerate((texto or '').splitlines(), 1):
        linha = linha.strip()
        if not linha:
            continue
        partes = [p.strip() for p in linha.split('|')]
        titulo = partes[0][:300]
        url = partes[1] if len(partes) > 1 else ''
        acesso = partes[2] if len(partes) > 2 else ''
        if url and not RE_URL.match(url):
            raise ErroAcervo('Fonte da linha %d: o endereço precisa começar com http:// ou https://.' % n)
        if acesso:
            acesso = _data(acesso, 'Fonte da linha %d: data de acesso' % n)
        if not titulo:
            raise ErroAcervo('Fonte da linha %d: escreva o título antes do endereço.' % n)
        fontes.append({'titulo': titulo, 'url': url, 'acesso': acesso})
    if len(fontes) > 20:
        raise ErroAcervo('Use no máximo 20 fontes.')
    return fontes


def fontes_texto(fontes):
    linhas = []
    for f in fontes or []:
        partes = [f.get('titulo', '')]
        if f.get('url') or f.get('acesso'):
            partes.append(f.get('url', ''))
        if f.get('acesso'):
            partes.append(date.fromisoformat(f['acesso']).strftime('%d/%m/%Y'))
        linhas.append(' | '.join(partes))
    return '\n'.join(linhas)


def _data(valor, nome, futuro=False):
    valor = (valor or '').strip()
    d = None
    for formato in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            d = datetime.strptime(valor, formato).date()
            break
        except ValueError:
            continue
    if d is None:
        raise ErroAcervo('%s: use o formato DD/MM/AAAA.' % nome)
    if not futuro and d > config.hoje():
        raise ErroAcervo('%s não pode ser no futuro.' % nome)
    return d.isoformat()


def pendencias(h):
    """O que falta para enviar à revisão ou publicar (lista vazia = pode)."""
    falta = []
    lg = lugar(h['alvo_tipo'], h['alvo_chave'])
    if lg is None:
        falta.append('O lugar desta história não existe mais no mapa: escolha outro.')
    elif not lg['publico']:
        falta.append('O lugar desta história está fora do mapa público (lista de exclusões ou espaço restrito).')
    if len(h['titulo'] or '') < 3:
        falta.append('Escreva o título.')
    if len(h['resumo'] or '') < 10:
        falta.append('Escreva o resumo (uma ou duas frases que aparecem no topo).')
    gravacao = audio(h['id'])
    if h['narracao'] == 'gravacao' and gravacao is None:
        falta.append('Falta a gravação (ou escolha "voz sintética do navegador").')
    if gravacao is not None:
        if len(h['transcricao'] or '') < 20:
            falta.append('Escreva a transcrição da gravação (toda gravação tem transcrição).')
        ok = [a for a in gravacao['autorizacoes'] if a['situacao'] == 'assinada' and a['usa_voz'] and a['usa_texto']]
        if not ok:
            falta.append('A gravação precisa de uma autorização assinada de quem narra, com voz e texto narrado.')
    elif len(h['texto'] or '') < 20:
        falta.append('Escreva o texto da história (é o que a voz sintética lê).')
    for f in midias(h['id'], 'foto'):
        rotulo = f['legenda'] or 'sem legenda'
        if not (f['legenda'] and f['credito'] and f['licenca']):
            falta.append('Foto "%s": preencha legenda, crédito e licença.' % rotulo)
        if f['com_pessoas'] and not [a for a in f['autorizacoes'] if a['situacao'] == 'assinada' and a['usa_imagem']]:
            falta.append('Foto "%s": aparece pessoa e falta a autorização assinada de imagem.' % rotulo)
    if not h['fontes'] and gravacao is None:
        falta.append('Cite pelo menos uma fonte (o texto precisa dizer de onde veio).')
    if h['origem'] == 'fonte_publica' and not any(f.get('url') for f in h['fontes']):
        falta.append('História de fonte pública: pelo menos uma fonte com endereço.')
    return falta


def criar(alvo_tipo, alvo_chave, titulo):
    lg = lugar(alvo_tipo, alvo_chave)
    if lg is None:
        raise ErroAcervo('Escolha o lugar da história na lista.')
    titulo = _texto(titulo, 'titulo', 3, True, 'o título')
    agora = agora_iso()
    cur = db.executar('INSERT INTO historia (alvo_tipo, alvo_chave, titulo, criado_em, criado_por, atualizado_em, atualizado_por) '
                      'VALUES (?, ?, ?, ?, ?, ?, ?)', (lg['tipo'], lg['chave'], titulo, agora, quem(), agora, quem()))
    hid = cur.lastrowid
    registrar('história criada', 'história #%d: %s (%s)' % (hid, titulo, lg['nome']))
    return hid


def salvar_texto(h, form):
    if h['situacao'] == 'publicada':
        raise ErroAcervo('A história está publicada. Para mudar o texto, retire do ar; depois a coordenação publica de novo.')
    alvo = (form.get('lugar') or '').partition(':')
    lg = lugar(alvo[0], alvo[2]) if alvo[2] else lugar(h['alvo_tipo'], h['alvo_chave'])
    if lg is None:
        raise ErroAcervo('Escolha o lugar da história na lista.')
    dados = {
        'titulo': _texto(form.get('titulo'), 'titulo', 3, True, 'o título'),
        'resumo': _texto(form.get('resumo'), 'resumo', nome='o resumo'),
        'texto': _texto(form.get('texto'), 'texto', nome='o texto'),
        'transcricao': _texto(form.get('transcricao'), 'transcricao', nome='a transcrição'),
        'periodo': _texto(form.get('periodo'), 'periodo', nome='o período'),
        'fontes': json.dumps(ler_fontes(form.get('fontes')), ensure_ascii=False),
        'narracao': form.get('narracao') if form.get('narracao') in NARRACOES else 'sintetica',
    }
    db.executar('UPDATE historia SET alvo_tipo = ?, alvo_chave = ?, titulo = ?, resumo = ?, texto = ?, transcricao = ?, periodo = ?, '
                'fontes = ?, narracao = ?, atualizado_em = ?, atualizado_por = ? WHERE id = ?',
                (lg['tipo'], lg['chave'], dados['titulo'], dados['resumo'], dados['texto'], dados['transcricao'], dados['periodo'],
                 dados['fontes'], dados['narracao'], agora_iso(), quem(), h['id']))
    registrar('história editada', 'história #%d: %s' % (h['id'], dados['titulo']))


ACOES = {
    # ação: (de, para, permissão, precisa conferir as pendências, precisa nota)
    'enviar': (('rascunho',), 'revisao', 'editar', True, False),
    'publicar': (('revisao',), 'publicada', 'publicar', True, False),
    'devolver': (('revisao',), 'rascunho', 'publicar', False, True),
    'retirar': (('publicada', 'revisao'), 'retirada', 'editar', False, True),
    'reabrir': (('retirada',), 'rascunho', 'editar', False, False),
}


def mudar_situacao(h, acao, nota=''):
    if acao not in ACOES:
        raise ErroAcervo('Ação desconhecida.')
    de, para, permissao, conferir, com_nota = ACOES[acao]
    if not seguranca.pode(permissao):
        abort(403, description='papel')
    if h['situacao'] not in de:
        raise ErroAcervo('Esta ação não vale para uma história "%s".' % SITUACOES[h['situacao']].lower())
    nota = _texto(nota, 'nota', nome='a nota')
    if com_nota and len(nota) < 5:
        raise ErroAcervo('Escreva o motivo (pelo menos 5 caracteres).')
    if conferir:
        falta = pendencias(h)
        if falta:
            raise ErroAcervo('Ainda falta: ' + ' '.join(falta))
    agora = agora_iso()
    if acao == 'enviar':
        db.executar("UPDATE historia SET situacao = 'revisao', enviado_em = ?, nota_revisao = '', atualizado_em = ?, atualizado_por = ? "
                    'WHERE id = ?', (agora, agora, quem(), h['id']))
    elif acao == 'publicar':
        db.executar("UPDATE historia SET situacao = 'publicada', publicado_em = ?, publicado_por = ?, motivo_retirada = '', "
                    'atualizado_em = ? WHERE id = ?', (agora, quem(), agora, h['id']))
    elif acao == 'devolver':
        db.executar("UPDATE historia SET situacao = 'rascunho', nota_revisao = ?, atualizado_em = ?, atualizado_por = ? WHERE id = ?",
                    (nota, agora, quem(), h['id']))
    elif acao == 'retirar':
        db.executar("UPDATE historia SET situacao = 'retirada', motivo_retirada = ?, retirado_em = ?, atualizado_em = ?, "
                    'atualizado_por = ? WHERE id = ?', (nota, agora, agora, quem(), h['id']))
    else:
        db.executar("UPDATE historia SET situacao = 'rascunho', atualizado_em = ?, atualizado_por = ? WHERE id = ?",
                    (agora, quem(), h['id']))
    registrar('história: %s' % {'enviar': 'enviada para revisão', 'publicar': 'publicada', 'devolver': 'devolvida para ajuste',
                                 'retirar': 'retirada do ar', 'reabrir': 'reaberta como rascunho'}[acao],
              'história #%d: %s%s' % (h['id'], h['titulo'], (' (%s)' % nota) if nota else ''))
    return para


# =============================================================================================== mídia
def _ligar(mid, autorizacoes_ids, hid, campo):
    validas = []
    for aid in autorizacoes_ids:
        try:
            a = autorizacao(int(aid))
        except (TypeError, ValueError):
            continue
        if a and a['historia_id'] == hid and a['situacao'] != 'revogada' and a[campo]:
            validas.append(a['id'])
    db.executar('DELETE FROM historia_midia_autorizacao WHERE midia_id = ?', (mid,))
    for aid in validas:
        db.executar('INSERT OR IGNORE INTO historia_midia_autorizacao (midia_id, autorizacao_id) VALUES (?, ?)', (mid, aid))
    return validas


def salvar_audio(h, dados, nome_original='', duracao=None, no_navegador=False, autorizacao_id=None):
    """Valida pelo conteúdo e guarda a gravação (uma por história: a nova substitui a anterior)."""
    if h['situacao'] == 'publicada':
        raise ErroAcervo('A história está publicada. Retire do ar antes de trocar a gravação.')
    if len(dados) > AUDIO_MAX:
        raise ErroAcervo('A gravação passa de 15 MB.')
    tipo = tipo_audio(dados)
    if tipo is None:
        raise ErroAcervo('O arquivo não é MP3, M4A, Ogg ou WebM (conferimos o conteúdo, não só o nome).')
    mime, ext = tipo
    nome = guardar('historias', dados, ext)
    for antiga in midias(h['id'], 'audio'):
        _apagar_midia(antiga, 'substituída por uma gravação nova')
    try:
        duracao = float(duracao) if duracao not in (None, '') else None
    except (TypeError, ValueError):
        duracao = None
    if duracao is not None and not (0 < duracao < GRAVACAO_MAX_MIN * 60 * 3):
        duracao = None
    cur = db.executar('INSERT INTO historia_midia (historia_id, tipo, arquivo, mime, bytes, sha256, duracao_s, gravado_no_navegador, '
                      'criado_em, criado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                      (h['id'], 'audio', nome, mime, len(dados), hashlib.sha256(dados).hexdigest(), duracao, 1 if no_navegador else 0,
                       agora_iso(), quem()))
    if autorizacao_id:
        _ligar(cur.lastrowid, [autorizacao_id], h['id'], 'usa_voz')
    db.executar("UPDATE historia SET narracao = 'gravacao', atualizado_em = ?, atualizado_por = ? WHERE id = ?", (agora_iso(), quem(), h['id']))
    registrar('gravação enviada', 'história #%d: %s, %s (%s)' % (h['id'], mime, _tamanho(len(dados)),
                                                                 'gravada no navegador' if no_navegador else (nome_original or 'arquivo')[:80]))
    return cur.lastrowid


def salvar_foto(h, dados, form):
    if h['situacao'] == 'publicada':
        raise ErroAcervo('A história está publicada. Retire do ar antes de mudar as fotos.')
    if not dados:
        raise ErroAcervo('Escolha a foto.')
    if len(dados) > ARQUIVO_MAX:
        raise ErroAcervo('A foto passa de 2,5 MB. Com o JavaScript ligado o navegador reduz a foto antes de enviar.')
    tipo = tipo_imagem(dados)
    if tipo is None:
        raise ErroAcervo('A foto precisa ser JPEG, PNG ou WebP (conferimos o conteúdo, não só o nome).')
    legenda = _texto(form.get('legenda'), 'legenda', 3, True, 'a legenda (o que a foto mostra)')
    credito = _texto(form.get('credito'), 'credito', 2, True, 'o crédito (quem fez a foto ou de que acervo ela é)')
    licenca = _texto(form.get('licenca_outra') or form.get('licenca'), 'licenca', 2, True, 'a licença')
    com_pessoas = form.get('com_pessoas') == '1'
    mime, ext, largura, altura = tipo
    limpo = sem_metadados(dados, mime)
    nome = guardar('historias', limpo, ext)
    ordem = (db.um('SELECT COALESCE(MAX(ordem), 0) AS n FROM historia_midia WHERE historia_id = ?', (h['id'],))['n'] or 0) + 1
    cur = db.executar('INSERT INTO historia_midia (historia_id, tipo, arquivo, mime, bytes, sha256, largura_px, altura_px, legenda, credito, '
                      'licenca, com_pessoas, ordem, criado_em, criado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                      (h['id'], 'foto', nome, mime, len(limpo), hashlib.sha256(limpo).hexdigest(), largura, altura, legenda, credito,
                       licenca, 1 if com_pessoas else 0, ordem, agora_iso(), quem()))
    if com_pessoas:
        _ligar(cur.lastrowid, form.getlist('autorizacoes'), h['id'], 'usa_imagem')
    registrar('foto enviada', 'história #%d: %s (%s, %s)' % (h['id'], legenda, mime, _tamanho(len(limpo))))
    return cur.lastrowid


def _apagar_midia(m, motivo):
    apagar_arquivo('historias', m['arquivo'])
    db.executar('UPDATE historia_midia SET apagado_em = ?, motivo_apagado = ? WHERE id = ?', (agora_iso(), motivo[:200], m['id']))


def apagar_midia(h, mid):
    m = db.um('SELECT * FROM historia_midia WHERE id = ? AND historia_id = ? AND apagado_em IS NULL', (mid, h['id']))
    if m is None:
        abort(404)
    if h['situacao'] == 'publicada':
        raise ErroAcervo('A história está publicada. Retire do ar antes de apagar arquivos.')
    _apagar_midia(dict(m), 'apagada pela equipe')
    if m['tipo'] == 'audio':
        db.executar("UPDATE historia SET narracao = 'sintetica', atualizado_em = ? WHERE id = ?", (agora_iso(), h['id']))
    registrar('arquivo da história apagado', 'história #%d: %s %s' % (h['id'], m['tipo'], m['legenda'] or ''))


def _tamanho(n):
    return ('%.1f MB' % (n / 1024 / 1024)).replace('.', ',') if n >= 1024 * 1024 else '%d KB' % max(1, round(n / 1024))


# =============================================================================================== envio em partes
def _limpar_envios():
    """Envios em partes abandonados (mais de 24 h), importações de CSV não concluídas e arquivos órfãos."""
    import time
    corte = (config.agora() - timedelta(hours=ENVIO_VALIDADE_H)).isoformat(timespec='seconds')
    for r in db.todos('SELECT token FROM acervo_envio WHERE criado_em < ?', (corte,)):
        (pasta('tmp') / ('%s.parte' % r['token'])).unlink(missing_ok=True)
    db.executar('DELETE FROM acervo_envio WHERE criado_em < ?', (corte,))
    velho = time.time() - ENVIO_VALIDADE_H * 3600
    for arq in pasta('tmp').glob('importacao-*.json'):
        if arq.stat().st_mtime < velho:
            arq.unlink(missing_ok=True)
    limpar_orfaos()


def iniciar_envio(h, total, nome_original='', duracao=None, no_navegador=False, autorizacao_id=None):
    if h['situacao'] == 'publicada':
        raise ErroAcervo('A história está publicada. Retire do ar antes de trocar a gravação.')
    _limpar_envios()
    try:
        total = int(total)
    except (TypeError, ValueError):
        raise ErroAcervo('Tamanho do arquivo inválido.') from None
    if total <= 0 or total > AUDIO_MAX:
        raise ErroAcervo('A gravação precisa ter até 15 MB.')
    token = secrets.token_urlsafe(24)
    (pasta('tmp') / ('%s.parte' % token)).write_bytes(b'')
    try:
        duracao = float(duracao) if duracao not in (None, '') else None
    except (TypeError, ValueError):
        duracao = None
    try:
        autorizacao_id = int(autorizacao_id) if autorizacao_id else None
    except (TypeError, ValueError):
        autorizacao_id = None
    db.executar('INSERT INTO acervo_envio (token, historia_id, total, nome_original, duracao_s, gravado_no_navegador, autorizacao_id, '
                'criado_em, criado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (token, h['id'], total, (nome_original or '')[:120], duracao, 1 if no_navegador else 0, autorizacao_id, agora_iso(), quem()))
    return token


def _envio(h, token):
    if not RE_TOKEN.match(token or ''):
        abort(404)
    e = db.um('SELECT * FROM acervo_envio WHERE token = ? AND historia_id = ?', (token, h['id']))
    if e is None or e['criado_por'] != quem():
        abort(404)
    return dict(e)


def receber_parte(h, token, n, dados):
    e = _envio(h, token)
    if n == e['partes'] - 1:
        return e['recebido']                      # a resposta da parte anterior se perdeu e o navegador mandou de novo
    if n != e['partes']:
        raise ErroAcervo('Parte fora de ordem (esperava a parte %d).' % e['partes'])
    if not dados or len(dados) > PARTE_MAX:
        raise ErroAcervo('Cada parte precisa ter até 1 MB.')
    if e['recebido'] + len(dados) > e['total']:
        raise ErroAcervo('O arquivo passou do tamanho informado.')
    if n == 0 and tipo_audio(dados[:64]) is None:
        raise ErroAcervo('O arquivo não é MP3, M4A, Ogg ou WebM (conferimos o conteúdo, não só o nome).')
    with open(pasta('tmp') / ('%s.parte' % token), 'ab') as f:
        f.write(dados)
    db.executar('UPDATE acervo_envio SET recebido = recebido + ?, partes = partes + 1 WHERE token = ?', (len(dados), token))
    return e['recebido'] + len(dados)


def concluir_envio(h, token):
    e = _envio(h, token)
    arquivo = pasta('tmp') / ('%s.parte' % token)
    try:
        if e['recebido'] != e['total'] or not arquivo.is_file():
            raise ErroAcervo('O envio não terminou: faltam %d bytes.' % (e['total'] - e['recebido']))
        dados = arquivo.read_bytes()
        mid = salvar_audio(h, dados, e['nome_original'], e['duracao_s'], bool(e['gravado_no_navegador']), e['autorizacao_id'])
    finally:
        arquivo.unlink(missing_ok=True)
        db.executar('DELETE FROM acervo_envio WHERE token = ?', (token,))
    return mid


# =============================================================================================== autorizações
def criar_autorizacao(h, form):
    nome = _texto(form.get('pessoa_nome'), 'nome', 3, True, 'o nome completo de quem autoriza')
    menor = form.get('menor_de_idade') == '1'
    responsavel = _texto(form.get('responsavel_nome'), 'nome', nome='o nome do responsável legal')
    if menor and len(responsavel) < 3:
        raise ErroAcervo('Pessoa com menos de 18 anos: escreva o nome do responsável legal que assina (LGPD, art. 14).')
    usos = {k: 1 if form.get(k) == '1' else 0 for k in ('usa_voz', 'usa_imagem', 'usa_texto', 'usa_nome')}
    if not (usos['usa_voz'] or usos['usa_imagem'] or usos['usa_texto']):
        raise ErroAcervo('Marque o que a pessoa autoriza: voz, imagem ou texto narrado.')
    contato = (form.get('contato') or '').strip()[:120]
    cur = db.executar('INSERT INTO historia_autorizacao (historia_id, pessoa_nome, menor_de_idade, responsavel_nome, contato, usa_voz, '
                      'usa_imagem, usa_texto, usa_nome, dados_sensiveis, criado_em, criado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                      (h['id'], nome, 1 if menor else 0, responsavel if menor else '', contato, usos['usa_voz'], usos['usa_imagem'],
                       usos['usa_texto'], usos['usa_nome'], 1 if form.get('dados_sensiveis') == '1' else 0, agora_iso(), quem()))
    registrar('autorização criada (termo gerado)', 'história #%d: autorização #%d' % (h['id'], cur.lastrowid))
    return cur.lastrowid


def assinar(a, form, dados):
    if a['situacao'] == 'revogada':
        raise ErroAcervo('Esta autorização foi revogada. Para usar de novo, gere um termo novo.')
    quando = _data(form.get('assinada_em'), 'Data da assinatura')
    referencia = _texto(form.get('referencia'), 'referencia', nome='a referência')
    if not dados:
        raise ErroAcervo('Envie o termo assinado digitalizado (PDF ou foto da folha).')
    if len(dados) > ARQUIVO_MAX:
        raise ErroAcervo('O termo digitalizado passa de 2,5 MB.')
    tipo = tipo_termo(dados)
    if tipo is None:
        raise ErroAcervo('O termo precisa ser PDF, JPEG, PNG ou WebP (conferimos o conteúdo).')
    mime, ext = tipo
    dados = sem_metadados(dados, mime)
    if a.get('termo_arquivo'):
        apagar_arquivo('termos', a['termo_arquivo'])
    nome = guardar('termos', dados, ext)
    db.executar("UPDATE historia_autorizacao SET situacao = 'assinada', assinada_em = ?, referencia = ?, termo_arquivo = ?, termo_mime = ?, "
                'termo_bytes = ?, termo_sha256 = ? WHERE id = ?',
                (quando, referencia, nome, mime, len(dados), hashlib.sha256(dados).hexdigest(), a['id']))
    registrar('autorização assinada registrada', 'história #%d: autorização #%d, termo de %s' % (a['historia_id'], a['id'], quando))


def revogar(a, meio):
    """Revogação: a autorização sai, a história sai do ar e os arquivos ligados a ela são apagados do disco."""
    if a['situacao'] == 'revogada':
        raise ErroAcervo('Esta autorização já foi revogada.')
    meio = _texto(meio, 'meio', 5, True, 'como a pessoa pediu (ex.: e-mail de 06/12/2026, pedido H-2026-0001)')
    agora = agora_iso()
    db.executar("UPDATE historia_autorizacao SET situacao = 'revogada', revogada_em = ?, revogacao_meio = ?, revogacao_registrada_por = ?, "
                "contato = '' WHERE id = ?", (agora, meio, quem(), a['id']))
    apagadas = 0
    for r in db.todos('SELECT m.* FROM historia_midia m JOIN historia_midia_autorizacao x ON x.midia_id = m.id '
                      'WHERE x.autorizacao_id = ? AND m.apagado_em IS NULL', (a['id'],)):
        _apagar_midia(dict(r), 'autorização revogada em %s' % config.hoje().strftime('%d/%m/%Y'))
        apagadas += 1
    h = historia(a['historia_id'])
    retirada = False
    if h and h['situacao'] in ('publicada', 'revisao'):
        db.executar("UPDATE historia SET situacao = 'retirada', motivo_retirada = ?, retirado_em = ?, atualizado_em = ? WHERE id = ?",
                    ('Autorização revogada em %s' % config.hoje().strftime('%d/%m/%Y'), agora, agora, h['id']))
        retirada = True
    if h and audio(h['id']) is None and h['narracao'] == 'gravacao':
        db.executar("UPDATE historia SET narracao = 'sintetica' WHERE id = ?", (h['id'],))
    registrar('autorização revogada', 'história #%d: autorização #%d; %d arquivo(s) apagado(s)%s' % (
        a['historia_id'], a['id'], apagadas, '; história retirada do ar' if retirada else ''))
    return apagadas, retirada


# =============================================================================================== pedidos do público
def _limpar_contatos_pedidos():
    """E-mail opcional dos pedidos: apagado ao encerrar e, nos abertos, depois de AVISO_CONTATO_DIAS."""
    dias = int(current_app.config.get('AVISO_CONTATO_DIAS', 90))
    corte = (config.agora() - timedelta(days=dias)).isoformat(timespec='seconds')
    db.executar("UPDATE historia_pedido SET contato = '' WHERE contato != '' AND (situacao = 'encerrado' OR criado_em < ?)", (corte,))


def novo_protocolo():
    ano = config.hoje().year
    ultimo = db.um('SELECT protocolo FROM historia_pedido WHERE protocolo LIKE ? ORDER BY id DESC LIMIT 1', ('H-%d-%%' % ano,))
    n = int(ultimo['protocolo'].rsplit('-', 1)[1]) + 1 if ultimo else 1
    return 'H-%d-%04d' % (ano, n)


def registrar_pedido(h, tipo, descricao, contato):
    _limpar_contatos_pedidos()
    protocolo = novo_protocolo()
    db.executar('INSERT INTO historia_pedido (protocolo, historia_id, tipo, descricao, contato, criado_em) VALUES (?, ?, ?, ?, ?, ?)',
                (protocolo, h['id'], tipo, descricao, contato, agora_iso()))
    registrar('pedido do público recebido', '%s: %s sobre a história #%d' % (protocolo, tipo, h['id']))
    import emails
    destinos = set(contas.emails_com_permissao('publicar')) | set(contas.emails_com_permissao('editar'))
    if current_app.config.get('EMAIL_EQUIPE'):
        destinos.add(current_app.config['EMAIL_EQUIPE'])
    endereco = (db.ler_config('base_url') or current_app.config.get('BASE_URL') or request.host_url).rstrip('/')
    for para in sorted(destinos):
        emails.enfileirar(para, 'Mapa do Campus: pedido %s sobre a história "%s"' % (protocolo, h['titulo'][:60]),
                          'Pedido %s (%s) sobre a história "%s".\n\n%s\n\nSe for retirada de autorização, confirme com a pessoa e '
                          'registre a revogação na história: %s/equipe/historias/%d' % (
                              protocolo, TIPOS_PEDIDO[tipo], h['titulo'], descricao, endereco, h['id']),
                          referencia='historia-pedido:%s' % protocolo)
    if contato:
        emails.enfileirar(contato, 'Mapa do Campus: pedido %s recebido' % protocolo,
                          'Recebemos o seu pedido sobre a história "%s" (protocolo %s). A equipe responde por este e-mail.\n\n'
                          'Privacidade: o seu e-mail serve só para esta resposta e é apagado quando o pedido é encerrado.'
                          % (h['titulo'], protocolo), referencia='historia-pedido:%s' % protocolo)
    return protocolo


# =============================================================================================== fontes públicas (sementes)
def sementes():
    """Histórias de fontes públicas (data/historias_fontes.json) que ainda não entraram no banco."""
    arquivo = Path(current_app.config['DATA_DIR']) / 'historias_fontes.json'
    if not arquivo.is_file():
        return {'historias': [], 'pendentes': [], 'pesquisa_em': ''}
    try:
        dados = json.loads(arquivo.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'historias': [], 'pendentes': [], 'pesquisa_em': ''}
    feitas = {r['semente'] for r in db.todos('SELECT semente FROM historia WHERE semente IS NOT NULL')}
    lista = dados.get('historias') or []
    return {'historias': lista, 'pendentes': [s for s in lista if s.get('chave') not in feitas], 'pesquisa_em': dados.get('pesquisa_em', '')}


def importar_sementes():
    """Cria as histórias de fontes públicas como "em revisão": a coordenação confere as fontes e publica."""
    criadas = []
    for s in sementes()['pendentes']:
        lg = lugar(s.get('alvo_tipo', ''), s.get('alvo_chave', ''))
        if lg is None:
            continue
        agora = agora_iso()
        cur = db.executar('INSERT INTO historia (alvo_tipo, alvo_chave, titulo, resumo, texto, periodo, fontes, origem, semente, situacao, '
                          'criado_em, criado_por, atualizado_em, atualizado_por, enviado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                          (lg['tipo'], lg['chave'], s['titulo'][:LIMITE['titulo']], s.get('resumo', '')[:LIMITE['resumo']],
                           s.get('texto', '')[:LIMITE['texto']], s.get('periodo', '')[:LIMITE['periodo']],
                           json.dumps(s.get('fontes') or [], ensure_ascii=False), 'fonte_publica', s['chave'], 'revisao',
                           agora, quem(), agora, quem(), agora))
        criadas.append(cur.lastrowid)
        registrar('história de fonte pública importada', 'história #%d: %s' % (cur.lastrowid, s['titulo']))
    return criadas


# =============================================================================================== jinja e cabeçalhos
@bp.record_once
def _ao_registrar(estado):
    estado.app.jinja_env.globals.update(historias_do_lugar=do_lugar, acervo_links_lugar=links_lugar, SITUACOES_HISTORIA=SITUACOES,
                                        CLASSE_SITUACAO=CLASSE_SITUACAO)


@bp.before_request
def _modo_local():
    """Área da equipe do pacote C: mesmo "modo local sem contas" das outras áreas da equipe."""
    if request.path.startswith('/equipe/') and getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


# =============================================================================================== páginas públicas
@bp.get('/historias')
def lista_publica():
    grupos = {}
    for h in publicadas():
        lg = lugar(h['alvo_tipo'], h['alvo_chave'])
        grupos.setdefault((lg['nome'], lg['tipo'], lg['chave']), []).append(para_pagina(h, com_texto=False))
    return render_template('historia_lista.html', grupos=sorted(grupos.items(), key=lambda x: x[0][0].lower()), lugar_unico=None)


@bp.get('/historias/local/<chave>')
def historias_do_predio(chave):
    """Histórias de um prédio e das salas dele. A vista 3D (pacote A) acha esta rota e põe o link no painel do prédio."""
    return _historias_do_lugar('local', chave)


@bp.get('/historias/sala/<chave>')
def historias_da_sala(chave):
    return _historias_do_lugar('sala', chave)


@bp.get('/historias/ponto/<path:chave>')
def historias_do_ponto(chave):
    return _historias_do_lugar('ponto', chave)


def _historias_do_lugar(tipo, chave):
    lg = lugar(tipo, chave)
    if lg is None or not lg['publico']:
        abort(404)
    itens = [para_pagina(h, com_texto=False) for h in publicadas(lg['tipo'], lg['chave'])]
    if lg['tipo'] == 'local':
        salas = {s['chave'] for s in cadastro.salas_do_local(base(), lg['chave'])}
        itens += [para_pagina(h, com_texto=False) for h in publicadas() if h['alvo_tipo'] == 'sala' and h['alvo_chave'] in salas]
    return render_template('historia_lista.html', grupos=[((lg['nome'], lg['tipo'], lg['chave']), itens)] if itens else [],
                           lugar_unico=lg)


def equipe_ve():
    """Conta da equipe com sessão (ou o modo local sem contas): vê a prévia de rascunhos."""
    if getattr(g, 'usuario', None) is not None:
        return seguranca.pode('ver')
    return seguranca.modo_local_permitido()


@bp.get('/historia/<int:hid>')
def ver(hid):
    h = historia(hid)
    if h is None:
        abort(404)
    equipe = equipe_ve()
    if h['situacao'] != 'publicada' and not equipe:
        abort(404)
    p = para_pagina(h)
    if p['lugar'] is None or (not p['lugar']['publico'] and not equipe):
        abort(404)
    outras = [x for x in publicadas(h['alvo_tipo'], h['alvo_chave']) if x['id'] != h['id']][:3]
    resp = current_app.make_response(render_template('historia_ver.html', previa=h['situacao'] != 'publicada', outras=outras,
                                                     tipos_pedido=TIPOS_PEDIDO, form_pedido=session.pop('pedido_form', None), p=p,
                                                     outras_p=[para_pagina(x, com_texto=False) for x in outras], **p))
    if h['situacao'] != 'publicada':
        resp.headers['Cache-Control'] = 'no-store'
    return politicas(resp, midia=True)


@bp.get('/historia/<int:hid>/midia/<int:mid>')
def midia_publica(hid, mid):
    """Gravação ou foto de história publicada (a equipe também vê as de rascunho)."""
    h = historia(hid)
    m = db.um('SELECT * FROM historia_midia WHERE id = ? AND historia_id = ? AND apagado_em IS NULL', (mid, hid))
    if h is None or m is None:
        abort(404)
    equipe = equipe_ve()
    if h['situacao'] != 'publicada' and not equipe:
        abort(404)
    lg = lugar(h['alvo_tipo'], h['alvo_chave'])
    if lg is None or (not lg['publico'] and not equipe):
        abort(404)
    if [r for r in db.todos("SELECT 1 FROM historia_midia_autorizacao x JOIN historia_autorizacao a ON a.id = x.autorizacao_id "
                            "WHERE x.midia_id = ? AND a.situacao = 'revogada'", (mid,))]:
        abort(404)
    ext = m['arquivo'].rsplit('.', 1)[1]
    return servir('historias', m['arquivo'], m['mime'], 'historia-%d-%s-%d.%s' % (hid, m['tipo'], mid, ext), privado=h['situacao'] != 'publicada')


@bp.post('/historia/<int:hid>/pedido')
def pedido(hid):
    h = historia(hid)
    if h is None or h['situacao'] != 'publicada':
        abort(404)
    volta = url_for('acervo.ver', hid=hid) + '#pedido'
    if request.form.get('site'):                         # campo isca
        return redirect(volta)
    tipo = request.form.get('tipo', '')
    descricao = ' '.join((request.form.get('descricao') or '').split())
    contato = (request.form.get('contato') or '').strip()
    erros = {}
    if tipo not in TIPOS_PEDIDO:
        erros['tipo'] = 'Escolha o que você quer pedir.'
    if len(descricao) < 10:
        erros['descricao'] = 'Conte em uma frase o que você pede (pelo menos 10 caracteres).'
    elif len(descricao) > 600:
        erros['descricao'] = 'Use no máximo 600 caracteres.'
    elif RE_DADO_PESSOAL.search(descricao):
        erros['descricao'] = 'Tire e-mails, telefones ou CPF do texto. Para receber resposta, use o campo de e-mail.'
    if contato and (len(contato) > 120 or not RE_EMAIL.match(contato)):
        erros['contato'] = 'Confira o e-mail ou deixe o campo em branco.'
    if erros:
        session['pedido_form'] = {'erros': erros, 'tipo': tipo, 'descricao': descricao, 'contato': contato}
        return redirect(volta)
    seguranca.limitar(seguranca.LIMITE_AVISOS)
    protocolo = registrar_pedido(h, tipo, descricao, contato)
    flash('Pedido %s recebido. A equipe confere e responde.%s' % (protocolo, ' Mandamos a confirmação para o seu e-mail.' if contato else ''), 'ok')
    return redirect(url_for('acervo.ver', hid=hid))


@bp.get('/api/historias.json')
def api_publicadas():
    """Histórias publicadas, para o mapa e a vista 3D (pacote A) mostrarem no painel do prédio."""
    saida = []
    for h in publicadas():
        p = para_pagina(h, com_texto=False)
        lg = p['lugar']
        saida.append({'id': h['id'], 'titulo': h['titulo'], 'resumo': h['resumo'], 'url': url_for('acervo.ver', hid=h['id']),
                      'lugar': {'tipo': lg['tipo'], 'chave': lg['chave'], 'nome': lg['nome'],
                                'predio': lg['predio'].chave if lg['predio'] is not None else None},
                      'narracao': 'gravacao' if p['audio'] else 'sintetica',
                      'foto': url_for('acervo.midia_publica', hid=h['id'], mid=p['capa']['id']) if p['capa'] else None})
    resp = jsonify({'historias': saida})
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


# =============================================================================================== equipe
def historia_ou_404(hid):
    h = historia(hid)
    if h is None:
        abort(404)
    return h


@bp.get('/equipe/historias')
@seguranca.so_equipe
def equipe_historias():
    filtro = request.args.get('situacao', '')
    sql = 'SELECT * FROM historia'
    params = []
    if filtro in SITUACOES:
        sql += ' WHERE situacao = ?'
        params.append(filtro)
    else:
        filtro = ''
    itens = []
    for linha in db.todos(sql + ' ORDER BY atualizado_em DESC, id DESC', params):
        h = _h(linha)
        itens.append({'h': h, 'lugar': lugar(h['alvo_tipo'], h['alvo_chave']), 'audio': audio(h['id']) is not None,
                      'fotos': len(midias(h['id'], 'foto')), 'falta': len(pendencias(h)) if h['situacao'] in ('rascunho', 'revisao') else 0})
    contagem = {r['situacao']: r['n'] for r in db.todos('SELECT situacao, COUNT(*) AS n FROM historia GROUP BY situacao')}
    _limpar_contatos_pedidos()
    pedidos = [dict(r) for r in db.todos("SELECT p.*, h.titulo FROM historia_pedido p JOIN historia h ON h.id = p.historia_id "
                                         "WHERE p.situacao = 'aberto' ORDER BY p.criado_em")]
    return render_template('historia_equipe_lista.html', itens=itens, filtro=filtro, contagem=contagem, pedidos=pedidos,
                           sementes=sementes(), TIPOS_PEDIDO=TIPOS_PEDIDO)


@bp.route('/equipe/historias/nova', methods=['GET', 'POST'])
@seguranca.so_equipe
def equipe_nova():
    erro = ''
    if request.method == 'POST':
        tipo, _, chave = (request.form.get('lugar') or '').partition(':')
        try:
            hid = criar(tipo, chave, request.form.get('titulo'))
        except ErroAcervo as e:
            erro = str(e)
        else:
            flash('História criada como rascunho. Escreva o texto, escolha a narração e envie para a revisão.', 'ok')
            return redirect(url_for('acervo.equipe_editar', hid=hid))
    sugestao = request.args.get('lugar', '')
    return render_template('historia_equipe_nova.html', opcoes=opcoes_lugares(), erro=erro, sugestao=sugestao,
                           titulo=request.form.get('titulo', '')), (400 if erro else 200)


@bp.route('/equipe/historias/<int:hid>', methods=['GET', 'POST'])
@seguranca.so_equipe
def equipe_editar(hid):
    h = historia_ou_404(hid)
    erro = ''
    if request.method == 'POST':
        try:
            salvar_texto(h, request.form)
        except ErroAcervo as e:
            erro = str(e)
        else:
            flash('Texto salvo.', 'ok')
            return redirect(url_for('acervo.equipe_editar', hid=hid))
    h = historia(hid)
    p = para_pagina(h)
    registro = auditoria.consultar(texto='história #%d:' % hid, limite=30)
    resp = current_app.make_response((render_template(
        'historia_editar.html', p=p, h=h, erro=erro, form=request.form if erro else None, falta=pendencias(h),
        autorizacoes=autorizacoes(hid), opcoes=opcoes_lugares(), fontes_texto=fontes_texto(h['fontes']), registro=registro,
        LICENCAS=LICENCAS, NARRACOES=NARRACOES, ACOES=ACOES, ARQUIVO_MAX=ARQUIVO_MAX), 400 if erro else 200))
    return politicas(resp, midia=True)


@bp.post('/equipe/historias/<int:hid>/situacao')
@seguranca.so_equipe
def equipe_situacao(hid):
    h = historia_ou_404(hid)
    try:
        para = mudar_situacao(h, request.form.get('acao', ''), request.form.get('nota', ''))
    except ErroAcervo as e:
        flash(str(e), 'erro')
    else:
        flash('História: %s.' % SITUACOES[para].lower(), 'ok')
    return redirect(url_for('acervo.equipe_editar', hid=hid))


@bp.get('/equipe/historias/<int:hid>/gravar')
@seguranca.so_equipe
def equipe_gravar(hid):
    """Gravador no navegador (MediaRecorder): a única página com o microfone liberado na Permissions-Policy."""
    h = historia_ou_404(hid)
    assinadas = [a for a in autorizacoes(hid) if a['situacao'] != 'revogada' and a['usa_voz']]
    resp = current_app.make_response(render_template('historia_gravar.html', h=h, autorizacoes=assinadas, AUDIO_MAX=AUDIO_MAX,
                                                     PARTE_MAX=PARTE_MAX, MAX_MIN=GRAVACAO_MAX_MIN, atual=audio(hid)))
    return politicas(resp, microfone=True, midia=True)


@bp.post('/equipe/historias/<int:hid>/audio')
@seguranca.so_equipe
def equipe_audio(hid):
    """Envio simples (sem JavaScript, até cerca de 2,5 MB pelo limite do app); com JavaScript o envio vai em partes."""
    h = historia_ou_404(hid)
    arquivo = request.files.get('arquivo')
    try:
        if not arquivo or not arquivo.filename:
            raise ErroAcervo('Escolha o arquivo da gravação.')
        salvar_audio(h, arquivo.read(AUDIO_MAX + 1), arquivo.filename, None, False, request.form.get('autorizacao'))
    except ErroAcervo as e:
        flash(str(e), 'erro')
        return redirect(url_for('acervo.equipe_gravar', hid=hid))
    flash('Gravação guardada.', 'ok')
    return redirect(url_for('acervo.equipe_editar', hid=hid))


@bp.post('/equipe/historias/<int:hid>/envio')
@seguranca.so_equipe
def equipe_envio(hid):
    h = historia_ou_404(hid)
    try:
        token = iniciar_envio(h, request.form.get('total'), request.form.get('nome', ''), request.form.get('duracao'),
                              request.form.get('navegador') == '1', request.form.get('autorizacao'))
    except ErroAcervo as e:
        return jsonify({'erro': str(e)}), 400
    return jsonify({'envio': token, 'parte_max': PARTE_MAX})


@bp.post('/equipe/historias/<int:hid>/envio/<token>/<int:n>')
@seguranca.so_equipe
def equipe_envio_parte(hid, token, n):
    h = historia_ou_404(hid)
    if (request.content_length or 0) > PARTE_MAX:
        return jsonify({'erro': 'Cada parte precisa ter até 1 MB.'}), 413
    try:
        recebido = receber_parte(h, token, n, request.get_data(cache=False))
    except ErroAcervo as e:
        return jsonify({'erro': str(e)}), 400
    return jsonify({'recebido': recebido})


@bp.post('/equipe/historias/<int:hid>/envio/<token>/fim')
@seguranca.so_equipe
def equipe_envio_fim(hid, token):
    h = historia_ou_404(hid)
    try:
        concluir_envio(h, token)
    except ErroAcervo as e:
        return jsonify({'erro': str(e)}), 400
    flash('Gravação guardada.', 'ok')
    return jsonify({'ok': True, 'proximo': url_for('acervo.equipe_editar', hid=hid)})


@bp.post('/equipe/historias/<int:hid>/foto')
@seguranca.so_equipe
def equipe_foto(hid):
    h = historia_ou_404(hid)
    arquivo = request.files.get('arquivo')
    try:
        salvar_foto(h, arquivo.read(ARQUIVO_MAX + 1) if arquivo else b'', request.form)
    except ErroAcervo as e:
        if request.headers.get('Accept', '').startswith('application/json'):
            return jsonify({'erro': str(e)}), 400
        flash(str(e), 'erro')
    else:
        flash('Foto guardada (sem os metadados do arquivo, como a localização do GPS).', 'ok')
        if request.headers.get('Accept', '').startswith('application/json'):
            return jsonify({'ok': True, 'proximo': url_for('acervo.equipe_editar', hid=hid) + '#fotos'})
    return redirect(url_for('acervo.equipe_editar', hid=hid) + '#fotos')


@bp.post('/equipe/historias/<int:hid>/midia/<int:mid>/apagar')
@seguranca.so_equipe
def equipe_midia_apagar(hid, mid):
    h = historia_ou_404(hid)
    try:
        apagar_midia(h, mid)
    except ErroAcervo as e:
        flash(str(e), 'erro')
    else:
        flash('Arquivo apagado do servidor.', 'ok')
    return redirect(url_for('acervo.equipe_editar', hid=hid))


@bp.post('/equipe/historias/<int:hid>/midia/<int:mid>/autorizacao')
@seguranca.so_equipe
def equipe_midia_autorizacao(hid, mid):
    h = historia_ou_404(hid)
    m = db.um('SELECT * FROM historia_midia WHERE id = ? AND historia_id = ? AND apagado_em IS NULL', (mid, hid))
    if m is None:
        abort(404)
    if h['situacao'] == 'publicada':
        flash('A história está publicada. Retire do ar antes de mudar as autorizações dos arquivos.', 'erro')
    else:
        validas = _ligar(mid, request.form.getlist('autorizacoes'), hid, 'usa_voz' if m['tipo'] == 'audio' else 'usa_imagem')
        if m['tipo'] == 'foto':
            db.executar('UPDATE historia_midia SET com_pessoas = ? WHERE id = ?', (1 if (validas or request.form.get('com_pessoas') == '1') else 0, mid))
        registrar('autorizações do arquivo alteradas', 'história #%d: %s #%d -> %s' % (hid, m['tipo'], mid, ', '.join('#%d' % a for a in validas) or 'nenhuma'))
        flash('Autorizações do arquivo salvas.', 'ok')
    return redirect(url_for('acervo.equipe_editar', hid=hid) + ('#gravacao' if m['tipo'] == 'audio' else '#fotos'))


@bp.route('/equipe/historias/<int:hid>/autorizacoes/nova', methods=['GET', 'POST'])
@seguranca.so_equipe
def equipe_autorizacao_nova(hid):
    h = historia_ou_404(hid)
    erro = ''
    if request.method == 'POST':
        try:
            aid = criar_autorizacao(h, request.form)
        except ErroAcervo as e:
            erro = str(e)
        else:
            flash('Termo gerado. Imprima, colha a assinatura e depois registre o termo assinado.', 'ok')
            return redirect(url_for('acervo.equipe_autorizacao', aid=aid))
    return render_template('historia_autorizacao.html', h=h, a=None, erro=erro, form=request.form if erro else None), (400 if erro else 200)


def autorizacao_ou_404(aid):
    a = autorizacao(aid)
    if a is None:
        abort(404)
    return a


@bp.get('/equipe/historias/autorizacoes/<int:aid>')
@seguranca.so_equipe
def equipe_autorizacao(aid):
    a = autorizacao_ou_404(aid)
    h = historia(a['historia_id'])
    usados = [dict(r) for r in db.todos('SELECT m.* FROM historia_midia m JOIN historia_midia_autorizacao x ON x.midia_id = m.id '
                                        'WHERE x.autorizacao_id = ? ORDER BY m.id', (aid,))]
    return render_template('historia_autorizacao.html', h=h, a=a, erro='', form=None, usados=usados, hoje=config.hoje().isoformat())


@bp.get('/equipe/historias/autorizacoes/<int:aid>/termo')
@seguranca.so_equipe
def equipe_termo(aid):
    a = autorizacao_ou_404(aid)
    h = historia(a['historia_id'])
    from publico import endereco_publico
    return render_template('historia_termo.html', a=a, h=h, lugar=lugar(h['alvo_tipo'], h['alvo_chave']), endereco=endereco_publico(),
                           hoje=config.hoje())


@bp.post('/equipe/historias/autorizacoes/<int:aid>/assinar')
@seguranca.so_equipe
def equipe_assinar(aid):
    a = autorizacao_ou_404(aid)
    arquivo = request.files.get('arquivo')
    try:
        assinar(a, request.form, arquivo.read(ARQUIVO_MAX + 1) if arquivo else b'')
    except ErroAcervo as e:
        flash(str(e), 'erro')
    else:
        flash('Assinatura registrada e termo guardado.', 'ok')
    return redirect(url_for('acervo.equipe_autorizacao', aid=aid))


@bp.get('/equipe/historias/autorizacoes/<int:aid>/arquivo')
@seguranca.so_equipe
def equipe_termo_arquivo(aid):
    a = autorizacao_ou_404(aid)
    if not a['termo_arquivo']:
        abort(404)
    registrar('termo assinado aberto', 'história #%d: autorização #%d' % (a['historia_id'], aid), categoria='exportacao')
    ext = a['termo_arquivo'].rsplit('.', 1)[1]
    return servir('termos', a['termo_arquivo'], a['termo_mime'], 'termo-autorizacao-%d.%s' % (aid, ext), privado=True)


@bp.post('/equipe/historias/autorizacoes/<int:aid>/revogar')
@seguranca.so_equipe
def equipe_revogar(aid):
    a = autorizacao_ou_404(aid)
    if request.form.get('confirmo') != '1':
        flash('Marque a confirmação: a revogação apaga os arquivos ligados a esta autorização.', 'erro')
        return redirect(url_for('acervo.equipe_autorizacao', aid=aid))
    try:
        apagadas, retirada = revogar(a, request.form.get('meio', ''))
    except ErroAcervo as e:
        flash(str(e), 'erro')
        return redirect(url_for('acervo.equipe_autorizacao', aid=aid))
    flash('Autorização revogada. %d arquivo(s) apagado(s) do servidor.%s' % (apagadas, ' A história saiu do ar.' if retirada else ''), 'ok')
    return redirect(url_for('acervo.equipe_editar', hid=a['historia_id']))


@bp.post('/equipe/historias/pedidos/<int:pid>')
@seguranca.so_equipe
def equipe_pedido(pid):
    r = db.um('SELECT * FROM historia_pedido WHERE id = ?', (pid,))
    if r is None:
        abort(404)
    nota = ' '.join((request.form.get('nota') or '').split())[:LIMITE['nota']]
    db.executar("UPDATE historia_pedido SET situacao = 'encerrado', nota_equipe = ?, encerrado_em = ?, contato = '' WHERE id = ?",
                (nota, agora_iso(), pid))
    if r['contato']:
        import emails
        emails.enfileirar(r['contato'], 'Mapa do Campus: pedido %s encerrado' % r['protocolo'],
                          'O seu pedido %s foi encerrado pela equipe.%s\n\nO seu e-mail foi apagado do pedido.' % (
                              r['protocolo'], ('\n\nNota da equipe: %s' % nota) if nota else ''), referencia='historia-pedido:%s' % r['protocolo'])
    registrar('pedido do público encerrado', '%s (história #%d)%s' % (r['protocolo'], r['historia_id'], (': ' + nota) if nota else ''))
    flash('Pedido %s encerrado.' % r['protocolo'], 'ok')
    return redirect(url_for('acervo.equipe_historias'))


@bp.post('/equipe/historias/sementes')
@seguranca.so_equipe
def equipe_sementes():
    criadas = importar_sementes()
    flash('%d história(s) de fontes públicas criada(s) em revisão. Confira as fontes antes de publicar.' % len(criadas), 'ok')
    return redirect(url_for('acervo.equipe_historias', situacao='revisao'))


# placa 3D e patrimônio usam este mesmo blueprint
import patrimonio  # noqa: E402
import placa3d  # noqa: E402

placa3d.registrar_rotas(bp)
patrimonio.registrar_rotas(bp)
