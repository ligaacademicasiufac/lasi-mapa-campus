import busca


def itens():
    return [
        busca.Item('local', 'A06', 'Bloco A06 - Sistemas da Informação', '', '/local/A06', codigo='A06', textos=['Bloco Clóvis Barros França']),
        busca.Item('local', 'B05', 'Bloco B05 - Restaurante Universitário', '', '/local/B05', codigo='B05', textos=['restaurante refeicao ru']),
        busca.Item('local', 'A01', 'Bloco A01 - Biblioteca Central', '', '/local/A01', codigo='A01'),
        busca.Item('sala', 'jersey-nazareno-sala-2', 'Sala 2 · Bloco Jersey Nazareno', '', '/sala/x', textos=['sala 2', 'Sist. de Informação']),
        busca.Item('sala', 'bloco-22-sala-2', 'Sala 2 · Bloco 22', '', '/sala/y', textos=['sala 2']),
        busca.Item('sala', 'bloco-22-sala-22', 'Sala 22 · Bloco 22', '', '/sala/z', textos=['sala 22']),
    ]


def chaves(consulta, **kw):
    return [i.chave for i in busca.buscar(itens(), consulta, **kw)]


def test_codigo_do_bloco_com_ou_sem_zero_e_espaco():
    for q in ('A06', 'a06', 'a6', 'A 06', 'bloco a-6'):
        assert chaves(q)[0] == 'A06', q


def test_sem_acento_e_por_prefixo():
    assert chaves('clovis')[0] == 'A06'
    assert chaves('bibli')[0] == 'A01'
    assert chaves('informacao')[:2] == ['A06', 'jersey-nazareno-sala-2']


def test_numero_so_casa_inteiro():
    assert chaves('sala 2', tipo='sala') == ['bloco-22-sala-2', 'jersey-nazareno-sala-2']
    assert 'bloco-22-sala-22' not in chaves('sala 2')


def test_sigla_curta_nao_casa_por_prefixo():
    assert chaves('ru') == ['B05']             # não acha "rua", "Rubens"...


def test_quem_digita_sala_ou_numero_ve_a_sala_antes_do_predio():
    # passada de interface (06/12/2026): "jersey sala 2" procura a sala, mesmo quando o texto do prédio também casa
    # (aqui o prédio cita "sala 2" no local da coordenação e, sem o bônus, viria antes por ser prédio)
    lista = itens() + [busca.Item('local', 'A07', 'Bloco A07 - Matemática', '', '/local/A07', codigo='A07',
                                  textos=['Jersey Nazareno', 'coordenação na sala 2'])]
    assert [i.chave for i in busca.buscar(lista, 'jersey sala 2')][:2] == ['jersey-nazareno-sala-2', 'A07']
    assert [i.chave for i in busca.buscar(lista, 'jersey')][0] == 'A07'      # sem "sala" nem número, o prédio primeiro


def test_todas_as_palavras_precisam_casar():
    assert chaves('jersey sala 2') == ['jersey-nazareno-sala-2']
    assert chaves('jersey biblioteca') == []
    assert chaves('') == [] and chaves('de da do') == []
