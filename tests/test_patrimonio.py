"""Pacote C (Acervo): patrimônio por sala (uso interno), importação do CSV, conferência no celular e relatórios."""
import io
import re

import pytest

import patrimonio

CSRF = {'csrf_token': 'token-teste'}
LOCAL = {'REMOTE_ADDR': '127.0.0.1'}
FORA = {'REMOTE_ADDR': '192.0.2.10'}
SALA = 'jersey-nazareno-sala-2'
OUTRA = 'jersey-nazareno-sala-3'

# como o sistema de patrimônio exporta (Windows-1252, ponto e vírgula, nomes de coluna do jeito dele)
CSV_SISTEMA = ('Nº Tombamento;Denominação;Grupo Material;Marca;Modelo;Nº Série;Estado de Conservação;Situação;Unidade Responsável;'
               'Data Aquisição;Valor Aquisição;Localização\r\n'
               '000123;PROJETOR MULTIMIDIA;EQUIPAMENTO DE PROCESSAMENTO DE DADOS;Epson;X41;SN-1;BOM;EM USO;CCET;10/03/2019;3.450,00;JERSEY SALA 2\r\n'
               '000124;CADEIRA GIRATORIA;MOBILIARIO EM GERAL;Flexform;;;REGULAR;EM USO;CCET;05/07/2015;420,50;JERSEY SALA 2\r\n'
               '000125;AR CONDICIONADO SPLIT;APARELHOS DE CLIMATIZACAO;LG;;;ÓTIMO;EM USO;CCET;2020-01-15;2.999,90;Jersey sala 3\r\n'
               ';SEM NUMERO;MOBILIARIO EM GERAL;;;;BOM;EM USO;CCET;;;JERSEY SALA 2\r\n'
               '000126;MESA;MOBILIARIO EM GERAL;;;;SUCATA;BAIXADO;CCET;01/01/2001;;Almoxarifado\r\n').encode('cp1252')


def _importar(cliente, csv_bytes=CSV_SISTEMA, salas=None):
    r = cliente.post('/equipe/patrimonio/importar', data=dict(CSRF, arquivo=(io.BytesIO(csv_bytes), 'bens.csv')),
                     content_type='multipart/form-data')
    assert r.status_code == 302, r.get_data(as_text=True)[:600]
    token = r.headers['Location'].rsplit('/', 1)[1]
    html = cliente.get('/equipe/patrimonio/importar/%s' % token).get_data(as_text=True)
    mapa = {}
    for pedaco in html.split('<select')[1:]:            # o palpite do app: a opção marcada em cada campo
        nome = re.search(r'name="campo_(\w+)"', pedaco.split('>', 1)[0])
        marcado = re.search(r'<option value="(\d+)" selected', pedaco.split('</select>', 1)[0])
        if nome and marcado:
            mapa[nome.group(1)] = marcado.group(1)
    dados = dict(CSRF, passo='importar', **{'campo_' + k: v for k, v in mapa.items()})
    for k, v in (salas or {}).items():
        dados['sala_%d' % k] = v
    return cliente.post('/equipe/patrimonio/importar/%s' % token, data=dados), mapa, html


def test_quem_acessa_o_patrimonio(fabrica):
    from conftest import criar_conta, entrar
    app = fabrica()
    for papel in ('admin', 'patrimonio', 'equipe', 'leitura'):
        criar_conta(app, email='%s@ufac.br' % papel, papel=papel)
    assert entrar(app, email='patrimonio@ufac.br').get('/equipe/patrimonio').status_code == 200
    assert entrar(app, email='admin@ufac.br').get('/equipe/patrimonio').status_code == 200
    assert entrar(app, email='equipe@ufac.br').get('/equipe/patrimonio').status_code == 403
    assert entrar(app, email='leitura@ufac.br').get('/equipe/patrimonio/exportar.csv').status_code == 403
    assert entrar(app, email='equipe@ufac.br').post('/equipe/patrimonio/bem/novo', data=dict(CSRF, tombamento='1', descricao='x')).status_code == 403
    pat = entrar(app, email='patrimonio@ufac.br')
    assert 'Patrimônio' in pat.get('/equipe/').get_data(as_text=True)              # aba na área da equipe
    assert pat.post('/equipe/salas/nova', data=dict(CSRF, nome='x', tipo='setor')).status_code == 403   # só patrimônio, não cadastro
    anonimo = app.test_client()
    assert anonimo.get('/equipe/patrimonio', environ_base=FORA).status_code == 302


def test_importacao_com_colunas_e_salas(app, cliente):
    r, mapa, html = _importar(cliente, salas={0: SALA, 1: OUTRA})
    assert set(mapa) >= {'tombamento', 'descricao', 'categoria', 'marca', 'estado', 'situacao', 'setor_responsavel', 'data_aquisicao',
                         'valor', 'local_texto'}
    assert 'JERSEY SALA 2' in html and 'Jersey sala 3' in html and 'Almoxarifado' in html
    corpo = r.get_data(as_text=True)
    assert 'Importação concluída' in corpo and 'linha 5: sem número de tombamento válido' in corpo
    with app.app_context():
        bens = {b['tombamento']: b for b in patrimonio.bens()}
    assert set(bens) == {'000123', '000124', '000125', '000126'}
    p = bens['000123']
    assert p['sala_chave'] == SALA and p['estado'] == 'bom' and p['situacao'] == 'em_uso' and p['valor'] == 3450.0
    assert p['data_aquisicao'] == '2019-03-10' and p['marca'] == 'Epson' and p['origem'] == 'importacao'
    assert bens['000125']['sala_chave'] == OUTRA and bens['000125']['estado'] == 'bom' and bens['000125']['data_aquisicao'] == '2020-01-15'
    assert bens['000126']['estado'] == 'inservivel' and bens['000126']['situacao'] == 'baixado' and bens['000126']['sala_chave'] == ''
    # segunda importação atualiza pelo tombamento e não apaga o que a coluna não traz
    novo = 'Tombamento;Descrição;Estado\r\n000123;PROJETOR MULTIMIDIA EPSON;Ruim\r\n000999;QUADRO BRANCO;Novo\r\n'.encode('utf-8')
    r, _, _ = _importar(cliente, novo)
    corpo = r.get_data(as_text=True)
    assert '<span class="kpi-num">1</span><span class="kpi-label">bens novos' in corpo
    assert '<span class="kpi-num">1</span><span class="kpi-label">bens atualizados' in corpo
    with app.app_context():
        p = patrimonio.por_tombamento('000123')
        assert p['descricao'] == 'PROJETOR MULTIMIDIA EPSON' and p['estado'] == 'ruim' and p['sala_chave'] == SALA and p['marca'] == 'Epson'
        assert patrimonio.por_tombamento('000999')['estado'] == 'novo'
        import db
        assert db.um("SELECT COUNT(*) AS n FROM auditoria WHERE acao = 'patrimônio importado (CSV)'")['n'] == 2


def test_importacao_recusa_arquivo_que_nao_e_csv(cliente):
    r = cliente.post('/equipe/patrimonio/importar', data=dict(CSRF, arquivo=(io.BytesIO(b'\x89PNG\r\n\x1a\n\x00\x00'), 'x.csv')),
                     content_type='multipart/form-data')
    assert r.status_code == 400 and 'não é um CSV' in r.get_data(as_text=True)
    r = cliente.post('/equipe/patrimonio/importar', data=dict(CSRF, arquivo=(io.BytesIO(b'so,cabecalho\r\n'), 'x.csv')),
                     content_type='multipart/form-data')
    assert 'pelo menos uma linha' in r.get_data(as_text=True)
    assert cliente.get('/equipe/patrimonio/importar/nao-existe-este-token').status_code == 404


def test_conferencia_no_celular_e_relatorio(app, cliente):
    _importar(cliente, salas={0: SALA, 1: OUTRA})
    r = cliente.post('/equipe/patrimonio/sala/%s/conferir' % SALA, data=CSRF)
    cid = int(r.headers['Location'].rsplit('/', 1)[1])
    html = cliente.get('/equipe/patrimonio/conferencia/%d' % cid).get_data(as_text=True)
    assert '0 de 2 conferidos' in html and 'PROJETOR MULTIMIDIA' in html and 'CADEIRA GIRATORIA' in html
    assert 'capture="environment"' in html and 'data-ler-codigo' in html
    # pelo número: desta sala marca encontrado, sem precisar escolher
    j = cliente.post('/equipe/patrimonio/conferencia/%d/marcar' % cid, data=dict(CSRF, tombamento=' 000123 '),
                     headers={'Accept': 'application/json'}).get_json()
    assert j['ok'] and j['resultado'] == 'encontrado' and j['feitos'] == 1 and j['pct'] == 50
    # bem de outra sala achado aqui
    j = cliente.post('/equipe/patrimonio/conferencia/%d/marcar' % cid, data=dict(CSRF, tombamento='000125'),
                     headers={'Accept': 'application/json'}).get_json()
    assert j['resultado'] == 'outra_sala' and 'Jersey' in j['mensagem']
    # bem sem cadastro precisa dizer o que é
    r = cliente.post('/equipe/patrimonio/conferencia/%d/marcar' % cid, data=dict(CSRF, tombamento='777777'),
                     headers={'Accept': 'application/json'})
    assert r.status_code == 400 and 'escreva o que é' in r.get_json()['mensagem']
    cliente.post('/equipe/patrimonio/conferencia/%d/marcar' % cid, data=dict(CSRF, tombamento='777777', descricao='Cadeira preta sem plaqueta'))
    # estado mudou (formulário sem JavaScript)
    r = cliente.post('/equipe/patrimonio/conferencia/%d/marcar' % cid, data=dict(CSRF, tombamento='000123', resultado='estado_mudou',
                                                                                  estado_novo='ruim'), follow_redirects=True)
    assert '000123: Estado mudou.' in r.get_data(as_text=True)
    # concluir sem nome não vale; com nome, o que ficou sem marca entra como não encontrado
    r = cliente.post('/equipe/patrimonio/conferencia/%d/concluir' % cid, data=dict(CSRF, declaro='1'), follow_redirects=True)
    assert 'nome de quem conferiu' in r.get_data(as_text=True)
    r = cliente.post('/equipe/patrimonio/conferencia/%d/concluir' % cid, data=dict(CSRF, conferente_nome='Demonstração LASI',
                                                                                    conferente_setor='Patrimônio', declaro='1'), follow_redirects=True)
    rel = r.get_data(as_text=True)
    assert 'Relatório de conferência de patrimônio' in rel and 'Demonstração LASI' in rel and 'Quem conferiu' in rel
    assert 'Cadeira preta sem plaqueta' in rel and 'registrado em' in rel and 'Não encontrado' in rel
    assert 'Registrar a transferência no sistema de patrimônio' in rel
    with app.app_context():
        p = patrimonio.por_tombamento('000123')
        assert p['estado'] == 'ruim' and p['ultima_conferencia']
        assert patrimonio.por_tombamento('000125')['sala_chave'] == OUTRA           # o app não muda a sala do bem sozinho
        itens = {i['tombamento']: i['resultado'] for i in patrimonio.itens_conferencia(cid)}
    assert itens == {'000123': 'estado_mudou', '000124': 'nao_encontrado', '000125': 'outra_sala', '777777': 'novo'}
    assert cliente.post('/equipe/patrimonio/conferencia/%d/marcar' % cid, data=dict(CSRF, tombamento='000124'),
                        headers={'Accept': 'application/json'}).status_code == 400   # concluída não muda
    bloco = cliente.get('/equipe/patrimonio/bloco/A07').get_data(as_text=True)
    assert 'Patrimônio do' in bloco and 'Bem sem cadastro: 1' in bloco
    assert 'Já havia' not in cliente.post('/equipe/patrimonio/sala/%s/conferir' % SALA, data=CSRF, follow_redirects=True).get_data(as_text=True)


def test_qr_da_porta_abre_a_sala_no_patrimonio(cliente):
    cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['sala:%s' % SALA, 'local:A07']))
    r = cliente.get('/equipe/patrimonio/qr?codigo=https://mapa.ufac.br/q/Q0001')
    assert r.headers['Location'].endswith('/equipe/patrimonio/sala/%s' % SALA)
    assert cliente.get('/equipe/patrimonio/qr?codigo=Q0002').headers['Location'].endswith('/equipe/patrimonio/bloco/A07')
    assert cliente.get('/equipe/patrimonio/qr?codigo=https://outro.site/x').headers['Location'].endswith('/equipe/patrimonio')


def test_patrimonio_nunca_vai_ao_publico(app, cliente):
    _importar(cliente, salas={0: SALA, 1: OUTRA})
    visitante = app.test_client()
    publico = [visitante.get(u, environ_base=FORA).get_data(as_text=True) for u in
               ('/sala/%s' % SALA, '/dados/salas.csv', '/dados/locais.geojson', '/api/mapa.json', '/buscar?q=projetor', '/local/A07')]
    for texto in publico:
        assert '000123' not in texto and 'PROJETOR MULTIMIDIA' not in texto and '3.450' not in texto
    # a equipe escolhe a categoria que aparece como "sim" na página da sala
    html = cliente.get('/equipe/patrimonio/resumo-publico').get_data(as_text=True)
    cats = re.findall(r'<th scope="row">([^<]+)</th><td><label class="sr-only" for="rotulo-(\d+)"', html)
    idx = next(i for c, i in cats if c.startswith('EQUIPAMENTO DE PROCESSAMENTO'))
    cliente.post('/equipe/patrimonio/resumo-publico', data=dict(CSRF, **{'rotulo_%s' % idx: 'Projetor'}))
    sala = visitante.get('/sala/%s' % SALA, environ_base=FORA).get_data(as_text=True)
    assert 'Na sala, pelo patrimônio' in sala and 'Projetor' in sala and '000123' not in sala and 'Epson' not in sala
    assert 'Na sala, pelo patrimônio' not in visitante.get('/sala/%s' % OUTRA, environ_base=FORA).get_data(as_text=True)
    exp = cliente.get('/equipe/patrimonio/exportar.csv')
    assert exp.headers['Content-Type'] == 'text/csv; charset=utf-8'
    assert exp.mimetype == 'text/csv' and '000123' in exp.get_data(as_text=True) and 'uso-interno' in exp.headers['Content-Disposition']
    assert exp.headers['Cache-Control'] == 'no-store'
    with app.app_context():
        import db
        assert db.um("SELECT COUNT(*) AS n FROM auditoria WHERE categoria = 'exportacao' AND acao LIKE 'patrimônio exportado%'")['n'] == 1


def test_cadastro_de_bem_e_foto_sem_metadados(app, cliente):
    from test_historias import jpeg_com_gps
    r = cliente.post('/equipe/patrimonio/bem/novo', data=dict(CSRF, tombamento='A-555', descricao='Notebook do laboratório', sala_chave=SALA,
                                                              estado='bom', situacao='em_uso', valor='4.100,00', data_aquisicao='2024-02-01'))
    assert r.status_code == 302
    bid = int(r.headers['Location'].rsplit('/', 1)[1])
    r = cliente.post('/equipe/patrimonio/bem/novo', data=dict(CSRF, tombamento='A-555', descricao='Duplicado'))
    assert r.status_code == 400 and 'Já existe um bem' in r.get_data(as_text=True)
    r = cliente.post('/equipe/patrimonio/bem/novo', data=dict(CSRF, tombamento='x<script>', descricao='Ruim'))
    assert r.status_code == 400
    r = cliente.post('/equipe/patrimonio/bem/%d/foto' % bid, data=dict(CSRF, arquivo=(io.BytesIO(jpeg_com_gps()), 'p.jpg')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'Foto guardada' in r.get_data(as_text=True)
    with app.app_context():
        import db
        f = db.um('SELECT * FROM patrimonio_foto WHERE bem_id = ?', (bid,))
    foto = cliente.get('/equipe/patrimonio/foto/%d' % f['id'])
    assert foto.mimetype == 'image/jpeg' and b'GPSLatitude' not in foto.data and 'no-store' in foto.headers['Cache-Control']
    foto.close()
    r = cliente.post('/equipe/patrimonio/bem/%d/foto' % bid, data=dict(CSRF, arquivo=(io.BytesIO(b'<html>'), 'p.jpg')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'JPEG, PNG ou WebP' in r.get_data(as_text=True)
    assert cliente.post('/equipe/patrimonio/foto/%d/apagar' % f['id'], data=CSRF).status_code == 302


@pytest.mark.parametrize('entrada, esperado', [('Bom', 'bom'), ('ÓTIMO', 'bom'), ('Péssimo', 'ruim'), ('Inservível', 'inservivel'),
                                               ('novo', 'novo'), ('', ''), ('Azul', None)])
def test_estado_de_conservacao_do_sistema(entrada, esperado):
    assert patrimonio._estado(entrada) == esperado


def test_adivinha_colunas_e_salas(app):
    cab = ['NUMERO PATRIMONIO', 'DESCRIÇÃO DO BEM', 'Localização', 'Valor de aquisição', 'Observação']
    m = patrimonio.adivinhar(cab)
    assert m == {'tombamento': 0, 'descricao': 1, 'local_texto': 2, 'valor': 3, 'observacoes': 4}
    with app.test_request_context():
        salas = patrimonio.todas_salas()
        assert patrimonio.sala_para_local('Bloco qualquer', salas) == ''
        sala = salas[SALA]
        assert patrimonio.sala_para_local(sala['titulo'].upper(), salas) == SALA
