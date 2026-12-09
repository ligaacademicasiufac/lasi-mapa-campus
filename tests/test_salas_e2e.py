"""Rodada 5 (08/12/2026, agente Salas), no Microsoft Edge (Playwright): a planta legível no celular, o passo a passo até
a sala e a tarefa principal só com o teclado (o briefing interno da equipe B.2 e o briefing interno da equipe S4).

O Playwright recebe as respostas do cliente de teste do Flask (sem servidor); o banco é o da demonstração, com as
plantas sugeridas. Outras origens (fundo do mapa) recebem 204 vazio.
"""
from urllib.parse import urlsplit

import pytest

import config
import demonstracao
from app import create_app
from conftest import LOCAL, VARIAVEIS

ORIGEM = 'http://localhost:59997'
ROTA = '/ir/sala:jersey-nazareno-sala-5?de=local:A06'

# rótulos de sala que aparecem e o tamanho deles na tela (font-size x escala do desenho)
ROTULOS = """(seletor) => {
  const svg = [...document.querySelectorAll(seletor)].find(s => s.getClientRects().length && getComputedStyle(s).display !== 'none');
  if (!svg) return null;
  const r = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal;
  const k = Math.min(r.width / vb.width, r.height / vb.height);
  const vis = [...svg.querySelectorAll('text.guia-rotulo')].filter(t => getComputedStyle(t).display !== 'none');
  const caixa = svg.closest('.guia-planta-caixa').getBoundingClientRect();
  return {largura: r.width, caixa: caixa.width, rotulos: vis.length,
          menor: Math.min(...vis.map(t => parseFloat(t.getAttribute('font-size')) * k)),
          icones: [...svg.querySelectorAll('.guia-ponto:not(.is-escondido) .guia-icone')].map(g => g.getBoundingClientRect().width),
          nomes: vis.map(t => t.textContent)};
}"""
LATERAL = "() => document.documentElement.scrollWidth - window.innerWidth"
FOCO = """() => {
  const e = document.activeElement;
  if (!e || e === document.body) return {tag: 'body'};
  const s = getComputedStyle(e);
  const contorno = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2 && s.outlineColor !== 'rgba(0, 0, 0, 0)';
  return {tag: e.tagName.toLowerCase(), id: e.id || '', texto: (e.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 60),
          href: e.getAttribute('href') || '', visivel: contorno || (s.boxShadow && s.boxShadow !== 'none')};
}"""


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS:
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('salas-e2e')
        cfg = config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
                               'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
                               'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'TILE_URL': '', 'HOST': '127.0.0.1',
                               'SECRET_KEY': 'chave-de-teste-das-salas-e2e'})
        demonstracao.montar(cfg, avisar=lambda *_: None)
        yield create_app(cfg)


def _servidor(cliente):
    def servir(route):
        p = urlsplit(route.request.url)
        if p.netloc != urlsplit(ORIGEM).netloc:
            route.fulfill(status=204, body=b'')
            return
        r = cliente.get(p.path + ('?' + p.query if p.query else ''))
        cabecalhos = {k: v for k, v in r.headers.items() if k.lower() not in ('content-length', 'transfer-encoding')}
        route.fulfill(status=r.status_code, headers=cabecalhos, body=r.get_data())
    return servir


@pytest.fixture(scope='module')
def navegador():
    playwright = pytest.importorskip('playwright.sync_api')
    with playwright.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel='msedge', headless=True)
        except Exception as erro:  # noqa: BLE001
            pytest.skip('Microsoft Edge indisponível: %s' % erro)
        yield nav
        nav.close()


def _pagina(navegador, demo, largura, altura=844):
    c = demo.test_client()
    c.environ_base.update(LOCAL)
    celular = largura < 700
    ctx = navegador.new_context(viewport={'width': largura, 'height': altura}, locale='pt-BR', is_mobile=celular, has_touch=celular,
                                reduced_motion='reduce')
    page = ctx.new_page()
    erros = []
    page.on('pageerror', lambda e: erros.append(str(e)))
    page.route('**/*', _servidor(c))
    return ctx, page, erros


def test_planta_em_pe_ocupa_a_largura_do_celular_com_nomes_de_13_px_ou_mais(navegador, demo):
    ctx, page, erros = _pagina(navegador, demo, 390)
    try:
        page.goto(ORIGEM + '/interior/A07', wait_until='load')
        m = page.evaluate(ROTULOS, 'svg.guia-planta')
        assert m is not None and 'em-pe' in page.evaluate("() => [...document.querySelectorAll('svg.guia-planta')].find(s => s.getClientRects().length).getAttribute('class')")
        assert m['largura'] >= 0.9 * m['caixa'] and m['caixa'] >= 320         # a planta enche a largura
        assert m['rotulos'] >= 12 and m['menor'] >= 12.9                       # nomes simples, nenhum menor que 13 px
        assert any(n.startswith('Sala ') for n in m['nomes']) and not any('A07-' in n for n in m['nomes'])
        assert m['icones'] and min(m['icones']) >= 24                         # ícones de pelo menos 24 px
        assert page.evaluate(LATERAL) <= 1
        page.click('button.guia-ampliar')                                       # "Ampliar": tela cheia com + e −
        assert page.evaluate("() => document.querySelector('.guia-planta-caixa').classList.contains('is-ampliada')")
        page.click('button.guia-mais')
        depois = page.evaluate(ROTULOS, 'svg.guia-planta')
        assert depois['rotulos'] >= 1 and depois['menor'] >= 12.9
        page.keyboard.press('Escape')
        assert not page.evaluate("() => document.querySelector('.guia-planta-caixa').classList.contains('is-ampliada')")
        assert not erros
    finally:
        ctx.close()


def test_planta_no_computador_tem_a_largura_toda(navegador, demo):
    ctx, page, erros = _pagina(navegador, demo, 1366, 768)
    try:
        page.goto(ORIGEM + '/interior/A07', wait_until='load')
        m = page.evaluate(ROTULOS, 'svg.guia-planta')
        assert m['largura'] >= 1000 and m['rotulos'] >= 15 and m['menor'] >= 12.9
        assert page.evaluate(LATERAL) <= 1 and not erros
    finally:
        ctx.close()


def test_passo_a_passo_no_celular_troca_o_desenho_e_o_andar_sozinho(navegador, demo):
    ctx, page, erros = _pagina(navegador, demo, 390)
    try:
        # rodada 6: aparelho capaz vê a maquete nos passos de dentro (test_maquete_e2e.py); aqui fica o caminho 2D, o do
        # aparelho fraco (pouca memória) e o de quem toca em "Planta 2D"
        page.add_init_script("Object.defineProperty(Navigator.prototype, 'deviceMemory', { get: () => 1 });")
        page.goto(ORIGEM + ROTA, wait_until='load')
        total = int(page.get_attribute('#tour-ir-passo', 'data-total'))
        assert page.inner_text('#ir-passo-contador') == 'Passo 1 de %d' % total
        assert page.is_visible('.ir-vista[data-vista="ir-campus"]')
        vistos = []
        for k in range(1, total):
            page.click('#ir-proximo')
            assert page.inner_text('#ir-passo-contador') == 'Passo %d de %d' % (k + 1, total)
            vistos.append(page.evaluate("() => [...document.querySelectorAll('.ir-vista')].filter(v => !v.hidden).map(v => v.dataset.vista)"))
            m = page.evaluate(ROTULOS, '.ir-vista:not([hidden]) svg.guia-planta')
            assert m is None or m['rotulos'] == 0 or m['menor'] >= 12.9
        assert vistos[-1] == ['ir-andar-a07-1'] and ['ir-andar-a07-0'] in vistos     # entra no térreo, chega no 1º andar
        assert page.inner_text('#ir-passo-instrucao') == 'Você chegou: Sala 5' and page.is_disabled('#ir-proximo')
        assert page.evaluate("() => document.querySelector('.ir-pilha li.is-destino').classList.contains('is-agora')")
        page.keyboard.press('ArrowLeft')                                        # setas do teclado também
        assert page.inner_text('#ir-passo-contador') == 'Passo %d de %d' % (total - 1, total)
        assert page.evaluate(LATERAL) <= 1 and not erros
    finally:
        ctx.close()


def test_sem_rolagem_lateral_a_320_px(navegador, demo):
    ctx, page, erros = _pagina(navegador, demo, 320, 568)
    try:
        for caminho in ('/ir', '/ir?q=sala+5', ROTA, '/interior/A07', '/ir/banheiro_acessivel'):
            page.goto(ORIGEM + caminho, wait_until='load')
            assert page.evaluate(LATERAL) <= 1, caminho
        assert not erros
    finally:
        ctx.close()


def test_ir_para_uma_sala_so_com_o_teclado(navegador, demo):
    ctx, page, erros = _pagina(navegador, demo, 1366, 768)
    problemas = []

    def tab_ate(achou, onde, limite=60):
        for _ in range(limite):
            page.keyboard.press('Tab')
            f = page.evaluate(FOCO)
            if f['tag'] != 'body' and not f['visivel']:
                problemas.append((onde, f))
            if achou(f):
                return f
        raise AssertionError('não chegou pelo Tab em %s' % onde)
    try:
        page.goto(ORIGEM + '/ir', wait_until='load')
        tab_ate(lambda f: f['id'] == 'ir-q', 'busca')
        page.keyboard.type('sala 5 a07')
        with page.expect_navigation(wait_until='load'):
            page.keyboard.press('Enter')
        tab_ate(lambda f: f['tag'] == 'a' and '/ir/sala:jersey-nazareno-sala-5' in f['href'], 'resultado')
        with page.expect_navigation(wait_until='load'):
            page.keyboard.press('Enter')
        assert page.text_content('h1').strip() == 'Sala 5'                     # (o h1 aparece em maiúsculas pelo CSS)
        tab_ate(lambda f: f['tag'] == 'summary' and 'Um prédio' in f['texto'], 'de onde você sai')
        page.keyboard.press('Enter')
        tab_ate(lambda f: f['id'] == 'ir-predio', 'lista de prédios')
        page.select_option('#ir-predio', 'local:A06')                          # o mesmo que as setas no <select>
        tab_ate(lambda f: f['tag'] == 'button' and f['texto'] == 'Usar', 'usar o prédio')
        with page.expect_navigation(wait_until='load'):
            page.keyboard.press('Enter')
        assert 'Passo 1 de' in page.inner_text('#ir-passo-contador')
        tab_ate(lambda f: f['id'] == 'ir-proximo', 'próximo passo')
        page.keyboard.press('Enter')
        assert 'Passo 2 de' in page.inner_text('#ir-passo-contador')
        assert not problemas, problemas[:3]
        assert not erros
    finally:
        ctx.close()
