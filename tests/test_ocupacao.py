"""Ocupação planejada (NURCA por turno, grade em CSV, mapa de calor, comparação) e piloto em tempo real (token, RIPD,
faixas, K10, alerta de contador parado, suspensão)."""
from datetime import datetime, timedelta
from io import BytesIO

import pytest

import config
from conftest import CSRF, criar_conta, entrar

SENHA = 'senha-bem-comprida-1'
ACRE = config.FUSO_ACRE


def _quando(dia_semana, hora):
    """Próxima data com aquele dia da semana (0 = segunda) e hora."""
    base = datetime(2026, 11, 30, tzinfo=ACRE)          # segunda-feira
    h, m = hora.split(':')
    return (base + timedelta(days=dia_semana)).replace(hour=int(h), minute=int(m))


# ------------------------------------------------------------------ planejada
def test_distribuicao_do_nurca_vira_ocupacao_planejada(app, base):
    with app.app_context():
        import db
        import ocupacao
        n = db.um("SELECT COUNT(*) AS n FROM ocupacao_planejada WHERE origem = 'nurca_turno'")['n']
        usos = sum(len(s['uso']) for s in base.salas_importadas if s['origem'] == 'nurca')
        assert n > usos > 0                                   # cada turno vira uma linha por dia da semana
        assert ocupacao.sincronizar_nurca(base) == 0          # já estava em dia
        p = db.um('SELECT * FROM periodo_letivo')
        assert p['periodo'] == '2026.2' and p['data_documento'] == '2026-10-30'
        sab = db.um("SELECT * FROM ocupacao_planejada WHERE turno = 'Sábado' LIMIT 1")
        assert sab['dia_semana'] == 5
        assert not db.todos("SELECT 1 FROM ocupacao_planejada WHERE curso LIKE '%@%'")


def test_salas_agora_por_turno(app, base):
    with app.app_context():
        import ocupacao
        manha = ocupacao.situacao_agora(base, _quando(0, '08:00'))
        assert manha['situacao'] == 'aula' and manha['turno'] == 'Matutino' and manha['em_uso'] > 0 and manha['livres'] >= 0
        jersey = next(b for b in manha['blocos'] if 'Jersey' in b['nome'])
        assert jersey['salas'] and all('sala' in x for x in jersey['salas'])
        assert ocupacao.situacao_agora(base, _quando(0, '13:05'))['situacao'] == 'intervalo'
        assert ocupacao.situacao_agora(base, _quando(6, '10:00'))['situacao'] == 'fora'
        assert ocupacao.situacao_agora(base, _quando(2, '23:00'))['situacao'] == 'fora'
        noite = ocupacao.situacao_agora(base, _quando(2, '19:30'))
        assert noite['turno'] == 'Noturno' and noite['em_uso'] < manha['em_uso']
        ocupacao.gravar_datas_periodo('2026.2', '2026-08-01', '2026-11-20')
        assert ocupacao.situacao_agora(base, _quando(0, '08:00'))['situacao'] == 'fora_periodo'


def test_pagina_agora_e_sala_mostram_o_plano(cliente, monkeypatch):
    html = cliente.get('/agora').get_data(as_text=True)
    assert 'Salas agora' in html and 'informativo' in html and 'Aguardando sensor' in html
    # a sala mostra o plano do NURCA num selo; o relógio fica fixo para o teste não depender da hora em que roda
    # (antes passava no fim de semana e falhava em horário de aula)
    monkeypatch.setattr(config, 'agora', lambda: _quando(6, '10:00'))
    sala = cliente.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Fora do horário das aulas' in sala and 'Distribuição do NURCA' in sala
    monkeypatch.setattr(config, 'agora', lambda: _quando(0, '08:00'))
    sala = cliente.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Turma até 12:50' in sala and 'Sist. de Informação 8º' in sala and 'Fora do horário das aulas' not in sala
    monkeypatch.setattr(config, 'agora', lambda: _quando(0, '13:00'))      # intervalo entre os turnos
    sala = cliente.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Fora do horário das aulas' in sala and 'Turma até' not in sala


def test_taxa_de_reserva_mapa_de_calor_e_painel(app, base, cliente):
    with app.app_context():
        import ocupacao
        taxas = ocupacao.taxas_por_sala('2026.2')
        assert taxas and all(0 < v['taxa'] <= 1 for v in taxas.values())
        # uma sala com os dois turnos do dia de segunda a sexta: 2 x 5h20 x 5 dias / 77h50
        duas = [v for v in taxas.values() if abs(v['horas'] - 53.33) < 0.1]
        assert duas and abs(duas[0]['taxa'] - 53.33 / ocupacao.HORAS_DISPONIVEIS) < 0.001
        calor = ocupacao.mapa_calor('2026.2', base)
        assert len(calor['colunas']) == 5 and calor['linhas']
        assert all(0 <= c <= 1 for l in calor['linhas'] for c in l['celulas'])
    html = cliente.get('/equipe/ocupacao').get_data(as_text=True)
    assert 'Mapa de calor' in html and 'Comparação entre semestres' in html and 'Aguardando sensor' in html
    csv = cliente.get('/equipe/ocupacao/reservas.csv').get_data(as_text=True)
    assert 'taxa_reserva' in csv and 'jersey-nazareno-sala-2' in csv


def test_importar_grade_csv_substitui_o_turno_e_compara_semestres(cliente, app, base):
    modelo = cliente.get('/equipe/ocupacao/modelo.csv').get_data(as_text=True)
    assert modelo.startswith('\ufeffsala;dia;inicio;fim;curso') and 'jersey-nazareno-sala-2' in modelo
    grade = ('sala;dia;inicio;fim;curso\njersey-nazareno-sala-2;seg;07:30;09:10;Matemática 1º\n'
             'jersey-nazareno-sala-2;Quarta-feira;10:00;11:40;Matemática 1º\nsala-que-nao-existe;ter;08:00;10:00;X\n'
             'jersey-nazareno-sala-3;sab;25:00;26:00;Y\n')
    r = cliente.post('/equipe/ocupacao/grade', data=dict(CSRF, periodo='2027.1', arquivo=(BytesIO(grade.encode('utf-8')), 'grade.csv')),
                     content_type='multipart/form-data', follow_redirects=True)
    html = r.get_data(as_text=True)
    assert '2 horários importados para 2027.1' in html and 'não encontrada' in html and 'horário inválido' in html
    with app.app_context():
        import ocupacao
        assert ocupacao.origem_ativa('2027.1') == 'grade_csv'
        t = ocupacao.taxas_por_sala('2027.1')
        assert set(t) == {'jersey-nazareno-sala-2'} and abs(t['jersey-nazareno-sala-2']['horas'] - (100 + 100) / 60) < 0.01
        comp = ocupacao.comparacao_periodos(base)
        assert [c['periodo'] for c in comp] == ['2027.1', '2026.2']
        calor = ocupacao.mapa_calor('2027.1', base)
        assert len(calor['colunas']) == 17                    # com a grade, cada dia útil vira coluna


def test_grade_com_dados_de_pessoas_e_recusada(cliente, app):
    grade = 'sala;dia;inicio;fim;docente\njersey-nazareno-sala-2;seg;07:30;09:10;Fulano\n'
    r = cliente.post('/equipe/ocupacao/grade', data=dict(CSRF, periodo='2027.1', arquivo=(BytesIO(grade.encode()), 'g.csv')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'não pode ter dados de pessoas' in r.get_data(as_text=True)
    with app.app_context():
        import db
        assert not db.um("SELECT 1 FROM ocupacao_planejada WHERE periodo = '2027.1'")


# ------------------------------------------------------------------ piloto em tempo real
def _ligar_piloto(app):
    with app.app_context():
        import ocupacao
        ocupacao.registrar_aprovacao('ripd', config.hoje().isoformat(), 'Procuradoria Federal junto à UFAC e coordenação', 'SEI 23107.000000/2027-00',
                                     '', 'teste')
        ocupacao.registrar_aprovacao('instalacao_sensor', config.hoje().isoformat(), 'Direção do CCET, PREFCAM e NTI', 'e-mail institucional', '', 'teste')
        ocupacao.ativar_piloto()


def _sensor(app, base, metodo='tof', capacidade=40):
    with app.app_context():
        import ocupacao
        return ocupacao.criar_sensor('Porta principal', 'jersey-nazareno-sala-2', metodo, capacidade, '1', '15', 'seg-dom 00:00-23:59', base)


def test_piloto_nao_liga_sem_ripd_e_nao_recebe_dados(app, base):
    sid, token = _sensor(app, base)
    c = app.test_client()
    agora = config.agora().replace(microsecond=0)
    leitura = {'inicio': (agora - timedelta(minutes=15)).isoformat(), 'fim': agora.isoformat(), 'valor': 10}
    r = c.post('/api/ocupacao/leituras', json=leitura, headers={'Authorization': 'Bearer ' + token})
    assert r.status_code == 423 and 'não está ativo' in r.get_json()['erro']
    with app.app_context():
        import ocupacao
        with pytest.raises(ValueError):
            ocupacao.ativar_piloto()
    assert c.post('/api/ocupacao/leituras', json=leitura, headers={'Authorization': 'Bearer mc_errado'}).status_code == 401
    assert 'Aguardando sensor' in c.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)


def test_piloto_recebe_contagem_e_publica_so_a_faixa(app, base):
    sid, token = _sensor(app, base)
    _ligar_piloto(app)
    c = app.test_client()
    assert 'Aguardando sensor' in c.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    agora = config.agora().replace(microsecond=0)
    lote = [{'inicio': (agora - timedelta(minutes=30)).isoformat(), 'fim': (agora - timedelta(minutes=15)).isoformat(), 'valor': 3},
            {'inicio': (agora - timedelta(minutes=15)).isoformat(), 'fim': agora.isoformat(), 'valor': 31}]
    r = c.post('/api/ocupacao/leituras', json=lote, headers={'Authorization': 'Bearer ' + token})
    assert r.status_code == 200 and r.get_json()['gravadas'] == 2
    html = c.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'Alto' in html and '>31<' not in html and ' 31 ' not in html          # 31 de 40: faixa alta, sem a contagem
    with app.app_context():
        import db
        assert [r['faixa'] for r in db.todos('SELECT faixa FROM ocupacao_observada ORDER BY janela_inicio')] == ['baixo', 'alto']
    # identificadores são recusados
    r = c.post('/api/ocupacao/leituras', json={'inicio': agora.isoformat(), 'valor': 2, 'mac': 'aa:bb:cc:dd:ee:ff'},
               headers={'Authorization': 'Bearer ' + token})
    assert r.status_code == 422 and 'mac' in r.get_json()['problemas'][0]
    assert c.post('/api/ocupacao/leituras', data='x', headers={'Authorization': 'Bearer ' + token}).status_code == 400


def test_pir_so_diz_vazio_ou_em_uso(app, base):
    with app.app_context():
        import ocupacao
        assert ocupacao.faixa(0, None, 'pir') == 'vazio' and ocupacao.faixa(1, None, 'pir') == 'ocupado'
        assert ocupacao.faixa(5, 40, 'wifi_agregado', fator=2.0) == 'baixo'        # 5 dispositivos / 2 = 2,5 pessoas
        assert ocupacao.faixa(20, 40, 'tof') == 'medio' and ocupacao.faixa(29, 40, 'tof') == 'alto'


def test_k10_agregacao_e_alerta_de_contador_parado(app, base):
    criar_conta(app, 'f3@ufac.br', 'ocupacao')
    sid, token = _sensor(app, base)
    _ligar_piloto(app)
    with app.app_context():
        import db
        import ocupacao
        import indicadores
        ativado = config.agora() - timedelta(hours=2)
        db.gravar_config('piloto_ativado_em', ativado.isoformat(timespec='seconds'))
        db.executar('UPDATE sensor SET criado_em = ?', (ativado.isoformat(timespec='seconds'),))
        s = ocupacao.sensor(sid)
        inicio = ativado.replace(second=0, microsecond=0)
        itens = [{'inicio': (inicio + timedelta(minutes=15 * i)).isoformat(), 'fim': (inicio + timedelta(minutes=15 * (i + 1))).isoformat(),
                  'valor': i} for i in range(4)]                         # 1 hora de leituras em 2 horas de funcionamento
        ocupacao.registrar_leituras(s, itens, base)
        k10 = ocupacao.disponibilidade(ocupacao.sensor(sid))
        assert 0.45 <= k10['valor'] <= 0.55
        assert indicadores.calcular(base)['K10']['valor'] == pytest.approx(k10['valor'])
        assert ocupacao.agregar_horas() >= 1 and db.um('SELECT COUNT(*) AS n FROM ocupacao_hora')['n'] >= 1
        # sem leitura há mais de 30 min no horário de funcionamento: um alerta só
        db.executar('UPDATE sensor SET ultimo_envio_em = ?', ((config.agora() - timedelta(hours=1)).isoformat(timespec='seconds'),))
        assert ocupacao.verificar_sensores(app.config) == 1
        assert ocupacao.verificar_sensores(app.config) == 0
        assert db.um("SELECT para FROM emails WHERE assunto LIKE '%sem leitura%'")['para'] == 'f3@ufac.br'


def test_suspender_exige_nova_aprovacao_para_retomar(app, base):
    sid, token = _sensor(app, base)
    _ligar_piloto(app)
    criar_conta(app, 'equipe@ufac.br', 'equipe')
    c = entrar(app, 'equipe@ufac.br', SENHA)
    r = c.post('/equipe/piloto/estado', data=dict(CSRF, acao='suspender', motivo='contagem estranha no fim de semana', incidente='1'),
               follow_redirects=True)
    assert 'Coleta suspensa' in r.get_data(as_text=True)
    with app.app_context():
        import db
        import ocupacao
        assert db.um('SELECT COUNT(*) AS n FROM incidente')['n'] == 1
        assert ocupacao.estado_piloto()['estado'] == 'suspenso'
        with pytest.raises(ValueError):
            ocupacao.ativar_piloto()                          # o RIPD antigo é anterior à suspensão
    assert c.post('/equipe/piloto/estado', data=dict(CSRF, acao='ativar')).status_code == 403   # equipe não liga o piloto
    agora = config.agora().replace(microsecond=0)
    r = app.test_client().post('/api/ocupacao/leituras', json={'inicio': agora.isoformat(), 'valor': 1},
                               headers={'Authorization': 'Bearer ' + token})
    assert r.status_code == 423


def test_importar_contagens_do_nti_em_csv(app, base):
    criar_conta(app, 'f3@ufac.br', 'ocupacao')
    sid, _ = _sensor(app, base, metodo='wifi_agregado')
    _ligar_piloto(app)
    c = entrar(app, 'f3@ufac.br', SENHA)
    agora = config.agora().replace(microsecond=0)
    linhas = ['inicio;fim;dispositivos'] + ['%s;%s;%d' % ((agora - timedelta(minutes=15 * (i + 1))).isoformat(),
                                                           (agora - timedelta(minutes=15 * i)).isoformat(), 5 + i) for i in range(4)]
    r = c.post('/equipe/piloto/leituras', data=dict(CSRF, sensor_id=str(sid), arquivo=(BytesIO('\n'.join(linhas).encode()), 'nti.csv')),
               content_type='multipart/form-data', follow_redirects=True)
    assert '4 leituras importadas' in r.get_data(as_text=True)
    ruim = 'inicio;fim;mac;dispositivos\n%s;%s;aa:bb;3\n' % (agora.isoformat(), agora.isoformat())
    r = c.post('/equipe/piloto/leituras', data=dict(CSRF, sensor_id=str(sid), arquivo=(BytesIO(ruim.encode()), 'ruim.csv')),
               content_type='multipart/form-data', follow_redirects=True)
    assert 'podem identificar pessoas ou aparelhos' in r.get_data(as_text=True)


def test_tela_do_piloto_mostra_token_uma_vez(app, base):
    criar_conta(app, 'f3@ufac.br', 'ocupacao')
    c = entrar(app, 'f3@ufac.br', SENHA)
    r = c.post('/equipe/piloto/sensores', data=dict(CSRF, nome='Porta da biblioteca', sala_chave='jersey-nazareno-sala-2', metodo='pir',
                                                    funcionamento='seg-sex 07:00-22:00'))
    html = r.get_data(as_text=True)
    assert 'Copie o token agora' in html and 'mc_' in html
    assert 'mc_' not in c.get('/equipe/piloto').get_data(as_text=True)
    with app.app_context():
        import db
        assert db.um('SELECT token_hash FROM sensor')['token_hash'] and 'mc_' not in db.um('SELECT token_hash FROM sensor')['token_hash']


def test_planejado_x_real(app, base):
    sid, token = _sensor(app, base)
    _ligar_piloto(app)
    with app.app_context():
        import db
        import ocupacao
        s = ocupacao.sensor(sid)
        # duas semanas atrás, numa segunda: manhã inteira com gente
        dia = (config.agora() - timedelta(days=14)).date()
        while dia.weekday() != 0:
            dia -= timedelta(days=1)
        ini = datetime(dia.year, dia.month, dia.day, 7, 30, tzinfo=ACRE)
        db.executar("INSERT INTO ocupacao_observada (sensor_id, sala_chave, janela_inicio, janela_fim, metodo, valor, faixa, recebido_em) "
                    "VALUES (?, ?, ?, ?, 'tof', 20, 'medio', ?)", (sid, s['sala_chave'], ini.isoformat(), (ini + timedelta(hours=5)).isoformat(),
                                                                  config.agora().isoformat()))
        ocupacao.agregar_horas(dias=30)
        comp = ocupacao.planejado_x_real(s['sala_chave'], base)
        assert comp['resumo']['planejado_usado'] + comp['resumo']['livre_usado'] >= 1
