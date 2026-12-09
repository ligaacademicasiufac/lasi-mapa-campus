"""Editor de plantas internas da equipe (pacote B, Guia), em /equipe/plantas.

Quem desenha: a frente F1 (Cartografia e Dados, doc 04), no levantamento em campo: permissão "editar" (papéis
equipe, ocupacao e admin). Quem aprova e publica: permissão "publicar" (hoje só o papel admin: líder do projeto ou
gestor(a) ágil, que na matriz RACI do doc 04 aprova a edição de mapa). Toda mudança vai para a auditoria (categoria
levantamento).
A imagem de fundo (planta da PREFCAM ou foto da planta afixada no prédio) é de uso interno com termo (doc 10, seção
2; doc 04, seção 6: termo de confidencialidade para quem tem acesso a plantas): fica fora de static/, só a equipe
abre, e nunca entra na página pública, no JSON público ou na exportação.
"""
import json
import secrets
import struct
from pathlib import Path

from flask import Blueprint, Response, abort, current_app, flash, g, jsonify, redirect, render_template, request, send_file, url_for

import auditoria
import cadastro
import config
import contas
import db
import interior
import interior_grafo as ig
import seguranca

bp = Blueprint('interior_equipe', __name__, url_prefix='/equipe/plantas')

# aprovar e publicar: a coordenação (a mesma permissão "publicar" que o pacote C criou para as histórias; hoje só o
# papel admin a tem). Sem ela no contas.py, vale "admin".
PERMISSAO_PUBLICAR = 'publicar' if 'publicar' in contas.PERMISSOES.get('admin', ()) else 'admin'
LIMITE_FUNDO = 2_500_000                 # o app aceita até 3 MB por pedido (MAX_CONTENT_LENGTH)
LIMITE_IMPORTAR = interior.MAX_JSON_BYTES
TIPOS_IMAGEM = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp'}
PASTA_FUNDOS = 'plantas_fundo'


@bp.before_request
def _modo_local():
    """Mesma regra da área da equipe (seguranca.carregar_usuario): sem contas, em desenvolvimento e no próprio
    computador, a área abre sem login."""
    if getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


def base():
    return current_app.extensions['repositorio'].atual()


def quem():
    return auditoria.quem()[1]


def _predio(chave):
    loc = interior.predio(base(), chave)
    if loc is None:
        abort(404)
    return loc


def _andar_ok(andar):
    if not interior.ANDAR_MIN <= andar <= interior.ANDAR_MAX:
        abort(404)


def _rotulo(loc, andar):
    return '%s, %s' % (interior.nome_curto(loc), ig.nome_andar(andar))


def registrar(acao, detalhe, categoria='levantamento'):
    auditoria.registrar(acao, detalhe, categoria=categoria)


def _conferencia(loc, linha, salas=None):
    """Regras das medidas da versão aberta, separadas pela decisão da coordenação (rodada 6): sala fora do contorno e
    salas sobrepostas impedem publicar; sala de destino sem porta para o corredor é aviso. {'impedem', 'avisos'}."""
    dados = linha['dados']
    georef = ig.Georef.de_dict(dados['georef']) if dados.get('georef') else _georef_do_andar(loc, linha['andar'])
    salas = interior.salas_do_predio(base(), loc.chave) if salas is None else salas
    return interior.conferencia_da_revisao(dados, interior.contorno_plano(loc, georef), salas)


# =============================================================================================== lista e prédio
@bp.get('/')
@seguranca.so_equipe
def lista():
    b = base()
    res = interior.resumo()
    filtro = request.args.get('f', 'todos')
    filtro = filtro if filtro in ('todos', 'com', 'sem', 'revisao') else 'todos'
    ocultos = cadastro.locais_ocultos()
    linhas = []
    for loc in interior.predios_elegiveis(b):
        andares = res.get(loc.chave, {})
        tem_pub = any(v['publicada'] for v in andares.values())
        em_rev = any(v['aberta'] == 'em_revisao' for v in andares.values())
        if filtro == 'com' and not tem_pub or filtro == 'sem' and andares or filtro == 'revisao' and not em_rev:
            continue
        linhas.append({'loc': loc, 'andares': sorted(andares.items()), 'tem_pub': tem_pub, 'em_rev': em_rev, 'oculto': loc.chave in ocultos,
                       'codigo': cadastro.codigo_local(b, loc)})
    linhas.sort(key=lambda x: (not x['andares'], x['loc'].sem_nome, x['codigo'] == '', x['codigo'], x['loc'].nome))
    contagem = {'predios': len(interior.predios_elegiveis(b)), 'publicados': sum(1 for v in res.values() if any(a['publicada'] for a in v.values())),
                'revisao': sum(1 for v in res.values() if any(a['aberta'] == 'em_revisao' for a in v.values())),
                'andares_publicados': sum(1 for v in res.values() for a in v.values() if a['publicada'])}
    import plantas_sugeridas
    sugestoes = plantas_sugeridas.candidatos(b, res) if seguranca.pode('editar') else []
    # rodada 6 (D3): salas por uso em cada prédio e no total, na ordem da tabela dos usos
    usos = interior.contagem_usos(b)
    for x in linhas:
        cont = usos.get(x['loc'].chave, {})
        x['usos'] = [(u, cont[u['chave']]) for u in interior.usos_lista() if cont.get(u['chave'])]
        x['salas'] = sum(n for _, n in x['usos'])          # a coluna "Salas por uso" ordena pelo total de salas
    total = {}
    for cont in usos.values():
        for k, n in cont.items():
            total[k] = total.get(k, 0) + n
    usos_total = [(u, total[u['chave']]) for u in interior.usos_lista() if total.get(u['chave'])]
    return render_template('interior_equipe_lista.html', linhas=linhas, filtro=filtro, contagem=contagem, SITUACOES=interior.SITUACOES, usos_total=usos_total,
                           nome_andar=interior.nome_andar, sugestoes=sugestoes, codigo_local=lambda l: cadastro.codigo_local(b, l))


@bp.get('/<chave>')
@seguranca.so_equipe
def predio(chave):
    b = base()
    loc = _predio(chave)
    outro = request.args.get('andar', type=int)
    if outro is not None and interior.ANDAR_MIN <= outro <= interior.ANDAR_MAX:
        return redirect(url_for('interior_equipe.editor', chave=loc.chave, andar=outro))     # "Outro andar" (formulário GET)
    if loc.chave != chave:
        return redirect(url_for('interior_equipe.predio', chave=loc.chave))
    todas = interior.versoes(loc.chave)
    por_andar = {}
    for v in todas:
        por_andar.setdefault(v['andar'], []).append(v)
    andares = sorted(set(interior.andares_sugeridos(b, loc)) | set(por_andar))
    fundos = {r['andar']: dict(r) for r in db.todos('SELECT * FROM planta_fundo WHERE local_chave = ? AND removido_em IS NULL ORDER BY id',
                                                   (loc.chave,))}
    import plantas_sugeridas
    conferencias, salas = {}, interior.salas_do_predio(b, loc.chave)
    for a, vs in por_andar.items():
        linha = next((v for v in vs if v['situacao'] in ('rascunho', 'em_revisao')), None)
        if linha:
            try:
                conferencias[a] = _conferencia(loc, linha, salas)
            except Exception:                  # a lista é ajuda; o "Aprovar e publicar" confere de novo no servidor
                conferencias[a] = {'impedem': [], 'avisos': []}
    return render_template('interior_equipe_predio.html', loc=loc, andares=andares, por_andar=por_andar, fundos=fundos, conferencias=conferencias,
                           SITUACOES=interior.SITUACOES, nome_andar=interior.nome_andar, nome_curto=interior.nome_curto(loc),
                           pode_publicar=seguranca.pode(PERMISSAO_PUBLICAR), oculto=loc.chave in cadastro.locais_ocultos(),
                           codigo=cadastro.codigo_local(b, loc), limite_fundo=LIMITE_FUNDO,
                           pode_sugestao=not plantas_sugeridas.motivo_sem_sugestao(loc))


@bp.post('/sugestao')
@seguranca.requer('editar')
def comecar_sugestao():
    """"Começar pela sugestão" (rodada 5, 08/12/2026): o gerador do app (plantas_sugeridas) desenha corredor, salas,
    portas, entradas, escada, elevador e banheiros sobre o contorno do prédio sem planta, como RASCUNHO de cada andar.
    A equipe confere e corrige no levantamento em campo; nunca publica sozinho (enviar, revisar, publicar de sempre)."""
    import plantas_sugeridas
    b = base()
    loc = _predio((request.form.get('chave') or '').strip()[:80])
    motivo = plantas_sugeridas.motivo_sem_sugestao(loc)
    if motivo:
        flash('Não dá para começar pela sugestão: %s.' % motivo, 'erro')
        return redirect(url_for('interior_equipe.predio', chave=loc.chave))
    feitos = plantas_sugeridas.rascunho(b, loc, quem())
    if not feitos:
        flash('O contorno deste prédio não comporta a sugestão. Desenhe o andar à mão.', 'erro')
    else:
        nomes = ', '.join(interior.nome_andar(a) for a in feitos)
        registrar('planta começada pela sugestão', '%s: %s (rascunho)' % (interior.nome_curto(loc), nomes))
        flash('Rascunho criado pela sugestão: %s. Confira no prédio e envie para revisão.' % nomes, 'ok')
    return redirect(url_for('interior_equipe.predio', chave=loc.chave))


# =============================================================================================== editor
def _georef_do_andar(loc, andar):
    """Georreferência do rascunho aberto, senão da versão publicada, senão de outro andar do prédio, senão nova."""
    for linha in (interior.aberta(loc.chave, andar), interior.publicadas(loc.chave).get(andar)):
        if linha and linha['dados'].get('georef'):
            return ig.Georef.de_dict(linha['dados']['georef'])
    outro = db.um("SELECT dados FROM planta WHERE local_chave = ? AND situacao IN ('publicada', 'rascunho', 'em_revisao') ORDER BY id DESC LIMIT 1",
                  (loc.chave,))
    if outro:
        try:
            return ig.Georef.de_dict(json.loads(outro['dados'])['georef'])
        except (ValueError, KeyError):
            pass
    return interior.georef_novo(loc)


def _outros_andares(loc, andar):
    """Desenho dos outros andares (rascunho aberto ou publicado) para conferir escadas e elevadores com par."""
    saida = {}
    for v in interior.versoes(loc.chave):
        if v['andar'] == andar or v['andar'] in saida or v['situacao'] not in ('rascunho', 'em_revisao', 'publicada'):
            continue
        aberta = interior.aberta(loc.chave, v['andar'])
        linha = aberta or interior.publicadas(loc.chave).get(v['andar'])
        if linha and linha['dados'].get('georef'):
            saida[v['andar']] = (ig.Georef.de_dict(linha['dados']['georef']), linha['dados']['elementos'])
    return saida


def _fundo(loc, andar):
    r = db.um('SELECT * FROM planta_fundo WHERE local_chave = ? AND andar = ? AND removido_em IS NULL ORDER BY id DESC LIMIT 1',
              (loc.chave, andar))
    return dict(r) if r else None


@bp.get('/<chave>/<int(signed=True):andar>')
@seguranca.so_equipe
def editor(chave, andar):
    b = base()
    loc = _predio(chave)
    _andar_ok(andar)
    georef = _georef_do_andar(loc, andar)
    aberta = interior.aberta(loc.chave, andar)
    publicada = interior.publicadas(loc.chave).get(andar)
    linha = aberta or publicada
    elementos = linha['dados']['elementos'] if linha else []
    salas = interior.salas_do_predio(b, loc.chave)
    qrs = interior.qrs_do_predio(b, loc.chave)
    nomes_qr = {}
    for codigo, q in qrs.items():
        if q['alvo_tipo'] == 'sala':
            s = salas.get(q['alvo_chave'])
            nomes_qr[codigo] = s['titulo'] if s else q['alvo_chave']
        else:
            nomes_qr[codigo] = loc.nome
    verticais = []
    outros = _outros_andares(loc, andar)
    for a, (_, els) in outros.items():
        verticais += [{'tipo': e['tipo'], 'grupo': e.get('grupo', ''), 'andar': a} for e in els if e['tipo'] in ig.VERTICAIS]
    # andar mais perto (de baixo primeiro), desenhado em cinza por baixo para alinhar escadas, elevadores e paredes
    fantasma = None
    if outros:
        a_perto = min(outros, key=lambda a: (abs(a - andar), a > andar))
        g_outro, els_outro = outros[a_perto]
        if abs(g_outro.angulo - georef.angulo) < 0.01 and g_outro.origem == georef.origem:
            fantasma = {'andar': a_perto, 'nome': interior.nome_andar(a_perto), 'elementos': els_outro}
    fundo = _fundo(loc, andar)
    pode_editar = seguranca.pode('editar')
    dados = {
        'local': loc.chave, 'andar': andar, 'nome': interior.nome_curto(loc), 'andar_nome': interior.nome_andar(andar),
        'georef': georef.como_dict(), 'contorno': [[[round(p[0], 2), round(p[1], 2)] for p in anel] for anel in interior.contorno_plano(loc, georef)],
        'elementos': elementos, 'atualizado_em': aberta['atualizado_em'] if aberta else '',
        'situacao': aberta['situacao'] if aberta else ('publicada' if publicada else ''),
        'versao': (aberta or publicada or {}).get('versao'),
        'salas': sorted([{'chave': s['chave'], 'nome': s['titulo'], 'curto': s['codigo'] or s['nome'], 'simples': interior.nome_simples(s), 'andar': s['andar'],
                          'restrita': not s['publica'],
                          'grupo': s.get('origem') if s.get('origem') in ('nurca', 'coordenacao') else 'outra'} for s in salas.values()],
                        key=lambda s: (s['andar'] != andar, interior.texto_ordem(s['nome']))),
        'qrs': [{'codigo': c, 'nome': nomes_qr[c]} for c in sorted(qrs)],
        'verticais': verticais,
        'fantasma': fantasma,
        'fundo': ({'id': fundo['id'], 'url': url_for('interior_equipe.fundo', fid=fundo['id']), 'ajuste': json.loads(fundo['ajuste'] or '{}'),
                   'largura_px': fundo['largura_px'], 'altura_px': fundo['altura_px']} if fundo and pode_editar else None),
        'urls': {'salvar': url_for('interior_equipe.salvar', chave=loc.chave, andar=andar),
                 'predio': url_for('interior_equipe.predio', chave=loc.chave)},
        'pode_editar': pode_editar,
        'tipos': interior.TIPOS,
        # rodada 6 (Editor): tabela dos usos (cor, ícone, palavra) para o editor e a prévia
        'usos': [{k: u[k] for k in ('chave', 'rotulo', 'cor', 'icone', 'destino')} for u in interior.usos_lista()],
        'uso_padrao': interior.USO_PADRAO,
    }
    av = []
    if linha:
        try:
            av = interior.avisos(linha['dados'], andar, georef, _outros_andares(loc, andar), salas, interior.contorno_plano(loc, georef))
        except Exception:                      # aviso nunca impede abrir o editor
            av = []
    dados['avisos'] = av
    return render_template('interior_editor.html', loc=loc, andar=andar, dados=dados, aberta=aberta, publicada=publicada, avisos=av,
                           nome_andar=interior.nome_andar, nome_curto=interior.nome_curto(loc), SITUACOES=interior.SITUACOES,
                           simbolos=interior.simbolos_svg(), pode_publicar=seguranca.pode(PERMISSAO_PUBLICAR))


@bp.post('/<chave>/<int(signed=True):andar>/salvar')
@seguranca.requer('editar')
def salvar(chave, andar):
    b = base()
    loc = _predio(chave)
    _andar_ok(andar)
    if (request.content_length or 0) > interior.MAX_JSON_BYTES + 20_000:
        return jsonify({'erro': 'Desenho grande demais.'}), 413
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        return jsonify({'erro': 'Pedido inválido.'}), 400
    georef = _georef_do_andar(loc, andar)
    salas = interior.salas_do_predio(b, loc.chave)
    try:
        limpo = interior.validar({'elementos': corpo.get('elementos')}, georef, set(salas), interior.qrs_do_predio(b, loc.chave))
        # esperado: atualizado_em do rascunho que o editor abriu ('' = o editor abriu sem rascunho aberto)
        esperado = corpo.get('esperado') if isinstance(corpo.get('esperado'), str) else None
        linha = interior.salvar(loc, andar, limpo, nota=interior._texto(corpo.get('nota'), 300), fonte=interior._texto(corpo.get('fonte'), 300),
                                quem=quem(), esperado=esperado)
    except interior.ErroPlanta as erro:
        conflito = 'Outra pessoa salvou' in str(erro)
        return jsonify({'erro': str(erro)}), 409 if conflito else 400
    fundo = corpo.get('fundo')
    if isinstance(fundo, dict) and isinstance(fundo.get('id'), int):
        _ajustar_fundo(loc, andar, fundo['id'], fundo.get('ajuste'))
    registrar('planta salva', '%s: versão %d (rascunho), %d elementos' % (_rotulo(loc, andar), linha['versao'], len(limpo['elementos'])))
    av = interior.avisos(limpo, andar, georef, _outros_andares(loc, andar), salas, interior.contorno_plano(loc, georef))
    return jsonify({'ok': True, 'atualizado_em': linha['atualizado_em'], 'versao': linha['versao'], 'situacao': linha['situacao'],
                    'avisos': av, 'hora': linha['atualizado_em'][11:16].replace(':', 'h')})


def _ajustar_fundo(loc, andar, fid, ajuste):
    r = db.um('SELECT * FROM planta_fundo WHERE id = ? AND local_chave = ? AND andar = ? AND removido_em IS NULL', (fid, loc.chave, andar))
    if not r or not isinstance(ajuste, dict):
        return
    limpo = {}
    for k, (lo, hi) in {'x': (-500, 500), 'y': (-500, 500), 'largura': (1, 2000), 'rotacao': (-360, 360), 'opacidade': (0, 1)}.items():
        v = ajuste.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi:
            limpo[k] = round(float(v), 3)
    limpo['visivel'] = bool(ajuste.get('visivel', True))
    db.executar('UPDATE planta_fundo SET ajuste = ? WHERE id = ?', (json.dumps(limpo), fid))


# =============================================================================================== fluxo das versões
def _aberta_ou_404(loc, andar):
    linha = interior.aberta(loc.chave, andar)
    if not linha:
        flash('Não há rascunho aberto neste andar.', 'erro')
        return None
    return linha


def _voltar(loc, andar=None):
    return redirect(seguranca.destino_seguro(request.form.get('voltar', ''), url_for('interior_equipe.predio', chave=loc.chave)))


@bp.post('/<chave>/<int(signed=True):andar>/enviar')
@seguranca.requer('editar')
def enviar(chave, andar):
    loc = _predio(chave)
    linha = _aberta_ou_404(loc, andar)
    if linha:
        try:
            interior.enviar(linha, quem())
            registrar('planta enviada para revisão', '%s: versão %d' % (_rotulo(loc, andar), linha['versao']))
            flash('%s: versão %d enviada para revisão. A administração do projeto aprova e publica.' % (_rotulo(loc, andar), linha['versao']), 'ok')
            conf = _conferencia(loc, linha)        # enviar continua livre; a lista vai junto para a revisão
            if conf['impedem']:
                flash('Antes de publicar, corrija %d %s: sala fora do contorno ou sobreposta (lista no andar).'
                      % (len(conf['impedem']), 'problema' if len(conf['impedem']) == 1 else 'problemas'), 'aviso')
            elif conf['avisos']:
                flash('Enviada com %d %s de porta e corredor (lista no andar).'
                      % (len(conf['avisos']), 'aviso' if len(conf['avisos']) == 1 else 'avisos'), 'aviso')
        except interior.ErroPlanta as erro:
            flash(str(erro), 'erro')
    return _voltar(loc)


def _motivo_que_impede(loc, linha):
    """Texto do bloqueio do "Aprovar e publicar" (decisão da coordenação, rodada 6) ou '' quando pode publicar."""
    impedem = _conferencia(loc, linha)['impedem']
    if not impedem:
        return ''
    textos = [a['texto'] for a in impedem[:3]]
    if len(impedem) > 3:
        textos.append('E mais %d.' % (len(impedem) - 3))
    return 'Não dá para publicar o %s: %s Corrija no editor ou devolva para ajuste.' % (ig.nome_andar(linha['andar']).lower(), ' '.join(textos))


@bp.post('/<chave>/<int(signed=True):andar>/publicar')
@seguranca.requer(PERMISSAO_PUBLICAR)
def publicar(chave, andar):
    loc = _predio(chave)
    linha = _aberta_ou_404(loc, andar)
    if linha:
        motivo = _motivo_que_impede(loc, linha) if linha['situacao'] == 'em_revisao' else ''
        if motivo:
            flash(motivo, 'erro')
            return _voltar(loc)
        try:
            interior.publicar(linha, quem())
            registrar('planta publicada', '%s: versão %d' % (_rotulo(loc, andar), linha['versao']))
            flash('%s: versão %d publicada. Já aparece na página do prédio e no guia.' % (_rotulo(loc, andar), linha['versao']), 'ok')
            if loc.chave in cadastro.locais_ocultos():
                flash('Este prédio está na lista de exclusões: a planta não aparece para o público enquanto ele estiver lá.', 'aviso')
        except interior.ErroPlanta as erro:
            flash(str(erro), 'erro')
    return _voltar(loc)


@bp.post('/<chave>/<int(signed=True):andar>/devolver')
@seguranca.requer(PERMISSAO_PUBLICAR)
def devolver(chave, andar):
    loc = _predio(chave)
    linha = _aberta_ou_404(loc, andar)
    if linha:
        try:
            interior.devolver(linha, quem(), request.form.get('nota', ''))
            registrar('planta devolvida para ajuste', '%s: versão %d' % (_rotulo(loc, andar), linha['versao']))
            flash('Versão %d devolvida para ajuste, com a sua nota.' % linha['versao'], 'ok')
        except interior.ErroPlanta as erro:
            flash(str(erro), 'erro')
    return _voltar(loc)


@bp.post('/<chave>/<int(signed=True):andar>/descartar')
@seguranca.requer('editar')
def descartar(chave, andar):
    loc = _predio(chave)
    linha = _aberta_ou_404(loc, andar)
    if linha:
        interior.descartar(linha, quem())
        registrar('rascunho de planta descartado', '%s: versão %d' % (_rotulo(loc, andar), linha['versao']))
        flash('Rascunho da versão %d descartado (fica no histórico).' % linha['versao'], 'ok')
    return _voltar(loc)


def _versao(pid):
    linha = interior.planta_por_id(pid)
    if not linha:
        abort(404)
    return linha, _predio(linha['local_chave'])


@bp.post('/versao/<int:pid>/despublicar')
@seguranca.requer(PERMISSAO_PUBLICAR)
def despublicar(pid):
    linha, loc = _versao(pid)
    try:
        interior.despublicar(linha, quem())
        registrar('planta tirada do ar', '%s: versão %d' % (_rotulo(loc, linha['andar']), linha['versao']))
        flash('Versão %d tirada do ar. O andar volta a aparecer como "planta ainda não levantada" até outra versão ser publicada.'
              % linha['versao'], 'ok')
    except interior.ErroPlanta as erro:
        flash(str(erro), 'erro')
    return _voltar(loc)


@bp.post('/versao/<int:pid>/restaurar')
@seguranca.requer('editar')
def restaurar(pid):
    linha, loc = _versao(pid)
    try:
        nova = interior.restaurar(linha, loc, quem())
        registrar('planta restaurada como rascunho', '%s: versão %d a partir da %d' % (_rotulo(loc, linha['andar']), nova['versao'], linha['versao']))
        flash('Rascunho %d criado com o desenho da versão %d.' % (nova['versao'], linha['versao']), 'ok')
        return redirect(url_for('interior_equipe.editor', chave=loc.chave, andar=linha['andar']))
    except interior.ErroPlanta as erro:
        flash(str(erro), 'erro')
    return _voltar(loc)


@bp.get('/versao/<int:pid>')
@seguranca.so_equipe
def versao(pid):
    b = base()
    linha, loc = _versao(pid)
    georef = ig.Georef.de_dict(linha['dados']['georef'])
    salas = interior.salas_do_predio(b, loc.chave)
    svg = interior.desenhar(linha['dados'], georef, interior.contorno_plano(loc, georef), interior.rotulos_salas(linha['dados'], salas, publico=False),
                            linha['andar'], loc.nome, publico=False)
    contagem = {}
    for e in linha['dados']['elementos']:
        contagem[e['tipo']] = contagem.get(e['tipo'], 0) + 1
    return render_template('interior_equipe_versao.html', loc=loc, linha=linha, svg=svg, simbolos=interior.simbolos_svg(), contagem=contagem,
                           TIPOS=interior.TIPOS, SITUACOES=interior.SITUACOES, nome_andar=interior.nome_andar,
                           nome_curto=interior.nome_curto(loc), pode_publicar=seguranca.pode(PERMISSAO_PUBLICAR))


# =============================================================================================== exportar e importar
@bp.get('/<chave>/<int(signed=True):andar>/exportar.json')
@seguranca.so_equipe
def exportar(chave, andar):
    loc = _predio(chave)
    linha = interior.aberta(loc.chave, andar) or interior.publicadas(loc.chave).get(andar)
    if not linha:
        abort(404)
    corpo = {'predio': loc.chave, 'nome': loc.nome, 'andar': andar, 'versao': linha['versao'], 'situacao': linha['situacao'],
             'fonte': linha['fonte'], 'exportado_em': config.agora().isoformat(timespec='seconds'),
             'formato': 1, 'georef': linha['dados']['georef'], 'elementos': linha['dados']['elementos']}
    registrar('planta exportada', '%s: versão %d' % (_rotulo(loc, andar), linha['versao']), categoria='exportacao')
    resp = Response(json.dumps(corpo, ensure_ascii=False, indent=1), mimetype='application/json')
    resp.headers['Content-Disposition'] = 'attachment; filename="planta-%s-andar-%d-v%d.json"' % (loc.chave, andar, linha['versao'])
    return resp


@bp.post('/<chave>/<int(signed=True):andar>/importar')
@seguranca.requer('editar')
def importar(chave, andar):
    b = base()
    loc = _predio(chave)
    _andar_ok(andar)
    arq = request.files.get('arquivo')
    bruto = arq.read(LIMITE_IMPORTAR + 1) if arq else b''
    if not bruto or len(bruto) > LIMITE_IMPORTAR:
        flash('Escolha um arquivo JSON exportado pelo editor (até %d KB).' % (LIMITE_IMPORTAR // 1000), 'erro')
        return _voltar(loc)
    try:
        dados = json.loads(bruto.decode('utf-8-sig'))
        georef = _georef_do_andar(loc, andar)
        if isinstance(dados, dict) and dados.get('predio') not in (None, loc.chave):
            raise interior.ErroPlanta('Este arquivo é da planta de outro prédio (%s).' % interior._texto(str(dados.get('predio')), 40))
        limpo = interior.validar(dados, georef, set(interior.salas_do_predio(b, loc.chave)), interior.qrs_do_predio(b, loc.chave))
        linha = interior.salvar(loc, andar, limpo, nota='importada de arquivo', fonte=interior._texto(dados.get('fonte'), 300), quem=quem())
    except (ValueError, UnicodeDecodeError) as erro:
        flash(str(erro) if isinstance(erro, interior.ErroPlanta) else 'O arquivo não é um JSON válido.', 'erro')
        return _voltar(loc)
    registrar('planta importada', '%s: versão %d (rascunho), %d elementos' % (_rotulo(loc, andar), linha['versao'], len(limpo['elementos'])))
    flash('Arquivo importado como rascunho da versão %d.' % linha['versao'], 'ok')
    return redirect(url_for('interior_equipe.editor', chave=loc.chave, andar=andar))


# =============================================================================================== imagem de fundo (só equipe)
def pasta_fundos():
    p = Path(current_app.config['DATA_DIR']) / PASTA_FUNDOS
    p.mkdir(parents=True, exist_ok=True)
    return p


def tipo_da_imagem(cabeca):
    """Tipo pelo conteúdo (bytes mágicos), nunca pelo nome ou pelo Content-Type enviado."""
    if cabeca.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if cabeca[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if cabeca[:4] == b'RIFF' and cabeca[8:12] == b'WEBP':
        return 'image/webp'
    return None


def dimensoes(dados, tipo):
    """(largura, altura) em pixels lidos do cabeçalho do arquivo, ou (None, None)."""
    try:
        if tipo == 'image/png' and dados[12:16] == b'IHDR':
            return struct.unpack('>II', dados[16:24])
        if tipo == 'image/jpeg':
            i = 2
            while i + 9 < len(dados):
                if dados[i] != 0xFF:
                    i += 1
                    continue
                marca = dados[i + 1]
                if marca in (0xD8, 0x01) or 0xD0 <= marca <= 0xD7:
                    i += 2
                    continue
                tam = struct.unpack('>H', dados[i + 2:i + 4])[0]
                if marca in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    altura, largura = struct.unpack('>HH', dados[i + 5:i + 9])
                    return largura, altura
                i += 2 + tam
        if tipo == 'image/webp':
            pedaco = dados[12:16]
            if pedaco == b'VP8X':
                return (int.from_bytes(dados[24:27], 'little') + 1, int.from_bytes(dados[27:30], 'little') + 1)
            if pedaco == b'VP8L':
                b0, b1, b2, b3 = dados[21:25]
                return (1 + (((b1 & 0x3F) << 8) | b0), 1 + (((b3 & 0xF) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6)))
            if pedaco == b'VP8 ':
                return (struct.unpack('<H', dados[26:28])[0] & 0x3FFF, struct.unpack('<H', dados[28:30])[0] & 0x3FFF)
    except (struct.error, IndexError, ValueError):
        pass
    return None, None


@bp.post('/<chave>/<int(signed=True):andar>/fundo')
@seguranca.requer('editar')
def enviar_fundo(chave, andar):
    loc = _predio(chave)
    _andar_ok(andar)
    arq = request.files.get('arquivo')
    termo = interior._texto(request.form.get('termo'), 200)
    origem = interior._texto(request.form.get('origem'), 200)
    if request.form.get('confirmo') != '1' or len(termo) < 5:
        flash('Informe o termo de uso interno (processo SEI, ofício ou e-mail da PREFCAM) e confirme que a imagem é só para a equipe.', 'erro')
        return _voltar(loc)
    dados = arq.read(LIMITE_FUNDO + 1) if arq else b''
    if not dados:
        flash('Escolha uma imagem PNG, JPEG ou WebP.', 'erro')
        return _voltar(loc)
    if len(dados) > LIMITE_FUNDO:
        flash('A imagem passa de %s MB. Use JPEG ou WebP, ou diminua a resolução.' % ('%.1f' % (LIMITE_FUNDO / 1_000_000)).replace('.', ','), 'erro')
        return _voltar(loc)
    tipo = tipo_da_imagem(dados[:16])
    if tipo is None:
        flash('O arquivo não é uma imagem PNG, JPEG ou WebP (o tipo é conferido pelo conteúdo, não pelo nome).', 'erro')
        return _voltar(loc)
    largura, altura = dimensoes(dados[:65536], tipo)
    nome = '%s.%s' % (secrets.token_hex(16), TIPOS_IMAGEM[tipo])
    (pasta_fundos() / nome).write_bytes(dados)
    agora = config.agora().isoformat(timespec='seconds')
    for antigo in db.todos('SELECT * FROM planta_fundo WHERE local_chave = ? AND andar = ? AND removido_em IS NULL', (loc.chave, andar)):
        _apagar_arquivo(antigo['arquivo'])
        db.executar('UPDATE planta_fundo SET removido_em = ?, removido_por = ? WHERE id = ?', (agora, quem(), antigo['id']))
    db.executar('INSERT INTO planta_fundo (local_chave, andar, arquivo, tipo, bytes, largura_px, altura_px, termo, origem, ajuste, enviado_em, enviado_por) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (loc.chave, andar, nome, tipo, len(dados), largura, altura, termo, origem,
                 json.dumps({'opacidade': 0.5, 'visivel': True}), agora, quem()))
    limpar_orfaos()
    registrar('fundo de planta enviado', '%s: %s, %d bytes, termo: %s' % (_rotulo(loc, andar), tipo, len(dados), termo))
    flash('Imagem de fundo guardada (só a equipe vê). Ajuste a posição no editor.', 'ok')
    return redirect(url_for('interior_equipe.editor', chave=loc.chave, andar=andar))


def _apagar_arquivo(nome):
    """Apaga o arquivo do fundo. Se o sistema não deixar agora (no Windows, um download em andamento segura o
    arquivo), a linha já fica como removida (o arquivo não é mais servido) e a limpeza de órfãos tenta de novo."""
    caminho = (pasta_fundos() / nome).resolve()
    if caminho.parent == pasta_fundos().resolve() and caminho.is_file():
        try:
            caminho.unlink()
        except OSError as erro:
            current_app.logger.warning('fundo de planta não apagado agora (%s): %s', nome, erro.__class__.__name__)


def limpar_orfaos():
    """Apaga da pasta os arquivos de fundo que nenhuma linha ativa usa (removidos que não puderam ser apagados)."""
    pasta = pasta_fundos()
    ativos = {r['arquivo'] for r in db.todos('SELECT arquivo FROM planta_fundo WHERE removido_em IS NULL')}
    apagados = 0
    for arq in pasta.iterdir():
        if arq.is_file() and arq.name not in ativos:
            try:
                arq.unlink()
                apagados += 1
            except OSError:
                continue
    return apagados


@bp.get('/fundo/<int:fid>')
@seguranca.requer('editar')
def fundo(fid):
    r = db.um('SELECT * FROM planta_fundo WHERE id = ? AND removido_em IS NULL', (fid,))
    if not r:
        abort(404)
    caminho = (pasta_fundos() / r['arquivo']).resolve()
    if caminho.parent != pasta_fundos().resolve() or not caminho.is_file():
        abort(404)
    resp = send_file(caminho, mimetype=r['tipo'], as_attachment=False, download_name='fundo-%d.%s' % (fid, TIPOS_IMAGEM[r['tipo']]),
                     max_age=0)
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Content-Security-Policy'] = "default-src 'none'; sandbox"
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    return resp


@bp.post('/fundo/<int:fid>/remover')
@seguranca.requer('editar')
def remover_fundo(fid):
    r = db.um('SELECT * FROM planta_fundo WHERE id = ? AND removido_em IS NULL', (fid,))
    if not r:
        abort(404)
    loc = _predio(r['local_chave'])
    db.executar('UPDATE planta_fundo SET removido_em = ?, removido_por = ? WHERE id = ?', (config.agora().isoformat(timespec='seconds'), quem(), fid))
    _apagar_arquivo(r['arquivo'])
    limpar_orfaos()
    registrar('fundo de planta removido', '%s: arquivo apagado' % _rotulo(loc, r['andar']))
    flash('Imagem de fundo removida e apagada do servidor.', 'ok')
    return _voltar(loc)


# =============================================================================================== âncoras
@bp.get('/ancoras')
@seguranca.so_equipe
def ancoras():
    """QR codes colocados nas plantas (publicadas e rascunhos), com o prédio e o andar."""
    b = base()
    linhas = []
    for r in db.todos("SELECT * FROM planta WHERE situacao IN ('publicada', 'rascunho', 'em_revisao') ORDER BY local_chave, andar, versao"):
        p = interior._linha(r)
        loc = b.local(p['local_chave'])
        for e in p['dados']['elementos']:
            if e['tipo'] == 'qr':
                linhas.append({'codigo': e.get('codigo') or '', 'loc': loc, 'andar': p['andar'], 'situacao': p['situacao'], 'versao': p['versao'],
                               'chave': p['local_chave']})
    qrs = {r['codigo']: dict(r) for r in db.todos('SELECT * FROM qr_code')}
    linhas.sort(key=lambda x: (x['codigo'] == '', x['codigo']))
    return render_template('interior_equipe_ancoras.html', linhas=linhas, qrs=qrs, SITUACOES=interior.SITUACOES, STATUS_QR=cadastro.STATUS_QR,
                           nome_andar=interior.nome_andar, nome_curto=interior.nome_curto)
