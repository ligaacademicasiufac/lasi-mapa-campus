"""Rodada 6 (agente Editor, D6) no navegador (Playwright com o Microsoft Edge): o editor da planta só pelo teclado
(escolher a sala na lista, mover com as setas, digitar a largura, trocar o uso pelas setas nos rádios, classificar várias,
desfazer, salvar, Esc solta), o editor a 390 px (sem rolagem lateral; o item escolhido vira uma folha presa embaixo da
tela, com "Fechar") e o axe sem violação séria ou crítica nas telas da equipe (lista de plantas, página do prédio e
editor). Pula se o Playwright, o Edge ou o axe-core faltarem."""
import os
from pathlib import Path
import pytest
import test_interior_dados as demo
from test_interior_e2e import CSP, _elementos, _entrar, _navegador, _vigiar
playwright = pytest.importorskip('playwright.sync_api')
TELAS = ['/equipe/plantas/', '/equipe/plantas/A07', '/equipe/plantas/A07/0']


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    proc, base = demo.servidor_de_demonstracao(tmp_path_factory.mktemp('editor-teclado-e2e') / 'data', demo.porta_livre())
    yield base
    demo.parar_servidor(proc)


def _sala(page, eid='s2'):
    return [e for e in _elementos(page) if e['id'] == eid][0]


def _caixa(sala):
    xs = [p[0] for p in sala['pontos']]
    ys = [p[1] for p in sala['pontos']]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def _foco(page):
    return page.evaluate("() => { const a = document.activeElement; return a ? (a.id || a.getAttribute('data-acao') || a.getAttribute('value') || a.tagName) : ''; }")


def _tab_ate(page, alvo, maximo=60):
    """Aperta Tab até o foco chegar em `alvo` (seletor CSS); falha se não chegar: o caminho existe pelo teclado."""
    for _ in range(maximo):
        if page.evaluate('s => document.activeElement && document.activeElement.matches(s)', alvo):
            return
        page.keyboard.press('Tab')
    raise AssertionError('Tab não chegou em %s (foco em %s)' % (alvo, _foco(page)))


def test_editor_pelo_teclado(servidor):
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
        # escolher a sala pela lista de itens (Tab até o botão e Enter)
        page.focus('#ed-svg')
        _tab_ate(page, '#ed-lista button[data-id="s2"]', 120)
        page.keyboard.press('Enter')
        assert page.is_visible('#ed-item-campos')
        x0, y0, w0, h0 = _caixa(_sala(page))
        # setas movem 0,1 m (Shift: 1 m) com a área de desenho em foco
        page.focus('#ed-svg')
        page.keyboard.press('ArrowRight')
        page.keyboard.press('Shift+ArrowDown')
        x1, y1, w1, h1 = _caixa(_sala(page))
        assert abs(x1 - x0 - 0.1) < 0.011 and abs(abs(y1 - y0) - 1.0) < 0.011 and abs(w1 - w0) < 0.011, (x0, y0, x1, y1)
        # largura digitada: o campo é alcançável por Tab e a área acompanha
        page.focus('#ed-rotulo')
        _tab_ate(page, '#ed-largura')
        page.keyboard.press('Control+a')
        page.keyboard.type('6')
        page.keyboard.press('Tab')
        assert abs(_caixa(_sala(page))[2] - 6.0) < 0.011
        assert 'm²' in page.inner_text('#ed-area')
        # uso: abrir a caixa com Enter e andar pelos rádios com as setas (o rádio marcado muda o uso da sala)
        page.focus('#ed-uso-caixa summary')
        page.keyboard.press('Enter')
        page.keyboard.press('Tab')
        antes = _sala(page).get('uso')
        page.keyboard.press('ArrowDown')
        depois = _sala(page).get('uso')
        assert depois and depois != antes, (antes, depois)
        assert page.inner_text('#ed-uso-atual') != ''
        # classificar várias: abrir, marcar com Espaço, escolher o uso e aplicar com Enter
        page.focus('#ed-varias-caixa summary')
        page.keyboard.press('Enter')
        page.focus('#ed-varias-lista input[value="s3"]')
        page.keyboard.press('Space')
        page.focus('#ed-varias input[name="ed-varias-uso"][value="deposito"]')
        page.keyboard.press('Space')
        assert page.inner_text('#ed-varias-texto') == 'Aplicar a 1 sala' or 'Aplicar a 1' in page.inner_text('#ed-varias-texto')
        page.focus('#ed-varias-aplicar')
        page.keyboard.press('Enter')
        assert _sala(page, 's3')['uso'] == 'deposito'
        # Ctrl+Z desfaz o "Aplicar" de uma vez
        page.focus('#ed-svg')
        page.keyboard.press('Control+z')
        assert _sala(page, 's3').get('uso') != 'deposito'
        # salvar pelo teclado e Esc solta o item
        page.focus('[data-acao="salvar"]')
        page.keyboard.press('Enter')
        page.wait_for_selector('#ed-salvo:has-text("Salvo às")')
        page.focus('#ed-svg')
        page.keyboard.press('Escape')
        assert not page.is_visible('#ed-item-campos')
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp, csp


def test_editor_a_390_px_com_o_item_numa_folha(servidor):
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        _vigiar(page, problemas)
        _entrar(page, servidor)
        page.goto(servidor + '/equipe/plantas/A07/0')
        page.wait_for_selector('#planta-editor:not([hidden])')
        assert page.evaluate('document.documentElement.scrollWidth') <= 391
        assert not page.is_visible('.guia-folha-fechar')                  # sem item escolhido, sem folha
        page.tap('#ed-lista button[data-id="s2"]')
        folha = page.evaluate("""() => { const e = document.getElementById('ed-item'); const r = e.getBoundingClientRect();
            return {pos: getComputedStyle(e).position, topo: r.top, base: r.bottom, largura: r.width}; }""")
        assert folha['pos'] == 'fixed' and folha['base'] <= 845 and folha['topo'] >= 844 * 0.5 and folha['largura'] >= 389, folha
        assert page.is_visible('.guia-folha-fechar')
        assert page.evaluate('document.documentElement.scrollWidth') <= 391
        # os campos da folha rolam dentro dela e respondem ao toque
        page.fill('#ed-largura', '5')
        page.keyboard.press('Tab')
        assert abs(_caixa(_sala(page))[2] - 5.0) < 0.011
        # alvos de toque das ferramentas e da folha com pelo menos 24 px
        pequenos = page.evaluate("""() => [...document.querySelectorAll('.guia-ferramentas button, #ed-item button')]
            .filter(b => b.offsetParent).map(b => b.getBoundingClientRect()).filter(r => r.width < 24 || r.height < 24).length""")
        assert pequenos == 0
        page.tap('.guia-folha-fechar')
        assert not page.is_visible('#ed-item-campos')
        assert page.evaluate("getComputedStyle(document.getElementById('ed-item')).position") != 'fixed'
        assert page.evaluate("document.activeElement && document.activeElement.id") == 'ed-svg'
        nav.close()
    assert not problemas, problemas


def _axe_js():
    """axe-core 4.14.1 em tests/vendor (só para os testes: o app não usa). AXE_JS aponta para outra cópia."""
    candidatos = [os.environ.get('AXE_JS', '')]
    candidatos.append(str(Path(__file__).resolve().parent / 'vendor' / 'axe-core' / 'axe.min.js'))
    for c in candidatos:
        if c and Path(c).is_file():
            return Path(c).read_text(encoding='utf-8')
    pytest.skip('axe-core não encontrado (defina AXE_JS)')


def test_axe_sem_violacao_seria_nas_telas_da_equipe(servidor):
    axe = _axe_js()
    achados = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        for largura, altura, movel in ((1366, 900, False), (390, 844, True)):
            # bypass_csp: só para injetar o axe (a CSP do app não aceita script em linha, e está certo)
            ctx = nav.new_context(viewport={'width': largura, 'height': altura}, is_mobile=movel, has_touch=movel, locale='pt-BR',
                                  bypass_csp=True)
            page = ctx.new_page()
            _entrar(page, servidor)
            for tela in TELAS:
                page.goto(servidor + tela)
                page.wait_for_load_state('load')
                page.add_script_tag(content=axe)
                res = page.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
                    values: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']}}); return r.violations
                    .filter(v => v.impact === 'serious' || v.impact === 'critical').map(v => v.id + ' (' + v.nodes.length + ')'); }""")
                achados += ['%s a %d px: %s' % (tela, largura, v) for v in res]
            ctx.close()
        nav.close()
    assert not achados, achados
