"""Rodada 6 (agente Editor, D2) no navegador (Playwright com o Microsoft Edge): medidas da sala em metros com a área ao
vivo, alça da borda que muda a largura, setas de 10 cm (Shift: 1 m), desfazer, e os avisos das medidas ao vivo (sala
sobreposta, sala fora do contorno). Sem erro de JavaScript nem violação da CSP. Pula se o Playwright ou o Edge faltarem."""
import pytest

import test_interior_dados as demo
from test_interior_e2e import CSP, _elementos, _entrar, _navegador, _tela, _vigiar

playwright = pytest.importorskip('playwright.sync_api')


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    proc, base = demo.servidor_de_demonstracao(tmp_path_factory.mktemp('editor-medidas-e2e') / 'data', demo.porta_livre())
    yield base
    demo.parar_servidor(proc)


def _sala(page, eid='s2'):
    return [e for e in _elementos(page) if e['id'] == eid][0]


def _caixa(sala):
    xs, ys = [p[0] for p in sala['pontos']], [p[1] for p in sala['pontos']]
    return min(xs), min(ys), max(xs), max(ys)


def test_medidas_alcas_setas_e_avisos_ao_vivo(servidor):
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
        assert page.locator('#ed-avisos li[data-regra]').count() == 0          # a planta de demonstração passa nas regras
        page.click('#ed-lista button[data-id="s2"]')
        assert page.input_value('#ed-largura') == '12.00' and page.input_value('#ed-comprimento') == '6.50'
        assert page.inner_text('#ed-area') == 'Área: 78,00 m²'
        # largura digitada: a sala muda na hora e a área acompanha
        page.fill('#ed-largura', '10.5')
        assert _caixa(_sala(page)) == pytest.approx((3.0, 3.1, 13.5, 9.6))
        assert page.inner_text('#ed-area') == 'Área: 68,25 m²'
        # alça da borda leste: arrastar até x = 17 invade a Sala 3 e o aviso aparece ao vivo
        alca = page.locator('[data-borda="e"]')
        assert alca.count() == 1 and page.locator('[data-borda]').count() == 8
        page.evaluate("document.getElementById('ed-svg').scrollIntoView({block: 'center'})")   # o campo rolou a página
        page.mouse.move(*_tela(page, 13.5, 6.35))
        page.mouse.down()
        page.mouse.move(*_tela(page, 15.5, 6.35), steps=3)
        page.mouse.move(*_tela(page, 17.0, 6.35), steps=3)
        page.mouse.up()
        x1 = _caixa(_sala(page))[2]
        assert abs(x1 - 17.0) <= 0.3, x1
        sobre = page.locator('#ed-avisos li[data-regra="sobreposicao"]')
        assert sobre.count() == 1 and 'se sobrepõem' in sobre.inner_text()
        assert 'Impede publicar' in sobre.inner_text()                       # decisão da coordenação (rodada 6)
        # desfazer volta a largura de 10,5 m e o aviso some
        page.focus('#ed-svg')
        page.keyboard.press('Control+z')
        assert _caixa(_sala(page))[2] == pytest.approx(13.5)
        assert page.locator('#ed-avisos li[data-regra="sobreposicao"]').count() == 0
        # setas: 10 cm por toque, 1 m com Shift
        page.click('#ed-lista button[data-id="s2"]')
        page.focus('#ed-svg')
        page.keyboard.press('ArrowRight')
        page.keyboard.press('Shift+ArrowRight')
        assert _caixa(_sala(page))[0] == pytest.approx(4.1)
        page.keyboard.press('Control+z')
        assert _caixa(_sala(page))[0] == pytest.approx(3.0)
        # girar 90 graus em volta do meio: 10,5 x 6,5 vira 6,5 x 10,5; desfazer volta
        page.click('[data-acao="girar"]')
        assert _caixa(_sala(page)) == pytest.approx((5.0, 1.1, 11.5, 11.6))
        page.keyboard.press('Control+z')
        assert _caixa(_sala(page)) == pytest.approx((3.0, 3.1, 13.5, 9.6))
        # duplicar: a cópia encosta à direita, sem a ligação com o cadastro, e invade a Sala 3 (aviso ao vivo)
        antes = len(_elementos(page))
        page.click('[data-acao="duplicar"]')
        novos = [e for e in _elementos(page) if e['tipo'] == 'sala' and e['id'] not in ('s2', 's3', 's9')]
        assert len(_elementos(page)) == antes + 1 and len(novos) == 1 and novos[0]['sala'] == ''
        assert _caixa(novos[0]) == pytest.approx((13.5, 3.1, 24.0, 9.6))
        assert page.locator('#ed-avisos li[data-regra="sobreposicao"]').count() == 1
        page.keyboard.press('Control+z')
        assert len(_elementos(page)) == antes and page.locator('#ed-avisos li[data-regra="sobreposicao"]').count() == 0
        page.click('#ed-lista button[data-id="s2"]')
        # dividir ao meio (na direção mais comprida) e juntar de novo com a vizinha
        page.click('[data-acao="dividir"]')
        novos = [e for e in _elementos(page) if e['tipo'] == 'sala' and e['id'] not in ('s2', 's3', 's9')]
        assert len(novos) == 1 and _caixa(novos[0]) == pytest.approx((8.25, 3.1, 13.5, 9.6))
        assert _caixa(_sala(page)) == pytest.approx((3.0, 3.1, 8.25, 9.6))
        page.click('#ed-lista button[data-id="s2"]')
        page.click('[data-acao="juntar"]')
        assert len(_elementos(page)) == antes and _caixa(_sala(page)) == pytest.approx((3.0, 3.1, 13.5, 9.6))
        assert _sala(page)['sala'] == demo.SALAS['s2']                       # a sala juntada segue ligada ao cadastro
        # posição digitada para fora do prédio: o aviso do contorno diz o canto
        page.fill('#ed-y', '-3')
        fora = page.locator('#ed-avisos li[data-regra="contorno"]')
        assert fora.count() == 1 and 'sai do contorno do prédio' in fora.inner_text()
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp, csp


def _puxar(page, de, para, alt=False):
    """Arrasta uma alça de `de` até `para` (metros) e devolve a linha das coordenadas lida antes de soltar."""
    page.mouse.move(*_tela(page, *de))
    if alt:
        page.keyboard.down('Alt')
    page.mouse.down()
    page.mouse.move(*_tela(page, (de[0] + para[0]) / 2, (de[1] + para[1]) / 2), steps=2)
    page.mouse.move(*_tela(page, *para), steps=2)
    onde = page.inner_text('#ed-coordenadas')
    page.mouse.up()
    if alt:
        page.keyboard.up('Alt')
    return onde


def test_alcas_encaixam_na_parede_no_corredor_no_canto_e_na_grade(servidor):
    """D2.6c: a alça encaixa na parede da sala vizinha, na beira da faixa do corredor (eixo em y = 10,6 m, faixa de
    1,2 m), no canto de outra sala e, longe de tudo, na grade escolhida; com Alt, solta sem encaixar."""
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
        page.fill('#ed-largura', '10.5')                               # Sala 2 de x = 3 a 13,5; a Sala 3 começa em 15
        page.evaluate("document.getElementById('ed-svg').scrollIntoView({block: 'center'})")
        assert 9 * page.evaluate("(() => { const s = document.getElementById('ed-svg'), r = s.getBoundingClientRect();"
                                 " const v = s.viewBox.baseVal; return Math.max(v.width / r.width, v.height / r.height); })()") >= 0.4
        # parede: solta a 20 cm da parede da Sala 3 e encosta nela
        onde = _puxar(page, (13.5, 6.35), (14.8, 6.35))
        assert _caixa(_sala(page))[2] == 15.0 and 'na parede' in onde, (_caixa(_sala(page)), onde)
        # corredor: a borda sul para na beira da faixa (10,6 - 0,6 = 10,0), não no eixo
        onde = _puxar(page, (9.0, 9.6), (9.0, 9.85))
        assert _caixa(_sala(page))[3] == 10.0 and 'na beira do corredor' in onde, (_caixa(_sala(page)), onde)
        # grade de 25 cm: longe de tudo, a borda cai no múltiplo mais perto
        onde = _puxar(page, (15.0, 6.55), (11.3, 6.55))
        assert _caixa(_sala(page))[2] == 11.25 and 'na grade' in onde, (_caixa(_sala(page)), onde)
        # grade de 50 cm
        page.select_option('#ed-grade-passo', '0.5')
        _puxar(page, (11.25, 6.55), (10.9, 6.55))
        assert _caixa(_sala(page))[2] == 11.0
        # Alt: solta onde o ponteiro está, sem encaixe
        onde = _puxar(page, (11.0, 6.55), (11.37, 6.55), alt=True)
        x1 = _caixa(_sala(page))[2]
        assert abs(x1 - 11.37) <= 0.15 and x1 not in (11.0, 11.5) and 'na ' not in onde and 'no canto' not in onde, (x1, onde)
        # canto: a alça do canto sudeste vai até o canto da Sala 3 e a sala volta ao tamanho do cadastro
        c = _caixa(_sala(page))
        onde = _puxar(page, (c[2], c[3]), (14.8, 9.75))
        assert _caixa(_sala(page)) == (3.0, 3.1, 15.0, 9.6) and 'no canto' in onde, (_caixa(_sala(page)), onde)
        csp = page.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp, csp
