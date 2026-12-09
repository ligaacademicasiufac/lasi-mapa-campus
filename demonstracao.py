"""Modo demonstração (AMBIENTE=demonstracao): usuários de teste, troca de usuário com um clique e dados de teste.

Regras (as mesmas em todos os MVPs da LASI):
- só vale com AMBIENTE=demonstracao e um banco próprio (DB_PATH=data/demonstracao.db, fora do Git). O app não sobe se
  DB_PATH apontar para o banco que vem no pacote (data/mapa.db), que nunca é alterado: a cópia é feita só para leitura,
  pela API de backup do SQLite. Os arquivos da demonstração (extratos copiados, gravações, fotos, backups, logs e
  e-mails) ficam em data/demonstracao/ (DATA_DIR), também fora do Git;
- HOST fora do próprio computador exige DEMO_PUBLICA=1;
- personas: uma por papel de contas.PAPEIS (admin, equipe, ocupacao, patrimonio, leitura) e "Visitante (sem conta)".
  E-mail no domínio reservado demonstracao.example.org (RFC 2606) e senha aleatória que ninguém conhece: só se entra
  trocando de usuário;
- os dados de teste têm "Demonstração LASI" no nome ou no título e ficam só no banco da demonstração; os dados públicos
  reais (OpenStreetMap, NURCA, PROPPI, mapa oficial) continuam os mesmos;
- fora do modo demonstração, as rotas deste arquivo não existem (404).
"""
import json
import os
import secrets
import shutil
import sqlite3
import struct
import zlib
from datetime import timedelta
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

import config

DOMINIO = 'demonstracao.example.org'
MARCA = 'Demonstração LASI'
PASTA_PACOTE = config.PASTA / 'data'
BANCO_PACOTE = PASTA_PACOTE / 'mapa.db'
ARQUIVOS = config.PASTA / 'demonstracao_arquivos'
EXTRATOS = ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json', 'osm_extra.json',
            'proppi_laboratorios.json', 'historias_fontes.json')
PASTAS_ENVIADOS = ('uploads', 'plantas_fundo', 'acervo', 'ocorrencias')     # ocorrencias: fotos das ocorrências (07/12/2026)
LOCAIS = {'127.0.0.1', 'localhost', '::1'}
COOKIE = 'mapa_lasi_demo'

# Uma persona por papel (contas.PAPEIS, da matriz RACI do doc 04), na ordem do menu. "inicio" é a tela que abre.
PERSONAS = [
    {'papel': 'admin', 'rotulo': 'Administração', 'inicio': 'equipe.painel',
     'faz': 'Tudo: contas, auditoria e operação. Publica plantas e histórias (coordenação).'},
    {'papel': 'equipe', 'rotulo': 'Equipe de campo', 'inicio': 'levantamento.inicio',
     'faz': 'Levantamento, salas, QR codes, plantas e histórias em rascunho, avisos.'},
    {'papel': 'ocupacao', 'rotulo': 'Ocupação e IoT', 'inicio': 'ocupacao_equipe.painel',
     'faz': 'O mesmo da equipe de campo, mais a ocupação das salas e o piloto.'},
    {'papel': 'patrimonio', 'rotulo': 'Patrimônio', 'inicio': 'acervo.patrimonio_inicio',
     'faz': 'Bens por sala, conferência no celular e relatórios. O resto, só leitura.'},
    {'papel': 'leitura', 'rotulo': 'Somente leitura', 'inicio': 'equipe.painel',
     'faz': 'Vê painéis, indicadores e listas, sem mudar nada.'},
]
VISITANTE = {'papel': 'visitante', 'rotulo': 'Visitante (sem conta)', 'nome': 'Visitante (sem conta)', 'email': '',
             'inicio': 'publico.mapa', 'faz': 'O que o público vê: mapa, salas, rotas, 3D, guia com câmera e histórias.'}
# pacotes que entraram depois (mapa 3D e ocorrências, 07/12/2026) registram aqui, ao subir o app:
# PERSONAS_EXTRAS: personas sem conta da equipe ({'papel', 'rotulo', 'nome', 'email', 'inicio', 'faz', 'entrar': função que
#   abre a sessão, 'atual': função que diz se a sessão é dela}); PREPARAR_EXTRAS: funções (base, criados) que criam os dados
#   de teste do pacote (sem duplicar nada quando rodam de novo).
PERSONAS_EXTRAS = []
PREPARAR_EXTRAS = []
DESTINO_DO_TOUR = None     # função (nome do tour) -> endereço da 1ª tela com ?tour=, ou None (mapa3d_navegacao.py)

bp = Blueprint('demo', __name__)


class ErroDemonstracao(RuntimeError):
    """Configuração que o modo demonstração não aceita."""


# ================================================================================================ personas
def ativo(cfg=None):
    cfg = cfg if cfg is not None else current_app.config
    return cfg.get('AMBIENTE') == 'demonstracao'


def email_de(papel):
    return '%s@%s' % (papel, DOMINIO)


def nome_de(papel):
    rotulo = next((p['rotulo'] for p in PERSONAS if p['papel'] == papel), papel)
    return 'Demonstração · %s' % rotulo


def eh_email_de_teste(email):
    return (email or '').strip().lower().endswith('@' + DOMINIO)


def personas():
    """Lista do menu "Trocar usuário": as contas de teste e o visitante."""
    saida = [dict(p, nome=nome_de(p['papel']), email=email_de(p['papel'])) for p in PERSONAS]
    return saida + [dict(p) for p in PERSONAS_EXTRAS] + [dict(VISITANTE)]


def persona_atual():
    """Papel da persona da sessão ('visitante' sem conta; None se a conta não for de teste)."""
    u = getattr(g, 'usuario', None)
    if not u:
        for p in PERSONAS_EXTRAS:          # persona sem conta da equipe (ex.: Estudante, das ocorrências)
            if p.get('atual') and p['atual']():
                return p['papel']
        return 'visitante'
    return u['papel'] if (u['email'] or '').lower() == email_de(u['papel']) else None


def contexto():
    """Variáveis do cabeçalho (faixa e menu "Trocar usuário"); vazio fora do modo demonstração."""
    if not ativo():
        return {}
    atual = persona_atual()
    lista = personas()
    nome = next((p['nome'] for p in lista if p['papel'] == atual), 'conta fora da demonstração')
    return {'demo': {'personas': lista, 'atual': atual, 'atual_nome': nome}}


# ================================================================================================ barreiras
def _mesmo_arquivo(a, b):
    try:
        if Path(a).exists() and Path(b).exists():
            return os.path.samefile(a, b)
    except OSError:
        pass
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def host_local(host):
    return (host or '').strip().lower() in LOCAIS


def problemas(cfg):
    """O que impede o modo demonstração com esta configuração (lista vazia: pode subir)."""
    if not ativo(cfg):
        return []
    r = []
    if _mesmo_arquivo(cfg['DB_PATH'], BANCO_PACOTE):
        r.append('AMBIENTE=demonstracao não usa o banco que vem no pacote (data/mapa.db). Use DB_PATH=data/demonstracao.db '
                 '(o demonstrar.bat e o demonstrar.sh fazem isso).')
    if _mesmo_arquivo(cfg['DATA_DIR'], PASTA_PACOTE):
        r.append('AMBIENTE=demonstracao não grava na pasta data/ do pacote. Use DATA_DIR=data/demonstracao (o padrão do modo).')
    if not host_local(cfg.get('HOST')) and not cfg.get('DEMO_PUBLICA'):
        r.append('HOST=%s deixa a demonstração aberta para outros computadores. Para isso, defina DEMO_PUBLICA=1 (veja '
                 'PRODUCAO.md, "Servidor público de demonstração").' % cfg.get('HOST'))
    return r


def conferir(cfg):
    """Levanta ErroDemonstracao com o que corrigir."""
    erros = problemas(cfg)
    if erros:
        raise ErroDemonstracao(' '.join(erros))


# ================================================================================================ banco e pasta da demonstração
def copiar_banco_do_pacote(destino):
    """Copia data/mapa.db para o banco da demonstração. O banco do pacote é aberto só para leitura."""
    if _mesmo_arquivo(destino, BANCO_PACOTE):
        raise ErroDemonstracao('O destino da cópia não pode ser o banco do pacote.')
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    origem = sqlite3.connect(BANCO_PACOTE.resolve().as_uri() + '?mode=ro', uri=True, timeout=15)
    alvo = sqlite3.connect(str(destino), timeout=15)
    try:
        origem.backup(alvo)
    finally:
        alvo.close()
        origem.close()


def preparar_pasta(cfg, novo=False):
    """Extratos públicos reais copiados de data/ para a pasta da demonstração; com novo=True, apaga antes os arquivos
    enviados na demonstração (gravações, fotos, fundos de planta)."""
    pasta = Path(cfg['DATA_DIR'])
    if _mesmo_arquivo(pasta, PASTA_PACOTE):
        raise ErroDemonstracao('A pasta da demonstração não pode ser a pasta data/ do pacote.')
    pasta.mkdir(parents=True, exist_ok=True)
    if novo:
        for sub in PASTAS_ENVIADOS:
            alvo = pasta / sub
            if alvo.is_dir() and alvo.resolve().parent == pasta.resolve():
                shutil.rmtree(alvo)
    for nome in EXTRATOS:
        origem = PASTA_PACOTE / nome
        if origem.is_file() and (novo or not (pasta / nome).is_file()):
            shutil.copy2(origem, pasta / nome)


def montar(cfg, novo=False, avisar=print):
    """Banco da demonstração pronto: cópia do pacote (na primeira vez ou com novo=True), migrações, extratos e
    preparar(). Devolve o resumo de preparar()."""
    if not ativo(cfg):
        raise ErroDemonstracao('Só no modo demonstração (AMBIENTE=demonstracao).')
    conferir(cfg)
    preparar_pasta(cfg, novo=novo)
    if novo or not Path(cfg['DB_PATH']).is_file():
        copiar_banco_do_pacote(cfg['DB_PATH'])
        avisar('Banco da demonstração copiado do pacote: %s' % cfg['DB_PATH'])
    from app import create_app
    app = create_app(cfg)
    return preparar(app)


# ================================================================================================ arquivos desenhados aqui
def png_demonstracao(largura=640, altura=400):
    """Imagem simples (céu, gramado e um prédio roxo com janelas) para a foto da história. Não é foto do lugar."""
    ceu, grama, predio, janela, porta = b'\xeb\xeb\xfd', b'\xc9\xe8\xd7', b'\x78\x7b\xf5', b'\xf5\xf5\xfe', b'\x3d\x3f\xa6'
    linhas = []
    for y in range(altura):
        linha = bytearray(b'\x00')
        for x in range(largura):
            if 120 <= x < 520 and 110 <= y < 330:
                c = predio
                if 300 <= x < 340 and y >= 260:
                    c = porta
                elif y < 240 and (x - 140) % 60 < 34 and (y - 130) % 50 < 28 and x < 500:
                    c = janela
            elif y >= 330:
                c = grama
            else:
                c = ceu
            linha += c
        linhas.append(bytes(linha))

    def bloco(tipo, dados):
        return struct.pack('>I', len(dados)) + tipo + dados + struct.pack('>I', zlib.crc32(tipo + dados) & 0xffffffff)
    cabeca = struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + bloco(b'IHDR', cabeca) + bloco(b'IDAT', zlib.compress(b''.join(linhas), 9)) + bloco(b'IEND', b'')


def pdf_demonstracao():
    """Termo "assinado" de demonstração: uma página em PDF dizendo que não é um termo real."""
    texto = b'BT /F1 16 Tf 60 780 Td (Demonstracao LASI: termo de teste, sem assinatura real.) Tj ET'
    objetos = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
               b'<< /Length %d >>\nstream\n' % len(texto) + texto + b'\nendstream',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    saida = bytearray(b'%PDF-1.4\n')
    posicoes = []
    for i, o in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += b'%d 0 obj\n' % i + o + b'\nendobj\n'
    inicio = len(saida)
    saida += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objetos) + 1)
    for p in posicoes:
        saida += b'%010d 00000 n \n' % p
    saida += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objetos) + 1, inicio)
    return bytes(saida)


# ================================================================================================ plantas de demonstração
# Rodada 5 (08/12/2026, agente Salas): a planta sugerida pelo app (plantas_sugeridas.py) em todo prédio com nome ou código,
# pelo fluxo normal (validar, salvar, enviar, publicar). O Bloco A07 continua sendo o exemplo completo: versões publicadas,
# uma em revisão e um rascunho, as âncoras de QR (prédio, Sala 2 e Sala 5) e o ponto da porta das Salas 2 e 5.
PREDIO = 'A07'
SALAS_A07 = {'s2': 'jersey-nazareno-sala-2', 's3': 'jersey-nazareno-sala-3', 's4': 'jersey-nazareno-sala-4',
             's5': 'jersey-nazareno-sala-5'}


# ================================================================================================ dados de teste
def _como(papel):
    """Age como a persona (g.usuario) dentro do pedido de preparação."""
    import contas
    g.usuario = contas.por_email(email_de(papel))
    g.modo_local = False
    return g.usuario


def _personas(criados):
    import contas
    import db
    for p in PERSONAS:
        if contas.por_email(email_de(p['papel'])):
            continue
        uid = contas.criar(nome_de(p['papel']), email_de(p['papel']), p['papel'], senha=None)
        # senha aleatória que ninguém conhece: a conta só entra pela troca de usuário
        db.executar('UPDATE usuarios SET senha_hash = ?, senha_definida_em = ? WHERE id = ?',
                    (generate_password_hash(secrets.token_urlsafe(32)), config.agora().isoformat(timespec='seconds'), uid))
        criados['personas'] = criados.get('personas', 0) + 1


def _qrs(b, criados):
    import cadastro
    import db
    alvos = [('local', PREDIO, 'ativo'), ('sala', SALAS_A07['s2'], 'ativo'), ('sala', SALAS_A07['s5'], 'ativo'),
             ('sala', SALAS_A07['s3'], 'gerado'), ('sala', SALAS_A07['s4'], 'danificado')]
    loc = b.local(PREDIO)
    codigos = {}
    for tipo, chave, status in alvos:
        chave = loc.chave if tipo == 'local' else chave
        antes = cadastro.qr_de(tipo, chave)
        q = cadastro.gerar_qr(tipo, chave)
        if antes is None:
            cadastro.mudar_status_qr(q['codigo'], status)
            criados['qr_code'] = criados.get('qr_code', 0) + 1
        codigos[chave if tipo == 'sala' else 'predio'] = q['codigo']
    # leituras dos últimos dias (K6): só números por dia, como o app conta
    hoje = config.hoje()
    for i, (codigo, n) in enumerate(((codigos['predio'], 3), (codigos[SALAS_A07['s2']], 7), (codigos[SALAS_A07['s5']], 4))):
        for d in range(1, 4):
            dia = (hoje - timedelta(days=min(d + i, hoje.day - 1))).isoformat()     # sempre no mês corrente (K6)
            db.executar('INSERT OR IGNORE INTO leitura_qr (qr_codigo, dia, leituras) VALUES (?, ?, ?)', (codigo, dia, n + d))
    return codigos


def _levantamento(b, criados):
    """Levantamento em campo de demonstração: o Bloco A07 e as Salas 2 a 5 (números fictícios)."""
    import auditoria
    import cadastro
    import db
    _como('equipe')
    loc = b.local(PREDIO)
    s2 = cadastro.sala(b, SALAS_A07['s2'])
    if s2 and s2.get('bloco_nurca') and not db.um('SELECT 1 FROM vinculo_bloco WHERE bloco_nurca = ?', (s2['bloco_nurca'],)):
        db.executar('INSERT INTO vinculo_bloco (bloco_nurca, local_chave, confirmado_em) VALUES (?, ?, ?)',
                    (s2['bloco_nurca'], loc.chave, db.agora_iso()))
        auditoria.registrar('bloco conferido em campo', '%s -> %s (%s)' % (s2['bloco_nome'], loc.nome, MARCA), categoria='levantamento')
    if not cadastro.bloco(loc.chave)['existe']:
        cadastro.gravar_bloco(loc.chave, {'andares': 2, 'acessibilidade': {'rampa': True, 'elevador': True, 'banheiro_acessivel': True,
                                                                           'piso_tatil': False},
                                          'observacoes': '%s: conferência fictícia para as telas.' % MARCA,
                                          'ultima_verificacao': config.hoje().isoformat()})
        auditoria.registrar('prédio conferido em campo', '%s (%s)' % (loc.nome, MARCA), categoria='levantamento')
        criados['bloco'] = 1
    salas = {'s2': (0, 'A07-02', 40, ['projetor', 'ar_condicionado', 'tomadas']),
             's3': (0, 'A07-03', 35, ['ar_condicionado']),
             's4': (1, 'A07-04', 30, None),
             's5': (1, 'A07-05', 45, ['projetor', 'ar_condicionado'])}
    for k, (andar, codigo, cap, recursos) in salas.items():
        chave = SALAS_A07[k]
        s = cadastro.sala(b, chave)
        if s is None or db.um("SELECT 1 FROM sala WHERE chave = ? AND levantado_por != ''", (chave,)):
            continue
        dados = {c: s.get(c) for c in ('nome', 'tipo', 'area_m2', 'setor_responsavel', 'horario_funcionamento', 'visibilidade')}
        dados.update({'codigo': codigo, 'andar': andar, 'capacidade': cap, 'recursos': recursos,
                      'local_chave': s.get('local_chave_equipe', ''), 'bloco_texto': s.get('bloco_texto', ''),
                      'acessibilidade': {'sem_degrau': True, 'elevador': True, 'porta_80': k != 's4', 'banheiro_andar': andar == 0},
                      'fonte': 'levantamento em campo de demonstração (%s), números fictícios' % MARCA,
                      'observacoes': '%s: sala conferida só para as telas.' % MARCA,
                      'ultima_verificacao': None if k == 's4' else config.hoje().isoformat()})
        cadastro.gravar_sala(chave, s['origem'], dados)
        extras = {'levantado_por': email_de('equipe')}          # o ponto da porta vem da planta (_planta)
        db.executar('UPDATE sala SET %s WHERE chave = ?' % ', '.join('%s = ?' % c for c in extras), list(extras.values()) + [chave])
        auditoria.registrar('sala conferida em campo', '%s (%s)' % (s['nome'], chave), categoria='levantamento')
        criados['sala'] = criados.get('sala', 0) + 1


def _planta(b, codigos, criados):
    """Plantas sugeridas pelo app em todos os prédios com nome ou código (rodada 5), só no banco da demonstração.

    O A07 guarda o exemplo completo: a versão 1 de cada andar desenhada pela equipe e publicada pela coordenação, a
    versão 2 do térreo em revisão (banheiro novo) e a do 1º andar em rascunho (sala nova), com cada passo na auditoria.
    Os outros prédios ganham a sugestão publicada e uma linha de resumo na auditoria."""
    import auditoria
    import db
    import interior
    import interior_equipe
    import plantas_sugeridas
    if db.um('SELECT 1 FROM planta LIMIT 1'):
        return
    n = plantas_sugeridas.gravar_sugestoes_nurca(b)            # blocos do NURCA sem prédio: localização sugerida
    if n:
        criados['nurca_sugestoes'] = n
    equipe, admin = email_de('equipe'), email_de('admin')
    loc = interior.predio(b, PREDIO)
    if loc is not None:
        por_andar = plantas_sugeridas.gerar(b, loc)
        limpos = plantas_sugeridas.validar_tudo(b, loc, por_andar)
        for andar, dados in sorted(limpos.items()):
            _como('equipe')
            linha = interior.salvar(loc, andar, dados, nota='primeiro desenho (%s)' % MARCA, fonte=plantas_sugeridas.FONTE, quem=equipe)
            interior_equipe.registrar('planta salva', '%s: versão %d' % (interior_equipe._rotulo(loc, andar), linha['versao']))
            interior.enviar(linha, equipe)
            interior_equipe.registrar('planta enviada para revisão', '%s: versão %d' % (interior_equipe._rotulo(loc, andar), linha['versao']))
            _como('admin')
            interior.publicar(interior.planta_por_id(linha['id']), admin)
            interior_equipe.registrar('planta publicada', '%s: versão %d' % (interior_equipe._rotulo(loc, andar), linha['versao']))
            criados['planta'] = criados.get('planta', 0) + 1
        _portas_das_salas(b, loc, limpos)
        _versoes_novas_a07(loc, limpos, criados)
    feitos = andares = 0
    for outro in plantas_sugeridas.elegiveis(b):
        if loc is not None and outro.chave == loc.chave:
            continue
        pubs = plantas_sugeridas.publicar_demo(b, outro, equipe, admin, como=_como)
        if pubs:
            feitos += 1
            andares += len(pubs)
    if feitos:
        criados['planta'] = criados.get('planta', 0) + andares
        _como('admin')
        auditoria.registrar('plantas sugeridas publicadas', '%d prédios, %d andares (%s)' % (feitos, andares, MARCA), categoria='levantamento')


def _portas_das_salas(b, loc, limpos):
    """Ponto da porta das Salas 2 e 5 (lon, lat) tirado da porta desenhada na planta, com o mesmo georreferenciamento:
    o mini mapa e a rota de fora terminam dentro do contorno do A07."""
    import db
    import interior_grafo as ig
    for chave in (SALAS_A07['s2'], SALAS_A07['s5']):
        for andar, dados in sorted(limpos.items()):
            sala = next((e for e in dados['elementos'] if e['tipo'] == 'sala' and e.get('sala') == chave), None)
            if sala is None:
                continue
            poli = [tuple(p) for p in sala['pontos']]
            porta = min((e for e in dados['elementos'] if e['tipo'] == 'porta'),
                        key=lambda e: ig.distancia_ao_contorno(tuple(e['ponto']), poli), default=None)
            if porta is not None:
                lon, lat = ig.Georef.de_dict(dados['georef']).lonlat(*porta['ponto'])
                db.executar('UPDATE sala SET porta_lon = ?, porta_lat = ? WHERE chave = ? AND porta_lon IS NULL',
                            (round(lon, 6), round(lat, 6), chave))
            break


def _versoes_novas_a07(loc, limpos, criados):
    """Versão 2 do A07: térreo em revisão (um banheiro novo) e 1º andar em rascunho (uma sala de estudos nova)."""
    import copy
    import interior
    import interior_equipe
    equipe = email_de('equipe')
    _como('equipe')
    if 0 in limpos:
        dados = copy.deepcopy(limpos[0])
        perto = next((e for e in dados['elementos'] if e['tipo'] == 'banheiro'), None)
        if perto is not None:
            x, y = perto['ponto']
            dados['elementos'].append({'id': 'b9', 'tipo': 'banheiro', 'ponto': [round(x - 6.0, 2), y], 'rotulo': 'Banheiro novo · %s' % MARCA,
                                       'acessivel': None})
        v2 = interior.salvar(loc, 0, dados, nota='banheiro perto da escada (%s)' % MARCA, fonte=interior.publicadas(loc.chave)[0]['fonte'],
                             quem=equipe)
        interior.enviar(v2, equipe)
        interior_equipe.registrar('planta enviada para revisão', '%s: versão %d' % (interior_equipe._rotulo(loc, 0), v2['versao']))
        criados['planta'] = criados.get('planta', 0) + 1
    if 1 in limpos:
        dados = copy.deepcopy(limpos[1])
        livre = next((e for e in dados['elementos'] if e['tipo'] == 'sala' and not e.get('sala') and e.get('uso') == 'aula'), None)
        if livre is not None:
            livre['rotulo'] = 'Sala de estudos · %s' % MARCA
        r1 = interior.salvar(loc, 1, dados, nota='sala de estudos nova, falta conferir (%s)' % MARCA,
                             fonte=interior.publicadas(loc.chave)[1]['fonte'], quem=equipe)
        interior_equipe.registrar('planta salva', '%s: versão %d' % (interior_equipe._rotulo(loc, 1), r1['versao']))
        criados['planta'] = criados.get('planta', 0) + 1


def _historias(b, criados):
    import db
    import historias
    if db.um('SELECT 1 FROM historia WHERE titulo LIKE ?', ('%' + MARCA + '%',)):
        return
    fonte = 'Texto de demonstração escrito pela equipe LASI | | %s' % config.hoje().strftime('%d/%m/%Y')
    loc = b.local(PREDIO)

    def nova(papel, alvo_tipo, chave, titulo, resumo, texto, transcricao='', periodo='2026'):
        _como(papel)
        hid = historias.criar(alvo_tipo, chave, titulo)
        historias.salvar_texto(historias.historia(hid), {'titulo': titulo, 'resumo': resumo, 'texto': texto, 'transcricao': transcricao,
                                                       'periodo': periodo, 'fontes': fonte, 'narracao': 'sintetica'})
        criados['historia'] = criados.get('historia', 0) + 1
        return hid

    # 1. gravada por uma pessoa (com autorização assinada), com foto, publicada
    t1 = 'Demonstração LASI: a primeira aula na Sala 2'
    h1 = nova('equipe', 'sala', SALAS_A07['s2'], t1, 'Relato de demonstração, gravado no navegador, para mostrar o tocador.',
              'Texto de demonstração. Uma pessoa conta como foi a primeira aula na sala. Nada aqui é um relato real: a gravação '
              'é o tom de teste do navegador.',
              transcricao='Demonstração LASI. Este é o tom de teste do navegador, no lugar da voz de uma pessoa.')
    aid = historias.criar_autorizacao(historias.historia(h1), {'pessoa_nome': 'Pessoa narradora · Demonstração LASI', 'usa_voz': '1',
                                                               'usa_texto': '1', 'usa_nome': '1',
                                                               'contato': 'narradora@%s' % DOMINIO})
    historias.assinar(dict(historias.autorizacao(aid)), {'assinada_em': config.hoje().isoformat(),
                                                         'referencia': 'Pasta de demonstração, folha 1 (%s)' % MARCA}, pdf_demonstracao())
    historias.salvar_audio(historias.historia(h1), (ARQUIVOS / 'gravacao-demonstracao.webm').read_bytes(), 'gravacao-demonstracao.webm',
                           5.0, True, aid)
    historias.salvar_foto(historias.historia(h1), png_demonstracao(), {
        'legenda': 'Desenho de demonstração de um prédio (%s), não é foto do lugar' % MARCA, 'credito': 'Equipe LASI (desenho do app)',
        'licenca': 'CC BY 4.0', 'com_pessoas': '0'})
    historias.mudar_situacao(historias.historia(h1), 'enviar')
    _como('admin')
    historias.mudar_situacao(historias.historia(h1), 'publicar')
    # 2. sem gravação: a voz sintética do navegador lê o texto; publicada
    h2 = nova('equipe', 'local', loc.chave, 'Demonstração LASI: o corredor do Bloco A07',
              'Texto de demonstração lido pela voz sintética do navegador.',
              'Este é um texto de demonstração. Sem gravação, o navegador lê a história em voz alta com a própria voz sintética. '
              'A frase lida fica marcada na tela. Quando a equipe gravar o relato de uma pessoa, com a autorização assinada, a '
              'gravação aparece no lugar da voz sintética.')
    historias.mudar_situacao(historias.historia(h2), 'enviar')
    _como('admin')
    historias.mudar_situacao(historias.historia(h2), 'publicar')
    # 3. em revisão, esperando a coordenação
    h3 = nova('equipe', 'sala', SALAS_A07['s5'], 'Demonstração LASI: a sala do 1º andar',
              'História de demonstração enviada para revisão.', 'Texto de demonstração que espera a revisão da coordenação.')
    historias.mudar_situacao(historias.historia(h3), 'enviar')
    # 4. rascunho incompleto (mostra o que falta)
    _como('equipe')
    historias.criar('local', loc.chave, 'Demonstração LASI: rascunho de uma história')
    criados['historia'] += 1
    # 5. publicada e depois retirada do ar: a autorização do texto foi revogada a pedido
    h5 = nova('equipe', 'local', loc.chave, 'Demonstração LASI: história retirada a pedido',
              'História de demonstração que saiu do ar quando a autorização foi revogada.', 'Texto de demonstração.')
    a5 = historias.criar_autorizacao(historias.historia(h5), {'pessoa_nome': 'Pessoa autora · Demonstração LASI', 'usa_texto': '1'})
    historias.assinar(dict(historias.autorizacao(a5)), {'assinada_em': config.hoje().isoformat(), 'referencia': MARCA}, pdf_demonstracao())
    historias.mudar_situacao(historias.historia(h5), 'enviar')
    _como('admin')
    historias.mudar_situacao(historias.historia(h5), 'publicar')
    _como('equipe')
    historias.revogar(dict(historias.autorizacao(a5)), 'pedido por e-mail de demonstração (%s)' % MARCA)
    # pedido do público (aberto) sobre a história gravada
    g.usuario = None
    historias.registrar_pedido(historias.historia(h1), 'correcao', 'Demonstração LASI: a data da primeira aula está errada.',
                               'visitante@%s' % DOMINIO)


BENS = [
    # tombamento, descrição, categoria, marca, estado, situação, sala
    ('DEMO-0001', 'Projetor multimídia · Demonstração LASI', 'Projetores', 'Marca de demonstração', 'bom', 'em_uso', 's2'),
    ('DEMO-0002', 'Ar-condicionado split · Demonstração LASI', 'Climatização', 'Marca de demonstração', 'regular', 'em_uso', 's2'),
    ('DEMO-0003', 'Mesa do professor · Demonstração LASI', 'Mobiliário', '', 'bom', 'em_uso', 's2'),
    ('DEMO-0004', 'Cadeira giratória · Demonstração LASI', 'Mobiliário', '', 'regular', 'ocioso', 's2'),
    ('DEMO-0005', 'Quadro branco · Demonstração LASI', 'Mobiliário', '', 'ruim', 'em_manutencao', 's2'),
    ('DEMO-0006', 'Projetor multimídia · Demonstração LASI', 'Projetores', 'Marca de demonstração', 'novo', 'em_uso', 's5'),
    ('DEMO-0007', 'Computador de mesa · Demonstração LASI', 'Informática', 'Marca de demonstração', 'inservivel', 'baixado', 's5'),
    ('DEMO-0008', 'Notebook · Demonstração LASI', 'Informática', 'Marca de demonstração', 'bom', 'em_uso', 's5'),
]


def _patrimonio(criados):
    import db
    import patrimonio
    if db.um('SELECT 1 FROM patrimonio_bem WHERE tombamento = ?', ('DEMO-0001',)):
        return
    _como('patrimonio')
    for tomb, desc, cat, marca, estado, situacao, sala in BENS:
        patrimonio.gravar_bem({'tombamento': tomb, 'descricao': desc, 'categoria': cat, 'marca': marca, 'estado': estado,
                               'situacao': situacao, 'setor_responsavel': 'Setor de demonstração (%s)' % MARCA,
                               'sala_chave': SALAS_A07[sala], 'observacoes': '%s: bem fictício.' % MARCA})
        patrimonio.registrar('bem cadastrado', '%s: %s' % (tomb, desc))
        criados['patrimonio_bem'] = criados.get('patrimonio_bem', 0) + 1
    # conferência concluída na Sala 2, com divergências
    cid, _ = patrimonio.abrir_conferencia(SALAS_A07['s2'])
    c = patrimonio.conferencia(cid)
    patrimonio.marcar(c, 'DEMO-0001', 'encontrado')
    patrimonio.marcar(c, 'DEMO-0002', 'estado_mudou', estado_novo='ruim', observacao='não gela (%s)' % MARCA)
    patrimonio.marcar(c, 'DEMO-0003', 'encontrado')
    patrimonio.marcar(c, 'DEMO-0005', 'encontrado')
    patrimonio.marcar(c, 'DEMO-0008')                                        # registrado na Sala 5: "outra sala"
    patrimonio.marcar(c, 'DEMO-0099', 'novo', descricao='Cadeira universitária azul · Demonstração LASI')
    patrimonio.concluir(c, {'conferente_nome': 'Pessoa do patrimônio · Demonstração LASI', 'conferente_setor': 'Setor de demonstração',
                            'declaro': '1', 'observacoes': '%s: conferência fictícia (a cadeira DEMO-0004 não estava na sala).' % MARCA})
    # conferência aberta na Sala 5 (em andamento)
    cid2, _ = patrimonio.abrir_conferencia(SALAS_A07['s5'])
    patrimonio.marcar(patrimonio.conferencia(cid2), 'DEMO-0006', 'encontrado')
    criados['patrimonio_conferencia'] = 2
    # o que a página pública da sala mostra (só o rótulo, nunca o tombamento)
    agora = db.agora_iso()
    for cat, rotulo in (('Projetores', 'Projetor'), ('Climatização', 'Ar-condicionado')):
        db.executar('INSERT OR IGNORE INTO patrimonio_resumo_publico (categoria, rotulo, definido_em, definido_por) VALUES (?, ?, ?, ?)',
                    (cat, rotulo, agora, email_de('patrimonio')))


def _avisos(b, criados):
    import cadastro
    import db
    if db.um('SELECT 1 FROM correcao WHERE descricao LIKE ?', ('%' + MARCA + '%',)):
        return
    g.usuario = None
    loc = b.local(PREDIO)
    url = lambda tipo, chave: url_for('publico.sala' if tipo == 'sala' else 'publico.local', chave=chave, _external=True)  # noqa: E731
    lista = [('sala', SALAS_A07['s5'], 'Sala 5 · Bloco Jersey Nazareno', 'nome', 'Demonstração LASI: a placa da porta diz Sala 6.',
              'visitante@%s' % DOMINIO, True, None),
             ('local', loc.chave, loc.nome, 'acessibilidade', 'Demonstração LASI: a rampa da entrada tem um buraco.', '', False, 'em_analise'),
             ('sala', SALAS_A07['s2'], 'Sala 2 · Bloco Jersey Nazareno', 'recursos', 'Demonstração LASI: o projetor não liga.',
              'aluna@%s' % DOMINIO, False, 'resolvido')]
    for tipo, chave, nome, t, desc, contato, pelo_qr, depois in lista:
        g.usuario = None
        protocolo = cadastro.registrar_aviso(tipo, chave, nome, t, desc, contato, pelo_qr)
        cadastro.email_aviso_recebido(protocolo, contato, nome, url(tipo, chave))
        criados['correcao'] = criados.get('correcao', 0) + 1
        if depois:
            _como('equipe')
            a = dict(db.um('SELECT * FROM correcao WHERE protocolo = ?', (protocolo,)))
            nota = 'Demonstração LASI: conferido no local.' if depois == 'resolvido' else ''
            cadastro.email_aviso_status(a, depois, nota, url(tipo, chave))
            cadastro.mudar_status_aviso(a['id'], depois, nota)
            import auditoria
            auditoria.registrar('aviso %s' % cadastro.STATUS_AVISO[depois].lower(), protocolo, categoria='aviso')


def _vista_e_pontos(b, criados):
    """Pacote A: um estacionamento levantado, um laboratório conferido, a categoria de um prédio e pontos da equipe."""
    import db
    import vista
    agora = db.agora_iso()
    equipe = email_de('equipe')
    est = vista.estacionamentos_osm(b)
    if est and not db.um('SELECT 1 FROM estacionamento_levantamento'):
        e = est[0]
        db.executar('INSERT INTO estacionamento_levantamento (osm, vagas_total, vagas_pcd, vagas_idosos, vagas_moto, coberto, acesso, cobranca, '
                    'observacoes, levantado_em, levantado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (e['osm'], 64, 1, 2, 6, 'nao', 'livre', 'nao', '%s: contagem fictícia para as telas.' % MARCA, agora, equipe))
        criados['estacionamento_levantamento'] = 1
    if not db.um('SELECT 1 FROM ponto_equipe'):
        perto = b.local('B05') or b.local(PREDIO)
        lon, lat = perto.centro
        pontos = [('reprografia', 'Reprografia · Demonstração LASI', 'Cópias e impressão (ponto de demonstração).', 'publicado', 0.00012, 0.0001,
                   'seg a sex, 8h às 17h'),
                  ('taxi', 'Ponto de táxi · Demonstração LASI', 'Ponto de demonstração, ainda em rascunho.', 'rascunho', -0.0004, 0.0003, ''),
                  ('cantina', 'Cantina · Demonstração LASI', 'Ponto de demonstração retirado do mapa.', 'retirado', 0.0003, -0.0002, '')]
        for cat, nome, desc, situacao, dx, dy, horario in pontos:
            db.executar('INSERT INTO ponto_equipe (categoria, nome, descricao, local_chave, andar, lon, lat, horario, acessivel, fonte, fonte_url, '
                        'situacao, verificado_em, criado_em, criado_por, atualizado_em, atualizado_por) '
                        "VALUES (?, ?, ?, ?, NULL, ?, ?, ?, 'sim', ?, '', ?, ?, ?, ?, ?, ?)",
                        (cat, nome, desc, perto.chave, round(lon + dx, 6), round(lat + dy, 6), horario, 'Levantamento de demonstração (%s)' % MARCA,
                         situacao, config.hoje().isoformat(), agora, equipe, agora, equipe))
            criados['ponto_equipe'] = criados.get('ponto_equipe', 0) + 1


def _registros(criados):
    import db
    if db.um('SELECT 1 FROM reuniao_gestao WHERE decisoes LIKE ?', ('%' + MARCA + '%',)):
        return
    agora, quem = db.agora_iso(), email_de('equipe')
    hoje = config.hoje()
    db.executar('INSERT INTO reuniao_gestao (data, setores, usou_painel, ata_referencia, decisoes, registrado_em, registrado_por) '
                'VALUES (?, ?, 1, ?, ?, ?, ?)', ((hoje - timedelta(days=12)).isoformat(), 'PREFCAM, PROGRAD (demonstração)',
                                                 'Ata de demonstração', '%s: reunião fictícia para as telas.' % MARCA, agora, quem))
    db.executar('INSERT INTO mapathon (data, nome, participantes, edicoes, relatorio_referencia, registrado_em, registrado_por) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)', ((hoje - timedelta(days=20)).isoformat(), 'Mapathon #MapaUFAC · Demonstração LASI', 18, 42,
                                                 'Relatório de demonstração', agora, quem))
    db.executar('INSERT INTO rota_conferida (de, para, sem_escadas, data, quem_conferiu, resultado, observacao, registrado_em, registrado_por) '
                "VALUES (?, ?, 1, ?, ?, 'com_obstaculos', ?, ?, ?)", ('local:A06', 'local:%s' % PREDIO, (hoje - timedelta(days=3)).isoformat(),
                                                                        'Projeto 3.2 (demonstração)', '%s: meio-fio sem rebaixo.' % MARCA,
                                                                        agora, quem))
    criados['registros'] = 3


def preparar(app):
    """Cria as personas e os dados de teste que faltam. Rodar de novo não duplica nada. Devolve {tabela: criados}."""
    import auditoria
    import db
    criados = {}
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        _personas(criados)
        codigos = _qrs(b, criados)
        _levantamento(b, criados)
        _planta(b, codigos, criados)
        _historias(b, criados)
        _patrimonio(criados)
        _avisos(b, criados)
        _vista_e_pontos(b, criados)
        _registros(criados)
        for extra in PREPARAR_EXTRAS:      # pacotes que entraram depois (mapa 3D e ocorrências)
            extra(b, criados)
        g.usuario = None
        if criados:
            auditoria.registrar('demonstração preparada', ', '.join('%s: %d' % kv for kv in sorted(criados.items())),
                                categoria='operacao', usuario=(None, 'gerenciar.py (demonstração)'))
        db.fechar()
    return criados


# ================================================================================================ rotas (só no modo demonstração)
@bp.get('/demonstracao')
def pagina():
    return render_template('demonstracao.html', lista=personas(), atual=persona_atual())


def _abrir_sessao(u):
    """Sessão nova para a conta de teste: nada da sessão anterior fica (mesmo formato do login)."""
    session.clear()
    session.permanent = True
    session['uid'] = u['id']
    session['ver'] = u['sessao_versao']
    session['login_em'] = config.agora().isoformat(timespec='seconds')
    session['csrf'] = secrets.token_urlsafe(32)
    g.usuario = u
    g.modo_local = False


@bp.post('/demonstracao/trocar')
def trocar():
    return _trocar_para(request.form.get('persona', ''), request.form.get('tour') or '')


@bp.get('/demonstracao/entrar/<papel>')
def entrar(papel):
    """Link do site (bloco "demo") e do fim dos tours ("Veja pelo olhar de outra pessoa"). Rodada 5 (08/12/2026): o GET só
    mostra a confirmação; a troca da sessão de teste é um POST com CSRF (entrar_confirmar). Se a pessoa já é essa persona,
    vai direto para o tour (nada muda na sessão). Só existe no modo demonstração, como as outras rotas deste arquivo."""
    alvo = next((p for p in personas() if p['papel'] == papel), None)
    if not alvo:
        abort(400)
    tour = (request.args.get('tour') or '').strip()
    destino = DESTINO_DO_TOUR(tour) if (tour and DESTINO_DO_TOUR) else None
    if persona_atual() == papel:
        return redirect(destino or url_for(alvo['inicio']))
    return render_template('demonstracao_entrar.html', alvo=alvo, tour=tour if destino else '')


@bp.post('/demonstracao/entrar/<papel>')
def entrar_confirmar(papel):
    return _trocar_para(papel, request.form.get('tour') or '')


def _trocar_para(escolha, tour=''):
    import auditoria
    import contas
    alvo = next((p for p in personas() if p['papel'] == escolha), None)
    if not alvo:
        abort(400)
    anterior = (getattr(g, 'usuario', None) or {'email': ''})['email'] or 'visitante'
    if alvo.get('entrar'):                 # persona sem conta da equipe (PERSONAS_EXTRAS)
        session.clear()
        session['csrf'] = secrets.token_urlsafe(32)
        g.usuario = None
        alvo['entrar']()
    elif alvo['papel'] == 'visitante':
        session.clear()
        session['csrf'] = secrets.token_urlsafe(32)
        g.usuario = None
    else:
        u = contas.por_email(alvo['email'])
        if not u or not u['ativo']:
            flash('Esse usuário de teste não existe neste banco. Use "Recomeçar demonstração" ou rode '
                  'python gerenciar.py demo-preparar.', 'erro')
            return redirect(url_for('demo.pagina'))
        _abrir_sessao(u)
    auditoria.registrar('troca de usuário (demonstração)', '%s -> %s' % (anterior, alvo['email'] or 'visitante'), categoria='conta',
                        usuario=None if g.usuario else (None, 'visitante (demonstração)'))
    flash('Agora você está como %s.' % alvo['nome'], 'ok')
    tour = (tour or '').strip()
    if tour and DESTINO_DO_TOUR:           # "Começar o tour": primeira tela do tour da persona com ?tour= (tour.js)
        destino = DESTINO_DO_TOUR(tour)
        if destino:
            return redirect(destino)
    return redirect(url_for(alvo['inicio']))


@bp.post('/demonstracao/recomecar')
def recomecar():
    import auditoria
    import contas
    import db
    if persona_atual() != 'admin':
        abort(403, description='papel')
    cfg = dict(current_app.config)
    db.fechar()
    preparar_pasta(cfg, novo=True)
    copiar_banco_do_pacote(cfg['DB_PATH'])
    import migracoes
    migracoes.aplicar(cfg['DB_PATH'])
    preparar(current_app)
    u = contas.por_email(email_de('admin'))
    _abrir_sessao(u)
    auditoria.registrar('demonstração recomeçada', 'banco copiado do pacote e dados de teste refeitos', categoria='operacao')
    flash('Demonstração recomeçada: banco copiado do pacote e dados de teste refeitos.', 'ok')
    return redirect(url_for('equipe.painel'))
