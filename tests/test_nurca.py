"""Leitor do PDF do NURCA, com trechos reais do texto extraído da distribuição 2026.2."""
from coleta import nurca

PAGINA_1 = """1
Campus Universitário, BR 364, Km 04, Estacionamento J – Bloco do Nurca e Arquivo Geral – Térreo.
Rio Branco–AC, CEP: 69.920-900 – Telefone: (68) 99204-6857
E-mail: nurca@ufac.br
UNIVERSIDADE FEDERAL DO ACRE
NÚCLEO DE REGISTRO E CONTROLE ACADÊMICO
COORDENADORIA DE PROGRAMAÇÃO ACADÊMICA
DISTRIBUIÇÃO DOS CURSOS DE GRADUAÇÃO POR BLOCO E SALA – 2º SEMESTRE LETIVO – 2026 – CAMPUS RIO BRANCO
Bloco Jersey Nazareno
Turno Sala 2 Sala 3 Sala 4 Sala 5 Curso (Código) Período Curso (Código) Período Curso (Código) Período Curso (Código) Período
Matutino (7:30 às 12:50) Sist. de Informação (30) 8º Sist. de Informação (30) 6º Sist. de Informação (30) 4º Sist. de Informação (30) 2º
Vespertino (13:30 às 18:50) Matemática (04) 8º Matemática (04) 6º Matemática (04) 4º Matemática (04) 2º
Noturno (19:00 às 22:30) Filosofia (177) 7º Filosofia (177) 5º Filosofia (177) 3º Filosofia (177) 1º
Sábado (8:00 às 11:30) Filosofia (177) 7º Filosofia (177) 5º Filosofia (177) 3º Filosofia (177) 1º
Sábado (14:00 às 17:30) - - - - - - - -
Observações:
Bloco Multidisciplinar (Térreo)
Turno Sala 2 Sala 3 Sala 4 Sala 5 Curso (Código) Período Curso (Código) Período Curso (Código) Período Curso (Código) Período
Matutino (7:30 às 12:50) Letras Libras (188) 2º Letras Libras (188) 4º Letras Libras (188) 6º Letras Libras (188) 8º
Noturno (19:00 às 22:30) - - Ciências Sociais - Ciências Sociais - Ciências Sociais -
Bloco Multidisciplinar (1º Piso)
Turno Sala 2 Sala 3 Sala 4 Sala 5 Curso (Código) Período Curso (Código) Período Curso (Código) Período Curso (Código) Período
Matutino (7:30 às 12:50) Nutrição (179) 1º Nutrição (179) 3º Nutrição (179) 5º Nutrição (179) 7º
"""
PAGINA_2 = """2
Bloco do Centro de Ciências Jurídicas e Sociais Aplicadas (CCJSA) - Térreo
 Observações:
1. Ensalamento de Direito e Engenharia
Elétrica feito pelas Coordenações de Curso.
Turno Sala 1 Sala 2 Curso (Código) Período Curso (Código) Período
Matutino (7:30 às 12:50) Engenharia Elétrica (181) - Engenharia Elétrica (181) -
Noturno (19:00 às 22:30) Direito (01) - Direito (01) -
Bloco do CCJSA - 1º piso
Turno Sala 3 Sala 4 Sala 5 Curso (Código) Período Curso (Código) Período Curso (Código) Período
Matutino (7:30 às 12:50) Engenharia Elétrica (181) - Engenharia Elétrica (181) - Engenharia Elétrica (181) -
Bloco Anexo II ao Djalma Batista Observações:
Turno Sala 2 Sala 3 Curso (Código) Período Curso (Código) Período
Matutino (7:30 às 12:50) Engenharia Florestal (33) 1º Engenharia Florestal (33) 2º
Sábado (8:00 às 11:30)   - -
O ensalamento de cursos com laboratórios é realizado por suas respectivas Coordenações. Distribuição de turmas extras são feitas conjuntamente com Nurca, mediante
processo SEI.
 Rio Branco, Acre, 30 de outubro de 2026.
Linha com o nome de quem assina
Diretor do Nurca
"""


def test_le_cabecalho_e_data():
    r = nurca.ler_texto([PAGINA_1, PAGINA_2])
    assert r['semestre'] == '2026.2'
    assert r['data_documento'] == '2026-10-30'
    assert r['avisos_leitura'] == []


def test_blocos_salas_e_uso_por_turno():
    r = nurca.ler_texto([PAGINA_1, PAGINA_2])
    blocos = {b['chave']: b for b in r['blocos']}
    assert set(blocos) == {'jersey-nazareno', 'multidisciplinar', 'ccjsa', 'anexo-ii-ao-djalma-batista'}
    salas = {s['chave']: s for s in r['salas']}
    s2 = salas['jersey-nazareno-sala-2']
    assert s2['andar'] is None
    assert [(u['turno'], u['curso'], u['codigo_curso'], u['periodo']) for u in s2['uso']] == [
        ('Matutino', 'Sist. de Informação', '30', '8º'), ('Vespertino', 'Matemática', '04', '8º'),
        ('Noturno', 'Filosofia', '177', '7º'), ('Sábado', 'Filosofia', '177', '7º')]
    assert s2['uso'][0]['horario'] == '7:30 às 12:50'


def test_andares_e_nomes_diferentes_do_mesmo_bloco():
    r = nurca.ler_texto([PAGINA_1, PAGINA_2])
    salas = {s['chave']: s for s in r['salas']}
    assert salas['multidisciplinar-terreo-sala-2']['andar'] == 0
    assert salas['multidisciplinar-piso-1-sala-2']['andar'] == 1
    # o CCJSA aparece com o nome longo no térreo e "Bloco do CCJSA" no 1º piso: é o mesmo bloco
    assert salas['ccjsa-terreo-sala-1']['andar'] == 0
    assert salas['ccjsa-piso-1-sala-5']['uso'][0]['curso'] == 'Engenharia Elétrica'
    ccjsa = next(b for b in r['blocos'] if b['chave'] == 'ccjsa')
    assert ccjsa['nomes'] == ['Bloco do Centro de Ciências Jurídicas e Sociais Aplicadas (CCJSA)', 'Bloco do CCJSA']
    assert ccjsa['observacoes'] == ['1. Ensalamento de Direito e Engenharia Elétrica feito pelas Coordenações de Curso.']


def test_celulas_vazias_e_cursos_sem_periodo():
    r = nurca.ler_texto([PAGINA_1, PAGINA_2])
    salas = {s['chave']: s for s in r['salas']}
    noturno = [u for u in salas['multidisciplinar-terreo-sala-2']['uso'] if u['turno'] == 'Noturno']
    assert noturno == []                       # "- -" é sala vazia
    assert salas['multidisciplinar-terreo-sala-3']['uso'][-1]['curso'] == 'Ciências Sociais'
    assert salas['ccjsa-terreo-sala-2']['uso'][0]['periodo'] == ''


def test_celulas_desalinhadas_viram_aviso_e_linha_vazia_curta_e_aceita():
    r = nurca.ler_texto([PAGINA_2])
    # "Sábado   - -" com 2 salas: o PDF perdeu uma célula vazia, mas a linha inteira está vazia
    assert r['avisos_leitura'] == []
    estranho = nurca.ler_texto(["Bloco 99\nTurno Sala 1 Sala 2\nMatutino (7:30 às 12:50) Química (83) 2º"])
    assert estranho['avisos_leitura'] and 'Bloco 99' in estranho['avisos_leitura'][0]


def test_notas_gerais_e_assinatura_descartada():
    r = nurca.ler_texto([PAGINA_1, PAGINA_2])
    assert r['notas_gerais'][0].startswith('O ensalamento de cursos com laboratórios')
    texto_todo = str(r)
    assert 'quem assina' not in texto_todo and 'Diretor do Nurca' not in texto_todo


def test_funcoes_auxiliares():
    assert nurca.ler_celulas('- - Física 2º Química (83) -') == [('-', '-'), ('Física', '2º'), ('Química (83)', '-')]
    assert nurca.separar_andar('Bloco 76 (1º Piso)') == ('Bloco 76', 1)
    assert nurca.separar_andar('Bloco do CCJSA - 1º piso') == ('Bloco do CCJSA', 1)
    assert nurca.chave_bloco('Bloco 01') == 'bloco-01'
    assert nurca.chave_bloco('Bloco de Artes') == 'artes'
    assert nurca.ler_curso('Uso compartilhado¹') == ('Uso compartilhado', '')
