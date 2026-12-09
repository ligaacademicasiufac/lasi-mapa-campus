"""Levantamento em campo no celular: confirmar o prédio do bloco, conferir o prédio e passar sala por sala."""
import config
from conftest import CSRF, criar_conta, entrar

SENHA = 'senha-bem-comprida-1'


def test_lista_mostra_blocos_sem_predio_a_conferir(cliente, base):
    html = cliente.get('/equipe/levantamento/').get_data(as_text=True)
    sem = [k for k, b in base.blocos_nurca.items() if not b.get('auto_local')]
    assert len(sem) == 13 and 'blocos do NURCA sem prédio no mapa' in html and html.count('A conferir no local') == 13


def test_confirmar_o_predio_do_bloco_em_campo(cliente, app):
    html = cliente.get('/equipe/levantamento/bloco/nurca:jersey-nazareno').get_data(as_text=True)
    assert 'Sim, conferi: é este prédio' in html
    r = cliente.post('/equipe/levantamento/bloco/nurca:jersey-nazareno/predio', data=dict(CSRF, local_chave='_confirmar'), follow_redirects=True)
    assert 'conferido em campo' in r.get_data(as_text=True)
    with app.app_context():
        import db
        assert db.um("SELECT local_chave FROM vinculo_bloco WHERE bloco_nurca = 'jersey-nazareno'")['local_chave'] == 'A07'
    # bloco sem prédio: a equipe confere e marca "não está no mapa"
    r = cliente.post('/equipe/levantamento/bloco/nurca:bloco-75/predio', data=dict(CSRF, local_chave='_nenhum'), follow_redirects=True)
    assert 'sem prédio no mapa (conferido em campo)' in r.get_data(as_text=True)


def test_sala_conferida_em_campo_completa_o_cadastro_e_ganha_a_porta(cliente, app, base):
    cliente.post('/equipe/levantamento/bloco/nurca:jersey-nazareno/predio', data=dict(CSRF, local_chave='_confirmar'))
    dados = dict(CSRF, codigo='A07-02', andar='0', capacidade='45', recurso_projetor='1', recurso_tomadas='1',
                 acess_sem_degrau='sim', acess_porta_80='sim', acess_banheiro_andar='nao', acess_piso_tatil='nao',
                 setor_responsavel='Coordenação de Matemática', horario_funcionamento='seg a sex, 7h30 às 22h30',
                 porta_lon='-67.864300', porta_lat='-9.957200', seguir='1')
    r = cliente.post('/equipe/levantamento/sala/jersey-nazareno-sala-2', data=dados)
    assert r.status_code == 302 and '/equipe/levantamento/sala/jersey-nazareno-sala-' in r.headers['Location']   # vai para a próxima
    with app.app_context():
        import cadastro
        import db
        s = cadastro.sala(base, 'jersey-nazareno-sala-2')
        assert s['faltando'] == [] and s['capacidade'] == 45 and s['recursos'] == ['projetor', 'tomadas']
        assert s['ultima_verificacao'] == config.hoje().isoformat() and s['porta'] == (-67.8643, -9.9572)
        assert 'levantamento em campo' in s['fonte_equipe']
        assert db.um("SELECT acao FROM auditoria WHERE categoria = 'levantamento' ORDER BY id DESC LIMIT 1")['acao'] == 'sala conferida em campo'
        ind = cadastro.indicadores(base)
        assert ind['K2']['num'] == 1 and ind['K3']['num'] == 1 and ind['K4']['num'] == 1
    publica = cliente.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'data-porta="-67.8643,-9.9572"' in publica and '45 lugares' in publica
    mapa = cliente.get('/api/mapa.json').get_json()
    assert {'chave': 'jersey-nazareno-sala-2', 'local': 'A07', 'lonlat': [-67.8643, -9.9572]} in mapa['portas']
    rota = cliente.get('/rota?de=local:A06&para=sala:jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Passo a passo' in rota


def test_posicao_fora_do_acre_e_recusada(cliente):
    r = cliente.post('/equipe/levantamento/sala/jersey-nazareno-sala-2', data=dict(CSRF, capacidade='30', porta_lon='-46.6', porta_lat='-23.5'))
    assert r.status_code == 200 and 'fora do Acre' in r.get_data(as_text=True)


def test_acessibilidade_do_predio_em_campo(cliente, app):
    cliente.post('/equipe/levantamento/bloco/nurca:jersey-nazareno/acessibilidade', data=dict(CSRF, acess_rampa='sim', acess_elevador='nao',
                                                                                              acess_banheiro_acessivel='nl', andares='2'))
    with app.app_context():
        import cadastro
        b = cadastro.bloco('A07')
        assert b['acessibilidade'] == {'rampa': True, 'elevador': False} and b['andares'] == 2
        assert b['ultima_verificacao'] == config.hoje().isoformat()


def test_conta_de_leitura_nao_salva_levantamento(app):
    criar_conta(app, 'leitor@ufac.br', 'leitura')
    c = entrar(app, 'leitor@ufac.br', SENHA)
    assert c.post('/equipe/levantamento/sala/jersey-nazareno-sala-2', data=dict(CSRF, capacidade='30')).status_code == 403
