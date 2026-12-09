"""Só pelo teclado (rodada 5, 08/12/2026, agente Descoberta; o briefing interno da equipe B.2): a tarefa pública principal do
mapa, achar a sala e o guia dela, feita com Tab, Enter e Esc no Microsoft Edge (Playwright), com o foco sempre visível
e sem armadilha.

Caminho: inicial > "Pular para o conteúdo" > cabeçalho "Câmera" > "Ler o QR da porta" > código impresso embaixo do QR
(Q0002) > página da sala (o convite do guia 3D em destaque, porque veio pelo QR) > guia 3D. No meio, o "Mais" do
cabeçalho abre com Enter e fecha com Esc, com o foco de volta no botão.
"""
import re
from urllib.parse import urljoin, urlsplit

import pytest

import config
import demonstracao
from app import create_app
from conftest import LOCAL, VARIAVEIS

ORIGEM = 'http://localhost:59998'

# o foco aparece: contorno (outline) que não é transparente, ou, nos campos, a sombra da borda
FOCO = """() => {
  const e = document.activeElement;
  if (!e || e === document.body) return {tag: 'body'};
  const s = getComputedStyle(e);
  const contorno = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2 && s.outlineColor !== 'rgba(0, 0, 0, 0)' && s.outlineColor !== 'transparent';
  const sombra = s.boxShadow && s.boxShadow !== 'none';
  const r = e.getBoundingClientRect();
  return {tag: e.tagName.toLowerCase(), id: e.id || '', texto: (e.textContent || e.value || '').replace(/\\s+/g, ' ').trim().slice(0, 60),
          href: e.getAttribute('href') || '', visivel: contorno || sombra, caixa: r.width > 0 && r.height > 0,
          dentro: r.bottom > 0 && r.top < innerHeight};
}"""


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS:
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('teclado')
        cfg = config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
                               'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
                               'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'TILE_URL': '', 'HOST': '127.0.0.1',
                               'SECRET_KEY': 'chave-de-teste-do-teclado'})
        demonstracao.montar(cfg, avisar=lambda *_: None)
        yield create_app(cfg)


def _servidor(cliente, falhas):
    """O Playwright recebe as respostas do cliente de teste (sem servidor); outras origens (fundo do mapa): 204 vazio.
    Um erro do app vira resposta 500 e fica em falhas (sem isso o Playwright tenta a rede e a porta recusa)."""
    def servir(route):
        p = urlsplit(route.request.url)
        if p.netloc != urlsplit(ORIGEM).netloc:
            route.fulfill(status=204, body=b'')
            return
        try:
            r = cliente.get(p.path + ('?' + p.query if p.query else ''))
        except Exception as erro:  # noqa: BLE001
            import traceback
            falhas.append((route.request.url, traceback.format_exc()[-1500:]))
            route.fulfill(status=500, body=repr(erro).encode())
            return
        if 300 <= r.status_code < 400 and r.headers.get('Location'):
            # o Edge não passa pela rota o pedido que vem de um redirecionamento entregue por ela (ia para a porta, que
            # recusa): a resposta vira uma página que leva ao mesmo endereço, numa navegação nova
            destino = urljoin(ORIGEM + p.path, r.headers['Location'].replace('http://localhost/', ORIGEM + '/'))
            route.fulfill(status=200, content_type='text/html; charset=utf-8',
                          body='<!doctype html><meta http-equiv="refresh" content="0;url=%s">' % destino)
            return
        cabecalhos = {k: v for k, v in r.headers.items() if k.lower() not in ('content-length', 'transfer-encoding')}
        route.fulfill(status=r.status_code, headers=cabecalhos, body=r.get_data())
    return servir


def _tab_ate(page, achou, limite=40, problemas=None, onde=''):
    """Aperta Tab até achou(foco) ser verdade; cada parada tem foco visível e o foco nunca fica preso no mesmo lugar."""
    anteriores = []
    for _ in range(limite):
        page.keyboard.press('Tab')
        f = page.evaluate(FOCO)
        if f['tag'] != 'body':
            if not (f['visivel'] and f['caixa']):
                problemas.append(('foco invisível', onde, f))
            anteriores.append((f['tag'], f['id'], f['href'], f['texto']))
            if len(anteriores) >= 3 and len(set(anteriores[-3:])) == 1:
                problemas.append(('foco preso', onde, f))
                return f
        if achou(f):
            return f
    raise AssertionError('não chegou pelo Tab em %s: %s' % (onde, anteriores[-8:]))


def test_achar_a_sala_pelo_qr_e_abrir_o_guia_so_com_o_teclado(demo):
    playwright = pytest.importorskip('playwright.sync_api')
    c = demo.test_client()
    c.environ_base.update(LOCAL)
    with playwright.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel='msedge', headless=True)
        except Exception as erro:  # noqa: BLE001
            pytest.skip('Microsoft Edge não disponível para o Playwright: %s' % erro)
        problemas, erros, falhas = [], [], []
        try:
            ctx = nav.new_context(viewport={'width': 1366, 'height': 768}, locale='pt-BR', service_workers='block')
            ctx.route('**/*', _servidor(c, falhas))
            page = ctx.new_page()
            page.on('pageerror', lambda e: erros.append(str(e)))
            page.goto(ORIGEM + '/')
            # 1. o primeiro Tab mostra "Pular para o conteúdo"; Enter leva ao conteúdo
            page.keyboard.press('Tab')
            f = page.evaluate(FOCO)
            assert f['texto'] == 'Pular para o conteúdo' and f['dentro'] and f['visivel'], f
            page.keyboard.press('Enter')
            assert page.evaluate('document.activeElement.id') == 'conteudo'
            # 2. o "Mais" do cabeçalho abre com Enter e fecha com Esc; o foco volta para ele
            page.goto(ORIGEM + '/camera')
            _tab_ate(page, lambda f: f['tag'] == 'summary' and f['texto'].startswith('Mais'), problemas=problemas, onde='/camera')
            page.keyboard.press('Enter')
            assert page.evaluate("document.querySelector('.topo-mais').open") is True
            page.keyboard.press('Escape')
            assert page.evaluate("document.querySelector('.topo-mais').open") is False
            assert page.evaluate("document.activeElement.matches('.topo-mais > summary')")
            # 3. da inicial, pelo cabeçalho, até "Câmera"; dela, "Ler o QR da porta"
            page.goto(ORIGEM + '/')
            _tab_ate(page, lambda f: f['tag'] == 'a' and f['href'] == '/camera', problemas=problemas, onde='/')
            page.keyboard.press('Enter')
            page.wait_for_url(re.compile(r'/camera$'))
            _tab_ate(page, lambda f: f['href'] == '/camera/qr', problemas=problemas, onde='/camera')
            page.keyboard.press('Enter')
            page.wait_for_url(re.compile(r'/camera/qr$'))
            # 4. o código impresso embaixo do QR, digitado; Enter abre a sala
            _tab_ate(page, lambda f: f['id'] == 'qr-codigo', problemas=problemas, onde='/camera/qr')
            page.keyboard.type('q0002')
            page.keyboard.press('Enter')
            page.wait_for_url(re.compile(r'/sala/jersey-nazareno-sala-2'))
            assert page.locator('h1').inner_text().strip().lower() == 'sala 2'
            # 5. quem veio pelo QR vê o convite do guia 3D; Tab até "Ver o guia" e Enter
            _tab_ate(page, lambda f: f['href'] == '/holograma/sala/jersey-nazareno-sala-2' and 'Ver o guia' in f['texto'],
                     problemas=problemas, onde='/sala')
            page.keyboard.press('Enter')
            page.wait_for_url(re.compile(r'/holograma/sala/jersey-nazareno-sala-2'))
            assert page.locator('h1').count() == 1
            # 6. sem armadilha: o Tab segue até o rodapé
            _tab_ate(page, lambda f: f['href'] == '/sobre' and f['texto'] == 'Sobre o projeto', limite=80, problemas=problemas, onde='/holograma')
        except Exception:
            assert not falhas, falhas                                         # o erro do app vem antes do erro do navegador
            raise
        finally:
            nav.close()
        assert not falhas, falhas
        assert not problemas, problemas
        assert not erros, erros
