"""Tours, "O que dá para ver" e ajuda "?" (rodada 4, o briefing interno da equipe, A; rodada 5, o briefing interno da equipe C e
o briefing interno da equipe D7).

No modo demonstração há um tour por ponto de vista: "Primeira visita" (sem login) e um por persona. Cada tour entra pela
rota do site (/demonstracao/entrar/<papel>?tour=, que confirma a troca com POST e CSRF), começa na primeira tela e cada
passo aponta para um elemento que existe na página que a persona abre. Tudo o que está em MOSTRAR (o que o mapa quer
mostrar) aparece em pelo menos um passo ("mostra"). O teste no navegador de cada tour é o testador de tours da LASI 1.1
(README, "Tours da demonstração"); aqui fica o que o servidor entrega. Fora da demonstração não há tour, checklist nem troca
de usuário, nem no texto da ajuda.
"""
import json
import re

import pytest

import config
import demonstracao
import mapa3d_navegacao as nav
from app import create_app
from conftest import CSRF, LOCAL, VARIAVEIS


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS:
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('tours')
        cfg = config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
                               'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
                               'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'TILE_URL': '', 'HOST': '127.0.0.1',
                               'SECRET_KEY': 'chave-de-teste-dos-tours'})
        demonstracao.montar(cfg, avisar=lambda *_: None)
        yield create_app(cfg)


def _cliente(app):
    c = app.test_client()
    c.environ_base.update(LOCAL)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


def _token(c):
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'                     # a troca gera um token novo; o teste volta ao conhecido


def _entrar(c, papel, tour=''):
    """Pela rota do site: GET mostra a confirmação (ou leva direto, se já é a persona); POST com CSRF troca."""
    r = c.get('/demonstracao/entrar/%s%s' % (papel, '?tour=' + tour if tour else ''))
    if r.status_code == 302:
        return r
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'name="csrf_token"' in html and 'method="post"' in html, (papel, r.status_code)
    _token(c)
    r = c.post('/demonstracao/entrar/%s' % papel, data=dict(CSRF, tour=tour))
    _token(c)
    return r


def _tem(html, seletor):
    """O elemento do passo está no HTML: '#id' (os tours só usam ids estáveis)."""
    assert seletor.startswith('#'), 'seletor fora do padrão dos tours (#id): %s' % seletor
    return re.search(r'\bid="%s"' % re.escape(seletor[1:]), html) is not None


def _json(html, ident):
    m = re.search(r'<script type="application/json" id="%s">(.*?)</script>' % ident, html, re.S)
    return json.loads(m.group(1)) if m else None


def _palavras(t):
    return len(t.split())


@pytest.mark.parametrize('nome', sorted(nav.TOURS))
def test_tour_entra_como_a_persona_e_cada_passo_existe_na_pagina(demo, nome):
    tour = nav.TOURS[nome]
    passos = tour['passos']
    assert (5 <= len(passos) <= 7) if nome == 'primeira-visita' else (5 <= len(passos) <= 9), nome
    papel = nav.PAPEL_DO_TOUR.get(nome, nome)
    c = _cliente(demo)
    if papel != 'visitante':
        r = _entrar(c, papel, nome)
        primeiro = passos[0]['pagina']
        assert r.status_code == 302 and r.headers['Location'].endswith(primeiro + ('&' if '?' in primeiro else '?') + 'tour=' + nome)
    assert _palavras(tour['titulo']) <= 6
    for passo in passos:
        assert _palavras(passo['texto']) <= 20 and _palavras(passo['titulo']) <= 6, passo     # C.4: frases curtas
        r = c.get(passo['pagina'])
        assert r.status_code == 200, (nome, passo['pagina'], r.status_code)
        html = r.get_data(as_text=True)
        assert _tem(html, passo['seletor']), (nome, passo['pagina'], passo['seletor'])
        dados = _json(html, 'lasi-tour')                                  # o tour.js lê os tours desta página
        assert dados and nome in dados['tours'] and dados['checklist'] == nav.CHECKLIST and dados['mostrar'] == nav.MOSTRAR


def test_um_tour_por_ponto_de_vista_com_o_nome_dele(demo):
    papeis = {p['papel'] for p in demonstracao.personas()}
    assert set(nav.TOURS) == papeis | {'primeira-visita'}
    for nome, t in nav.TOURS.items():
        assert t['titulo'] == 'Primeira visita' if nome == 'primeira-visita' else t['titulo'].startswith('Tour d'), nome
        if nome != 'primeira-visita':                                      # C.3: o primeiro passo diz o ponto de vista
            assert t['passos'][0]['texto'].startswith('Você '), nome


def test_mostrar_fica_todo_coberto_pelos_passos(demo):
    ids = [m['id'] for m in nav.MOSTRAR]
    # 10 a 25 itens (rodada 5) + 3 pedidos da rodada 6 (maquete do prédio, trajeto entre andares e o editor das salas)
    assert 10 <= len(ids) <= 28 and len(ids) == len(set(ids))
    papeis = {p['papel'] for p in demonstracao.personas()}
    for m in nav.MOSTRAR:
        assert re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', m['id']) and _palavras(m['titulo']) <= 6, m
        assert m['perspectivas'] and set(m['perspectivas']) <= papeis, m
    mostrados = [i for t in nav.TOURS.values() for p in t['passos'] for i in p.get('mostra', [])]
    assert set(mostrados) <= set(ids), set(mostrados) - set(ids)          # nenhum id desconhecido
    assert set(ids) <= set(mostrados), set(ids) - set(mostrados)          # todo item em pelo menos um passo
    # os pedidos do usuário (o briefing interno da equipe D7) estão todos na lista
    for pedido in ('achar-sala', 'rota-passo-a-passo', 'andares-salas', 'sem-escadas', 'ler-qr', 'ir-com-camera', 'guia-3d', 'banheiros',
                   'reportar', 'acompanhar', 'fila-calor', 'satelite', 'pergaminho', 'historias', 'salas-agora', 'estacionamentos',
                   'plantas-sugestao', 'levantamento', 'qr-codes', 'patrimonio', 'ocupacao', 'dados-abertos', 'maquete', 'trajeto-andares',
                   'editar-salas'):
        assert pedido in ids, pedido


def test_proximos_levam_a_outro_ponto_de_vista_pela_rota_de_entrada(demo):
    for nome, t in nav.TOURS.items():
        assert 1 <= len(t['proximos']) <= 4, nome
        for p in t['proximos']:
            m = re.fullmatch(r'/demonstracao/entrar/([a-z]+)\?tour=([a-z-]+)', p['url'])
            assert m and m.group(2) in nav.TOURS and m.group(2) != nome, (nome, p)
            assert m.group(1) == nav.PAPEL_DO_TOUR.get(m.group(2), m.group(2)), p
            assert p['titulo'] == nav.TOURS[m.group(2)]['titulo'] and _palavras(p['texto']) <= 12, p
            assert _cliente(demo).get(p['url']).status_code < 400, p     # o link do painel do fim responde a um GET


def test_primeira_visita_funciona_sem_login(demo):
    c = _cliente(demo)
    for passo in nav.TOURS['primeira-visita']['passos']:
        r = c.get(passo['pagina'])
        assert r.status_code == 200 and _tem(r.get_data(as_text=True), passo['seletor']), passo
    assert c.get('/?tour=primeira-visita').status_code == 200
    # quem já é visitante vai direto para o tour (nada muda na sessão)
    r = c.get('/demonstracao/entrar/visitante?tour=primeira-visita')
    assert r.status_code == 302 and r.headers['Location'].endswith('/?tour=primeira-visita')


def test_o_que_da_para_ver_agrupa_o_mostrar_por_ponto_de_vista(demo):
    titulos = [it['titulo'] for g in nav.CHECKLIST for it in g['itens']]
    assert sorted(titulos) == sorted(m['titulo'] for m in nav.MOSTRAR)
    urls = [it['url'] for g in nav.CHECKLIST for it in g['itens']]
    assert len(urls) == len(set(urls))
    c = _cliente(demo)
    _entrar(c, 'admin')
    for url in urls:
        if url != '/ocorrencias/minhas':                                   # essa é do estudante (e-mail da UFAC)
            assert c.get(url).status_code == 200, url
    e = _cliente(demo)
    _entrar(e, 'estudante')
    assert e.get('/ocorrencias/minhas').status_code == 200
    html = c.get('/').get_data(as_text=True)
    assert 'data-tour-checklist' in html and 'tour/tour.js' in html


def test_ajuda_da_equipe_tem_tres_linhas_e_o_checklist_na_demonstracao(demo):
    c = _cliente(demo)
    _entrar(c, 'admin')
    for url, titulo in (('/equipe/', 'Painel da equipe'), ('/equipe/ocorrencias/', 'Ocorrências'), ('/equipe/ocorrencias/1', 'Uma ocorrência'),
                        ('/equipe/mapa3d/', 'Banheiros e salas no 3D'), ('/equipe/plantas/', 'Plantas por andar'),
                        ('/equipe/plantas/A07', 'Andares do prédio'), ('/equipe/plantas/A07/0', 'Editor da planta'),
                        ('/equipe/indicadores', 'Indicadores'), ('/equipe/holograma', 'Guia 3D (holograma)')):
        ajuda = _json(c.get(url).get_data(as_text=True), 'lp-ajuda-dados')
        assert ajuda and ajuda['titulo'] == titulo, (url, ajuda)
        assert len(ajuda['linhas']) == 3 and all(len(l.split()) < 20 for l in ajuda['linhas']), url
        assert ajuda['links'] == [{'rotulo': 'O que dá para ver', 'checklist': ''}], url
    painel = _json(c.get('/equipe/').get_data(as_text=True), 'lp-ajuda-dados')
    assert 'Tour' in painel['linhas'][2]                                  # na demonstração a ajuda aponta o botão Tour


def test_fora_da_demonstracao_sem_tour_sem_checklist_e_ajuda_sem_trocar_usuario(fabrica):
    c = _cliente(fabrica())
    html = c.get('/').get_data(as_text=True)
    assert 'lasi-tour' not in html and 'tour/tour.js' not in html and 'data-tour-checklist' not in html
    painel = c.get('/equipe/').get_data(as_text=True)                   # modo local sem contas
    ajuda = _json(painel, 'lp-ajuda-dados')
    assert ajuda and ajuda['links'] == [] and len(ajuda['linhas']) == 3
    assert 'Trocar usuário' not in painel and 'demonstração' not in ' '.join(ajuda['linhas']).lower()
    assert c.get('/demonstracao/entrar/admin?tour=admin').status_code == 404
    assert c.post('/demonstracao/entrar/admin', data=dict(CSRF, tour='admin')).status_code == 404


def test_troca_pelo_site_pede_persona_que_existe_e_confirma_com_post(demo):
    c = _cliente(demo)
    assert c.get('/demonstracao/entrar/ninguem?tour=admin').status_code == 400
    r = c.get('/demonstracao/entrar/leitura?tour=nao-existe')            # tour desconhecido: só entra, sem tour
    assert r.status_code == 200 and 'name="tour"' not in r.get_data(as_text=True)
    with c.session_transaction() as s:
        assert 'uid' not in s                                             # o GET não trocou nada
    assert c.post('/demonstracao/entrar/leitura', data={'tour': 'leitura'}).status_code == 400   # sem CSRF
    r = c.post('/demonstracao/entrar/leitura', data=dict(CSRF, tour='nao-existe'))
    assert r.status_code == 302 and 'tour=' not in r.headers['Location']
    _token(c)
    r = c.post('/demonstracao/trocar', data=dict(CSRF, persona='leitura', tour='leitura'))   # "Começar o tour" em /demonstracao
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/?tour=leitura')
    assert c.post('/demonstracao/trocar', data={'persona': 'leitura', 'tour': 'leitura'}).status_code == 400   # sem CSRF
