"""Guia 3D ("holograma") pelo QR code e a camada 3D do guia com câmera. Pedido da equipe LASI de 07/12/2026:

    "o QR code aparece uma imagem AR 3D pelo celular onde é possível ver um personagem ou pessoas [...] aparecendo e
    falando sobre o bloco, lab ou o que for, como se fosse um 'holograma' [...] e navegação em tempo real AR"

- /holograma/<tipo>/<chave>: o guia do lugar (prédio, sala ou ponto do mapa). Um personagem 3D original, o guia da LASI
  (montado no código, static/js/holograma_guia3d.js, sem modelo de terceiros nem semelhança com pessoa real), conta a
  história publicada do lugar (pacote C: a gravação de uma pessoa com autorização, ou a voz sintética do navegador com
  o rótulo "voz sintética"), com legendas e cartões de fatos reais do cadastro (andar, salas do andar, banheiros da
  planta publicada, horário, acessibilidade). Modos: AR do celular (WebXR immersive-ar com hit-test: Android com ARCore),
  AR simplificado (câmera e sensores de orientação: iPhone e os outros), 3D sem câmera e só texto (sem JavaScript).
- Pessoa real, opcional por história: vídeo gravado com fundo verde, mostrado como "holograma" (o verde sai no
  navegador, shader de chroma key). Só vai ao público ligado a uma autorização assinada do pacote C que cobre voz e
  imagem; revogada, o vídeo sai do ar e do disco. Nada de rosto sintético nem deepfake de pessoa real.
- Equipe (/equipe/holograma): por lugar, escolhe a história e os fatos, envia o vídeo e liga o termo, vê a prévia e
  publica (permissão "publicar": a coordenação, hoje o admin). Tudo na auditoria (categoria "holograma").
- Sem configuração da equipe, o lugar com história publicada já tem o guia automático (a história publicada mais
  recente e os fatos que existirem). Sem história publicada: "Este lugar ainda não tem história" e como gravar uma.
- Cabeçalhos por rota: câmera e sensores de movimento só no guia 3D (e no /ar do pacote B, que ganha WebXR);
  o microfone continua fechado (só o gravador do pacote C o libera).
- No fim do arquivo: o filtro do rumo (Kalman simples) e as contas da trilha do guia com câmera, espelhos de
  static/js/ar_nav_calc.js conferidos pelos testes.
"""
import hashlib
import json
import math
import os
import re
import secrets
import struct
import time
from collections import OrderedDict
from datetime import timedelta
from pathlib import Path

from flask import Blueprint, Response, abort, current_app, flash, g, jsonify, redirect, render_template, request, send_file, url_for

import auditoria
import cadastro
import config
import db
import historias
import icones
import seguranca

bp = Blueprint('holograma', __name__)

auditoria.CATEGORIAS.setdefault('holograma', 'Guia 3D (holograma)')
icones.SVG.setdefault('sparkles', "<path d='M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z'/><path d='M20 3v4'/><path d='M22 5h-4'/><path d='M4 17v2'/><path d='M5 18H3'/>")
icones.SVG.setdefault('accessibility', "<circle cx='16' cy='4' r='1'/><path d='m18 19 1-7-6 1'/><path d='m5 8 3-3 5.5 3-2.36 3.5'/><path d='M4.24 14.5a5 5 0 0 0 6.88 6'/><path d='M13.76 17.5a5 5 0 0 0-6.88-6'/>")
icones.SVG.setdefault('type', "<path d='M12 4v16'/><path d='M4 7V5a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v2'/><path d='M9 20h6'/>")
icones.SVG.setdefault('video', "<path d='m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5'/><rect x='2' y='6' width='14' height='12' rx='2'/>")
icones.SVG.setdefault('x', "<path d='M18 6 6 18'/><path d='m6 6 12 12'/>")
icones.SVG.setdefault('captions', "<rect width='18' height='14' x='3' y='5' rx='2' ry='2'/><path d='M7 15h4M15 15h2M7 11h2M13 11h4'/>")
icones.SVG.setdefault('box', "<path d='M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z'/><path d='m3.3 7 8.7 5 8.7-5'/><path d='M12 22V12'/>")
icones.SVG.setdefault('camera', "<path d='M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z'/><circle cx='12' cy='13' r='3'/>")
icones.SVG.setdefault('layers', "<path d='M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z'/><path d='M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12'/><path d='M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17'/>")
icones.SVG.setdefault('trash-2', "<path d='M10 11v6'/><path d='M14 11v6'/><path d='M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6'/><path d='M3 6h18'/><path d='M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2'/>")

TIPOS_LUGAR = ('local', 'sala', 'ponto')
SITUACOES = {'automatico': 'Automático', 'rascunho': 'Rascunho', 'publicado': 'Publicado', 'retirado': 'Fora do ar'}
CLASSE_SITUACAO = {'automatico': 'badge-info', 'rascunho': '', 'publicado': 'badge-ok', 'retirado': 'badge-danger'}
VIDEO_MAX = 30 * 1024 * 1024          # 30 MB: cerca de 90 s em 720p a 2,5 Mbit/s
VIDEO_MAX_S = 180                     # 3 minutos
PARTE_MAX = 1024 * 1024               # cada pedido do envio em partes
SIMPLES_MAX = int(2.5 * 1024 * 1024)  # envio sem JavaScript (cabe nos 3 MB por pedido do app)
ENVIO_VALIDADE_H = 24
TRANSCRICAO_MAX = 6000
FATOS_EQUIPE_MAX = 6
FATO_ROTULO_MAX = 40
FATO_TEXTO_MAX = 160
MOTIVO_MAX = 300
COR_PADRAO = '#00b140'                # verde de croma usado em estúdio
RE_ARQUIVO = re.compile(r'^[0-9a-f]{32}\.(mp4|webm)$')
RE_TOKEN = re.compile(r'^[A-Za-z0-9_-]{20,64}$')
RE_COR = re.compile(r'^#[0-9a-fA-F]{6}$')
MARCAS_MP4 = {b'isom', b'iso2', b'iso4', b'iso5', b'iso6', b'mp41', b'mp42', b'avc1', b'M4V ', b'MSNV', b'dash', b'3gp4', b'3gp5',
              b'3gp6'}
CODECS_MP4 = {'avc1': 'H.264', 'avc3': 'H.264', 'vp09': 'VP9', 'av01': 'AV1'}

# Fatos automáticos, na ordem em que aparecem (rótulo, ícone). Todos saem de dados reais do app; sem dado, sem cartão.
FATOS_AUTO = OrderedDict([
    ('agora', ('Agora', 'clock')),
    ('andar', ('Andar', 'layers')),
    ('mesmo_andar', ('Neste andar', 'door-open')),
    ('salas', ('Salas por andar', 'door-open')),
    ('banheiros', ('Banheiros', 'map-pin')),
    ('horario', ('Horário', 'clock')),
    ('capacidade', ('Capacidade', 'users')),
    ('recursos', ('Recursos', 'presentation')),
    ('acessibilidade', ('Acessibilidade', 'accessibility')),
    ('andares', ('Andares', 'building-2')),
])


class ErroHolograma(ValueError):
    """Erro de validação com mensagem em português (vai para a tela)."""


def base():
    return current_app.extensions['repositorio'].atual()


def agora_iso():
    return config.agora().isoformat(timespec='seconds')


def quem():
    return auditoria.quem()[1]


def registrar(acao, detalhe):
    auditoria.registrar(acao, detalhe, categoria='holograma')


def _json(texto, padrao):
    try:
        v = json.loads(texto) if texto else padrao
    except (TypeError, ValueError):
        return padrao
    return v if isinstance(v, type(padrao)) else padrao


# =============================================================================================== arquivos de vídeo
def pasta_videos():
    """DATA_DIR/uploads/holograma (fora de static/; entra no backup de 'uploads', sem os envios pela metade '.parte')."""
    p = Path(current_app.config['DATA_DIR']) / 'uploads' / 'holograma'
    p.mkdir(parents=True, exist_ok=True)
    return p


def caminho_video(nome):
    if not nome or not RE_ARQUIVO.match(nome):
        return None
    p = pasta_videos() / nome
    return p if p.parent == pasta_videos() else None


def _guardar(dados, ext):
    nome = '%s.%s' % (secrets.token_hex(16), ext)
    destino = pasta_videos() / nome
    temporario = destino.with_name(destino.name + '.parte')
    with open(temporario, 'wb') as f:
        f.write(dados)
    os.replace(temporario, destino)
    return nome


def _apagar_arquivo(nome):
    p = caminho_video(nome)
    if p is None or not p.is_file():
        return False
    for _ in range(5):
        try:
            p.unlink()
            return True
        except PermissionError:          # Windows: o arquivo pode estar aberto por um instante (vídeo sendo servido)
            time.sleep(0.1)
    try:
        with open(p, 'r+b') as f:        # continua aberto: o conteúdo some agora e o arquivo vazio sai na limpeza
            f.truncate(0)
    except OSError:
        current_app.logger.warning('holograma: não foi possível apagar nem zerar %s agora', nome)
    return True


def limpar_orfaos(idade_min=60):
    """Arquivos de vídeo sem linha no banco (ex.: zerados numa revogação) e envios pela metade com mais de 24 h."""
    usados = {r['arquivo'] for r in db.todos('SELECT arquivo FROM holograma_video WHERE apagado_em IS NULL')}
    corte = time.time() - idade_min * 60
    velho = time.time() - ENVIO_VALIDADE_H * 3600
    for arq in pasta_videos().iterdir():
        try:
            if not arq.is_file():
                continue
            if arq.name.endswith('.parte'):
                if arq.stat().st_mtime < velho:
                    arq.unlink()
            elif arq.name not in usados and arq.stat().st_mtime < corte:
                arq.unlink()
        except OSError:
            continue
    limite = (config.agora() - timedelta(hours=ENVIO_VALIDADE_H)).isoformat(timespec='seconds')
    db.executar('DELETE FROM holograma_envio WHERE criado_em < ?', (limite,))


# =============================================================================================== tipo do vídeo pelo conteúdo
def tipo_video(d):
    """(mime, extensão) pelo começo do arquivo: MP4 (caixa ftyp com marca de vídeo) ou WebM (EBML, DocType webm)."""
    if len(d) >= 12 and d[4:8] == b'ftyp' and d[8:12] in MARCAS_MP4:
        return 'video/mp4', 'mp4'
    if d[:4] == b'\x1a\x45\xdf\xa3' and b'webm' in d[:64]:
        return 'video/webm', 'webm'
    return None


def _caixas(d, ini, fim):
    """Caixas (boxes) ISO BMFF entre ini e fim: (tipo, início do conteúdo, fim)."""
    i = ini
    while i + 8 <= fim:
        tam, tipo = struct.unpack('>I4s', d[i:i + 8])
        cab = 8
        if tam == 1:
            if i + 16 > fim:
                return
            tam = struct.unpack('>Q', d[i + 8:i + 16])[0]
            cab = 16
        elif tam == 0:
            tam = fim - i
        if tam < cab or i + tam > fim:
            return
        yield tipo, i + cab, i + tam
        i += tam


def _trilha(d, a, b):
    """Trilha de vídeo (hdlr 'vide'): codec da primeira entrada do stsd, largura e altura."""
    for tipo, a1, b1 in _caixas(d, a, b):
        if tipo != b'mdia':
            continue
        video, stsd = False, None
        for t2, a2, b2 in _caixas(d, a1, b1):
            if t2 == b'hdlr' and d[a2 + 8:a2 + 12] == b'vide':
                video = True
            elif t2 == b'minf':
                for t3, a3, b3 in _caixas(d, a2, b2):
                    if t3 == b'stbl':
                        for t4, a4, b4 in _caixas(d, a3, b3):
                            if t4 == b'stsd':
                                stsd = (a4, b4)
        if video and stsd:
            ent = stsd[0] + 8                    # versão, flags e número de entradas
            if ent + 36 <= stsd[1]:
                largura, altura = struct.unpack('>HH', d[ent + 32:ent + 36])
                return {'codec': d[ent + 4:ent + 8].decode('latin-1').strip(), 'largura': largura, 'altura': altura}
    return None


def info_mp4(d):
    """{'codec', 'largura', 'altura', 'duracao'} do MP4 (vazio se não houver moov com trilha de vídeo)."""
    saida = {}
    for tipo, a, b in _caixas(d, 0, len(d)):
        if tipo != b'moov':
            continue
        for t2, a2, b2 in _caixas(d, a, b):
            if t2 == b'mvhd' and b2 - a2 >= 32:
                if d[a2] == 1:
                    escala, dur = struct.unpack('>IQ', d[a2 + 20:a2 + 32])
                else:
                    escala, dur = struct.unpack('>II', d[a2 + 12:a2 + 20])
                if escala:
                    saida['duracao'] = dur / escala
            elif t2 == b'trak' and 'codec' not in saida:
                t = _trilha(d, a2, b2)
                if t:
                    saida.update(t)
    return saida


def conferir_video(d):
    """Confere o arquivo inteiro: tipo pelo conteúdo, codec que o navegador do celular toca e duração."""
    if not d:
        raise ErroHolograma('Escolha o vídeo.')
    if len(d) > VIDEO_MAX:
        raise ErroHolograma('O vídeo passa de 30 MB. Grave até 90 segundos em 720p ou reduza a qualidade.')
    tipo = tipo_video(d)
    if tipo is None:
        raise ErroHolograma('O arquivo não é MP4 nem WebM (conferimos o conteúdo, não só o nome).')
    mime, ext = tipo
    info = {'mime': mime, 'ext': ext, 'codec': '', 'largura': None, 'altura': None, 'duracao': None}
    if mime == 'video/mp4':
        m = info_mp4(d)
        if not m.get('codec'):
            raise ErroHolograma('Não achamos a trilha de vídeo no MP4. Exporte de novo em MP4 com H.264.')
        if m['codec'] in ('hvc1', 'hev1'):
            raise ErroHolograma('O vídeo está em HEVC (H.265), que muitos celulares Android não tocam no navegador. Exporte em MP4 '
                                'com H.264 (no iPhone: Ajustes, Câmera, Formatos, "Mais compatível").')
        if m['codec'] not in CODECS_MP4:
            raise ErroHolograma('O codec "%s" não é aceito. Use MP4 com H.264.' % m['codec'])
        info.update(m)
    else:
        cabeca = d[:8192]
        for marca, codec in ((b'V_VP9', 'vp9'), (b'V_VP8', 'vp8'), (b'V_AV1', 'av01')):
            if marca in cabeca:
                info['codec'] = codec
                break
        if not info['codec']:
            raise ErroHolograma('Não achamos a trilha de vídeo no WebM (VP8, VP9 ou AV1).')
    if info['duracao'] and info['duracao'] > VIDEO_MAX_S:
        raise ErroHolograma('O vídeo tem %d s: o limite é de 3 minutos.' % round(info['duracao']))
    return info


# =============================================================================================== autorização (pacote C)
def autorizacao_cobre(a, historia_id):
    """Autorização assinada (não revogada) da própria história, com voz e imagem."""
    return bool(a and a['historia_id'] == historia_id and a['situacao'] == 'assinada' and a['usa_imagem'] and a['usa_voz'])


def autorizacoes_para_video(historia_id):
    return [a for a in historias.autorizacoes(historia_id) if a['situacao'] != 'revogada' and a['usa_imagem'] and a['usa_voz']]


def rotulo_pessoa(a):
    if not a:
        return ''
    return a['pessoa_nome'] if a['usa_nome'] else 'Pessoa entrevistada (nome não divulgado)'


# =============================================================================================== linhas do guia
def _guia(linha):
    if linha is None:
        return None
    gd = dict(linha)
    gd['fatos'] = _json(gd.get('fatos'), {}) if (gd.get('fatos') or '').startswith('{') else {}
    gd['publicado'] = _json(gd.get('publicado'), {}) if gd.get('publicado') else None
    return gd


def guia_do_lugar(tipo, chave):
    return _guia(db.um('SELECT * FROM holograma_guia WHERE alvo_tipo = ? AND alvo_chave = ?', (tipo, chave)))


def guia_por_id(gid):
    return _guia(db.um('SELECT * FROM holograma_guia WHERE id = ?', (gid,)))


def garantir_guia(lg):
    linha = guia_do_lugar(lg['tipo'], lg['chave'])
    if linha:
        return linha
    agora = agora_iso()
    db.executar('INSERT OR IGNORE INTO holograma_guia (alvo_tipo, alvo_chave, criado_em, criado_por, atualizado_em, atualizado_por) '
                'VALUES (?, ?, ?, ?, ?, ?)', (lg['tipo'], lg['chave'], agora, quem(), agora, quem()))
    return guia_do_lugar(lg['tipo'], lg['chave'])


def situacao_publica(linha):
    """automatico (sem linha ou rascunho nunca publicado), publicado ou retirado."""
    if linha is None:
        return 'automatico'
    if linha['situacao'] == 'retirado':
        return 'retirado'
    if linha['publicado'] is not None and linha['situacao'] == 'publicado':
        return 'publicado'
    return 'automatico'


# =============================================================================================== fatos
def _lista(nomes, maximo=6):
    nomes = [n for n in nomes if n]
    if not nomes:
        return ''
    if len(nomes) > maximo:
        return '%s e mais %d' % (', '.join(nomes[:maximo]), len(nomes) - maximo)
    if len(nomes) == 1:
        return nomes[0]
    return '%s e %s' % (', '.join(nomes[:-1]), nomes[-1])


def _banheiros(b, predio_chave, andar=None):
    """Banheiros da planta publicada do prédio (pacote B), o do mesmo andar primeiro."""
    import interior
    pp = interior.predio_com_planta(b, predio_chave)
    if pp is None:
        return None
    itens = []
    for a in pp.andares:
        for e in pp.elementos(a):
            if e['tipo'] == 'banheiro':
                acessivel = e.get('acessivel') is True
                itens.append((a, e.get('rotulo') or ('Banheiro acessível' if acessivel else 'Banheiro'), acessivel))
    if not itens:
        return None
    itens.sort(key=lambda x: (x[0] != andar, x[0], not x[2], x[1]))
    textos = ['%s (%s)' % (r, interior.nome_andar(a).lower()) for a, r, _ in itens]
    return {'texto': _lista(textos, 3), 'acessivel': any(x[2] for x in itens)}


def fatos_do_lugar(lg):
    """Fatos automáticos do lugar, só com dados reais do app. [{'chave', 'rotulo', 'texto', 'icone', 'fonte', 'url'}]"""
    b = base()
    saida = []

    def add(chave, texto, fonte, url='', rotulo=None):
        if texto:
            padrao, ic = FATOS_AUTO[chave]
            saida.append({'chave': chave, 'rotulo': rotulo or padrao, 'texto': texto, 'icone': ic, 'fonte': fonte, 'url': url})

    if lg['tipo'] == 'sala':
        s = cadastro.sala(b, lg['chave'])
        if s is None:
            return []
        loc = s['local']
        try:
            import ocupacao
            ag = ocupacao.agora_da_sala(s['chave'], b)
        except Exception:  # noqa: BLE001 - sem o plano do NURCA, sem o cartão
            ag = None
        if ag and ag.get('situacao') == 'em_uso':
            add('agora', 'Turma até %s%s' % (ag['ate'], (' (%s)' % _lista(ag['cursos'], 2)) if ag.get('cursos') else ''),
                'Distribuição de salas do NURCA')
        elif ag and ag.get('situacao') == 'livre':
            add('agora', 'Livre agora no plano do NURCA', 'Distribuição de salas do NURCA')
        if s['andar'] is not None:
            onde = (' · %s' % (('Bloco %s' % loc.codigo) if loc.codigo else loc.nome)) if loc is not None else ''
            add('andar', cadastro.andar_nome(s['andar']) + onde, 'Cadastro do Mapa do Campus')
        if loc is not None:
            outras = [x['nome'] for x in cadastro.salas_do_local(b, loc.chave) if x['andar'] == s['andar'] and x['chave'] != s['chave']]
            add('mesmo_andar', _lista(outras), 'Cadastro do Mapa do Campus (NURCA e equipe)')
            ban = _banheiros(b, loc.chave, s['andar'])
            if ban:
                add('banheiros', ban['texto'], 'Planta publicada do prédio (levantamento da equipe)',
                    url_for('ar.guia', para='banheiro_acessivel' if ban['acessivel'] else 'banheiro'))
        add('horario', (s.get('horario_funcionamento') or '').strip(), 'Cadastro do Mapa do Campus')
        if s.get('capacidade') and cadastro.TIPOS.get(s['tipo'], {}).get('capacidade'):
            add('capacidade', '%d lugares' % s['capacidade'], 'Cadastro do Mapa do Campus')
        if s.get('recursos'):
            add('recursos', _lista([cadastro.RECURSOS.get(r, r) for r in s['recursos']]), 'Levantamento da equipe')
        sim = [nome for k, nome in cadastro.ACESSIBILIDADE_SALA.items() if (s.get('acessibilidade') or {}).get(k) is True]
        add('acessibilidade', _lista(sim, 3), 'Levantamento da equipe')
    elif lg['tipo'] == 'local' and lg.get('predio') is not None:
        loc = lg['predio']
        por_andar = OrderedDict()
        for s in cadastro.salas_do_local(b, loc.chave):
            por_andar.setdefault(s['andar'], []).append(s['nome'])
        if list(por_andar) == [None]:                    # andar ainda não levantado: só a lista
            add('salas', _lista(por_andar[None], 6), 'Cadastro do Mapa do Campus (NURCA e equipe)', rotulo='Salas e espaços')
        else:
            add('salas', ' · '.join('%s: %s' % (cadastro.andar_nome(a) if a is not None else 'Andar a conferir', _lista(n, 4))
                                    for a, n in por_andar.items()), 'Cadastro do Mapa do Campus (NURCA e equipe)')
        ban = _banheiros(b, loc.chave)
        if ban:
            add('banheiros', ban['texto'], 'Planta publicada do prédio (levantamento da equipe)',
                url_for('ar.guia', para='banheiro_acessivel' if ban['acessivel'] else 'banheiro'))
        add('horario', (loc.tags.get('opening_hours') or '').strip(), 'OpenStreetMap (opening_hours)')
        bl = cadastro.bloco(loc.chave)
        sim = [nome for k, nome in cadastro.ACESSIBILIDADE_BLOCO.items() if (bl.get('acessibilidade') or {}).get(k) is True]
        add('acessibilidade', _lista(sim, 3), 'Levantamento da equipe')
        niveis = loc.tags.get('building:levels') or bl.get('andares')
        if niveis:
            try:
                n = int(float(str(niveis).replace(',', '.')))
            except ValueError:
                n = 0
            if n > 0:
                add('andares', '1 andar (térreo)' if n == 1 else '%d andares' % n,
                    'Levantamento da equipe' if bl.get('andares') else 'OpenStreetMap (building:levels)')
    return saida


def ler_fatos_equipe(texto):
    """Fatos escritos pela equipe: um por linha, "rótulo: texto". Sem dado pessoal (e-mail, telefone, CPF)."""
    saida = []
    for n, linha in enumerate((texto or '').splitlines(), 1):
        linha = ' '.join(linha.split())
        if not linha:
            continue
        rotulo, sep, resto = linha.partition(':')
        if not sep or not rotulo.strip() or not resto.strip():
            raise ErroHolograma('Linha %d dos fatos: escreva "rótulo: texto" (ex.: "Atendimento: seg a sex, 8h às 17h").' % n)
        rotulo, resto = rotulo.strip(), resto.strip()
        if len(rotulo) > FATO_ROTULO_MAX or len(resto) > FATO_TEXTO_MAX:
            raise ErroHolograma('Linha %d dos fatos: até %d caracteres no rótulo e %d no texto.' % (n, FATO_ROTULO_MAX, FATO_TEXTO_MAX))
        if historias.RE_DADO_PESSOAL.search(linha):
            raise ErroHolograma('Linha %d dos fatos: tire e-mails, telefones ou CPF.' % n)
        saida.append({'rotulo': rotulo, 'texto': resto})
    if len(saida) > FATOS_EQUIPE_MAX:
        raise ErroHolograma('Use no máximo %d fatos escritos pela equipe.' % FATOS_EQUIPE_MAX)
    return saida


def escolher_fatos(lg, escolha):
    """Os fatos que o guia mostra: os automáticos escolhidos (todos, se a equipe ainda não escolheu) e os da equipe."""
    escolha = escolha if isinstance(escolha, dict) else {}
    auto = fatos_do_lugar(lg)
    chaves = escolha.get('auto')
    if isinstance(chaves, list):
        auto = [f for f in auto if f['chave'] in chaves]
    equipe = [{'chave': 'equipe-%d' % i, 'rotulo': f['rotulo'], 'texto': f['texto'], 'icone': 'info', 'fonte': 'Equipe do Mapa do Campus',
               'url': ''} for i, f in enumerate(escolha.get('equipe') or [], 1)
              if isinstance(f, dict) and f.get('rotulo') and f.get('texto')]
    return auto + equipe


# =============================================================================================== vídeos de pessoa
def video(vid):
    if not vid:
        return None
    r = db.um('SELECT * FROM holograma_video WHERE id = ?', (vid,))
    return dict(r) if r else None


def videos_do_guia(gid):
    return [dict(r) for r in db.todos('SELECT * FROM holograma_video WHERE guia_id = ? AND apagado_em IS NULL ORDER BY id DESC', (gid,))]


def apagar_video(v, motivo):
    _apagar_arquivo(v['arquivo'])
    db.executar('UPDATE holograma_video SET apagado_em = ?, motivo_apagado = ? WHERE id = ?', (agora_iso(), motivo[:200], v['id']))
    db.executar('UPDATE holograma_guia SET video_id = NULL WHERE video_id = ?', (v['id'],))


def limpar_revogados():
    """Vídeo ligado a uma autorização revogada (ou apagada) sai do disco na hora em que alguém abre o guia ou a equipe."""
    feitos = 0
    for r in db.todos('SELECT v.* FROM holograma_video v LEFT JOIN historia_autorizacao a ON a.id = v.autorizacao_id '
                      "WHERE v.apagado_em IS NULL AND v.autorizacao_id IS NOT NULL AND (a.id IS NULL OR a.situacao = 'revogada')"):
        apagar_video(dict(r), 'autorização revogada em %s' % config.hoje().strftime('%d/%m/%Y'))
        registrar('vídeo de pessoa apagado: autorização revogada', 'guia #%d: vídeo #%d' % (r['guia_id'], r['id']))
        feitos += 1
    return feitos


def video_no_disco(v, historia_id):
    """Vídeo ainda guardado, da história escolhida e sem autorização revogada (serve para a prévia da equipe)."""
    if not v or v['apagado_em'] or v['historia_id'] != historia_id:
        return False
    if v['autorizacao_id']:
        a = historias.autorizacao(v['autorizacao_id'])
        if a is None or a['situacao'] == 'revogada':
            return False
    p = caminho_video(v['arquivo'])
    return p is not None and p.is_file()


def video_valido(v, historia_id):
    """O vídeo pode ir ao público: arquivo no disco, da história escolhida, com transcrição e autorização assinada."""
    if not video_no_disco(v, historia_id) or len((v['transcricao'] or '').strip()) < 20:
        return False
    return autorizacao_cobre(historias.autorizacao(v['autorizacao_id']) if v['autorizacao_id'] else None, historia_id)


def _tamanho(n):
    return ('%.1f MB' % (n / 1024 / 1024)).replace('.', ',') if n >= 1024 * 1024 else '%d KB' % max(1, round(n / 1024))


def _revogar_com_videos(original):
    """historias.revogar (pacote C) também apaga do disco os vídeos de pessoa do guia ligados à autorização revogada."""
    def revogar(a, meio):
        resultado = original(a, meio)
        for r in db.todos('SELECT * FROM holograma_video WHERE autorizacao_id = ? AND apagado_em IS NULL', (a['id'],)):
            apagar_video(dict(r), 'autorização revogada em %s' % config.hoje().strftime('%d/%m/%Y'))
            registrar('vídeo de pessoa apagado: autorização revogada', 'guia #%d: vídeo #%d' % (r['guia_id'], r['id']))
        return resultado
    revogar.holograma = True
    revogar.__doc__ = original.__doc__
    return revogar


# =============================================================================================== o que a página mostra
def _frases_planas(paragrafos):
    return [{'texto': f, 'p': i} for i, par in enumerate(paragrafos) for f in par]


def montar(lg, previa=False):
    """Tudo o que /holograma precisa para o lugar: história, narração, legendas, fatos, vídeo e o JSON do navegador."""
    linha = guia_do_lugar(lg['tipo'], lg['chave'])
    estado = situacao_publica(linha)
    if previa and linha is not None:
        cfg, origem = {'historia_id': linha['historia_id'], 'fatos': linha['fatos'], 'video_id': linha['video_id']}, 'previa'
    elif estado == 'publicado':
        cfg, origem = linha['publicado'], 'publicado'
    else:
        cfg, origem = {}, estado
    fatos = escolher_fatos(lg, cfg.get('fatos'))
    d = {'lugar': lg, 'linha': linha, 'origem': origem, 'fatos': fatos, 'vazio': False, 'retirado': origem == 'retirado',
         'historia': None, 'p': None, 'video': None, 'legendas': [], 'narracao': '', 'narrador': '', 'js': None, 'avisos': []}
    if d['retirado']:
        return d
    pubs = historias.publicadas(lg['tipo'], lg['chave'])
    h = next((x for x in pubs if x['id'] == cfg.get('historia_id')), None) or (pubs[0] if pubs else None)
    if h is None:
        d['vazio'] = True
        return d
    p = historias.para_pagina(h)
    d.update(historia=h, p=p)
    v = video(cfg.get('video_id'))
    if v and (video_valido(v, h['id']) or (previa and video_no_disco(v, h['id']))):
        a = historias.autorizacao(v['autorizacao_id']) if v['autorizacao_id'] else None
        if not video_valido(v, h['id']):
            d['avisos'].append('O vídeo ainda não vai ao público: falta a autorização assinada com voz e imagem ou a transcrição.')
        pessoa = rotulo_pessoa(a) or 'pessoa sem autorização registrada'
        d['video'] = dict(v, pessoa=pessoa, url=url_for('holograma.video_arquivo', vid=v['id']))
        d['narracao'] = 'video'
        d['narrador'] = 'Vídeo de %s, com autorização' % pessoa if a else 'Vídeo sem autorização (só a equipe vê)'
        d['legendas'] = _frases_planas(historias.frases(v['transcricao'] or 'Transcrição ainda não escrita.'))
    elif p['audio']:
        d['narracao'] = 'gravacao'
        d['narrador'] = p['narrador']['rotulo']
        d['legendas'] = _frases_planas(p['frases'])
    else:
        d['narracao'] = 'sintetica'
        d['narrador'] = 'Voz sintética do navegador lendo o texto da equipe'
        d['legendas'] = [{'texto': h['titulo'], 'p': -1}] + _frases_planas(p['frases'])
    rota = url_for('publico.rota', para='%s:%s' % (lg['tipo'], lg['chave'])) if lg['tipo'] in ('sala', 'local') else ''
    d['js'] = {
        'lugar': {'nome': lg['nome'], 'tipo': lg['tipo'], 'chave': lg['chave'], 'tipo_nome': lg.get('tipo_nome', '')},
        'titulo': h['titulo'], 'narracao': d['narracao'], 'narrador': d['narrador'],
        'audio': url_for('acervo.midia_publica', hid=h['id'], mid=p['audio']['id']) if (p['audio'] and d['narracao'] == 'gravacao') else '',
        'audio_duracao': (p['audio'] or {}).get('duracao_s') if d['narracao'] == 'gravacao' else None,
        'video': ({k: d['video'][k] for k in ('url', 'largura_px', 'altura_px', 'duracao_s', 'cor_chave', 'tolerancia', 'pessoa', 'mime')}
                  if d['video'] else None),
        'legendas': d['legendas'],
        'fatos': [{'rotulo': f['rotulo'], 'texto': f['texto'], 'icone': f['icone'], 'url': f['url']} for f in fatos],
        'urls': {'historia': url_for('acervo.ver', hid=h['id']), 'lugar': lg['url'], 'rota': rota},
        'previa': origem == 'previa',
    }
    return d


def oferta(tipo, chave):
    """Para o convite "Ver o guia" nas páginas da sala e do prédio: {'url', 'titulo', 'narracao'} ou None."""
    if tipo not in TIPOS_LUGAR or not chave:
        return None
    try:
        linha = guia_do_lugar(tipo, chave)
        if situacao_publica(linha) == 'retirado':
            return None
        pubs = historias.publicadas(tipo, chave)
    except Exception:  # noqa: BLE001 - banco sem a migração 0008 (ex.: cópia antiga): a página continua sem o convite
        return None
    if not pubs:
        return None
    escolhida = (linha['publicado'] or {}).get('historia_id') if (linha and situacao_publica(linha) == 'publicado') else None
    h = next((x for x in pubs if x['id'] == escolhida), pubs[0])
    return {'url': url_for('holograma.ver', tipo=tipo, chave=chave), 'titulo': h['titulo']}


# =============================================================================================== cabeçalhos por rota
PERMISSOES_GUIA = {'camera': '(self)', 'accelerometer': '(self)', 'gyroscope': '(self)', 'magnetometer': '(self)',
                   'xr-spatial-tracking': '(self)'}
COM_CAMERA = {'holograma.ver', 'holograma.equipe_previa'}


@bp.after_request
def cabecalhos_da_rota(resposta):
    """Câmera, sensores de movimento e WebXR só no guia 3D. A CSP fica a padrão do site (o three.js não usa eval,
    workers nem blob:); a câmera vai ao <video> por srcObject, que a CSP não bloqueia."""
    if request.endpoint in COM_CAMERA and resposta.status_code < 400:
        import ar
        padrao = seguranca.cabecalhos(Response())
        resposta.headers['Permissions-Policy'] = ar.politica_permissoes(padrao.headers['Permissions-Policy'], PERMISSOES_GUIA)
    return resposta


@bp.before_request
def _modo_local():
    """Área da equipe do guia 3D: mesmo "modo local sem contas" das outras áreas da equipe."""
    if request.path.startswith('/equipe/') and getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


@bp.record_once
def _registrar(estado):
    estado.app.jinja_env.globals.update(holograma_oferta=oferta)
    import ar
    import uso
    uso.PAGINAS.update({'holograma.ver'})
    # /ar (pacote B): o guia com câmera ganha a sessão WebXR quando o celular tem (Android com ARCore)
    ar.POLITICAS['ar.guia']['permissoes'].setdefault('xr-spatial-tracking', '(self)')
    if not getattr(historias.revogar, 'holograma', False):
        historias.revogar = _revogar_com_videos(historias.revogar)
    import demonstracao                     # modo demonstração: o guia publicado no Bloco A07 e na Sala 2 (só no banco de teste)
    if preparar_demo not in getattr(demonstracao, 'PREPARAR_EXTRAS', [preparar_demo]):
        demonstracao.PREPARAR_EXTRAS.append(preparar_demo)


# =============================================================================================== páginas públicas
def _lugar_ou_404(tipo, chave):
    if tipo not in TIPOS_LUGAR:
        abort(404)
    lg = historias.lugar(tipo, chave)
    if lg is None:
        abort(404)
    return lg


@bp.get('/holograma/<tipo>/<path:chave>')
def ver(tipo, chave):
    lg = _lugar_ou_404(tipo, chave)
    if lg['chave'] != chave:
        return redirect(url_for('holograma.ver', tipo=tipo, chave=lg['chave'], **request.args), code=301)
    equipe = historias.equipe_ve()
    if not lg['publico'] and not equipe:
        abort(404)
    limpar_revogados()
    previa = request.args.get('previa') == '1' and equipe
    d = montar(lg, previa=previa)
    resp = current_app.make_response(render_template('holograma_ver.html', lg=lg, d=d, previa=previa,
                                                     modo_texto=request.args.get('modo') == 'texto'))
    if previa or not lg['publico']:
        resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.get('/holograma/video/<int:vid>')
def video_arquivo(vid):
    """Vídeo de pessoa: só do guia publicado (a equipe vê o do rascunho), com autorização assinada; Range para o Safari."""
    limpar_revogados()
    v = video(vid)
    if v is None or v['apagado_em'] or not video_no_disco(v, v['historia_id']):
        abort(404)
    linha = guia_por_id(v['guia_id'])
    if linha is None:
        abort(404)
    equipe = historias.equipe_ve()
    publico = (situacao_publica(linha) == 'publicado' and linha['publicado'].get('video_id') == v['id'] and video_valido(v, v['historia_id']))
    if publico:
        lg = historias.lugar(linha['alvo_tipo'], linha['alvo_chave'])
        h = historias.historia(v['historia_id'])
        publico = lg is not None and lg['publico'] and h is not None and h['situacao'] == 'publicada'
    if not (publico or equipe):
        abort(404)
    p = caminho_video(v['arquivo'])
    if p is None or not p.is_file():
        abort(404)
    resp = send_file(p, mimetype=v['mime'], conditional=True, etag=True, max_age=0,
                     download_name='guia-%d-video-%d.%s' % (v['guia_id'], v['id'], v['arquivo'].rsplit('.', 1)[1]))
    resp.headers['Cache-Control'] = 'no-cache' if publico else 'private, no-store'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    resp.headers['Content-Security-Policy'] = "default-src 'none'; sandbox"
    return resp


# =============================================================================================== equipe
def lugares_com_historia():
    """Lugares com história publicada ou com guia configurado, para a lista da equipe."""
    vistos = OrderedDict()
    for h in historias.publicadas():
        vistos.setdefault((h['alvo_tipo'], h['alvo_chave']), []).append(h)
    for r in db.todos('SELECT alvo_tipo, alvo_chave FROM holograma_guia ORDER BY atualizado_em DESC'):
        vistos.setdefault((r['alvo_tipo'], r['alvo_chave']), [])
    saida = []
    for (tipo, chave), hs in vistos.items():
        lg = historias.lugar(tipo, chave)
        if lg is None:
            continue
        linha = guia_do_lugar(tipo, chave)
        estado = situacao_publica(linha)
        if linha is not None and linha['situacao'] == 'rascunho' and linha['publicado'] is None:
            estado_equipe = 'rascunho'
        else:
            estado_equipe = estado
        v = video(linha['video_id']) if linha else None
        saida.append({'lugar': lg, 'linha': linha, 'historias': hs, 'situacao': estado_equipe, 'video': v,
                      'alterado': bool(linha and linha['alterado_depois'] and estado == 'publicado')})
    saida.sort(key=lambda x: (x['situacao'] != 'rascunho', x['lugar']['nome'].lower()))
    return saida


def pendencias(linha, lg):
    """O que falta para publicar o rascunho do guia."""
    falta = []
    pubs = historias.publicadas(lg['tipo'], lg['chave'])
    if not pubs:
        falta.append('O lugar precisa de uma história publicada (Histórias, na área da equipe).')
        return falta
    hid = linha['historia_id'] or pubs[0]['id']
    if linha['historia_id'] and not any(h['id'] == linha['historia_id'] for h in pubs):
        falta.append('A história escolhida não está mais publicada: escolha outra.')
    if linha['video_id']:
        v = video(linha['video_id'])
        if v is None or v['apagado_em']:
            falta.append('O vídeo escolhido foi apagado: envie outro ou tire o vídeo.')
        else:
            if v['historia_id'] != hid:
                falta.append('O vídeo é de outra história: envie o vídeo desta história ou tire o vídeo.')
            if len((v['transcricao'] or '').strip()) < 20:
                falta.append('Escreva a transcrição do vídeo (o que a pessoa fala; vira a legenda).')
            a = historias.autorizacao(v['autorizacao_id']) if v['autorizacao_id'] else None
            if not autorizacao_cobre(a, v['historia_id']):
                falta.append('Ligue o vídeo a uma autorização assinada que cubra voz e imagem (termo do pacote de histórias).')
    return falta


def _lugar_do_formulario():
    tipo, _, chave = (request.values.get('lugar') or '').partition(':')
    lg = historias.lugar(tipo, chave) if tipo in TIPOS_LUGAR and chave else None
    if lg is None:
        abort(404)
    return lg


@bp.get('/equipe/holograma')
@seguranca.so_equipe
def equipe_lista():
    limpar_revogados()
    itens = lugares_com_historia()
    contagem = {}
    for it in itens:
        contagem[it['situacao']] = contagem.get(it['situacao'], 0) + 1
    return render_template('holograma_equipe_lista.html', itens=itens, contagem=contagem, SITUACOES=SITUACOES,
                           CLASSE_SITUACAO=CLASSE_SITUACAO)


@bp.get('/equipe/holograma/lugar')
@seguranca.so_equipe
def equipe_lugar():
    lg = _lugar_do_formulario()
    limpar_revogados()
    linha = guia_do_lugar(lg['tipo'], lg['chave'])
    pubs = historias.publicadas(lg['tipo'], lg['chave'])
    hid = (linha['historia_id'] if linha else None) or (pubs[0]['id'] if pubs else None)
    escolha = (linha or {}).get('fatos') or {}
    auto = fatos_do_lugar(lg)
    marcadas = escolha.get('auto') if isinstance(escolha.get('auto'), list) else [f['chave'] for f in auto]
    equipe_txt = '\n'.join('%s: %s' % (f['rotulo'], f['texto']) for f in (escolha.get('equipe') or []))
    videos = videos_do_guia(linha['id']) if linha else []
    for v in videos:
        v['autorizacao'] = historias.autorizacao(v['autorizacao_id']) if v['autorizacao_id'] else None
        v['valido'] = video_valido(v, v['historia_id'])
    log = [dict(r) for r in db.todos("SELECT * FROM auditoria WHERE categoria = 'holograma' AND detalhe LIKE ? ORDER BY id DESC LIMIT 12",
                                     ('%%%s:%s%%' % (lg['tipo'], lg['chave']),))]
    if linha:
        log += [dict(r) for r in db.todos("SELECT * FROM auditoria WHERE categoria = 'holograma' AND detalhe LIKE ? ORDER BY id DESC LIMIT 12",
                                          ('guia #%d:%%' % linha['id'],))]
        log = sorted({r['id']: r for r in log}.values(), key=lambda r: -r['id'])[:12]
    return render_template('holograma_equipe_lugar.html', lg=lg, linha=linha, pubs=pubs, hid=hid, auto=auto, marcadas=marcadas,
                           equipe_txt=equipe_txt, videos=videos, autorizacoes=autorizacoes_para_video(hid) if hid else [],
                           falta=pendencias(linha, lg) if linha else (['O lugar precisa de uma história publicada.'] if not pubs else []),
                           estado=situacao_publica(linha), SITUACOES=SITUACOES, CLASSE_SITUACAO=CLASSE_SITUACAO, log=log,
                           VIDEO_MAX=VIDEO_MAX, PARTE_MAX=PARTE_MAX, SIMPLES_MAX=SIMPLES_MAX, COR_PADRAO=COR_PADRAO)


def _voltar(lg, ancora=''):
    return redirect(url_for('holograma.equipe_lugar', lugar='%s:%s' % (lg['tipo'], lg['chave'])) + ancora)


def _rotulo(lg):
    return '%s:%s' % (lg['tipo'], lg['chave'])


def salvar_rascunho(lg, form):
    pubs = historias.publicadas(lg['tipo'], lg['chave'])
    try:
        hid = int(form.get('historia') or 0) or None
    except ValueError:
        hid = None
    if hid is not None and not any(h['id'] == hid for h in pubs):
        raise ErroHolograma('Escolha uma história publicada deste lugar.')
    validas = set(FATOS_AUTO)
    auto = [k for k in form.getlist('fato') if k in validas]
    equipe = ler_fatos_equipe(form.get('fatos_equipe'))
    linha = garantir_guia(lg)
    vid = linha['video_id']
    if form.get('video') is not None:
        try:
            vid = int(form.get('video') or 0) or None
        except ValueError:
            vid = None
        v = video(vid)
        if vid and (v is None or v['guia_id'] != linha['id'] or v['apagado_em']):
            raise ErroHolograma('Escolha um vídeo da lista.')
    fatos = json.dumps({'auto': auto, 'equipe': equipe}, ensure_ascii=False)
    db.executar('UPDATE holograma_guia SET historia_id = ?, fatos = ?, video_id = ?, alterado_depois = ?, atualizado_em = ?, atualizado_por = ? '
                'WHERE id = ?', (hid, fatos, vid, 1 if linha['publicado'] is not None else 0, agora_iso(), quem(), linha['id']))
    registrar('guia 3D salvo', 'guia #%d: %s (%s), história %s, %d fato(s) automático(s), %d da equipe%s' % (
        linha['id'], lg['nome'], _rotulo(lg), ('#%d' % hid) if hid else 'mais recente', len(auto), len(equipe),
        (', vídeo #%d' % vid) if vid else ''))
    return guia_por_id(linha['id'])


@bp.post('/equipe/holograma/lugar')
@seguranca.requer('editar')
def equipe_salvar():
    lg = _lugar_do_formulario()
    try:
        salvar_rascunho(lg, request.form)
    except ErroHolograma as e:
        flash(str(e), 'erro')
        return _voltar(lg)
    flash('Rascunho do guia salvo. Veja a prévia e peça à coordenação para publicar.', 'ok')
    return _voltar(lg)


@bp.post('/equipe/holograma/<int:gid>/publicar')
@seguranca.requer('publicar')
def equipe_publicar(gid):
    linha = guia_por_id(gid) or abort(404)
    lg = historias.lugar(linha['alvo_tipo'], linha['alvo_chave']) or abort(404)
    falta = pendencias(linha, lg)
    if falta:
        flash('Ainda falta: ' + ' '.join(falta), 'erro')
        return _voltar(lg)
    pubs = historias.publicadas(lg['tipo'], lg['chave'])
    hid = linha['historia_id'] or pubs[0]['id']
    copia = {'historia_id': hid, 'fatos': linha['fatos'], 'video_id': linha['video_id']}
    agora = agora_iso()
    db.executar("UPDATE holograma_guia SET situacao = 'publicado', publicado = ?, alterado_depois = 0, publicado_em = ?, publicado_por = ?, "
                "motivo_retirada = '', atualizado_em = ? WHERE id = ?", (json.dumps(copia, ensure_ascii=False), agora, quem(), agora, gid))
    registrar('guia 3D publicado', 'guia #%d: %s (%s), história #%d%s' % (gid, lg['nome'], _rotulo(lg), hid,
                                                                          (', vídeo #%d' % linha['video_id']) if linha['video_id'] else ''))
    flash('Guia publicado: quem ler o QR code de %s já vê.' % lg['nome'], 'ok')
    return _voltar(lg)


@bp.post('/equipe/holograma/<int:gid>/retirar')
@seguranca.requer('editar')
def equipe_retirar(gid):
    linha = guia_por_id(gid) or abort(404)
    lg = historias.lugar(linha['alvo_tipo'], linha['alvo_chave']) or abort(404)
    motivo = ' '.join((request.form.get('motivo') or '').split())[:MOTIVO_MAX]
    if len(motivo) < 5:
        flash('Escreva o motivo (pelo menos 5 caracteres).', 'erro')
        return _voltar(lg)
    agora = agora_iso()
    db.executar("UPDATE holograma_guia SET situacao = 'retirado', retirado_em = ?, motivo_retirada = ?, atualizado_em = ?, atualizado_por = ? "
                'WHERE id = ?', (agora, motivo, agora, quem(), gid))
    registrar('guia 3D retirado do ar', 'guia #%d: %s (%s): %s' % (gid, lg['nome'], _rotulo(lg), motivo))
    flash('Guia retirado do ar. A página do lugar mostra "guia fora do ar" até a coordenação publicar de novo.', 'ok')
    return _voltar(lg)


@bp.get('/equipe/holograma/<int:gid>/previa')
@seguranca.so_equipe
def equipe_previa(gid):
    """Prévia do rascunho (o que o público vai ver depois de publicado)."""
    linha = guia_por_id(gid) or abort(404)
    lg = historias.lugar(linha['alvo_tipo'], linha['alvo_chave']) or abort(404)
    limpar_revogados()
    d = montar(lg, previa=True)
    resp = current_app.make_response(render_template('holograma_ver.html', lg=lg, d=d, previa=True,
                                                     modo_texto=request.args.get('modo') == 'texto'))
    resp.headers['Cache-Control'] = 'no-store'
    return resp


# ----------------------------------------------------------------------------------------------- vídeo: envio
def _historia_do_guia(linha, lg):
    pubs = historias.publicadas(lg['tipo'], lg['chave'])
    hid = linha['historia_id'] or (pubs[0]['id'] if pubs else None)
    if hid is None or not any(h['id'] == hid for h in pubs):
        raise ErroHolograma('Escolha e salve uma história publicada antes de enviar o vídeo.')
    return hid


def _autorizacao_do_form(valor, hid):
    try:
        aid = int(valor or 0) or None
    except ValueError:
        aid = None
    if aid is None:
        return None
    a = historias.autorizacao(aid)
    if not a or a['historia_id'] != hid or a['situacao'] == 'revogada' or not (a['usa_imagem'] and a['usa_voz']):
        raise ErroHolograma('Escolha uma autorização desta história que cubra voz e imagem.')
    return aid


def _texto_transcricao(valor):
    t = (valor or '').replace('\r\n', '\n').strip()
    if len(t) > TRANSCRICAO_MAX:
        raise ErroHolograma('A transcrição passa de %d caracteres.' % TRANSCRICAO_MAX)
    return t


def _cor(valor):
    valor = (valor or COR_PADRAO).strip()
    if not RE_COR.match(valor):
        raise ErroHolograma('Cor do fundo inválida (use o seletor).')
    return valor.lower()


def _tolerancia(valor):
    try:
        t = float(str(valor or '0.12').replace(',', '.'))
    except ValueError:
        raise ErroHolograma('Tolerância inválida.') from None
    return min(0.4, max(0.02, t))


def salvar_video(linha, lg, dados, form, nome_original=''):
    hid = _historia_do_guia(linha, lg)
    info = conferir_video(dados)
    aid = _autorizacao_do_form(form.get('autorizacao'), hid)
    transcricao = _texto_transcricao(form.get('transcricao'))
    cor, tol = _cor(form.get('cor')), _tolerancia(form.get('tolerancia'))
    nome = _guardar(dados, info['ext'])
    cur = db.executar('INSERT INTO holograma_video (guia_id, historia_id, autorizacao_id, arquivo, mime, bytes, sha256, codec, largura_px, '
                      'altura_px, duracao_s, transcricao, cor_chave, tolerancia, nome_original, criado_em, criado_por) '
                      'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                      (linha['id'], hid, aid, nome, info['mime'], len(dados), hashlib.sha256(dados).hexdigest(), info['codec'],
                       info['largura'], info['altura'], info['duracao'], transcricao, cor, tol, (nome_original or '')[:120], agora_iso(), quem()))
    vid = cur.lastrowid
    for antigo in videos_do_guia(linha['id']):
        if antigo['id'] != vid and not (linha['publicado'] or {}).get('video_id') == antigo['id']:
            apagar_video(antigo, 'substituído por um vídeo novo')
    db.executar('UPDATE holograma_guia SET video_id = ?, historia_id = COALESCE(historia_id, ?), alterado_depois = ?, atualizado_em = ?, '
                'atualizado_por = ? WHERE id = ?', (vid, hid, 1 if linha['publicado'] is not None else 0, agora_iso(), quem(), linha['id']))
    registrar('vídeo de pessoa enviado', 'guia #%d: vídeo #%d de %s (%s, %s, %s)' % (
        linha['id'], vid, lg['nome'], info['mime'], CODECS_MP4.get(info['codec'], info['codec']), _tamanho(len(dados))))
    return vid


def _guia_e_lugar(gid):
    linha = guia_por_id(gid) or abort(404)
    lg = historias.lugar(linha['alvo_tipo'], linha['alvo_chave']) or abort(404)
    return linha, lg


@bp.post('/equipe/holograma/<int:gid>/video')
@seguranca.requer('editar')
def equipe_video_simples(gid):
    """Envio sem JavaScript (até 2,5 MB pelo limite do app); com JavaScript o vídeo vai em partes de 1 MB."""
    linha, lg = _guia_e_lugar(gid)
    arquivo = request.files.get('arquivo')
    try:
        dados = arquivo.read(SIMPLES_MAX + 1) if arquivo and arquivo.filename else b''
        if len(dados) > SIMPLES_MAX:
            raise ErroHolograma('Sem JavaScript o envio vai até 2,5 MB. Ligue o JavaScript para enviar vídeos maiores (até 30 MB).')
        salvar_video(linha, lg, dados, request.form, arquivo.filename if arquivo else '')
    except ErroHolograma as e:
        flash(str(e), 'erro')
        return _voltar(lg, '#video')
    flash('Vídeo guardado. Confira a prévia do fundo verde e a autorização.', 'ok')
    return _voltar(lg, '#video')


@bp.post('/equipe/holograma/<int:gid>/video/envio')
@seguranca.requer('editar')
def equipe_envio(gid):
    linha, lg = _guia_e_lugar(gid)
    try:
        _historia_do_guia(linha, lg)
        total = int(request.form.get('total') or 0)
    except ErroHolograma as e:
        return jsonify({'erro': str(e)}), 400
    except ValueError:
        return jsonify({'erro': 'Tamanho do arquivo inválido.'}), 400
    if total <= 0 or total > VIDEO_MAX:
        return jsonify({'erro': 'O vídeo precisa ter até 30 MB.'}), 400
    limpar_orfaos()
    token = secrets.token_urlsafe(24)
    (pasta_videos() / ('%s.parte' % token)).write_bytes(b'')
    db.executar('INSERT INTO holograma_envio (token, guia_id, total, nome_original, criado_em, criado_por) VALUES (?, ?, ?, ?, ?, ?)',
                (token, gid, total, (request.form.get('nome') or '')[:120], agora_iso(), quem()))
    return jsonify({'envio': token, 'parte_max': PARTE_MAX})


def _envio(gid, token):
    if not RE_TOKEN.match(token or ''):
        abort(404)
    e = db.um('SELECT * FROM holograma_envio WHERE token = ? AND guia_id = ?', (token, gid))
    if e is None or e['criado_por'] != quem():
        abort(404)
    return dict(e)


@bp.post('/equipe/holograma/<int:gid>/video/envio/<token>/<int:n>')
@seguranca.requer('editar')
def equipe_envio_parte(gid, token, n):
    e = _envio(gid, token)
    if (request.content_length or 0) > PARTE_MAX:
        return jsonify({'erro': 'Cada parte precisa ter até 1 MB.'}), 413
    dados = request.get_data(cache=False)
    if n == e['partes'] - 1:
        return jsonify({'recebido': e['recebido']})         # a resposta da parte anterior se perdeu e o navegador mandou de novo
    if n != e['partes']:
        return jsonify({'erro': 'Parte fora de ordem (esperava a parte %d).' % e['partes']}), 400
    if not dados or len(dados) > PARTE_MAX:
        return jsonify({'erro': 'Cada parte precisa ter até 1 MB.'}), 400
    if e['recebido'] + len(dados) > e['total']:
        return jsonify({'erro': 'O arquivo passou do tamanho informado.'}), 400
    if n == 0 and tipo_video(dados[:64]) is None:
        return jsonify({'erro': 'O arquivo não é MP4 nem WebM (conferimos o conteúdo, não só o nome).'}), 400
    with open(pasta_videos() / ('%s.parte' % token), 'ab') as f:
        f.write(dados)
    db.executar('UPDATE holograma_envio SET recebido = recebido + ?, partes = partes + 1 WHERE token = ?', (len(dados), token))
    return jsonify({'recebido': e['recebido'] + len(dados)})


@bp.post('/equipe/holograma/<int:gid>/video/envio/<token>/fim')
@seguranca.requer('editar')
def equipe_envio_fim(gid, token):
    e = _envio(gid, token)
    linha, lg = _guia_e_lugar(gid)
    arquivo = pasta_videos() / ('%s.parte' % token)
    try:
        if e['recebido'] != e['total'] or not arquivo.is_file():
            raise ErroHolograma('O envio não terminou: faltam %d bytes.' % (e['total'] - e['recebido']))
        salvar_video(linha, lg, arquivo.read_bytes(), request.form, e['nome_original'])
    except ErroHolograma as erro:
        return jsonify({'erro': str(erro)}), 400
    finally:
        arquivo.unlink(missing_ok=True)
        db.executar('DELETE FROM holograma_envio WHERE token = ?', (token,))
    flash('Vídeo guardado. Confira a prévia do fundo verde e a autorização.', 'ok')
    return jsonify({'ok': True, 'proximo': url_for('holograma.equipe_lugar', lugar=_rotulo(lg)) + '#video'})


@bp.post('/equipe/holograma/<int:gid>/video/<int:vid>')
@seguranca.requer('editar')
def equipe_video_salvar(gid, vid):
    linha, lg = _guia_e_lugar(gid)
    v = video(vid)
    if v is None or v['guia_id'] != gid or v['apagado_em']:
        abort(404)
    try:
        aid = _autorizacao_do_form(request.form.get('autorizacao'), v['historia_id'])
        transcricao = _texto_transcricao(request.form.get('transcricao'))
        cor, tol = _cor(request.form.get('cor')), _tolerancia(request.form.get('tolerancia'))
    except ErroHolograma as e:
        flash(str(e), 'erro')
        return _voltar(lg, '#video')
    db.executar('UPDATE holograma_video SET autorizacao_id = ?, transcricao = ?, cor_chave = ?, tolerancia = ? WHERE id = ?',
                (aid, transcricao, cor, tol, vid))
    if linha['publicado'] is not None:
        db.executar('UPDATE holograma_guia SET alterado_depois = 1 WHERE id = ?', (gid,))
    registrar('vídeo de pessoa alterado', 'guia #%d: vídeo #%d (autorização %s, transcrição com %d caracteres)' % (
        gid, vid, ('#%d' % aid) if aid else 'nenhuma', len(transcricao)))
    flash('Dados do vídeo salvos.', 'ok')
    return _voltar(lg, '#video')


@bp.post('/equipe/holograma/<int:gid>/video/<int:vid>/apagar')
@seguranca.requer('editar')
def equipe_video_apagar(gid, vid):
    linha, lg = _guia_e_lugar(gid)
    v = video(vid)
    if v is None or v['guia_id'] != gid or v['apagado_em']:
        abort(404)
    if (linha['publicado'] or {}).get('video_id') == vid and situacao_publica(linha) == 'publicado':
        flash('Este vídeo está no ar. Retire o guia do ar ou publique o rascunho sem o vídeo antes de apagar.', 'erro')
        return _voltar(lg, '#video')
    apagar_video(v, 'apagado pela equipe')
    registrar('vídeo de pessoa apagado', 'guia #%d: vídeo #%d' % (gid, vid))
    flash('Vídeo apagado do servidor.', 'ok')
    return _voltar(lg, '#video')


# =============================================================================================== demonstração
def preparar_demo(b, criados):
    """Modo demonstração (só no banco da demonstração): guia publicado no Bloco A07, com a história lida pela voz
    sintética, e na Sala 2, com a gravação de teste e fatos escritos pela equipe. Rodar de novo não duplica nada."""
    import demonstracao
    if db.um('SELECT 1 FROM holograma_guia'):
        return
    feitos = 0
    loc = b.local(demonstracao.PREDIO)
    for tipo, chave, fatos_equipe in (
            ('local', loc.chave if loc else demonstracao.PREDIO, []),
            ('sala', demonstracao.SALAS_A07['s2'], [{'rotulo': 'Demonstração LASI', 'texto': 'Fato escrito pela equipe para mostrar o cartão.'}])):
        pubs = historias.publicadas(tipo, chave)
        lg = historias.lugar(tipo, chave)
        if not pubs or lg is None:
            continue
        g.usuario = None
        demonstracao._como('equipe')
        linha = garantir_guia(lg)
        db.executar('UPDATE holograma_guia SET historia_id = ?, fatos = ? WHERE id = ?',
                    (pubs[0]['id'], json.dumps({'auto': list(FATOS_AUTO), 'equipe': fatos_equipe}, ensure_ascii=False), linha['id']))
        registrar('guia 3D salvo', 'guia #%d: %s (%s), %s' % (linha['id'], lg['nome'], _rotulo(lg), demonstracao.MARCA))
        demonstracao._como('admin')
        linha = guia_por_id(linha['id'])
        copia = {'historia_id': pubs[0]['id'], 'fatos': linha['fatos'], 'video_id': None}
        db.executar("UPDATE holograma_guia SET situacao = 'publicado', publicado = ?, publicado_em = ?, publicado_por = ? WHERE id = ?",
                    (json.dumps(copia, ensure_ascii=False), agora_iso(), quem(), linha['id']))
        registrar('guia 3D publicado', 'guia #%d: %s (%s), %s' % (linha['id'], lg['nome'], _rotulo(lg), demonstracao.MARCA))
        feitos += 1
    if feitos:
        criados['holograma_guia'] = feitos


# =============================================================================================== contas do guia com câmera
# Espelho de static/js/ar_nav_calc.js (os testes conferem que as duas dão o mesmo resultado).
def _norm360(a):
    return a % 360.0


def angulo_relativo(novo, antigo):
    d = (novo - antigo) % 360.0
    return d - 360.0 if d > 180.0 else d


class FiltroRumo:
    """Filtro de Kalman simples do rumo da bússola (graus, 0 = norte), com a volta de 360 graus tratada na inovação.

    Estado: o rumo e a variância. Predição: o rumo fica parado e a variância cresce Q por segundo (a pessoa pode virar).
    Medida: o rumo da bússola com variância R (a precisão do iPhone, quando vem, ao quadrado; senão R padrão).
    Manobra: inovação acima de 3 desvios soma o quadrado dela à variância, para seguir uma virada de verdade em
    poucos eventos sem tremer quando a pessoa está parada. dt mínimo de 1/60 s (eventos em rajada contam como 60 Hz)."""

    def __init__(self, q=900.0, r=100.0, dt_min=1 / 60.0, dt_max=1.0):
        self.q, self.r, self.dt_min, self.dt_max = q, r, dt_min, dt_max
        self.x = None
        self.p = 0.0
        self.t = None

    def passo(self, z, precisao=None, t_ms=None):
        if z is None or (isinstance(z, float) and math.isnan(z)):
            return self.x
        r = precisao * precisao if (precisao is not None and precisao > 0) else self.r
        if self.x is None:
            self.x, self.p, self.t = _norm360(z), r, t_ms
            return self.x
        dt = self.dt_min if (t_ms is None or self.t is None) else (t_ms - self.t) / 1000.0
        dt = min(self.dt_max, max(self.dt_min, dt))
        self.t = t_ms
        self.p += self.q * dt
        inov = angulo_relativo(z, self.x)
        if abs(inov) > 3.0 * math.sqrt(self.p + r):
            self.p += inov * inov
        k = self.p / (self.p + r)
        self.x = _norm360(self.x + k * inov)
        self.p = (1.0 - k) * self.p
        return self.x


def _dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def projetar_na_linha(pts, p):
    """Como GuiaCalc.projetar: {'s': metros desde o começo, 'd': distância até a linha}."""
    melhor, acum = None, 0.0
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        c2 = dx * dx + dy * dy
        comp = math.sqrt(c2)
        t = 0.0 if c2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / c2))
        q = (a[0] + t * dx, a[1] + t * dy)
        d = _dist(p, q)
        if melhor is None or d < melhor['d'] - 1e-9:
            melhor = {'s': acum + t * comp, 'd': d}
        acum += comp
    return melhor or {'s': 0.0, 'd': _dist(p, pts[0]) if pts else 0.0}


def ponto_na_linha(pts, s):
    acum = 0.0
    for k in range(len(pts) - 1):
        comp = _dist(pts[k], pts[k + 1])
        if acum + comp >= s:
            t = (s - acum) / comp if comp else 0.0
            return (pts[k][0] + (pts[k + 1][0] - pts[k][0]) * t, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * t)
        acum += comp
    return tuple(pts[-1])


def comprimento(pts):
    return sum(_dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def marcos_a_frente(pts, pos, rumo, espaco=2.0, alcance=24.0):
    """Marcas da trilha no chão à frente na rota, a partir da posição (metros, leste e norte) e do rumo do celular.
    Cada marca: (distância, ângulo relativo ao celular em graus, positivo à direita). Para na chegada."""
    if len(pts) < 2:
        return []
    s0 = projetar_na_linha(pts, pos)['s']
    total = comprimento(pts)
    saida = []
    s = s0 + espaco
    while s <= min(total, s0 + alcance) + 1e-9:
        q = ponto_na_linha(pts, s)
        d = _dist(pos, q)
        if d >= 0.5:
            rumo_q = math.degrees(math.atan2(q[0] - pos[0], q[1] - pos[1])) % 360.0
            saida.append((round(d, 3), round(angulo_relativo(rumo_q, rumo), 3)))
        s += espaco
    return saida


def aviso_de_curva(metros_ate_curva, seta_seguinte, ja_avisou, antecedencia=8.0):
    """Vibração antes da curva: padrão por lado (direita dois toques curtos, esquerda um longo) ou None."""
    if ja_avisou or metros_ate_curva is None or metros_ate_curva > antecedencia or metros_ate_curva < 0:
        return None
    return {'direita': [40, 60, 40], 'esquerda': [160], 'volta': [60, 40, 60, 40, 60]}.get(seta_seguinte)
