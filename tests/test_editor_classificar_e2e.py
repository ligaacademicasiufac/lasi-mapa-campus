"""Rodada 6 (agente Editor, D3 e D4) no navegador (Playwright com o Microsoft Edge): classificar uma sala (uso com cor e
ícone, número, capacidade, acessível), classificar várias de uma vez (desfazer volta), salvar guarda tudo, e a prévia
3D do andar que só carrega o three.js quando aberta e acompanha o rascunho. Pula se o Playwright ou o Edge faltarem."""
import pytest

import test_interior_dados as demo
from test_interior_e2e import CSP, _elementos, _entrar, _navegador, _vigiar

playwright = pytest.importorskip('playwright.sync_api')


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    proc, base = demo.servidor_de_demonstracao(tmp_path_factory.mktemp('editor-classificar-e2e') / 'data', demo.porta_livre())
    yield base
    demo.parar_servidor(proc)


def _sala(page, eid='s2'):
    return [e for e in _elementos(page) if e['id'] == eid][0]


def test_classificar_uma_e_varias_salas(servidor):
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR')
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        _vigiar(page, problemas)
        _entrar(page, servidor)
        page.goto(servidor + '/equipe/plantas/A07/0')
        page.wait_for_selector('#planta-editor:not([hidden])')
        page.click('#ed-lista button[data-id="s2"]')
        assert page.locator('#ed-uso input[name="ed-uso"]').count() == 13
        assert page.inner_text('#ed-uso-atual') == 'Sala de aula'                # o uso que vale hoje, com a caixa fechada
        page.click('#ed-uso-caixa summary')
        page.check('#ed-uso input[value="informatica"]')
        assert _sala(page)['uso'] == 'informatica' and page.inner_text('#ed-uso-atual') == 'Laboratório de informática'
        assert page.locator('#ed-svg polygon.ed-sala[data-uso="informatica"]').count() == 1      # a cor do uso na planta
        page.fill('#ed-numero', '105')
        page.fill('#ed-capacidade', '40')
        page.select_option('#ed-acessivel', 'sim')
        s = _sala(page)
        assert (s['numero'], s['capacidade'], s['acessivel']) == ('105', 40, True)
        # várias de uma vez
        page.click('#ed-varias-caixa summary')
        page.check('#ed-varias-lista input[value="s2"]')
        page.check('#ed-varias-lista input[value="s3"]')
        assert page.inner_text('#ed-varias-texto') == 'Aplicar a 2 salas'
        page.check('#ed-varias input[name="ed-varias-uso"][value="deposito"]')
        page.select_option('#ed-varias-acessivel', 'nao')
        page.click('#ed-varias-aplicar')
        assert [(_sala(page, i)['uso'], _sala(page, i)['acessivel']) for i in ('s2', 's3')] == [('deposito', False)] * 2
        assert page.locator('#ed-svg polygon.ed-sala[data-uso="deposito"]').count() == 2
        page.focus('#ed-svg')
        page.keyboard.press('Control+z')
        assert _sala(page, 's2')['uso'] == 'informatica' and _sala(page, 's3').get('uso') != 'deposito'
        # salvar: o servidor guarda número, capacidade, acessível e uso
        page.click('[data-acao="salvar"]')
        page.wait_for_selector('#ed-salvo:has-text("Salvo às")')
        page.reload()
        page.wait_for_selector('#planta-editor:not([hidden])')
        s = _sala(page)
        assert (s['uso'], s['numero'], s['capacidade'], s['acessivel']) == ('informatica', '105', 40, True)
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp, csp


ARGS_3D = ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist']   # WebGL do Edge sem tela
SEM_WEBGL = """(() => { const g = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (t, ...r) { return /webgl/.test(t) ? null : g.call(this, t, ...r); }; })()"""


def test_previa_3d_so_carrega_ao_abrir_acompanha_o_rascunho_e_cai_no_2d_sem_webgl(servidor):
    problemas, pedidos = [], []
    with playwright.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel='msedge', headless=True, args=ARGS_3D)
        except Exception as erro:  # noqa: BLE001
            pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR')
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        _vigiar(page, problemas)
        page.on('request', lambda r: pedidos.append(r.url))
        _entrar(page, servidor)
        page.goto(servidor + '/equipe/plantas/A07/0')
        page.wait_for_selector('#planta-editor:not([hidden])')
        assert not [u for u in pedidos if 'three' in u or 'maquete' in u or 'planta-previa' in u]   # página leve
        page.click('#ed-previa-caixa summary')
        page.wait_for_selector('#ed-previa-caixa[data-modo]')
        assert page.get_attribute('#ed-previa-caixa', 'data-modo') == '3d', page.inner_text('#ed-previa-estado')
        assert any('three.module' in u for u in pedidos) and any('/js/maquete.js' in u for u in pedidos)
        assert page.is_visible('#ed-previa-canvas') and not page.is_visible('#ed-previa-2d')
        n = int(page.get_attribute('#ed-previa-caixa', 'data-atualizacoes'))
        page.click('#ed-lista button[data-id="s3"]')
        page.click('#ed-uso-caixa summary')
        page.check('#ed-uso input[value="auditorio"]')
        page.wait_for_function("n => parseInt(document.getElementById('ed-previa-caixa').dataset.atualizacoes, 10) > n", arg=n)
        csp = page.evaluate('window.__csp')
        # sem WebGL: a mesma prévia em 2D (SVG), uma figura por sala na cor do uso
        ctx2 = nav.new_context(viewport={'width': 1366, 'height': 900}, locale='pt-BR')
        ctx2.add_init_script(CSP)
        ctx2.add_init_script(SEM_WEBGL)
        page2 = ctx2.new_page()
        _vigiar(page2, problemas)
        _entrar(page2, servidor)
        page2.goto(servidor + '/equipe/plantas/A07/0')
        page2.wait_for_selector('#planta-editor:not([hidden])')
        page2.click('#ed-previa-caixa summary')
        page2.wait_for_selector('#ed-previa-caixa[data-modo="2d"]')
        salas = sum(1 for e in _elementos(page2) if e['tipo'] == 'sala')
        assert page2.locator('#ed-previa-2d polygon[data-uso]').count() == salas > 0
        assert 'não mostra 3D' in page2.inner_text('#ed-previa-estado')
        csp2 = page2.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp and not csp2, (csp, csp2)
