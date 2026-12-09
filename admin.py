"""Administração: contas da equipe, auditoria, operação (rotinas, backup, pré-voo) e caixa de saída de e-mails."""
import csv
import io
import sqlite3

from flask import Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request, url_for

import auditoria
import config
import contas
import db
import emails
import operacao
import rotinas
import seguranca
from acesso import base_url, email_ligado

bp = Blueprint('admin', __name__, url_prefix='/equipe')
so_admin = seguranca.requer('admin')


# ------------------------------------------------------------------ contas
@bp.get('/usuarios')
@so_admin
def usuarios():
    return render_template('admin/usuarios.html', lista=contas.listar(), link=None, email_ligado=email_ligado())


def _link_para(u, motivo):
    token = contas.novo_link(u['id'], motivo, horas=contas.LINK_HORAS)
    url = contas.url_link(base_url(), token)
    if email_ligado():
        if motivo == 'convite':
            texto = ('Olá, %s.\n\nUma conta foi criada para você na área da equipe do Mapa do Campus (papel: %s).\n'
                     'Para escolher sua senha, abra o link abaixo em até %d horas (vale uma vez só):\n\n%s\n'
                     % (u['nome'], contas.PAPEIS.get(u['papel'], u['papel']), contas.LINK_HORAS, url))
            assunto = 'Mapa do Campus: sua conta na área da equipe'
        else:
            texto = ('Olá, %s.\n\nA administração do projeto gerou um link para você definir uma senha nova.\n'
                     'Abra em até %d horas (vale uma vez só):\n\n%s\n' % (u['nome'], contas.LINK_HORAS, url))
            assunto = 'Mapa do Campus: definir senha'
        emails.enfileirar(u['email'], assunto, texto, referencia='senha:%d' % u['id'])
    return url


@bp.post('/usuarios')
@so_admin
def usuario_criar():
    try:
        uid = contas.criar(request.form.get('nome'), request.form.get('email'), request.form.get('papel'))
    except contas.ErroConta as e:
        flash(str(e), 'erro')
        return redirect(url_for('admin.usuarios'))
    u = contas.por_id(uid)
    url = _link_para(u, 'convite')
    auditoria.registrar('conta criada', '%s (%s)' % (u['email'], u['papel']), categoria='conta')
    flash('Conta criada para %s.%s' % (u['email'], ' O link para definir a senha foi para a caixa de saída de e-mails.' if email_ligado() else ''), 'ok')
    return render_template('admin/usuarios.html', lista=contas.listar(), link={'email': u['email'], 'url': url}, email_ligado=email_ligado())


@bp.post('/usuarios/<int:uid>')
@so_admin
def usuario_mudar(uid):
    u = contas.por_id(uid)
    if not u:
        abort(404)
    acao = request.form.get('acao', '')
    try:
        if acao == 'papel':
            contas.mudar_papel(uid, request.form.get('papel', ''))
            auditoria.registrar('papel alterado', '%s: %s -> %s' % (u['email'], u['papel'], request.form.get('papel')), categoria='conta')
            flash('Papel de %s alterado.' % u['email'], 'ok')
        elif acao in ('desativar', 'ativar'):
            if acao == 'desativar' and g.usuario and g.usuario['id'] == uid:
                raise contas.ErroConta('Você não pode desativar a própria conta.')
            contas.mudar_ativo(uid, acao == 'ativar')
            auditoria.registrar('conta %s' % ('desativada' if acao == 'desativar' else 'reativada'), u['email'], categoria='conta')
            flash('Conta de %s %s.' % (u['email'], 'desativada' if acao == 'desativar' else 'reativada'), 'ok')
        elif acao == 'link':
            url = _link_para(u, 'redefinir' if u['senha_hash'] else 'convite')
            auditoria.registrar('link de senha gerado', u['email'], categoria='conta')
            return render_template('admin/usuarios.html', lista=contas.listar(), link={'email': u['email'], 'url': url},
                                   email_ligado=email_ligado())
        else:
            abort(400)
    except contas.ErroConta as e:
        flash(str(e), 'erro')
    return redirect(url_for('admin.usuarios'))


# ------------------------------------------------------------------ auditoria
def _filtros():
    a = request.args
    return {'categoria': a.get('categoria', '') if a.get('categoria', '') in auditoria.CATEGORIAS else '',
            'usuario': a.get('usuario', '')[:200], 'texto': a.get('texto', '')[:100],
            'de': a.get('de', '')[:10], 'ate': a.get('ate', '')[:10]}


@bp.get('/auditoria')
@so_admin
def auditoria_lista():
    f = _filtros()
    linhas = auditoria.consultar(limite=300, **f)
    return render_template('admin/auditoria.html', linhas=linhas, f=f, categorias=auditoria.CATEGORIAS,
                           usuarios=auditoria.usuarios_no_registro())


@bp.get('/auditoria.csv')
@so_admin
def auditoria_csv():
    f = _filtros()
    linhas = auditoria.consultar(limite=20000, **f)
    auditoria.registrar('auditoria exportada', '%d linhas' % len(linhas), categoria='exportacao')
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['quando', 'usuario', 'categoria', 'acao', 'detalhe', 'ip_truncado'])
    for r in linhas:
        w.writerow([r['quando'], r['usuario'], r['categoria'], r['acao'], r['detalhe'], r['ip']])
    resp = Response('\ufeff' + buf.getvalue(), mimetype='text/csv; charset=utf-8')
    resp.headers['Content-Disposition'] = 'attachment; filename="auditoria-%s.csv"' % config.hoje().isoformat()
    return resp


# ------------------------------------------------------------------ operação
@bp.get('/operacao')
@so_admin
def operacao_painel():
    cfg = current_app.config
    con = sqlite3.connect(cfg['DB_PATH'], timeout=15)
    con.row_factory = sqlite3.Row
    try:
        ultimas = operacao.ultimas_execucoes(con)
        historico = con.execute('SELECT * FROM tarefas_execucoes ORDER BY id DESC LIMIT 20').fetchall()
    finally:
        con.close()
    return render_template('admin/operacao.html', ultimas=ultimas, historico=historico, intervalos=rotinas.INTERVALOS_MIN,
                           backup=operacao.ultimo_backup(cfg), emails=emails.contagem(), idades=operacao.idade_dados(cfg['DATA_DIR']),
                           tamanho_db=operacao.tamanho_banco(cfg), itens=operacao.verificar(cfg), versao=config.VERSAO)


@bp.post('/operacao/<rotina>')
@so_admin
def operacao_rodar(rotina):
    if rotina not in ('backup', 'emails', 'verificar', 'lembretes', 'indicadores', 'piloto', 'limpeza'):
        abort(404)
    auditoria.registrar('rotina rodada pela tela', rotina, categoria='operacao')
    try:
        resumo = rotinas.rodar(rotina)
    except Exception as erro:  # noqa: BLE001 - mostra na tela e fica no histórico
        flash('A rotina %s terminou com erro: %s' % (rotina, erro), 'erro')
    else:
        flash('Rotina %s: %s' % (rotina, resumo), 'ok')
    return redirect(url_for('admin.operacao_painel'))


# ------------------------------------------------------------------ e-mails
@bp.get('/emails')
@so_admin
def emails_lista():
    sit = request.args.get('situacao', '')
    if sit in emails.SITUACOES:
        linhas = db.todos('SELECT * FROM emails WHERE situacao = ? ORDER BY id DESC LIMIT 200', (sit,))
    else:
        sit = ''
        linhas = db.todos('SELECT * FROM emails ORDER BY id DESC LIMIT 200')
    return render_template('admin/emails.html', linhas=linhas, sit=sit, contagem=emails.contagem(), situacoes=emails.SITUACOES,
                           modo=current_app.config.get('EMAIL_MODO'))


@bp.get('/emails/<int:id_email>')
@so_admin
def email_ver(id_email):
    m = db.um('SELECT * FROM emails WHERE id = ?', (id_email,))
    if not m:
        abort(404)
    return render_template('admin/email.html', m=m, situacoes=emails.SITUACOES)


@bp.post('/emails/<int:id_email>')
@so_admin
def email_acao(id_email):
    m = db.um('SELECT * FROM emails WHERE id = ?', (id_email,))
    if not m:
        abort(404)
    acao = request.form.get('acao')
    if acao == 'reenviar':
        emails.reenviar(id_email)
        auditoria.registrar('e-mail reenviado', '#%d %s' % (id_email, m['assunto']), categoria='operacao')
        flash('E-mail #%d voltou para a fila.' % id_email, 'ok')
    elif acao == 'cancelar':
        emails.cancelar(id_email)
        auditoria.registrar('e-mail cancelado', '#%d %s' % (id_email, m['assunto']), categoria='operacao')
        flash('E-mail #%d cancelado.' % id_email, 'ok')
    else:
        abort(400)
    return redirect(url_for('admin.emails_lista'))
