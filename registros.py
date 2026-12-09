"""Registros da equipe que alimentam indicadores e travas do planejamento:
aprovações (dicionário, QR codes, exclusões, RIPD, instalação do contador), reuniões de gestão (K9), mapathons (K12),
auditorias de acessibilidade do projeto 3.2 (K8), incidentes (K11), lista de exclusões, rotas conferidas em campo
e a tela de indicadores K1 a K12 com o histórico mensal.
"""
import csv
import io
from datetime import date

from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, url_for

import auditoria
import cadastro
import config
import db
import indicadores
import ocupacao
import seguranca

bp = Blueprint('registros', __name__, url_prefix='/equipe')


def base():
    return current_app.extensions['repositorio'].atual()


def _quem():
    return auditoria.quem()[1][:120]


def _data(valor, campo='data'):
    try:
        d = date.fromisoformat((valor or '').strip())
    except ValueError:
        raise ValueError('Informe a %s.' % campo)
    if d > config.hoje():
        raise ValueError('A %s não pode ser no futuro.' % campo)
    return d.isoformat()


def _texto(valor, maximo=300):
    return ' '.join((valor or '').split())[:maximo]


def _int(valor, campo, minimo=0, maximo=100000):
    try:
        n = int((valor or '').strip())
    except ValueError:
        raise ValueError('%s: use só números.' % campo)
    if not minimo <= n <= maximo:
        raise ValueError('%s fora do esperado.' % campo)
    return n


# ------------------------------------------------------------------ tela única dos registros
@bp.get('/registros')
@seguranca.so_equipe
def lista():
    aprov = {t: ocupacao.aprovacoes_validas(t) for t in ocupacao.TIPOS_APROVACAO}
    return render_template('registros/lista.html', aprovacoes=aprov, TIPOS_APROVACAO=ocupacao.TIPOS_APROVACAO,
                           reunioes=db.todos('SELECT * FROM reuniao_gestao ORDER BY data DESC, id DESC'),
                           mapathons=db.todos('SELECT * FROM mapathon ORDER BY data DESC, id DESC'),
                           auditorias=db.todos('SELECT * FROM auditoria_acessibilidade ORDER BY data DESC, id DESC'),
                           incidentes=db.todos('SELECT * FROM incidente ORDER BY data DESC, id DESC'),
                           rotas=db.todos('SELECT * FROM rota_conferida ORDER BY data DESC, id DESC'),
                           tipo_aprovacao=request.args.get('tipo', ''), hoje=config.hoje().isoformat())


@bp.post('/registros/aprovacao')
@seguranca.so_equipe
def aprovacao():
    f = request.form
    tipo = f.get('tipo', '')
    if tipo in ocupacao.APROVACOES_PILOTO and not seguranca.pode('piloto'):
        abort(403, description='papel')
    try:
        ocupacao.registrar_aprovacao(tipo, f.get('data'), f.get('quem_aprovou'), f.get('referencia'), f.get('observacao'), _quem())
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('registros.lista', tipo=tipo) + '#aprovacoes')
    auditoria.registrar('aprovação registrada', '%s: %s (%s)' % (tipo, _texto(f.get('quem_aprovou'), 80), _texto(f.get('referencia'), 80)),
                        categoria='registro')
    flash('Aprovação registrada.', 'ok')
    destino = request.form.get('voltar', '')
    return redirect(seguranca.destino_seguro(destino, url_for('registros.lista') + '#aprovacoes'))


@bp.post('/registros/aprovacao/<int:aid>/revogar')
@seguranca.so_equipe
def aprovacao_revogar(aid):
    a = db.um('SELECT * FROM aprovacao WHERE id = ?', (aid,))
    if not a:
        abort(404)
    if a['tipo'] in ocupacao.APROVACOES_PILOTO and not seguranca.pode('piloto'):
        abort(403, description='papel')
    db.executar('UPDATE aprovacao SET revogada_em = ? WHERE id = ?', (db.agora_iso(), aid))
    if a['tipo'] in ocupacao.APROVACOES_PILOTO and ocupacao.piloto_ativo():
        ocupacao.suspender_piloto('aprovação %s revogada' % a['tipo'])
    auditoria.registrar('aprovação revogada', '%s #%d' % (a['tipo'], aid), categoria='registro')
    flash('Aprovação marcada como revogada.', 'ok')
    return redirect(url_for('registros.lista') + '#aprovacoes')


@bp.post('/registros/reuniao')
@seguranca.so_equipe
def reuniao():
    f = request.form
    try:
        dados = (_data(f.get('data')), _texto(f.get('setores'), 160), 1 if f.get('usou_painel') == '1' else 0,
                 _texto(f.get('ata_referencia'), 200), (f.get('decisoes') or '').strip()[:1000])
        if not dados[1]:
            raise ValueError('Diga quais setores participaram (ex.: PREFCAM e PROGRAD).')
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('registros.lista') + '#reunioes')
    db.executar('INSERT INTO reuniao_gestao (data, setores, usou_painel, ata_referencia, decisoes, registrado_em, registrado_por) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)', dados + (db.agora_iso(), _quem()))
    auditoria.registrar('reunião de gestão registrada', '%s %s' % (dados[0], dados[1]), categoria='registro')
    flash('Reunião registrada (K9).', 'ok')
    return redirect(url_for('registros.lista') + '#reunioes')


@bp.post('/registros/mapathon')
@seguranca.so_equipe
def mapathon():
    f = request.form
    try:
        nome = _texto(f.get('nome'), 120)
        if not nome:
            raise ValueError('Dê um nome ao mapathon (ex.: Mapathon 1 #MapaUFAC).')
        edicoes = f.get('edicoes', '').strip()
        dados = (_data(f.get('data')), nome, _int(f.get('participantes'), 'Participantes', 0, 5000),
                 _int(edicoes, 'Edições', 0, 10 ** 7) if edicoes else None, _texto(f.get('relatorio_referencia'), 200))
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('registros.lista') + '#mapathons')
    db.executar('INSERT INTO mapathon (data, nome, participantes, edicoes, relatorio_referencia, registrado_em, registrado_por) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)', dados + (db.agora_iso(), _quem()))
    auditoria.registrar('mapathon registrado', '%s: %d participantes' % (nome, dados[2]), categoria='registro')
    flash('Mapathon registrado (K12).', 'ok')
    return redirect(url_for('registros.lista') + '#mapathons')


@bp.post('/registros/acessibilidade')
@seguranca.so_equipe
def auditoria_acess():
    f = request.form
    try:
        total = _int(f.get('itens_criticos'), 'Itens críticos', 1, 1000)
        ok = _int(f.get('itens_criticos_atendidos'), 'Itens atendidos', 0, 1000)
        if ok > total:
            raise ValueError('Itens atendidos não pode passar do total de itens críticos.')
        dados = (_data(f.get('data')), _texto(f.get('versao'), 40), total, ok, _texto(f.get('relatorio_referencia'), 200),
                 (f.get('observacao') or '').strip()[:600])
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('registros.lista') + '#acessibilidade')
    db.executar('INSERT INTO auditoria_acessibilidade (data, versao, itens_criticos, itens_criticos_atendidos, relatorio_referencia, observacao, '
                'registrado_em, registrado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?)', dados + (db.agora_iso(), _quem()))
    auditoria.registrar('auditoria de acessibilidade registrada', '%s: %d de %d' % (dados[0], ok, total), categoria='registro')
    flash('Resultado da auditoria registrado (K8).', 'ok')
    return redirect(url_for('registros.lista') + '#acessibilidade')


@bp.post('/registros/incidente')
@seguranca.so_equipe
def incidente():
    f = request.form
    try:
        descricao = (f.get('descricao') or '').strip()[:1000]
        if len(descricao) < 10:
            raise ValueError('Descreva o incidente (o que aconteceu).')
        dados = (_data(f.get('data')), descricao, _texto(f.get('dados_afetados'), 300), _texto(f.get('exposto_para'), 300))
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('registros.lista') + '#incidentes')
    suspender = f.get('suspender') == '1'
    db.executar('INSERT INTO incidente (data, descricao, dados_afetados, exposto_para, suspendeu_piloto, situacao, registrado_em, registrado_por) '
                "VALUES (?, ?, ?, ?, ?, 'aberto', ?, ?)", dados + (1 if suspender else 0, db.agora_iso(), _quem()))
    if suspender:
        ocupacao.suspender_piloto('incidente: ' + descricao[:200])
    auditoria.registrar('incidente registrado', descricao[:200], categoria='registro')
    flash('Incidente registrado (K11). Siga os passos do plano de resposta na lista.', 'ok')
    return redirect(url_for('registros.lista') + '#incidentes')


@bp.post('/registros/incidente/<int:iid>')
@seguranca.so_equipe
def incidente_passo(iid):
    r = db.um('SELECT * FROM incidente WHERE id = ?', (iid,))
    if not r:
        abort(404)
    passo = request.form.get('passo')
    campos = {'avisados': 'coordenacao_nti_avisados_em', 'encarregado': 'encarregado_comunicado_em', 'corrigido': 'causa_corrigida_em'}
    if passo in campos:
        db.executar('UPDATE incidente SET %s = ? WHERE id = ?' % campos[passo], (config.hoje().isoformat(), iid))
    elif passo == 'encerrar':
        if not r['causa_corrigida_em']:
            flash('Registre a correção da causa antes de encerrar.', 'erro')
            return redirect(url_for('registros.lista') + '#incidentes')
        db.executar("UPDATE incidente SET situacao = 'encerrado' WHERE id = ?", (iid,))
    else:
        abort(400)
    auditoria.registrar('incidente: %s' % passo, '#%d' % iid, categoria='registro')
    return redirect(url_for('registros.lista') + '#incidentes')


@bp.post('/registros/rota')
@seguranca.so_equipe
def rota_conferida():
    f = request.form
    de, para = _texto(f.get('de'), 120), _texto(f.get('para'), 120)
    try:
        if not de or not para:
            raise ValueError('Escolha a partida e a chegada da rota conferida.')
        dados = (de, para, 1 if f.get('sem_escadas') == '1' else 0, _data(f.get('data')), _texto(f.get('quem_conferiu'), 160) or 'equipe do Mapa',
                 'com_obstaculos' if f.get('resultado') == 'com_obstaculos' else 'ok', (f.get('observacao') or '').strip()[:600])
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('publico.rota', de=de, para=para, sem_escadas=f.get('sem_escadas', '')))
    db.executar('INSERT INTO rota_conferida (de, para, sem_escadas, data, quem_conferiu, resultado, observacao, registrado_em, registrado_por) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', dados + (db.agora_iso(), _quem()))
    auditoria.registrar('rota conferida em campo', '%s -> %s (%s)' % (de, para, dados[5]), categoria='registro')
    flash('Conferência da rota registrada.', 'ok')
    return redirect(url_for('publico.rota', de=de, para=para, sem_escadas='1' if dados[2] else ''))


# ------------------------------------------------------------------ lista de exclusões
@bp.get('/exclusoes')
@seguranca.so_equipe
def exclusoes():
    b = base()
    restritas = [s for s in cadastro.salas(b, incluir_ocultas=True) if s['visibilidade'] == 'restrita']
    ocultos = [dict(r, local=b.local(r['local_chave'])) for r in db.todos('SELECT * FROM local_oculto ORDER BY criado_em DESC')]
    validacao = ocupacao.ultima_aprovacao('exclusoes')
    mudou = cadastro.ultima_mudanca_exclusoes()
    desatualizada = bool(validacao and mudou and mudou > validacao['registrado_em'])
    locais = [l for l in b.locais_ordenados() if l.chave not in {o['local_chave'] for o in ocultos}]
    return render_template('registros/exclusoes.html', restritas=restritas, ocultos=ocultos, validacao=validacao, mudou=mudou,
                           desatualizada=desatualizada, locais=locais, hoje=config.hoje().isoformat())


@bp.post('/exclusoes')
@seguranca.so_equipe
def exclusao_mudar():
    b = base()
    acao = request.form.get('acao')
    chave = request.form.get('local_chave', '')
    l = b.local(chave)
    if l is None:
        flash('Escolha um lugar do mapa.', 'erro')
        return redirect(url_for('registros.exclusoes'))
    agora_fino = config.agora().isoformat()          # com microssegundos: comparar com a data da validação
    if acao == 'ocultar':
        motivo = _texto(request.form.get('motivo'), 200)
        if len(motivo) < 3:
            flash('Diga o motivo (ex.: sala técnica de rede, depósito, rota de segurança).', 'erro')
            return redirect(url_for('registros.exclusoes'))
        db.executar('INSERT INTO local_oculto (local_chave, motivo, criado_em, criado_por) VALUES (?, ?, ?, ?) '
                    'ON CONFLICT (local_chave) DO UPDATE SET motivo = excluded.motivo', (l.chave, motivo, agora_fino, _quem()))
        db.gravar_config('exclusoes_mudou_em', agora_fino)
        auditoria.registrar('lugar tirado do mapa público', '%s: %s' % (l.nome, motivo), categoria='cadastro')
        flash('%s saiu do mapa, da busca e dos arquivos abertos.' % l.nome, 'ok')
    elif acao == 'mostrar':
        db.executar('DELETE FROM local_oculto WHERE local_chave = ?', (l.chave,))
        db.gravar_config('exclusoes_mudou_em', agora_fino)
        auditoria.registrar('lugar de volta ao mapa público', l.nome, categoria='cadastro')
        flash('%s voltou ao mapa público.' % l.nome, 'ok')
    else:
        abort(400)
    return redirect(url_for('registros.exclusoes'))


# ------------------------------------------------------------------ indicadores K1 a K12
@bp.get('/indicadores')
@seguranca.so_equipe
def indicadores_tela():
    b = base()
    valores = indicadores.calcular(b)
    return render_template('registros/indicadores.html', valores=valores, historico=indicadores.historico(12),
                           ordem=list(indicadores.FICHA))


@bp.get('/indicadores.csv')
@seguranca.so_equipe
def indicadores_csv():
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['mes', 'indicador', 'nome', 'valor', 'numerador', 'denominador', 'meta', 'calculado_em'])
    for mes, por in indicadores.historico(120):
        for k, r in sorted(por.items(), key=lambda kv: int(kv[0][1:])):
            ficha = indicadores.FICHA.get(k, ('', '', '', ''))
            w.writerow([mes, k, ficha[0], '' if r['valor'] is None else r['valor'], '' if r['numerador'] is None else r['numerador'],
                        '' if r['denominador'] is None else r['denominador'], ficha[2], r['calculado_em']])
    auditoria.registrar('indicadores exportados', '', categoria='exportacao')
    resp = Response('\ufeff' + buf.getvalue(), mimetype='text/csv; charset=utf-8')
    resp.headers['Content-Disposition'] = 'attachment; filename="indicadores-mapa-campus-%s.csv"' % config.hoje().isoformat()
    return resp
