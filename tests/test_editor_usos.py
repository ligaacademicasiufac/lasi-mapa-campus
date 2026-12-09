"""Rodada 6 (agente Editor, D1): a tabela única dos usos das salas (interior.USOS), usada pelas plantas 2D, pelo editor,
pela planta sugerida e pela maquete (/api/plantas/usos.json). As 6 chaves da rodada 5 continuam valendo."""
import json
import re

import geo
import icones
import interior
import interior_grafo as ig
import plantas_sugeridas
import test_interior_dados as demo

CHAVES = ['aula', 'informatica', 'laboratorio', 'auditorio', 'biblioteca', 'administrativo', 'coordenacao', 'professores', 'apoio',
          'copa', 'deposito', 'banheiro', 'circulacao']
ANTIGAS = ['aula', 'laboratorio', 'administrativo', 'apoio', 'banheiro', 'circulacao']
TEXTO_SALA, PAREDE = '#1c1c1f', '#4b4c63'          # cor do nome da sala e da parede (salas.css)


def _luminancia(cor):
    def canal(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def _contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_tabela_tem_as_13_chaves_do_brief_e_as_6_antigas():
    assert list(interior.USOS) == CHAVES
    assert set(ANTIGAS) <= set(interior.USOS)
    esperado = {'aula': ('Sala de aula', 'presentation', True), 'informatica': ('Laboratório de informática', 'monitor', True),
                'laboratorio': ('Laboratório', 'flask-conical', True), 'auditorio': ('Auditório', 'theater', True),
                'biblioteca': ('Biblioteca e estudo', 'library', True), 'administrativo': ('Administração e secretaria', 'briefcase', True),
                'coordenacao': ('Coordenação', 'id-card', True), 'professores': ('Sala de professores', 'users', True),
                'apoio': ('Apoio e serviços', 'wrench', True), 'copa': ('Copa e convivência', 'coffee', True),
                'deposito': ('Depósito', 'package', False), 'banheiro': ('Banheiro', 'bath', False),
                'circulacao': ('Escada e elevador', 'footprints', False)}
    for k, (rotulo, icone, destino) in esperado.items():
        u = interior.USOS[k]
        assert (u['rotulo'], u['icone'], u['destino']) == (rotulo, icone, destino), k
        assert icone in icones.SVG, icone                    # o ícone existe (cor, ícone e palavra andam juntos)
    assert interior.USOS['banheiro']['pelo_ponto'] == 'banheiro'
    assert interior.SEM_DESTINO == ('deposito', 'banheiro', 'circulacao')


def test_cores_claras_distintas_com_contraste_para_o_nome_e_a_parede():
    cores = [u['cor'] for u in interior.USOS.values()]
    assert all(re.fullmatch(r'#[0-9a-f]{6}', c) for c in cores)
    assert len(set(cores)) == len(cores)
    for k, u in interior.USOS.items():
        assert _contraste(TEXTO_SALA, u['cor']) >= 4.5, k     # AA para o nome da sala
        assert _contraste(PAREDE, u['cor']) >= 3.0, k         # parede e contorno: pelo menos 3:1


def test_uso_pelo_nome():
    casos = {'Coordenação de Matemática': 'coordenacao', 'Coordenação do curso de Física': 'coordenacao',
             'Laboratório de Informática I': 'informatica', 'Laboratório de Química': 'laboratorio', 'Sala dos professores': 'professores',
             'Auditório': 'auditorio', 'Miniauditório': 'auditorio', 'Acervo': 'biblioteca', 'Sala de estudo 2': 'biblioteca',
             'Depósito 3': 'deposito', 'Almoxarifado': 'deposito', 'Secretaria': 'administrativo', 'Copa': 'copa', 'Banheiro': 'banheiro',
             'Sala 5': None, 'Sala de apoio': None, '': None}
    for nome, uso in casos.items():
        assert interior.uso_pelo_nome(nome) == uso, nome
    assert interior.uso_pelo_nome('Sala 5', 'aula') == 'aula'


def test_uso_da_sala_escolha_do_desenho_vem_primeiro():
    lab = {'tipo': 'laboratorio', 'nome': 'Laboratório de Informática 2'}
    coord = {'tipo': 'setor', 'nome': 'Coordenação de Matemática'}
    assert interior.uso_da_sala({'uso': 'auditorio'}, lab) == 'auditorio'
    assert interior.uso_da_sala({}, lab) == 'informatica'
    assert interior.uso_da_sala({}, coord) == 'coordenacao'
    assert interior.uso_da_sala({}, {'tipo': 'sala_aula', 'nome': 'Sala 5'}) == 'aula'
    assert interior.uso_da_sala({'rotulo': 'Coordenação (demonstração)'}) == 'coordenacao'
    assert interior.uso_da_sala({'rotulo': 'Sala 12'}) == 'aula'
    assert interior.uso_da_sala({'uso': 'nao-existe', 'rotulo': 'Depósito'}) == 'deposito'


def test_validar_aceita_chaves_novas_e_antigas_e_descarta_as_desconhecidas():
    g = ig.Georef((geo.LON0, geo.LAT0), 0.0, 40, 20)
    els = [{'id': 's%d' % (i + 1), 'tipo': 'sala', 'pontos': demo.ret(i, 0, i + 1, 2), 'rotulo': 'Sala', 'uso': k}
           for i, k in enumerate(CHAVES + ['cozinha', 7, None])]
    limpo = interior.validar({'elementos': els}, g)
    usos = [e.get('uso') for e in limpo['elementos']]
    assert usos == CHAVES + [None, None, None]


def test_api_dos_usos(cliente):
    r = cliente.get('/api/plantas/usos.json')
    assert r.status_code == 200 and r.mimetype == 'application/json'
    assert 'max-age' in r.headers['Cache-Control']
    d = r.get_json()
    assert d['formato'] == 1 and d['padrao'] == 'aula'
    assert [u['chave'] for u in d['usos']] == CHAVES
    for u in d['usos']:
        assert set(u) == {'chave', 'rotulo', 'cor', 'icone', 'destino', 'pelo_ponto', 'icone_svg'}
        assert u['icone_svg'].startswith('<') and u['cor'] == interior.USOS[u['chave']]['cor']
    assert [u['chave'] for u in d['usos'] if not u['destino']] == ['deposito', 'banheiro', 'circulacao']


def _publicar(app, elementos_por_andar):
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        loc = interior.predio(b, demo.PREDIO)
        georef = interior.georef_novo(loc)
        salas = set(interior.salas_do_predio(b, loc.chave))
        for andar, els in elementos_por_andar.items():
            limpo = interior.validar({'elementos': els}, georef, salas, interior.qrs_do_predio(b, loc.chave))
            linha = interior.salvar(loc, andar, limpo, nota='teste', fonte=demo.FONTE, quem='teste@example.org')
            interior.enviar(linha, 'teste@example.org')
            interior.publicar(interior.planta_por_id(linha['id']), 'teste@example.org')


def test_planta_2d_pinta_pela_tabela_e_a_legenda_mostra_so_os_usos_do_predio(cliente, app):
    terreo = demo.terreo()
    for e in terreo:
        if e['id'] == 's9':
            e['uso'] = 'informatica'
    terreo.append({'id': 's10', 'tipo': 'sala', 'pontos': demo.ret(55.0, 3.1, 60.0, 9.6), 'rotulo': 'Depósito 1', 'uso': 'deposito'})
    terreo.append({'id': 'p9', 'tipo': 'porta', 'ponto': [57.0, 9.6]})
    _publicar(app, {0: terreo, 1: demo.primeiro()})
    html = cliente.get('/interior/A07').get_data(as_text=True)
    cor = interior.USOS['informatica']['cor']
    assert re.search(r"class='guia-sala guia-uso-informatica' data-elem='s9'>(<title>[^<]*</title>)?<polygon points='[^']+' fill='%s'/>"
                     % cor, html)
    assert "guia-uso-deposito" in html and "fill='%s'" % interior.USOS['deposito']['cor'] in html
    legenda = html.split('class="guia-legenda"')[1].split('</ul>')[0]
    presentes = re.findall(r'data-uso="([a-z]+)"', legenda)
    assert presentes == ['aula', 'informatica', 'laboratorio', 'deposito']       # na ordem da tabela, só os do prédio
    assert 'Laboratório de informática' in legenda and 'Depósito' in legenda and 'Auditório' not in legenda
    assert legenda.count('class="guia-leg-cor"') == 4 and legenda.count('guia-leg-icone') == 4   # cor, ícone e palavra
    dados = json.loads(html.split('id="guia-dados">')[1].split('</script>')[0])
    assert [u['chave'] for u in dados['usos']] == presentes
    # depósito não é destino: fora da lista "Para onde" e sem link para o /ir
    with app.test_request_context('/'):
        pp = interior.predio_com_planta(app.extensions['repositorio'].atual(), 'A07')
        assert 's10' not in {d['valor'].split(':')[1] for d in pp.destinos()}
        assert 's9' in {d['valor'].split(':')[1] for d in pp.destinos()}
        assert not pp.rotulos[0]['s10']['url']


def test_legenda_sem_lista_mostra_os_6_usos_de_sempre(app):
    with app.test_request_context('/'):
        from flask import render_template_string
        html = render_template_string("{% import 'interior_macros.html' as gm %}{{ gm.legenda() }}")
    assert re.findall(r'data-uso="([a-z]+)"', html) == ANTIGAS


def test_editor_recebe_a_tabela_dos_usos(cliente, app):
    demo.publicar_demo(app)
    html = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    dados = json.loads(html.split('id="planta-dados">')[1].split('</script>')[0])
    assert [u['chave'] for u in dados['usos']] == CHAVES and dados['uso_padrao'] == 'aula'
    assert dados['usos'][1] == {'chave': 'informatica', 'rotulo': 'Laboratório de informática', 'cor': interior.USOS['informatica']['cor'],
                                'icone': 'monitor', 'destino': True}


def test_planta_sugerida_usa_as_chaves_novas_pelo_nome(app):
    nomes = plantas_sugeridas.NOMES
    fixos = {n: u for perfil in nomes.values() for n, u, _ in perfil['fixos']}
    assert fixos['Coordenação'] == 'coordenacao' and fixos['Sala dos professores'] == 'professores'
    assert fixos['Salão de estudo'] == 'biblioteca' and fixos['Secretaria'] == 'administrativo'
    assert nomes['biblioteca']['salao'] == ('Acervo', 'biblioteca') and nomes['auditorio']['salao'] == ('Auditório', 'auditorio')
    assert nomes['alimentacao']['salao'] == ('Salão', 'copa')
    ciclos = {n: u for perfil in nomes.values() for n, u, _ in perfil['ciclo']}
    assert ciclos['Depósito {n}'] == 'deposito' and ciclos['Sala de estudo {n}'] == 'biblioteca'
    todos = {u for perfil in nomes.values() for _, u, _ in perfil['fixos'] + perfil['ciclo']}
    todos |= {perfil['salao'][1] for perfil in nomes.values() if 'salao' in perfil}
    assert todos <= set(interior.USOS)
    # no A07 (bloco de ensino) a planta gerada tem a coordenação e a sala dos professores com as chaves novas
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        por_andar = plantas_sugeridas.gerar(b, interior.predio(b, 'A07'))
    salas = [e for els in por_andar.values() for e in els if e['tipo'] == 'sala']
    usos = {e.get('rotulo'): e.get('uso') for e in salas if e.get('rotulo')}
    assert usos.get('Coordenação') == 'coordenacao' and usos.get('Sala dos professores') == 'professores'
    assert all(e.get('uso') in interior.USOS for e in salas)
