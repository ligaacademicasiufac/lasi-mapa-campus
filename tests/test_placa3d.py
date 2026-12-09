"""Pacote C (Acervo): Braille do português, malha e STL da placa 3D do QR code e as telas da placa."""
import collections
import math
import struct

import pytest

import braille
import placa3d

CSRF = {'csrf_token': 'token-teste'}
URL = 'https://mapa.ufac.br/q/Q0001'


# ------------------------------------------------------------------ Braille (Grafia Braille para a Língua Portuguesa)
@pytest.mark.parametrize('letra, pontos', [
    ('á', (1, 2, 3, 5, 6)), ('à', (1, 2, 4, 6)), ('â', (1, 6)), ('ã', (3, 4, 5)), ('é', (1, 2, 3, 4, 5, 6)), ('ê', (1, 2, 6)),
    ('í', (3, 4)), ('ó', (3, 4, 6)), ('ô', (1, 4, 5, 6)), ('õ', (2, 4, 6)), ('ú', (2, 3, 4, 5, 6)), ('ü', (1, 2, 5, 6)),
    ('ç', (1, 2, 3, 4, 6)), ('a', (1,)), ('j', (2, 4, 5)), ('w', (2, 4, 5, 6)), ('z', (1, 3, 5, 6)),
])
def test_braille_letras_acentuadas_do_portugues(letra, pontos):
    celas, sem = braille.celas(letra)
    assert sem == [] and celas == [pontos]


def test_braille_maiusculas_numeros_e_separadores():
    assert braille.celas('Sala 2')[0] == [(4, 6), (2, 3, 4), (1,), (1, 2, 3), (1,), (), (3, 4, 5, 6), (1, 2)]
    # palavra toda em maiúsculas: 46 46 uma vez só
    assert braille.celas('BLOCO')[0][:3] == [(4, 6), (4, 6), (1, 2)]
    # código de bloco: maiúscula, sinal de número e algarismos (0 = j, 7 = g)
    assert braille.celas('A07')[0] == [(4, 6), (1,), (3, 4, 5, 6), (2, 4, 5), (1, 2, 4, 5)]
    # letra minúscula de a a j logo depois de número leva o ponto 5
    assert braille.celas('3b')[0] == [(3, 4, 5, 6), (1, 4), (5,), (1, 2)]
    # hífen termina o número; o número seguinte leva o sinal de novo
    assert braille.celas('A07-02')[0][-4:] == [(3, 6), (3, 4, 5, 6), (2, 4, 5), (1, 2)]
    assert braille.celas('Coordenação')[0][-3:] == [(1, 2, 3, 4, 6), (3, 4, 5), (1, 3, 5)]
    assert braille.unicode_braille([(1,), (1, 2), ()]) == '\u2801\u2803\u2800'
    assert braille.descrever([(4, 6), (1,), ()]) == '46 1 /'


def test_braille_avisa_o_que_nao_tem_na_tabela():
    _, sem = braille.celas('Sala 1/2 (térreo)')
    assert set(sem) == {'/', '(', ')'}


def test_braille_dimensoes_da_nbr_9050():
    n = braille.NBR9050
    assert (n['entre_pontos_mm'], n['entre_celas_mm'], n['entre_linhas_mm']) == (2.7, 6.6, 10.8)
    assert braille.dentro_da_norma(braille.PADRAO['diametro_mm'], braille.PADRAO['altura_mm'])
    assert not braille.dentro_da_norma(2.5, 0.7) and not braille.dentro_da_norma(1.5, 1.0) and not braille.dentro_da_norma(1.2, 0.8)
    pts = braille.posicoes_pontos((1, 3, 4, 6), 10.0, 20.0)
    assert pts == [(10.0, 20.0), (10.0, 20.0 - 5.4), (12.7, 20.0), (12.7, 20.0 - 5.4)]


def test_braille_quebra_nas_palavras():
    celas, _ = braille.celas('Laboratório de Informática')
    linhas = braille.quebrar_linhas(celas, 15)
    assert len(linhas) == 2 and all(len(l) <= 15 for l in linhas)      # "Laboratório de" (15 celas) / "Informática"
    assert len(braille.quebrar_linhas(celas, 14)) == 3
    assert () not in (linhas[0][0], linhas[0][-1])


# ------------------------------------------------------------------ malha
def _arestas(tris):
    c = collections.Counter()
    for a, b, d in tris:
        for u, v in ((a, b), (b, d), (d, a)):
            c[(u, v)] += 1
    return c


def _fechada(tris):
    """Cada aresta aparece uma vez em cada sentido (casca fechada e com orientação coerente)."""
    c = _arestas(tris)
    return all(n == 1 and c.get((v, u), 0) == 1 for (u, v), n in c.items())


def _volume(tris):
    return sum((a[0] * (b[1] * d[2] - b[2] * d[1]) - a[1] * (b[0] * d[2] - b[2] * d[0]) + a[2] * (b[0] * d[1] - b[1] * d[0])) / 6
               for a, b, d in tris)


def _area(a, b, d):
    u = [b[i] - a[i] for i in range(3)]
    v = [d[i] - a[i] for i in range(3)]
    cx = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return math.sqrt(sum(x * x for x in cx)) / 2


@pytest.mark.parametrize('furos', [True, False])
def test_base_e_uma_casca_fechada_com_o_volume_certo(furos):
    m = placa3d.Malha()
    area = placa3d.base_placa(m, 93.25, 131.9, 3.0, furos)
    assert _fechada(m.triangulos)
    assert _volume(m.triangulos) == pytest.approx(area * 3.0, rel=1e-9)
    furo = math.pi * (placa3d.FURO_DIAMETRO / 2) ** 2
    canto = (4 - math.pi) * placa3d.RAIO_CANTO ** 2
    esperado = 93.25 * 131.9 - canto - (2 * furo if furos else 0)
    assert area == pytest.approx(esperado, rel=0.01)        # cantos e furos são polígonos: diferença pequena


def test_ponto_braille_e_calota_fechada():
    m = placa3d.Malha()
    m.calota(5.0, 5.0, 3.0, 1.5, 0.7)
    assert _fechada(m.triangulos)
    r, h = 0.75, 0.7
    calota = math.pi * h * (3 * r * r + h * h) / 6
    saia = math.pi * r * r * placa3d.ENTERRADO
    assert _volume(m.triangulos) == pytest.approx(calota + saia, rel=0.1)       # 12 lados e 3 anéis: aproximação da esfera
    assert max(p[2] for t in m.triangulos for p in t) == pytest.approx(3.7)


def test_modulos_vizinhos_viram_caixas_que_cobrem_o_qr_exato():
    matriz, codigo = placa3d.matriz_qr(URL)
    rets = placa3d.retangulos(matriz)
    cobertos = collections.Counter()
    for i, j, m, k in rets:
        for a in range(i, m + 1):
            for b in range(j, k + 1):
                cobertos[(a, b)] += 1
    escuros = {(a, b) for a, linha in enumerate(matriz) for b, v in enumerate(linha) if v}
    assert set(cobertos) == escuros and max(cobertos.values()) == 1
    assert len(rets) < len(escuros) / 2
    assert codigo.error in ('M', 'Q', 'H')                # nível M, reforçado quando cabe no mesmo tamanho


def test_stl_binario_valido():
    p = placa3d.projetar(URL, 'Sala 2', 2.0, 15, True)
    dados = p['malha'].stl('Q0001 Sala 2')
    assert len(dados[:80]) == 80 and not dados.startswith(b'solid')
    n = struct.unpack('<I', dados[80:84])[0]
    assert n == p['triangulos'] and len(dados) == 84 + 50 * n == p['bytes_stl']
    assert 2000 < n < 30000
    minimos, maximos = [1e9] * 3, [-1e9] * 3
    for k in range(n):
        reg = struct.unpack('<12fH', dados[84 + 50 * k:84 + 50 * (k + 1)])
        normal, vertices = reg[0:3], [reg[3:6], reg[6:9], reg[9:12]]
        assert _area(*vertices) > 1e-6, 'triângulo degenerado'
        assert math.sqrt(sum(x * x for x in normal)) == pytest.approx(1.0, abs=1e-4)
        for v in vertices:
            for i in range(3):
                minimos[i] = min(minimos[i], v[i])
                maximos[i] = max(maximos[i], v[i])
    assert minimos == pytest.approx([0, 0, 0], abs=1e-4)
    assert maximos == pytest.approx([p['largura'], p['altura'], placa3d.ESPESSURA_BASE + placa3d.RELEVO], abs=1e-3)


def test_qr_com_modulo_minimo_e_zona_de_silencio():
    p = placa3d.projetar(URL, 'A07', 2.0, 15, False)
    lado = p['qr_lado'] * 2.0
    x0 = min(r[0] for r in p['pecas_qr'])
    x1 = max(r[2] for r in p['pecas_qr'])
    y1 = max(r[3] for r in p['pecas_qr'])
    assert x1 - x0 == pytest.approx(lado)
    assert p['qr_bloco'] == pytest.approx(lado + 2 * 4 * 2.0)
    assert x0 >= 4 * 2.0 - 1e-9 and p['largura'] - x1 >= 4 * 2.0 - 1e-9        # zona de silêncio dos lados
    assert p['altura'] - y1 >= 4 * 2.0 - 1e-9                                   # e em cima
    texto_topo = max(y for canto in p['tracos'] for _, y in canto)
    assert y1 - (p['qr_lado'] * 2.0) - texto_topo >= 4 * 2.0 - 1e-9             # e embaixo, antes das letras
    for modulo in placa3d.OPCOES_MODULO:
        assert modulo >= 2.0


def test_letras_e_braille_seguem_a_nbr_9050():
    p = placa3d.projetar(URL, 'Sala 2', 2.0, 15, True)
    assert 0.8 <= placa3d.RELEVO <= 1.2 and min(placa3d.OPCOES_LETRA) >= 15
    let = placa3d.Letreiro(15)
    assert let.espaco >= 15 / 5
    menor_y_letra = min(y for canto in p['tracos'] for _, y in canto)
    maior_y_ponto = max(y for _, y in p['pontos'])
    assert maior_y_ponto + p['diametro_ponto'] / 2 < menor_y_letra          # Braille abaixo do texto em relevo
    # Braille alinhado à esquerda com as letras: a 1ª cela começa na borda das letras (a cela 46 só usa a coluna da direita)
    recuo = min(x for x, _ in p['pontos']) - p['diametro_ponto'] / 2 - min(x for c in p['tracos'] for x, _ in c)
    assert any(abs(recuo - d) < 1e-6 for d in (0.0, braille.NBR9050['entre_pontos_mm']))
    assert len(p['pontos']) == sum(len(c) for c in p['celas'])


def test_texto_que_nao_cabe_explica():
    with pytest.raises(placa3d.ErroPlaca, match='não cabe'):
        placa3d.projetar(URL, 'Anticonstitucionalissimamente', 2.0, 25, True)
    with pytest.raises(placa3d.ErroPlaca, match='Braille'):
        placa3d.projetar(URL, 'Sala 1/2', 2.0, 15, True)
    with pytest.raises(placa3d.ErroPlaca):
        placa3d.projetar(URL, 'Sala 2', 1.5, 15, True)


def test_svg_da_previa():
    p = placa3d.projetar(URL, 'Sala 2', 2.5, 20, True)
    svg = placa3d.svg(p, 'Placa <teste>').decode('utf-8')
    assert svg.startswith('<?xml') and '<svg' in svg and 'Placa &lt;teste&gt;' in svg
    assert svg.count('<circle') == len(p['pontos']) + 2                    # pontos Braille e os dois furos


# ------------------------------------------------------------------ telas
def test_telas_da_placa(cliente, app):
    cliente.post('/equipe/qrcodes/gerar', data=dict(CSRF, alvo=['sala:jersey-nazareno-sala-2']))
    html = cliente.get('/equipe/placas/Q0001').get_data(as_text=True)
    assert 'Baixar placa.stl' in html and 'Grafia Braille' in html and '\u2828\u280e\u2801\u2807\u2801' in html     # "Sala" em Braille
    assert '1,5 mm de diâmetro' in html and '2,7 mm entre pontos' in html and 'furos de 4,5 mm' in html   # vírgula decimal
    assert 'Placa 3D' in cliente.get('/equipe/qrcodes/Q0001').get_data(as_text=True)
    r = cliente.get('/equipe/placas/Q0001/placa.stl?texto=A07-02&modulo=2.5&letra=20&furos=0')
    assert r.status_code == 200 and r.mimetype == 'model/stl' and 'placa-Q0001.stl' in r.headers['Content-Disposition']
    assert struct.unpack('<I', r.data[80:84])[0] * 50 + 84 == len(r.data)
    assert r.headers['Cache-Control'] == 'no-store'
    svg = cliente.get('/equipe/placas/Q0001/placa.svg')
    assert svg.mimetype == 'image/svg+xml' and b'<svg' in svg.data
    assert cliente.get('/equipe/placas/Q0001/placa.stl?texto=Sala%201/2').status_code == 400
    assert cliente.get('/equipe/placas/Q9999').status_code == 404
    with app.app_context():
        import db
        assert db.um("SELECT COUNT(*) AS n FROM auditoria WHERE acao = 'placa 3D baixada'")['n'] == 1


def test_placa_so_para_a_equipe(fabrica):
    from conftest import criar_conta, entrar
    app = fabrica(AMBIENTE='producao', BASE_URL='https://mapa.exemplo.org')
    criar_conta(app, email='leitura@ufac.br', papel='leitura')
    c = app.test_client()
    assert c.get('/equipe/placas/Q0001/placa.stl', environ_base={'REMOTE_ADDR': '127.0.0.1'}).status_code == 302
    c2 = entrar(app, email='leitura@ufac.br')
    assert c2.get('/equipe/placas/Q0001').status_code == 404              # pode ver, mas o QR não existe
