"""Rotas do app com o Flask test client: páginas públicas, aviso de erro, área da equipe e segurança."""
import re

import pytest

import seguranca

CSRF = {'csrf_token': 'token-teste'}
LOCAL = {'REMOTE_ADDR': '127.0.0.1'}
FORA = {'REMOTE_ADDR': '192.0.2.10'}


@pytest.mark.parametrize('url', ['/', '/?q=a06', '/buscar?q=biblioteca', '/lugares', '/local/A06', '/sala/jersey-nazareno-sala-2',
                                 '/sala/coordenacao-sistemas-de-informacao', '/rota', '/rota?de=local:A06&para=local:A07',
                                 '/rota?de=gps:-9.956,-67.865&para=sala:jersey-nazareno-sala-2&sem_escadas=1', '/dados', '/sobre'])
def test_paginas_publicas_abrem(cliente, url):
    r = cliente.get(url)
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert '<html lang="pt-BR">' in html and 'colaboradores do OpenStreetMap' in html


def test_api_do_mapa_e_da_busca(cliente):
    m = cliente.get('/api/mapa.json').get_json()
    assert m['predios']['features'] and m['vias']['features'] and m['contorno']
    b = cliente.get('/api/busca?q=jersey sala 2').get_json()
    assert b['resultados'][0]['chave'] == 'jersey-nazareno-sala-2'


def test_rota_entre_predios_tem_passos(cliente):
    html = cliente.get('/rota?de=local:A06&para=local:A07').get_data(as_text=True)
    assert 'Passo a passo' in html and 'corredor coberto' in html
    assert re.search(r'"distancia_m":\s*\d+', html)


def test_rota_com_gps_longe_do_campus_explica(cliente):
    html = cliente.get('/rota?de=gps:-9.90,-67.80&para=local:A07').get_data(as_text=True)
    assert 'Fora do campus' in html


def test_rota_entre_blocos_vizinhos_nao_da_volta_pelas_ruas(cliente, base):
    # B05 (restaurante) e A07 ficam a cerca de 130 m em linha reta; só pelas ruas mapeadas seriam mais de 900 m
    r = base.grafo.rota(base.local('B05').vertices, base.local('A07').vertices)
    assert 'erro' not in r and r['distancia_m'] < 2 * r['linha_reta_m']
    assert r['sem_caminho_mapeado_m'] > 0                                  # parte por área aberta, tracejada


def test_rota_usa_o_codigo_e_marca_a_opcao_da_lista(cliente, base):
    chave = base.local('G01').chave                                         # G01 vem do comunicado da Reitoria
    html = cliente.get('/rota?de=local:A01&para=local:G01').get_data(as_text=True)
    assert 'value="local:%s" selected' % chave in html and 'min a pé' in html
    html = cliente.get('/rota?de=local:A07&para=sala:jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'ficam no mesmo prédio' in html


def test_dados_abertos_csv_e_geojson(cliente):
    csv = cliente.get('/dados/salas.csv')
    assert csv.mimetype == 'text/csv' and 'jersey-nazareno-sala-2' in csv.get_data(as_text=True)
    gj = cliente.get('/dados/locais.geojson').get_json()
    assert gj['type'] == 'FeatureCollection' and 'ODbL' in gj['licenca']


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get('/')
    csp = r.headers['Content-Security-Policy']
    assert "script-src 'self'" in csp and 'https://tile.openstreetmap.org' in csp
    assert r.headers['X-Frame-Options'] == 'DENY'
    assert 'HttpOnly' in cliente.get('/local/A06').headers.get('Set-Cookie', 'HttpOnly')


# ------------------------------------------------------------------ aviso de erro
def test_aviso_de_erro_salva_e_mostra_protocolo(cliente, app):
    r = cliente.post('/avisar', data=dict(CSRF, alvo='sala:jersey-nazareno-sala-2', tipo='capacidade',
                                          descricao='A sala tem 40 cadeiras.', contato=''), follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'Aviso E-' in html and 'recebido' in html
    painel = cliente.get('/equipe/avisos').get_data(as_text=True)
    assert 'A sala tem 40 cadeiras.' in painel


def test_aviso_sem_csrf_e_recusado(cliente):
    r = cliente.post('/avisar', data={'alvo': 'local:A06', 'tipo': 'nome', 'descricao': 'Texto longo o bastante.'})
    assert r.status_code == 400


def test_aviso_com_dado_pessoal_ou_curto_volta_com_erro(cliente):
    r = cliente.post('/avisar', data=dict(CSRF, alvo='local:A06', tipo='nome', descricao='Falar com fulano@ufac.br sobre isso'),
                     follow_redirects=True)
    assert 'Tire e-mails, telefones ou CPF' in r.get_data(as_text=True)
    r = cliente.post('/avisar', data=dict(CSRF, alvo='local:A06', tipo='', descricao='curto', contato='nao-e-email'), follow_redirects=True)
    html = r.get_data(as_text=True)
    assert 'Escolha o que está diferente.' in html and 'Confira o e-mail' in html


def test_campo_isca_descarta_robo(cliente, app):
    cliente.post('/avisar', data=dict(CSRF, alvo='local:A06', tipo='nome', descricao='Mensagem de robô qualquer.', site='http://spam'))
    assert 'Mensagem de robô' not in cliente.get('/equipe/avisos?status=todos').get_data(as_text=True)


def test_limite_de_avisos_por_hora(cliente):
    for _ in range(seguranca.LIMITE_AVISOS.vezes):
        cliente.post('/avisar', data=dict(CSRF, alvo='local:A06', tipo='nome', descricao='Aviso repetido para testar.'))
    r = cliente.post('/avisar', data=dict(CSRF, alvo='local:A06', tipo='nome', descricao='Mais um aviso repetido.'))
    assert r.status_code == 429 and 'Recebemos muitos avisos' in r.get_data(as_text=True)
    assert r.headers.get('Retry-After')


# ------------------------------------------------------------------ acesso à área da equipe
def test_modo_local_sem_contas_so_no_proprio_computador(app):
    c = app.test_client()
    r = c.get('/equipe/', environ_base=LOCAL)
    assert r.status_code == 200 and 'Modo local sem contas' in r.get_data(as_text=True)
    r = c.get('/equipe/', environ_base=FORA)
    assert r.status_code == 302 and '/entrar' in r.headers['Location']
    # proxy no meio sem TRUST_PROXY: não confia no IP
    assert c.get('/equipe/', environ_base=LOCAL, headers={'X-Forwarded-For': '203.0.113.5'}).status_code == 302


def test_com_uma_conta_o_login_passa_a_ser_obrigatorio(app):
    from conftest import criar_conta, entrar
    criar_conta(app)
    c = app.test_client()
    r = c.get('/equipe/salas', environ_base=LOCAL)
    assert r.status_code == 302 and '/entrar?proximo=/equipe/salas' in r.headers['Location']
    c2 = entrar(app)
    assert c2.get('/equipe/salas').status_code == 200
    # redirecionamento só para dentro do site
    c3 = app.test_client()
    c3.environ_base.update(FORA)
    with c3.session_transaction() as s:
        s['csrf'] = 'token-teste'
    r = c3.post('/entrar', data=dict(CSRF, email='pessoa@ufac.br', senha='senha-bem-comprida-1', proximo='https://outro.site/'))
    assert r.status_code == 302 and r.headers['Location'].endswith('/equipe/')


# ------------------------------------------------------------------ fluxos da equipe
def test_editar_sala_e_ligar_bloco(cliente):
    r = cliente.post('/equipe/salas/jersey-nazareno-sala-2', data=dict(CSRF, nome='Sala 2', codigo='A07-02', tipo='sala_aula', andar='0',
                                                                       capacidade='45', recursos_levantados='1', recurso_projetor='1',
                                                                       acess_sem_degrau='sim', fonte='Visita ao local',
                                                                       ultima_verificacao='2026-11-27', visibilidade='publica'),
                     follow_redirects=True)
    assert 'Cadastro salvo.' in r.get_data(as_text=True)
    publica = cliente.get('/sala/jersey-nazareno-sala-2').get_data(as_text=True)
    assert 'A07-02' in publica and '45 lugares' in publica and 'Projetor' in publica
    r = cliente.post('/equipe/blocos/jersey-nazareno/vincular', data=dict(CSRF, local_chave='A07'), follow_redirects=True)
    assert 'Bloco Jersey Nazareno: Bloco A07 - Matemática.' in r.get_data(as_text=True)
    assert 'Localização ainda não conferida' not in cliente.get('/sala/jersey-nazareno-sala-3').get_data(as_text=True)


def test_sala_com_dados_invalidos_nao_salva(cliente):
    r = cliente.post('/equipe/salas/jersey-nazareno-sala-2', data=dict(CSRF, nome='', capacidade='muitos', ultima_verificacao='2999-01-01'))
    html = r.get_data(as_text=True)
    assert 'Revise os campos marcados' in html and 'Use só números.' in html and 'não pode ser no futuro' in html


def test_criar_espaco_restrito_fica_fora_do_publico(cliente):
    r = cliente.post('/equipe/salas/nova', data=dict(CSRF, nome='Sala técnica de rede', tipo='setor', local_chave='A06',
                                                     fonte='Lista de exclusões', visibilidade='restrita'), follow_redirects=True)
    assert 'Espaço cadastrado.' in r.get_data(as_text=True)
    assert 'Sala técnica de rede' not in cliente.get('/local/A06').get_data(as_text=True)
    assert 'Sala técnica de rede' not in cliente.get('/dados/salas.csv').get_data(as_text=True)
    assert 'Sala técnica de rede' in cliente.get('/equipe/salas.csv').get_data(as_text=True)


def test_qr_codes_folha_svg_e_leitura(cliente):
    r = cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['sala:jersey-nazareno-sala-2', 'local:A07'], formato='placa'))
    assert r.status_code == 302 and 'Q0001' in r.headers['Location']
    folha = cliente.get(r.headers['Location']).get_data(as_text=True)
    assert folha.count('<svg') >= 2 and 'http://localhost/q/Q0001' in folha and 'http://localhost/q/Q0002' in folha
    assert 'só abre neste computador' in folha                 # BASE_URL ainda não configurado
    svg = cliente.get('/equipe/qrcodes/Q0001.svg')
    assert svg.mimetype == 'image/svg+xml' and b'<svg' in svg.data
    cliente.post('/equipe/qrcodes/Q0001/status', data=dict(CSRF, status='ativo'))
    r = cliente.get('/q/Q0001')                                # o endereço curto impresso leva à página da sala
    assert r.status_code == 302 and r.headers['Location'].endswith('/sala/jersey-nazareno-sala-2?qr=Q0001')
    pagina = cliente.get(r.headers['Location']).get_data(as_text=True)
    assert 'Você leu o QR code da porta' in pagina
    cliente.get('/sala/jersey-nazareno-sala-2?qr=Q0001')         # mesma sessão no mesmo dia: conta uma vez
    lista = cliente.get('/equipe/qrcodes').get_data(as_text=True)
    assert re.search(r'Q0001</a></th>.*?<td class="num">1</td>', lista, re.S)


def test_qr_muda_de_destino_sem_reimprimir(cliente):
    cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['sala:jersey-nazareno-sala-2']))
    detalhe = cliente.get('/equipe/qrcodes/Q0001').get_data(as_text=True)
    assert 'Mudar o destino' in detalhe and '/q/Q0001' in detalhe
    r = cliente.post('/equipe/qrcodes/Q0001/destino', data=dict(CSRF, alvo='local:A06'), follow_redirects=True)
    assert 'Q0001 agora abre Bloco A06' in r.get_data(as_text=True)
    assert cliente.get('/q/Q0001').headers['Location'].endswith('/local/A06?qr=Q0001')
    assert cliente.get('/q/q0001').status_code == 302                    # minúsculas também valem
    r = cliente.post('/equipe/qrcodes/Q0001/destino', data=dict(CSRF, alvo='sala:nao-existe'), follow_redirects=True)
    assert 'Escolha uma sala ou um prédio da lista.' in r.get_data(as_text=True)


def test_qr_removido_ou_sem_destino_explica(cliente, app):
    cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['sala:jersey-nazareno-sala-2', 'local:A07']))
    cliente.post('/equipe/qrcodes/Q0002/status', data=dict(CSRF, status='removido'))
    r = cliente.get('/q/Q0002')
    assert r.status_code == 404 and 'QR code sem destino' in r.get_data(as_text=True)
    assert cliente.get('/q/X1').status_code == 404
    # a sala sai da distribuição (ex.: o bloco mudou de nome no NURCA): o QR fica sem destino até a equipe apontar de novo
    with app.app_context():
        import db
        db.executar("UPDATE qr_code SET alvo_chave = 'sala-que-saiu-do-pdf' WHERE codigo = 'Q0001'")
    assert cliente.get('/q/Q0001').status_code == 404
    assert 'O destino deste QR não existe mais' in cliente.get('/equipe/qrcodes/Q0001').get_data(as_text=True)


def test_pagina_de_erro_tem_busca_e_caminho_de_volta(cliente):
    # passada de interface (06/12/2026): o 404 mostra o código, uma frase, a busca e os caminhos principais
    r = cliente.get('/pagina-que-nao-existe')
    html = r.get_data(as_text=True)
    assert r.status_code == 404 and 'class="erro-codigo"' in html and 'action="/buscar"' in html
    links = html.split('class="erro-links"', 1)[1].split('</div>', 1)[0]
    assert all(rotulo in links for rotulo in ('Mapa', 'Lugares', 'Como chegar'))


def test_configurar_endereco_dos_qr(cliente):
    r = cliente.post('/equipe/config', data=dict(CSRF, base_url='javascript:alert(1)'))
    assert 'Use um endereço completo' in r.get_data(as_text=True)
    cliente.post('/equipe/config', data=dict(CSRF, base_url='https://mapa.lasi.teste/'))
    cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['local:A06']))
    folha = cliente.get('/equipe/qrcodes/folha?c=Q0001').get_data(as_text=True)
    assert 'https://mapa.lasi.teste/q/Q0001' in folha


def test_importar_pagina_do_mapa_oficial(cliente):
    from io import BytesIO
    html = ('var image = "estudante.png"; var m = new google.maps.Marker({ position: {lat: -9.957211, lng: -67.864242}, '
            'map: map, title: "BLOCO A07 - Jersey Nazareno de Brito Nunes", content:"Sala de Aula SI", icon: image });')
    r = cliente.post('/equipe/dados/mapa-oficial', data=dict(CSRF, arquivo=(BytesIO(html.encode()), 'mapa.html')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert '1 pontos do mapa oficial importados.' in r.get_data(as_text=True)
    r = cliente.post('/equipe/dados/mapa-oficial', data=dict(CSRF, arquivo=(BytesIO(b'x'), 'mapa.pdf')),
                     content_type='multipart/form-data', follow_redirects=True)
    assert 'precisa ser .html' in r.get_data(as_text=True)


def test_avisos_mudam_de_status(cliente):
    cliente.post('/avisar', data=dict(CSRF, alvo='local:A06', tipo='nome', descricao='Nome diferente na placa.', contato='contato@teste.invalid'))
    html = cliente.get('/equipe/avisos').get_data(as_text=True)
    assert 'contato@teste.invalid' in html
    id_aviso = re.search(r'id="aviso-(\d+)"', html).group(1)
    cliente.post('/equipe/avisos/%s' % id_aviso, data=dict(CSRF, status='resolvido', nota_equipe='Corrigido.'))
    html = cliente.get('/equipe/avisos?status=resolvido').get_data(as_text=True)
    assert 'Corrigido.' in html and 'contato@teste.invalid' not in html
