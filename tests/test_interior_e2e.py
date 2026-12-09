"""Pacote B (Guia): editor da planta e vista por dentro no navegador (Playwright com o Microsoft Edge), em produção.

Editor: corredor com cliques, sala arrastando, porta que encaixa na parede, entrada no contorno, item escolhido pela
lista e movido pelas setas do teclado, banheiro desenhado só com o teclado (cursor + Enter), desfazer e refazer,
propriedades, salvar, recarregar e conferir; no celular, uma porta com toque. Vista pública: cartão do passo a passo
(Próximo troca a instrução e o andar da planta), planta ampliada no celular. Sem erro de JavaScript nem violação da CSP.
Pula se o Playwright ou o Edge faltarem.
"""
import pytest

import test_interior_dados as demo

playwright = pytest.importorskip('playwright.sync_api')
CSP = "window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"


@pytest.fixture(scope='module')
def servidor(tmp_path_factory):
    proc, base = demo.servidor_de_demonstracao(tmp_path_factory.mktemp('guia-editor-e2e') / 'data', demo.porta_livre())
    yield base
    demo.parar_servidor(proc)


def _navegador(p):
    try:
        return p.chromium.launch(channel='msedge', headless=True)
    except Exception as erro:  # noqa: BLE001
        pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)


def _vigiar(page, problemas):
    page.on('console', lambda m: problemas.append('console: %s' % m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: problemas.append('pageerror: %s' % e))


def _entrar(page, base):
    page.goto(base + '/entrar')
    page.fill('#email', demo.EMAIL)
    page.fill('#senha', demo.SENHA)
    page.get_by_role('button', name='Entrar').click()
    page.wait_for_url('**/equipe/')


def _tela(page, x, y):
    """Ponto da planta (metros) -> ponto da tela (pixels), pela matriz do próprio SVG."""
    return page.evaluate("""([x, y]) => { const s = document.getElementById('ed-svg'), p = s.createSVGPoint(); p.x = x; p.y = y;
      const q = p.matrixTransform(s.getScreenCTM()); return [q.x, q.y]; }""", [x, y])


def _elementos(page):
    return page.evaluate('window.PlantaEditor.els')


def _perto(a, b, tol=0.3):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def test_editor_com_mouse_teclado_e_toque(servidor):
    base = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR')
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        _vigiar(page, problemas)
        _entrar(page, base)
        page.goto(base + '/equipe/plantas/A07/2')                     # 2º andar, ainda vazio
        page.wait_for_selector('#planta-editor:not([hidden])')
        assert page.get_attribute('[data-ferramenta="corredor"]', 'aria-pressed') == 'true'   # andar vazio começa no corredor
        # corredor: dois cliques e um terceiro no mesmo ponto para concluir
        for x, y in ((10, 10.5), (60, 10.5), (60, 10.5)):
            page.mouse.click(*_tela(page, x, y))
        els = _elementos(page)
        assert [e['tipo'] for e in els] == ['corredor'] and _perto(els[0]['pontos'][0], (10, 10.5)) and _perto(els[0]['pontos'][1], (60, 10.5))
        # sala arrastando de um canto ao outro
        page.click('[data-ferramenta="sala"]')
        page.mouse.move(*_tela(page, 12, 4))
        page.mouse.down()
        page.mouse.move(*_tela(page, 16, 7), steps=4)
        page.mouse.move(*_tela(page, 20, 9.5), steps=4)
        page.mouse.up()
        sala = [e for e in _elementos(page) if e['tipo'] == 'sala'][0]
        assert len(sala['pontos']) == 4 and _perto(sala['pontos'][0], (12, 4)) and _perto(sala['pontos'][2], (20, 9.5))
        # porta: encaixa na parede de baixo da sala; entrada: encaixa no contorno do prédio (x = 3)
        page.click('[data-ferramenta="porta"]')
        page.mouse.click(*_tela(page, 16.05, 9.62))
        page.click('[data-ferramenta="entrada"]')
        page.mouse.click(*_tela(page, 3.1, 10.5))
        els = {e['tipo']: e for e in _elementos(page)}
        assert abs(els['porta']['ponto'][1] - 9.5) < 0.01 and abs(els['entrada']['ponto'][0] - 3.0) < 0.05
        assert els['entrada']['rotulo'] == 'Entrada principal' and els['entrada']['principal'] is True
        # propriedades da sala: nome e sala do cadastro
        page.click('#ed-lista button[data-id="%s"]' % sala['id'])
        page.fill('#ed-rotulo', 'Sala de demonstração')
        page.select_option('#ed-sala', 'jersey-nazareno-sala-4')
        sala = [e for e in _elementos(page) if e['tipo'] == 'sala'][0]
        assert sala['rotulo'] == 'Sala de demonstração' and sala['sala'] == 'jersey-nazareno-sala-4'
        # teclado: a porta escolhida pela lista anda 0,1 m por seta e 1 m com Shift (rodada 6; o cursor segue 0,5 m e 0,1 m)
        porta_id = els['porta']['id']
        page.click('#ed-lista button[data-id="%s"]' % porta_id)
        page.focus('#ed-svg')
        for tecla in ('ArrowRight', 'ArrowRight', 'Shift+ArrowRight'):
            page.keyboard.press(tecla)
        porta = [e for e in _elementos(page) if e['id'] == porta_id][0]
        assert abs(porta['ponto'][0] - (els['porta']['ponto'][0] + 1.2)) < 0.01
        # banheiro só com o teclado: B escolhe a ferramenta, as setas levam o cursor e Enter desenha
        page.keyboard.press('Escape')
        page.keyboard.press('b')
        assert page.get_attribute('[data-ferramenta="banheiro"]', 'aria-pressed') == 'true'
        for _ in range(4):
            page.keyboard.press('ArrowUp')
        page.keyboard.press('Enter')
        banheiros = [e for e in _elementos(page) if e['tipo'] == 'banheiro']
        assert len(banheiros) == 1
        page.keyboard.press('Control+z')
        assert not [e for e in _elementos(page) if e['tipo'] == 'banheiro']
        page.keyboard.press('Control+y')
        assert [e for e in _elementos(page) if e['tipo'] == 'banheiro']
        page.wait_for_timeout(120)
        assert page.text_content('#ed-anuncio') == 'Refeito.'              # o leitor de tela ouve cada ação (aria-live)
        total = len(_elementos(page))
        page.fill('#ed-fonte', 'Demonstração LASI: teste do editor')
        page.click('[data-acao="salvar"]')
        page.wait_for_selector('#ed-salvo:has-text("Salvo às")')
        assert 'versão 1, rascunho' in page.inner_text('#ed-salvo')
        assert page.locator('#ed-avisos li').count() >= 1                 # a conferência roda no servidor
        page.reload()
        page.wait_for_selector('#planta-editor:not([hidden])')
        assert len(_elementos(page)) == total and 'Rascunho carregado' in page.inner_text('#ed-salvo')
        csp = page.evaluate('window.__csp')
        # no celular: uma porta com toque
        cel = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        cel.add_init_script(CSP)
        tel = cel.new_page()
        _vigiar(tel, problemas)
        _entrar(tel, base)
        tel.goto(base + '/equipe/plantas/A07/2')
        tel.wait_for_selector('#planta-editor:not([hidden])')
        tel.click('[data-ferramenta="porta"]')
        tel.evaluate("document.getElementById('ed-svg').scrollIntoView({block: 'center'})")
        antes = len(_elementos(tel))
        tel.touchscreen.tap(*_tela(tel, 40, 10.6))
        assert len(_elementos(tel)) == antes + 1
        assert tel.evaluate('document.documentElement.scrollWidth') <= 400
        csp += tel.evaluate('window.__csp')
        nav.close()
    assert not problemas, problemas
    assert not csp, csp


def test_vista_por_dentro_passo_a_passo_e_celular(servidor):
    base = servidor
    problemas = []
    with playwright.sync_playwright() as p:
        nav = _navegador(p)
        ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR')
        ctx.add_init_script(CSP)
        page = ctx.new_page()
        _vigiar(page, problemas)
        page.goto(base + '/interior/A07?para=sala:jersey-nazareno-sala-5')
        assert page.inner_text('#guia-cartao-instrucao') == 'Entre e siga em frente'
        assert page.is_visible('#andar-0') and page.is_hidden('#andar-1')
        page.click('#guia-proximo')
        assert page.inner_text('#guia-cartao-instrucao') == 'Vire à direita' and page.inner_text('#guia-cartao-metros') == '9 m'
        assert page.locator('.guia-rota-linha.is-atual[data-passo="1"]').count() >= 1
        page.click('#guia-proximo')
        assert page.inner_text('#guia-cartao-instrucao') == 'Suba a escada até o 1º andar'
        assert page.is_visible('#andar-1') and page.is_hidden('#andar-0')       # a planta troca de andar sozinha
        assert page.get_attribute('#guia-cartao-seta', 'data-seta') == 'subir'
        page.click('#guia-passos li[data-passo="4"]')
        assert page.inner_text('#guia-cartao-instrucao') == 'Chegou: Sala 5' and page.is_disabled('#guia-proximo')
        page.click('[data-guia-abas] [data-andar="0"]')
        assert page.is_visible('#andar-0')
        csp = page.evaluate('window.__csp')
        cel = nav.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='pt-BR')
        tel = cel.new_page()
        _vigiar(tel, problemas)
        tel.goto(base + '/interior/A07?aqui=Q0002&para=banheiro_acessivel')
        assert 'Você está aqui' in tel.inner_text('main')
        botao = tel.locator('#andar-0 .guia-ampliar')
        botao.click()
        assert botao.get_attribute('aria-pressed') == 'true' and 'is-ampliada' in tel.get_attribute('#andar-0 .guia-planta-caixa', 'class')
        assert tel.evaluate('document.documentElement.scrollWidth') <= 400
        nav.close()
    assert not problemas, problemas
    assert not csp, csp
