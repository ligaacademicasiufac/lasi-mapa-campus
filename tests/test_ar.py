"""Pacote B (Guia): guia com câmera (/ar), árvore até o destino, privacidade e cabeçalhos por rota.

As contas da seta (rumo, bússola, passos) são as mesmas em Python e no celular (static/js/ar-calc.js): a comparação
entre as duas fica em test_ar_e2e.py, no navegador."""
import json

import ar
import cadastro
import geo
import interior
import interior_grafo as ig
import test_interior_dados as demo


def _arvore(app, para, sem_escadas=False):
    with app.test_request_context('/'):
        return ar.montar_arvore(app.extensions['repositorio'].atual(), para, sem_escadas)


def _com_gps(cam, gps):
    """O celular começa o caminho na posição do GPS e liga no nó mais perto por um trecho aberto (como o ar.js)."""
    cam = [dict(n) for n in cam]
    cam[0]['aresta'] = 'aberto'
    return [{'pos': geo.xy(gps), 'andar': None, 'predio': None, 'tipo': 'gps', 'rotulo': '', 'aresta': None, 'via': ''}] + cam


def test_camera_e_localizacao_so_na_pagina_do_guia(cliente):
    r = cliente.get('/ar')
    pp, csp = r.headers['Permissions-Policy'], r.headers['Content-Security-Policy']
    for item in ('camera=(self)', 'geolocation=(self)', 'magnetometer=(self)', 'gyroscope=(self)', 'accelerometer=(self)', 'microphone=()'):
        assert item in pp
    assert "media-src 'self' blob:" in csp and "script-src 'self'" in csp and 'unsafe' not in csp
    for url in ('/', '/interior', '/interior/A07', '/sala/jersey-nazareno-sala-2', '/ar/arvore.json?para=local:A07'):
        r = cliente.get(url)
        assert 'camera=()' in r.headers['Permissions-Policy'] and 'blob:' not in r.headers['Content-Security-Policy'], url
    assert 'geolocation=()' in cliente.get('/interior/A07').headers['Permissions-Policy']


def test_arvore_nunca_recebe_a_posicao(cliente, app):
    demo.publicar_demo(app)
    for extra in ('lat=-9.95', 'lon=-67.86', 'de=gps:-9.95,-67.86', 'gps=1', 'aqui=Q0002'):
        assert cliente.get('/ar/arvore.json?para=local:A07&' + extra).status_code == 400, extra
    assert cliente.get('/ar/arvore.json?para=local:nao-existe').status_code == 404
    assert cliente.get('/ar/arvore.json').status_code == 404
    r = cliente.get('/ar/arvore.json?para=sala:jersey-nazareno-sala-5')
    assert r.status_code == 200 and r.headers['Cache-Control'] == 'no-cache'
    d = r.get_json()
    assert d['destino'] == {'nome': 'Sala 5 · Bloco Jersey Nazareno', 'tipo': 'sala', 'andar': 1, 'predio': 'A07', 'com_planta': True}
    assert 'OpenStreetMap (ODbL)' in d['fonte'] and 'levantamento em campo' in d['fonte']
    assert set(d['ancoras']) == {'Q0001', 'Q0002', 'Q0003'} and d['qrs_destino'] == ['Q0003']
    assert len(r.data) < 600_000                                 # cabe no celular (gzip no proxy reduz mais)


def test_arvore_leva_do_gps_e_do_qr_ate_a_sala(app):
    demo.publicar_demo(app)
    corpo = _arvore(app, 'sala:jersey-nazareno-sala-5')
    arv = corpo['arvore']
    destino = [i for i, n in enumerate(arv['nos']) if n[2] == -1]
    assert len(destino) == 1 and arv['nos'][destino[0]][6] == 1          # no 1º andar
    # GPS 15 m ao norte da entrada principal (fora do prédio)
    with app.test_request_context('/'):
        pp = interior.predio_com_planta(app.extensions['repositorio'].atual(), 'A07')
        g = pp.georefs[0]
    gps = g.lonlat(40.0, -12.0)
    inicio = ig.no_mais_perto(arv, gps)
    assert inicio is not None and arv['nos'][inicio][6] is None          # parte de um nó de fora
    cam = ig.caminho_da_arvore(arv, inicio)
    assert cam[-1]['indice'] == destino[0]
    passos = ig.instrucoes(_com_gps(cam, gps), corpo['destino']['nome'], 'gps')
    assert [p['texto'] for p in passos] == ['Siga a seta', 'Entre pela entrada principal', 'Vire à direita', 'Suba a escada até o 1º andar',
                                            'Saia da escada e siga pelo corredor', 'Chegou: Sala 5 · Bloco Jersey Nazareno']
    # a partir do QR da Sala 2 (âncora no térreo)
    cam = ig.caminho_da_arvore(arv, corpo['ancoras']['Q0002']['no'])
    passos = ig.instrucoes(cam, corpo['destino']['nome'])
    assert passos[0]['texto'] == 'Com a placa às costas, vire à esquerda' and passos[0]['metros'] == 18
    assert [p['seta'] for p in passos][1:] == ['subir', 'frente', 'chegada']
    # sem escadas: o mesmo destino pelo elevador e nunca pela entrada com degrau
    sem = _arvore(app, 'sala:jersey-nazareno-sala-5', sem_escadas=True)
    cam = ig.caminho_da_arvore(sem['arvore'], ig.no_mais_perto(sem['arvore'], gps))
    textos = [p['texto'] for p in ig.instrucoes(_com_gps(cam, gps), 'Sala 5', 'gps')]
    assert 'Pegue o elevador até o 1º andar' in textos and not any('escada' in t for t in textos)
    oeste = g.lonlat(-12.0, 10.6)                                            # do lado da entrada oeste (com degrau)
    com = _arvore(app, 'sala:jersey-nazareno-sala-5')['arvore']
    textos = [p['texto'] for p in ig.instrucoes(ig.caminho_da_arvore(com, ig.no_mais_perto(com, oeste)), 'Sala 5')]
    assert 'Entre pela entrada oeste' in textos                              # com escadas, a entrada oeste serve
    no = ig.no_mais_perto(sem['arvore'], oeste)
    textos = [p['texto'] for p in ig.instrucoes(ig.caminho_da_arvore(sem['arvore'], no), 'Sala 5')]
    assert 'Entre pela entrada oeste' not in textos and 'Entre pela entrada principal' in textos


def test_destinos_do_guia(app):
    demo.publicar_demo(app)
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        d = ar.resolver_destino(b, 'sala:jersey-nazareno-sala-5')
        assert d['com_planta'] and d['internos'] and not d['pontos']
        sem_planta = ar.resolver_destino(b, 'sala:coordenacao-sistemas-de-informacao')        # Bloco A06, sem planta
        assert sem_planta['com_planta'] is False and sem_planta['pontos'] and not sem_planta['internos']
        predio = ar.resolver_destino(b, 'local:A07')
        assert predio['com_planta'] and len(predio['internos']) == 2                          # as duas entradas
        assert ar.resolver_destino(b, 'local:A06')['pontos']                                  # contorno do prédio
        assert len(ar.resolver_destino(b, 'banheiro')['internos']) == 2
        assert len(ar.resolver_destino(b, 'banheiro_acessivel')['internos']) == 1
        assert ar.resolver_destino(b, 'planta:A07:0:s9')['nome'] == 'Coordenação (demonstração) · Bloco A07 - Matemática'
        assert ar.resolver_destino(b, 'planta:A07:0:c1') is None                              # corredor não é destino
        assert ar.resolver_destino(b, 'qualquer') is None
        cadastro.gravar_sala('jersey-nazareno-sala-3', 'nurca', {'nome': 'Sala 3', 'tipo': 'sala_aula', 'local_chave': 'A07',
                                                                  'visibilidade': 'restrita', 'fonte': 'teste'})
        assert ar.resolver_destino(b, 'sala:jersey-nazareno-sala-3') is None
        assert ar.resolver_destino(b, 'planta:A07:0:s3') is None


def test_pagina_do_guia_sem_javascript(cliente, app):
    demo.publicar_demo(app)
    html = cliente.get('/ar').get_data(as_text=True)
    assert 'Para onde você vai?' in html and 'Banheiro acessível mais perto' in html and 'Bloco A07' in html
    html = cliente.get('/ar?q=Sala 5').get_data(as_text=True)
    assert '/ar?para=sala:jersey-nazareno-sala-5' in html                       # a busca funciona sem JavaScript
    html = cliente.get('/ar?para=sala:jersey-nazareno-sala-5').get_data(as_text=True)
    assert 'Vamos até lá' in html and 'Com planta interna: o guia leva até a porta.' in html
    assert 'Nada é enviado nem gravado' in html and 'Passos em texto' in html and 'precisa de HTTPS' in html
    assert 'Usar a câmera' in html and 'Sem escadas' in html
    html = cliente.get('/ar?para=sala:jersey-nazareno-sala-5&aqui=Q0002').get_data(as_text=True)
    assert 'value="qr:Q0002" checked' in html and 'Do QR Q0002 que você leu' in html
    assert 'Esse destino não existe' in cliente.get('/ar?para=sala:nao-existe').get_data(as_text=True)
    sem_planta = cliente.get('/ar?para=sala:coordenacao-sistemas-de-informacao').get_data(as_text=True)
    assert 'Sem planta interna ainda: o guia leva até o prédio.' in sem_planta


def test_rumos_da_planta_batem_com_o_mapa(app):
    """A seta de dentro do prédio usa o rumo do trecho no mundo: a planta girada pelo contorno do OSM."""
    demo.publicar_demo(app)
    with app.test_request_context('/'):
        pp = interior.predio_com_planta(app.extensions['repositorio'].atual(), 'A07')
    g = pp.georefs[0]
    assert g.angulo == 1.1                                             # o Bloco A07 é quase alinhado ao leste-oeste
    a, b = g.lonlat(4.5, 10.6), g.lonlat(79.0, 10.6)                  # o corredor principal, de oeste para leste
    assert abs(geo.rumo(a, b) - (90 - 1.1)) < 0.05 and abs(g.rumo(1, 0) - 88.9) < 1e-9
    entrada = pp.grafo.no_do_elemento[(0, 'e1')]
    assert abs(geo.distancia(pp.grafo.lonlat(entrada), g.lonlat(40.0, 3.1))) < 0.01
    corpo = json.dumps(_arvore(app, 'local:A07'))
    assert 'plantas_fundo' not in corpo and 'termo' not in corpo
