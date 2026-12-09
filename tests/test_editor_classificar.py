"""Rodada 6 (agente Editor, D3): classificar as salas no editor (uso com cor e ícone, nome e número, capacidade,
acessível sim, não ou não sei, ligação com a sala do NURCA ou da coordenação), classificar várias de uma vez e a lista
de plantas com a contagem por uso."""
import json

import pytest

import geo
import interior
import interior_grafo as ig
import test_interior_dados as demo

JSON = {'X-CSRF-Token': 'token-teste'}
GEOREF = ig.Georef((geo.LON0, geo.LAT0), 0.0, 83.42, 21.09)


def _salvar(c, elementos, andar=0):
    corpo = {'elementos': elementos, 'nota': 'teste', 'fonte': demo.FONTE, 'esperado': ''}
    return c.post('/equipe/plantas/A07/%d/salvar' % andar, data=json.dumps(corpo), content_type='application/json', headers=JSON)


def test_validar_guarda_numero_capacidade_e_acessivel_da_sala():
    els = demo.terreo()
    els[2].update(numero=' 105 ', capacidade=40, acessivel=True, uso='informatica')
    els[3].update(numero='', capacidade=None, acessivel=None)
    limpo = interior.validar({'elementos': els}, GEOREF)['elementos']
    s2, s3 = limpo[2], limpo[3]
    assert (s2['numero'], s2['capacidade'], s2['acessivel'], s2['uso']) == ('105', 40, True, 'informatica')
    assert not {'numero', 'capacidade', 'acessivel'} & set(s3)            # "não sei" e vazio ficam sem a chave
    els[3]['acessivel'] = False
    assert interior.validar({'elementos': els}, GEOREF)['elementos'][3]['acessivel'] is False
    for ruim in (-1, 5001, 1.5, True, 'quarenta'):
        els[2]['capacidade'] = ruim
        with pytest.raises(interior.ErroPlanta, match='Capacidade inválida'):
            interior.validar({'elementos': els}, GEOREF)


def test_editor_tem_o_seletor_de_uso_com_cor_e_icone_e_classificar_varias(cliente):
    html = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    assert html.count('name="ed-uso"') == len(interior.USOS) == 13
    assert html.count('name="ed-varias-uso"') == 14                      # mais "Manter o uso"
    for u in interior.usos_lista():
        assert 'fill="%s"' % u['cor'] in html and '<span>%s</span>' % u['rotulo'] in html
    assert 'Sala do NURCA ou da coordenação' in html and '<optgroup label=' in html
    assert 'id="ed-numero"' in html and 'id="ed-capacidade"' in html and '<option value="">Não sei</option>' in html
    assert 'id="ed-varias-aplicar"' in html and 'Classificar várias' in html
    dados = json.loads(html.split('id="planta-dados">')[1].split('</script>')[0])
    assert {s['grupo'] for s in dados['salas']} <= {'nurca', 'coordenacao', 'outra'}


def test_salvar_e_reabrir_guarda_a_classificacao(cliente):
    els = demo.terreo()
    for e in (els[2], els[3]):                                            # o que "Classificar várias" manda
        e.update(uso='deposito', acessivel=False)
    els[2].update(numero='105', capacidade=40)
    assert _salvar(cliente, els).status_code == 200
    html = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    salvos = {e['id']: e for e in json.loads(html.split('id="planta-dados">')[1].split('</script>')[0])['elementos']}
    assert (salvos['s2']['uso'], salvos['s2']['numero'], salvos['s2']['capacidade'], salvos['s2']['acessivel']) == ('deposito', '105', 40, False)
    assert (salvos['s3']['uso'], salvos['s3']['acessivel']) == ('deposito', False)


def test_lista_de_plantas_conta_as_salas_por_uso(cliente, app):
    els = demo.terreo()
    els[2]['uso'] = 'informatica'
    assert _salvar(cliente, els).status_code == 200
    with app.test_request_context('/'):
        cont = interior.contagem_usos(app.extensions['repositorio'].atual())['A07']
    assert cont['informatica'] == 1 and sum(cont.values()) == sum(1 for e in els if e['tipo'] == 'sala')
    html = cliente.get('/equipe/plantas/').get_data(as_text=True)
    assert 'id="plantas-usos"' in html and 'Salas por uso' in html
    assert '<strong>1</strong> <span>Laboratório de informática</span>' in html
    assert 'guia-usos-conta-mini' in html                                 # a linha do A07 na tabela
