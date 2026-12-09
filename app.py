"""Mapa do Campus (MVP 3.7 da LASI/UFAC): app Flask.

Desenvolvimento: python app.py (abre em http://127.0.0.1:5037). Produção: python servir.py (waitress).
Configuração em .env.example; operação em PRODUCAO.md.
"""
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Flask, g, render_template, request
from markupsafe import Markup
from werkzeug.middleware.proxy_fix import ProxyFix

import base as base_mod
import cadastro
import config
import contas
import db
import demonstracao
import logs
import ocupacao
import seguranca
import uso
from icones import icone
from tarefa import Coleta

NOME_MVP = 'Mapa do Campus'
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']


def data_br(valor, com_hora=False):
    """'2026-11-28' ou '2026-11-28T13:45:00-05:00' -> '28/11/2026' (ou '28/11/2026 13h45')."""
    if not valor:
        return ''
    if isinstance(valor, (datetime, date)):
        valor = valor.isoformat()
    texto = str(valor)
    try:
        if len(texto) >= 16 and 'T' in texto:
            d = datetime.fromisoformat(texto.replace('Z', '+00:00'))
            if d.tzinfo is not None:
                d = d.astimezone(config.FUSO_ACRE)
            return d.strftime('%d/%m/%Y %Hh%M') if com_hora else d.strftime('%d/%m/%Y')
        return date.fromisoformat(texto[:10]).strftime('%d/%m/%Y')
    except ValueError:
        return texto


def data_extenso(valor):
    try:
        d = date.fromisoformat(str(valor)[:10])
    except ValueError:
        return str(valor)
    return '%d de %s de %d' % (d.day, MESES[d.month - 1], d.year)


def pct(valor):
    return '-' if valor is None else '%d%%' % round(valor * 100)


def metros(valor):
    valor = round(valor or 0)
    return '%d m' % valor if valor < 1000 else ('%.1f km' % (valor / 1000)).replace('.', ',')


def tamanho(n):
    n = n or 0
    for unidade in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unidade == 'GB':
            return ('%d %s' % (n, unidade)) if unidade == 'B' else ('%.1f %s' % (n, unidade)).replace('.', ',')
        n /= 1024
    return str(n)


def create_app(sobrescrever=None):
    sobrescrever = dict(sobrescrever or {})
    # quem passa DATA_DIR sem os outros caminhos (testes) ganha backups, logs e e-mails dentro dele
    if 'DATA_DIR' in sobrescrever:
        for chave, padrao in (('BACKUP_DIR', 'backups'), ('LOG_DIR', 'logs'), ('EMAIL_DIR', 'outbox')):
            sobrescrever.setdefault(chave, str(Path(sobrescrever['DATA_DIR']) / padrao))
    cfg = config.completa(sobrescrever)
    demo = cfg.get('AMBIENTE') == 'demonstracao'
    if demo:
        # antes de abrir o banco: a demonstração nunca usa o banco nem a pasta data/ que vêm no pacote
        demonstracao.conferir(cfg)
    pasta_dados = Path(cfg['DATA_DIR'])
    pasta_dados.mkdir(parents=True, exist_ok=True)

    app = Flask(__name__)
    app.config.update(cfg)
    if cfg.get('TRUST_PROXY'):
        # atrás de um proxy reverso: IP, esquema e host vêm dos cabeçalhos X-Forwarded-* (um proxy só)
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.update(
        SECRET_KEY=config.chave_secreta(pasta_dados, cfg.get('SECRET_KEY', '')),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=cfg.get('COOKIE_SECURE', False),
        SESSION_COOKIE_NAME=demonstracao.COOKIE if demo else 'mapa_lasi',   # a sessão da demonstração nunca vale no app real
        PERMANENT_SESSION_LIFETIME=timedelta(hours=contas.SESSAO_HORAS),
        MAX_CONTENT_LENGTH=3 * 1024 * 1024,     # página do mapa oficial e arquivos CSV
        JSON_AS_ASCII=False,
    )
    app.json.ensure_ascii = False
    app.teardown_appcontext(db.fechar)
    logs.configurar(app)
    db.iniciar(app.config['DB_PATH'])

    repo = base_mod.Repositorio(pasta_dados)
    app.extensions['repositorio'] = repo

    def ao_terminar_coleta():
        """Depois da coleta pelo botão: recarrega os extratos e guarda a distribuição nova do NURCA, se houver."""
        nova = repo.recarregar()
        with app.app_context():
            ocupacao.sincronizar_nurca(nova)

    app.extensions['coleta'] = Coleta(pasta_dados, ao_terminar_coleta)
    app.extensions['uso'] = uso.Contador(0 if cfg.get('TESTING') else 30)
    with app.app_context():
        ocupacao.sincronizar_nurca(repo.atual())       # ocupacao_planejada do semestre atual (doc 10, seção 6)

    app.before_request(seguranca.carregar_usuario)
    app.before_request(seguranca.conferir_csrf)
    app.after_request(seguranca.cabecalhos)
    app.after_request(uso.depois_do_pedido)

    app.jinja_env.globals.update(
        icone=icone, csrf_token=seguranca.token_csrf, NOME_MVP=NOME_MVP, equipe_liberada=seguranca.equipe_liberada,
        modo_acesso=seguranca.modo_acesso, pode=seguranca.pode, PAPEIS=contas.PAPEIS, VERSAO=config.VERSAO,
        TIPOS=cadastro.TIPOS, RECURSOS=cadastro.RECURSOS,
        ACESSIBILIDADE_SALA=cadastro.ACESSIBILIDADE_SALA, ACESSIBILIDADE_BLOCO=cadastro.ACESSIBILIDADE_BLOCO,
        CATEGORIAS=base_mod.CATEGORIAS, andar_nome=cadastro.andar_nome, agora=config.agora, DIAS_K7=cadastro.DIAS_K7,
        STATUS_QR=cadastro.STATUS_QR, STATUS_AVISO=cadastro.STATUS_AVISO, TIPOS_AVISO=cadastro.TIPOS_AVISO, CAMPOS=cadastro.CAMPOS,
    )
    app.jinja_env.filters.update(data_br=data_br, data_extenso=data_extenso, pct=pct, metros=metros, tamanho=tamanho)

    @app.context_processor
    def contexto():
        return {'base': repo.atual(), 'tiles': app.config.get('TILE_URL', ''), 'usuario': getattr(g, 'usuario', None),
                'modo_local': getattr(g, 'modo_local', False), 'producao': app.config.get('PRODUCAO'),
                **demonstracao.contexto()}

    from acesso import bp as bp_acesso
    from admin import bp as bp_admin
    from equipe import bp as bp_equipe
    from levantamento import bp as bp_levantamento
    from ocupacao_rotas import bp as bp_ocupacao, bp_equipe as bp_ocupacao_equipe
    from publico import bp as bp_publico
    from registros import bp as bp_registros
    for bp in (bp_publico, bp_acesso, bp_equipe, bp_admin, bp_levantamento, bp_ocupacao, bp_ocupacao_equipe, bp_registros):
        app.register_blueprint(bp)
    from interior import blueprints as blueprints_guia    # pacote B (Guia): plantas internas, rotas internas e AR
    for bp in blueprints_guia():
        app.register_blueprint(bp)
    from vista import bp as bp_vista    # pacote A (Mapa): vista do campus, 3D, estacionamentos, pesquisa e pontos (No campus)
    app.register_blueprint(bp_vista)
    from historias import bp as bp_acervo    # pacote C (Acervo): histórias, placa 3D (STL com Braille) e patrimônio
    app.register_blueprint(bp_acervo)
    from holograma import bp as bp_holograma    # holograma (07/12/2026): guia 3D pelo QR code e camada 3D do guia com câmera
    app.register_blueprint(bp_holograma)
    from mapa3d import blueprints as blueprints_mapa3d    # mapa 3D em camadas e ocorrências (07/12/2026)
    for bp in blueprints_mapa3d():
        app.register_blueprint(bp)
    from camera import bp as bp_camera    # rodada 5 (08/12/2026, agente Descoberta): Câmera (QR, guia com câmera, guia 3D)
    app.register_blueprint(bp_camera)
    from ir import bp as bp_ir            # rodada 5 (08/12/2026, agente Salas): "Ir para uma sala" (/ir e /ir/<destino>)
    app.register_blueprint(bp_ir)
    from maquete import bp as bp_maquete  # rodada 6 (08/12/2026, agente Maquete): maquete 3D do prédio (/maquete/<prédio>)
    app.register_blueprint(bp_maquete)
    if demo:                                 # troca de usuário e recomeço: só existem no modo demonstração (fora dele, 404)
        app.register_blueprint(demonstracao.bp)

    def pagina_erro(codigo, titulo, mensagem):
        return render_template('erro.html', codigo=codigo, titulo=titulo, mensagem=mensagem,
                               pedido_id=getattr(g, 'pedido_id', '')), codigo

    @app.errorhandler(400)
    def erro_400(e):
        if getattr(e, 'description', '') == 'csrf':
            msg = 'O formulário expirou ou veio de outro site. Volte, recarregue a página e tente de novo.'
        else:
            msg = 'Pedido inválido.'
        return pagina_erro(400, 'Não deu para enviar', msg)

    @app.errorhandler(403)
    def erro_403(e):
        motivo = getattr(e, 'description', '')
        if motivo == 'papel':
            msg = 'Sua conta não tem permissão para esta ação. Fale com a administração do projeto se precisar dela.'
        elif motivo == 'login':
            msg = 'Entre com sua conta da equipe para continuar.'
        else:
            msg = 'Acesso negado.'
        return pagina_erro(403, 'Acesso negado', msg)

    @app.errorhandler(404)
    def erro_404(e):
        return pagina_erro(404, 'Página não encontrada', 'Confira o endereço. Se você leu um QR code, avise a equipe pelo mapa.')

    @app.errorhandler(413)
    def erro_413(e):
        return pagina_erro(413, 'Arquivo grande demais', 'O limite é 3 MB por arquivo.')

    @app.errorhandler(429)
    def erro_429(e):
        msg = 'Recebemos muitos pedidos deste aparelho em pouco tempo. Espere alguns minutos e tente de novo.'
        if request.endpoint == 'publico.avisar':
            msg = 'Recebemos muitos avisos deste aparelho na última hora. Tente mais tarde.'
        resp = render_template('erro.html', codigo=429, titulo='Muitos pedidos', mensagem=msg, pedido_id=getattr(g, 'pedido_id', ''))
        return resp, 429, {'Retry-After': '600'}

    @app.errorhandler(500)
    def erro_500(e):
        logs.logger().error('erro 500 no pedido %s (%s %s)', getattr(g, 'pedido_id', '-'), request.method, logs.caminho_seguro(request.path))
        return pagina_erro(500, 'Erro no servidor', Markup('Algo deu errado do nosso lado. Tente de novo em instantes. '
                                                           'Se o problema continuar, informe à equipe o código do pedido.'))

    return app


if __name__ == '__main__':
    aplicativo = create_app()
    host, porta = aplicativo.config['HOST'], aplicativo.config['PORT']
    print('Mapa do Campus em http://%s:%d/  (servidor de desenvolvimento; Ctrl+C para parar)' % (host, porta))
    aplicativo.run(host=host, port=porta, debug=False, threaded=True)
