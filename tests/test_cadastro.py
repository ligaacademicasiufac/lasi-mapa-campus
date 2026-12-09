"""Regras do cadastro (doc 10) e indicadores (doc 09) com o banco de teste e a base real."""
from datetime import date, timedelta

import cadastro
import config
import db


def test_sala_importada_comeca_incompleta_e_completa_depois_da_conferencia(app, base):
    with app.test_request_context():
        s = cadastro.sala(base, 'jersey-nazareno-sala-2')
        assert s['origem'] == 'nurca' and s['ccet'] is True
        assert 'capacidade' in s['faltando'] and 'local' in s['faltando']      # ligação automática ainda não conferida
        cadastro.gravar_sala('jersey-nazareno-sala-2', 'nurca', {
            'codigo': 'A07-02', 'nome': 'Sala 2', 'tipo': 'sala_aula', 'local_chave': 'A07', 'andar': 0, 'capacidade': 50,
            'recursos': ['projetor'], 'acessibilidade': {k: True for k in cadastro.ACESSIBILIDADE_SALA},
            'setor_responsavel': 'Coordenação de Sistemas de Informação', 'horario_funcionamento': 'Seg a sex, 7h30 às 22h30',
            'visibilidade': 'publica', 'fonte': 'Visita ao local', 'ultima_verificacao': config.hoje().isoformat()})
        s = cadastro.sala(base, 'jersey-nazareno-sala-2')
        assert s['faltando'] == [] and s['preenchimento'] == 1.0
        assert s['titulo'] == 'A07-02 · Sala 2 · Bloco Jersey Nazareno'
        assert s['uso']                                  # o uso do NURCA continua vindo da fonte
        assert cadastro.verificada_recentemente(s)


def test_elevador_so_conta_acima_do_terreo():
    s = {'tipo': 'setor', 'local': object(), 'local_confirmado': True, 'andar': 0, 'recursos': [], 'codigo': 'X', 'nome': 'X',
         'acessibilidade': {k: False for k in cadastro.ACESSIBILIDADE_SALA if k != 'elevador'}, 'setor_responsavel': 'S',
         'horario_funcionamento': 'H', 'visibilidade': 'publica', 'fonte': 'F', 'ultima_verificacao': '2026-11-01'}
    assert cadastro.faltando(s) == []
    s['andar'] = 1
    assert cadastro.faltando(s) == ['acessibilidade']


def test_qr_code_gera_uma_vez_e_conta_leitura(app, base):
    with app.test_request_context():
        q1 = cadastro.gerar_qr('sala', 'jersey-nazareno-sala-2')
        q2 = cadastro.gerar_qr('sala', 'jersey-nazareno-sala-2')
        assert q1['codigo'] == q2['codigo'] == 'Q0001' and q1['status'] == 'gerado'
        assert cadastro.contar_leitura('Q0001', 'sala', 'jersey-nazareno-sala-2')
        assert not cadastro.contar_leitura('Q0001', 'sala', 'outra-sala')      # QR de outra porta não conta
        cadastro.mudar_status_qr('Q0001', 'ativo')
        ind = cadastro.indicadores(base)
        assert ind['O3']['ativos_ccet'] == 1 and ind['K6']['leituras'] == 1 and ind['K6']['valor'] == 1
        assert cadastro.url_publica('https://mapa.teste', 'sala', 'x', 'Q0001') == 'https://mapa.teste/q/Q0001'
    assert cadastro.url_publica('https://mapa.teste/', 'local', 'A06') == 'https://mapa.teste/local/A06'


def test_k7_conta_resolvidos_no_prazo_e_abertos_atrasados(app, base):
    with app.test_request_context():
        hoje = config.hoje()
        p1 = cadastro.registrar_aviso('local', 'A06', 'Bloco A06', 'nome', 'A placa diz outra coisa.', 'contato@teste.invalid')
        p2 = cadastro.registrar_aviso('local', 'A07', 'Bloco A07', 'local', 'O prédio fica do outro lado.', '')
        assert p1 == 'E-%d-0001' % hoje.year and p2.endswith('0002')
        antigo = (hoje - timedelta(days=20)).isoformat() + 'T10:00:00-05:00'
        db.executar('UPDATE correcao SET criado_em = ? WHERE protocolo = ?', (antigo, p2))     # aberto há 20 dias
        id1 = db.um('SELECT id FROM correcao WHERE protocolo = ?', (p1,))['id']
        cadastro.mudar_status_aviso(id1, 'resolvido', 'Nome corrigido no OSM.')
        linha = db.um('SELECT * FROM correcao WHERE id = ?', (id1,))
        assert linha['contato'] == ''                    # e-mail apagado ao encerrar
        assert linha['resolvido_em'] == hoje.isoformat()
        k7 = cadastro.indicadores(base)['K7']
        assert (k7['num'], k7['den'], k7['abertos'], k7['atrasados']) == (1, 2, 1, 1)


def test_indicadores_com_banco_vazio(app, base):
    with app.test_request_context():
        ind = cadastro.indicadores(base)
        assert ind['K2']['den'] > 0 and ind['K2']['num'] == 0
        assert ind['K6']['valor'] is None and ind['K7']['valor'] is None
        assert ind['O3']['meta'] == 30
        assert ind['O3']['dias_para_prazo'] == (date(2027, 4, 30) - config.hoje()).days
