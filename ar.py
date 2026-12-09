"""Guia com câmera (AR) e bússola (pacote B, Guia).

- /ar: a câmera do celular com uma seta grande para o próximo ponto da rota, a distância e uma instrução curta de
  cada vez. Ao ar livre a posição vem do GPS (watchPosition) e a direção da bússola; dentro do prédio, onde o GPS
  não funciona, a posição vem do último QR code lido (cada QR é uma âncora na planta) e a direção da bússola, com a
  orientação da planta tirada do contorno georreferenciado. Sem WebXR (não funciona no iPhone). Sempre há o modo sem
  câmera (só a seta) e a lista de passos em texto.
- /ar/arvore.json: árvore de caminhos mais curtos até o destino (rotas a pé do OSM + plantas publicadas). O pedido
  leva só o destino: a posição do GPS, a câmera e o QR lido ficam no celular, que escolhe sozinho o ponto de
  partida e segue a árvore.
- Cabeçalhos por rota: câmera, localização e sensores de movimento só em /ar; media-src 'self' blob: só em /ar.
"""
import threading
from collections import OrderedDict

from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request

import cadastro
import config
import db
import interior
import interior_grafo as ig
import seguranca

bp = Blueprint('ar', __name__)

# Permissions-Policy e CSP desta página (o resto do site continua com câmera e localização bloqueadas)
POLITICAS = {
    'ar.guia': {'permissoes': {'camera': '(self)', 'geolocation': '(self)', 'accelerometer': '(self)', 'gyroscope': '(self)',
                               'magnetometer': '(self)'},
                'csp': {'media-src': "'self' blob:"}},
}
_CACHE = OrderedDict()
_TRAVA = threading.Lock()
MAX_ARVORES = 24


def base():
    return current_app.extensions['repositorio'].atual()


# =============================================================================================== cabeçalhos por rota
def politica_permissoes(texto, extras):
    """Troca ou acrescenta diretivas na Permissions-Policy (ex.: camera=() -> camera=(self))."""
    itens = [p.strip() for p in texto.split(',') if p.strip()]
    nomes = [p.split('=', 1)[0] for p in itens]
    for nome, valor in extras.items():
        if nome in nomes:
            itens[nomes.index(nome)] = '%s=%s' % (nome, valor)
        else:
            itens.append('%s=%s' % (nome, valor))
    return ', '.join(itens)


def politica_csp(texto, extras):
    partes = [p.strip() for p in texto.split(';') if p.strip()]
    nomes = [p.split(' ', 1)[0] for p in partes]
    for nome, valor in extras.items():
        if nome in nomes:
            partes[nomes.index(nome)] = '%s %s' % (nome, valor)
        else:
            partes.append('%s %s' % (nome, valor))
    return '; '.join(partes)


@bp.after_request
def cabecalhos_da_rota(resposta):
    """Roda antes de seguranca.cabecalhos (que só preenche o que falta): parte dos cabeçalhos padrão do site e
    libera só o que esta página usa."""
    regra = POLITICAS.get(request.endpoint)
    if not regra:
        return resposta
    padrao = seguranca.cabecalhos(Response())
    resposta.headers['Permissions-Policy'] = politica_permissoes(padrao.headers['Permissions-Policy'], regra['permissoes'])
    resposta.headers['Content-Security-Policy'] = politica_csp(padrao.headers['Content-Security-Policy'], regra['csp'])
    return resposta


# =============================================================================================== destinos
def resolver_destino(b, para):
    """'sala:<chave>', 'local:<chave>', 'planta:<prédio>:<andar>:<elemento>', 'banheiro' ou 'banheiro_acessivel'.
    Devolve {'nome', 'tipo', 'internos': [(prédio, nó)], 'pontos': [(lon, lat)], 'predio', 'andar', 'alvo_qr'} ou None."""
    para = (para or '').strip()
    tipo, _, chave = para.partition(':')
    ocultos = cadastro.locais_ocultos()
    if para in ('banheiro', 'banheiro_acessivel'):
        internos = []
        for c, pp in interior.predios_publicados(b).items():
            internos += [(c, n) for n in pp.banheiros(para == 'banheiro_acessivel')]
        if not internos:
            return None
        return {'nome': 'Banheiro acessível mais perto' if para == 'banheiro_acessivel' else 'Banheiro mais perto', 'tipo': 'banheiro',
                'internos': internos, 'pontos': [], 'predio': '', 'andar': None, 'alvo_qr': []}
    if tipo == 'sala':
        s = cadastro.sala(b, chave)
        if s is None or not s['publica'] or s['local'] is None or s['local'].chave in ocultos:
            return None
        pp = interior.predio_com_planta(b, s['local'].chave)
        no = pp.no_da_sala(s['chave']) if pp else None
        d = {'nome': s['titulo'], 'tipo': 'sala', 'predio': s['local'].chave, 'andar': s['andar'], 'alvo_qr': [('sala', s['chave'])]}
        if no:
            d.update(internos=[(pp.loc.chave, no)], pontos=[], andar=pp.grafo.nos[no]['andar'], com_planta=True)
        else:
            d.update(internos=[], pontos=[tuple(s['porta'])] if s.get('porta') else s['local'].vertices, com_planta=False)
        return d
    if tipo == 'local':
        loc = b.local(chave)
        if loc is None or loc.chave in ocultos or loc.tipo == 'ponto':
            return None
        d = {'nome': loc.nome, 'tipo': 'local', 'predio': loc.chave, 'andar': None, 'internos': [], 'pontos': loc.vertices,
             'alvo_qr': [('local', loc.chave)], 'com_planta': False}
        pp = interior.predio_com_planta(b, loc.chave)
        if pp is not None:
            # com planta, o destino é a entrada mais perto (e não um canto qualquer do contorno)
            entradas = [pp.no(e['valor']) for e in pp.entradas()]
            if entradas:
                d.update(internos=[(pp.loc.chave, n) for n in entradas if n], pontos=[], com_planta=True)
        return d
    if tipo == 'planta':
        predio, _, resto = chave.partition(':')
        andar, _, elem = resto.partition(':')
        pp = interior.predio_com_planta(b, predio)
        if pp is None:
            return None
        no = pp.no('%s:%s' % (andar, elem))
        if not no:
            return None
        n = pp.grafo.nos[no]
        r = pp.rotulos.get(n['andar'], {}).get(n['elem'], {})
        if n['tipo'] == 'sala' and (r.get('restrita') or not r.get('rotulo')):
            return None
        if n['tipo'] not in ('sala', 'banheiro'):
            return None
        nome = r.get('rotulo') or n['rotulo'] or 'Banheiro'
        return {'nome': '%s · %s' % (nome, interior.nome_curto(pp.loc)), 'tipo': n['tipo'], 'predio': pp.loc.chave, 'andar': n['andar'],
                'internos': [(pp.loc.chave, no)], 'pontos': [], 'alvo_qr': [], 'com_planta': True}
    return None


def _assinatura_cadastro():
    """Muda quando o cadastro de salas ou os vínculos de bloco mudam (destino, porta, sala restrita)."""
    r = db.um("SELECT COUNT(*) AS n, COALESCE(MAX(atualizado_em), '') AS m, "
              "COALESCE(GROUP_CONCAT(CASE WHEN visibilidade != 'publica' OR oculta THEN chave END), '') AS fora FROM sala")
    v = db.um("SELECT COUNT(*) AS n, COALESCE(MAX(confirmado_em), '') AS m FROM vinculo_bloco")
    return '%d-%s-%s-%d-%s' % (r['n'], r['m'], r['fora'], v['n'], v['m'])


def montar_arvore(b, para, sem_escadas):
    destino = resolver_destino(b, para)
    if destino is None:
        return None
    chave = (para, bool(sem_escadas), b.versao, interior.assinatura_publicadas(), _assinatura_cadastro(), interior.assinatura_qr(),
             tuple(sorted(cadastro.locais_ocultos())))
    with _TRAVA:
        if chave in _CACHE:
            _CACHE.move_to_end(chave)
            return _CACHE[chave]
    predios = interior.predios_publicados(b)
    arv = ig.arvore(b.grafo, {c: pp.grafo for c, pp in predios.items()}, destinos_internos=destino['internos'],
                    pontos_destino=destino['pontos'], sem_escadas=sem_escadas, contornos={c: pp.contornos for c, pp in predios.items()})
    if arv is None:
        return None
    ancoras = {}
    for codigo, a in interior.ancoras(b).items():
        pp = predios.get(a['local'])
        no = pp.grafo.no_do_elemento.get((a['andar'], a['elem'])) if pp else None
        i = arv['internos'].get('%s|%s' % (a['local'], no)) if no else None
        if i is not None:
            ancoras[codigo] = {'no': i, 'predio': a['predio_curto'], 'andar': a['andar_nome']}
    qrs = []
    for alvo_tipo, alvo_chave in destino['alvo_qr']:
        qrs += [r['codigo'] for r in db.todos("SELECT codigo FROM qr_code WHERE alvo_tipo = ? AND alvo_chave = ? AND status != 'removido'",
                                              (alvo_tipo, alvo_chave))]
    corpo = {
        'destino': {'nome': destino['nome'], 'tipo': destino['tipo'], 'andar': destino['andar'], 'predio': destino['predio'],
                    'com_planta': destino.get('com_planta', False)},
        'arvore': arv, 'ancoras': ancoras, 'qrs_destino': qrs, 'sem_escadas': bool(sem_escadas),
        'predios': {c: {'nome': interior.nome_curto(pp.loc), 'angulo': pp.georefs[pp.andares[0]].angulo} for c, pp in predios.items()},
        'gerado_em': config.agora().isoformat(timespec='seconds'),
        'fonte': 'Caminhos externos: OpenStreetMap (ODbL). Plantas internas: levantamento em campo da equipe do projeto.',
    }
    with _TRAVA:
        _CACHE[chave] = corpo
        while len(_CACHE) > MAX_ARVORES:
            _CACHE.popitem(last=False)
    return corpo


# =============================================================================================== páginas
def opcoes_destino(b):
    """Atalhos para a tela inicial do guia: prédios com planta e banheiros."""
    predios = interior.predios_publicados(b)
    return {'predios': sorted(predios.values(), key=lambda p: (p.loc.codigo == '', p.loc.codigo, p.loc.nome)),
            'banheiro': any(pp.banheiros() for pp in predios.values()),
            'banheiro_acessivel': any(pp.banheiros(True) for pp in predios.values())}


@bp.get('/ar')
def guia():
    b = base()
    para = (request.args.get('para') or '').strip()[:160]
    destino = resolver_destino(b, para) if para else None
    ancora = interior.info_ancora(request.args.get('aqui', ''))
    sem_escadas = request.args.get('sem_escadas') == '1'
    q = (request.args.get('q') or '').strip()[:120]
    resultados = []
    if q and not destino:
        # sem JavaScript, a busca do destino roda aqui (a mesma busca do mapa)
        import busca
        import publico
        resultados = [r for r in busca.buscar(publico.itens_busca(b), q, limite=12) if r.tipo in ('sala', 'local')]
    return render_template('ar_guia.html', destino=destino, para=para if destino else '', ancora=ancora, sem_escadas=sem_escadas,
                           opcoes=opcoes_destino(b), nome_curto=interior.nome_curto, nome_andar=interior.nome_andar, q=q,
                           resultados=resultados, para_invalido=bool(para and not destino))


@bp.get('/ar/arvore.json')
def arvore_json():
    if any(k in request.args for k in ('de', 'lat', 'lon', 'gps', 'aqui')):
        abort(400)            # a posição de quem usa o guia nunca vem ao servidor
    para = (request.args.get('para') or '').strip()[:160]
    sem_escadas = request.args.get('sem_escadas') == '1'
    seguranca.limitar(seguranca.LIMITE_ROTAS)
    corpo = montar_arvore(base(), para, sem_escadas)
    if corpo is None:
        abort(404)
    resp = jsonify(corpo)
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.record_once
def _registrar(estado):
    import uso
    uso.PAGINAS.update({'ar.guia'})
