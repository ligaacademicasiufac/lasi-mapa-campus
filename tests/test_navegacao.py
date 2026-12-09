"""Navegação pública: cabeçalho, abas das seções, barra de abas do celular e rodapé.

Integração de 06/12/2026: com os pacotes A, B e C o cabeçalho chegou a 10 itens e "Equipe" saía da tela em 1366 px; ficaram
seis seções e o resto foi para as abas e o rodapé. Rodada 4 (07 e 08/12/2026, o briefing interno da equipe, A.5 e B): no topo, a marca,
até 5 itens (Mapa, Mapa 3D, Como chegar, Lugares, Ocorrências), "Equipe" (a conta) e a busca (menos na página inicial, que
tem a sua). "Vista 3D" virou "Mapa 3D"; "Histórias" virou aba de Lugares. No celular (até 640 px) o topo mostra só a
marca e a barra de abas embaixo leva a 4 destinos e ao "Mais". Toda página que estava no menu continua a no máximo dois
cliques do início, no computador e no celular.

Rodada 5 (08/12/2026, agente Descoberta, o briefing interno da equipe D2): o topo leva às tarefas. Mapa | Ir para uma sala |
Mapa 3D | Câmera | Reportar, o "Mais" (lugares, histórias, banheiros, estacionamentos, sobre e dados) e "Equipe". No
celular a barra de abas tem Mapa, Ir à sala, 3D, Câmera e o "Mais". Cada página marca um lugar só: uma seção ou um item
do "Mais". "Ir para uma sala" abre /ir (agente Salas) quando existe; antes, a rota a pé.
"""
import re
import shutil
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from conftest import LOCAL

DADOS = Path(__file__).resolve().parent.parent / 'data'
SECOES = ['Mapa', 'Ir para uma sala', 'Mapa 3D', 'Câmera', 'Reportar']
IR = '/rota'      # "Ir para uma sala": a rota a pé até o agente Salas publicar /ir (o teste aceita os dois, ver _ir)
ENDERECOS = ['/', IR, '/vista', '/camera', '/ocorrencias/nova']
CONTA = ('Equipe', '/equipe/')
# rodada 5 (D2, até 2 toques da inicial): "Salas agora", "Pesquisa" e "No campus" no "Mais" (antes, abas de Lugares)
MAIS_TOPO = [('Ocorrências abertas', '/ocorrencias'), ('Lugares', '/lugares'), ('Salas agora', '/agora'), ('Histórias', '/historias'),
             ('Banheiros', '/banheiros'), ('Estacionamentos', '/estacionamentos'), ('Pesquisa', '/pesquisa'), ('No campus', '/campus'),
             ('Sobre o projeto', '/sobre'), ('Dados abertos', '/dados')]
ABAS_CELULAR = [('Mapa', '/'), ('Ir à sala', IR), ('3D', '/vista'), ('Câmera', '/camera')]
MAIS = [('Reportar problema', '/ocorrencias/nova'), ('Ocorrências abertas', '/ocorrencias'), ('Lugares', '/lugares'), ('Salas agora', '/agora'),
        ('Histórias', '/historias'), ('Banheiros', '/banheiros'), ('Estacionamentos', '/estacionamentos'), ('Pesquisa', '/pesquisa'),
        ('No campus', '/campus'), ('Área da equipe', '/equipe/'), ('Sobre o projeto', '/sobre'), ('Dados abertos', '/dados')]
# páginas que estavam no cabeçalho antes da integração, as que os pacotes punham dentro delas, as da rodada 4 e as da rodada 5
DOIS_CLIQUES = ['/', '/vista', '/rota', '/ar', '/interior', '/lugares', '/agora', '/estacionamentos', '/pesquisa', '/campus',
                '/historias', '/equipe/', '/sobre', '/dados', '/dados/dicionario', '/ocorrencias', '/ocorrencias/nova', '/banheiros',
                '/camera', '/camera/qr', '/camera/guia-3d']
# rodada 5: tudo o que era "no conteúdo" passou para o topo ou para o "Mais"
NO_CONTEUDO = {}
# páginas que continuam ligadas de dentro de outra página (alternativa em texto do mapa 3D e perguntas do piloto)
DENTRO_DA_PAGINA = {'/vista/lista': '/vista', '/agora/piloto': '/agora'}
PAGINAS_NO_NAVEGADOR = ('/', '/rota', '/lugares', '/historias', '/ocorrencias', '/equipe/')


@pytest.fixture
def cliente_nav(pasta_dados, fabrica):
    """App com todos os extratos que o MVP entrega (a vista, a pesquisa e as histórias usam os do pacote A e C)."""
    for nome in ('osm_extra.json', 'proppi_laboratorios.json', 'historias_fontes.json'):
        if (DADOS / nome).is_file():
            shutil.copy(DADOS / nome, pasta_dados / nome)
    c = fabrica().test_client()
    c.environ_base.update(LOCAL)
    return c


def _texto(html):
    return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())


def _links(bloco):
    """[(rótulo, href, atual)] dos <a> de um trecho de HTML."""
    saida = []
    for attrs, corpo in re.findall(r'<a\s([^>]*)>(.*?)</a>', bloco or '', re.S):
        href = re.search(r'href="([^"]*)"', attrs)
        saida.append((_texto(corpo), href.group(1) if href else '', 'aria-current="page"' in attrs))
    return saida


def _bloco(html, abertura, fim='</nav>'):
    m = re.search(re.escape(abertura) + r'.*?' + re.escape(fim), html, re.S)
    return m.group(0) if m else ''


def _ir(href):
    """O endereço de "Ir para uma sala": /ir... do agente Salas ou, enquanto ele não existe, a rota a pé."""
    return IR if (href == '/rota' or href.startswith('/ir')) else href


def cabecalho(html):
    """Itens do topo (sem os links de dentro do "Mais")."""
    nav = _bloco(html, '<nav class="app-nav"')
    nav = re.sub(r'<details class="topo-mais".*?</details>', '', nav, flags=re.S)
    return [(r, _ir(h), a) for r, h, a in _links(nav)]


def mais_topo(html):
    return _links(_bloco(html, '<details class="topo-mais"', '</details>'))


def mais_topo_marcado(html):
    return bool(re.search(r'<details class="topo-mais"[^>]*>\s*<summary class="is-atual"', html))


def abas(html):
    return _links(_bloco(html, '<nav class="secao-nav'))


def rodape(html):
    return _links(_bloco(html, '<footer class="app-footer">', '</footer>'))


def abas_celular(html):
    return [(r, _ir(h), a) for r, h, a in _links(_bloco(html, '<nav class="lp-abas'))]


def mais(html):
    return _links(_bloco(html, '<dialog class="lp-mais"', '</dialog>'))


def busca_do_topo(html):
    return _bloco(_bloco(html, '<header class="app-header">', '</header>'), '<form class="topo-busca"', '</form>')


def test_cabecalho_tem_cinco_secoes_a_conta_e_a_busca(cliente_nav):
    inicio = cliente_nav.get('/').get_data(as_text=True)
    rota = cliente_nav.get('/rota').get_data(as_text=True)
    for html in (inicio, rota):
        itens = cabecalho(html)
        assert [r for r, _, _ in itens] == SECOES + [CONTA[0]]
        assert [h for _, h, _ in itens] == ENDERECOS + [CONTA[1]]
        # Sobre, Dados abertos e o dicionário ficam no rodapé
        assert {'Sobre o projeto', 'Dados abertos', 'Dicionário de dados'} <= {r for r, _, _ in rodape(html)}
    assert [r for r, _, atual in cabecalho(inicio) if atual] == ['Mapa']
    assert [(r, h) for r, h, _ in mais_topo(inicio)] == MAIS_TOPO and not mais_topo_marcado(inicio)
    assert 'secao-nav' not in inicio
    # a página inicial já abre com a busca no meio da tela; as outras têm a do cabeçalho
    assert busca_do_topo(inicio) == '' and 'id="q"' in inicio
    form = busca_do_topo(rota)
    assert 'action="/buscar"' in form and 'method="get"' in form and 'role="search"' in form
    assert re.search(r'<label class="sr-only" for="topo-q">[^<]+</label>', form)
    assert re.search(r'<input id="topo-q" name="q"[^>]*type="search"', form)
    assert re.search(r'<button[^>]*type="submit"[^>]*aria-label="Buscar"', form)


def test_celular_tem_barra_de_abas_e_a_folha_mais(cliente_nav):
    html = cliente_nav.get('/').get_data(as_text=True)
    assert [(r, h) for r, h, _ in abas_celular(html)] == ABAS_CELULAR
    assert [r for r, _, atual in abas_celular(html) if atual] == ['Mapa']
    assert re.search(r'<button class="lp-aba" type="button" data-lp-mais aria-controls="lp-mais">', html)
    folha = _bloco(html, '<dialog class="lp-mais"', '</dialog>')
    assert 'id="lp-mais"' in folha and 'aria-labelledby="lp-mais-titulo"' in folha
    assert re.search(r'<form class="lp-mais-busca" action="/buscar" method="get" role="search">', folha)
    assert [(r, h) for r, h, _ in mais(html)] == MAIS          # fora da demonstração não há "Trocar usuário e tours"
    assert not any(atual for _, _, atual in mais(html))


# (endereço, seção do topo, aba, aba do celular, item marcado na folha "Mais" do celular, item marcado no "Mais" do topo)
@pytest.mark.parametrize('endereco, secao, aba, aba_celular, na_folha, no_mais', [
    ('/', 'Mapa', None, 'Mapa', None, None),
    ('/vista', 'Mapa 3D', None, '3D', None, None),
    ('/vista/lista', 'Mapa 3D', None, '3D', None, None),
    ('/rota', 'Ir para uma sala', 'Rota a pé', 'Ir à sala', None, None),
    ('/interior', 'Ir para uma sala', 'Prédios por dentro', 'Ir à sala', None, None),
    ('/camera', 'Câmera', None, 'Câmera', None, None),
    ('/camera/qr', 'Câmera', None, 'Câmera', None, None),
    ('/camera/guia-3d', 'Câmera', None, 'Câmera', None, None),
    ('/ar', 'Câmera', None, 'Câmera', None, None),
    ('/holograma/sala/jersey-nazareno-sala-2', 'Câmera', None, 'Câmera', None, None),
    ('/ocorrencias', 'Reportar', None, None, 'Reportar problema', None),
    ('/ocorrencias/nova', 'Reportar', None, None, 'Reportar problema', None),
    ('/banheiros', None, None, None, 'Banheiros', 'Banheiros'),
    ('/lugares', None, 'Todos os lugares', None, 'Lugares', 'Lugares'),
    ('/buscar?q=jersey', None, 'Todos os lugares', None, 'Lugares', 'Lugares'),
    ('/agora', None, 'Salas agora', None, 'Salas agora', 'Salas agora'),              # rodada 5: no "Mais" também
    ('/agora/piloto', None, 'Salas agora', None, 'Salas agora', 'Salas agora'),
    ('/estacionamentos', None, 'Estacionamentos', None, 'Estacionamentos', 'Estacionamentos'),
    ('/pesquisa', None, 'Pesquisa', None, 'Pesquisa', 'Pesquisa'),
    ('/campus', None, 'No campus', None, 'No campus', 'No campus'),
    ('/historias', None, 'Histórias', None, 'Histórias', 'Histórias'),
    ('/sala/jersey-nazareno-sala-2', None, None, None, 'Lugares', 'Lugares'),      # página de detalhe (a que o QR abre): sem as abas
    ('/local/A07', None, None, None, 'Lugares', 'Lugares'),
    ('/dados', None, None, None, 'Dados abertos', 'Dados abertos'),
    ('/sobre', None, None, None, 'Sobre o projeto', 'Sobre o projeto'),
])
def test_secao_e_aba_marcadas_em_cada_pagina(cliente_nav, endereco, secao, aba, aba_celular, na_folha, no_mais):
    r = cliente_nav.get(endereco)
    assert r.status_code == 200, endereco
    html = r.get_data(as_text=True)
    assert [x for x, _, atual in cabecalho(html) if atual] == ([secao] if secao else [])
    # no computador, o "Mais" do topo fica marcado quando a página atual está dentro dele
    assert [x for x, _, atual in mais_topo(html) if atual] == ([no_mais] if no_mais else [])
    assert mais_topo_marcado(html) == bool(no_mais)
    if aba is None:
        assert abas(html) == []
    else:
        itens = abas(html)
        assert [x for x, _, atual in itens if atual] == [aba]
        assert all(h.startswith('/') for _, h, _ in itens)
    # celular: uma marca só, na barra de abas ou na folha "Mais" (o lp-abas-celular.js marca o botão "Mais")
    assert [x for x, _, atual in abas_celular(html) if atual] == ([aba_celular] if aba_celular else [])
    assert [x for x, _, atual in mais(html) if atual] == ([na_folha] if na_folha else [])


def test_abas_de_cada_secao(cliente_nav):
    rota = [r for r, _, _ in abas(cliente_nav.get('/rota').get_data(as_text=True))]
    lugares = [r for r, _, _ in abas(cliente_nav.get('/lugares').get_data(as_text=True))]
    assert [x for x in rota if x != 'Ir para uma sala'] == ['Rota a pé', 'Prédios por dentro']     # o guia com câmera foi para Câmera
    assert lugares == ['Todos os lugares', 'Salas agora', 'Estacionamentos', 'Pesquisa', 'No campus', 'Histórias']


@pytest.mark.parametrize('tela', ['computador', 'celular'])
def test_toda_pagina_do_menu_antigo_fica_a_dois_cliques_do_inicio(cliente_nav, tela):
    """A partir de /, em até dois cliques: no computador pelo cabeçalho, pelas abas e pelo rodapé; no celular pela barra de
    abas, pela folha "Mais", pelas abas e pelo rodapé (o cabeçalho fica escondido)."""
    vistos, fila = {'/': 0}, deque(['/'])
    while fila:
        atual = fila.popleft()
        if vistos[atual] >= 2:
            continue
        r = cliente_nav.get(atual)
        if r.status_code != 200:
            continue
        html = r.get_data(as_text=True)
        menus = cabecalho(html) + mais_topo(html) if tela == 'computador' else abas_celular(html) + mais(html)
        # rodada 5: os blocos da página inicial e as opções da Câmera também são menus (<nav> com rótulo visível)
        menus += _links(_bloco(html, '<nav class="hub-blocos"')) + _links(_bloco(html, '<nav class="cam-opcoes-nav"'))
        for _, href, _ in menus + abas(html) + rodape(html):
            p = urlsplit(href)
            if p.scheme or p.netloc or not p.path.startswith('/'):
                continue
            if p.path not in vistos:
                vistos[p.path] = vistos[atual] + 1
                fila.append(p.path)
    faltam = [p for p in DOIS_CLIQUES if p not in vistos]
    assert not faltam, faltam
    for pagina, origem in NO_CONTEUDO.items():
        if tela == 'celular':
            assert vistos.get(pagina, 9) <= 1, pagina                    # direto na barra de abas ou na folha "Mais"
        else:
            assert vistos.get(origem, 9) <= 1, origem                    # a página de origem está no cabeçalho
            html = cliente_nav.get(origem).get_data(as_text=True)
            assert re.search(r'<a [^>]*href="%s"' % re.escape(pagina), _bloco(html, '<main id="conteudo"', '</main>')), (pagina, origem)
        assert cliente_nav.get(pagina).status_code == 200, pagina
    for pagina, origem in DENTRO_DA_PAGINA.items():
        html = cliente_nav.get(origem).get_data(as_text=True)
        assert 'href="%s"' % pagina in html, (pagina, origem)
        assert cliente_nav.get(pagina).status_code == 200


def test_area_da_equipe_nao_mostra_as_abas_publicas(cliente_nav):
    html = cliente_nav.get('/equipe/').get_data(as_text=True)
    assert [r for r, _, atual in cabecalho(html) if atual] == ['Equipe']
    assert [r for r, _, atual in mais(html) if atual] == ['Área da equipe']
    assert not any(atual for _, _, atual in abas_celular(html))
    assert 'secao-nav' not in html and 'team-nav' in html


# ------------------------------------------------------------------ no navegador (Edge), sem subir servidor
def _servidor(cliente):
    """Rota do Playwright que entrega as respostas do cliente de teste; outras origens (tiles) recebem 204 vazio."""
    def servir(route):
        p = urlsplit(route.request.url)
        if p.netloc != 'localhost:59999':
            route.fulfill(status=204, body=b'')
            return
        r = cliente.get(p.path + ('?' + p.query if p.query else ''))
        cabecalhos = {k: v for k, v in r.headers.items() if k.lower() not in ('content-length', 'transfer-encoding')}
        route.fulfill(status=r.status_code, headers=cabecalhos, body=r.get_data())
    return servir


MEDIR_TOPO = """() => {
    const caixa = e => { if (!e) return null; const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return null;
                         const r = e.getBoundingClientRect(); return r.width && r.height ? {x: r.left, d: r.right, a: r.height, l: r.width} : null; };
    const nav = document.querySelector('.app-nav');
    const links = [...nav.querySelectorAll(':scope > a, :scope > details > summary')];     // os do "Mais" ficam fechados
    // o rótulo visível (o "Mais" leva "(a página atual está aqui)" só para o leitor de tela, rodada 5)
    const visivel = e => { const c = e.cloneNode(true); c.querySelectorAll('.sr-only').forEach(x => x.remove()); return c.textContent.trim(); };
    return {pagina: document.documentElement.scrollWidth, sobra: nav.scrollWidth - nav.clientWidth,
            nav: caixa(nav), links: links.map(a => ({rotulo: visivel(a), caixa: caixa(a),
                                                     atual: a.getAttribute('aria-current') === 'page' || a.classList.contains('is-atual')})),
            menu: caixa(document.querySelector('[data-menu]')), busca: caixa(document.querySelector('.topo-busca')),
            campo: caixa(document.querySelector('#topo-q')), lupa: caixa(document.querySelector('.topo-busca button')),
            abas: caixa(document.querySelector('.lp-abas')),
            itens_abas: [...document.querySelectorAll('.lp-abas .lp-aba')].map(a => ({rotulo: a.textContent.trim(), caixa: caixa(a),
                         atual: a.getAttribute('aria-current') === 'page' || a.classList.contains('lp-atual')}))};
}"""


def test_cabecalho_cabe_inteiro_do_tablet_ao_computador_e_no_celular_vira_barra_de_abas(cliente_nav):
    """08/12/2026: com a busca no cabeçalho, o menu rolava por dentro (barra invisível) de 901 a 1366 px e "Equipe" ficava
    fora da tela; a 1024 px a página rolava de lado. Agora: 1280 px ou mais, ícones e campo de busca; 1024 a 1279 px, só os
    rótulos e a lupa; 641 a 1023 px, botão "Menu" e a lupa; até 640 px, a barra de abas embaixo."""
    playwright = pytest.importorskip('playwright.sync_api')
    origem = 'http://localhost:59999'            # nenhum servidor nessa porta: o Playwright entrega as respostas do cliente de teste
    esperado_celular = {'/': 'Mapa', '/rota': 'Ir à sala', '/lugares': 'Mais', '/historias': 'Mais', '/ocorrencias': 'Mais',
                        '/equipe/': 'Mais'}
    with playwright.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel='msedge', headless=True)
        except Exception as erro:  # noqa: BLE001
            pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)
        problemas = []
        for largura, altura, tipo in ((1366, 768, 'computador'), (1280, 800, 'computador'), (1024, 768, 'computador'),
                                      (900, 1000, 'tablet'), (768, 1024, 'tablet'), (390, 844, 'celular')):
            celular = tipo == 'celular'
            ctx = nav.new_context(viewport={'width': largura, 'height': altura}, is_mobile=celular, has_touch=celular,
                                  locale='pt-BR', service_workers='block')
            ctx.route('**/*', _servidor(cliente_nav))
            page = ctx.new_page()
            page.on('console', lambda m: problemas.append(m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: problemas.append(str(e)))
            for endereco in PAGINAS_NO_NAVEGADOR:
                page.goto(origem + endereco)
                page.evaluate('document.fonts.ready.then(() => true)')
                m = page.evaluate(MEDIR_TOPO)
                onde = (largura, endereco)
                assert m['pagina'] <= largura, (onde, m['pagina'])                  # nada vaza para os lados da página
                assert [x['rotulo'] for x in m['links']] == SECOES + ['Mais', CONTA[0]], onde
                if tipo == 'computador':
                    assert m['nav'] and m['sobra'] <= 1, (onde, m['sobra'])          # o menu não rola por dentro
                    for x in m['links']:                                            # cada item inteiro na tela
                        assert x['caixa'] and x['caixa']['x'] >= 0 and x['caixa']['d'] <= largura, (onde, x)
                        assert x['caixa']['a'] >= 44, (onde, x)
                    assert sum(x['atual'] for x in m['links']) == 1, onde
                    assert m['menu'] is None and m['abas'] is None, onde
                    if endereco == '/':
                        assert m['busca'] is None, onde
                    else:
                        assert m['lupa'] and m['lupa']['d'] <= largura and m['lupa']['l'] >= 24 and m['lupa']['a'] >= 24, (onde, m['lupa'])
                        assert bool(m['campo']) == (largura >= 1280), (onde, m['campo'])
                elif tipo == 'tablet':
                    assert m['nav'] is None and m['abas'] is None, onde              # o menu abre pelo botão
                    assert m['menu'] and m['menu']['d'] <= largura, (onde, m['menu'])
                    if endereco != '/':
                        assert m['lupa'] and m['lupa']['d'] <= largura and m['campo'] is None, (onde, m['lupa'])
                    botao = page.locator('[data-menu]')
                    assert botao.get_attribute('aria-expanded') == 'false'
                    botao.click()
                    assert botao.get_attribute('aria-expanded') == 'true'
                    aberto = page.evaluate(MEDIR_TOPO)
                    for x in aberto['links']:                                       # lista na largura da tela
                        assert x['caixa'] and x['caixa']['x'] >= 0 and x['caixa']['d'] <= largura and x['caixa']['a'] >= 44, (onde, x)
                    assert aberto['pagina'] <= largura, onde
                    page.keyboard.press('Escape')
                    assert botao.get_attribute('aria-expanded') == 'false'
                else:
                    assert m['nav'] is None and m['menu'] is None and m['busca'] is None, onde
                    assert m['abas'] and m['abas']['d'] <= largura, onde
                    assert [x['rotulo'] for x in m['itens_abas']] == [r for r, _ in ABAS_CELULAR] + ['Mais'], onde
                    for x in m['itens_abas']:
                        assert x['caixa'] and x['caixa']['a'] >= 44 and x['caixa']['l'] >= 44 and x['caixa']['d'] <= largura, (onde, x)
                    assert [x['rotulo'] for x in m['itens_abas'] if x['atual']] == [esperado_celular[endereco]], onde
            if celular:
                # a folha "Mais" abre com a busca (16 px: sem zoom no iPhone) e a área da equipe; Esc fecha e o foco volta
                page.goto(origem + '/rota')
                page.click('[data-lp-mais]')
                folha = page.locator('#lp-mais')
                assert folha.evaluate('d => d.open') and page.locator('[data-lp-mais]').get_attribute('aria-expanded') == 'true'
                assert page.locator('#mais-q').is_visible()
                assert page.evaluate("parseFloat(getComputedStyle(document.querySelector('#mais-q')).fontSize)") >= 16
                equipe = folha.locator('a', has_text='Área da equipe')
                equipe.scroll_into_view_if_needed()
                caixa = equipe.bounding_box()
                assert caixa and caixa['x'] >= 0 and caixa['x'] + caixa['width'] <= largura + 1 and caixa['height'] >= 44
                page.keyboard.press('Escape')
                assert not folha.evaluate('d => d.open')
                assert page.evaluate("document.activeElement.hasAttribute('data-lp-mais')")
            ctx.close()
        nav.close()
    assert not problemas, problemas


def test_mapa_fica_por_baixo_do_cabecalho_e_da_folha_do_celular(cliente_nav):
    """Passada de interface (07/12/2026): as camadas do Leaflet (z-index 200 a 1000) pintavam por cima do cabeçalho fixo
    quando a página rolava e, no celular, por cima da folha do prédio escolhido. O contêiner do mapa isola as camadas.
    08/12/2026: no celular a folha fica acima da barra de abas (a barra cobria os botões da folha)."""
    playwright = pytest.importorskip('playwright.sync_api')
    origem = 'http://localhost:59999'

    def servir(route):
        p = urlsplit(route.request.url)
        if p.netloc != 'localhost:59999':
            route.abort()                                     # tiles e outras origens ficam fora do teste
            return
        r = cliente_nav.get(p.path + ('?' + p.query if p.query else ''))
        cabecalhos = {k: v for k, v in r.headers.items() if k.lower() not in ('content-length', 'transfer-encoding')}
        route.fulfill(status=r.status_code, headers=cabecalhos, body=r.get_data())

    # o que fica por cima num ponto, contando as camadas do mapa (que não recebem clique e o elementFromPoint pularia)
    por_cima = """([alvo, dentro]) => {
        document.querySelectorAll('.leaflet-container *').forEach(e => { e.style.pointerEvents = 'auto'; });
        const r = document.querySelector(alvo).getBoundingClientRect();
        const m = document.querySelector('.leaflet-container').getBoundingClientRect();
        const esq = Math.max(r.left, m.left), dir = Math.min(r.right, m.right);
        const cima = Math.max(r.top, m.top, 0), baixo = Math.min(r.bottom, m.bottom, window.innerHeight);
        if (dir - esq < 4 || baixo - cima < 4) return {sobre_o_mapa: false, alvo: [r.top, r.bottom], mapa: [m.top, m.bottom]};
        const el = document.elementFromPoint((esq + dir) / 2, (cima + baixo) / 2);   // meio da parte do alvo sobre o mapa
        const cadeia = []; for (let x = el; x && cadeia.length < 4; x = x.parentElement) cadeia.push(x.tagName.toLowerCase() + '.' + String(x.className).slice(0, 40));
        return {sobre_o_mapa: true, por_cima: !!(el && el.closest(dentro)), el: cadeia.join(' < '), ponto: [(esq + dir) / 2, (cima + baixo) / 2]}; }"""
    rolar_ate_o_mapa = """() => { const m = document.querySelector('.leaflet-container');
        window.scrollTo(0, m.getBoundingClientRect().top + window.scrollY - 10); }"""

    with playwright.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel='msedge', headless=True)
        except Exception as erro:  # noqa: BLE001
            pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)
        for largura, altura, celular in ((1366, 480, False), (390, 844, True)):   # 480: a sala rola até o mapa no topo
            ctx = nav.new_context(viewport={'width': largura, 'height': altura}, is_mobile=celular, has_touch=celular,
                                  locale='pt-BR', service_workers='block')
            ctx.route('**/*', servir)
            page = ctx.new_page()
            page.goto(origem + '/sala/jersey-nazareno-sala-5')
            page.wait_for_selector('.leaflet-container')
            page.evaluate(rolar_ate_o_mapa)                      # o mini mapa passa por baixo do cabeçalho
            r = page.evaluate(por_cima, ['.app-header .brand', '.app-header'])
            assert r['sobre_o_mapa'] and r['por_cima'], (largura, r)
            if celular:
                page.goto(origem + '/')
                page.wait_for_selector('.leaflet-container')
                page.fill('#q', 'A07')
                page.click('#resultados a[data-tipo="local"]')
                page.wait_for_selector('.selecionado:not([hidden])')
                page.evaluate("document.querySelector('.leaflet-container').scrollIntoView({block: 'end'})")
                r = page.evaluate(por_cima, ['.selecionado .cartao-titulo', '.selecionado'])
                assert r['sobre_o_mapa'] and r['por_cima'], r     # a folha do prédio fica por cima do mapa
                folha = page.locator('.selecionado').bounding_box()
                barra = page.locator('.lp-abas').bounding_box()
                assert folha['y'] + folha['height'] <= barra['y'], (folha, barra)    # e inteira acima da barra de abas
            ctx.close()
        nav.close()


def test_tabela_ordena_so_colunas_com_titulo_visivel(cliente_nav):
    """Passada de interface (07/12/2026): a coluna "Abrir" das plantas (título só para o leitor de tela) ganhava um botão
    de ordenar de 14 px de largura, só com o ícone. As outras colunas continuam ordenáveis."""
    playwright = pytest.importorskip('playwright.sync_api')
    origem = 'http://localhost:59999'

    def servir(route):
        p = urlsplit(route.request.url)
        if p.netloc != 'localhost:59999':
            route.abort()
            return
        r = cliente_nav.get(p.path + ('?' + p.query if p.query else ''))
        cabecalhos = {k: v for k, v in r.headers.items() if k.lower() not in ('content-length', 'transfer-encoding')}
        route.fulfill(status=r.status_code, headers=cabecalhos, body=r.get_data())

    with playwright.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel='msedge', headless=True)
        except Exception as erro:  # noqa: BLE001
            pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR',
                              service_workers='block')
        ctx.route('**/*', servir)
        page = ctx.new_page()
        page.goto(origem + '/equipe/plantas/')                 # modo local sem contas: a equipe abre no próprio computador
        page.wait_for_selector('table thead th button.ordenar')
        colunas = page.evaluate("""() => [...document.querySelector('table thead').rows[0].cells].map(th => ({
            texto: th.textContent.trim(), botao: !!th.querySelector('button.ordenar'),
            largura: th.querySelector('button.ordenar') ? th.querySelector('button.ordenar').getBoundingClientRect().width : null}))""")
        # rodada 6 (Editor, D3): coluna nova "Salas por uso", ordenável pelo total de salas do prédio (data-ordem)
        assert [c['botao'] for c in colunas] == [True, True, True, False], colunas
        assert all(c['largura'] >= 24 for c in colunas if c['botao']), colunas
        assert 'Salas por uso' in colunas[2]['texto'], colunas
        nav.close()
