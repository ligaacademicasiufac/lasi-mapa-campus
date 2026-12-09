"""Entrar, sair e definir ou redefinir a senha (contas individuais da equipe)."""
from datetime import timedelta

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for

import auditoria
import config
import contas
import emails
import seguranca

bp = Blueprint('acesso', __name__)


def base_url():
    import db
    return (db.ler_config('base_url') or current_app.config.get('BASE_URL') or request.host_url).rstrip('/')


def email_ligado():
    return current_app.config.get('EMAIL_MODO') in ('arquivo', 'smtp')


@bp.route('/entrar', methods=['GET', 'POST'])
def entrar():
    proximo = seguranca.destino_seguro(request.values.get('proximo', ''), url_for('equipe.painel'))
    if g.get('usuario'):
        return redirect(proximo)
    erro = ''
    email = ''
    if request.method == 'POST':
        seguranca.limitar(seguranca.LIMITE_LOGIN)
        email = (request.form.get('email') or '').strip()[:120]
        u, erro = contas.autenticar(email, request.form.get('senha', ''), request.remote_addr)
        if u:
            session.clear()                       # sessão nova a cada login
            session.permanent = True
            session['uid'] = u['id']
            session['ver'] = u['sessao_versao']
            session['login_em'] = config.agora().isoformat(timespec='seconds')
            seguranca.token_csrf()
            g.usuario = u
            auditoria.registrar('login', u['email'], categoria='conta')
            return redirect(proximo)
    sem_contas = not contas.existe_conta()
    return render_template('acesso/entrar.html', erro=erro, proximo=proximo, email=email, sem_contas=sem_contas,
                           email_ligado=email_ligado()), (401 if erro else 200)


@bp.get('/equipe/entrar')
def entrar_antigo():
    return redirect(url_for('acesso.entrar', **request.args), code=301)


@bp.post('/sair')
def sair():
    u = g.get('usuario')
    if u:
        auditoria.registrar('logout', u['email'], categoria='conta')
    session.clear()
    flash('Você saiu da área da equipe.', 'ok')
    return redirect(url_for('publico.mapa'))


@bp.route('/redefinir-senha', methods=['GET', 'POST'])
def pedir_link():
    enviado = False
    if request.method == 'POST':
        seguranca.limitar(seguranca.LIMITE_SENHA)
        email = (request.form.get('email') or '').strip().lower()[:120]
        u = contas.por_email(email)
        if u and u['ativo'] and email_ligado():
            token = contas.novo_link(u['id'], 'redefinir', horas=2)
            emails.enfileirar(u['email'], 'Mapa do Campus: redefinir a senha',
                              'Olá, %s.\n\nAlguém pediu para redefinir a senha da sua conta na área da equipe do Mapa do Campus.\n'
                              'Para escolher uma senha nova, abra o link abaixo em até 2 horas (ele vale uma vez só):\n\n%s\n\n'
                              'Se não foi você, ignore esta mensagem: a senha atual continua valendo.'
                              % (u['nome'], contas.url_link(base_url(), token)), referencia='senha:%d' % u['id'])
            auditoria.registrar('link de senha pedido', email, categoria='conta')
        enviado = True                             # mesma resposta exista ou não a conta
    return render_template('acesso/pedir_link.html', enviado=enviado, email_ligado=email_ligado())


@bp.route('/redefinir-senha/<token>', methods=['GET', 'POST'])
def usar_link(token):
    r = contas.link_valido(token)
    if not r:
        return render_template('acesso/definir_senha.html', invalido=True, erro='', r=None), 410
    erro = ''
    if request.method == 'POST':
        seguranca.limitar(seguranca.LIMITE_SENHA)
        try:
            contas.validar_senha(request.form.get('senha', ''), request.form.get('senha2', ''))
            contas.usar_link(token, request.form.get('senha', ''))
        except contas.ErroConta as e:
            erro = str(e)
        else:
            auditoria.registrar('senha definida' if r['motivo'] == 'convite' else 'senha redefinida', r['email'],
                                categoria='conta', usuario=(r['usuario_id'], r['email']))
            session.clear()
            flash('Senha salva. Entre com o seu e-mail e a senha nova.', 'ok')
            return redirect(url_for('acesso.entrar'))
    return render_template('acesso/definir_senha.html', invalido=False, erro=erro, r=r, minimo=contas.SENHA_MINIMA)
