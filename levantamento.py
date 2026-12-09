"""Levantamento em campo no celular: a equipe visita o bloco, confirma em qual prédio do mapa ele fica, confere o prédio
(acessibilidade, andares) e passa sala por sala (código da porta, andar, capacidade, recursos, acessibilidade e o ponto
da porta pelo GPS). Cada sala salva ganha a data da conferência e alimenta K2, K3 e K4 (doc 09).

Os 13 blocos do NURCA sem prédio no mapa aparecem no topo, marcados "a conferir no local".
"""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

import auditoria
import cadastro
import config
import db
import seguranca

bp = Blueprint('levantamento', __name__, url_prefix='/equipe/levantamento')


def base():
    return current_app.extensions['repositorio'].atual()


def _grupos(b):
    """Blocos do NURCA (com as salas deles) e prédios do mapa com espaços criados pela equipe."""
    vinc = cadastro.vinculos()
    salas = cadastro.salas(b, incluir_ocultas=False)
    grupos = []
    for k, bl in b.blocos_nurca.items():
        loc, como, confirmado = cadastro.local_do_bloco(b, k, vinc)
        lista = [s for s in salas if s['origem'] == 'nurca' and s['bloco_nurca'] == k]
        grupos.append({'chave': 'nurca:' + k, 'nome': bl['nome'], 'local': loc, 'como': como, 'confirmado': confirmado,
                       'decidido': k in vinc, 'salas': lista, 'ccet': any(s['ccet'] for s in lista), 'nurca': k,
                       'completas': sum(1 for s in lista if not s['faltando'])})
    outros = {}
    for s in salas:
        if s['origem'] != 'nurca' and s['local'] is not None:
            outros.setdefault(s['local'].chave, []).append(s)
    for chave, lista in outros.items():
        l = b.local(chave)
        grupos.append({'chave': 'local:' + chave, 'nome': l.nome, 'local': l, 'como': 'espaços cadastrados pela equipe ou pelas páginas dos cursos',
                       'confirmado': True, 'decidido': True, 'salas': lista, 'ccet': any(s['ccet'] for s in lista), 'nurca': '',
                       'completas': sum(1 for s in lista if not s['faltando'])})
    grupos.sort(key=lambda g: (g['local'] is not None and g['confirmado'], not g['ccet'], g['nome']))
    return grupos


@bp.get('/')
@seguranca.so_equipe
def inicio():
    b = base()
    grupos = _grupos(b)
    sem_predio = [g for g in grupos if g['local'] is None]
    return render_template('levantamento/inicio.html', grupos=grupos, sem_predio=sem_predio, hoje=config.hoje())


def _grupo(b, chave):
    return next((g for g in _grupos(b) if g['chave'] == chave), None)


@bp.get('/bloco/<path:chave>')
@seguranca.so_equipe
def bloco(chave):
    b = base()
    g = _grupo(b, chave)
    if g is None:
        abort(404)
    candidatos = [l for l in b.locais_ordenados() if l.tipo in ('predio', 'area', 'ponto')]
    cad = cadastro.bloco(g['local'].chave) if g['local'] is not None else None
    return render_template('levantamento/bloco.html', g=g, candidatos=candidatos, cad=cad, hoje=config.hoje())


@bp.post('/bloco/<path:chave>/predio')
@seguranca.so_equipe
def confirmar_predio(chave):
    """Confirma, troca ou marca 'sem prédio no mapa' para um bloco do NURCA, a partir da visita."""
    b = base()
    g = _grupo(b, chave)
    if g is None or not g['nurca']:
        abort(404)
    escolha = request.form.get('local_chave', '')
    if escolha == '_confirmar' and g['local'] is not None:
        alvo = g['local'].chave
    elif escolha == '_nenhum':
        alvo = ''
    elif escolha and b.local(escolha) is not None:
        alvo = b.local(escolha).chave
    else:
        flash('Escolha o prédio do mapa onde fica o bloco.', 'erro')
        return redirect(url_for('levantamento.bloco', chave=chave))
    db.executar('INSERT INTO vinculo_bloco (bloco_nurca, local_chave, confirmado_em) VALUES (?, ?, ?) '
                'ON CONFLICT (bloco_nurca) DO UPDATE SET local_chave = excluded.local_chave, confirmado_em = excluded.confirmado_em',
                (g['nurca'], alvo, db.agora_iso()))
    destino = b.local(alvo).nome if alvo else 'sem prédio no mapa'
    auditoria.registrar('bloco conferido em campo', '%s -> %s' % (g['nome'], destino), categoria='levantamento')
    flash('%s: %s (conferido em campo).' % (g['nome'], destino), 'ok')
    return redirect(url_for('levantamento.bloco', chave=chave))


@bp.post('/bloco/<path:chave>/acessibilidade')
@seguranca.so_equipe
def acessibilidade_predio(chave):
    b = base()
    g = _grupo(b, chave)
    if g is None or g['local'] is None:
        abort(404)
    atual = cadastro.bloco(g['local'].chave)
    dados = {k: atual.get(k) for k in ('codigo', 'centro', 'responsavel_atualizacao', 'observacoes', 'andares')}
    dados['acessibilidade'] = dict(atual.get('acessibilidade') or {})
    for item in cadastro.ACESSIBILIDADE_BLOCO:
        v = request.form.get('acess_' + item, '')
        if v in ('sim', 'nao'):
            dados['acessibilidade'][item] = v == 'sim'
        elif v == 'nl':
            dados['acessibilidade'].pop(item, None)
    andares = (request.form.get('andares') or '').strip()
    if andares.isdigit() and 1 <= int(andares) <= 20:
        dados['andares'] = int(andares)
    dados['ultima_verificacao'] = config.hoje().isoformat()
    cadastro.gravar_bloco(g['local'].chave, dados)
    auditoria.registrar('prédio conferido em campo', g['local'].nome, categoria='levantamento')
    flash('Prédio %s conferido hoje.' % g['local'].nome, 'ok')
    return redirect(url_for('levantamento.bloco', chave=chave) + '#salas')


@bp.route('/sala/<chave>', methods=['GET', 'POST'])
@seguranca.so_equipe
def sala(chave):
    b = base()
    s = cadastro.sala(b, chave)
    if s is None:
        abort(404)
    grupo_chave = ('nurca:' + s['bloco_nurca']) if s['origem'] == 'nurca' else ('local:' + s['local'].chave if s['local'] is not None else '')
    erros = {}
    if request.method == 'POST':
        f = request.form
        dados = {k: s.get(k) for k in ('codigo', 'nome', 'tipo', 'andar', 'capacidade', 'area_m2', 'setor_responsavel',
                                       'horario_funcionamento', 'visibilidade', 'observacoes')}
        dados['local_chave'] = s.get('local_chave_equipe', '')
        dados['bloco_texto'] = s.get('bloco_texto', '')
        dados['fonte'] = 'levantamento em campo em %s' % config.hoje().strftime('%d/%m/%Y')
        dados['ultima_verificacao'] = config.hoje().isoformat()
        codigo = ' '.join((f.get('codigo') or '').split())[:30]
        import re
        if codigo and not re.fullmatch(r'[A-Za-z0-9 .\-/]+', codigo):
            erros['codigo'] = 'Use letras, números, espaço, ponto, hífen ou barra.'
        dados['codigo'] = codigo
        andar = f.get('andar', '')
        dados['andar'] = int(andar) if andar.isdigit() and int(andar) <= 20 else s.get('andar')
        cap = (f.get('capacidade') or '').strip()
        if cap:
            if cap.isdigit() and 1 <= int(cap) <= 2000:
                dados['capacidade'] = int(cap)
            else:
                erros['capacidade'] = 'Conte os lugares sentados (1 a 2000).'
        elif TIPOS_COM_CAPACIDADE(s):
            dados['capacidade'] = s.get('capacidade')
        dados['recursos'] = [r for r in cadastro.RECURSOS if f.get('recurso_' + r)]
        dados['acessibilidade'] = dict(s.get('acessibilidade') or {})
        for item in cadastro.ACESSIBILIDADE_SALA:
            v = f.get('acess_' + item, '')
            if v in ('sim', 'nao'):
                dados['acessibilidade'][item] = v == 'sim'
            elif v == 'nl':
                dados['acessibilidade'].pop(item, None)
        for campo in ('setor_responsavel', 'horario_funcionamento'):
            valor = ' '.join((f.get(campo) or '').split())[:120]
            if valor:
                dados[campo] = valor
        obs = (f.get('observacoes') or '').strip()
        if obs:
            dados['observacoes'] = obs[:1000]
        lon, lat = f.get('porta_lon', ''), f.get('porta_lat', '')
        porta = None
        if lon and lat:
            try:
                porta = (float(lon), float(lat))
            except ValueError:
                porta = None
            if porta and not (-75 <= porta[0] <= -65 and -12 <= porta[1] <= -7):
                erros['porta'] = 'A posição recebida está fora do Acre. Tente de novo perto da porta.'
                porta = None
        if not erros:
            cadastro.gravar_sala(chave, s['origem'], dados)
            extras = {'levantado_por': auditoria.quem()[1][:120]}
            if porta:
                extras.update({'porta_lon': round(porta[0], 6), 'porta_lat': round(porta[1], 6)})
            db.executar('UPDATE sala SET %s WHERE chave = ?' % ', '.join('%s = ?' % k for k in extras), list(extras.values()) + [chave])
            auditoria.registrar('sala conferida em campo', '%s (%s)%s' % (s['nome'], chave, ' com ponto da porta' if porta else ''),
                                categoria='levantamento')
            proxima = _proxima(b, grupo_chave, chave)
            flash('%s conferida.' % s['nome'], 'ok')
            if f.get('seguir') == '1' and proxima:
                return redirect(url_for('levantamento.sala', chave=proxima))
            return redirect(url_for('levantamento.bloco', chave=grupo_chave) + '#salas' if grupo_chave else url_for('levantamento.inicio'))
    linha = db.um('SELECT porta_lon, porta_lat FROM sala WHERE chave = ?', (chave,))
    return render_template('levantamento/sala.html', s=s, erros=erros, grupo_chave=grupo_chave, porta=linha,
                           proxima=_proxima(b, grupo_chave, chave))


def TIPOS_COM_CAPACIDADE(s):
    return cadastro.TIPOS.get(s['tipo'], {}).get('capacidade', False)


def _proxima(b, grupo_chave, atual):
    g = _grupo(b, grupo_chave) if grupo_chave else None
    if not g:
        return None
    chaves = [s['chave'] for s in g['salas']]
    if atual not in chaves:
        return None
    resto = chaves[chaves.index(atual) + 1:] + chaves[:chaves.index(atual)]
    pendentes = [c for c in resto if next(s for s in g['salas'] if s['chave'] == c)['faltando']]
    return pendentes[0] if pendentes else None
