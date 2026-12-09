"""Páginas públicas: mapa, busca, prédio, sala (a página do QR da porta), rotas, dados abertos e aviso de erro."""
import csv
import io
import json
import re

from flask import Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for

import busca
import cadastro
import config
import geo
import seguranca
from base import AMENITY, CATEGORIAS, TIPOS_PONTO

bp = Blueprint('publico', __name__)
RE_EMAIL = re.compile(r'^[^@\s]{1,64}@[^@\s]+\.[a-z]{2,}$', re.I)
RE_DADO_PESSOAL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b|\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b')


def base():
    return current_app.extensions['repositorio'].atual()


# ------------------------------------------------------------------------------------------- índice de busca
def itens_busca(b):
    itens = []
    vinc = cadastro.vinculos()
    ocultos = cadastro.locais_ocultos()
    nomes_nurca = {}
    for chave, bl in b.blocos_nurca.items():
        loc, _, _ = cadastro.local_do_bloco(b, chave, vinc)
        if loc is not None:
            nomes_nurca.setdefault(loc.chave, []).extend(bl.get('nomes') or [bl['nome']])
    blocos = cadastro.blocos_cadastrados()
    for l in b.locais.values():
        if l.chave in ocultos:
            continue
        if l.sem_nome and l.chave not in nomes_nurca and not blocos.get(l.chave, {}).get('codigo'):
            continue
        codigo = cadastro.codigo_local(b, l, blocos)
        extras = l.nomes() + nomes_nurca.get(l.chave, []) + [p.get('conteudo', '') for p in l.oficiais]
        amen = l.tags.get('amenity')
        if amen in AMENITY:
            extras.append(AMENITY[amen][1])
        if l.tipo == 'estacionamento':
            extras.append('estacionamento parking')
        sub = [base_categoria(l)]
        if codigo and codigo not in l.nome:
            sub.insert(0, 'Bloco %s' % codigo)
        if nomes_nurca.get(l.chave):
            sub.append('NURCA: %s' % ', '.join(sorted(set(nomes_nurca[l.chave]))))
        itens.append(busca.Item('local', l.chave, l.nome, ' · '.join(sub), url_for('publico.local', chave=l.chave),
                                codigo=codigo, textos=extras, icone=icone_local(l)))
    for s in cadastro.salas(b, so_publicas=True):
        onde = s['local'].nome if s['local'] is not None else (s['bloco_nome'] or 'prédio não localizado no mapa')
        sub = '%s · %s' % (onde, cadastro.andar_nome(s['andar']) if s['andar'] is not None else cadastro.TIPOS.get(s['tipo'], {}).get('nome', ''))
        textos = [s['bloco_nome'], s.get('bloco_texto', ''), s['codigo'], 'sala %s' % s.get('numero', '')] + s['cursos']
        if s['local'] is not None:
            textos += [s['local'].nome, s['local'].codigo]
        itens.append(busca.Item('sala', s['chave'], s['titulo'], sub, url_for('publico.sala', chave=s['chave']),
                                codigo=s['codigo'], textos=textos, icone=cadastro.TIPOS.get(s['tipo'], {}).get('icone', 'door-open')))
    for p in b.pontos:
        nome = p.get('nome') or TIPOS_PONTO.get(p['tipo'], 'Ponto')
        perto = local_mais_perto(b, p['lonlat'])
        sub = 'Perto de %s' % perto.nome if perto else 'Ponto do OpenStreetMap'
        itens.append(busca.Item('ponto', p['osm'], nome, sub, url_for('publico.mapa', ponto=p['osm']),
                                textos=[TIPOS_PONTO.get(p['tipo'], '')], icone='bus' if p['tipo'] == 'parada' else 'map-pin',
                                extra={'lonlat': p['lonlat']}))
    # expansão 05/12/2026: outros pacotes registram itens extras em app.extensions['busca_extra'] (pacote A: pontos do
    # campus, estacionamentos e laboratórios). Cada função recebe a base e devolve uma lista de busca.Item.
    for extra in current_app.extensions.get('busca_extra', ()):
        itens.extend(extra(b))
    return itens


def base_categoria(l):
    if l.tipo == 'ponto':
        return 'Ponto do mapa oficial'
    if l.tipo == 'estacionamento':
        return 'Estacionamento'
    cat = l.categoria
    return CATEGORIAS.get(cat, 'Prédio') if cat != 'outro' else ('Área' if l.tipo == 'area' else 'Prédio')


def icone_local(l):
    return {'estacionamento': 'square-parking', 'alimentacao': 'utensils', 'biblioteca': 'library-big', 'cultura': 'theater',
            'administracao': 'landmark', 'ensino': 'school', 'convivencia': 'trees'}.get(l.categoria, 'building-2')


def local_mais_perto(b, ponto, so_com_nome=True):
    melhor, dist = None, None
    for l in b.locais.values():
        if so_com_nome and l.sem_nome:
            continue
        d = geo.distancia(ponto, l.centro)
        if dist is None or d < dist:
            melhor, dist = l, d
    return melhor


# ------------------------------------------------------------------------------------------- contagem de QR
def contar_qr(alvo_tipo, chave):
    codigo = (request.args.get('qr') or '').strip().upper()
    if not re.fullmatch(r'Q\d{4,6}', codigo):
        return False
    marca = '%s:%s' % (codigo, config.hoje().isoformat())
    lidos = session.get('qr_lidos', [])
    if marca in lidos:
        return True
    if cadastro.contar_leitura(codigo, alvo_tipo, chave):
        session['qr_lidos'] = (lidos + [marca])[-20:]
        return True
    return False


# ------------------------------------------------------------------------------------------- páginas
@bp.get('/')
def mapa():
    b = base()
    q = request.args.get('q', '').strip()
    resultados = busca.buscar(itens_busca(b), q, limite=12) if q else []
    destaque = request.args.get('local', '')
    contagem = {}
    for l in b.locais.values():
        if not l.sem_nome:
            contagem[l.categoria] = contagem.get(l.categoria, 0) + 1
    return render_template('publico/mapa.html', q=q, resultados=resultados, destaque=destaque,
                           ponto=request.args.get('ponto', ''), contagem=contagem)


@bp.get('/buscar')
def buscar():
    q = request.args.get('q', '').strip()[:120]
    tipo = request.args.get('tipo', '')
    tipo = tipo if tipo in ('local', 'sala', 'ponto') else None
    resultados = busca.buscar(itens_busca(base()), q, tipo=tipo, limite=60) if q else []
    return render_template('publico/buscar.html', q=q, tipo=tipo, resultados=resultados)


@bp.get('/api/busca')
def api_busca():
    q = request.args.get('q', '').strip()[:120]
    resultados = busca.buscar(itens_busca(base()), q, limite=10) if len(q) >= 2 else []
    return jsonify({'consulta': q, 'resultados': [r.como_dict() for r in resultados]})


def mapa_publico(b):
    """GeoJSON do mapa sem os lugares da lista de exclusões."""
    dados = dict(b.mapa())
    ocultos = cadastro.locais_ocultos()
    if ocultos:
        for camada in ('predios', 'estacionamentos', 'pontos'):
            fc = dados[camada]
            dados[camada] = dict(fc, features=[f for f in fc['features'] if f['properties'].get('chave') not in ocultos])
        dados['rotulos'] = [r for r in dados['rotulos'] if r['chave'] not in ocultos]
    dados['com_salas'] = sorted({s['local'].chave for s in cadastro.salas(b, so_publicas=True) if s['local'] is not None})
    dados['portas'] = [{'chave': s['chave'], 'local': s['local'].chave, 'lonlat': list(s['porta'])}
                       for s in cadastro.salas(b, so_publicas=True) if s.get('porta') and s['local'] is not None]
    return dados


@bp.get('/api/mapa.json')
def api_mapa():
    resp = jsonify(mapa_publico(base()))
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.get('/lugares')
def lugares():
    b = base()
    cat = request.args.get('categoria', '')
    blocos = cadastro.blocos_cadastrados()
    lista = []
    com_salas = {}
    for s in cadastro.salas(b, so_publicas=True):
        if s['local'] is not None:
            com_salas[s['local'].chave] = com_salas.get(s['local'].chave, 0) + 1
    ocultos = cadastro.locais_ocultos()
    for l in b.locais_ordenados():
        if l.chave in ocultos or (l.sem_nome and not blocos.get(l.chave, {}).get('codigo')):
            continue
        if cat and l.categoria != cat:
            continue
        lista.append(l)
    sem_nome = sum(1 for l in b.locais.values() if l.sem_nome and l.tipo == 'predio')
    return render_template('publico/lugares.html', lista=lista, cat=cat, com_salas=com_salas, sem_nome=sem_nome,
                           categoria_nome=base_categoria, icone_local=icone_local, blocos=blocos)


@bp.get('/local/<chave>')
def local(chave):
    b = base()
    l = b.local(chave)
    if l is None or l.chave in cadastro.locais_ocultos():
        abort(404)
    if l.chave != chave:
        return redirect(url_for('publico.local', chave=l.chave, **request.args), code=301)
    pelo_qr = contar_qr('local', l.chave)
    vinc = cadastro.vinculos()
    nurca = []
    for k, bl in b.blocos_nurca.items():
        loc, como, confirmado = cadastro.local_do_bloco(b, k, vinc)
        if loc is not None and loc.chave == l.chave:
            nurca.append({'bloco': bl, 'como': como, 'confirmado': confirmado})
    salas = cadastro.salas_do_local(b, l.chave)
    andares = {}
    for s in salas:
        andares.setdefault(s['andar'], []).append(s)
    return render_template('publico/local.html', l=l, salas=salas, andares=sorted(andares.items(), key=lambda x: (x[0] is None, x[0] or 0)),
                           nurca=nurca, bloco=cadastro.bloco(l.chave), codigo=cadastro.codigo_local(b, l),
                           pelo_qr=pelo_qr, categoria=base_categoria(l), tipos_aviso=avisos_para('local'))


@bp.get('/sala/<chave>')
def sala(chave):
    b = base()
    s = cadastro.sala(b, chave)
    if s is None or not s['publica']:
        abort(404)
    pelo_qr = contar_qr('sala', s['chave'])
    bloco = cadastro.bloco(s['local'].chave) if s['local'] is not None else None
    import ocupacao
    return render_template('publico/sala.html', s=s, pelo_qr=pelo_qr, bloco=bloco, tipos_aviso=avisos_para('sala'),
                           nurca=(b.ufac or {}).get('nurca') or {}, agora_plano=ocupacao.agora_da_sala(s['chave'], b),
                           piloto=ocupacao.situacao_publica(s['chave']), FAIXAS=ocupacao.FAIXAS)


@bp.get('/q/<codigo>')
def qr_curto(codigo):
    """Endereço curto impresso no QR code da porta. Leva à página da sala ou do prédio para onde o QR aponta."""
    codigo = (codigo or '').strip().upper()
    q = cadastro.qr_por_codigo(codigo) if re.fullmatch(r'Q\d{4,6}', codigo) else None

    def sem_destino():
        return render_template('erro.html', codigo=404, titulo='QR code sem destino',
                               mensagem='O QR code %s não está ligado a nenhuma sala ou prédio agora. Procure o lugar no mapa '
                                        'e, se puder, avise a equipe pelo "Informar erro" da página do prédio.' % codigo[:12]), 404

    if q is None or q['status'] == 'removido':
        return sem_destino()
    b = base()
    if q['alvo_tipo'] == 'sala':
        s = cadastro.sala(b, q['alvo_chave'])
        if s is None or not s['publica']:
            return sem_destino()
        return redirect(url_for('publico.sala', chave=s['chave'], qr=codigo))
    l = b.local(q['alvo_chave'])
    if l is None:
        return sem_destino()
    return redirect(url_for('publico.local', chave=l.chave, qr=codigo))


def avisos_para(tipo):
    itens = dict(cadastro.TIPOS_AVISO)
    if tipo == 'local':
        for k in ('capacidade', 'recursos', 'uso'):
            itens.pop(k, None)
    return itens


# ------------------------------------------------------------------------------------------- rotas a pé
def opcoes_rota(b):
    """Locais para os campos de partida e chegada, com as paradas de ônibus do OSM."""
    blocos = cadastro.blocos_cadastrados()
    ocultos = cadastro.locais_ocultos()
    locais = [l for l in b.locais_ordenados() if l.chave not in ocultos and (not l.sem_nome or blocos.get(l.chave, {}).get('codigo'))]
    paradas = []
    for p in b.pontos:
        if p['tipo'] == 'parada':
            perto = local_mais_perto(b, p['lonlat'])
            paradas.append({'valor': 'ponto:%s' % p['osm'], 'nome': 'Parada de ônibus perto de %s' % (perto.nome if perto else 'campus')})
    return locais, paradas


def resolver_ponto(b, valor):
    """'local:A06', 'sala:chave', 'ponto:node/1', 'gps:-9.95,-67.86' -> (pontos candidatos, nome, local, valor da lista).

    O último item é o valor como aparece na lista de opções (ex.: 'local:G01' vira 'local:w532317538')."""
    valor = (valor or '').strip()
    tipo, _, chave = valor.partition(':')
    if tipo == 'local':
        l = b.local(chave)
        if l is None or l.chave in cadastro.locais_ocultos():
            return None, '', None, valor
        return l.vertices, l.nome, l, 'local:' + l.chave
    if tipo == 'sala':
        s = cadastro.sala(b, chave)
        if s and s['publica'] and s['local'] is not None:
            # com o ponto da porta (levantamento em campo), a rota chega na porta; sem ele, no contorno do prédio
            pontos = [tuple(s['porta'])] if s.get('porta') else s['local'].vertices
            return pontos, '%s (%s)' % (s['titulo'], s['local'].nome), s['local'], valor
        return None, '', None, valor
    if tipo == 'ponto':
        p = next((x for x in b.pontos if x['osm'] == chave), None)
        return ([tuple(p['lonlat'])], TIPOS_PONTO.get(p['tipo'], 'Ponto'), None, valor) if p else (None, '', None, valor)
    if tipo == 'gps':
        try:
            lat, lon = [float(x) for x in chave.split(',')]
        except ValueError:
            return None, '', None, valor
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None, '', None, valor
        return [(lon, lat)], 'Sua localização', None, valor
    return None, '', None, valor


@bp.get('/rota')
def rota():
    b = base()
    de, para = request.args.get('de', ''), request.args.get('para', '')
    sem_escadas = request.args.get('sem_escadas') == '1'
    locais, paradas = opcoes_rota(b)
    resultado, erro = None, ''
    nome_de = nome_para = ''
    local_para = None
    if de and para:
        if seguranca.LIMITE_ROTAS.estourou(seguranca.ip_cliente()):
            erro = 'Muitos pedidos de rota em pouco tempo. Espere um minuto.'
        else:
            seguranca.LIMITE_ROTAS.contar(seguranca.ip_cliente())
            pts_de, nome_de, local_de, de = resolver_ponto(b, de)
            pts_para, nome_para, local_para, para = resolver_ponto(b, para)
            if not pts_de or not pts_para:
                erro = 'Escolha a partida e a chegada na lista.'
            elif de == para or (local_de is not None and local_de is local_para):
                erro = 'A partida e a chegada ficam no mesmo prédio.'
            else:
                resultado = b.grafo.rota(pts_de, pts_para, acessivel=sem_escadas)
                if resultado.get('erro'):
                    erro, resultado = resultado['erro'], None
    elif para and not de:
        _, nome_para, local_para, para = resolver_ponto(b, para)
    destino_externo = None
    if local_para is not None:
        c = local_para.centro
        destino_externo = {
            'google': 'https://www.google.com/maps/dir/?api=1&destination=%.6f,%.6f&travelmode=walking' % (c[1], c[0]),
            'osm': 'https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route=%%3B%.6f%%2C%.6f#map=18/%.6f/%.6f' % (c[1], c[0], c[1], c[0]),
            'geo': 'geo:%.6f,%.6f?q=%.6f,%.6f' % (c[1], c[0], c[1], c[0]),
        }
    resumo_osm = ((b.osm or {}).get('resumo') or {})
    import db
    conferidas = []
    if resultado and not de.startswith('gps:'):
        conferidas = db.todos('SELECT * FROM rota_conferida WHERE de = ? AND para = ? AND sem_escadas = ? ORDER BY data DESC LIMIT 3',
                              (de, para, 1 if sem_escadas else 0))
    return render_template('publico/rota.html', de=de, para=para, sem_escadas=sem_escadas, locais=locais, paradas=paradas,
                           resultado=resultado, erro=erro, nome_de=nome_de, nome_para=nome_para, externo=destino_externo,
                           resumo_osm=resumo_osm, local_para=local_para, conferidas=conferidas, hoje=config.hoje().isoformat())


# ------------------------------------------------------------------------------------------- aviso de erro
@bp.post('/avisar')
def avisar():
    b = base()
    alvo = request.form.get('alvo', '')
    alvo_tipo, _, chave = alvo.partition(':')
    if alvo_tipo == 'sala':
        s = cadastro.sala(b, chave)
        if not s or not s['publica']:
            abort(404)
        nome, volta = s['titulo'], url_for('publico.sala', chave=chave)
    elif alvo_tipo == 'local':
        l = b.local(chave)
        if l is None:
            abort(404)
        nome, volta = l.nome, url_for('publico.local', chave=l.chave)
    else:
        abort(400)
    if request.form.get('site'):        # campo isca: robôs preenchem, pessoas não veem
        return redirect(volta)
    tipo = request.form.get('tipo', '')
    descricao = ' '.join((request.form.get('descricao') or '').split())
    contato = (request.form.get('contato') or '').strip()
    erros = {}
    if tipo not in cadastro.TIPOS_AVISO:
        erros['tipo'] = 'Escolha o que está diferente.'
    if len(descricao) < 10:
        erros['descricao'] = 'Conte em uma frase o que você viu (pelo menos 10 caracteres).'
    elif len(descricao) > 600:
        erros['descricao'] = 'Use no máximo 600 caracteres.'
    elif RE_DADO_PESSOAL.search(descricao):
        erros['descricao'] = 'Tire e-mails, telefones ou CPF do texto. Se quiser resposta, use o campo de e-mail.'
    if contato and (len(contato) > 120 or not RE_EMAIL.match(contato)):
        erros['contato'] = 'Confira o e-mail ou deixe o campo em branco.'
    if erros:
        session['aviso_form'] = {'erros': erros, 'tipo': tipo, 'descricao': descricao, 'contato': contato}
        return redirect(volta + '#informar-erro')
    seguranca.limitar(seguranca.LIMITE_AVISOS)            # 5 por hora por IP; acima disso, página 429
    protocolo = cadastro.registrar_aviso(alvo_tipo, chave, nome, tipo, descricao, contato,
                                         pelo_qr=request.form.get('pelo_qr') == '1')
    import auditoria
    auditoria.registrar('aviso recebido', '%s sobre %s' % (protocolo, nome), categoria='aviso')
    cadastro.email_aviso_recebido(protocolo, contato, nome, endereco_publico() + volta)
    flash('Aviso %s recebido. Obrigado. A equipe confere em até %d dias.%s' % (
        protocolo, cadastro.DIAS_K7, ' Mandamos a confirmação para o seu e-mail.' if contato else ''), 'ok')
    return redirect(volta)


def endereco_publico():
    import db
    return (db.ler_config('base_url') or current_app.config.get('BASE_URL') or request.host_url).rstrip('/')


# ------------------------------------------------------------------------------------------- dados abertos
@bp.get('/dados')
def dados():
    b = base()
    salas = cadastro.salas(b, so_publicas=True)
    return render_template('publico/dados.html', n_salas=len(salas), n_ccet=sum(1 for s in salas if s['ccet']),
                           status=b.status_coleta)


def _csv(linhas, cabecalho, nome):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(cabecalho)
    w.writerows(linhas)
    resp = Response('\ufeff' + buf.getvalue(), mimetype='text/csv; charset=utf-8')
    resp.headers['Content-Disposition'] = 'attachment; filename="%s"' % nome
    return resp


def linhas_salas(salas):
    for s in salas:
        loc = s['local']
        yield [s['chave'], s['codigo'], s['nome'], cadastro.TIPOS.get(s['tipo'], {}).get('nome', s['tipo']),
               s['bloco_nome'], loc.chave if loc is not None else '', loc.nome if loc is not None else '',
               'sim' if s['local_confirmado'] else 'não', '' if s['andar'] is None else s['andar'],
               s['capacidade'] or '', ', '.join(cadastro.RECURSOS.get(r, r) for r in (s['recursos'] or [])),
               ' | '.join('%s %s: %s %s' % (u['turno'], u['horario'], u['curso'], u['periodo']) for u in s['uso']),
               'sim' if s['ccet'] else 'não', s['fonte'], s['fonte_url'], s['ultima_verificacao'] or '',
               '%.0f%%' % (s['preenchimento'] * 100)]


CABECALHO_SALAS = ['chave', 'codigo', 'nome', 'tipo', 'bloco_na_fonte', 'local_mapa', 'nome_local_mapa', 'local_conferido',
                   'andar', 'capacidade', 'recursos', 'uso_planejado', 'curso_do_ccet', 'fonte', 'fonte_url',
                   'ultima_verificacao', 'preenchimento']


@bp.get('/dados/salas.csv')
def dados_salas_csv():
    salas = cadastro.salas(base(), so_publicas=True)
    return _csv(linhas_salas(salas), CABECALHO_SALAS, 'mapa-ufac-salas-%s.csv' % config.hoje().isoformat())


@bp.get('/dados/locais.geojson')
def dados_locais_geojson():
    b = base()
    blocos = cadastro.blocos_cadastrados()
    feats = []
    por_local = {}
    for s in cadastro.salas(b, so_publicas=True):
        if s['local'] is not None:
            por_local.setdefault(s['local'].chave, []).append({'chave': s['chave'], 'nome': s['titulo'], 'andar': s['andar'],
                                                               'tipo': s['tipo'], 'capacidade': s['capacidade']})
    ocultos = cadastro.locais_ocultos()
    for l in b.locais_ordenados():
        if l.chave in ocultos:
            continue
        props = {'chave': l.chave, 'nome': l.nome, 'codigo': cadastro.codigo_local(b, l, blocos), 'tipo': l.tipo,
                 'osm': l.osm, 'nomes_mapa_oficial': [p['titulo'] for p in l.oficiais], 'salas': por_local.get(l.chave, [])}
        if l.aneis:
            g = {'type': 'MultiPolygon', 'coordinates': l.aneis}
        else:
            g = {'type': 'Point', 'coordinates': list(l.centro)}
        feats.append({'type': 'Feature', 'properties': props, 'geometry': g})
    corpo = {'type': 'FeatureCollection',
             'licenca': 'ODbL 1.0: contém dados do OpenStreetMap (© colaboradores do OpenStreetMap)',
             'gerado_em': config.agora().isoformat(timespec='seconds'), 'features': feats}
    resp = Response(json.dumps(corpo, ensure_ascii=False), mimetype='application/geo+json')
    resp.headers['Content-Disposition'] = 'attachment; filename="mapa-ufac-locais-%s.geojson"' % config.hoje().isoformat()
    return resp


@bp.get('/sobre')
def sobre():
    return render_template('publico/sobre.html')


# ------------------------------------------------------------------------------------------- dicionário de dados
def dicionario_campos():
    """Dicionário de dados de espaços (doc 10, seção 3): campos, valores permitidos e quem atualiza cada um."""
    tipos = ', '.join(t['nome'] for t in cadastro.TIPOS.values())
    recursos = ', '.join(cadastro.RECURSOS.values())
    acess_sala = '; '.join(cadastro.ACESSIBILIDADE_SALA.values())
    acess_bloco = ', '.join(cadastro.ACESSIBILIDADE_BLOCO.values())
    return [
        ('bloco', [
            ('codigo', 'Código do bloco usado pela PREFCAM', 'Letra e dois dígitos (ex.: A06)', 'OSM (ref ou nome), mapa oficial, comunicado da Reitoria ou F4', 'sim'),
            ('nome', 'Nome do prédio', 'Texto', 'OpenStreetMap (mapathons, F1)', 'sim'),
            ('centro', 'Centro acadêmico', 'CCET, CFCH, CCBN, CELA, CCSD, CCJSA, Administração central, Outro', 'F4', 'não'),
            ('osm_id e geometria', 'Contorno do prédio', 'Polígono do OpenStreetMap', 'OpenStreetMap (F1)', 'sim'),
            ('acessibilidade', 'Itens do prédio', acess_bloco + ': sim, não ou não levantado', 'Levantamento em campo (F1) com o 3.2 e o NAI', 'sim'),
            ('responsavel_atualizacao', 'Quem mantém o cadastro do prédio', 'Setor ou frente (sem dados pessoais)', 'F4', 'não'),
            ('ultima_verificacao', 'Data da última conferência no local', 'Data (AAAA-MM-DD), não futura', 'Levantamento em campo', 'sim (K4)'),
        ]),
        ('espaco', [
            ('codigo', 'Código da porta', 'Letras, números, espaço, ponto, hífen e barra (até 30)', 'Levantamento em campo ou cadastro da PREFCAM', 'sim'),
            ('nome', 'Nome do espaço', 'Texto (até 120)', 'NURCA, página do curso ou equipe', 'sim'),
            ('bloco_id', 'Prédio do mapa', 'Um prédio do mapa; ligação do bloco do NURCA conferida em campo', 'F1 e F4', 'sim'),
            ('andar', 'Andar', 'Térreo, 1º a 4º andar', 'NURCA ou levantamento em campo', 'sim'),
            ('tipo', 'Tipo', tipos, 'Equipe', 'sim'),
            ('capacidade', 'Lugares sentados', 'Número de 1 a 2000 (sala de aula, laboratório e auditório)', 'Levantamento em campo', 'sim'),
            ('area_m2', 'Área', 'Número em m² (planta da PREFCAM)', 'F4 com a planta', 'não'),
            ('recursos', 'Recursos', recursos, 'Levantamento em campo', 'sim'),
            ('acessibilidade', 'Acessibilidade do espaço', acess_sala + ': sim, não ou não levantado', 'Levantamento em campo', 'sim'),
            ('setor_responsavel', 'Setor responsável', 'Nome do setor (sem dados pessoais)', 'Página do curso ou F4', 'sim'),
            ('horario_funcionamento', 'Horário de funcionamento', 'Texto', 'Página do curso ou F4', 'sim'),
            ('geometria', 'Ponto da porta', 'Longitude e latitude do GPS do celular na porta', 'Levantamento em campo', 'não'),
            ('visibilidade', 'Visibilidade', 'Pública ou restrita (lista de exclusões)', 'F4 com a segurança do campus', 'sim'),
            ('fonte', 'De onde veio a informação', 'Texto (ex.: levantamento em campo em 05/12/2026)', 'Automático', 'sim'),
            ('ultima_verificacao', 'Data da última conferência no local', 'Data, não futura', 'Levantamento em campo', 'sim (K4)'),
        ]),
        ('ocupacao_planejada', [
            ('espaco_id, dia_semana, inicio, fim', 'Reserva de uma sala', 'Dia 0 (segunda) a 6, HH:MM', 'Distribuição do NURCA por turno ou grade em CSV', 'sim'),
            ('periodo_letivo', 'Semestre', 'AAAA.1 ou AAAA.2', 'NURCA/PROGRAD', 'sim'),
            ('origem', 'Fonte da reserva', 'nurca_turno ou grade_csv; sem nomes de estudantes ou docentes', 'Automático', 'sim'),
        ]),
        ('ocupacao_observada', [
            ('janela_inicio, janela_fim', 'Janela da contagem', 'Data e hora ISO 8601 (até 2 horas)', 'Contador do piloto', 'sim'),
            ('metodo', 'Método', ', '.join(_metodos()), 'F3', 'sim'),
            ('valor', 'Valor agregado', 'Número inteiro (contagem ou presença 0/1); nunca identificador', 'Contador do piloto', 'sim'),
            ('faixa', 'Faixa publicada', 'vazio, baixo, médio, alto (PIR: vazio ou em uso)', 'Automático', 'sim'),
        ]),
        ('qr_code', [
            ('codigo', 'Código impresso', 'Q0001, Q0002...', 'Automático', 'sim'),
            ('espaco_id', 'Destino', 'Sala ou prédio; pode mudar sem reimprimir', 'F2', 'sim'),
            ('status', 'Situação', ', '.join(cadastro.STATUS_QR.values()), 'F2', 'sim'),
            ('data_instalacao', 'Data da instalação', 'Data', 'F2', 'sim'),
        ]),
        ('correcao', [
            ('descricao', 'O que a pessoa viu', '10 a 600 caracteres, sem e-mail, telefone ou CPF', 'Público', 'sim'),
            ('status', 'Situação', ', '.join(cadastro.STATUS_AVISO.values()), 'Equipe', 'sim'),
            ('resolvida_em', 'Data de encerramento', 'Data', 'Automático', 'sim (K7)'),
            ('contato', 'E-mail para resposta', 'Opcional; apagado ao encerrar ou em %d dias' % current_app.config.get('AVISO_CONTATO_DIAS', 90), 'Público', 'não'),
        ]),
    ]


def _metodos():
    import ocupacao
    return list(ocupacao.METODOS.values())


@bp.get('/dados/dicionario')
def dicionario():
    import ocupacao
    aprov = ocupacao.ultima_aprovacao('dicionario')
    return render_template('publico/dicionario.html', entidades=dicionario_campos(), aprovacao=aprov)


@bp.get('/dados/dicionario.csv')
def dicionario_csv():
    linhas = [[ent, c[0], c[1], c[2], c[3], c[4]] for ent, campos in dicionario_campos() for c in campos]
    return _csv(linhas, ['entidade', 'campo', 'descricao', 'valores_permitidos', 'quem_atualiza', 'obrigatorio'], 'mapa-ufac-dicionario-de-dados.csv')


# ------------------------------------------------------------------------------------------- PWA, saúde e tiles
@bp.get('/sw.js')
def service_worker():
    """Service worker do PWA (escopo /): guarda as páginas públicas e o extrato do mapa para o sinal fraco."""
    caminho = current_app.static_folder + '/js/sw.js'
    with open(caminho, encoding='utf-8') as f:
        codigo = f.read().replace('__VERSAO__', '%s-%s' % (config.VERSAO, base().versao))
    resp = Response(codigo, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    resp.headers['Service-Worker-Allowed'] = '/'
    return resp


@bp.get('/offline')
def offline():
    return render_template('publico/offline.html')


@bp.get('/saude')
def saude():
    import operacao
    corpo, status = operacao.saude(current_app.config)
    resp = jsonify(corpo)
    resp.status_code = status
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.get('/tiles/<int:z>/<int:x>/<int:y>.png')
def tiles_locais(z, x, y):
    """Tiles próprios (TILE_DIR com a estrutura z/x/y.png), para TILE_URL=/tiles/{z}/{x}/{y}.png."""
    from flask import send_from_directory
    pasta = current_app.config.get('TILE_DIR')
    if not pasta or not (0 <= z <= 22):
        abort(404)
    resp = send_from_directory(pasta, '%d/%d/%d.png' % (z, x, y), max_age=7 * 86400)
    return resp
