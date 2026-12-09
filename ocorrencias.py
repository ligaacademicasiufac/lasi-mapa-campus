"""Ocorrências no campus, no estilo do Waze (pedido da equipe LASI, 07/12/2026).

Quem reporta:
- problemas de estrutura e "outro": e-mail da UFAC confirmado por um link de uso único (estudantes e servidores);
  na demonstração, a persona "Estudante";
- segurança (furto ou roubo, pessoa suspeita, briga, assédio, área escura): também sem se identificar. Antes do
  formulário aparece a faixa de emergência (190, 193, 192; 180 para violência contra a mulher). O mapa não chama ninguém.
Em 3 toques: categoria, lugar (localização atual, ponto no mapa, prédio da lista ou a sala do QR) e foto (até 3,
comprimidas no navegador, metadados retirados também no servidor) com um texto curto.

Camada pública (/api/ocorrencias.json): só ocorrências abertas e dentro da validade da categoria, sem texto, sem foto e
sem quem reportou. Segurança: só depois de ATRASO_SEGURANCA_H horas e como área aproximada (célula de ~CELULA_M m);
assédio nunca aparece no mapa público. "Também vi isso" (+1) estende a validade; três "Já foi resolvido" fecham uma
ocorrência de estrutura (a equipe pode reabrir).

Equipe (/equipe/ocorrencias): fila com filtros, mapa de calor, galeria, situação com linha do tempo, setor, notas
internas, e-mail para quem reportou pela caixa de saída, CSV, prazo (SLA) por categoria e auditoria. Detalhes das
ocorrências de segurança (texto, fotos e ponto exato) só para quem tem a permissão "ocorrencias_seguranca" (hoje, a
administração). Retenção (LGPD): rotina "limpeza" (tarefas.py) anonimiza quem reportou e apaga fotos e textos vencidos.
Web Push não foi feito: precisa de chaves VAPID e de criptografia (ECDSA P-256 e aes128gcm) que a biblioteca padrão do
Python não tem; ficam as notificações no app e o e-mail (PRODUCAO.md).
"""
import csv
import hashlib
import io
import math
import os
import re
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from flask import (Blueprint, Response, abort, current_app, flash, g, jsonify, redirect, render_template, request, send_file,
                   session, url_for)

import auditoria
import cadastro
import config
import contas
import db
import emails
import geo
import seguranca

bp = Blueprint('ocorrencias', __name__)
bp_equipe = Blueprint('ocorrencias_equipe', __name__, url_prefix='/equipe/ocorrencias')

GRUPOS = {'estrutura': 'Estrutura', 'seguranca': 'Segurança', 'outro': 'Outro'}
# chave: grupo, nome, ícone, validade na camada pública (dias), prazo da equipe (horas), setor sugerido, como aparece no mapa
CATEGORIAS = {
    'goteira': ('estrutura', 'Goteira', 'droplet', 30, 72, 'prefcam', 'ponto'),
    'infiltracao': ('estrutura', 'Infiltração ou mofo', 'droplet', 60, 168, 'prefcam', 'ponto'),
    'rachadura': ('estrutura', 'Rachadura', 'construction', 90, 168, 'prefcam', 'ponto'),
    'piso': ('estrutura', 'Piso quebrado ou buraco', 'construction', 60, 120, 'prefcam', 'ponto'),
    'iluminacao': ('estrutura', 'Iluminação queimada', 'lightbulb', 30, 72, 'prefcam', 'ponto'),
    'eletrica': ('estrutura', 'Elétrica (fio exposto, tomada)', 'zap', 15, 24, 'prefcam', 'ponto'),
    'porta_janela': ('estrutura', 'Porta ou janela', 'door-open', 30, 120, 'prefcam', 'ponto'),
    'acessibilidade': ('estrutura', 'Acessibilidade (rampa, piso tátil)', 'accessibility', 60, 120, 'prefcam', 'ponto'),
    'banheiro': ('estrutura', 'Banheiro com defeito', 'bath', 14, 48, 'limpeza', 'ponto'),
    'limpeza': ('estrutura', 'Limpeza', 'sparkles', 7, 24, 'limpeza', 'ponto'),
    'ar_condicionado': ('estrutura', 'Ar-condicionado', 'wind', 30, 120, 'prefcam', 'ponto'),
    'furto_roubo': ('seguranca', 'Furto ou roubo', 'shield-alert', 14, 4, 'seguranca', 'area'),
    'pessoa_suspeita': ('seguranca', 'Pessoa em atitude suspeita', 'eye', 1, 2, 'seguranca', 'area'),
    'briga': ('seguranca', 'Briga ou agressão', 'shield-alert', 2, 2, 'seguranca', 'area'),
    'assedio': ('seguranca', 'Assédio', 'shield-alert', 0, 4, 'seguranca', 'nao'),
    'area_escura': ('seguranca', 'Área escura ou isolada', 'moon', 60, 168, 'seguranca', 'area'),
    'outro': ('outro', 'Outro problema', 'flag', 14, 168, '', 'ponto'),
}
SETORES = {'prefcam': 'PREFCAM (Prefeitura do Campus)', 'seguranca': 'Segurança do campus', 'nti': 'NTI', 'limpeza': 'Limpeza',
           'outro': 'Outro setor'}
SITUACOES = {'nova': 'Nova', 'em_analise': 'Em análise', 'encaminhada': 'Encaminhada ao setor', 'resolvida': 'Resolvida',
             'descartada': 'Descartada'}
ABERTAS = ('nova', 'em_analise', 'encaminhada')
EMERGENCIA = [('190', 'Polícia Militar'), ('193', 'Corpo de Bombeiros'), ('192', 'SAMU')]
FONTE_EMERGENCIA = ('Anatel, serviços de utilidade pública e de emergência',
                    'https://www.gov.br/anatel/pt-br/regulado/acompanhamento-e-controle/servicos-de-utilidade-publica-e-de-emergencia-tridigitos')
LIGUE_180 = ('180', 'Central de Atendimento à Mulher', 'https://www.gov.br/mulheres/pt-br/ligue180')
OUVIDORIA = ('Ouvidoria da UFAC', 'http://www2.ufac.br/site/nucleos/ouvidoria')
CANAL_A_CONFIRMAR = 'canal da segurança do campus a confirmar'
ATRASO_SEGURANCA_H = 2
CELULA_M = 150.0                       # área aproximada das ocorrências de segurança no mapa público
MAX_FOTOS = 3
MAX_FOTO_BYTES = 1_200_000             # cada foto (o navegador comprime antes; o pedido inteiro tem 3 MB)
MAX_TEXTO = 500
LINK_MIN = 30                          # validade do link de confirmação do e-mail
VOTOS_PARA_FECHAR = 3
FOLGA_CAMPUS_M = 300.0
RETENCAO = {                           # dias, contados do fechamento (LGPD; PRODUCAO.md)
    'OCORRENCIAS_ANONIMIZAR_DIAS': 30,         # quem reportou deixa de estar ligado à ocorrência
    'OCORRENCIAS_FOTOS_DIAS': 180,             # fotos apagadas
    'OCORRENCIAS_TEXTO_SEGURANCA_DIAS': 180,   # texto das ocorrências de segurança apagado (fica categoria, área e data)
    'OCORRENCIAS_RELATOR_DIAS': 180,           # e-mail de quem não reporta nada aberto há esse tempo
}
RE_DADO_PESSOAL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b|\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b')
RE_PROTOCOLO = re.compile(r'^OC-\d{4}-\d{5}$')
RE_ARQUIVO = re.compile(r'^[0-9a-f]{32}\.(jpg|png|webp)$')

# limites por IP (memória do processo); os testes zeram tudo em seguranca.LIMITES
LIMITE_REPORTES = seguranca.Limite(6, 3600)
LIMITE_LINKS = seguranca.Limite(5, 3600)
LIMITE_LINKS_EMAIL = seguranca.Limite(3, 3600)
LIMITE_VOTOS = seguranca.Limite(40, 3600)
if LIMITE_REPORTES not in seguranca.LIMITES:
    seguranca.LIMITES = tuple(seguranca.LIMITES) + (LIMITE_REPORTES, LIMITE_LINKS, LIMITE_LINKS_EMAIL, LIMITE_VOTOS)

# permissões novas (contas.PERMISSOES): triagem para quem edita; detalhes de segurança só para a administração
contas.PERMISSOES['admin'] |= {'ocorrencias', 'ocorrencias_seguranca'}
contas.PERMISSOES['equipe'] |= {'ocorrencias'}
contas.PERMISSOES['ocupacao'] |= {'ocorrencias'}
auditoria.CATEGORIAS.setdefault('ocorrencia', 'Ocorrências')


def base():
    return current_app.extensions['repositorio'].atual()


def agora():
    return config.agora()


def _iso(d):
    return d.isoformat(timespec='seconds')


def cat(k):
    grupo, nome, icone, validade, sla, setor, publico = CATEGORIAS[k]
    return {'chave': k, 'grupo': grupo, 'nome': nome, 'icone': icone, 'validade_dias': validade, 'sla_horas': sla,
            'setor': setor, 'publico': publico}


def categorias_por_grupo():
    saida = {}
    for k in CATEGORIAS:
        c = cat(k)
        saida.setdefault(c['grupo'], []).append(c)
    return saida


def dominios():
    """Domínios aceitos no e-mail de quem reporta (ufac.br vale também para os subdomínios, como sou.ufac.br)."""
    texto_ = current_app.config.get('OCORRENCIAS_DOMINIOS') or 'ufac.br'
    lista = [d.strip().lower().lstrip('@') for d in texto_.split(',') if d.strip()]
    if current_app.config.get('AMBIENTE') == 'demonstracao':
        lista.append('demonstracao.example.org')
    return lista


def email_aceito(email):
    dominio = email.rsplit('@', 1)[-1]
    return any(dominio == d or dominio.endswith('.' + d) for d in dominios())


def canal_seguranca():
    return (current_app.config.get('OCORRENCIAS_CANAL_SEGURANCA') or '').strip()


# =============================================================================================== quem reporta
def relator_atual():
    rid = session.get('relator')
    if not rid:
        return None
    r = db.um('SELECT * FROM relator WHERE id = ? AND confirmado_em IS NOT NULL', (rid,))
    if r is None:
        session.pop('relator', None)
    return r


def _hash(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def novo_link(email):
    token = secrets.token_urlsafe(32)
    t = agora()
    db.executar('UPDATE relator_link SET usado_em = ? WHERE email = ? AND usado_em IS NULL', (_iso(t), email))
    db.executar('INSERT INTO relator_link (email, token_hash, criado_em, expira_em) VALUES (?, ?, ?, ?)',
                (email, _hash(token), _iso(t), _iso(t + timedelta(minutes=LINK_MIN))))
    return token


def link_valido(token):
    if not token or len(token) > 100:
        return None
    r = db.um('SELECT * FROM relator_link WHERE token_hash = ?', (_hash(token),))
    if r is None or r['usado_em'] or r['expira_em'] < _iso(agora()):
        return None
    return r


def confirmar_link(token):
    """Usa o link: cria (ou confirma) quem reporta e devolve o id. None se o link não vale."""
    r = link_valido(token)
    if r is None:
        return None
    t = _iso(agora())
    db.executar('UPDATE relator_link SET usado_em = ? WHERE id = ?', (t, r['id']))
    rel = db.um('SELECT * FROM relator WHERE email = ?', (r['email'],))
    if rel is None:
        rid = db.executar('INSERT INTO relator (email, criado_em, confirmado_em, ultimo_uso_em) VALUES (?, ?, ?, ?)',
                          (r['email'], t, t, t)).lastrowid
    else:
        rid = rel['id']
        db.executar('UPDATE relator SET confirmado_em = COALESCE(confirmado_em, ?), ultimo_uso_em = ? WHERE id = ?', (t, t, rid))
    return rid


def entrar_como_relator(rid):
    session['relator'] = rid
    session.permanent = True


def relator_demo():
    """Persona "Estudante" da demonstração: quem reporta com o e-mail de teste (sem conta da equipe)."""
    import demonstracao
    email = 'estudante@%s' % demonstracao.DOMINIO
    r = db.um('SELECT * FROM relator WHERE email = ?', (email,))
    if r is None:
        t = db.agora_iso()
        rid = db.executar('INSERT INTO relator (email, criado_em, confirmado_em, ultimo_uso_em) VALUES (?, ?, ?, ?)',
                          (email, t, t, t)).lastrowid
        return rid
    return r['id']


# =============================================================================================== lugar
def contorno_campus(b):
    import vista
    return vista.contorno(b)


def no_campus(b, lonlat):
    polis = contorno_campus(b)
    if not polis:
        return True
    return min(geo.distancia_ao_poligono(tuple(lonlat), [list(map(tuple, anel)) for anel in p]) for p in polis) <= FOLGA_CAMPUS_M


def resolver_lugar(b, form):
    """(dados do lugar, erro). Sala (do QR ou da lista) > prédio > ponto (GPS ou mapa)."""
    import mapa3d
    sala = (form.get('sala') or '').strip()[:120]
    local = (form.get('local') or '').strip()[:80]
    if sala:
        s = cadastro.sala(b, sala)
        if s is None or not s['publica']:
            return None, 'Sala não encontrada. Escolha o prédio na lista.'
        ponto, _ = mapa3d.ponto_da_sala(b, s)
        if ponto is None:
            return None, 'Esta sala ainda não tem lugar no mapa. Escolha o prédio na lista ou use a sua localização.'
        return {'lon': ponto[0], 'lat': ponto[1], 'origem_lugar': 'sala', 'sala_chave': s['chave'],
                'local_chave': s['local'].chave if s['local'] is not None else '', 'andar': s['andar'], 'precisao_m': None}, ''
    lon, lat = form.get('lon'), form.get('lat')
    if lon and lat:
        try:
            lonf, latf = float(str(lon).replace(',', '.')), float(str(lat).replace(',', '.'))
        except ValueError:
            return None, 'Ponto inválido.'
        if not (math.isfinite(lonf) and math.isfinite(latf)) or not no_campus(b, (lonf, latf)):
            return None, 'O ponto fica fora do campus. Marque um lugar dentro da UFAC.'
        try:
            precisao = float(form.get('precisao') or '') if form.get('precisao') else None
        except ValueError:
            precisao = None
        origem = form.get('origem_lugar') if form.get('origem_lugar') in ('gps', 'mapa') else 'mapa'
        loc = None
        if local:
            loc = b.local(local)
        if loc is None:
            import publico
            loc = publico.local_mais_perto(b, (lonf, latf))
            if loc is not None and geo.distancia((lonf, latf), tuple(loc.centro)) > 120:
                loc = None
        andar = form.get('andar')
        return {'lon': round(lonf, 7), 'lat': round(latf, 7), 'origem_lugar': origem, 'sala_chave': '',
                'local_chave': loc.chave if loc is not None else '',
                'andar': int(andar) if andar and re.fullmatch(r'-?\d{1,2}', str(andar)) else None,
                'precisao_m': round(precisao, 1) if precisao is not None and math.isfinite(precisao) else None}, ''
    if local:
        loc = b.local(local)
        if loc is None or loc.chave in cadastro.locais_ocultos():
            return None, 'Prédio não encontrado.'
        andar = form.get('andar')
        return {'lon': loc.centro[0], 'lat': loc.centro[1], 'origem_lugar': 'predio', 'sala_chave': '', 'local_chave': loc.chave,
                'andar': int(andar) if andar and re.fullmatch(r'-?\d{1,2}', str(andar)) else None, 'precisao_m': None}, ''
    return None, 'Diga onde é: use a sua localização, marque no mapa ou escolha o prédio.'


def nome_do_lugar(b, o):
    partes = []
    if o['sala_chave']:
        s = cadastro.sala(b, o['sala_chave'])
        if s is not None and s['publica']:
            partes.append(s['titulo'])
    if not partes and o['local_chave']:
        loc = b.local(o['local_chave'])
        if loc is not None:
            import interior
            partes.append(interior.nome_curto(loc))
            if o['andar'] is not None:
                partes.append(cadastro.andar_nome(o['andar']).lower())
    return ', '.join(partes) or 'Ponto no campus'


# =============================================================================================== fotos
def pasta_fotos():
    p = Path(current_app.config.get('OCORRENCIAS_DIR') or Path(current_app.config['DATA_DIR']) / 'ocorrencias')
    p.mkdir(parents=True, exist_ok=True)
    return p


def preparar_foto(dados):
    """(bytes sem metadados, mime, ext, largura, altura) ou levanta ValueError com a mensagem."""
    import historias
    if len(dados) > MAX_FOTO_BYTES:
        raise ValueError('Cada foto pode ter até %d KB (o app comprime antes de enviar).' % (MAX_FOTO_BYTES // 1000))
    tipo = historias.tipo_imagem(dados)
    if tipo is None:
        raise ValueError('Envie fotos JPEG, PNG ou WebP.')
    mime, ext, larg, alt = tipo
    return historias.sem_metadados(dados, mime), mime, {'jpeg': 'jpg', 'jpg': 'jpg'}.get(ext, ext), larg, alt


# =============================================================================================== criar e mudar
def _protocolo(t):
    ano = t.year
    r = db.um("SELECT COUNT(*) AS n FROM ocorrencia WHERE protocolo LIKE ?", ('OC-%d-%%' % ano,))
    n = r['n'] + 1
    while db.um('SELECT 1 FROM ocorrencia WHERE protocolo = ?', ('OC-%d-%05d' % (ano, n),)):
        n += 1
    return 'OC-%d-%05d' % (ano, n)


def evento(oid, tipo, texto_='', de='', para='', interno=False, quem=None):
    db.executar('INSERT INTO ocorrencia_evento (ocorrencia_id, quando, tipo, de, para, texto, interno, quem) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (oid, db.agora_iso(), tipo, de, para, (texto_ or '')[:600], 1 if interno else 0,
                 (quem if quem is not None else auditoria.quem()[1])[:120]))


def notificar(para_tipo, para_id, oid, texto_):
    db.executar('INSERT INTO notificacao (para_tipo, para_id, ocorrencia_id, texto, criado_em) VALUES (?, ?, ?, ?, ?)',
                (para_tipo, para_id, oid, texto_[:300], db.agora_iso()))


def criar(b, categoria, lugar, descricao, fotos, relator_id=None, anonima=False, quando=None):
    """Grava a ocorrência, as fotos e o primeiro evento. Devolve (linha, código de acompanhamento ou '')."""
    c = cat(categoria)
    t = quando or agora()
    protocolo = _protocolo(t)
    atraso = timedelta(hours=ATRASO_SEGURANCA_H) if c['grupo'] == 'seguranca' else timedelta(0)
    codigo = secrets.token_hex(4).upper() if anonima else ''
    oid = db.executar(
        'INSERT INTO ocorrencia (protocolo, grupo, categoria, situacao, lon, lat, precisao_m, origem_lugar, local_chave, sala_chave, andar, '
        'descricao, anonima, relator_id, acompanhamento_hash, setor, criado_em, atualizado_em, expira_em, publica_desde) '
        "VALUES (?, ?, ?, 'nova', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (protocolo, c['grupo'], categoria, lugar['lon'], lugar['lat'], lugar.get('precisao_m'), lugar['origem_lugar'],
         lugar.get('local_chave', ''), lugar.get('sala_chave', ''), lugar.get('andar'), descricao, 1 if anonima else 0,
         None if anonima else relator_id, _hash(codigo) if codigo else '', '', _iso(t), _iso(t),
         _iso(t + timedelta(days=max(c['validade_dias'], 0))), _iso(t + atraso))).lastrowid
    pasta = pasta_fotos()
    for dados, mime, ext, larg, alt in fotos[:MAX_FOTOS]:
        nome = '%s.%s' % (secrets.token_hex(16), ext)
        (pasta / nome).write_bytes(dados)
        db.executar('INSERT INTO ocorrencia_foto (ocorrencia_id, arquivo, tipo, bytes, largura, altura, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (oid, nome, mime, len(dados), larg, alt, _iso(t)))
    evento(oid, 'criada', '%s%s' % (c['nome'], ' (sem identificação)' if anonima else ''), quem='quem reportou')
    notificar('equipe', None, oid, 'Nova ocorrência %s: %s' % (protocolo, c['nome']))
    linha = db.um('SELECT * FROM ocorrencia WHERE id = ?', (oid,))
    return linha, codigo


def email_relator(o):
    if o['relator_id'] is None:
        return ''
    r = db.um('SELECT email FROM relator WHERE id = ?', (o['relator_id'],))
    return r['email'] if r else ''


def endereco_publico():
    import publico
    return publico.endereco_publico()


def mudar_situacao(o, nova, nota='', avisar=True, interno=False):
    if nova not in SITUACOES or nova == o['situacao']:
        return False
    t = _iso(agora())
    fechado = t if nova in ('resolvida', 'descartada') else None
    db.executar('UPDATE ocorrencia SET situacao = ?, atualizado_em = ?, fechado_em = ? WHERE id = ?', (nova, t, fechado, o['id']))
    evento(o['id'], 'situacao', nota, de=o['situacao'], para=nova, interno=interno)
    if o['relator_id'] is not None:
        notificar('relator', o['relator_id'], o['id'], '%s: %s' % (o['protocolo'], SITUACOES[nova]))
        para = email_relator(o)
        if avisar and para:
            c = cat(o['categoria'])
            texto_ = ['Sua ocorrência %s (%s) mudou para: %s.' % (o['protocolo'], c['nome'], SITUACOES[nova])]
            if nota and not interno:
                texto_.append('')
                texto_.append('Nota da equipe: %s' % nota)
            texto_ += ['', 'Acompanhe: %s%s' % (endereco_publico(), url_for('ocorrencias.ver', protocolo=o['protocolo']))]
            emails.enfileirar(para, 'Mapa do Campus: ocorrência %s %s' % (o['protocolo'], SITUACOES[nova].lower()), '\n'.join(texto_),
                              referencia='ocorrencia:%s' % o['protocolo'])
            evento(o['id'], 'email', 'Aviso por e-mail para quem reportou (%s).' % SITUACOES[nova], interno=True)
    return True


# =============================================================================================== leitura
def ocorrencia(protocolo):
    if not RE_PROTOCOLO.match(protocolo or ''):
        return None
    return db.um('SELECT * FROM ocorrencia WHERE protocolo = ?', (protocolo,))


def fotos_de(oid):
    return db.todos('SELECT * FROM ocorrencia_foto WHERE ocorrencia_id = ? ORDER BY id', (oid,))


def eventos_de(oid, internos=False):
    sql = 'SELECT * FROM ocorrencia_evento WHERE ocorrencia_id = ?'
    if not internos:
        sql += " AND interno = 0 AND tipo IN ('criada', 'situacao')"
    return db.todos(sql + ' ORDER BY id', (oid,))


def idade_texto(iso, t=None):
    t = t or agora()
    try:
        d = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ''
    horas = (t - d).total_seconds() / 3600
    if horas < 1:
        return 'agora há pouco'
    if horas < 24:
        return 'há %d h' % int(horas)
    dias = int(horas // 24)
    return 'ontem' if dias == 1 else 'há %d dias' % dias


def prazo(o, t=None):
    """{'vence_em', 'horas_restantes', 'atrasada', 'texto'} pelo SLA da categoria (só ocorrências abertas)."""
    if o['situacao'] not in ABERTAS:
        return None
    t = t or agora()
    c = cat(o['categoria'])
    vence = datetime.fromisoformat(o['criado_em']) + timedelta(hours=c['sla_horas'])
    horas = (vence - t).total_seconds() / 3600
    if horas < 0:
        texto_ = 'atrasada %s' % _duracao(-horas)
    else:
        texto_ = 'vence em %s' % _duracao(horas)
    return {'vence_em': _iso(vence), 'horas_restantes': round(horas, 1), 'atrasada': horas < 0, 'perto': 0 <= horas < max(4, c['sla_horas'] * 0.25),
            'texto': texto_}


def _duracao(horas):
    if horas < 1:
        return '%d min' % max(1, int(horas * 60))
    if horas < 48:
        return '%d h' % int(horas)
    return '%d dias' % int(horas // 24)


def _celula(lon, lat):
    """Centro da célula de CELULA_M x CELULA_M m que contém o ponto (área aproximada das ocorrências de segurança)."""
    x, y = geo.xy((lon, lat))
    cx, cy = (math.floor(x / CELULA_M) + 0.5) * CELULA_M, (math.floor(y / CELULA_M) + 0.5) * CELULA_M
    return geo.lonlat((cx, cy))


def _circulo(centro, raio_m, lados=28):
    x0, y0 = geo.xy(centro)
    anel = [[round(c, 6) for c in geo.lonlat((x0 + raio_m * math.cos(2 * math.pi * i / lados), y0 + raio_m * math.sin(2 * math.pi * i / lados)))]
            for i in range(lados)]
    return anel + [anel[0]]


def camada_publica(b, t=None):
    """GeoJSON público: pontos (estrutura e outro) e áreas aproximadas (segurança, depois do atraso). Sem texto, foto ou autor."""
    t = t or agora()
    agora_iso = _iso(t)
    linhas = db.todos("SELECT * FROM ocorrencia WHERE situacao IN ('nova', 'em_analise', 'encaminhada') AND expira_em > ? "
                      'AND publica_desde <= ? ORDER BY criado_em DESC LIMIT 500', (agora_iso, agora_iso))
    ocultos = cadastro.locais_ocultos()
    pontos, areas = [], {}
    for o in linhas:
        c = cat(o['categoria'])
        if c['publico'] == 'nao' or (o['local_chave'] and o['local_chave'] in ocultos):
            continue
        if c['publico'] == 'area':
            centro = _celula(o['lon'], o['lat'])
            chave = '%.5f,%.5f,%s' % (centro[0], centro[1], o['categoria'])
            a = areas.setdefault(chave, {'centro': centro, 'categoria': o['categoria'], 'n': 0, 'mais_recente': o['criado_em']})
            a['n'] += 1
            continue
        pontos.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(o['lon'], 6), round(o['lat'], 6)]},
                       'properties': {'protocolo': o['protocolo'], 'categoria': o['categoria'], 'nome': c['nome'], 'grupo': c['grupo'],
                                      'icone': c['icone'], 'situacao': SITUACOES[o['situacao']], 'idade': idade_texto(o['criado_em'], t),
                                      'confirmacoes': o['confirmacoes'], 'lugar': nome_do_lugar(b, o),
                                      'url': url_for('ocorrencias.ver', protocolo=o['protocolo'])}})
    feicoes_area = []
    for a in areas.values():
        c = cat(a['categoria'])
        feicoes_area.append({'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': [_circulo(a['centro'], CELULA_M * 0.6)]},
                             'properties': {'categoria': a['categoria'], 'nome': c['nome'], 'grupo': 'seguranca', 'n': a['n'],
                                            'idade': 'mais de %d h' % ATRASO_SEGURANCA_H if a['n'] else '',
                                            'centro': [round(a['centro'][0], 6), round(a['centro'][1], 6)]}})
    return {'pontos': {'type': 'FeatureCollection', 'features': pontos}, 'areas': {'type': 'FeatureCollection', 'features': feicoes_area},
            'aviso': 'Ocorrências de segurança aparecem só como área aproximada (%d m), depois de %d horas. Assédio não aparece.'
                     % (int(CELULA_M), ATRASO_SEGURANCA_H)}


def chave_voto():
    """Uma pessoa, um voto: quem reporta (confirmado) ou a sessão do navegador. O IP não é guardado."""
    rel = relator_atual()
    if rel is not None:
        base_ = 'relator:%d' % rel['id']
    else:
        if 'voto' not in session:
            session['voto'] = secrets.token_urlsafe(16)
        base_ = 'sessao:%s' % session['voto']
    return hashlib.sha256((current_app.config['SECRET_KEY'] + base_).encode('utf-8')).hexdigest()[:40]


def votar(o, tipo):
    """'confirma' (+1, estende a validade) ou 'resolvido' (três fecham, só estrutura e outro). Devolve a mensagem."""
    c = cat(o['categoria'])
    if c['grupo'] == 'seguranca':
        return 'Ocorrências de segurança são acompanhadas só pela equipe.'
    if o['situacao'] not in ABERTAS:
        return 'Esta ocorrência já foi fechada.'
    chave = chave_voto()
    if db.um('SELECT 1 FROM ocorrencia_voto WHERE ocorrencia_id = ? AND chave = ? AND tipo = ?', (o['id'], chave, tipo)):
        return 'Você já marcou isso nesta ocorrência.'
    t = agora()
    db.executar('INSERT INTO ocorrencia_voto (ocorrencia_id, chave, tipo, quando) VALUES (?, ?, ?, ?)', (o['id'], chave, tipo, _iso(t)))
    if tipo == 'confirma':
        nova_validade = max(o['expira_em'], _iso(t + timedelta(days=max(1, c['validade_dias'] // 2))))
        db.executar('UPDATE ocorrencia SET confirmacoes = confirmacoes + 1, expira_em = ?, atualizado_em = ? WHERE id = ?',
                    (nova_validade, _iso(t), o['id']))
        evento(o['id'], 'voto', 'Também vi isso (+1).', interno=True, quem='público')
        return 'Obrigado: contamos o seu "Também vi isso".'
    db.executar('UPDATE ocorrencia SET votos_resolvido = votos_resolvido + 1, atualizado_em = ? WHERE id = ?', (_iso(t), o['id']))
    evento(o['id'], 'voto', 'Já foi resolvido (voto).', interno=True, quem='público')
    o2 = db.um('SELECT * FROM ocorrencia WHERE id = ?', (o['id'],))
    if o2['votos_resolvido'] >= VOTOS_PARA_FECHAR:
        mudar_situacao(o2, 'resolvida', '%d pessoas disseram que já foi resolvido.' % o2['votos_resolvido'])
        return 'Obrigado. Com o seu voto, a ocorrência foi marcada como resolvida.'
    return 'Obrigado: avisamos a equipe que pode já estar resolvido.'


# =============================================================================================== retenção (rotina limpeza)
def limpeza(cfg):
    """LGPD: anonimiza quem reportou, apaga fotos, textos de segurança, votos, links e e-mails vencidos."""
    t = agora()

    def antes(chave):
        return _iso(t - timedelta(days=int(cfg.get(chave, RETENCAO[chave]))))

    feito = {}
    linhas = db.todos('SELECT id FROM ocorrencia WHERE fechado_em IS NOT NULL AND fechado_em < ? AND relator_id IS NOT NULL',
                      (antes('OCORRENCIAS_ANONIMIZAR_DIAS'),))
    for r in linhas:
        db.executar('UPDATE ocorrencia SET relator_id = NULL, anonimizada_em = ? WHERE id = ?', (_iso(t), r['id']))
        evento(r['id'], 'anonimizada', 'Quem reportou deixou de estar ligado à ocorrência (retenção).', interno=True, quem='sistema')
    feito['ocorrencias_anonimizadas'] = len(linhas)
    fotos = db.todos('SELECT f.id, f.arquivo, f.ocorrencia_id FROM ocorrencia_foto f JOIN ocorrencia o ON o.id = f.ocorrencia_id '
                     'WHERE o.fechado_em IS NOT NULL AND o.fechado_em < ?', (antes('OCORRENCIAS_FOTOS_DIAS'),))
    pasta = Path(cfg.get('OCORRENCIAS_DIR') or Path(cfg['DATA_DIR']) / 'ocorrencias')
    vistas = set()
    for f in fotos:
        arq = pasta / f['arquivo']
        if RE_ARQUIVO.match(f['arquivo']) and arq.is_file():
            arq.unlink()
        db.executar('DELETE FROM ocorrencia_foto WHERE id = ?', (f['id'],))
        vistas.add(f['ocorrencia_id'])
    for oid in vistas:
        db.executar('UPDATE ocorrencia SET fotos_apagadas_em = ? WHERE id = ?', (_iso(t), oid))
        evento(oid, 'fotos', 'Fotos apagadas (retenção).', interno=True, quem='sistema')
    feito['fotos_apagadas'] = len(fotos)
    feito['textos_seguranca'] = db.executar(
        "UPDATE ocorrencia SET descricao = '' WHERE grupo = 'seguranca' AND descricao != '' AND fechado_em IS NOT NULL AND fechado_em < ?",
        (antes('OCORRENCIAS_TEXTO_SEGURANCA_DIAS'),)).rowcount
    feito['votos'] = db.executar('DELETE FROM ocorrencia_voto WHERE ocorrencia_id IN (SELECT id FROM ocorrencia WHERE fechado_em IS NOT NULL '
                                 'AND fechado_em < ?)', (antes('OCORRENCIAS_ANONIMIZAR_DIAS'),)).rowcount
    feito['links_relator'] = db.executar('DELETE FROM relator_link WHERE criado_em < ?', (_iso(t - timedelta(days=7)),)).rowcount
    feito['relatores'] = db.executar(
        'DELETE FROM relator WHERE COALESCE(ultimo_uso_em, criado_em) < ? AND id NOT IN (SELECT relator_id FROM ocorrencia '
        "WHERE relator_id IS NOT NULL AND situacao IN ('nova', 'em_analise', 'encaminhada'))", (antes('OCORRENCIAS_RELATOR_DIAS'),)).rowcount
    feito['notificacoes'] = db.executar('DELETE FROM notificacao WHERE criado_em < ?', (_iso(t - timedelta(days=90)),)).rowcount
    return feito


# =============================================================================================== cabeçalhos
@bp.after_request
def _cabecalhos(resposta):
    ep = request.endpoint or ''
    if ep == 'ocorrencias.nova':
        import ar
        padrao = seguranca.cabecalhos(Response())
        resposta.headers['Content-Security-Policy'] = ar.politica_csp(padrao.headers['Content-Security-Policy'],
                                                                      {'img-src': "'self' data: blob:"})
        resposta.headers['Permissions-Policy'] = ar.politica_permissoes(padrao.headers['Permissions-Policy'], {'geolocation': '(self)'})
    elif ep == 'ocorrencias.foto':
        resposta.headers['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; sandbox"
    if ep.startswith('ocorrencias.') and ep not in ('ocorrencias.api_publica', 'ocorrencias.inicio'):
        resposta.headers.setdefault('Cache-Control', 'no-store')
    return resposta


@bp_equipe.after_request
def _cabecalhos_equipe(resposta):
    if (request.endpoint or '') == 'ocorrencias_equipe.foto':
        resposta.headers['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; sandbox"
    resposta.headers.setdefault('Cache-Control', 'no-store')
    return resposta


# =============================================================================================== páginas públicas
def _contexto_comum():
    return {'GRUPOS': GRUPOS, 'SITUACOES': SITUACOES, 'EMERGENCIA': EMERGENCIA, 'FONTE_EMERGENCIA': FONTE_EMERGENCIA,
            'LIGUE_180': LIGUE_180, 'OUVIDORIA': OUVIDORIA, 'canal': canal_seguranca(), 'CANAL_A_CONFIRMAR': CANAL_A_CONFIRMAR,
            'relator': relator_atual(), 'cat': cat, 'ATRASO_SEGURANCA_H': ATRASO_SEGURANCA_H, 'CELULA_M': int(CELULA_M)}


@bp.get('/ocorrencias')
def inicio():
    b = base()
    camada = camada_publica(b)
    recentes = sorted(camada['pontos']['features'], key=lambda f: -f['properties']['confirmacoes'])[:8]
    return render_template('ocorrencia_inicio.html', recentes=recentes, n_pontos=len(camada['pontos']['features']),
                           n_areas=len(camada['areas']['features']), grupos=categorias_por_grupo(), **_contexto_comum())


@bp.get('/api/ocorrencias.json')
def api_publica():
    resp = jsonify(camada_publica(base()))
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.route('/ocorrencias/nova', methods=['GET', 'POST'])
def nova():
    b = base()
    rel = relator_atual()
    valores = {k: (request.values.get(k) or '') for k in ('categoria', 'sala', 'local', 'lon', 'lat', 'precisao', 'origem_lugar', 'andar',
                                                          'descricao')}
    valores['anonima'] = request.form.get('anonima') == '1'
    erros = {}
    if request.method == 'POST':
        if request.form.get('site'):              # campo isca
            return redirect(url_for('ocorrencias.inicio'))
        categoria = valores['categoria']
        if categoria not in CATEGORIAS:
            erros['categoria'] = 'Escolha o que aconteceu.'
        c = cat(categoria) if categoria in CATEGORIAS else None
        anonima = bool(c and c['grupo'] == 'seguranca' and valores['anonima'])
        if c and not anonima and rel is None:
            erros['quem'] = ('Para este tipo de problema, confirme antes o seu e-mail da UFAC.' if c['grupo'] != 'seguranca' else
                             'Confirme o seu e-mail da UFAC ou marque "Enviar sem me identificar".')
        lugar, erro_lugar = resolver_lugar(b, request.form)
        if erro_lugar:
            erros['lugar'] = erro_lugar
        descricao = ' '.join((valores['descricao'] or '').split())
        if len(descricao) > MAX_TEXTO:
            erros['descricao'] = 'Use no máximo %d caracteres.' % MAX_TEXTO
        elif RE_DADO_PESSOAL.search(descricao):
            erros['descricao'] = 'Tire e-mails, telefones ou CPF do texto: a equipe responde pelo e-mail confirmado.'
        arquivos = [f for f in request.files.getlist('fotos') if f and f.filename][:MAX_FOTOS + 1]
        if len(arquivos) > MAX_FOTOS:
            erros['fotos'] = 'No máximo %d fotos.' % MAX_FOTOS
        fotos = []
        if 'fotos' not in erros:
            for f in arquivos:
                try:
                    fotos.append(preparar_foto(f.read(MAX_FOTO_BYTES + 1)))
                except ValueError as e:
                    erros['fotos'] = str(e)
                    break
        if not erros:
            chave_limite = 'relator:%d' % rel['id'] if rel is not None and not anonima else seguranca.ip_cliente()
            seguranca.limitar(LIMITE_REPORTES, chave_limite)
            linha, codigo = criar(b, categoria, lugar, descricao, fotos, relator_id=rel['id'] if rel is not None else None, anonima=anonima)
            auditoria.registrar('ocorrência recebida', '%s: %s' % (linha['protocolo'], c['nome']), categoria='ocorrencia')
            if rel is not None and not anonima:
                db.executar('UPDATE relator SET ultimo_uso_em = ? WHERE id = ?', (db.agora_iso(), rel['id']))
                emails.enfileirar(rel['email'], 'Mapa do Campus: recebemos a ocorrência %s' % linha['protocolo'],
                                  'Recebemos a sua ocorrência %s (%s). A equipe avisa por aqui quando a situação mudar.\n\nAcompanhe: %s%s'
                                  % (linha['protocolo'], c['nome'], endereco_publico(), url_for('ocorrencias.ver', protocolo=linha['protocolo'])),
                                  referencia='ocorrencia:%s' % linha['protocolo'])
            if c['grupo'] == 'seguranca':
                avisar_equipe_seguranca(linha, c)
            if anonima:
                session['acompanhar'] = {'protocolo': linha['protocolo'], 'codigo': codigo}
            flash('Ocorrência %s recebida. Obrigado.' % linha['protocolo'], 'ok')
            return redirect(url_for('ocorrencias.recebida', protocolo=linha['protocolo']))
    if valores['categoria'] not in CATEGORIAS:
        valores['categoria'] = ''
    sala = cadastro.sala(b, valores['sala']) if valores['sala'] else None
    if sala is not None and not sala['publica']:
        sala = None
    import interior
    predios = [l for l in interior.predios_elegiveis(b) if l.chave not in cadastro.locais_ocultos() and not l.sem_nome]
    resp = render_template('ocorrencia_nova.html', v=valores, erros=erros, grupos=categorias_por_grupo(), sala=sala, predios=predios,
                           CATEGORIAS=CATEGORIAS, MAX_FOTOS=MAX_FOTOS, MAX_TEXTO=MAX_TEXTO, modo_demo=_demo_ativo(), **_contexto_comum())
    return resp, (400 if erros else 200)


def _demo_ativo():
    return current_app.config.get('AMBIENTE') == 'demonstracao'


def avisar_equipe_seguranca(o, c):
    """Ocorrência de segurança: e-mail na hora para quem vê os detalhes (e para EMAIL_EQUIPE), sem o texto."""
    destinos = set(contas.emails_com_permissao('ocorrencias_seguranca'))
    if current_app.config.get('EMAIL_EQUIPE'):
        destinos.add(current_app.config['EMAIL_EQUIPE'])
    for para in sorted(destinos):
        emails.enfileirar(para, 'Mapa do Campus: ocorrência de segurança %s' % o['protocolo'],
                          'Nova ocorrência de segurança (%s), protocolo %s. Prazo da equipe: %d h.\nDetalhes (só com login): %s%s'
                          % (c['nome'], o['protocolo'], c['sla_horas'], endereco_publico(),
                             url_for('ocorrencias_equipe.detalhe', oid=o['id'])), referencia='ocorrencia:%s' % o['protocolo'])


@bp.get('/ocorrencias/recebida/<protocolo>')
def recebida(protocolo):
    o = ocorrencia(protocolo)
    if o is None:
        abort(404)
    acompanhar = session.get('acompanhar') if (session.get('acompanhar') or {}).get('protocolo') == protocolo else None
    return render_template('ocorrencia_recebida.html', o=o, c=cat(o['categoria']), acompanhar=acompanhar, **_contexto_comum())


@bp.get('/ocorrencias/<protocolo>')
def ver(protocolo):
    b = base()
    o = ocorrencia(protocolo)
    if o is None:
        abort(404)
    c = cat(o['categoria'])
    rel = relator_atual()
    dono = rel is not None and o['relator_id'] == rel['id']
    acompanhante = (session.get('acompanhar') or {}).get('protocolo') == protocolo
    if c['grupo'] == 'seguranca' and not (dono or acompanhante):
        abort(404)                   # ocorrência de segurança: a página só existe para quem reportou
    return render_template('ocorrencia_ver.html', o=o, c=c, dono=dono, lugar=nome_do_lugar(b, o), eventos=eventos_de(o['id']),
                           fotos=fotos_de(o['id']) if dono else [], idade=idade_texto(o['criado_em']), **_contexto_comum())


@bp.post('/ocorrencias/<protocolo>/voto')
def voto(protocolo):
    o = ocorrencia(protocolo)
    if o is None:
        abort(404)
    tipo = request.form.get('tipo')
    if tipo not in ('confirma', 'resolvido'):
        abort(400)
    seguranca.limitar(LIMITE_VOTOS)
    msg = votar(o, tipo)
    if request.headers.get('Accept', '').startswith('application/json'):
        o2 = ocorrencia(protocolo)
        return jsonify({'mensagem': msg, 'confirmacoes': o2['confirmacoes'], 'situacao': SITUACOES[o2['situacao']]})
    flash(msg, 'ok')
    return redirect(seguranca.destino_seguro(request.form.get('volta'), url_for('ocorrencias.ver', protocolo=protocolo)))


@bp.route('/ocorrencias/acompanhar', methods=['GET', 'POST'])
def acompanhar():
    """Ocorrência sem identificação: protocolo e código de acompanhamento mostrados uma vez na tela de recebida."""
    erro = ''
    if request.method == 'POST':
        protocolo = (request.form.get('protocolo') or '').strip().upper()
        codigo = (request.form.get('codigo') or '').strip().upper()
        seguranca.limitar(LIMITE_LINKS)
        o = ocorrencia(protocolo)
        if o is not None and o['acompanhamento_hash'] and codigo and secrets.compare_digest(o['acompanhamento_hash'], _hash(codigo)):
            session['acompanhar'] = {'protocolo': protocolo, 'codigo': codigo}
            return redirect(url_for('ocorrencias.ver', protocolo=protocolo))
        erro = 'Protocolo ou código não conferem.'
    return render_template('ocorrencia_acompanhar.html', erro=erro, **_contexto_comum()), (400 if erro else 200)


@bp.route('/ocorrencias/entrar', methods=['GET', 'POST'])
def entrar():
    proximo = seguranca.destino_seguro(request.values.get('proximo'), url_for('ocorrencias.nova'))
    erro, enviado = '', ''
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip().lower()
        try:
            email = contas.normalizar_email(email)
        except contas.ErroConta:
            erro = 'Confira o e-mail.'
        if not erro and not email_aceito(email):
            erro = 'Use o seu e-mail da UFAC (%s).' % ', '.join('@' + d for d in dominios() if 'example' not in d)
        if not erro:
            seguranca.limitar(LIMITE_LINKS)
            seguranca.limitar(LIMITE_LINKS_EMAIL, 'email:' + email)
            token = novo_link(email)
            link = '%s%s' % (endereco_publico(), url_for('ocorrencias.confirmar', token=token, proximo=proximo))
            emails.enfileirar(email, 'Mapa do Campus: confirme o seu e-mail para reportar',
                              'Use este link em até %d minutos para confirmar o seu e-mail e reportar um problema no campus:\n\n%s\n\n'
                              'Se não foi você, ignore esta mensagem.' % (LINK_MIN, link), referencia='relator-link')
            enviado = email
    return render_template('ocorrencia_entrar.html', erro=erro, enviado=enviado, proximo=proximo, modo_demo=_demo_ativo(),
                           LINK_MIN=LINK_MIN, **_contexto_comum()), (400 if erro else 200)


@bp.route('/ocorrencias/confirmar/<token>', methods=['GET', 'POST'])
def confirmar(token):
    """GET mostra o botão (leitores de e-mail que abrem links sozinhos não gastam o link); POST confirma."""
    proximo = seguranca.destino_seguro(request.values.get('proximo'), url_for('ocorrencias.nova'))
    if request.method == 'POST':
        rid = confirmar_link(token)
        if rid is None:
            flash('Este link não vale mais. Peça um novo.', 'erro')
            return redirect(url_for('ocorrencias.entrar', proximo=proximo))
        entrar_como_relator(rid)
        flash('E-mail confirmado. Agora é só reportar.', 'ok')
        return redirect(proximo)
    valido = link_valido(token) is not None
    return render_template('ocorrencia_confirmar.html', token=token, valido=valido, proximo=proximo, **_contexto_comum()), (200 if valido else 410)


@bp.post('/ocorrencias/sair')
def sair():
    session.pop('relator', None)
    flash('Você saiu. Para reportar de novo, confirme o e-mail.', 'ok')
    return redirect(url_for('ocorrencias.inicio'))


@bp.get('/ocorrencias/minhas')
def minhas():
    rel = relator_atual()
    if rel is None:
        return redirect(url_for('ocorrencias.entrar', proximo=url_for('ocorrencias.minhas')))
    lista = db.todos('SELECT * FROM ocorrencia WHERE relator_id = ? ORDER BY criado_em DESC LIMIT 100', (rel['id'],))
    avisos = db.todos("SELECT * FROM notificacao WHERE para_tipo = 'relator' AND para_id = ? ORDER BY id DESC LIMIT 20", (rel['id'],))
    resp = render_template('ocorrencia_minhas.html', lista=lista, avisos=avisos, idade=idade_texto, **_contexto_comum())
    db.executar("UPDATE notificacao SET lida_em = ? WHERE para_tipo = 'relator' AND para_id = ? AND lida_em IS NULL", (db.agora_iso(), rel['id']))
    return resp


@bp.get('/ocorrencias/foto/<arquivo>')
def foto(arquivo):
    """Foto para quem reportou (a equipe usa a rota da equipe)."""
    if not RE_ARQUIVO.match(arquivo or ''):
        abort(404)
    f = db.um('SELECT f.*, o.relator_id FROM ocorrencia_foto f JOIN ocorrencia o ON o.id = f.ocorrencia_id WHERE f.arquivo = ?', (arquivo,))
    rel = relator_atual()
    if f is None or rel is None or f['relator_id'] != rel['id']:
        abort(404)
    return _enviar_foto(f)


def _enviar_foto(f):
    arq = pasta_fotos() / f['arquivo']
    if not arq.is_file():
        abort(404)
    resp = send_file(arq, mimetype=f['tipo'], max_age=0)
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Content-Disposition'] = 'inline'
    return resp


def avisos_do_relator():
    """Para o cabeçalho: número de notificações não lidas de quem reporta (0 sem sessão)."""
    rid = session.get('relator') if request else None
    if not rid:
        return 0
    try:
        return db.um("SELECT COUNT(*) AS n FROM notificacao WHERE para_tipo = 'relator' AND para_id = ? AND lida_em IS NULL", (rid,))['n']
    except Exception:  # noqa: BLE001 - banco sem a migração (não derruba a página)
        return 0


def novas_para_equipe():
    try:
        return db.um("SELECT COUNT(*) AS n FROM notificacao WHERE para_tipo = 'equipe' AND lida_em IS NULL")['n']
    except Exception:  # noqa: BLE001
        return 0


# =============================================================================================== demonstração
@bp.post('/ocorrencias/demonstracao/estudante')
def demo_estudante():
    """Só no modo demonstração: entra como a persona "Estudante" (quem reporta), sem e-mail."""
    if not _demo_ativo():
        abort(404)
    entrar_como_relator(relator_demo())
    flash('Agora você está como Estudante (demonstração).', 'ok')
    return redirect(seguranca.destino_seguro(request.form.get('proximo'), url_for('ocorrencias.nova')))


def preparar_demonstracao(b, criados):
    """Ocorrências de teste em todas as situações (só no banco da demonstração)."""
    import demonstracao
    marca = demonstracao.MARCA
    if db.um('SELECT 1 FROM ocorrencia WHERE descricao LIKE ?', ('%' + marca + '%',)):
        return
    rid = relator_demo()
    loc = b.local(demonstracao.PREDIO)
    if loc is None:
        return
    lon, lat = loc.centro
    t = agora()
    itens = [
        ('goteira', 'nova', 0.00012, 0.00005, 3, 'Demonstração LASI: goteira no corredor quando chove.', rid, False, 5),
        ('iluminacao', 'em_analise', -0.0011, 0.0006, 1, 'Demonstração LASI: poste apagado no estacionamento.', rid, False, 30),
        ('acessibilidade', 'encaminhada', 0.0004, -0.0003, 2, 'Demonstração LASI: rampa com buraco na entrada.', rid, False, 52),
        ('limpeza', 'resolvida', 0.0002, 0.0002, 0, 'Demonstração LASI: lixeira cheia.', rid, False, 80),
        ('furto_roubo', 'em_analise', -0.0006, -0.0004, 0, 'Demonstração LASI: celular furtado perto do ponto de ônibus.', None, True, 6),
        ('area_escura', 'nova', 0.0013, 0.0009, 0, 'Demonstração LASI: caminho sem luz à noite.', rid, False, 26),
        ('assedio', 'nova', 0.0001, -0.0001, 0, 'Demonstração LASI: relato de teste, não aparece no mapa público.', None, True, 3),
    ]
    for categoria, situacao, dx, dy, mais1, texto_, rel, anon, horas in itens:
        quando = t - timedelta(hours=horas)
        g.usuario = None
        lugar = {'lon': round(lon + dx, 7), 'lat': round(lat + dy, 7), 'origem_lugar': 'mapa', 'local_chave': loc.chave if abs(dx) < 0.0005 else '',
                 'sala_chave': demonstracao.SALAS_A07['s2'] if categoria == 'goteira' else '', 'andar': 0 if categoria == 'goteira' else None,
                 'precisao_m': None}
        linha, _ = criar(b, categoria, lugar, texto_, [], relator_id=rel, anonima=anon, quando=quando)
        if categoria == 'goteira':
            png = demonstracao.png_demonstracao(320, 200)
            nome = '%s.png' % secrets.token_hex(16)
            (pasta_fotos() / nome).write_bytes(png)
            db.executar('INSERT INTO ocorrencia_foto (ocorrencia_id, arquivo, tipo, bytes, largura, altura, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (linha['id'], nome, 'image/png', len(png), 320, 200, _iso(quando)))
        if mais1:
            db.executar('UPDATE ocorrencia SET confirmacoes = ? WHERE id = ?', (mais1, linha['id']))
        if situacao != 'nova':
            demonstracao._como('equipe')
            if situacao in ('em_analise', 'encaminhada', 'resolvida'):
                setor = cat(categoria)['setor'] or 'prefcam'
                db.executar('UPDATE ocorrencia SET setor = ? WHERE id = ?', (setor, linha['id']))
                evento(linha['id'], 'setor', '', para=setor, interno=True, quem=demonstracao.email_de('equipe'))
            mudar_situacao(db.um('SELECT * FROM ocorrencia WHERE id = ?', (linha['id'],)), situacao,
                           'Demonstração LASI: conferido pela equipe.' if situacao == 'resolvida' else '')
        criados['ocorrencia'] = criados.get('ocorrencia', 0) + 1


# =============================================================================================== equipe
@bp_equipe.before_request
def _modo_local():
    if getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


def ve_seguranca():
    return seguranca.pode('ocorrencias_seguranca')


def _filtros():
    f = {k: (request.args.get(k) or '').strip() for k in ('situacao', 'grupo', 'categoria', 'setor', 'q', 'prazo')}
    if f['situacao'] not in SITUACOES and f['situacao'] not in ('abertas', 'todas'):
        f['situacao'] = 'abertas'
    for k, opcoes in (('grupo', GRUPOS), ('categoria', CATEGORIAS), ('setor', SETORES)):
        if f[k] and f[k] not in opcoes:
            f[k] = ''
    f['q'] = f['q'][:80]
    if f['prazo'] not in ('', 'atrasadas', 'perto'):
        f['prazo'] = ''
    return f


def consultar(f, limite=500):
    sql, params = ['SELECT * FROM ocorrencia WHERE 1 = 1'], []
    if f['situacao'] == 'abertas':
        sql.append("AND situacao IN ('nova', 'em_analise', 'encaminhada')")
    elif f['situacao'] in SITUACOES:
        sql.append('AND situacao = ?')
        params.append(f['situacao'])
    for k in ('grupo', 'categoria', 'setor'):
        if f.get(k):
            sql.append('AND %s = ?' % k)
            params.append(f[k])
    if f.get('q'):
        sql.append('AND (protocolo LIKE ? OR descricao LIKE ?)')
        params += ['%' + f['q'] + '%'] * 2
    sql.append('ORDER BY criado_em DESC LIMIT ?')
    params.append(int(limite))
    linhas = [dict(r) for r in db.todos(' '.join(sql), params)]
    for o in linhas:
        o['prazo'] = prazo(o)
    if f.get('prazo') == 'atrasadas':
        linhas = [o for o in linhas if o['prazo'] and o['prazo']['atrasada']]
    elif f.get('prazo') == 'perto':
        linhas = [o for o in linhas if o['prazo'] and o['prazo']['perto']]
    return linhas


def resumo_fila():
    t = agora()
    abertas = [dict(r) for r in db.todos("SELECT * FROM ocorrencia WHERE situacao IN ('nova', 'em_analise', 'encaminhada')")]
    prazos = [prazo(o, t) for o in abertas]
    return {'abertas': len(abertas), 'novas': sum(1 for o in abertas if o['situacao'] == 'nova'),
            'atrasadas': sum(1 for p in prazos if p and p['atrasada']), 'seguranca': sum(1 for o in abertas if o['grupo'] == 'seguranca'),
            'resolvidas_30d': db.um("SELECT COUNT(*) AS n FROM ocorrencia WHERE situacao = 'resolvida' AND fechado_em >= ?",
                                    (_iso(t - timedelta(days=30)),))['n']}


@bp_equipe.get('/')
@seguranca.so_equipe
def fila():
    b = base()
    f = _filtros()
    lista = consultar(f)
    for o in lista:
        o['c'] = cat(o['categoria'])
        o['lugar'] = nome_do_lugar(b, o)
        o['n_fotos'] = db.um('SELECT COUNT(*) AS n FROM ocorrencia_foto WHERE ocorrencia_id = ?', (o['id'],))['n']
        o['restrita'] = o['grupo'] == 'seguranca' and not ve_seguranca()
    novas = novas_para_equipe()
    return render_template('ocorrencia_fila.html', lista=lista, f=f, resumo=resumo_fila(), novas=novas, CATEGORIAS=CATEGORIAS,
                           SETORES=SETORES, ve_seguranca=ve_seguranca(), idade=idade_texto, **_contexto_comum())


def _ocorrencia_equipe(oid):
    o = db.um('SELECT * FROM ocorrencia WHERE id = ?', (oid,))
    if o is None:
        abort(404)
    return o


@bp_equipe.get('/<int:oid>')
@seguranca.so_equipe
def detalhe(oid):
    b = base()
    o = _ocorrencia_equipe(oid)
    c = cat(o['categoria'])
    restrita = o['grupo'] == 'seguranca' and not ve_seguranca()
    db.executar("UPDATE notificacao SET lida_em = ? WHERE para_tipo = 'equipe' AND ocorrencia_id = ? AND lida_em IS NULL",
                (db.agora_iso(), oid))
    email = ''
    if not restrita and seguranca.pode('ocorrencias'):
        email = email_relator(o)
    return render_template('ocorrencia_detalhe.html', o=o, c=c, restrita=restrita, lugar=nome_do_lugar(b, o),
                           fotos=[] if restrita else fotos_de(oid), eventos=eventos_de(oid, internos=not restrita), email=email,
                           prazo=prazo(o), SETORES=SETORES, pode_tratar=seguranca.pode('ocorrencias'), idade=idade_texto,
                           aproximado=_celula(o['lon'], o['lat']) if restrita else None, **_contexto_comum())


@bp_equipe.post('/<int:oid>/situacao')
@seguranca.requer('ocorrencias')
def situacao(oid):
    o = _ocorrencia_equipe(oid)
    if o['grupo'] == 'seguranca' and not ve_seguranca():
        abort(403, description='papel')
    nova_ = request.form.get('situacao', '')
    nota = ' '.join((request.form.get('nota') or '').split())[:500]
    if nova_ not in SITUACOES:
        flash('Escolha a situação.', 'erro')
    elif mudar_situacao(o, nova_, nota, avisar=request.form.get('avisar') == '1', interno=request.form.get('interna') == '1'):
        auditoria.registrar('ocorrência: situação', '%s: %s -> %s' % (o['protocolo'], SITUACOES[o['situacao']], SITUACOES[nova_]),
                            categoria='ocorrencia')
        flash('%s: %s.' % (o['protocolo'], SITUACOES[nova_]), 'ok')
    else:
        flash('A situação já era essa.', 'aviso')
    return redirect(url_for('ocorrencias_equipe.detalhe', oid=oid))


@bp_equipe.post('/<int:oid>/setor')
@seguranca.requer('ocorrencias')
def setor(oid):
    o = _ocorrencia_equipe(oid)
    if o['grupo'] == 'seguranca' and not ve_seguranca():
        abort(403, description='papel')
    novo = request.form.get('setor', '')
    responsavel = ' '.join((request.form.get('responsavel') or '').split())[:80]
    if novo and novo not in SETORES:
        abort(400)
    db.executar('UPDATE ocorrencia SET setor = ?, responsavel = ?, atualizado_em = ? WHERE id = ?', (novo, responsavel, db.agora_iso(), oid))
    evento(oid, 'setor', responsavel, de=o['setor'], para=novo, interno=True)
    auditoria.registrar('ocorrência: setor', '%s: %s' % (o['protocolo'], SETORES.get(novo, 'sem setor')), categoria='ocorrencia')
    if novo and o['situacao'] in ('nova', 'em_analise'):
        mudar_situacao(db.um('SELECT * FROM ocorrencia WHERE id = ?', (oid,)), 'encaminhada', 'Encaminhada para %s.' % SETORES[novo],
                       avisar=request.form.get('avisar') == '1')
    flash('%s: setor %s.' % (o['protocolo'], SETORES.get(novo, 'nenhum')), 'ok')
    return redirect(url_for('ocorrencias_equipe.detalhe', oid=oid))


@bp_equipe.post('/<int:oid>/nota')
@seguranca.requer('ocorrencias')
def nota(oid):
    o = _ocorrencia_equipe(oid)
    if o['grupo'] == 'seguranca' and not ve_seguranca():
        abort(403, description='papel')
    texto_ = ' '.join((request.form.get('texto') or '').split())[:500]
    if not texto_:
        flash('Escreva a nota.', 'erro')
    else:
        evento(oid, 'nota', texto_, interno=True)
        auditoria.registrar('ocorrência: nota interna', o['protocolo'], categoria='ocorrencia')
        flash('Nota guardada (só a equipe vê).', 'ok')
    return redirect(url_for('ocorrencias_equipe.detalhe', oid=oid) + '#linha-do-tempo')


@bp_equipe.get('/foto/<arquivo>')
@seguranca.so_equipe
def foto_equipe(arquivo):
    if not RE_ARQUIVO.match(arquivo or ''):
        abort(404)
    f = db.um('SELECT f.*, o.grupo FROM ocorrencia_foto f JOIN ocorrencia o ON o.id = f.ocorrencia_id WHERE f.arquivo = ?', (arquivo,))
    if f is None or (f['grupo'] == 'seguranca' and not ve_seguranca()):
        abort(404)
    return _enviar_foto(f)


@bp_equipe.get('/mapa.json')
@seguranca.so_equipe
def mapa_equipe():
    """Pontos para o mapa da fila e o mapa de calor (segurança sem a permissão: centro da área aproximada)."""
    f = _filtros()
    pontos = []
    for o in consultar(f, limite=2000):
        lon, lat = o['lon'], o['lat']
        if o['grupo'] == 'seguranca' and not ve_seguranca():
            lon, lat = _celula(lon, lat)
        c = cat(o['categoria'])
        pontos.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(lon, 6), round(lat, 6)]},
                       'properties': {'id': o['id'], 'protocolo': o['protocolo'], 'categoria': o['categoria'], 'nome': c['nome'],
                                      'grupo': o['grupo'], 'situacao': SITUACOES[o['situacao']], 'peso': 1 + o['confirmacoes'],
                                      'atrasada': bool(o['prazo'] and o['prazo']['atrasada']),
                                      'url': url_for('ocorrencias_equipe.detalhe', oid=o['id'])}})
    return jsonify({'type': 'FeatureCollection', 'features': pontos})


@bp_equipe.get('/exportar.csv')
@seguranca.so_equipe
def exportar():
    b = base()
    f = _filtros()
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['protocolo', 'criada_em', 'grupo', 'categoria', 'situacao', 'setor', 'lugar', 'lon', 'lat', 'confirmacoes',
                'votos_resolvido', 'prazo_horas', 'atrasada', 'fechada_em', 'fotos'])
    for o in consultar(f, limite=10000):
        lon, lat = o['lon'], o['lat']
        if o['grupo'] == 'seguranca':
            lon, lat = _celula(lon, lat)          # o CSV sai da área da equipe: segurança sempre aproximada
        w.writerow([o['protocolo'], o['criado_em'], GRUPOS[o['grupo']], cat(o['categoria'])['nome'], SITUACOES[o['situacao']],
                    SETORES.get(o['setor'], ''), nome_do_lugar(b, o), '%.6f' % lon, '%.6f' % lat, o['confirmacoes'], o['votos_resolvido'],
                    cat(o['categoria'])['sla_horas'], 'sim' if o['prazo'] and o['prazo']['atrasada'] else 'não', o['fechado_em'] or '',
                    db.um('SELECT COUNT(*) AS n FROM ocorrencia_foto WHERE ocorrencia_id = ?', (o['id'],))['n']])
    auditoria.registrar('ocorrências exportadas (CSV)', 'filtros: %s' % ', '.join('%s=%s' % kv for kv in f.items() if kv[1]),
                        categoria='exportacao')
    resp = Response('\ufeff' + buf.getvalue(), mimetype='text/csv; charset=utf-8')
    resp.headers['Content-Disposition'] = 'attachment; filename="ocorrencias-%s.csv"' % config.hoje().isoformat()
    return resp


# =============================================================================================== registro no app
def _registrar(estado):
    app = estado.app
    app.config.setdefault('OCORRENCIAS_DOMINIOS', os.environ.get('OCORRENCIAS_DOMINIOS', '').strip() or 'ufac.br')
    app.config.setdefault('OCORRENCIAS_CANAL_SEGURANCA', os.environ.get('OCORRENCIAS_CANAL_SEGURANCA', '').strip())
    for chave, padrao in RETENCAO.items():
        try:
            app.config.setdefault(chave, int(os.environ.get(chave, '').strip() or padrao))
        except ValueError:
            app.config.setdefault(chave, padrao)
    app.jinja_env.globals.update(ocorrencias_avisos=avisos_do_relator, ocorrencias_novas=novas_para_equipe)
    seguranca.COM_LOCALIZACAO.update({'vista.vista', 'ocorrencias.nova'})
    extras = app.extensions.setdefault('limpeza_extra', [])
    if limpeza not in extras:
        extras.append(limpeza)
    import demonstracao
    if preparar_demonstracao not in demonstracao.PREPARAR_EXTRAS:
        demonstracao.PREPARAR_EXTRAS.append(preparar_demonstracao)
    if not any(p['papel'] == 'estudante' for p in demonstracao.PERSONAS_EXTRAS):
        demonstracao.PERSONAS_EXTRAS.append({
            'papel': 'estudante', 'rotulo': 'Estudante', 'nome': 'Demonstração · Estudante', 'email': 'estudante@%s' % demonstracao.DOMINIO,
            'inicio': 'ocorrencias.nova', 'faz': 'Reporta um problema com foto em 3 toques e acompanha a resposta.',
            'entrar': lambda: entrar_como_relator(relator_demo()), 'atual': _sessao_de_estudante})


def _sessao_de_estudante():
    rid = session.get('relator')
    if not rid:
        return False
    r = db.um('SELECT email FROM relator WHERE id = ?', (rid,))
    return r is not None and r['email'].startswith('estudante@')


bp.record_once(_registrar)


def blueprints():
    return [bp, bp_equipe]
