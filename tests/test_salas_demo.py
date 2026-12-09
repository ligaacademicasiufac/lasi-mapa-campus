"""Rodada 5 (08/12/2026, agente Salas): plantas sugeridas, "Para onde você vai?", o passo a passo até a sala e
"Começar pela sugestão".

Um banco de demonstração por módulo (como o `gerenciar.py demo-preparar`), numa pasta temporária.
"""
import hashlib
import json
import re
import sqlite3

import pytest

import config
import demonstracao
from app import create_app
from conftest import CSRF, LOCAL, VARIAVEIS


def _cfg(pasta):
    return config.completa({'AMBIENTE': 'demonstracao', 'DATA_DIR': str(pasta / 'data'), 'DB_PATH': str(pasta / 'demonstracao.db'),
                            'BACKUP_DIR': str(pasta / 'data' / 'backups'), 'LOG_DIR': str(pasta / 'data' / 'logs'),
                            'EMAIL_DIR': str(pasta / 'data' / 'outbox'), 'TESTING': True, 'SECRET_KEY': 'chave-de-teste-das-salas',
                            'TILE_URL': '', 'HOST': '127.0.0.1'})


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS + ('DEMO_PUBLICA',):
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        pasta = tmp_path_factory.mktemp('salas')
        cfg = _cfg(pasta)
        criados = demonstracao.montar(cfg, avisar=lambda *_: None)
        app = create_app(cfg)
        yield {'cfg': cfg, 'app': app, 'criados': criados, 'pasta': pasta}


def _cliente(app):
    c = app.test_client()
    c.environ_base.update(LOCAL)
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return c


def _trocar(c, papel):
    r = c.post('/demonstracao/trocar', data=dict(CSRF, persona=papel))
    with c.session_transaction() as s:
        s['csrf'] = 'token-teste'
    return r


def _plantas(cfg):
    con = sqlite3.connect(cfg['DB_PATH'])
    try:
        return con.execute("SELECT local_chave, andar, versao, situacao, fonte, dados FROM planta ORDER BY local_chave, andar, versao").fetchall()
    finally:
        con.close()


def _texto(html):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))


# ---------------------------------------------------------------------------------------------- gerador
def test_toda_planta_sugerida_fica_dentro_do_contorno_e_tudo_se_alcanca(demo):
    import interior
    import interior_grafo as ig
    import plantas_sugeridas as ps
    with demo['app'].test_request_context('/'):
        b = demo['app'].extensions['repositorio'].atual()
        pps = interior.predios_publicados(b)
        assert len(pps) >= 60                                     # todo prédio com nome ou código e 120 m² ou mais
        elegiveis = {l.chave for l in ps.elegiveis(b)}
        assert elegiveis == set(pps)
        for chave, pp in pps.items():
            polis = ps._poligonos(interior.contorno_plano(pp.loc, pp.georefs[pp.andares[0]]))
            alcance = pp.grafo.alcancaveis(pp.grafo.entradas())
            assert pp.grafo.entradas(), chave
            for a in pp.andares:
                for e in pp.elementos(a):
                    assert e.get('sugerido') is True, (chave, a, e['id'])
                    if e['tipo'] != 'sala':
                        continue
                    for p in e['pontos']:                       # nenhuma sala fora do contorno
                        assert any(ps._dentro_poligono(tuple(p), poli) or min(ig.distancia_ao_contorno(tuple(p), anel) for anel in poli) < 0.06
                                   for poli in polis), (chave, a, e['id'], p)
                    if e.get('uso') != 'circulacao':            # toda sala alcançável de uma entrada
                        assert pp.grafo.no_do_elemento.get((a, e['id'])) in alcance, (chave, a, e['id'])
            grupos = {}
            for a in pp.andares:                                 # escada e elevador no mesmo lugar em todos os andares
                for e in pp.elementos(a):
                    if e['tipo'] in ig.VERTICAIS:
                        grupos.setdefault((e['tipo'], e.get('grupo')), set()).add((a, tuple(e['ponto'])))
            for (tipo, grupo), v in grupos.items():
                assert len(pp.andares) == 1 or ({a for a, _ in v} == set(pp.andares) and len({p for _, p in v}) == 1), (chave, tipo, v)
            for a in pp.andares:                                 # banheiros em todo andar, um acessível
                assert any(e['tipo'] == 'banheiro' and e.get('acessivel') for e in pp.elementos(a)), (chave, a)


def test_salas_reais_no_andar_delas_e_blocos_do_nurca_com_localizacao_sugerida(demo):
    import cadastro
    import interior
    with demo['app'].test_request_context('/'):
        b = demo['app'].extensions['repositorio'].atual()
        pps = interior.predios_publicados(b)
        colocadas = {}
        for pp in pps.values():
            for a in pp.andares:
                for e in pp.elementos(a):
                    if e.get('sala'):
                        colocadas[e['sala']] = a
        reais = [s for s in cadastro.salas(b) if s['origem'] in ('nurca', 'coordenacao')]
        assert len(reais) >= 95
        assert len([s for s in reais if s['chave'] in colocadas]) >= len(reais) - 2
        for s in reais:
            if s['chave'] in colocadas and s['andar'] is not None and int(s['andar']) <= 1:
                assert colocadas[s['chave']] == int(s['andar']), s['chave']
        # 13 blocos do NURCA sem prédio no mapa ganham um prédio sugerido, sempre "a conferir"
        vinc = cadastro.vinculos()
        sugeridos = [k for k in b.blocos_nurca if cadastro.local_do_bloco(b, k, vinc)[1].startswith(cadastro.COMO_SUGERIDO)]
        assert len(sugeridos) == 13 and demo['criados'].get('nurca_sugestoes') == 13
        assert all(cadastro.local_do_bloco(b, k, vinc)[2] is False for k in sugeridos)
        s = next(s for s in cadastro.salas(b) if s.get('bloco_nurca') == 'bloco-01')
        assert s['local'].codigo == 'B01' and s['local_sugerido'] and 'História' in s['local_motivo']


def test_plantas_com_a_fonte_da_sugestao_e_o_a07_com_o_exemplo_completo(demo):
    import plantas_sugeridas as ps
    linhas = _plantas(demo['cfg'])
    assert {r[4] for r in linhas} == {ps.FONTE}
    a07 = [r for r in linhas if r[0] == 'A07']
    assert {(r[1], r[3]) for r in a07} == {(0, 'publicada'), (1, 'publicada'), (0, 'em_revisao'), (1, 'rascunho')}
    publicada = {r[1]: json.loads(r[5]) for r in a07 if r[3] == 'publicada'}
    for andar, sala in ((0, 'jersey-nazareno-sala-2'), (1, 'jersey-nazareno-sala-5')):
        assert any(e.get('sala') == sala for e in publicada[andar]['elementos'])
        assert any(e['tipo'] == 'qr' for e in publicada[andar]['elementos'])       # âncoras de QR mantidas
    assert any(e['tipo'] == 'escada' for e in publicada[1]['elementos'])


def test_gerador_da_o_mesmo_desenho_duas_vezes_e_demo_preparar_de_novo_nao_muda_nada(demo):
    import interior
    import plantas_sugeridas as ps
    with demo['app'].test_request_context('/'):
        b = demo['app'].extensions['repositorio'].atual()
        for chave in ('A07', 'B01', 'E05'):
            loc = interior.predio(b, chave)
            assert json.dumps(ps.gerar(b, loc), sort_keys=True) == json.dumps(ps.gerar(b, loc), sort_keys=True)
    antes = hashlib.sha256(repr([r[:5] + (r[5],) for r in _plantas(demo['cfg'])]).encode()).hexdigest()
    criados = demonstracao.montar(demo['cfg'], avisar=lambda *_: None)
    assert not criados.get('planta')
    assert hashlib.sha256(repr([r[:5] + (r[5],) for r in _plantas(demo['cfg'])]).encode()).hexdigest() == antes


def test_banco_novo_da_demonstracao_tem_as_mesmas_plantas(demo, tmp_path):
    with pytest.MonkeyPatch.context() as mp:
        for var in VARIAVEIS + ('DEMO_PUBLICA',):
            mp.delenv(var, raising=False)
        mp.setattr('config.carregar_env', lambda caminho=None: None)
        cfg = _cfg(tmp_path)
        demonstracao.montar(cfg, avisar=lambda *_: None)
    um = [(r[0], r[1], r[2], r[3], json.loads(r[5])['elementos']) for r in _plantas(demo['cfg'])]
    outro = [(r[0], r[1], r[2], r[3], json.loads(r[5])['elementos']) for r in _plantas(cfg)]
    assert um == outro


# ---------------------------------------------------------------------------------------------- busca
def test_para_onde_voce_vai_acha_sala_bloco_curso_e_banheiro(demo):
    c = _cliente(demo['app'])
    html = c.get('/ir').get_data(as_text=True)
    assert 'Para onde você vai?' in html and 'id="tour-ir-busca"' in html
    texto = _texto(c.get('/ir?q=sala+5+a07').get_data(as_text=True))
    assert 'Sala 5 Bloco A07, Matemática · 1º andar' in texto and 'Planta sugerida' in texto
    assert '/ir/sala:jersey-nazareno-sala-5' in c.get('/ir?q=sala+5+a07').get_data(as_text=True)
    assert 'Bloco A07, Matemática' in _texto(c.get('/ir?q=A07').get_data(as_text=True))
    assert 'Coordenação de' in _texto(c.get('/ir?q=coordenacao').get_data(as_text=True))
    lab = _texto(c.get('/ir?q=laboratorio').get_data(as_text=True))
    assert 'Laboratório' in lab and 'resultado' in lab
    def resultados(q):
        html = c.get('/ir?q=%s' % q).get_data(as_text=True)
        return _texto(html.split('<ol class="ir-lista"', 1)[1].split('</ol>', 1)[0])
    banheiro = resultados('banheiro')
    assert 'Banheiro mais perto' in banheiro and 'Banheiro acessível mais perto' in banheiro
    acessivel = resultados('banheiro+acessivel')
    assert 'Banheiro acessível mais perto' in acessivel and 'Banheiro mais perto' not in acessivel
    vazio = _texto(c.get('/ir?q=zzzzzz').get_data(as_text=True))
    assert 'Nada encontrado' in vazio and 'Ver todos os lugares' in vazio
    dados = c.get('/api/ir/busca?q=sala').get_json()
    assert dados['total'] > 10 and len(dados['resultados']) == 10


def test_lista_longa_mostra_10_e_o_link_mostrar_todas(demo):
    c = _cliente(demo['app'])
    html = c.get('/ir?q=sala').get_data(as_text=True)
    assert html.count('class="ir-item"') == 10 and 'Mostrar todas (' in html
    assert c.get('/ir?q=sala&todas=1').get_data(as_text=True).count('class="ir-item"') > 10


# ---------------------------------------------------------------------------------------------- rota
def _passos(html):
    m = re.search(r'id="ir-dados">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))['passos']


def test_rota_de_outro_predio_ate_a_sala_tem_fora_entrada_escada_e_chegada(demo):
    c = _cliente(demo['app'])
    r = c.get('/ir/sala:jersey-nazareno-sala-5?de=local:A06')
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    passos = _passos(html)
    setas = [p['seta'] for p in passos]
    assert setas[0] == 'frente' and 'entrar' in setas and 'subir' in setas and setas[-1] == 'chegada'
    assert passos[0]['texto'].startswith('Saia e siga') and passos[0]['texto'].endswith('até o Bloco A07')
    assert 'Saindo do Bloco A06' in _texto(html)
    assert passos[0]['desenho'] == 'ir-campus' and passos[-1]['desenho'].startswith('ir-andar-a07-1')
    assert passos[-1]['texto'] == 'Você chegou: Sala 5'
    for k in ('tour-ir-destino', 'tour-ir-origem', 'tour-ir-passo', 'tour-ir-planta', 'tour-ir-andares', 'tour-ir-chegada',
              'tour-ir-sem-escadas', 'tour-ir-camera', 'tour-ir-3d'):
        assert 'id="%s"' % k in html, k
    texto = _texto(html)
    assert 'Sala 5' in texto and '1º andar' in texto and 'Planta sugerida' in texto and 'Passo 1 de %d' % len(passos) in texto
    assert 'trecho sem caminho mapeado' not in texto
    assert re.search(r'<li[^>]*data-passo="0"', html)            # sem JavaScript: a lista de passos está na página
    assert "Permissions-Policy" in r.headers and 'geolocation=(self)' in r.headers['Permissions-Policy']


def test_sem_escadas_usa_o_elevador(demo):
    c = _cliente(demo['app'])
    passos = _passos(c.get('/ir/sala:jersey-nazareno-sala-5?de=local:A06&sem_escadas=1').get_data(as_text=True))
    assert 'elevador' in [p['seta'] for p in passos]
    assert not any('escada' in p['texto'].lower() for p in passos)


def test_rota_pelo_qr_e_pela_entrada_comecam_dentro_do_predio(demo):
    import sqlite3 as sq
    con = sq.connect(demo['cfg']['DB_PATH'])
    try:
        qr = con.execute("SELECT codigo FROM qr_code WHERE alvo_tipo = 'local' AND alvo_chave = 'A07' AND status = 'ativo'").fetchone()[0]
    finally:
        con.close()
    c = _cliente(demo['app'])
    passos = _passos(c.get('/ir/sala:jersey-nazareno-sala-5?de=qr:%s' % qr).get_data(as_text=True))
    assert passos[0]['desenho'].startswith('ir-andar-a07-0') and passos[-1]['seta'] == 'chegada'
    html = c.get('/ir/sala:jersey-nazareno-sala-5').get_data(as_text=True)
    entrada = re.search(r'de=entrada:([^"&]+)', html).group(1)
    passos = _passos(c.get('/ir/sala:jersey-nazareno-sala-5?de=entrada:%s' % entrada).get_data(as_text=True))
    assert all(p['desenho'] != 'ir-campus' for p in passos)
    assert c.get('/ir/sala:jersey-nazareno-sala-5?qr=%s' % qr).status_code == 302           # código digitado sem JavaScript


def test_banheiro_acessivel_mais_perto_e_destinos_invalidos(demo):
    c = _cliente(demo['app'])
    passos = _passos(c.get('/ir/banheiro_acessivel?de=local:A06').get_data(as_text=True))
    assert passos[-1]['seta'] == 'chegada' and 'Banheiro acessível' in passos[-1]['texto']
    assert c.get('/ir/sala:nao-existe').status_code == 404
    assert c.get('/ir/<script>').status_code == 404
    assert 'Escolha um prédio da lista.' in c.get('/ir/sala:jersey-nazareno-sala-5?de=local:nada').get_data(as_text=True)


# ---------------------------------------------------------------------------------------------- equipe
def test_comecar_pela_sugestao_cria_rascunho_e_nunca_publica(demo):
    import interior
    import plantas_sugeridas as ps
    with demo['app'].test_request_context('/'):
        b = demo['app'].extensions['repositorio'].atual()
        candidatos = ps.candidatos(b)
    assert candidatos, 'a demonstração precisa de um prédio sem planta para a equipe'
    alvo = candidatos[0].chave
    c = _cliente(demo['app'])
    _trocar(c, 'leitura')
    assert c.post('/equipe/plantas/sugestao', data=dict(CSRF, chave=alvo)).status_code == 403
    _trocar(c, 'equipe')
    lista = c.get('/equipe/plantas/').get_data(as_text=True)
    assert 'id="tour-plantas-sugestao"' in lista and 'id="tour-plantas"' in lista
    assert 'id="tour-plantas-sugestao"' in c.get('/equipe/plantas/%s' % alvo).get_data(as_text=True)
    assert c.post('/equipe/plantas/sugestao', data={'chave': alvo}).status_code == 400          # sem CSRF
    r = c.post('/equipe/plantas/sugestao', data=dict(CSRF, chave=alvo))
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/plantas/%s' % alvo)
    linhas = [x for x in _plantas(demo['cfg']) if x[0] == alvo]
    assert linhas and {x[3] for x in linhas} == {'rascunho'} and {x[4] for x in linhas} == {ps.FONTE_RASCUNHO}
    with demo['app'].test_request_context('/'):
        assert interior.publicadas(alvo) == {}
    pagina = c.get('/equipe/plantas/%s' % alvo).get_data(as_text=True)
    assert 'Rascunho criado pela sugestão' in pagina and 'id="tour-plantas-sugestao"' not in pagina
    c.post('/equipe/plantas/sugestao', data=dict(CSRF, chave=alvo))
    assert len([x for x in _plantas(demo['cfg']) if x[0] == alvo]) == len(linhas)            # a segunda vez não duplica
    con = sqlite3.connect(demo['cfg']['DB_PATH'])
    try:
        assert con.execute("SELECT COUNT(*) FROM auditoria WHERE acao = 'planta começada pela sugestão'").fetchone()[0] == 1
    finally:
        con.close()
