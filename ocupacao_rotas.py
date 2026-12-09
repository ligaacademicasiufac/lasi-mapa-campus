"""Rotas da ocupação: "agora" e FAQ do piloto (públicas), ingestão do contador (API com token) e telas da equipe."""
import csv
import io

from flask import Blueprint, Response, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

import auditoria
import cadastro
import config
import db
import ocupacao
import seguranca

bp = Blueprint('ocupacao', __name__)
bp_equipe = Blueprint('ocupacao_equipe', __name__, url_prefix='/equipe')


def base():
    return current_app.extensions['repositorio'].atual()


def _quem():
    return auditoria.quem()[1]


def _csv(conteudo, nome):
    resp = Response(conteudo, mimetype='text/csv; charset=utf-8')
    resp.headers['Content-Disposition'] = 'attachment; filename="%s"' % nome
    return resp


# ============================================================================ público
@bp.get('/agora')
def agora():
    b = base()
    info = ocupacao.situacao_agora(b)
    pilotos = []
    for s in ocupacao.sensores(incluir_inativos=False):
        sala = cadastro.sala(b, s['sala_chave'])
        if sala and sala['publica']:
            pilotos.append({'sala': sala, 'situacao': ocupacao.situacao_publica(s['sala_chave'])})
    bloco = request.args.get('bloco', '')
    return render_template('ocupacao/agora.html', info=info, pilotos=pilotos, bloco=bloco, FAIXAS=ocupacao.FAIXAS)


@bp.get('/agora/piloto')
def piloto_publico():
    b = base()
    estado = ocupacao.estado_piloto()
    espacos = []
    for s in ocupacao.sensores(incluir_inativos=False):
        sala = cadastro.sala(b, s['sala_chave'])
        if sala and sala['publica']:
            espacos.append({'sala': sala, 'situacao': ocupacao.situacao_publica(s['sala_chave']), 'metodo': ocupacao.METODOS[s['metodo']]})
    return render_template('ocupacao/piloto_publico.html', estado=estado, espacos=espacos, FAIXAS=ocupacao.FAIXAS,
                           retencao=current_app.config['OCUPACAO_BRUTA_DIAS'])


@bp.post('/api/ocupacao/leituras')
def api_leituras():
    """Ingestão do contador do piloto. Cabeçalho Authorization: Bearer <token do aparelho>. Corpo JSON:
    {"inicio": "...", "fim": "...", "valor": 12} ou uma lista desses objetos (até 500)."""
    cab = request.headers.get('Authorization', '')
    token = cab[7:].strip() if cab.lower().startswith('bearer ') else ''
    sens = ocupacao.sensor_pelo_token(token)
    if not sens:
        return jsonify({'ok': False, 'erro': 'token inválido ou contador desativado'}), 401
    seguranca.limitar(seguranca.LIMITE_INGESTAO, 'sensor:%d' % sens['id'])
    corpo = request.get_json(silent=True)
    if corpo is None:
        return jsonify({'ok': False, 'erro': 'envie JSON (Content-Type: application/json)'}), 400
    itens = corpo if isinstance(corpo, list) else [corpo]
    try:
        gravadas, problemas = ocupacao.registrar_leituras(sens, itens, base())
    except PermissionError as e:
        return jsonify({'ok': False, 'erro': str(e)}), 423
    status = 200 if gravadas else 422
    return jsonify({'ok': bool(gravadas), 'gravadas': gravadas, 'problemas': problemas[:20]}), status


# ============================================================================ equipe: ocupação planejada
@bp_equipe.get('/ocupacao')
@seguranca.so_equipe
def painel():
    b = base()
    periodo = request.args.get('periodo') or ocupacao.periodo_atual(b)
    lista_periodos = ocupacao.periodos()
    if periodo and not any(p['periodo'] == periodo for p in lista_periodos):
        abort(404)
    taxas = ocupacao.taxas_por_sala(periodo) if periodo else {}
    salas = {s['chave']: s for s in cadastro.salas(b, incluir_ocultas=True)}
    ranking = sorted(({'sala': salas.get(k), 'chave': k, **v} for k, v in taxas.items()), key=lambda x: x['taxa'])
    # salas da distribuição sem nenhuma reserva também contam como "baixa reserva"
    sem_reserva = [s for s in salas.values() if s['origem'] == 'nurca' and s['chave'] not in taxas]
    calor = ocupacao.mapa_calor(periodo, b) if periodo else None
    piloto = []
    for s in ocupacao.sensores(incluir_inativos=False):
        piloto.append({'sensor': s, 'sala': salas.get(s['sala_chave']), 'comparacao': ocupacao.planejado_x_real(s['sala_chave'], b)})
    p_atual = next((p for p in lista_periodos if p['periodo'] == periodo), None)
    return render_template('ocupacao/painel.html', periodo=periodo, periodos=lista_periodos, p_atual=p_atual, ranking=ranking,
                           sem_reserva=sem_reserva, calor=calor, comparacao=ocupacao.comparacao_periodos(b), piloto=piloto,
                           origem=ocupacao.origem_ativa(periodo) if periodo else '', LIMIAR_BAIXA=ocupacao.LIMIAR_BAIXA,
                           LIMIAR_ALTA=ocupacao.LIMIAR_ALTA, horas_disp=ocupacao.HORAS_DISPONIVEIS)


@bp_equipe.post('/ocupacao/grade')
@seguranca.so_equipe
def importar_grade():
    arq = request.files.get('arquivo')
    periodo = request.form.get('periodo', '')
    if not arq or not arq.filename or not arq.filename.lower().endswith(('.csv', '.txt')):
        flash('Escolha o arquivo CSV da grade (sala;dia;inicio;fim;curso).', 'erro')
        return redirect(url_for('ocupacao_equipe.painel') + '#importar')
    bruto = arq.read()
    try:
        conteudo = bruto.decode('utf-8')
    except UnicodeDecodeError:
        conteudo = bruto.decode('latin-1')
    try:
        n, problemas = ocupacao.importar_grade(conteudo, periodo, base())
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('ocupacao_equipe.painel') + '#importar')
    auditoria.registrar('grade de horários importada', '%s: %d linhas, %d problema(s)' % (periodo, n, len(problemas)), categoria='ocupacao')
    flash('%d horários importados para %s.%s' % (n, periodo, (' %d linha(s) com problema: %s' % (len(problemas), ' '.join(problemas[:5]))) if problemas else ''),
          'ok' if not problemas else 'aviso')
    return redirect(url_for('ocupacao_equipe.painel', periodo=periodo))


@bp_equipe.post('/ocupacao/datas')
@seguranca.so_equipe
def datas_periodo():
    periodo = request.form.get('periodo', '')
    ini, fim = request.form.get('inicio', ''), request.form.get('fim', '')
    if not db.um('SELECT 1 FROM periodo_letivo WHERE periodo = ?', (periodo,)):
        abort(404)
    if ini and fim and fim < ini:
        flash('O fim do período vem depois do início.', 'erro')
    else:
        ocupacao.gravar_datas_periodo(periodo, ini, fim)
        auditoria.registrar('datas do período letivo', '%s: %s a %s' % (periodo, ini or '-', fim or '-'), categoria='ocupacao')
        flash('Datas do período %s salvas.' % periodo, 'ok')
    return redirect(url_for('ocupacao_equipe.painel', periodo=periodo))


@bp_equipe.get('/ocupacao/modelo.csv')
@seguranca.so_equipe
def modelo_grade():
    return _csv(ocupacao.modelo_csv(base()), 'modelo-grade-horarios.csv')


@bp_equipe.get('/ocupacao/reservas.csv')
@seguranca.so_equipe
def reservas_csv():
    b = base()
    periodo = request.args.get('periodo') or ocupacao.periodo_atual(b)
    taxas = ocupacao.taxas_por_sala(periodo)
    salas = {s['chave']: s for s in cadastro.salas(b, incluir_ocultas=True)}
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['periodo', 'origem', 'sala_chave', 'sala', 'bloco_na_fonte', 'predio_no_mapa', 'horas_reservadas_semana', 'horas_disponiveis_semana', 'taxa_reserva'])
    origem = ocupacao.origem_ativa(periodo)
    for chave, v in sorted(taxas.items()):
        s = salas.get(chave) or {}
        w.writerow([periodo, origem, chave, s.get('nome', ''), v['bloco'], s['local'].nome if s.get('local') is not None else '',
                    ('%.1f' % v['horas']).replace('.', ','), ('%.1f' % ocupacao.HORAS_DISPONIVEIS).replace('.', ','),
                    ('%.3f' % v['taxa']).replace('.', ',')])
    auditoria.registrar('ocupação planejada exportada', periodo, categoria='exportacao')
    return _csv('\ufeff' + buf.getvalue(), 'ocupacao-planejada-%s.csv' % periodo)


# ============================================================================ equipe: piloto em tempo real
@bp_equipe.get('/piloto')
@seguranca.so_equipe
def piloto():
    b = base()
    lista = []
    for s in ocupacao.sensores():
        lista.append({'s': s, 'sala': cadastro.sala(b, s['sala_chave']), 'k10': ocupacao.disponibilidade(s) if s['ativo'] else None,
                      'ultima': ocupacao.ultima_leitura(s['sala_chave'])})
    ver_contagens = seguranca.pode('piloto')
    leituras = db.todos('SELECT * FROM ocupacao_observada ORDER BY janela_inicio DESC LIMIT 30') if ver_contagens else []
    horas = db.todos('SELECT * FROM ocupacao_hora ORDER BY hora DESC LIMIT 24')
    salas = sorted([s for s in cadastro.salas(b) if s['tipo'] in ('sala_aula', 'laboratorio', 'auditorio', 'servico', 'setor')],
                   key=lambda s: s['titulo'])
    incidentes = db.todos('SELECT * FROM incidente ORDER BY data DESC, id DESC LIMIT 10')
    return render_template('ocupacao/piloto.html', estado=ocupacao.estado_piloto(), lista=lista, leituras=leituras, horas=horas,
                           salas=salas, METODOS=ocupacao.METODOS, FAIXAS=ocupacao.FAIXAS, token=None, ver_contagens=ver_contagens,
                           incidentes=incidentes, TIPOS_APROVACAO=ocupacao.TIPOS_APROVACAO,
                           api=url_for('ocupacao.api_leituras', _external=True))


@bp_equipe.post('/piloto/sensores')
@seguranca.requer('piloto')
def sensor_criar():
    f = request.form
    try:
        sid, token = ocupacao.criar_sensor(f.get('nome'), f.get('sala_chave'), f.get('metodo'), f.get('capacidade_ref'), f.get('fator'),
                                           f.get('janela_min'), f.get('funcionamento') or 'seg-sex 07:00-22:30', base())
    except ValueError as e:
        flash(str(e), 'erro')
        return redirect(url_for('ocupacao_equipe.piloto') + '#novo-sensor')
    auditoria.registrar('contador cadastrado', '#%d %s' % (sid, f.get('nome')), categoria='piloto')
    return _tela_token(sid, token)


def _tela_token(sid, token):
    flash('Copie o token agora: ele não aparece de novo. No aparelho, envie no cabeçalho Authorization: Bearer <token>.', 'aviso')
    b = base()
    lista = [{'s': s, 'sala': cadastro.sala(b, s['sala_chave']), 'k10': None, 'ultima': ocupacao.ultima_leitura(s['sala_chave'])}
             for s in ocupacao.sensores()]
    return render_template('ocupacao/piloto.html', estado=ocupacao.estado_piloto(), lista=lista, leituras=[], horas=[], salas=[],
                           METODOS=ocupacao.METODOS, FAIXAS=ocupacao.FAIXAS, token={'id': sid, 'valor': token}, ver_contagens=True,
                           incidentes=[], TIPOS_APROVACAO=ocupacao.TIPOS_APROVACAO, api=url_for('ocupacao.api_leituras', _external=True))


@bp_equipe.post('/piloto/sensores/<int:sid>')
@seguranca.requer('piloto')
def sensor_acao(sid):
    s = ocupacao.sensor(sid)
    if not s:
        abort(404)
    acao = request.form.get('acao')
    if acao == 'token':
        token = ocupacao.novo_token(sid)
        auditoria.registrar('token do contador trocado', '#%d %s' % (sid, s['nome']), categoria='piloto')
        return _tela_token(sid, token)
    if acao == 'desativar':
        ocupacao.desativar_sensor(sid)
        auditoria.registrar('contador desativado', '#%d %s' % (sid, s['nome']), categoria='piloto')
        flash('Contador desativado. O token antigo não vale mais.', 'ok')
        return redirect(url_for('ocupacao_equipe.piloto'))
    abort(400)


@bp_equipe.post('/piloto/estado')
@seguranca.so_equipe
def piloto_estado():
    acao = request.form.get('acao')
    if acao == 'ativar':
        if not seguranca.pode('piloto'):
            abort(403, description='papel')
        try:
            ocupacao.ativar_piloto()
        except ValueError as e:
            flash(str(e), 'erro')
        else:
            auditoria.registrar('piloto ligado', '', categoria='piloto')
            flash('Piloto ligado: os contadores cadastrados já podem enviar leituras.', 'ok')
    elif acao == 'suspender':
        # passo 1 do plano de resposta a incidente (doc 09, seção 2): qualquer pessoa da equipe pode suspender
        motivo = ' '.join((request.form.get('motivo') or '').split())[:300]
        if len(motivo) < 5:
            flash('Diga em poucas palavras por que a coleta está sendo suspensa.', 'erro')
            return redirect(url_for('ocupacao_equipe.piloto') + '#suspender')
        ocupacao.suspender_piloto(motivo)
        if request.form.get('incidente') == '1':
            db.executar('INSERT INTO incidente (data, descricao, suspendeu_piloto, situacao, registrado_em, registrado_por) VALUES (?, ?, 1, ?, ?, ?)',
                        (config.hoje().isoformat(), motivo, 'aberto', db.agora_iso(), _quem()))
            _avisar_incidente(motivo)
        auditoria.registrar('piloto suspenso', motivo, categoria='piloto')
        flash('Coleta suspensa. Para retomar é preciso registrar uma nova aprovação do RIPD.', 'ok')
    else:
        abort(400)
    return redirect(url_for('ocupacao_equipe.piloto'))


def _avisar_incidente(motivo):
    import contas
    import emails
    destinos = set(contas.emails_com_permissao('piloto'))
    if current_app.config.get('EMAIL_EQUIPE'):
        destinos.add(current_app.config['EMAIL_EQUIPE'])
    for para in sorted(destinos):
        emails.enfileirar(para, 'Mapa do Campus: coleta do piloto suspensa (possível incidente)',
                          'A coleta do piloto de ocupação foi suspensa em %s por %s.\nMotivo: %s\n\n'
                          'Plano de resposta (doc 09, seção 2):\n1. Coleta suspensa (feito).\n2. Avisar a coordenação docente e o NTI hoje.\n'
                          '3. Registrar o que foi exposto, quando e para quem.\n4. Comunicar a Procuradoria/encarregado de dados da UFAC.\n'
                          '5. Corrigir a causa e só retomar com nova aprovação.' % (config.agora().strftime('%d/%m/%Y %Hh%M'), _quem(), motivo),
                          referencia='incidente')


@bp_equipe.post('/piloto/leituras')
@seguranca.requer('piloto')
def importar_leituras():
    s = ocupacao.sensor(request.form.get('sensor_id', type=int) or 0)
    arq = request.files.get('arquivo')
    if not s or not s['ativo'] or not arq or not arq.filename:
        flash('Escolha o contador e o arquivo CSV (inicio;fim;valor).', 'erro')
        return redirect(url_for('ocupacao_equipe.piloto') + '#importar')
    bruto = arq.read()
    try:
        conteudo = bruto.decode('utf-8')
    except UnicodeDecodeError:
        conteudo = bruto.decode('latin-1')
    try:
        n, problemas = ocupacao.importar_leituras_csv(conteudo, s, base())
    except (ValueError, PermissionError) as e:
        flash(str(e), 'erro')
        return redirect(url_for('ocupacao_equipe.piloto') + '#importar')
    ocupacao.agregar_horas(dias=ocupacao_dias_importacao())
    auditoria.registrar('leituras importadas', '#%d: %d leituras' % (s['id'], n), categoria='piloto')
    flash('%d leituras importadas.%s' % (n, (' Problemas: ' + '; '.join(problemas[:5])) if problemas else ''), 'ok' if not problemas else 'aviso')
    return redirect(url_for('ocupacao_equipe.piloto'))


def ocupacao_dias_importacao():
    return int(current_app.config.get('OCUPACAO_BRUTA_DIAS', 90))


@bp_equipe.get('/piloto/serie.csv')
@seguranca.so_equipe
def serie_csv():
    auditoria.registrar('série do piloto exportada', '', categoria='exportacao')
    return _csv(ocupacao.serie_horaria_csv(), 'piloto-serie-por-hora-%s.csv' % config.hoje().isoformat())
