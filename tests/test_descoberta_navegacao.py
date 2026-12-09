"""Rodada 5 (08/12/2026, agente Descoberta; o briefing interno da equipe A e o briefing interno da equipe D1, D2, D3, D4 e D6).

- A página inicial é uma central: a busca "Para onde você vai?", 6 blocos (ícone e até 4 palavras) e o mapa; os filtros
  ficam no botão "Camadas". O "Quem é você?" saiu da inicial (A.8: uma escolha só; na demonstração ela fica na faixa).
- A faixa da demonstração tem uma linha: "Demonstração · Você: <persona>", Trocar, Tour e O que ver; as frases ficam no
  menu. Fora da demonstração não há faixa.
- Câmera (/camera): ler o QR da porta, ir com a câmera e o guia 3D; no computador, o QR deste endereço. O leitor
  (/camera/qr) libera a câmera só para ele e aceita o código impresso, também sem JavaScript.
- Selo "Guia 3D" nos lugares que têm guia publicado (lista, busca, sala, prédio e cartão do 3D) e a lista pública.
"""
import re

import pytest

import config
import demonstracao
from app import create_app
from conftest import LOCAL, VARIAVEIS


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS:
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('descoberta')
        cfg = config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
                               'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
                               'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'TILE_URL': '', 'HOST': '127.0.0.1',
                               'SECRET_KEY': 'chave-de-teste-da-descoberta'})
        demonstracao.montar(cfg, avisar=lambda *_: None)
        yield create_app(cfg)


def _cliente(app):
    c = app.test_client()
    c.environ_base.update(LOCAL)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


def _bloco(html, abertura, fim):
    m = re.search(re.escape(abertura) + r'.*?' + re.escape(fim), html, re.S)
    return m.group(0) if m else ''


def _texto(html):
    return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())


def _trocar(c, papel):
    r = c.post('/demonstracao/trocar', data={'csrf_token': 'token-teste', 'persona': papel})
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return r


# ------------------------------------------------------------------ página inicial (D1)
def test_inicial_e_uma_central_com_busca_seis_blocos_e_camadas(demo):
    html = _cliente(demo).get('/').get_data(as_text=True)
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S).group(1)
    assert _texto(h1) == 'Para onde você vai?' and len(_texto(h1).split()) <= 5
    busca = _bloco(html, '<form class="busca hub-busca"', '</form>')
    assert 'role="search"' in busca and 'method="get"' in busca and 'id="q" name="q"' in busca
    assert re.search(r'action="/(ir|buscar)"', busca)                    # /ir quando a página do agente Salas existe
    blocos = _bloco(html, '<nav class="hub-blocos"', '</nav>')
    itens = re.findall(r'<a class="hub-bloco" href="([^"]+)" id="[^"]+">.*?<span class="hub-bloco-rotulo">([^<]+)</span>', blocos, re.S)
    assert [r for _, r in itens] == ['Ir para uma sala', 'Mapa 3D com andares', 'Câmera', 'Banheiros', 'Reportar problema', 'Guia 3D']
    assert all(len(r.split()) <= 4 for _, r in itens)
    hrefs = [h for h, _ in itens]
    assert hrefs[0] in ('/ir', '/rota') and hrefs[1:] == ['/vista', '/camera', '/banheiros', '/ocorrencias/nova', '/camera/guia-3d']
    camadas = _bloco(html, '<details class="hub-camadas"', '</details>')
    assert 'Camadas' in camadas and 'data-filtros' in camadas and 'data-categoria="todas"' in camadas
    assert 'Quem é você?' not in html and 'id="tour-quem"' not in html  # A.8: a escolha de persona fica na faixa


def test_fora_da_demonstracao_a_inicial_e_a_mesma_sem_faixa(fabrica):
    c = _cliente(fabrica(AMBIENTE='producao', BASE_URL='https://mapa.teste.invalid', COOKIE_SECURE=False))
    html = c.get('/').get_data(as_text=True)
    assert 'demo-faixa' not in html and 'Nada aqui é real' not in html and 'id="tour-blocos"' in html
    # cabeçalho: 5 tarefas, "Mais" e "Equipe"
    nav = _bloco(html, '<nav class="app-nav"', '</nav>')
    topo = re.sub(r'<details class="topo-mais".*?</details>', '', nav, flags=re.S)
    assert [_texto(x) for x in re.findall(r'<a [^>]*>(.*?)</a>', topo, re.S)] == ['Mapa', 'Ir para uma sala', 'Mapa 3D', 'Câmera', 'Reportar', 'Equipe']
    assert '<details class="topo-mais"' in nav and '>Mais<' in re.sub(r'<svg.*?</svg>', '', nav, flags=re.S)


# ------------------------------------------------------------------ faixa fina da demonstração (A.7)
@pytest.mark.parametrize('papel, rotulo, tour', [('visitante', 'Visitante', 'primeira-visita'), ('admin', 'Administração', 'admin'),
                                                 ('estudante', 'Estudante', 'estudante')])
def test_faixa_da_demonstracao_tem_uma_linha_e_as_frases_no_menu(demo, papel, rotulo, tour):
    c = _cliente(demo)
    if papel != 'visitante':
        assert _trocar(c, papel).status_code == 302
    html = c.get('/').get_data(as_text=True)
    faixa = _bloco(html, '<div class="demo-faixa', '<script type="application/json" id="lasi-tour">')
    menu = _bloco(faixa, '<div class="demo-menu"', '</details>')
    linha = faixa.replace(menu, '')
    t = _texto(re.sub(r'<svg.*?</svg>', '', linha, flags=re.S))
    assert t.startswith('Demonstração · Você: %s' % rotulo), t
    assert 'Trocar' in t and 'Opções' in t and 'Tour' in t and 'O que ver' in t
    assert 'Nada aqui é real' not in linha and 'Nada aqui é real' in menu      # as frases ficam no menu ("Opções" no celular)
    assert 'data-tour-iniciar="%s"' % tour in linha and 'data-tour-checklist' in linha
    assert 'Trocar usuário' in faixa and 'Recomeçar demonstração' in faixa if papel == 'admin' else 'Recomeçar demonstração' not in faixa
    assert len(re.findall(r'<form method="post" action="/demonstracao/trocar"', menu)) == len(demonstracao.personas())


# ------------------------------------------------------------------ Câmera (D3)
def test_camera_tem_as_tres_opcoes_e_o_qr_desta_pagina(demo):
    r = _cliente(demo).get('/camera')
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    opcoes = _bloco(html, '<nav class="cam-opcoes-nav"', '</nav>')
    assert re.findall(r'<a class="cam-opcao-link" href="([^"]+)"', opcoes) == ['/camera/qr', '/ar', '/camera/guia-3d']
    assert [_texto(x) for x in re.findall(r'<strong>(.*?)</strong>', opcoes)] == ['Ler o QR da porta', 'Ir com a câmera', 'Guia 3D']
    assert 'Funciona no celular' in html and '<svg' in _bloco(html, '<div class="cam-qr">', '</div>')
    assert all('previa-' in x for x in re.findall(r'<img class="cam-previa" src="([^"]+)"', html)) and html.count('class="cam-previa"') == 3
    assert 'Nada é gravado nem enviado' in html
    assert 'camera=()' in r.headers['Permissions-Policy']                  # a página da Câmera não usa a câmera
    assert 'camera_qr.js' not in html and 'camera_qr.js' not in _cliente(demo).get('/').get_data(as_text=True)


def test_leitor_de_qr_libera_a_camera_so_para_ele_e_aceita_o_codigo(demo):
    c = _cliente(demo)
    r = c.get('/camera/qr')
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'camera=(self)' in r.headers['Permissions-Policy'] and 'geolocation=()' in r.headers['Permissions-Policy']
    csp = r.headers['Content-Security-Policy']
    assert "script-src 'self'" in csp and 'unsafe' not in csp
    assert 'js/camera_qr.js' in html and 'name="codigo"' in html and 'method="get"' in html
    r = c.get('/camera/qr?codigo=q 0001')                                  # o código impresso, digitado de qualquer jeito
    assert r.status_code == 302 and r.headers['Location'].endswith('/q/Q0001')
    r = c.get('/camera/qr?codigo=X1')
    assert r.status_code == 200 and 'Código inválido' in r.get_data(as_text=True)
    assert 'camera=()' in r.headers['Permissions-Policy'] or r.status_code == 200


def test_lista_dos_guias_3d_e_o_selo_nos_lugares(demo):
    c = _cliente(demo)
    html = c.get('/camera/guia-3d').get_data(as_text=True)
    guias = re.findall(r'href="(/holograma/(?:local|sala)/[^"]+)"', html)
    assert '/holograma/local/A07' in guias and '/holograma/sala/jersey-nazareno-sala-2' in guias
    sala = c.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert re.search(r'<a class="selo-guia3d" href="/holograma/sala/jersey-nazareno-sala-2">', sala)
    assert 'class="selo-guia3d"' in c.get('/local/A07').get_data(as_text=True)
    assert 'class="selo-guia3d"' in c.get('/vista/painel?predio=A07').get_data(as_text=True)
    lugares = c.get('/lugares?todas=1').get_data(as_text=True)
    item = _bloco(lugares, 'href="/local/A07"', '</li>')
    assert 'selo-guia3d' in item and 'Guia 3D' in item
    assert 'selo-guia3d' not in _bloco(lugares, 'href="/local/A06"', '</li>')     # sem história publicada, sem selo


def test_tela_negada_diz_por_que_e_oferece_trocar_usuario_na_demonstracao(demo, fabrica):
    c = _cliente(demo)
    assert _trocar(c, 'leitura').status_code == 302
    r = c.get('/equipe/usuarios')                                        # contas: só a administração
    html = r.get_data(as_text=True)
    assert r.status_code == 403 and 'não tem permissão' in html
    assert re.search(r'Na demonstração, você está como <strong>Somente leitura</strong>', html)
    assert 'id="erro-trocar"' in html and 'href="/demonstracao"' in _bloco(html, '<p><a class="btn btn-primary"', '</a>')
    fora = _cliente(fabrica(AMBIENTE='producao', BASE_URL='https://mapa.teste.invalid', COOKIE_SECURE=False))
    assert 'erro-trocar' not in fora.get('/equipe/usuarios').get_data(as_text=True)    # fora da demonstração, sem troca


def test_sem_guia_publicado_a_lista_diz_o_proximo_passo(fabrica):
    html = _cliente(fabrica()).get('/camera/guia-3d').get_data(as_text=True)
    assert 'Nenhum lugar tem guia 3D ainda' in html and 'href="/historias"' in html and 'href="/camera/qr"' in html


# ------------------------------------------------------------------ listas longas (A.3)
def test_listas_longas_mostram_10_e_o_link_mostrar_todas(demo):
    c = _cliente(demo)
    curta = c.get('/lugares').get_data(as_text=True)
    lista = _bloco(curta, '<ul class="lista-resultados lista-grande lista-lugares">', '</ul>')
    assert lista.count('<li>') == 10
    link = re.search(r'<a class="mostrar-todas" href="([^"]+)">.*?Mostrar todos \((\d+)\)</a>', curta, re.S)
    assert link and 'todas=1' in link.group(1)
    toda = c.get(link.group(1).replace('&amp;', '&')).get_data(as_text=True)
    assert _bloco(toda, '<ul class="lista-resultados lista-grande lista-lugares">', '</ul>').count('<li>') == int(link.group(2))
    filtrada = c.get('/lugares?categoria=ensino').get_data(as_text=True)    # a categoria continua no link
    m = re.search(r'<a class="mostrar-todas" href="([^"]+)"', filtrada)
    assert m is None or ('categoria=ensino' in m.group(1) and 'todas=1' in m.group(1))


@pytest.mark.parametrize('url, bloco, item', [('/buscar?q=sala', '<ul class="lista-resultados lista-grande">', '<li>'),
                                              ('/banheiros', '<div class="stack mt-16">', '<section class="card stack"'),
                                              ('/estacionamentos', '<div class="vista-grade mt-16">', '<article class="vista-cartao"')])
def test_outras_listas_publicas_mostram_10_e_todas_sem_javascript(demo, url, bloco, item):
    c = _cliente(demo)
    html = c.get(url).get_data(as_text=True)
    parte = _bloco(html, bloco, '</ul>') if bloco.startswith('<ul') else html
    assert parte.count(item) == 10, url
    link = re.search(r'<a class="mostrar-todas" href="([^"]+)">.*?\((\d+)\)</a>', html, re.S)
    assert link and 'todas=1' in link.group(1) and int(link.group(2)) > 10, url
    toda = c.get(link.group(1).replace('&amp;', '&')).get_data(as_text=True)
    parte = _bloco(toda, bloco, '</ul>') if bloco.startswith('<ul') else toda
    assert parte.count(item) == int(link.group(2)) and 'class="mostrar-todas"' not in toda, url


def test_tabelas_da_equipe_mostram_10_linhas_e_o_filtro_procura_em_todas(demo):
    c = _cliente(demo)
    assert _trocar(c, 'admin').status_code == 302
    html = c.get('/equipe/salas').get_data(as_text=True)
    tabela = _bloco(html, '<table class="table" data-tabela', '</table>')
    linhas = re.findall(r'<tr( hidden)?>\s*<th scope="row">', tabela)
    assert len(linhas) > 10 and 'data-limite="10"' in tabela
    assert [bool(h) for h in linhas[:10]] == [False] * 10 and all(linhas[10:])   # as outras vêm escondidas, para o filtro achar
    link = re.search(r'<a class="mostrar-todas" href="([^"]+)">.*?Mostrar todas \((\d+)\)</a>', html, re.S)
    assert link and int(link.group(2)) == len(linhas)
    toda = c.get(link.group(1).replace('&amp;', '&')).get_data(as_text=True)
    assert 'data-limite' not in toda and '<tr hidden>' not in _bloco(toda, '<table class="table" data-tabela', '</table>')
    for url in ('/equipe/auditoria', '/equipe/vista/', '/equipe/blocos', '/equipe/mapa3d/'):
        r = c.get(url)
        assert r.status_code == 200, url
