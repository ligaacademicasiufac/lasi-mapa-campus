"""Rodada 6 (agente Editor), decisão da coordenação sobre as regras das medidas: sala fora do contorno do prédio e
salas sobrepostas impedem "Aprovar e publicar" (com mensagem clara); sala de destino sem porta para o corredor é aviso
listado na revisão e no editor; "Enviar para revisão" continua livre, com a lista junto."""
import json

import db
import interior
import test_interior_dados as demo
from conftest import CSRF

JSON = {'X-CSRF-Token': 'token-teste'}


def _salvar(c, elementos, andar=0):
    corpo = {'elementos': elementos, 'nota': 'teste', 'fonte': demo.FONTE, 'esperado': ''}
    r = c.post('/equipe/plantas/A07/%d/salvar' % andar, data=json.dumps(corpo), content_type='application/json', headers=JSON)
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _situacao(app, andar=0):
    with app.app_context():
        return interior.aberta('A07', andar)['situacao'] if interior.aberta('A07', andar) else interior.publicadas('A07')[andar]['situacao']


def _acoes(app):
    with app.app_context():
        return [r['acao'] for r in db.todos("SELECT acao FROM auditoria WHERE categoria = 'levantamento' ORDER BY id")]


def test_sala_fora_do_contorno_impede_publicar_mas_nao_impede_enviar(cliente, app):
    els = demo.terreo()
    els[2]['pontos'] = demo.ret(3.0, -2.0, 15.0, 9.6)                   # a sala s2 passa 5 m da parede norte
    _salvar(cliente, els)
    r = cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'enviada para revisão' in html and 'Antes de publicar, corrija 1 problema' in html
    assert _situacao(app) == 'em_revisao'
    # a revisão (página do prédio) lista o que impede e troca o botão pelo aviso de bloqueio
    assert 'id="conferencia-0-impedem"' in html and 'Impede publicar (1)' in html and 'sai do contorno do prédio' in html
    assert 'id="publicar-bloqueado-0"' in html and 'Aprovar e publicar' not in html
    # o pedido direto também é recusado, com a sala e o porquê
    r = cliente.post('/equipe/plantas/A07/0/publicar', data=CSRF, follow_redirects=True)
    texto = r.get_data(as_text=True)
    assert 'Não dá para publicar o térreo:' in texto and 'sai do contorno do prédio (canto em x 3,0 m, y -2,0 m).' in texto
    assert 'Corrija no editor ou devolva para ajuste.' in texto
    assert _situacao(app) == 'em_revisao' and 'planta publicada' not in _acoes(app)
    assert 'Planta ainda não levantada' in cliente.get('/interior/A07').get_data(as_text=True)
    # corrigida no editor (volta a rascunho), enviada de novo: publica
    els[2]['pontos'] = demo.ret(3.0, 3.1, 13.5, 9.6)
    corpo = {'elementos': els, 'nota': 'corrigida', 'fonte': demo.FONTE, 'esperado': None}
    assert cliente.post('/equipe/plantas/A07/0/salvar', data=json.dumps(corpo), content_type='application/json', headers=JSON).status_code == 200
    cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF)
    html = cliente.get('/equipe/plantas/A07').get_data(as_text=True)
    assert 'Aprovar e publicar' in html and 'conferencia-0' not in html
    cliente.post('/equipe/plantas/A07/0/publicar', data=CSRF)
    assert _situacao(app) == 'publicada' and 'planta publicada' in _acoes(app)


def test_salas_sobrepostas_impedem_publicar(cliente, app):
    els = demo.terreo()
    els[3]['pontos'] = demo.ret(13.0, 3.1, 25.0, 9.6)                   # a sala s3 entra 2 m na s2
    els[2]['rotulo'], els[3]['rotulo'] = 'Sala 2', 'Sala 3'
    _salvar(cliente, els)
    assert cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF).status_code == 302
    r = cliente.post('/equipe/plantas/A07/0/publicar', data=CSRF, follow_redirects=True)
    texto = r.get_data(as_text=True)
    assert 'Não dá para publicar o térreo: Sala 2 e Sala 3 se sobrepõem (13,0 m²).' in texto
    assert _situacao(app) == 'em_revisao'
    # o editor marca os mesmos itens (a marca "Impede publicar" vem do campo regra, no JavaScript)
    pagina = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    dados = json.loads(pagina.split('id="planta-dados">')[1].split('</script>')[0])
    assert [(a['regra'], a['elem']) for a in dados['avisos'] if a.get('regra')] == [('sobreposicao', 's2')]
    assert 'Sala fora do contorno ou sobreposta impede publicar.' in pagina


def test_porta_fora_do_corredor_e_so_aviso_na_revisao_e_no_editor(cliente, app):
    els = demo.terreo()
    els[2]['rotulo'] = 'Sala 2'
    next(e for e in els if e['id'] == 'p1')['ponto'] = [9.0, 3.1]        # porta na parede norte, 7,5 m do corredor
    salvo = _salvar(cliente, els)
    assert ('porta_corredor', 's2') in [(a.get('regra'), a['elem']) for a in salvo['avisos']]
    r = cliente.post('/equipe/plantas/A07/0/enviar', data=CSRF, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'Enviada com 1 aviso de porta e corredor' in html
    assert 'id="conferencia-0-avisos"' in html and 'Avisos (1)' in html
    assert 'Sala 2: a porta não fica na parede do corredor (está a 7,5 m dele).' in html
    assert 'conferencia-0-impedem' not in html and 'Aprovar e publicar' in html
    r = cliente.post('/equipe/plantas/A07/0/publicar', data=CSRF, follow_redirects=True)
    assert 'publicada. Já aparece na página do prédio' in r.get_data(as_text=True)
    assert _situacao(app) == 'publicada'


def test_conferencia_da_revisao_separa_as_regras(app):
    els = demo.terreo()
    els[2]['pontos'] = demo.ret(3.0, -2.0, 15.0, 9.6)
    els[3]['pontos'] = demo.ret(13.0, 3.1, 25.0, 9.6)
    next(e for e in els if e['id'] == 'p1')['ponto'] = [9.0, 3.1]
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        loc = interior.predio(b, demo.PREDIO)
        conf = interior.conferencia_da_revisao({'elementos': els}, interior.contorno_plano(loc, interior.georef_novo(loc)))
    assert {a['regra'] for a in conf['impedem']} == {'contorno', 'sobreposicao'}
    assert all(a['regra'] == 'porta_corredor' for a in conf['avisos'])
    assert interior.REGRAS_QUE_IMPEDEM == ('contorno', 'sobreposicao')
