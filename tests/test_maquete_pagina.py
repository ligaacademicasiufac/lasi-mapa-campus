"""Rodada 6 (08/12/2026, agente Maquete): a página /maquete/<prédio> sem navegador (HTML, lista de salas em texto,
cartão da sala sem JavaScript, plantas em SVG para quem não tem WebGL, CSP e o módulo three.js vendorizado)."""
import re
from pathlib import Path

import pytest

import config
import demonstracao
from app import create_app
from conftest import LOCAL, VARIAVEIS

PASTA = Path(__file__).resolve().parent.parent


def _cfg(pasta):
    return config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
                            'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
                            'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'SECRET_KEY': 'chave-de-teste-da-maquete',
                            'TILE_URL': '', 'HOST': '127.0.0.1'})


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS + ('DEMO_PUBLICA',):
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('maquete_pagina')
        cfg = _cfg(pasta)
        demonstracao.montar(cfg, avisar=lambda *_: None)
        yield {'cfg': cfg, 'app': create_app(cfg)}


@pytest.fixture
def cliente(demo):
    c = demo['app'].test_client()
    c.environ_base.update(LOCAL)
    return c


def _texto(html):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))


def test_pagina_da_maquete_tem_controles_lista_e_plantas(cliente):
    r = cliente.get('/maquete/A07')
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert 'data-api="/api/maquete/A07.json"' in html
    assert re.search(r'<script type="module" src="/static/js/maquete\.js[^"]*"', html)
    assert 'id="mq-canvas"' in html and 'tabindex="0"' in html
    for rotulo in ('Todos', 'Térreo', '1º andar', 'Tirar o teto', 'Salas por andar', 'Planta de cada andar'):
        assert rotulo in html
    for ident in ('mq-mais', 'mq-menos', 'mq-centro', 'tour-maquete', 'tour-maquete-andares', 'tour-maquete-lista',
                  'tour-maquete-legenda', 'tour-maquete-zoom'):
        assert 'id="%s"' % ident in html
    assert 'aria-label="Aproximar"' in html and 'aria-label="Afastar"' in html and 'aria-label="Centralizar"' in html
    # legenda por uso: ícone e palavra junto da cor
    assert re.search(r'data-uso="aula" aria-pressed="false"><span class="mq-amostra mq-cor-aula"[^>]*></span><svg[^>]*>.*?</svg>Sala de aula',
                     html)
    # lista de salas em texto, por andar, cada uma um link que abre o cartão (também sem JavaScript)
    assert html.count('class="mq-sala"') >= 30
    assert 'href="/maquete/A07?sala=1:' in html
    # sem WebGL: as plantas em SVG da rodada 5, uma por andar
    assert html.count("<svg class='guia-planta") == 2
    # o cartão começa fechado
    assert re.search(r'<aside class="mq-cartao" id="mq-cartao"[^>]* hidden>', html)
    # CSP sem estilo em linha: nenhum atributo style no HTML da página
    assert ' style="' not in html and " style='" not in html


def test_cartao_da_sala_sem_javascript(cliente):
    api = cliente.get('/api/maquete/A07.json').get_json()
    s5 = next((a['andar'], s) for a in api['andares'] for s in a['salas'] if s['cadastro'] == 'jersey-nazareno-sala-5')
    html = cliente.get('/maquete/A07?sala=%d:%s' % (s5[0], s5[1]['id'])).get_data(as_text=True)
    cartao = html.split('id="mq-cartao"', 1)[1].split('</aside>', 1)[0]
    assert ' hidden>' not in cartao.split('>', 1)[0] + '>'
    texto = _texto(cartao)
    assert 'Sala 5' in texto and 'Sala de aula' in texto and '1º andar' in texto and 'm²' in texto
    # M3 (sessão 3): "Ir até aqui" mostra o trajeto na própria maquete; o /ir fica no painel do trajeto
    assert 'href="/maquete/A07?para=%d:%s"' % (s5[0], s5[1]['id']) in cartao.replace('%3A', ':') and 'Ir até aqui' in texto
    assert 'href="/interior/A07?andar=1#planta"' in cartao and 'Ver na planta' in texto
    assert 'href="/sala/jersey-nazareno-sala-5"' in cartao
    # a sala escolhida fica em destaque na planta 2D do andar
    assert 'is-destino' in html
    # sala que não existe: a página abre sem cartão
    html = cliente.get('/maquete/A07?sala=9:zz').get_data(as_text=True)
    assert re.search(r'<aside class="mq-cartao" id="mq-cartao"[^>]* hidden>', html)


def test_predio_sem_planta_e_predio_desconhecido(cliente, demo):
    import interior
    with demo['app'].test_request_context('/'):
        b = interior.base()
        com = set(interior.predios_publicados(b))
        sem = next(l.chave for l in interior.predios_elegiveis(b) if l.chave not in com)
    r = cliente.get('/maquete/%s' % sem)
    assert r.status_code == 404 and 'Planta ainda não levantada' in r.get_data(as_text=True)
    assert 'maquete.js' not in r.get_data(as_text=True)
    assert cliente.get('/maquete/nao-existe').status_code == 404


def test_modulo_usa_so_o_three_vendorizado():
    js = (PASTA / 'static' / 'js' / 'maquete.js').read_text(encoding='utf-8')
    imports = re.findall(r"^import .* from '([^']+)';", js, flags=re.M)
    assert imports == ['../vendor/three/three.module.min.js']
    assert 'eval(' not in js and 'new Function' not in js and 'innerHTML' not in js
    # movimento reduzido respeitado e a pinça, a roda e o teclado tratados
    for trecho in ('prefers-reduced-motion', "'wheel'", 'pointermove', "ArrowLeft", "'+'", "'-'"):
        assert trecho in js
