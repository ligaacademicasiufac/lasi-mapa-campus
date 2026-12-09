"""Pacote B (Guia): plantas internas, rotas dentro do prédio, versões, permissões e QR code como âncora.

A planta usada aqui é a de demonstração (tests/test_interior_dados.py): desenho fictício sobre o contorno real do Bloco
A07 no OpenStreetMap, só no banco temporário de cada teste.
"""
import json
import math
import re
import sqlite3

import pytest

import cadastro
import db
import geo
import interior
import interior_grafo as ig
import migracoes
import test_interior_dados as demo
from conftest import CSRF, FORA, criar_conta, entrar

JSON = {'X-CSRF-Token': 'token-teste'}
PNG_10x20 = b'\x89PNG\r\n\x1a\n' + b'\x00\x00\x00\rIHDR' + (10).to_bytes(4, 'big') + (20).to_bytes(4, 'big') + b'\x08\x02\x00\x00\x00' + b'\x00' * 40


def _salvar(c, andar, elementos, esperado='', nota='teste', fonte=demo.FONTE):
    corpo = {'elementos': elementos, 'nota': nota, 'fonte': fonte, 'esperado': esperado}
    return c.post('/equipe/plantas/A07/%d/salvar' % andar, data=json.dumps(corpo), content_type='application/json', headers=JSON)


def _grafo_demo(qrs=('Q0001', 'Q0002', 'Q0003'), bloqueados=()):
    g = ig.Georef((geo.LON0, geo.LAT0), 0.0, 83.42, 21.09)
    return ig.GrafoPredio('A07', {0: (g, demo.terreo(qrs[0], qrs[1])), 1: (g, demo.primeiro(qrs[2]))}, bloqueados=bloqueados)


def _rota(gp, de, para, sem_escadas=False, inicio='', nome='Sala 5'):
    nos, _ = gp.rota(gp.no_do_elemento[de], [gp.no_do_elemento[para]], sem_escadas)
    cam = ig.caminho_interno(gp, nos)
    return nos, ig.instrucoes(cam, nome, inicio)


def _auditoria(app):
    with app.app_context():
        return [(r['categoria'], r['acao']) for r in db.todos('SELECT categoria, acao FROM auditoria ORDER BY id')]


# ============================================================================== geometria e rumos
def test_georef_ida_e_volta_e_rumos():
    g = ig.Georef((geo.LON0, geo.LAT0), 30.0, 50, 20)
    for x, y in ((0, 0), (10, 5), (50, 20), (-3, 7.5)):
        px, py = g.plano(g.lonlat(x, y))
        assert abs(px - x) < 0.01 and abs(py - y) < 0.01
    assert round(g.rumo(1, 0), 6) == 60.0          # eixo x da planta: 30 graus a partir do leste, no sentido anti-horário
    assert round(g.rumo(0, 1), 6) == 150.0         # y da planta aponta para baixo (para o sul girado)
    assert round(g.rumo(0, -1), 6) == 330.0
    dx, dy = g.direcao(g.rumo(3, 4))
    assert abs(dx - 0.6) < 1e-9 and abs(dy - 0.8) < 1e-9
    # a seta do norte desenhada na planta gira (no sentido horário da tela) o mesmo ângulo do quadro
    nx, ny = g.direcao(0.0)
    assert round(math.degrees(math.atan2(nx, -ny)), 6) == g.giro_norte == 30.0


def _retangulo_girado(largura, altura, graus, centro=(-67.865, -9.956)):
    c = geo.xy(centro)
    t = math.radians(graus)
    pts = []
    for x, y in ((-largura / 2, -altura / 2), (largura / 2, -altura / 2), (largura / 2, altura / 2), (-largura / 2, altura / 2)):
        pts.append(geo.lonlat((c[0] + x * math.cos(t) - y * math.sin(t), c[1] + x * math.sin(t) + y * math.cos(t))))
    return pts + [pts[0]]


@pytest.mark.parametrize('graus,esperado', [(20, 20), (-20, -20), (70, -20), (0.5, 0.0), (44, 44)])
def test_angulo_principal_do_contorno(graus, esperado):
    assert abs(ig.angulo_principal([_retangulo_girado(40, 12, graus)]) - esperado) <= 0.2


def test_quadro_novo_cobre_o_predio_com_margem_de_3_m():
    anel = _retangulo_girado(40, 12, 20)
    g = ig.Georef.do_contorno([anel])
    pts = [g.plano(p) for p in anel]
    assert abs(min(p[0] for p in pts) - 3) < 0.05 and abs(min(p[1] for p in pts) - 3) < 0.05
    assert abs(g.largura - 46) < 0.1 and abs(g.altura - 18) < 0.1     # 40 x 12 m mais 3 m de cada lado


def test_rumo_da_bussola_pela_formula_do_w3c():
    # celular em pé (beta = 90): alpha cresce no sentido anti-horário, então alpha 90 = câmera para o oeste
    assert round(ig.rumo_bussola(0, 90, 0), 6) == 0.0
    assert round(ig.rumo_bussola(90, 90, 0), 6) == 270.0
    assert round(ig.rumo_bussola(180, 90, 0), 6) == 180.0
    assert round(ig.rumo_bussola(270, 90, 0), 6) == 90.0
    assert round(ig.rumo_bussola(45, 90, 0), 6) == 315.0
    assert ig.angulo_relativo(10, 350) == 20 and ig.angulo_relativo(350, 10) == -20 and ig.angulo_relativo(180, 0) == 180
    assert ig.rumo_xy((0, 0), (1, 0)) == 90 and ig.rumo_xy((0, 0), (0, 1)) == 0 and ig.rumo_xy((0, 0), (-1, -1)) == 225


# ============================================================================== grafo e passos
def test_rota_com_escada_e_sem_escadas_pelo_elevador():
    gp = _grafo_demo()
    nos, passos = _rota(gp, (0, 'e1'), (1, 's5'))
    tipos = [gp.nos[n]['tipo'] for n in nos]
    assert 'escada' in tipos and 'elevador' not in tipos
    assert [p['texto'] for p in passos] == ['Entre e siga em frente', 'Vire à direita', 'Suba a escada até o 1º andar',
                                            'Saia da escada e siga pelo corredor', 'Chegou: Sala 5']
    assert [p['metros'] for p in passos] == [7, 9, 0, 7, 0]
    assert passos[2]['detalhe'] == 'a escada fica à esquerda' and passos[-1]['detalhe'] == 'fica à direita'
    assert [p['seta'] for p in passos] == ['frente', 'direita', 'subir', 'frente', 'chegada']
    nos, passos = _rota(gp, (0, 'e1'), (1, 's5'), sem_escadas=True)
    tipos = [gp.nos[n]['tipo'] for n in nos]
    assert 'elevador' in tipos and 'escada' not in tipos
    assert [p['texto'] for p in passos][2:4] == ['Pegue o elevador até o 1º andar', 'Saia do elevador e siga pelo corredor']


def test_passos_a_partir_do_qr_e_da_sala():
    gp = _grafo_demo()
    _, passos = _rota(gp, (0, 'q2'), (0, 'b1'), inicio='qr', nome='banheiro acessível')
    assert [p['texto'] for p in passos] == ['Com a placa às costas, vire à esquerda', 'Chegou: banheiro acessível']
    assert passos[0]['metros'] == 36
    _, passos = _rota(gp, (0, 's2'), (0, 's9'), nome='Coordenação (demonstração)')
    assert passos[0]['texto'] == 'Saia da sala e vire à esquerda'
    assert passos[-1]['texto'] == 'Chegou: Coordenação (demonstração)' and passos[-1]['detalhe'] == 'fica à esquerda'


def test_sala_restrita_nao_e_passagem():
    # duas salas lado a lado; só a primeira tem porta para o corredor; a segunda só se alcança passando pela primeira
    g = ig.Georef((geo.LON0, geo.LAT0), 0.0, 30, 20)
    els = [{'id': 'c1', 'tipo': 'corredor', 'pontos': [[1, 10], [29, 10]]},
           {'id': 'sa', 'tipo': 'sala', 'pontos': demo.ret(2, 2, 10, 9)}, {'id': 'sb', 'tipo': 'sala', 'pontos': demo.ret(10, 2, 18, 9)},
           {'id': 'pa', 'tipo': 'porta', 'ponto': [6, 9]}, {'id': 'pab', 'tipo': 'porta', 'ponto': [10, 5]},
           {'id': 'e1', 'tipo': 'entrada', 'ponto': [1, 10]}]
    livre = ig.GrafoPredio('X', {0: (g, els)})
    assert livre.rota(livre.no_do_elemento[(0, 'e1')], [livre.no_do_elemento[(0, 'sb')]])
    fechado = ig.GrafoPredio('X', {0: (g, els)}, bloqueados={'sa'})
    assert fechado.rota(fechado.no_do_elemento[(0, 'e1')], [fechado.no_do_elemento[(0, 'sb')]]) is None
    # a própria sala restrita continua sendo destino na visão da equipe (o público nem a lista)
    assert fechado.rota(fechado.no_do_elemento[(0, 'e1')], [fechado.no_do_elemento[(0, 'sa')]])


def test_avisos_do_desenho():
    g = ig.Georef((geo.LON0, geo.LAT0), 0.0, 40, 20)
    els = interior.validar({'elementos': [
        {'id': 's1', 'tipo': 'sala', 'pontos': demo.ret(2, 2, 10, 9)},
        {'id': 'c1', 'tipo': 'corredor', 'pontos': [[1, 12], [30, 12]]},
        {'id': 'b1', 'tipo': 'banheiro', 'ponto': [35, 2]},
        {'id': 'es1', 'tipo': 'escada', 'ponto': [20, 13], 'grupo': 'Escada norte'},
        {'id': 'q1', 'tipo': 'qr', 'ponto': [5, 11.5]},
    ]}, g)
    outro = (g, [{'id': 'c1', 'tipo': 'corredor', 'pontos': [[1, 12], [30, 12]]}])
    textos = {(a['elem'], a['texto']) for a in interior.avisos(els, 0, g, {1: outro})}
    assert (None, 'Nenhuma entrada do prédio neste andar.') in textos
    assert ('s1', 'Sala sem porta.') in textos and ('s1', 'Sala sem nome e sem ligação com o cadastro.') in textos
    assert ('b1', 'Ponto sem ligação com corredor, sala ou porta.') in textos
    assert ('es1', 'Escada, rampa ou elevador sem o mesmo nome em outro andar.') in textos
    assert ('q1', 'Âncora sem QR code escolhido.') in textos


def test_validar_recusa_desenho_invalido_e_limpa_textos():
    g = ig.Georef((geo.LON0, geo.LAT0), 0.0, 40, 20)

    def erro(elementos, **kw):
        with pytest.raises(interior.ErroPlanta) as e:
            interior.validar({'elementos': elementos}, g, **kw)
        return str(e.value)

    assert 'Tipo de elemento desconhecido' in erro([{'id': 'x1', 'tipo': 'piscina', 'ponto': [1, 1]}])
    assert 'Identificador inválido' in erro([{'id': '1x', 'tipo': 'porta', 'ponto': [1, 1]}])
    assert 'repetido' in erro([{'id': 'p1', 'tipo': 'porta', 'ponto': [1, 1]}, {'id': 'p1', 'tipo': 'porta', 'ponto': [2, 1]}])
    assert 'precisa de 3 a 100 pontos' in erro([{'id': 's1', 'tipo': 'sala', 'pontos': [[1, 1], [2, 2]]}])
    assert 'fora da área do prédio' in erro([{'id': 'p1', 'tipo': 'porta', 'ponto': [40 + 25, 1]}])
    assert 'Número inválido' in erro([{'id': 'p1', 'tipo': 'porta', 'ponto': [float('nan'), 1]}])
    assert 'Número inválido' in erro([{'id': 'p1', 'tipo': 'porta', 'ponto': [True, 1]}])
    assert 'não é deste prédio' in erro([{'id': 's1', 'tipo': 'sala', 'pontos': demo.ret(1, 1, 3, 3), 'sala': 'outra'}], salas_ok={'esta'})
    assert 'não aponta para este prédio' in erro([{'id': 'q1', 'tipo': 'qr', 'ponto': [1, 1], 'codigo': 'Q0009'}], qrs_ok={'Q0001': {}})
    assert 'Código de QR inválido' in erro([{'id': 'q1', 'tipo': 'qr', 'ponto': [1, 1], 'codigo': 'http://x'}])
    assert 'mesmo QR code' in erro([{'id': 'q1', 'tipo': 'qr', 'ponto': [1, 1], 'codigo': 'Q0001'},
                                    {'id': 'q2', 'tipo': 'qr', 'ponto': [2, 1], 'codigo': 'q0001'}])
    assert 'No máximo 800' in erro([{'id': 'p%d' % i, 'tipo': 'porta', 'ponto': [1, 1]} for i in range(801)])
    limpo = interior.validar({'elementos': [
        {'id': 'e1', 'tipo': 'entrada', 'ponto': [1.234567, 2], 'rotulo': '  Entrada\x00 <b>norte</b>\n' + 'x' * 80, 'acessivel': 'sim'},
        {'id': 'c1', 'tipo': 'corredor', 'pontos': [[1, 1], [5, 1]], 'degrau': 'sim', 'extra': 'ignorado'}]}, g)
    e1, c1 = limpo['elementos']
    assert e1['ponto'] == [1.23, 2.0] and e1['rotulo'].startswith('Entrada <b>norte</b> x') and len(e1['rotulo']) == 60
    assert e1['acessivel'] is None and c1['degrau'] is True and 'extra' not in c1
    assert limpo['georef'] == g.como_dict() and limpo['formato'] == 1


# ============================================================================== telas e fluxo de versões
def test_todo_predio_comeca_sem_planta(cliente, app):
    assert 'Nenhuma planta publicada ainda' in cliente.get('/interior').get_data(as_text=True)
    html = cliente.get('/interior/A07').get_data(as_text=True)
    assert 'Planta ainda não levantada' in html and 'guia-planta' not in html
    equipe = cliente.get('/equipe/plantas/A07').get_data(as_text=True)
    assert 'Desenhar este andar' in equipe and 'Planta ainda não levantada' in equipe
    with app.app_context():
        assert db.um('SELECT COUNT(*) AS n FROM planta')['n'] == 0
    assert cliente.get('/interior/nao-existe').status_code == 404


def test_rascunho_revisao_publicacao_e_historico(cliente, app):
    with app.test_request_context('/'):
        qrs = demo.gerar_qrs()
    r = _salvar(cliente, 0, demo.terreo(qrs['predio'], qrs['sala2']))
    assert r.status_code == 200 and r.get_json()['versao'] == 1 and r.get_json()['situacao'] == 'rascunho'
    assert r.get_json()['avisos'] == []
    assert 'Planta ainda não levantada' in cliente.get('/interior/A07').get_data(as_text=True)    # rascunho não vai ao público
    assert cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF).status_code == 302
    html = cliente.get('/equipe/plantas/A07').get_data(as_text=True)
    assert 'Aprovar e publicar' in html and 'v1 em revisão' in html
    cliente.post('/equipe/plantas/A07/0/publicar', data=CSRF)
    publico = cliente.get('/interior/A07').get_data(as_text=True)
    assert 'guia-planta' in publico and 'Sala 2' in publico and 'Coordenação (demonstração)' in publico
    assert demo.FONTE in publico                                        # a fonte da planta aparece no público
    # 08/12/2026: as salas da planta pública são links, então o desenho é um grupo rotulado, não uma imagem (axe
    # "nested-interactive": role="img" não pode ter filhos focáveis)
    assert re.search(r"<svg class='guia-planta'[^>]*role='group' aria-labelledby='planta-0-t planta-0-d'", publico)
    assert "<a href='/sala/" in publico
    # versão 2: o rascunho novo não muda o que o público vê
    els = demo.terreo(qrs['predio'], qrs['sala2'])
    els[4]['rotulo'] = 'Coordenação nova'
    esperado = r.get_json()['atualizado_em']
    r2 = _salvar(cliente, 0, els, esperado='')
    assert r2.status_code == 200 and r2.get_json()['versao'] == 2
    assert 'Coordenação nova' not in cliente.get('/interior/A07').get_data(as_text=True)
    # devolver com nota e publicar de novo
    cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF)
    r = cliente.post('/equipe/plantas/A07/0/devolver', data=dict(CSRF, nota='ok'), follow_redirects=True)
    assert 'pelo menos 5 caracteres' in r.get_data(as_text=True)
    cliente.post('/equipe/plantas/A07/0/devolver', data=dict(CSRF, nota='A porta da coordenação fica do outro lado.'))
    editor = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    assert 'Devolvida para ajuste' in editor and 'A porta da coordenação fica do outro lado.' in editor
    cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF)
    cliente.post('/equipe/plantas/A07/0/publicar', data=CSRF)
    assert 'Coordenação nova' in cliente.get('/interior/A07').get_data(as_text=True)
    with app.app_context():
        situacoes = {r['versao']: r['situacao'] for r in db.todos('SELECT versao, situacao FROM planta WHERE andar = 0')}
    assert situacoes == {1: 'substituida', 2: 'publicada'} and esperado
    # tirar do ar, restaurar a v1 como rascunho e descartar
    cliente.post('/equipe/plantas/versao/2/despublicar', data=CSRF)
    assert 'Planta ainda não levantada' in cliente.get('/interior/A07').get_data(as_text=True)
    r = cliente.post('/equipe/plantas/versao/1/restaurar', data=CSRF)
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/plantas/A07/0')
    with app.app_context():
        v3 = interior.aberta('A07', 0)
    assert v3['versao'] == 3 and v3['nota'] == 'restaurada da versão 1' and v3['dados']['elementos'][4]['rotulo'] == 'Coordenação (demonstração)'
    cliente.post('/equipe/plantas/A07/0/descartar', data=CSRF)
    with app.app_context():
        assert interior.aberta('A07', 0) is None
        assert db.um("SELECT situacao FROM planta WHERE versao = 3")['situacao'] == 'descartada'
    acoes = _auditoria(app)
    for acao in ('planta salva', 'planta enviada para revisão', 'planta publicada', 'planta devolvida para ajuste', 'planta tirada do ar',
                 'planta restaurada como rascunho', 'rascunho de planta descartado'):
        assert ('levantamento', acao) in acoes, acao


def test_editor_nao_sobrescreve_o_rascunho_de_outra_pessoa(cliente):
    r = _salvar(cliente, 0, demo.terreo())
    primeiro = r.get_json()['atualizado_em']
    # outra aba abriu o editor quando ainda não havia rascunho e tenta salvar depois
    r = _salvar(cliente, 0, demo.terreo()[:3], esperado='')
    assert r.status_code == 409 and 'Outra pessoa salvou' in r.get_json()['erro']
    assert _salvar(cliente, 0, demo.terreo()[:3], esperado=primeiro).status_code == 200
    r = _salvar(cliente, 0, [{'id': 'x', 'tipo': 'porta', 'ponto': [500, 1]}])
    assert r.status_code == 400 and 'fora da área' in r.get_json()['erro']
    r = cliente.post('/equipe/plantas/A07/0/salvar', data='não é json', content_type='application/json', headers=JSON)
    assert r.status_code == 400


def test_papeis_ver_desenhar_e_publicar(app):
    for email, papel in (('leitura@ufac.br', 'leitura'), ('campo@ufac.br', 'equipe'), ('coord@ufac.br', 'admin')):
        criar_conta(app, email=email, papel=papel)
    anonimo = app.test_client()
    anonimo.environ_base.update(FORA)
    r = anonimo.get('/equipe/plantas/')
    assert r.status_code == 302 and '/entrar' in r.headers['Location']
    leitura, campo, coord = (entrar(app, email=e) for e in ('leitura@ufac.br', 'campo@ufac.br', 'coord@ufac.br'))
    assert leitura.get('/equipe/plantas/').status_code == 200
    editor = leitura.get('/equipe/plantas/A07/0').get_data(as_text=True)
    assert '"pode_editar": false' in editor
    assert _salvar(leitura, 0, demo.terreo()).status_code == 403
    assert _salvar(campo, 0, demo.terreo()).status_code == 200
    assert campo.post('/equipe/plantas/A07/0/enviar', data=CSRF).status_code == 302
    assert campo.post('/equipe/plantas/A07/0/publicar', data=CSRF).status_code == 403          # quem desenha não aprova
    assert campo.post('/equipe/plantas/A07/0/devolver', data=dict(CSRF, nota='ajuste a porta')).status_code == 403
    assert 'Esperando a coordenação aprovar' in campo.get('/equipe/plantas/A07').get_data(as_text=True)
    assert coord.post('/equipe/plantas/A07/0/publicar', data=CSRF).status_code == 302
    assert campo.post('/equipe/plantas/versao/1/despublicar', data=CSRF).status_code == 403
    sem_csrf = campo.post('/equipe/plantas/A07/0/salvar', data=json.dumps({'elementos': []}), content_type='application/json')
    assert sem_csrf.status_code == 400
    assert anonimo.post('/equipe/plantas/A07/0/salvar', data=json.dumps({'elementos': []}), content_type='application/json',
                        headers=JSON).status_code in (400, 403)
    with app.app_context():
        quem = {r['acao']: r['usuario'] for r in db.todos("SELECT acao, usuario FROM auditoria WHERE categoria = 'levantamento'")}
    assert quem['planta salva'] == 'campo@ufac.br' and quem['planta publicada'] == 'coord@ufac.br'


def test_imagem_de_fundo_so_para_a_equipe(app, pasta_dados):
    criar_conta(app, email='campo@ufac.br', papel='equipe')
    campo = entrar(app, email='campo@ufac.br')
    anonimo = app.test_client()
    anonimo.environ_base.update(FORA)
    url = '/equipe/plantas/A07/0/fundo'

    def enviar(conteudo, nome='planta.png', **campos):
        dados = dict(CSRF, termo='processo SEI 23107.000000/2026-00', origem='PREFCAM, planta de 2019', confirmo='1')
        dados.update(campos)
        dados['arquivo'] = (__import__('io').BytesIO(conteudo), nome)
        return campo.post(url, data=dados, content_type='multipart/form-data', follow_redirects=True).get_data(as_text=True)

    assert 'não é uma imagem PNG' in enviar(b'<script>alert(1)</script>' + b' ' * 40, nome='planta.png')
    assert 'Informe o termo de uso interno' in enviar(PNG_10x20, termo='')
    assert 'Informe o termo de uso interno' in enviar(PNG_10x20, confirmo='')
    assert 'passa de 2,5 MB' in enviar(PNG_10x20 + b'\x00' * 2_600_000)
    assert 'Imagem de fundo guardada' in enviar(PNG_10x20)
    with app.app_context():
        f = dict(db.um('SELECT * FROM planta_fundo'))
    assert f['tipo'] == 'image/png' and (f['largura_px'], f['altura_px']) == (10, 20)
    arquivo = pasta_dados / 'plantas_fundo' / f['arquivo']
    assert arquivo.is_file() and arquivo.read_bytes() == PNG_10x20
    r = campo.get('/equipe/plantas/fundo/%d' % f['id'])
    assert r.status_code == 200 and r.mimetype == 'image/png' and r.headers['X-Content-Type-Options'] == 'nosniff'
    assert 'sandbox' in r.headers['Content-Security-Policy'] and r.headers['Cache-Control'] == 'no-store'
    assert r.data == PNG_10x20
    r.close()                                   # solta o arquivo (no Windows um arquivo aberto não pode ser apagado)
    assert anonimo.get('/equipe/plantas/fundo/%d' % f['id']).status_code == 302           # só com login da equipe
    editor = campo.get('/equipe/plantas/A07/0').get_data(as_text=True)
    assert '/equipe/plantas/fundo/%d' % f['id'] in editor
    # publicada a planta, nada do fundo vai ao público
    _salvar(campo, 0, demo.terreo())
    campo.post('/equipe/plantas/A07/0/enviar', data=CSRF)
    with app.test_request_context('/'):
        linha = interior.aberta('A07', 0)
        interior.publicar(linha, 'teste')
    for pagina in ('/interior/A07', '/interior', '/ar?para=local:A07', '/ar/arvore.json?para=local:A07', '/api/mapa.json', '/dados/locais.geojson'):
        corpo = anonimo.get(pagina).get_data(as_text=True)
        assert 'plantas/fundo' not in corpo and f['arquivo'] not in corpo and 'SEI 23107' not in corpo, pagina
    r = campo.post('/equipe/plantas/fundo/%d/remover' % f['id'], data=CSRF, follow_redirects=True)
    assert 'removida e apagada' in r.get_data(as_text=True) and not arquivo.exists()
    acoes = [a for _, a in _auditoria(app)]
    assert 'fundo de planta enviado' in acoes and 'fundo de planta removido' in acoes


def test_exportar_e_importar_o_desenho(cliente):
    _salvar(cliente, 0, demo.terreo())
    r = cliente.get('/equipe/plantas/A07/0/exportar.json')
    assert r.status_code == 200 and 'attachment' in r.headers['Content-Disposition']
    arquivo = r.get_json()
    assert arquivo['predio'] == 'A07' and len(arquivo['elementos']) == len(demo.terreo())
    io = __import__('io')
    r = cliente.post('/equipe/plantas/A07/2/importar', data=dict(CSRF, arquivo=(io.BytesIO(json.dumps(arquivo).encode()), 'p.json')),
                     content_type='multipart/form-data')
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/plantas/A07/2')
    outro = dict(arquivo, predio='A06')
    r = cliente.post('/equipe/plantas/A07/1/importar', data=dict(CSRF, arquivo=(io.BytesIO(json.dumps(outro).encode()), 'p.json')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'planta de outro prédio' in r.get_data(as_text=True)
    r = cliente.post('/equipe/plantas/A07/1/importar', data=dict(CSRF, arquivo=(io.BytesIO(b'{quebrado'), 'p.json')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'não é um JSON válido' in r.get_data(as_text=True)


def test_telas_da_equipe_abrem(cliente, app):
    qrs = demo.publicar_demo(app)
    assert 'Plantas internas' in cliente.get('/equipe/plantas/').get_data(as_text=True)
    assert 'v1 publicada' in cliente.get('/equipe/plantas/?f=com').get_data(as_text=True)
    editor = cliente.get('/equipe/plantas/A07/1').get_data(as_text=True)
    dados = json.loads(editor.split('id="planta-dados">')[1].split('</script>')[0])
    assert dados['georef']['angulo'] == 1.1 and dados['contorno'] and dados['fantasma']['andar'] == 0
    assert {s['chave'] for s in dados['salas']} >= set(demo.SALAS.values())
    assert {q['codigo'] for q in dados['qrs']} == set(qrs.values())
    assert 'Versão 1' in cliente.get('/equipe/plantas/versao/1').get_data(as_text=True)
    ancoras = cliente.get('/equipe/plantas/ancoras').get_data(as_text=True)
    assert all(c in ancoras for c in qrs.values())
    r = cliente.get('/equipe/plantas/A07?andar=3')
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/plantas/A07/3')
    assert cliente.get('/equipe/plantas/A07/40').status_code == 404
    assert cliente.get('/equipe/plantas/w0').status_code == 404


# ============================================================================== vista pública
def test_vista_publica_rota_sem_escadas_e_guia(cliente, app):
    demo.publicar_demo(app)
    html = cliente.get('/interior/A07?para=sala:jersey-nazareno-sala-5').get_data(as_text=True)
    assert 'Suba a escada até o 1º andar' in html and 'Passo 1 de 5' in html and '32 m no total' in html
    assert '/ar?para=sala:jersey-nazareno-sala-5' in html                     # "Seguir com a câmera"
    assert html.count("class='guia-rota-linha'") >= 4 and 'is-destino' in html
    html = cliente.get('/interior/A07?para=sala:jersey-nazareno-sala-5&sem_escadas=1').get_data(as_text=True)
    assert 'Pegue o elevador até o 1º andar' in html and 'Suba a escada' not in html
    html = cliente.get('/interior/A07?para=banheiro_acessivel&de=0:e2').get_data(as_text=True)
    assert 'Chegou: banheiro acessível' in html
    lista = cliente.get('/interior').get_data(as_text=True)
    assert 'Bloco A07 - Matemática' in lista and '1 de ' in lista
    # acessibilidade e serviços contados do desenho
    assert '2 entradas (1 sem degrau)' in cliente.get('/interior/A07').get_data(as_text=True)


def test_rota_completa_do_campus_ate_a_sala(cliente, app):
    demo.publicar_demo(app)
    html = cliente.get('/interior/A07?para=sala:jersey-nazareno-sala-5&de_fora=local:A06').get_data(as_text=True)
    assert 'Até a entrada' in html and 'De Bloco A06' in html and 'Chegou: Sala 5' in html and 'id="dados-rota"' in html
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        pp = interior.predio_com_planta(b, 'A07')
        r = interior.rota_de_fora(b, pp, 'local:A06', 'sala:jersey-nazareno-sala-5')
        assert r['total_m'] == round(r['externo']['distancia_m'] + r['interno']['metros'])
        assert r['interno']['passos'][0]['texto'].startswith('Entre')
        sem = interior.rota_de_fora(b, pp, 'local:A06', 'sala:jersey-nazareno-sala-5', sem_escadas=True)
        assert sem['entrada']['acessivel'] is not False                       # a entrada oeste tem degrau
        assert any('elevador' in p['texto'] for p in sem['interno']['passos'])
        assert interior.rota_de_fora(b, pp, 'local:A07', 'sala:jersey-nazareno-sala-5')['erro'].startswith('Você já está')
    # o "Como chegar" de sempre passa a levar para dentro do prédio quando há planta publicada
    html = cliente.get('/rota?de=local:A06&para=sala:jersey-nazareno-sala-5').get_data(as_text=True)
    assert 'Rota completa até a sala' in html and 'de_fora=local%3AA06' in html and '/ar?para=sala:jersey-nazareno-sala-5' in html
    html = cliente.get('/rota?de=local:A07&para=local:A06').get_data(as_text=True)
    assert 'Dentro do prédio' not in html                                     # o A06 não tem planta


def test_qr_ancora_mostra_voce_esta_aqui(cliente, app):
    qrs = demo.publicar_demo(app)
    r = cliente.get('/q/%s' % qrs['sala2'])
    assert r.status_code == 302
    html = cliente.get(r.headers['Location']).get_data(as_text=True)
    assert 'Você está aqui' in html and 'data-guia-aqui' in html and 'js/ar-ancora.js' in html
    assert '/interior/A07?aqui=%s' % qrs['sala2'] in html and '/ar?aqui=%s' % qrs['sala2'] in html
    interno = cliente.get('/interior/A07?aqui=%s' % qrs['sala2']).get_data(as_text=True)
    assert 'Você está aqui' in interno and 'guia-aqui-ponto' in interno and 'Você está aqui (QR %s)' % qrs['sala2'] in interno
    # sem o ?qr=, a sala mostra os atalhos (planta e guia) nas ações do topo, sem "você está aqui"
    html = cliente.get('/sala/jersey-nazareno-sala-5').get_data(as_text=True)
    acoes = html.split('class="acoes-grandes"', 1)[1].split('</div>', 1)[0]
    assert 'Você está aqui' not in html and 'Ver na planta' in acoes and '/interior/A07?' in acoes
    assert '/ar?para=sala:jersey-nazareno-sala-5' in acoes
    # QR que não está em planta nenhuma não vira âncora
    with app.app_context():
        solto = cadastro.gerar_qr('sala', 'jersey-nazareno-sala-3')['codigo']
    html = cliente.get(cliente.get('/q/%s' % solto).headers['Location']).get_data(as_text=True)
    assert 'Você está aqui' not in html
    # QR removido deixa de valer como âncora na hora
    with app.app_context():
        cadastro.mudar_status_qr(qrs['sala2'], 'removido')
    assert 'Você está aqui' not in cliente.get('/interior/A07?aqui=%s' % qrs['sala2']).get_data(as_text=True)


def test_sala_restrita_e_predio_oculto_no_publico(cliente, app):
    demo.publicar_demo(app)
    with app.app_context():
        cadastro.gravar_sala('jersey-nazareno-sala-3', 'nurca', {'nome': 'Sala 3', 'tipo': 'sala_aula', 'local_chave': 'A07',
                                                                  'visibilidade': 'restrita', 'fonte': 'teste'})
    html = cliente.get('/interior/A07').get_data(as_text=True)
    assert '>Sala 3<' not in html and 'is-restrita' in html and 'value="0:s3"' not in html
    assert 'Escolha para onde você vai.' in cliente.get('/interior/A07?para=0:s3').get_data(as_text=True)
    equipe = cliente.get('/equipe/plantas/versao/1').get_data(as_text=True)
    assert 'Sala 3' in equipe                                                  # a equipe continua vendo o nome
    with app.app_context():
        db.executar("INSERT INTO local_oculto (local_chave, motivo, criado_em) VALUES ('A07', 'segurança', '2026-12-06T10:00:00-05:00')")
    assert cliente.get('/interior/A07').status_code == 404
    assert 'Bloco A07' not in cliente.get('/interior').get_data(as_text=True)
    assert 'Esse destino não existe' in cliente.get('/ar?para=local:A07').get_data(as_text=True)
    with app.test_request_context('/'):
        assert interior.info_ancora('Q0002') is None


def test_migracao_0006_uma_publicada_e_um_rascunho_por_andar(tmp_path):
    caminho = tmp_path / 'm.db'
    migracoes.aplicar(caminho)
    con = sqlite3.connect(str(caminho))
    sql = "INSERT INTO planta (local_chave, andar, versao, situacao, dados, criado_em, atualizado_em) VALUES ('A07', 0, ?, ?, '{}', 'x', 'x')"
    con.execute(sql, (1, 'publicada'))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(sql, (2, 'publicada'))
    con.execute(sql, (3, 'rascunho'))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(sql, (4, 'em_revisao'))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(sql.replace("'A07', 0", "'A07', 31"), (5, 'rascunho'))       # andar fora do intervalo
    con.execute(sql, (6, 'substituida'))
    con.close()
