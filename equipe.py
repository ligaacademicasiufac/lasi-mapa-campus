"""Área da equipe: cadastro de salas e blocos, vínculos com o mapa, QR codes, avisos, dados e configurações.

Acesso por contas individuais (contas.py). GET pede o papel com permissão "ver"; POST pede "editar".
Em desenvolvimento, no próprio computador e sem nenhuma conta criada, a área abre sem login ("modo local").
"""
import csv
import io
import re
from datetime import date

from flask import Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request, url_for

import auditoria
import cadastro
import coletar
import config
import db
import qr
import seguranca
from coleta.cliente import ErroColeta
from publico import CABECALHO_SALAS, base_categoria, linhas_salas

bp = Blueprint('equipe', __name__, url_prefix='/equipe')
CENTROS = ['CCET', 'CFCH', 'CCBN', 'CELA', 'CCSD', 'CCJSA', 'Administração central', 'Outro']


def base():
    return current_app.extensions['repositorio'].atual()


def base_url():
    """Endereço que vai dentro dos QR codes: configuração da equipe, BASE_URL do .env ou o endereço atual."""
    return (db.ler_config('base_url') or current_app.config.get('BASE_URL') or request.host_url).rstrip('/')


# ------------------------------------------------------------------------------------------- painel
@bp.get('/')
@seguranca.so_equipe
def painel():
    import indicadores
    b = base()
    ind = cadastro.indicadores(b)
    todos = indicadores.calcular(b, ind)
    salas = cadastro.salas(b)
    vinc = cadastro.vinculos()
    sem_predio = [bl for k, bl in b.blocos_nurca.items() if cadastro.local_do_bloco(b, k, vinc)[0] is None]
    a_conferir = [bl for k, bl in b.blocos_nurca.items() if bl.get('auto_local') and k not in vinc]
    ccet_sem_local = [s for s in salas if s['ccet'] and not s['local_confirmado']]
    registro = auditoria.mudancas_recentes(12)
    return render_template('equipe/painel.html', ind=ind, todos=todos, sem_predio=sem_predio, a_conferir=a_conferir,
                           ccet_sem_local=ccet_sem_local, registro=registro, coleta=current_app.extensions['coleta'].copia())


# ------------------------------------------------------------------------------------------- salas
FILTROS_SALA = {'todas': 'Todas', 'ccet': 'Usadas pelo CCET', 'incompletas': 'Cadastro incompleto', 'sem_local': 'Sem prédio conferido',
                'vencidas': 'Sem conferência há 6 meses', 'equipe': 'Criadas pela equipe', 'restritas': 'Restritas',
                'ocultas': 'Tiradas do mapa'}


@bp.get('/salas')
@seguranca.so_equipe
def salas():
    b = base()
    f = request.args.get('f', 'todas')
    f = f if f in FILTROS_SALA else 'todas'
    lista = cadastro.salas(b, incluir_ocultas=True)
    contagem = {k: 0 for k in FILTROS_SALA}
    filtradas = []
    for s in lista:
        marcas = {'todas': not s['oculta'], 'ccet': s['ccet'] and not s['oculta'], 'incompletas': bool(s['faltando']) and not s['oculta'],
                  'sem_local': not s['local_confirmado'] and not s['oculta'],
                  'vencidas': not s['oculta'] and not cadastro.verificada_recentemente(s),       # revisão semestral (doc 04, K4)
                  'equipe': s['origem'] == 'equipe',
                  'restritas': s['visibilidade'] == 'restrita', 'ocultas': s['oculta']}
        for k, v in marcas.items():
            contagem[k] += bool(v)
        if marcas[f]:
            filtradas.append(s)
    filtradas.sort(key=lambda s: (s['local'] is None, s['local'].nome if s['local'] is not None else s['bloco_nome'],
                                  s['andar'] if s['andar'] is not None else 99, s['nome']))
    return render_template('equipe/salas.html', salas=filtradas, f=f, filtros=FILTROS_SALA, contagem=contagem)


def _opcoes_locais(b):
    """Prédios, áreas e pontos do mapa (os sem nome também: um bloco do NURCA pode ser um deles)."""
    return [l for l in b.locais_ordenados() if l.tipo in ('predio', 'area', 'ponto')]


def _rotulo_local(l):
    if l.sem_nome:
        return 'Prédio sem nome (OSM %s)' % ', '.join(l.osm)
    return '%s%s' % (l.nome, (' [%s]' % l.codigo) if l.codigo and l.codigo not in l.nome else '')


def _ler_form_sala(form, s_atual, nova=False):
    """Valida o formulário da sala. Devolve (dados, erros)."""
    erros, d = {}, {}
    d['codigo'] = ' '.join(form.get('codigo', '').split())[:30]
    if d['codigo'] and not re.fullmatch(r'[A-Za-z0-9 .\-/]+', d['codigo']):
        erros['codigo'] = 'Use letras, números, espaço, ponto, hífen ou barra.'
    d['nome'] = ' '.join(form.get('nome', '').split())[:120]
    if not d['nome']:
        erros['nome'] = 'Dê um nome ao espaço (ex.: Sala 2, Laboratório de Informática 1).'
    d['tipo'] = form.get('tipo', 'sala_aula')
    if d['tipo'] not in cadastro.TIPOS:
        erros['tipo'] = 'Escolha um tipo.'
    d['local_chave'] = form.get('local_chave', '').strip()
    if d['local_chave'] and base().local(d['local_chave']) is None:
        erros['local_chave'] = 'Escolha um prédio da lista.'
    if nova and not d['local_chave']:
        erros['local_chave'] = 'Escolha em qual prédio do mapa o espaço fica.'
    d['bloco_texto'] = ' '.join(form.get('bloco_texto', '').split())[:120]
    andar = form.get('andar', '')
    d['andar'] = int(andar) if andar.isdigit() and int(andar) <= 20 else None
    for campo, maximo, tipo in (('capacidade', 2000, int), ('area_m2', 10000, float)):
        bruto = form.get(campo, '').strip().replace(',', '.')
        if not bruto:
            d[campo] = None
            continue
        try:
            valor = tipo(bruto)
        except ValueError:
            erros[campo] = 'Use só números.'
            continue
        if valor <= 0 or valor > maximo:
            erros[campo] = 'Valor fora do esperado (1 a %d).' % maximo
        d[campo] = valor
    d['recursos'] = [r for r in cadastro.RECURSOS if form.get('recurso_' + r)] if form.get('recursos_levantados') else None
    d['acessibilidade'] = {}
    for item in cadastro.ACESSIBILIDADE_SALA:
        v = form.get('acess_' + item, '')
        if v in ('sim', 'nao'):
            d['acessibilidade'][item] = v == 'sim'
    d['setor_responsavel'] = ' '.join(form.get('setor_responsavel', '').split())[:120]
    d['horario_funcionamento'] = ' '.join(form.get('horario_funcionamento', '').split())[:120]
    d['visibilidade'] = 'restrita' if form.get('visibilidade') == 'restrita' else 'publica'
    d['fonte'] = ' '.join(form.get('fonte', '').split())[:200]
    if nova and not d['fonte']:
        erros['fonte'] = 'Diga de onde veio a informação (ex.: levantamento em campo em 28/11/2026).'
    d['observacoes'] = (form.get('observacoes') or '').strip()[:1000]
    verif = form.get('ultima_verificacao', '').strip()
    d['ultima_verificacao'] = None
    if verif:
        try:
            dia = date.fromisoformat(verif)
        except ValueError:
            erros['ultima_verificacao'] = 'Data inválida.'
        else:
            if dia > config.hoje():
                erros['ultima_verificacao'] = 'A data não pode ser no futuro.'
            d['ultima_verificacao'] = dia.isoformat()
    return d, erros


@bp.route('/salas/nova', methods=['GET', 'POST'])
@seguranca.so_equipe
def sala_nova():
    b = base()
    erros, valores = {}, {'tipo': 'sala_aula', 'visibilidade': 'publica', 'local_chave': request.args.get('local', '')}
    if request.method == 'POST':
        dados, erros = _ler_form_sala(request.form, None, nova=True)
        valores = dados
        if not erros:
            chave = cadastro.nova_chave_sala(dados['nome'], dados['local_chave'])
            cadastro.gravar_sala(chave, 'equipe', dados)
            db.registrar('sala criada', '%s (%s)' % (dados['nome'], chave))
            flash('Espaço cadastrado.', 'ok')
            return redirect(url_for('equipe.sala_editar', chave=chave))
    return render_template('equipe/sala_form.html', s=None, valores=valores, erros=erros, locais=_opcoes_locais(b),
                           rotulo_local=_rotulo_local, nova=True)


@bp.route('/salas/<chave>', methods=['GET', 'POST'])
@seguranca.so_equipe
def sala_editar(chave):
    b = base()
    s = cadastro.sala(b, chave)
    if s is None:
        abort(404)
    erros = {}
    valores = {
        'codigo': s['codigo'], 'nome': s['nome'], 'tipo': s['tipo'], 'local_chave': s['local_chave_equipe'],
        'bloco_texto': s.get('bloco_texto', ''), 'andar': s['andar'], 'capacidade': s['capacidade'], 'area_m2': s['area_m2'],
        'recursos': s['recursos'], 'acessibilidade': s['acessibilidade'], 'setor_responsavel': s['setor_responsavel'],
        'horario_funcionamento': s['horario_funcionamento'], 'visibilidade': s['visibilidade'], 'fonte': s.get('fonte_equipe', ''),
        'observacoes': s['observacoes'], 'ultima_verificacao': s['ultima_verificacao'],
    }
    if request.method == 'POST':
        dados, erros = _ler_form_sala(request.form, s, nova=s['origem'] == 'equipe')
        valores = dados
        if not erros:
            cadastro.gravar_sala(chave, s['origem'], dados)
            db.registrar('sala atualizada', '%s (%s)' % (dados['nome'], chave))
            flash('Cadastro salvo.', 'ok')
            return redirect(url_for('equipe.sala_editar', chave=chave))
    qr_atual = cadastro.qr_de('sala', chave)
    return render_template('equipe/sala_form.html', s=s, valores=valores, erros=erros, locais=_opcoes_locais(b),
                           rotulo_local=_rotulo_local, nova=False, qr_atual=qr_atual)


@bp.post('/salas/<chave>/ocultar')
@seguranca.so_equipe
def sala_ocultar(chave):
    b = base()
    s = cadastro.sala(b, chave)
    if s is None:
        abort(404)
    ocultar = request.form.get('acao') != 'restaurar'
    if s['origem'] == 'equipe' and ocultar and request.form.get('apagar') == '1':
        db.executar('DELETE FROM sala WHERE chave = ?', (chave,))
        db.executar("UPDATE qr_code SET status = 'removido' WHERE alvo_tipo = 'sala' AND alvo_chave = ?", (chave,))
        db.registrar('sala apagada', '%s (%s)' % (s['nome'], chave))
        flash('Espaço apagado.', 'ok')
        return redirect(url_for('equipe.salas'))
    if not db.um('SELECT 1 FROM sala WHERE chave = ?', (chave,)):
        cadastro.gravar_sala(chave, s['origem'], {'nome': s['nome'], 'tipo': s['tipo'], 'andar': s['andar'], 'visibilidade': 'publica',
                                                   'setor_responsavel': s['setor_responsavel'],
                                                   'horario_funcionamento': s['horario_funcionamento'], 'recursos': None})
    db.executar('UPDATE sala SET oculta = ?, atualizado_em = ? WHERE chave = ?',
                (1 if ocultar else 0, config.agora().isoformat(timespec='seconds'), chave))
    db.registrar('sala %s' % ('tirada do mapa' if ocultar else 'de volta ao mapa'), '%s (%s)' % (s['nome'], chave))
    flash('Espaço tirado do mapa público.' if ocultar else 'Espaço de volta ao mapa público.', 'ok')
    return redirect(url_for('equipe.sala_editar', chave=chave))


@bp.get('/salas.csv')
@seguranca.so_equipe
def salas_csv():
    lista = cadastro.salas(base(), incluir_ocultas=True)
    cab = CABECALHO_SALAS + ['visibilidade', 'tirada_do_mapa', 'faltando', 'qr', 'status_qr']
    linhas = []
    for s, linha in zip(lista, linhas_salas(lista)):
        q = s['qr'] or {}
        linhas.append(linha + [s['visibilidade'], 'sim' if s['oculta'] else 'não',
                               ', '.join(cadastro.CAMPOS[c] for c in s['faltando']), q.get('codigo', ''), q.get('status', '')])
    db.registrar('cadastro de salas exportado', '%d linhas' % len(linhas), categoria='exportacao')
    return _csv(linhas, cab, 'cadastro-salas-%s.csv' % config.hoje().isoformat())


def _csv(linhas, cabecalho, nome):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(cabecalho)
    w.writerows(linhas)
    resp = Response('\ufeff' + buf.getvalue(), mimetype='text/csv; charset=utf-8')
    resp.headers['Content-Disposition'] = 'attachment; filename="%s"' % nome
    return resp


# ------------------------------------------------------------------------------------------- blocos do NURCA e prédios
@bp.get('/blocos')
@seguranca.so_equipe
def blocos():
    b = base()
    vinc = cadastro.vinculos()
    salas = cadastro.salas(b, incluir_ocultas=True)
    por_bloco = {}
    for s in salas:
        if s['origem'] == 'nurca':
            por_bloco.setdefault(s['bloco_nurca'], []).append(s)
    lista = []
    for k, bl in b.blocos_nurca.items():
        loc, como, confirmado = cadastro.local_do_bloco(b, k, vinc)
        lista.append({'chave': k, 'bloco': bl, 'local': loc, 'como': como, 'confirmado': confirmado,
                      'decidido': k in vinc, 'salas': por_bloco.get(k, []),
                      'ccet': any(s['ccet'] for s in por_bloco.get(k, []))})
    lista.sort(key=lambda x: (x['confirmado'], not x['ccet'], x['bloco']['nome']))
    reitoria = (((b.ufac or {}).get('blocos_reitoria')) or {})
    return render_template('equipe/blocos.html', lista=lista, locais=_opcoes_locais(b), rotulo_local=_rotulo_local, reitoria=reitoria)


@bp.post('/blocos/<chave>/vincular')
@seguranca.so_equipe
def bloco_vincular(chave):
    b = base()
    if chave not in b.blocos_nurca:
        abort(404)
    escolha = request.form.get('local_chave', '')
    agora = config.agora().isoformat(timespec='seconds')
    nome = b.blocos_nurca[chave]['nome']
    if escolha == '_auto':
        db.executar('DELETE FROM vinculo_bloco WHERE bloco_nurca = ?', (chave,))
        db.registrar('vínculo de bloco desfeito', nome)
        flash('%s volta a usar a ligação automática (se houver).' % nome, 'ok')
    elif escolha == '_nenhum' or (escolha and b.local(escolha) is not None):
        alvo = '' if escolha == '_nenhum' else b.local(escolha).chave
        db.executar('INSERT INTO vinculo_bloco (bloco_nurca, local_chave, confirmado_em) VALUES (?, ?, ?) '
                    'ON CONFLICT (bloco_nurca) DO UPDATE SET local_chave = excluded.local_chave, confirmado_em = excluded.confirmado_em',
                    (chave, alvo, agora))
        destino = b.local(alvo).nome if alvo else 'sem prédio no mapa'
        db.registrar('bloco ligado ao mapa', '%s -> %s' % (nome, destino))
        flash('%s: %s.' % (nome, destino), 'ok')
    else:
        flash('Escolha um prédio da lista.', 'erro')
    return redirect(url_for('equipe.blocos') + '#bloco-' + chave)


@bp.route('/locais/<chave>', methods=['GET', 'POST'])
@seguranca.so_equipe
def local_editar(chave):
    b = base()
    l = b.local(chave)
    if l is None:
        abort(404)
    atual = cadastro.bloco(l.chave)
    erros = {}
    if request.method == 'POST':
        f = request.form
        dados = {'codigo': '', 'centro': f.get('centro', '') if f.get('centro', '') in CENTROS else '',
                 'responsavel_atualizacao': ' '.join(f.get('responsavel_atualizacao', '').split())[:120],
                 'observacoes': (f.get('observacoes') or '').strip()[:1000], 'acessibilidade': {}, 'andares': None,
                 'ultima_verificacao': None}
        if not l.codigo:
            cod = f.get('codigo', '').strip().upper().replace('-', '')
            if cod and not re.fullmatch(r'[A-Z]\d{1,2}', cod):
                erros['codigo'] = 'Use uma letra e um número (ex.: D02).'
            elif cod:
                cod = '%s%02d' % (cod[0], int(cod[1:]))
                dono = b.por_codigo.get(cod)
                outro = db.um('SELECT local_chave FROM bloco WHERE codigo = ? AND local_chave != ?', (cod, l.chave))
                if (dono and dono != l.chave) or outro:
                    erros['codigo'] = 'Esse código já está em outro prédio do mapa.'
                dados['codigo'] = cod
        andares = f.get('andares', '').strip()
        if andares:
            if andares.isdigit() and 1 <= int(andares) <= 20:
                dados['andares'] = int(andares)
            else:
                erros['andares'] = 'Use um número de 1 a 20.'
        for item in cadastro.ACESSIBILIDADE_BLOCO:
            v = f.get('acess_' + item, '')
            if v in ('sim', 'nao'):
                dados['acessibilidade'][item] = v == 'sim'
        verif = f.get('ultima_verificacao', '').strip()
        if verif:
            try:
                dia = date.fromisoformat(verif)
                if dia > config.hoje():
                    erros['ultima_verificacao'] = 'A data não pode ser no futuro.'
                dados['ultima_verificacao'] = dia.isoformat()
            except ValueError:
                erros['ultima_verificacao'] = 'Data inválida.'
        if not erros:
            cadastro.gravar_bloco(l.chave, dados)
            db.registrar('cadastro do bloco', l.nome)
            flash('Cadastro do prédio salvo.', 'ok')
            return redirect(url_for('equipe.local_editar', chave=l.chave))
        atual.update(dados)
    salas = cadastro.salas_do_local(b, l.chave, so_publicas=False)
    return render_template('equipe/local_form.html', l=l, bloco=atual, erros=erros, centros=CENTROS, salas=salas,
                           categoria=base_categoria(l), qr_atual=cadastro.qr_de('local', l.chave))


# ------------------------------------------------------------------------------------------- QR codes
@bp.get('/qrcodes')
@seguranca.so_equipe
def qrcodes():
    b = base()
    f = request.args.get('f', 'ccet')
    salas = [s for s in cadastro.salas(b) if s['publica']]
    if f == 'ccet':
        salas = [s for s in salas if s['ccet']]
    elif f == 'sem_qr':
        salas = [s for s in salas if not s['qr']]
    salas.sort(key=lambda s: (s['local'] is None, s['local'].nome if s['local'] is not None else s['bloco_nome'], s['nome']))
    qrs = cadastro.qrs_ativos()
    locais = [l for l in b.locais_ordenados() if not l.sem_nome and l.tipo != 'ponto']
    todos = [dict(r) for r in db.todos('SELECT q.*, (SELECT COALESCE(SUM(leituras), 0) FROM leitura_qr WHERE qr_codigo = q.codigo) AS leituras '
                                       'FROM qr_code q ORDER BY q.codigo')]
    nomes = _nomes_alvos(b, todos)
    import ocupacao
    return render_template('equipe/qrcodes.html', salas=salas, locais=locais, qrs=qrs, f=f, todos=todos, nomes=nomes,
                           base_url=base_url(), ind=cadastro.indicadores(b)['O3'], base_configurada=bool(
                               db.ler_config('base_url') or current_app.config.get('BASE_URL')),
                           autorizacao_qr=ocupacao.ultima_aprovacao('qr_ccet'))


def _nomes_alvos(b, qrs):
    nomes = {}
    salas = {s['chave']: s for s in cadastro.salas(b, incluir_ocultas=True)}
    for q in qrs:
        if q['alvo_tipo'] == 'sala':
            s = salas.get(q['alvo_chave'])
            nomes[q['codigo']] = s['titulo'] if s else '(espaço não existe mais: %s)' % q['alvo_chave']
        else:
            l = b.local(q['alvo_chave'])
            nomes[q['codigo']] = l.nome if l else '(prédio não existe mais: %s)' % q['alvo_chave']
    return nomes


@bp.post('/qrcodes/gerar')
@seguranca.so_equipe
def qrcodes_gerar():
    b = base()
    codigos = []
    for valor in request.form.getlist('alvo')[:200]:
        tipo, _, chave = valor.partition(':')
        if tipo == 'sala' and cadastro.sala(b, chave):
            codigos.append(cadastro.gerar_qr('sala', chave)['codigo'])
        elif tipo == 'local' and b.local(chave) is not None:
            codigos.append(cadastro.gerar_qr('local', b.local(chave).chave)['codigo'])
    if not codigos:
        flash('Marque pelo menos uma sala ou prédio.', 'erro')
        return redirect(url_for('equipe.qrcodes'))
    db.registrar('QR codes gerados', ', '.join(codigos), categoria='qr')
    return redirect(url_for('equipe.qrcodes_folha', c=codigos, formato=request.form.get('formato', 'placa')))


@bp.get('/qrcodes/folha')
@seguranca.so_equipe
def qrcodes_folha():
    b = base()
    formato = request.args.get('formato', 'placa')
    formato = formato if formato in ('placa', 'adesivo') else 'placa'
    codigos = request.args.getlist('c')[:200]
    itens = []
    endereco = base_url()
    salas = {s['chave']: s for s in cadastro.salas(b, incluir_ocultas=True)}
    for codigo in codigos:
        q = db.um('SELECT * FROM qr_code WHERE codigo = ?', (codigo,))
        if not q:
            continue
        url = cadastro.url_publica(endereco, q['alvo_tipo'], q['alvo_chave'], q['codigo'])
        if q['alvo_tipo'] == 'sala':
            s = salas.get(q['alvo_chave'])
            if not s:
                continue
            titulo = s['codigo'] or s['nome']
            subtitulo = s['local'].nome if s['local'] is not None else s['bloco_nome']
            linha3 = cadastro.andar_nome(s['andar']) if s['andar'] is not None else ''
        else:
            l = b.local(q['alvo_chave'])
            if l is None:
                continue
            titulo, subtitulo, linha3 = (l.codigo or l.nome), (l.nome if l.codigo else ''), ''
        itens.append({'codigo': q['codigo'], 'url': url, 'svg': qr.svg(url, escala=4, borda=2, titulo='QR code de ' + titulo),
                      'titulo': titulo, 'subtitulo': subtitulo, 'linha3': linha3, 'status': q['status']})
    local_demais = endereco.startswith(('http://127.', 'http://localhost', 'http://[::1]'))
    return render_template('equipe/folha_qr.html', itens=itens, formato=formato, base_url=endereco, local_demais=local_demais,
                           por_folha=8 if formato == 'placa' else 15)


@bp.get('/qrcodes/<codigo>.svg')
@seguranca.so_equipe
def qrcode_svg(codigo):
    q = db.um('SELECT * FROM qr_code WHERE codigo = ?', (codigo,))
    if not q:
        abort(404)
    url = cadastro.url_publica(base_url(), q['alvo_tipo'], q['alvo_chave'], q['codigo'])
    resp = Response(qr.svg_arquivo(url), mimetype='image/svg+xml')
    resp.headers['Content-Disposition'] = 'attachment; filename="%s.svg"' % codigo
    return resp


@bp.post('/qrcodes/<codigo>/status')
@seguranca.so_equipe
def qrcode_status(codigo):
    status = request.form.get('status', '')
    if status not in cadastro.STATUS_QR or not db.um('SELECT 1 FROM qr_code WHERE codigo = ?', (codigo,)):
        abort(400)
    cadastro.mudar_status_qr(codigo, status)
    db.registrar('QR code %s' % cadastro.STATUS_QR[status].lower(), codigo, categoria='qr')
    flash('%s: %s.' % (codigo, cadastro.STATUS_QR[status]), 'ok')
    import ocupacao
    if status == 'ativo' and not ocupacao.ultima_aprovacao('qr_ccet'):
        flash('Atenção: a autorização da direção do centro e da PREFCAM para instalar QR codes ainda não foi registrada em Registros.', 'aviso')
    return redirect(seguranca.destino_seguro(request.form.get('voltar', ''), url_for('equipe.qrcodes') + '#lista-qr'))


@bp.get('/qrcodes/<codigo>')
@seguranca.so_equipe
def qrcode_ver(codigo):
    """Um QR code: destino, leituras por dia e troca de destino (a plaquinha impressa continua valendo)."""
    b = base()
    q = cadastro.qr_por_codigo(codigo)
    if not q:
        abort(404)
    url = cadastro.url_publica(base_url(), q['alvo_tipo'], q['alvo_chave'], q['codigo'])
    leituras = db.todos('SELECT dia, leituras FROM leitura_qr WHERE qr_codigo = ? ORDER BY dia DESC LIMIT 31', (codigo,))
    total = db.um('SELECT COALESCE(SUM(leituras), 0) AS n FROM leitura_qr WHERE qr_codigo = ?', (codigo,))['n']
    salas = sorted(cadastro.salas(b, so_publicas=True), key=lambda s: texto_ordem(s['titulo']))
    locais = [l for l in b.locais_ordenados() if not l.sem_nome and l.tipo != 'ponto']
    destino_existe = (cadastro.sala(b, q['alvo_chave']) is not None) if q['alvo_tipo'] == 'sala' else (b.local(q['alvo_chave']) is not None)
    return render_template('equipe/qrcode.html', q=q, nome=_nomes_alvos(b, [q]).get(codigo, ''), url=url, leituras=leituras,
                           total=total, salas=salas, locais=locais, destino_existe=destino_existe,
                           svg=qr.svg(url, escala=5, borda=2, titulo='QR code ' + q['codigo']))


def texto_ordem(t):
    return re.sub(r'\d+', lambda m: m.group(0).zfill(4), t or '').lower()


@bp.post('/qrcodes/<codigo>/destino')
@seguranca.so_equipe
def qrcode_destino(codigo):
    b = base()
    q = cadastro.qr_por_codigo(codigo)
    if not q:
        abort(404)
    tipo, _, chave = request.form.get('alvo', '').partition(':')
    if tipo == 'sala' and cadastro.sala(b, chave) is not None:
        nome = cadastro.sala(b, chave)['titulo']
    elif tipo == 'local' and b.local(chave) is not None:
        chave, nome = b.local(chave).chave, b.local(chave).nome
    else:
        flash('Escolha uma sala ou um prédio da lista.', 'erro')
        return redirect(url_for('equipe.qrcode_ver', codigo=codigo))
    cadastro.mudar_destino_qr(codigo, tipo, chave)
    db.registrar('QR code com novo destino', '%s -> %s' % (codigo, nome), categoria='qr')
    flash('%s agora abre %s. A plaquinha impressa continua a mesma.' % (codigo, nome), 'ok')
    return redirect(url_for('equipe.qrcode_ver', codigo=codigo))


@bp.get('/qrcodes.csv')
@seguranca.so_equipe
def qrcodes_csv():
    b = base()
    todos = [dict(r) for r in db.todos('SELECT q.*, (SELECT COALESCE(SUM(leituras), 0) FROM leitura_qr WHERE qr_codigo = q.codigo) AS leituras '
                                       'FROM qr_code q ORDER BY q.codigo')]
    nomes = _nomes_alvos(b, todos)
    endereco = base_url()
    linhas = [[q['codigo'], q['alvo_tipo'], q['alvo_chave'], nomes.get(q['codigo'], ''), cadastro.STATUS_QR.get(q['status'], q['status']),
               (q['criado_em'] or '')[:10], q['instalado_em'] or '', q['leituras'],
               cadastro.url_publica(endereco, q['alvo_tipo'], q['alvo_chave'], q['codigo'])] for q in todos]
    db.registrar('lista de QR codes exportada', '%d linhas' % len(linhas), categoria='exportacao')
    return _csv(linhas, ['codigo', 'tipo', 'chave', 'nome', 'status', 'criado_em', 'instalado_em', 'leituras', 'url'],
                'qrcodes-%s.csv' % config.hoje().isoformat())


# ------------------------------------------------------------------------------------------- avisos de erro
@bp.get('/avisos')
@seguranca.so_equipe
def avisos():
    st = request.args.get('status', 'abertos')
    if st == 'abertos':
        linhas = db.todos("SELECT * FROM correcao WHERE status IN ('novo', 'em_analise') ORDER BY criado_em")
    elif st in cadastro.STATUS_AVISO:
        linhas = db.todos('SELECT * FROM correcao WHERE status = ? ORDER BY criado_em DESC', (st,))
    else:
        st = 'todos'
        linhas = db.todos('SELECT * FROM correcao ORDER BY criado_em DESC')
    hoje = config.hoje()
    lista = []
    for r in linhas:
        a = dict(r)
        a['idade'] = (hoje - date.fromisoformat(a['criado_em'][:10])).days
        a['atrasado'] = a['status'] in ('novo', 'em_analise') and a['idade'] > cadastro.DIAS_K7
        a['url'] = url_for('publico.sala' if a['alvo_tipo'] == 'sala' else 'publico.local', chave=a['alvo_chave'])
        a['url_editar'] = url_for('equipe.sala_editar' if a['alvo_tipo'] == 'sala' else 'equipe.local_editar', chave=a['alvo_chave'])
        lista.append(a)
    contagem = {r['status']: r['n'] for r in db.todos('SELECT status, COUNT(*) AS n FROM correcao GROUP BY status')}
    return render_template('equipe/avisos.html', avisos=lista, st=st, contagem=contagem, ind=cadastro.indicadores(base())['K7'])


@bp.post('/avisos/<int:id_aviso>')
@seguranca.so_equipe
def aviso_atualizar(id_aviso):
    a = db.um('SELECT * FROM correcao WHERE id = ?', (id_aviso,))
    if not a:
        abort(404)
    status = request.form.get('status', '')
    if status not in cadastro.STATUS_AVISO:
        abort(400)
    nota = (request.form.get('nota_equipe') or '').strip()[:600]
    caminho = url_for('publico.sala' if a['alvo_tipo'] == 'sala' else 'publico.local', chave=a['alvo_chave'])
    cadastro.email_aviso_status(a, status, nota, base_url() + caminho)
    cadastro.mudar_status_aviso(id_aviso, status, nota)
    db.registrar('aviso %s' % cadastro.STATUS_AVISO[status].lower(), a['protocolo'], categoria='aviso')
    flash('Aviso %s: %s.' % (a['protocolo'], cadastro.STATUS_AVISO[status]), 'ok')
    return redirect(url_for('equipe.avisos', status=request.form.get('voltar_status', 'abertos')) + '#aviso-%d' % id_aviso)


# ------------------------------------------------------------------------------------------- dados públicos
@bp.get('/dados')
@seguranca.so_equipe
def dados():
    b = base()
    oficiais_sem_predio = [l for l in b.locais.values() if l.tipo == 'ponto']
    sem_nome = sorted([l for l in b.locais.values() if l.sem_nome and l.tipo == 'predio'], key=lambda l: -l.area_m2)
    import indicadores
    lista_oficial = db.todos('SELECT * FROM bloco_oficial ORDER BY codigo')
    return render_template('equipe/dados.html', coleta=current_app.extensions['coleta'].copia(), status=b.status_coleta,
                           oficiais_sem_predio=oficiais_sem_predio, sem_nome=sem_nome, resumo=((b.osm or {}).get('resumo') or {}),
                           lista_oficial=lista_oficial, k1=indicadores.k1(b))


@bp.post('/dados/atualizar')
@seguranca.so_equipe
def dados_atualizar():
    partes = [p for p in request.form.getlist('parte') if p in coletar.ARQUIVOS] or list(coletar.ARQUIVOS)
    if current_app.config.get('AMBIENTE') == 'demonstracao':
        # a demonstração usa a cópia dos extratos do pacote e não pede nada aos sites da UFAC nem ao OSM
        flash('Na demonstração a coleta fica desligada: os dados públicos são a cópia que veio no pacote.', 'aviso')
        return redirect(url_for('equipe.dados'))
    if current_app.extensions['coleta'].iniciar(partes):
        db.registrar('coleta iniciada', ', '.join(partes), categoria='dados')
        flash('Coleta iniciada. Pode levar alguns minutos (a UFAC recebe no máximo 1 pedido por segundo).', 'ok')
    else:
        flash('Já existe uma coleta em andamento.', 'erro')
    return redirect(url_for('equipe.dados') + '#andamento')


@bp.get('/dados/andamento.json')
@seguranca.so_equipe
def dados_andamento():
    return jsonify(current_app.extensions['coleta'].copia())


@bp.post('/dados/mapa-oficial')
@seguranca.so_equipe
def dados_mapa_oficial():
    arq = request.files.get('arquivo')
    if not arq or not arq.filename:
        flash('Escolha o arquivo .html salvo da página do mapa oficial.', 'erro')
        return redirect(url_for('equipe.dados') + '#mapa-oficial')
    nome = re.sub(r'[^A-Za-z0-9._ -]', '_', arq.filename)[:80]
    if not nome.lower().endswith(('.html', '.htm')):
        flash('O arquivo precisa ser .html ou .htm.', 'erro')
        return redirect(url_for('equipe.dados') + '#mapa-oficial')
    html = arq.read().decode('utf-8', errors='replace')
    try:
        n = coletar.importar_mapa_oficial(html, nome, pasta=current_app.config['DATA_DIR'])
    except ErroColeta as erro:
        flash(str(erro), 'erro')
        return redirect(url_for('equipe.dados') + '#mapa-oficial')
    current_app.extensions['repositorio'].recarregar()
    import ocupacao
    ocupacao.sincronizar_nurca(base())
    db.registrar('mapa oficial importado', '%s (%d pontos)' % (nome, n), categoria='dados')
    flash('%d pontos do mapa oficial importados.' % n, 'ok')
    return redirect(url_for('equipe.dados') + '#mapa-oficial')


@bp.post('/dados/blocos-oficiais')
@seguranca.so_equipe
def dados_blocos_oficiais():
    """Lista oficial de blocos enviada pela PREFCAM (CSV: codigo;nome;centro;observacao). Base do K1 do doc 09.
    Substitui a lista anterior. Quando houver um sistema da PREFCAM com exportação, é este o ponto de importação."""
    arq = request.files.get('arquivo')
    if not arq or not arq.filename or not arq.filename.lower().endswith(('.csv', '.txt')):
        flash('Escolha o arquivo CSV da lista oficial (codigo;nome;centro;observacao).', 'erro')
        return redirect(url_for('equipe.dados') + '#lista-oficial')
    bruto = arq.read()
    try:
        conteudo = bruto.decode('utf-8').lstrip('\ufeff')
    except UnicodeDecodeError:
        conteudo = bruto.decode('latin-1')
    sep = ';' if conteudo[:2000].count(';') >= conteudo[:2000].count(',') else ','
    leitor = csv.DictReader(io.StringIO(conteudo), delimiter=sep)
    leitor.fieldnames = [(c or '').strip().lower() for c in (leitor.fieldnames or [])]
    if 'codigo' not in leitor.fieldnames:
        flash('O arquivo precisa da coluna "codigo" (ex.: A06).', 'erro')
        return redirect(url_for('equipe.dados') + '#lista-oficial')
    linhas, ruins = {}, []
    for n, l in enumerate(leitor, start=2):
        cod = (l.get('codigo') or '').strip().upper().replace('-', '').replace(' ', '')
        m = re.fullmatch(r'([A-Z])(\d{1,2})', cod)
        if not m:
            if cod:
                ruins.append('linha %d (%s)' % (n, cod[:10]))
            continue
        cod = '%s%02d' % (m.group(1), int(m.group(2)))
        linhas[cod] = (cod, ' '.join((l.get('nome') or '').split())[:120], ' '.join((l.get('centro') or '').split())[:40],
                       ' '.join((l.get('observacao') or '').split())[:200], 'lista oficial da PREFCAM (%s)' % re.sub(r'[^A-Za-z0-9._ -]', '_', arq.filename)[:60],
                       db.agora_iso())
    if not linhas:
        flash('Nenhum código de bloco válido no arquivo.', 'erro')
        return redirect(url_for('equipe.dados') + '#lista-oficial')
    con = db.obter()
    with con:
        con.execute('DELETE FROM bloco_oficial')
        con.executemany('INSERT INTO bloco_oficial (codigo, nome, centro, observacao, fonte, importado_em) VALUES (?, ?, ?, ?, ?, ?)', list(linhas.values()))
    db.registrar('lista oficial de blocos importada', '%d blocos' % len(linhas), categoria='dados')
    flash('%d blocos da lista oficial importados.%s' % (len(linhas), (' Códigos não reconhecidos: %s.' % ', '.join(ruins[:5])) if ruins else ''), 'ok')
    return redirect(url_for('equipe.dados') + '#lista-oficial')


# ------------------------------------------------------------------------------------------- configurações
@bp.route('/config', methods=['GET', 'POST'])
@seguranca.requer('admin')
def configuracoes():
    erro = ''
    if request.method == 'POST':
        url = (request.form.get('base_url') or '').strip().rstrip('/')
        if url and not re.fullmatch(r'https?://[A-Za-z0-9.\-]+(:\d+)?(/[A-Za-z0-9._~\-/]*)?', url):
            erro = 'Use um endereço completo, começando com https:// e sem espaços.'
        else:
            db.gravar_config('base_url', url)
            db.registrar('endereço dos QR codes', url or '(usar o padrão)', categoria='config')
            flash('Configuração salva.', 'ok')
            return redirect(url_for('equipe.configuracoes'))
    return render_template('equipe/config.html', erro=erro, base_url_db=db.ler_config('base_url'),
                           base_url_env=current_app.config.get('BASE_URL', ''), base_url_atual=base_url())
