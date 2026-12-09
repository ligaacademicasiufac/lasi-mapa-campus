"""Rodada 6 (08/12/2026, agente Maquete): a API da maquete 3D (/api/maquete/<prédio>.json) e as paredes unidas.

Um banco de demonstração por módulo (como o `gerenciar.py demo-preparar`), numa pasta temporária.
"""
import math

import pytest

import config
import demonstracao
from app import create_app
from conftest import LOCAL, VARIAVEIS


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
        pasta = tmp_path_factory.mktemp('maquete')
        cfg = _cfg(pasta)
        demonstracao.montar(cfg, avisar=lambda *_: None)
        app = create_app(cfg)
        yield {'cfg': cfg, 'app': app}


@pytest.fixture
def cliente(demo):
    c = demo['app'].test_client()
    c.environ_base.update(LOCAL)
    return c


def _comprimento(segs):
    return sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in segs)


def _sobrepostos(segs, folga=0.05):
    """Pares de segmentos na mesma reta que se cobrem por mais de `folga` metros (parede desenhada duas vezes)."""
    ruins = []
    for i, a in enumerate(segs):
        ax, ay = a[2] - a[0], a[3] - a[1]
        la = math.hypot(ax, ay)
        ux, uy = ax / la, ay / la
        for b in segs[i + 1:]:
            # b na mesma reta de a?
            if abs(-uy * (b[0] - a[0]) + ux * (b[1] - a[1])) > 0.03 or abs(-uy * (b[2] - a[0]) + ux * (b[3] - a[1])) > 0.03:
                continue
            t = sorted((ux * (b[0] - a[0]) + uy * (b[1] - a[1]), ux * (b[2] - a[0]) + uy * (b[3] - a[1])))
            if min(la, t[1]) - max(0.0, t[0]) > folga:
                ruins.append((a, b))
    return ruins


# ---------------------------------------------------------------------------------------------- geometria (sem banco)
def test_parede_entre_duas_salas_vizinhas_sai_uma_vez_so():
    import maquete
    a = [(0, 0), (4, 0), (4, 4), (0, 4)]
    b = [(4, 0), (8, 0), (8, 4), (4, 4)]
    segs, vaos = maquete.paredes([a, b])
    assert vaos == []
    assert _comprimento(segs) == pytest.approx(28.0)        # 2 x 16 de perímetro menos os 4 m da parede comum
    assert _sobrepostos(segs) == []
    # a mesma sala de trás para frente (sentido horário) também une
    segs2, _ = maquete.paredes([a, list(reversed(b))])
    assert _comprimento(segs2) == pytest.approx(28.0)


def test_parede_comum_em_parte_e_vao_da_porta():
    import maquete
    grande = [(0, 0), (8, 0), (8, 4), (0, 4)]
    esq = [(0, 4), (4, 4), (4, 8), (0, 8)]
    dir_ = [(4, 4), (8, 4), (8, 8.0000001), (4, 8)]           # erro de arredondamento não duplica a parede
    segs, _ = maquete.paredes([grande, esq, dir_])
    assert _comprimento(segs) == pytest.approx(44.0, abs=0.01)  # y=0, y=4, y=8, x=0 e x=8 com 8 m; x=4 com 4 m
    assert _sobrepostos(segs) == []
    segs, vaos = maquete.paredes([grande, esq, dir_], portas=[(2.0, 4.3)])
    assert len(vaos) == 1 and vaos[0][:2] == [2.0, 4.0]
    assert _comprimento(segs) == pytest.approx(44.0 - maquete.VAO_PORTA_M, abs=0.01)
    # porta longe de toda parede não corta nada
    segs, vaos = maquete.paredes([grande], portas=[(4.0, 2.0)])
    assert vaos == [] and _comprimento(segs) == pytest.approx(24.0)


# ---------------------------------------------------------------------------------------------- API
def test_api_da_maquete_tem_andares_salas_paredes_e_poços(cliente):
    r = cliente.get('/api/maquete/A07.json')
    assert r.status_code == 200 and r.mimetype == 'application/json'
    d = r.get_json()
    assert d['predio']['chave'] == 'A07' and d['predio']['sugerida'] is True
    assert d['medidas']['altura_andar_m'] == 3.2 and d['medidas']['parede_m'] == 0.15
    assert [a['andar'] for a in d['andares']] == [0, 1]
    assert [a['nome'] for a in d['andares']] == ['Térreo', '1º andar']
    assert d['andares'][1]['altura_m'] == pytest.approx(3.2)
    for andar in d['andares']:
        assert andar['contorno'] and len(andar['contorno'][0]) >= 4
        assert andar['salas'] and andar['paredes'] and andar['corredores']
        for s in andar['salas']:
            assert s['uso'] in d['usos'] and s['nome'] and s['area_m2'] > 1 and len(s['pontos']) >= 3
            assert s['planta'].startswith('/interior/A07?andar=%d' % andar['andar'])
            if s['destino']:
                assert s['ir'].startswith('/ir/')
        assert _sobrepostos(andar['paredes']) == [], 'parede desenhada duas vezes no %s' % andar['nome']
        # toda porta da planta abre um vão (as portas da sugestão ficam nas paredes)
        assert len(andar['vaos']) >= len([s for s in andar['salas'] if s['uso'] not in ('circulacao',)]) - 2
    # uso na tabela comum: rótulo, cor, ícone e destino
    for chave, u in d['usos'].items():
        assert set(u) >= {'rotulo', 'cor', 'icone', 'destino'} and u['cor'].startswith('#')
    assert d['ordem_usos'] and set(d['ordem_usos']) == set(d['usos'])
    # sala real ligada ao cadastro: página da sala e o /ir pela chave
    s5 = [s for a in d['andares'] for s in a['salas'] if s['cadastro'] == 'jersey-nazareno-sala-5']
    assert len(s5) == 1 and s5[0]['pagina'] == '/sala/jersey-nazareno-sala-5' and s5[0]['ir'] == '/ir/sala:jersey-nazareno-sala-5'
    assert s5[0]['numero'] == '5'
    # escada e elevador: um poço por grupo, do térreo ao 1º andar, com a caixa da sala de circulação
    tipos = {(v['tipo'], v['grupo']): v for v in d['verticais']}
    assert tipos[('escada', 'Escada')]['andares'] == [0, 1] and tipos[('elevador', 'Elevador')]['andares'] == [0, 1]
    cx = tipos[('escada', 'Escada')]['caixa']
    assert cx[2] - cx[0] > 1 and cx[3] - cx[1] > 1
    pontos = [p for a in d['andares'] for p in a['pontos']]
    assert {'entrada', 'escada', 'elevador', 'banheiro'} <= {p['tipo'] for p in pontos}
    assert any(p['tipo'] == 'entrada' and p.get('principal') for p in pontos)
    assert all(p.get('codigo', '').startswith('Q') for p in pontos if p['tipo'] == 'qr')
    assert 'agora' in d and isinstance(d['agora'], dict)


def test_api_da_maquete_404_e_cache(cliente, demo):
    assert cliente.get('/api/maquete/nao-existe.json').status_code == 404
    import interior
    with demo['app'].test_request_context('/'):
        b = interior.base()
        com = set(interior.predios_publicados(b))
        sem = next(l.chave for l in interior.predios_elegiveis(b) if l.chave not in com)
    r = cliente.get('/api/maquete/%s.json' % sem)
    assert r.status_code == 404 and 'planta' in r.get_json()['erro']
    # a segunda leitura sai do cache do prédio (o mesmo objeto)
    import maquete
    with demo['app'].test_request_context('/'):
        b = interior.base()
        pp = interior.predio_com_planta(b, 'A07')
        assert maquete.maquete_do_predio(pp) is maquete.maquete_do_predio(interior.predio_com_planta(b, 'A07'))


def test_sala_restrita_fica_fora_da_api_e_predio_oculto_da_404(cliente, demo):
    import cadastro
    import db
    antes = cliente.get('/api/maquete/A07.json').get_json()
    s3 = [(a['andar'], s) for a in antes['andares'] for s in a['salas'] if s['cadastro'] == 'jersey-nazareno-sala-3']
    assert s3, 'a Sala 3 do NURCA devia estar na planta do A07'
    total = sum(len(a['salas']) for a in antes['andares'])
    with demo['app'].app_context():
        cadastro.gravar_sala('jersey-nazareno-sala-3', 'nurca', {'nome': 'Sala 3', 'tipo': 'sala_aula', 'local_chave': 'A07',
                                                                  'visibilidade': 'restrita', 'fonte': 'teste'})
    texto = cliente.get('/api/maquete/A07.json').get_data(as_text=True)
    depois = cliente.get('/api/maquete/A07.json').get_json()
    assert 'jersey-nazareno-sala-3' not in texto and '"Sala 3"' not in texto
    assert sum(len(a['salas']) for a in depois['andares']) == total - 1
    andar = next(a for a in depois['andares'] if a['andar'] == s3[0][0])
    assert any(r['pontos'] == s3[0][1]['pontos'] for r in andar['restritos'])     # só a forma, sem nome e sem id
    assert all(set(r) == {'pontos'} for r in andar['restritos'])
    with demo['app'].app_context():
        db.executar("INSERT INTO local_oculto (local_chave, motivo, criado_em) VALUES ('A07', 'teste', '2026-12-08T10:00:00-05:00')")
    try:
        assert cliente.get('/api/maquete/A07.json').status_code == 404
        assert cliente.get('/maquete/A07').status_code == 404
    finally:
        with demo['app'].app_context():
            db.executar("DELETE FROM local_oculto WHERE local_chave = 'A07'")
            cadastro.gravar_sala('jersey-nazareno-sala-3', 'nurca', {'nome': 'Sala 3', 'tipo': 'sala_aula', 'local_chave': 'A07',
                                                                      'visibilidade': 'publica', 'fonte': 'teste'})
