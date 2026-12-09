"""Rodada 6 (agente Editor, D2): regras das medidas das salas, as mesmas do editor ao vivo e do servidor ao salvar:
sala dentro do contorno do prédio, salas sem sobreposição e sala que é destino com porta na parede do corredor."""
import copy
import json

import pytest

import interior
import test_interior_dados as demo

JSON = {'X-CSRF-Token': 'token-teste'}
QUADRADO = [(0, 0), (10, 0), (10, 10), (0, 10)]


def _contorno(app):
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        loc = interior.predio(b, demo.PREDIO)
        return interior.contorno_plano(loc, interior.georef_novo(loc))


def _regras(elementos, contorno=None):
    return [(a['regra'], a['elem'], a['texto']) for a in interior.conferir_medidas(elementos, contorno)]


def _sala(eid, pontos, **kw):
    return dict({'id': eid, 'tipo': 'sala', 'pontos': pontos, 'rotulo': kw.pop('rotulo', 'Sala %s' % eid), 'sala': ''}, **kw)


def test_area_sobreposta_exata_para_retangulos_e_para_sala_em_l():
    assert interior.area_sobreposta(QUADRADO, [(5, 5), (15, 5), (15, 15), (5, 15)]) == pytest.approx(25.0)
    assert interior.area_sobreposta(QUADRADO, [(10, 0), (20, 0), (20, 10), (10, 10)]) == pytest.approx(0.0)   # parede encostada
    assert interior.area_sobreposta(QUADRADO, [(20, 20), (30, 20), (30, 30)]) == 0.0
    em_l = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]          # L de 64 m²
    assert interior.area_sobreposta(em_l, [(5, 5), (9, 5), (9, 9), (5, 9)]) == pytest.approx(0.0)   # no vão do L
    assert interior.area_sobreposta(em_l, [(2, 2), (6, 2), (6, 6), (2, 6)]) == pytest.approx(12.0)
    outro_l = [(2, 2), (12, 2), (12, 6), (6, 6), (6, 12), (2, 12)]
    assert interior.area_sobreposta(em_l, outro_l) == pytest.approx(28.0, abs=0.5)          # dois L: contagem na grade (16 + 4 + 8)


def test_planta_de_demonstracao_passa_nas_tres_regras(app):
    contorno = _contorno(app)
    assert _regras(demo.terreo(), contorno) == []
    assert _regras(demo.primeiro(), contorno) == []


def test_sala_fora_do_contorno_diz_qual_e_o_canto(app):
    els = demo.terreo()
    els[2]['pontos'] = demo.ret(3.0, -2.0, 15.0, 9.6)                   # Sala 2 passa 5 m da parede norte
    regras = _regras(els, _contorno(app))
    assert [(r, e) for r, e, _ in regras] == [('contorno', 's2')]
    assert regras[0][2] == 'Sala s2 sai do contorno do prédio (canto em x 3,0 m, y -2,0 m).'
    assert _regras(els) == []                                               # sem o contorno, essa regra não roda


def test_salas_sobrepostas_dizem_as_duas_e_a_area():
    els = demo.terreo()
    els[3]['pontos'] = demo.ret(13.0, 3.1, 25.0, 9.6)                   # Sala 3 entra 2 m na Sala 2
    els[2]['rotulo'], els[3]['rotulo'] = 'Sala 2', 'Sala 3'
    regras = _regras(els)
    assert regras == [('sobreposicao', 's2', 'Sala 2 e Sala 3 se sobrepõem (13,0 m²).')]


def test_porta_precisa_dar_para_o_corredor():
    els = demo.terreo()
    els[2]['rotulo'] = 'Sala 2'
    porta = next(e for e in els if e['id'] == 'p1')
    porta['ponto'] = [9.0, 3.1]                                             # porta na parede norte, 7,5 m do corredor
    assert _regras(els) == [('porta_corredor', 's2', 'Sala 2: a porta não fica na parede do corredor (está a 7,5 m dele).')]
    # sala longe de qualquer corredor
    longe = copy.deepcopy(demo.terreo())
    longe.append(_sala('s20', demo.ret(60.0, 14.5, 66.0, 18.0), rotulo='Sala 20'))
    longe.append({'id': 'p20', 'tipo': 'porta', 'ponto': [63.0, 18.0]})
    longe[0]['pontos'] = [[4.5, 10.6], [56.0, 10.6]]                       # corredor termina antes da sala
    assert ('porta_corredor', 's20', 'Sala 20 não encosta em nenhum corredor: a porta precisa dar para um corredor.') in _regras(longe)


def test_sala_que_nao_e_destino_nao_precisa_de_porta_no_corredor():
    els = demo.terreo()
    porta = next(e for e in els if e['id'] == 'p1')
    porta['ponto'] = [9.0, 3.1]
    for uso in ('deposito', 'circulacao', 'banheiro'):
        els[2]['uso'] = uso
        assert _regras(els) == [], uso
    els[2]['uso'] = 'informatica'
    assert [r for r, _, _ in _regras(els)] == ['porta_corredor']


def test_salvar_no_editor_devolve_as_regras_das_medidas(cliente, app):
    els = demo.terreo()
    els[2]['pontos'] = demo.ret(3.0, -2.0, 15.0, 9.6)
    els[3]['pontos'] = demo.ret(13.0, 3.1, 25.0, 9.6)
    corpo = {'elementos': els, 'nota': 'teste', 'fonte': demo.FONTE, 'esperado': ''}
    r = cliente.post('/equipe/plantas/A07/0/salvar', data=json.dumps(corpo), content_type='application/json', headers=JSON)
    assert r.status_code == 200, r.get_data(as_text=True)
    regras = {(a.get('regra'), a['elem']) for a in r.get_json()['avisos']}
    assert {('contorno', 's2'), ('sobreposicao', 's2')} <= regras
    # o editor abre com os mesmos avisos (a conferência roda ao abrir)
    html = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    dados = json.loads(html.split('id="planta-dados">')[1].split('</script>')[0])
    assert {('contorno', 's2'), ('sobreposicao', 's2')} <= {(a.get('regra'), a['elem']) for a in dados['avisos']}
