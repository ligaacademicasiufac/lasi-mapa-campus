"""Modelo de custos do projeto 3.7 (Mapa do Campus): premissas, itens, pessoas, economia e laboratório.

Cada número vem de uma referência (id em ../fontes_projeto.json ou em referencias_comuns_usadas.json), de uma medição
do MVP (PRODUCAO.md, medir_codigo.py) ou de uma premissa marcada "premissa". Os valores são objetos X: guardam o
número (para resumo.json e CUSTOS.md) e a fórmula do Excel (para planilha_custos.xlsx), assim as duas saídas usam a
mesma conta.
"""
from __future__ import annotations

import math


class X:
    """Número com a fórmula equivalente do Excel."""

    def __init__(self, v, f=None):
        self.v = float(v)
        self.f = f if f is not None else _num(v)

    @staticmethod
    def de(o):
        return o if isinstance(o, X) else X(o)

    def _op(self, o, sinal, fn, inv=False):
        o = X.de(o)
        a, b = (o, self) if inv else (self, o)
        return X(fn(a.v, b.v), f"({a.f}{sinal}{b.f})")

    def __add__(self, o):
        return self._op(o, "+", lambda a, b: a + b)

    def __radd__(self, o):
        return self._op(o, "+", lambda a, b: a + b, inv=True)

    def __sub__(self, o):
        return self._op(o, "-", lambda a, b: a - b)

    def __rsub__(self, o):
        return self._op(o, "-", lambda a, b: a - b, inv=True)

    def __mul__(self, o):
        return self._op(o, "*", lambda a, b: a * b)

    def __rmul__(self, o):
        return self._op(o, "*", lambda a, b: a * b, inv=True)

    def __truediv__(self, o):
        return self._op(o, "/", lambda a, b: a / b)

    def __rtruediv__(self, o):
        return self._op(o, "/", lambda a, b: a / b, inv=True)


def _num(v):
    if isinstance(v, X):
        return v.f
    s = repr(float(v))
    return s[:-2] if s.endswith(".0") else s


def teto(x: X) -> X:
    return X(math.ceil(round(x.v, 9)), f"ROUNDUP({x.f},0)")


def arred(x: X) -> X:
    """Arredonda a centavos (valor unitário mostrado = valor usado na conta)."""
    return X(round(x.v + 1e-9, 2), f"ROUND({x.f},2)")


# ---------------------------------------------------------------- premissas
# chave: (descrição, valor, unidade, fonte, tipo, nota). tipo: citado, medido, premissa, planejamento, cálculo.
PREMISSAS = [
    ("ptax_usd", "Dólar: PTAX venda, média de novembro/2026", 5.6645, "R$ por US$", "ptax_usd_media_202611", "citado", "Câmbio de orçamento anual (convenção comum dos 7 projetos)."),
    ("ptax_eur", "Euro: PTAX venda, média de novembro/2026", 6.2574, "R$ por €", "ptax_eur_media_202611", "citado", "Não há item em euro neste projeto; fica para atualização."),
    ("iof_cartao", "IOF de compra no exterior com cartão da liga ou de pessoa", 0.035, "fração", "iof_cartao_internacional", "citado", "Decreto nº 6.306/2007, art. 15-B, VII."),
    ("iof_ufac", "IOF quando a UFAC paga com cartão institucional", 0.0, "fração", "iof_cartao_orgao_publico", "citado", "Decreto nº 6.306/2007, art. 15-B, VIII."),
    ("bolsa_valor", "Bolsa PIBIT/PIBIC UFAC", 700.0, "R$ por mês", "ufac_pibiti_2026", "citado", "Mesmo valor no PIBIC (ufac_pibic_2026). Bolsa não é salário: sem encargos (norma_lei10973_art9)."),
    ("bolsa_meses", "Duração da bolsa no edital", 12.0, "meses", "p37_pibit_2026_carga", "citado", "Vigência de setembro a agosto (edital 2026/2027)."),
    ("bolsa_horas", "Dedicação da bolsa no edital", 12.0, "horas por semana", "p37_pibit_2026_carga", "citado", "Item 2.2.3 dos editais PROPEG nº 12 e 14/2026."),
    ("semanas_ano", "Semanas por ano", 52.0, "semanas", "premissa", "premissa", "Convenção: as horas semanais do doc 04 e do PRODUCAO.md valem o ano todo, como na base comum (40 h x 52 / 12)."),
    ("hora_tae", "Custo-hora de servidor TAE nível E, padrão 1, sem IQ", 49.67, "R$ por hora", "tae_e_inicial_2026", "citado", "Método da base comum: (remuneração x (13 + 1/3) x 1,28 + 12 x 1.192,00) / 12 / 173,33."),
    ("hora_docente", "Custo-hora de docente Classe A (Assistente A1), DE, com doutorado", 119.73, "R$ por hora", "doc_rt_de_a1_doutorado_2026", "citado", "Mesmo método; vencimento em doc_a1_assistente_de_vb_2026."),
    ("fator_clt", "Fator de custo CLT sobre o salário", 1.62, "multiplicador", "clt_encargos_in5_submodulo22", "citado", "IN SEGES/MP nº 5/2017, Anexo VII-D (cálculo da base comum)."),
    ("hst_min", "Hora de serviço técnico contratado (piso)", 150.0, "R$ por hora", "contrato_hst_agil_mgi_2026", "citado", "Contrato de desenvolvimento ágil do MGI, 2026."),
    ("hst_max", "Hora de serviço técnico contratado (teto)", 180.0, "R$ por hora", "contrato_hst_manutencao_ufmg_2026", "citado", "Contrato de manutenção de sistemas da UFMG, 2026."),
    ("tarifa_b3", "Energia: Energisa Acre B3, TUSD + TE, sem tributos", 0.82971, "R$ por kWh", "energisa_b3_tusd_2026", "citado", "R$ 715,85 + R$ 113,86 por MWh (energisa_b3_te_2026); vale até 12/12/2026."),
    ("tarifa_a4_fp", "Energia: Energisa Acre A4 verde fora de ponta, TUSD + TE, sem tributos", 0.26933, "R$ por kWh", "energisa_a4_verde_fponta_tusd_2026", "citado", "R$ 143,14 + R$ 126,19 por MWh (energisa_a4_verde_fponta_te_2026). Grupo do campus não confirmado."),
    ("horas_mes", "Horas por mês de referência", 730.0, "horas", "magalu_bv1_1_10_se1", "citado", "Convenção dos provedores de nuvem (a Magalu Cloud declara 730 h)."),
    ("vm_compartilhada", "Magalu Cloud BV2-4-10 (2 vCPU, 4 GB, 10 GB) para os 7 MVPs", 82.99, "R$ por mês", "magalu_bv2_4_10_se1", "citado", "Opção compartilhada comum aos 7 documentos."),
    ("mvps_compartilhando", "MVPs na máquina compartilhada", 7.0, "MVPs", "premissa", "premissa", "Convenção comum: os 7 MVPs somam cerca de 2 GB de memória no pico."),
    ("vm_propria", "Magalu Cloud BV1-2-10 (1 vCPU, 2 GB, 10 GB)", 44.99, "R$ por mês", "magalu_bv1_2_10_se1", "citado", "Coluna Recomendado do PRODUCAO.md, seção 3: 1 vCPU, 2 GB, 10 GB."),
    ("backup_gib", "Tamanho dos backups (14 cópias diárias)", 0.25, "GiB", "PRODUCAO.md §9", "medido", "\"Com 14 backups diários, menos de 250 MB de disco\"."),
    ("backup_preco", "Armazenamento de objetos Magalu Cloud", 0.10, "R$ por GiB-mês", "magalu_object_storage_se1", "citado", "Cópia fora da máquina, pedida no PRODUCAO.md, seção 6."),
    ("dominio_ano", "Domínio .br", 40.0, "R$ por ano", "registrobr_dominio_ano", "citado", "Só enquanto o NTI não cede o subdomínio ufac.br (R$ 0)."),
    ("esp32_w", "Potência do contador ESP32 no pior caso (Wi-Fi transmitindo o tempo todo)", 0.792, "W", "p37_esp32_corrente", "cálculo", "3,3 V x 0,240 A. Os sensores PIR e ToF somam pouco e ficam cobertos por essa folga."),
    ("pontos_piloto", "Pontos de medição do piloto (ESP32 + PIR + fonte)", 6.0, "pontos", "doc 05", "planejamento", "Kit do piloto do orçamento de outubro (doc 05, Expansão)."),
    ("tof_qtd", "Sensores ToF para contar entradas e saídas", 4.0, "sensores", "doc 05", "planejamento", "Doc 05 e doc 10, seção 7, opção C."),
    ("meses_piloto_2027", "Meses do piloto ligado em 2027", 3.0, "meses", "doc 02", "planejamento", "Instalação em out/2027 (doc 02, seção 3): outubro a dezembro."),
    ("qr_ccet", "QR codes do CCET (MVP)", 30.0, "placas", "doc 01 O3", "planejamento", "Meta de 30 QR codes até 30/04/2027 (doc 02, meta 3)."),
    ("salas_nurca", "Salas na distribuição do NURCA 2026.2", 95.0, "salas", "README do MVP (dados de 28/11/2026)", "medido", "19 blocos e 95 salas no PDF do NURCA."),
    ("salas_ccet_nurca", "Salas do NURCA usadas por cursos do CCET", 14.0, "salas", "README do MVP (dados de 28/11/2026)", "medido", "Já entram nos 30 QR codes do CCET."),
    ("qr_escala", "Portas a mais na Fase 3 (laboratórios, setores e Campus Floresta)", 300.0, "placas", "doc 05", "premissa", "Estimativa da equipe no doc 05 (300 adesivos para as demais salas), mantida até a PREFCAM mandar a lista oficial."),
    ("reposicao_qr", "Reposição de placas por ano (vandalismo e desgaste, risco R7)", 0.10, "fração das instaladas", "premissa", "premissa", "Premissa da equipe LASI: o doc 09 pede reposição semestral, mas não diz quantas; 10% ao ano até o inventário do app (/equipe/qrcodes) dar o número real."),
    ("reserva", "Reserva para frete e variação de preço", 0.10, "fração das compras", "doc 05", "premissa", "O doc 05 usava cerca de 10% dos itens pagos; premissa da equipe LASI."),
    ("mapathons_mvp", "Mapathons da Fase 1", 2.0, "eventos", "doc 02 e doc 04", "planejamento", "Fevereiro e maio de 2027."),
    ("mapathon_pessoas", "Participantes por mapathon da Fase 1", 25.0, "pessoas", "doc 05", "planejamento", "\"2 mapathons com até 25 participantes\"."),
    ("osmgeoweek_pessoas", "Participantes do mapathon aberto (OSMGeoWeek)", 40.0, "pessoas", "doc 05", "planejamento", "Novembro, todo ano (doc 02)."),
    ("floresta_pessoas", "Participantes do mapathon do Campus Floresta (2028)", 25.0, "pessoas", "premissa", "premissa", "Premissa da equipe LASI: mesmo tamanho dos mapathons da Fase 1."),
    ("cartazes", "Cartazes A3 de um lançamento", 30.0, "cartazes", "doc 05", "planejamento", "Lançamento público (doc 05, Expansão)."),
    ("pla_kg", "Filamento PLA para os cases dos sensores", 0.5, "kg", "doc 05", "planejamento", "\"Cerca de 0,5 kg de filamento PLA no Makerspace\"."),
    ("trenas", "Trenas laser do kit de campo (Rio Branco)", 2.0, "trenas", "premissa", "premissa", "Premissa da equipe LASI: uma por dupla de levantamento (PRODUCAO.md, seção 10: 25 a 35 h de campo)."),
    ("calouros", "Vagas ofertadas na graduação por ano", 2650.0, "pessoas", "p37_ufac_vagas_2022", "citado", "Ufac em Números 2022 (UFAC inteira)."),
    ("uso_mapa", "Estudantes que usam o mapa na primeira semana", 0.54, "fração", "p37_concept3d_primeira_semana", "citado", "Dado de fornecedor (Concept3D), usado como base da premissa."),
    ("minutos_poupados", "Minutos poupados por calouro que usa o mapa", 10.0, "minutos", "premissa", "premissa", "Premissa da equipe LASI: uma procura de sala a menos na primeira semana. Não há medição na UFAC; o K5 e os avisos ajudam a conferir."),
    ("horas_compilar", "Horas de servidor para montar à mão a ocupação das salas", 8.0, "horas por semestre", "premissa", "premissa", "Premissa da equipe LASI: um dia de trabalho por semestre para passar o PDF do NURCA (95 salas, 3 turnos) para planilha e calcular a taxa de reserva, que o painel faz sozinho."),
    ("mappedin_usd", "Mappedin Advanced (vários prédios, interno e externo)", 85.0, "US$ por mapa por mês", "p37_mappedin_advanced", "citado", "Preço de lista mínimo, cobrança anual; campus grande tem preço sob consulta."),
    ("preco_folheto", "Folheto 15 x 21 cm (mapa impresso de bolso)", 0.34, "R$ por unidade", "p37_folheto_15x21", "citado", "Mediana de 10 compras de universidades e institutos federais."),
    ("auxilio_evento", "Auxílio para apresentar trabalho em evento (discente do Campus Rio Branco)", 2500.0, "R$ por estudante", "ufac_auxilio_evento_discente_2026", "citado", "Edital Daex/Proex nº 11/2026; discente do Campus Floresta: até R$ 3.000,00."),
    ("cd_horas", "Coordenação docente", 2.0, "horas por semana", "doc 04", "planejamento", "Doc 04, seção 2."),
    ("prefcam_horas", "PREFCAM na revisão de dados", 1.0, "hora por semestre", "doc 04", "planejamento", "Doc 04, seção 4 (revisão de dados semestral de 1 h)."),
    ("t_avisos", "Responder avisos de erro (K7)", 2.0, "horas por semana", "PRODUCAO.md §10", "medido", "Faixa de 1 a 2 h; uso o teto."),
    ("t_levantamento", "Levantamento em campo das salas (K2)", 35.0, "horas no total", "PRODUCAO.md §10", "medido", "25 a 35 h até dez/2027; uso o teto."),
    ("t_revisao", "Revisão semestral do cadastro (K4)", 10.0, "horas por semestre", "PRODUCAO.md §10", "medido", "Faixa de 8 a 10 h."),
    ("t_mapathon", "Mapathon (evento)", 4.0, "horas por evento", "PRODUCAO.md §10", "medido", "3 a 4 h por evento."),
    ("t_mapathon_prep", "Preparação de cada mapathon", 4.0, "horas por evento", "premissa", "premissa", "Premissa da equipe LASI: o PRODUCAO.md diz \"+ preparação\" sem número; igual à duração do evento."),
    ("t_qr", "QR codes: instalar, conferir e repor (K6)", 1.0, "hora por mês", "PRODUCAO.md §10", "medido", ""),
    ("t_grade", "Importar a grade do NURCA e preparar o painel (K9)", 3.0, "horas por semestre", "PRODUCAO.md §10", "medido", "Faixa de 2 a 3 h."),
    ("t_piloto", "Piloto: checklist, alertas e calibração (K10)", 2.0, "horas por mês", "PRODUCAO.md §10", "medido", "Fase 2."),
    ("t_operacao", "Operação do servidor", 0.5, "hora por semana", "PRODUCAO.md §10", "medido", "Mais 1 h por trimestre de teste de restauração (t_restauracao)."),
    ("t_restauracao", "Teste de restauração do backup", 1.0, "hora por trimestre", "PRODUCAO.md §10", "medido", ""),
    ("t_registros", "Registros (reuniões, mapathons, aprovações)", 0.5, "hora por mês", "PRODUCAO.md §10", "medido", ""),
    ("minutos_por_hora", "Minutos por hora", 60.0, "minutos", "convenção", "premissa", ""),
    # expansão pedida pela equipe LASI em 05/12/2026 (placa 3D, arquivos enviados e a opção de foto aérea); integração de 06/12/2026
    ("pla_preco_kg", "Filamento PLA 1 kg (mediana de 3 lojas)", 111.0, "R$ por kg", "p37_pla_mediana", "citado", "R$ 95,58, R$ 111,00 e R$ 164,69; o makerspace (projeto 3.5) usa o mesmo valor."),
    ("placa3d_g", "PLA de uma placa 3D com QR, Braille e letras em relevo (opções padrão)", 31.5, "g por placa", "placa3d.py", "medido", "placa3d.projetar com módulo de 2 mm, letras de 15 mm e dois furos, para os nomes das 14 salas do NURCA usadas pelo CCET: 30,1 a 31,5 g (medição de 06/12/2026); usa o maior."),
    ("placa3d_h", "Tempo de impressão de uma placa 3D", 2.8, "horas por placa", "placa3d.py", "premissa", "Premissa do placa3d.py (12 g por hora, mais 10 min de aquecimento e troca de cor): 161 a 168 min para as mesmas 14 salas; usa 168 min. O fatiador dá o tempo real."),
    ("impressora_w", "Potência máxima da impressora 3D do makerspace (Bambu Lab A1 Mini)", 150.0, "W", "p37_a1mini_potencia", "citado", "Regra do makerspace (projeto 3.5, regras.custo_uso): gramas x preço do kg + potência x horas x tarifa."),
    ("arquivos_gib", "Arquivos enviados em 2027 (gravações, fotos, termos, fundos de planta, fotos das ocorrências e vídeos do guia 3D)", 2.0, "GiB", "PRODUCAO.md §11.2 e §13", "premissa", "Estimativa de 08/12/2026: os 0,6 GiB da integração (30 histórias de 4,5 MB, 100 fotos de pontos de 0,8 MB, 40 fundos de planta de 1,5 MB e 600 fotos de bens de 0,6 MB), mais as fotos das ocorrências (cerca de 0,2 GiB: 50 por mês com 1,5 foto de 0,3 MB, apagadas 180 dias depois do fechamento) e 20 vídeos de pessoa do guia 3D de 20 MB (0,4 GiB): cerca de 1,2 GiB; arredondado para 2 GiB."),
    ("volume_gib", "Volume extra no servidor para os arquivos enviados e as cópias locais", 10.0, "GiB", "premissa", "premissa", "Premissa da integração: o disco de 10 GB da máquina compartilhada é dos 7 MVPs; os arquivos e a cópia deles no backup ocupam o dobro do volume dos arquivos, e 10 GiB dão folga para alguns anos."),
    ("volume_preco", "Magalu Cloud Block Storage NVMe 1K", 0.58, "R$ por GiB-mês", "p37_magalu_block_nvme1k_se1", "citado", "API pública de SKUs da Magalu Cloud (SKU BR41000002000B001K1GB), consulta de 06/12/2026."),
    ("campus_km2", "Área do campus Rio Branco (relação 9579465 do OSM)", 1.34028, "km²", "osm_campus.json", "medido", "1.340.280 m² no extrato do OSM de 28/11/2026."),
    ("aerolev_preco", "Aerolevantamento com processamento (Prefeitura de Ibiam/SC, 2026)", 6750.0, "R$ por levantamento", "p37_aerofotogrametria_ibiam_2026", "citado", "Um preço só (IN 65/2021, art. 6º, § 5º): os outros registros do serviço no último ano são de outro escopo."),
    ("aerolev_area", "Área do aerolevantamento de referência", 1.47, "km²", "p37_aerofotogrametria_ibiam_2026", "citado", "Perímetro urbano e dois parques industriais de Ibiam."),
    ("drone_preco", "Drone de mapeamento (câmera de 20 MP, sensor de 1 polegada)", 13337.0, "R$ por unidade", "p37_drone_20mp_mediana", "citado", "Mediana de 13 compras de universidades e institutos federais do último ano (item 614916 do catálogo)."),
]
CHAVES = {p[0]: i for i, p in enumerate(PREMISSAS)}
LINHA0 = 5  # primeira linha de dados na aba Premissas (cabeçalho na 4)


def P(chave: str) -> X:
    i = CHAVES[chave]
    return X(PREMISSAS[i][2], f"Premissas!$D${LINHA0 + i}")


# ---------------------------------------------------------------- pessoas (PRODUCAO.md §10 e doc 04)
def horas_tarefas():
    """Horas por ano de cada tarefa recorrente: 2027 (Rio Branco), 2028 Rio Branco e 2028 Campus Floresta."""
    s = P("semanas_ano")
    mapa_2027 = (P("mapathons_mvp") + 1) * (P("t_mapathon") + P("t_mapathon_prep"))  # 2 da Fase 1 + OSMGeoWeek
    mapa_1 = 1 * (P("t_mapathon") + P("t_mapathon_prep"))
    linhas = [
        ("Responder os avisos de erro em até 15 dias (K7)", "F1 e F4", P("t_avisos") * s, P("t_avisos") * s, P("t_avisos") * s, True),
        ("Levantamento em campo das salas (K2)", "F1 e F4", P("t_levantamento"), X(0), P("t_levantamento"), False),
        ("Revisão semestral do cadastro com a PREFCAM (K4)", "F1, F4 e PREFCAM", P("t_revisao") * 2, P("t_revisao") * 2, P("t_revisao") * 2, True),
        ("Mapathons (evento e preparação)", "F1", mapa_2027, mapa_1, mapa_1, False),
        ("QR codes: instalar, conferir e repor (K6)", "F2", P("t_qr") * 12, P("t_qr") * 12, P("t_qr") * 12, True),
        ("Grade do NURCA e painel para a reunião (K9)", "F4", P("t_grade") * 2, P("t_grade") * 2, P("t_grade") * 2, True),
        ("Piloto: checklist dos contadores, alertas e calibração (K10)", "F3", P("t_piloto") * 12, P("t_piloto") * 12, X(0), True),
        ("Operação do servidor e teste de restauração", "F2 (admin)", P("t_operacao") * s + P("t_restauracao") * 4,
         P("t_operacao") * s + P("t_restauracao") * 4, X(0), True),
        ("Registros (reuniões, mapathons, aprovações)", "Gestor(a) ágil", P("t_registros") * 12, P("t_registros") * 12, P("t_registros") * 12, True),
    ]
    return linhas


def pessoas():
    linhas = horas_tarefas()
    tot27 = sum((l[2] for l in linhas[1:]), linhas[0][2])
    tot28rb = sum((l[3] for l in linhas[1:]), linhas[0][3])
    tot28fl = sum((l[4] for l in linhas[1:]), linhas[0][4])
    sem = P("semanas_ano")
    b_rec = teto(tot27 / sem / P("bolsa_horas"))
    b_esc = teto(tot28rb / sem / P("bolsa_horas")) + teto(tot28fl / sem / P("bolsa_horas"))
    # horas que deixariam de ser contratadas (só tarefas recorrentes de manutenção)
    rec_manut = [l for l in linhas if l[5]]
    h_rec = sum((l[2] for l in rec_manut[1:]), rec_manut[0][2])
    h_esc = sum((l[3] + l[4] for l in rec_manut[1:]), rec_manut[0][3] + rec_manut[0][4])
    servidores = {
        "minimo": P("cd_horas") * sem * P("hora_docente") + P("prefcam_horas") * 2 * P("hora_tae"),
        "recomendado": P("cd_horas") * sem * P("hora_docente") + P("prefcam_horas") * 2 * P("hora_tae"),
        "escala": (P("cd_horas") * sem * P("hora_docente")) * 2 + (P("prefcam_horas") * 2 * P("hora_tae")) * 2,
    }
    return {"linhas": linhas, "tot27": tot27, "tot28rb": tot28rb, "tot28fl": tot28fl,
            "bolsistas": {"minimo": X(0), "recomendado": b_rec, "escala": b_esc},
            "horas_manutencao": {"minimo": h_rec, "recomendado": h_rec, "escala": h_esc},
            "servidores": servidores}


# ---------------------------------------------------------------- itens
# Categoria: Infraestrutura, Software e serviços, Equipamentos, Materiais, Pessoas e bolsas, Capacitação e eventos,
# Laboratório, Outros. Recorrência: única, mensal, anual.
def itens(pes):
    I = []

    def add(cen, cat, item, espec, qtd, unid, valor, moeda, rec, meses, pag, fonte, tipo):
        I.append(dict(cen=cen, cat=cat, item=item, espec=espec, qtd=X.de(qtd), unid=unid, valor=X.de(valor), moeda=moeda,
                      rec=rec, meses=X.de(meses), pag=pag, fonte=fonte, tipo=tipo))

    zero_infra = [
        ("Subdomínio ufac.br", "Pedido ao NTI (doc 06)", "ano", "anual", "UFAC", "registrobr_dominio_ano", "citado"),
        ("Certificado TLS", "Let's Encrypt, renovação automática (Caddy)", "ano", "anual", "LASI", "letsencrypt_certificado", "citado"),
        ("E-mail das rotinas", "Conta institucional Google da UFAC (SMTP) com o NTI", "ano", "anual", "UFAC", "ufac_email_google", "citado"),
        ("Monitor de disponibilidade de /saude", "UptimeRobot, plano gratuito (50 monitores)", "ano", "anual", "LASI", "uptimerobot_free", "citado"),
        ("Repositório e Actions", "GitHub Free na organização da LASI", "ano", "anual", "LASI", "github_free_org", "citado"),
        ("Tiles do mapa", "Servidor público do OpenStreetMap, dentro da política de uso (cache, atribuição, sem baixar em massa)", "ano", "anual", "LASI", "p37_osm_politica_tiles", "citado"),
    ]
    zero_soft = [
        ("Bibliotecas e dados", "Flask, SQLite, waitress, Leaflet 1.9.4, MapLibre GL JS 5.24.1, three.js 0.185.0 e dados do OSM (ODbL): licenças livres", "pacote", "única", "LASI", "PRODUCAO.md §2", "medido"),
        ("Edição e análise de mapas", "Editor iD, JOSM e QGIS (software livre)", "pacote", "única", "LASI", "doc 05", "citado"),
        # rodada 4 (07/12/2026): a vista aérea do mapa 3D vem de uma imagem de satélite aberta, sem custo
        ("Imagem aérea do campus (vista aérea do mapa 3D)", "CBERS-4A/WPM, 2 m por pixel, cena de 06/07/2025 do INPE (Brazil Data Cube), licença CC BY 4.0, recorte guardado no app",
         "cena", "única", "LASI", "p37_cbers4a_inpe_bdc", "citado"),
    ]
    for cen in ("minimo", "recomendado", "escala"):
        for it, esp, un, rec, pag, f, t in zero_infra:
            add(cen, "Infraestrutura", it, esp, 1, un, 0, "BRL", rec, 12, pag, f, t)
        if cen != "escala":
            for it, esp, un, rec, pag, f, t in zero_soft:
                add(cen, "Software e serviços", it, esp, 1, un, 0, "BRL", rec, 12, pag, f, t)
        add(cen, "Capacitação e eventos", "Treinamento da equipe em OpenStreetMap",
            "LearnOSM e onboarding do YouthMappers (material aberto)", 1, "turma", 0, "BRL", "anual", 12, "LASI", "doc 05", "citado")

    # ---- Mínimo
    add("minimo", "Infraestrutura", "Servidor", "VM do NTI (1 vCPU, 1 GB, 10 GB pelo PRODUCAO.md §3); custo institucional não publicado",
        1, "mês", 0, "BRL", "mensal", 12, "UFAC", "PRODUCAO.md §3", "medido")
    add("minimo", "Infraestrutura", "Backups fora da máquina", "Armazenamento do NTI", 1, "mês", 0, "BRL", "mensal", 12,
        "UFAC", "PRODUCAO.md §6", "medido")
    add("minimo", "Materiais", "Adesivos com QR code nas portas do CCET", "Vinil 14 x 12 cm impresso em cores",
        P("qr_ccet"), "adesivo", 4.25, "BRL", "única", 12, "LASI", "p37_adesivo_vinil_14x12", "citado")
    add("minimo", "Materiais", "Reposição de adesivos", "10% dos instalados por ano (risco R7)",
        teto(P("qr_ccet") * P("reposicao_qr")), "adesivo", 4.25, "BRL", "anual", 12, "LASI", "p37_adesivo_vinil_14x12", "premissa")
    add("minimo", "Equipamentos", "Kit de campo", "Celulares da equipe (tela de levantamento) e trena emprestada da PREFCAM ou da Engenharia Civil",
        1, "kit", 0, "BRL", "única", 12, "parceiro", "premissa", "premissa")
    add("minimo", "Equipamentos", "Piloto de ocupação em tempo real", "Opção A do doc 10: contagem agregada do Wi-Fi exportada pelo NTI (sem hardware)",
        1, "piloto", 0, "BRL", "única", 12, "UFAC", "doc 10 §7", "citado")
    add("minimo", "Capacitação e eventos", "Lanche dos mapathons", "Sem lanche, ou com apoio do CCET ou da PROEX (alternativa do doc 05)",
        1, "evento", 0, "BRL", "anual", 12, "parceiro", "doc 05", "citado")
    add("minimo", "Pessoas e bolsas", "Equipe voluntária", "Horas certificadas pela PROEX (Paec) e AACC; sem bolsa",
        1, "equipe", 0, "BRL", "anual", 12, "LASI", "doc 04 §7", "citado")

    # ---- Recomendado (2027)
    add("recomendado", "Infraestrutura", "Servidor compartilhado", "1/7 de uma Magalu Cloud BV2-4-10 com os 7 MVPs (o Mapa usa ~81 MB, PRODUCAO.md §9)",
        1, "mês", arred(P("vm_compartilhada") / P("mvps_compartilhando")), "BRL", "mensal", 12, "LASI", "magalu_bv2_4_10_se1", "citado")
    add("recomendado", "Infraestrutura", "Domínio .br", "Enquanto o NTI não cede o subdomínio; o endereço vai nos QR codes impressos",
        1, "ano", P("dominio_ano"), "BRL", "anual", 12, "LASI", "registrobr_dominio_ano", "citado")
    add("recomendado", "Infraestrutura", "Backups fora da máquina", "Magalu Cloud Object Storage, 14 cópias diárias (< 250 MB)",
        P("backup_gib"), "GiB-mês", P("backup_preco"), "BRL", "mensal", 12, "LASI", "magalu_object_storage_se1", "citado")
    add("recomendado", "Materiais", "Placas com QR code das portas do CCET", "PVC 15 x 20 cm com proteção contra intempéries, QR impresso",
        P("qr_ccet"), "placa", 10.99, "BRL", "única", 12, "LASI", "p37_placa_pvc_15x20", "citado")
    add("recomendado", "Materiais", "Placas com QR code das demais salas de aula", "95 salas do NURCA menos as 14 do CCET",
        P("salas_nurca") - P("salas_ccet_nurca"), "placa", 10.99, "BRL", "única", 12, "UFAC", "p37_placa_pvc_15x20", "citado")
    add("recomendado", "Materiais", "Reposição de placas", "10% das instaladas por ano (risco R7)",
        teto((P("qr_ccet") + P("salas_nurca") - P("salas_ccet_nurca")) * P("reposicao_qr")), "placa", 10.99, "BRL", "anual", 12,
        "UFAC", "p37_placa_pvc_15x20", "premissa")
    add("recomendado", "Materiais", "Banner do lançamento", "Lona 90 x 120 cm", 1, "banner", 48.34, "BRL", "única", 12, "LASI",
        "p37_banner_lona_90x120", "citado")
    add("recomendado", "Materiais", "Cartazes A3 do lançamento público (2027.2)", "Couchê, 4/0 cores", P("cartazes"), "cartaz", 4.22,
        "BRL", "única", 12, "LASI", "p37_cartaz_a3", "citado")
    add("recomendado", "Equipamentos", "Trena laser do kit de campo", "Alcance 40 m, cálculo de área", P("trenas"), "trena", 160.0,
        "BRL", "única", 12, "UFAC", "p37_trena_laser_40m", "citado")
    add("recomendado", "Equipamentos", "Placa ESP32 do contador", "Módulo ESP32 com Wi-Fi (opção B e C do doc 10)", P("pontos_piloto"),
        "placa", 47.45, "BRL", "única", 12, "UFAC", "p37_esp32_modulo", "citado")
    add("recomendado", "Equipamentos", "Sensor de presença PIR HC-SR501", "Ocupado ou livre (opção B)", P("pontos_piloto"), "sensor",
        12.0, "BRL", "única", 12, "UFAC", "p37_pir_mediana", "citado")
    add("recomendado", "Equipamentos", "Sensor ToF VL53L1X", "Conta entradas e saídas na porta (opção C)", P("tof_qtd"), "sensor",
        121.16, "BRL", "única", 12, "UFAC", "p37_tof_vl53l1x_usinainfo", "citado")
    add("recomendado", "Equipamentos", "Fonte USB 5 V", "Uma por ponto de medição", P("pontos_piloto"), "fonte", 15.77, "BRL",
        "única", 12, "UFAC", "p37_fonte_5v_usb", "citado")
    add("recomendado", "Materiais", "Filamento PLA dos cases", "Impressos no makerspace (projeto 3.5)", P("pla_kg"), "kg", P("pla_preco_kg"),
        "BRL", "única", 12, "LASI", "p37_pla_mediana", "citado")
    add("recomendado", "Infraestrutura", "Energia do piloto", "6 contadores ESP32 ligados 24 h (pior caso), tarifa B3 sem tributos",
        1, "mês", arred(P("pontos_piloto") * P("esp32_w") * P("horas_mes") / 1000 * P("tarifa_b3")), "BRL", "mensal",
        P("meses_piloto_2027"), "UFAC", "p37_esp32_corrente", "citado")
    add("recomendado", "Capacitação e eventos", "Kit lanche dos mapathons", "2 mapathons da Fase 1 (25 pessoas) e a OSMGeoWeek (40)",
        P("mapathons_mvp") * P("mapathon_pessoas") + P("osmgeoweek_pessoas"), "pessoa", 20.0, "BRL", "anual", 12, "LASI",
        "p37_kit_lanche_ac", "citado")
    add("recomendado", "Capacitação e eventos", "Apresentação em evento nacional", "1 estudante (State of the Map Brasil ou SBSI), passagem e estadia",
        1, "estudante", P("auxilio_evento"), "BRL", "anual", 12, "edital", "ufac_auxilio_evento_discente_2026", "citado")
    add("recomendado", "Pessoas e bolsas", "Bolsa PIBIT da frente F3 e da operação", "R$ 700 por mês, 12 h por semana, 12 meses (edital PROPEG nº 14/2026)",
        pes["bolsistas"]["recomendado"], "bolsista", P("bolsa_valor"), "BRL", "mensal", P("bolsa_meses"), "edital",
        "ufac_pibiti_2026", "citado")
    # expansão (05/12/2026): placas 3D com Braille pela regra do makerspace (filamento + energia) e o espaço dos arquivos enviados
    add("recomendado", "Materiais", "Placas 3D com QR, Braille e letras em relevo (portas do CCET)",
        "Impressas no makerspace (projeto 3.5): 31,5 g de PLA por placa (placa3d.py, opções padrão), ao lado da placa de PVC",
        P("qr_ccet"), "placa", material_placa3d(), "BRL", "única", 12, "LASI", "p37_pla_mediana", "citado")
    add("recomendado", "Infraestrutura", "Energia da impressão das placas 3D", "2,8 h x 150 W por placa (Bambu Lab A1 Mini), tarifa B3 sem tributos",
        P("qr_ccet"), "placa", energia_placa3d(), "BRL", "única", 12, "UFAC", "p37_a1mini_potencia", "citado")
    add("recomendado", "Materiais", "Reposição de placas 3D", "10% das instaladas por ano (risco R7), filamento e energia",
        teto(P("qr_ccet") * P("reposicao_qr")), "placa", arred(material_placa3d() + energia_placa3d()), "BRL", "anual", 12, "LASI",
        "p37_pla_mediana", "premissa")
    add("recomendado", "Infraestrutura", "Volume extra para os arquivos enviados",
        "Magalu Cloud Block Storage NVMe 1K: gravações, fotos, termos, fundos de planta, fotos das ocorrências e vídeos do guia 3D, e a cópia deles no backup local",
        P("volume_gib"), "GiB-mês", P("volume_preco"), "BRL", "mensal", 12, "LASI", "p37_magalu_block_nvme1k_se1", "citado")
    add("recomendado", "Infraestrutura", "Cópia dos arquivos enviados fora da máquina", "Magalu Cloud Object Storage (2 GiB em 2027, PRODUCAO.md §11.2 e §13)",
        P("arquivos_gib"), "GiB-mês", P("backup_preco"), "BRL", "mensal", 12, "LASI", "magalu_object_storage_se1", "citado")

    # ---- Escala (2028), com o Recomendado já feito
    add("escala", "Infraestrutura", "Servidor próprio do Mapa", "Magalu Cloud BV1-2-10 (1 vCPU, 2 GB, 10 GB): API para o Portal 3.4, tiles próprios e dois campi",
        1, "mês", P("vm_propria"), "BRL", "mensal", 12, "LASI", "magalu_bv1_2_10_se1", "citado")
    add("escala", "Infraestrutura", "Domínio .br", "Renovação", 1, "ano", P("dominio_ano"), "BRL", "anual", 12, "LASI",
        "registrobr_dominio_ano", "citado")
    add("escala", "Infraestrutura", "Backups fora da máquina", "Magalu Cloud Object Storage (dois campi: o dobro)",
        P("backup_gib") * 2, "GiB-mês", P("backup_preco"), "BRL", "mensal", 12, "LASI", "magalu_object_storage_se1", "citado")
    add("escala", "Infraestrutura", "Tiles próprios", "Arquivo de tiles no disco do servidor (TILE_DIR), sem custo a mais",
        1, "ano", 0, "BRL", "anual", 12, "LASI", "p37_pmtiles_formato", "citado")
    add("escala", "Infraestrutura", "Energia do piloto", "6 contadores ESP32, ano inteiro", 1, "mês",
        arred(P("pontos_piloto") * P("esp32_w") * P("horas_mes") / 1000 * P("tarifa_b3")), "BRL", "mensal", 12, "UFAC",
        "p37_esp32_corrente", "citado")
    add("escala", "Materiais", "Placas com QR code (laboratórios, setores e Campus Floresta)", "PVC 15 x 20 cm",
        P("qr_escala"), "placa", 10.99, "BRL", "única", 12, "UFAC", "p37_placa_pvc_15x20", "citado")
    add("escala", "Materiais", "Reposição de placas", "10% das instaladas por ano",
        teto((P("qr_ccet") + P("salas_nurca") - P("salas_ccet_nurca") + P("qr_escala")) * P("reposicao_qr")), "placa", 10.99,
        "BRL", "anual", 12, "UFAC", "p37_placa_pvc_15x20", "premissa")
    add("escala", "Materiais", "Banner do lançamento no Campus Floresta", "Lona 90 x 120 cm", 1, "banner", 48.34, "BRL", "única",
        12, "LASI", "p37_banner_lona_90x120", "citado")
    add("escala", "Materiais", "Cartazes A3 do lançamento no Campus Floresta", "Couchê, 4/0 cores", P("cartazes"), "cartaz", 4.22,
        "BRL", "única", 12, "LASI", "p37_cartaz_a3", "citado")
    add("escala", "Equipamentos", "Trena laser do kit de campo do Campus Floresta", "Alcance 40 m", 1, "trena", 160.0, "BRL",
        "única", 12, "UFAC", "p37_trena_laser_40m", "citado")
    add("escala", "Capacitação e eventos", "Kit lanche dos mapathons", "OSMGeoWeek (40) e mapathon do Campus Floresta (25)",
        P("osmgeoweek_pessoas") + P("floresta_pessoas"), "pessoa", 20.0, "BRL", "anual", 12, "LASI", "p37_kit_lanche_ac", "citado")
    add("escala", "Capacitação e eventos", "Relato em evento nacional", "1 estudante (doc 02, Fase 3)", 1, "estudante",
        P("auxilio_evento"), "BRL", "anual", 12, "edital", "ufac_auxilio_evento_discente_2026", "citado")
    add("escala", "Pessoas e bolsas", "Bolsas PIBIT (Rio Branco e Campus Floresta)", "R$ 700 por mês, 12 h por semana, 12 meses; uma por campus",
        pes["bolsistas"]["escala"], "bolsista", P("bolsa_valor"), "BRL", "mensal", P("bolsa_meses"), "edital",
        "ufac_pibiti_2026", "citado")
    # expansão: placas 3D nas outras 81 salas do NURCA (as 300 portas novas ficam com PVC: o makerspace não imprime tudo)
    add("escala", "Materiais", "Placas 3D com QR e Braille nas demais salas do NURCA", "95 salas do NURCA menos as 14 do CCET; 31,5 g de PLA por placa",
        P("salas_nurca") - P("salas_ccet_nurca"), "placa", material_placa3d(), "BRL", "única", 12, "LASI", "p37_pla_mediana", "citado")
    add("escala", "Infraestrutura", "Energia da impressão das placas 3D", "2,8 h x 150 W por placa, tarifa B3 sem tributos",
        P("salas_nurca") - P("salas_ccet_nurca"), "placa", energia_placa3d(), "BRL", "única", 12, "UFAC", "p37_a1mini_potencia", "citado")
    add("escala", "Materiais", "Reposição de placas 3D", "10% das instaladas por ano (CCET e demais salas do NURCA)",
        teto((P("qr_ccet") + P("salas_nurca") - P("salas_ccet_nurca")) * P("reposicao_qr")), "placa",
        arred(material_placa3d() + energia_placa3d()), "BRL", "anual", 12, "LASI", "p37_pla_mediana", "premissa")
    add("escala", "Infraestrutura", "Volume extra para os arquivos enviados", "Magalu Cloud Block Storage NVMe 1K no servidor próprio",
        P("volume_gib"), "GiB-mês", P("volume_preco"), "BRL", "mensal", 12, "LASI", "p37_magalu_block_nvme1k_se1", "citado")
    add("escala", "Infraestrutura", "Cópia dos arquivos enviados fora da máquina", "Magalu Cloud Object Storage (dois campi: o dobro)",
        P("arquivos_gib") * 2, "GiB-mês", P("backup_preco"), "BRL", "mensal", 12, "LASI", "magalu_object_storage_se1", "citado")

    # ---- Opção fora dos totais (cenário "opcional", que o Resumo não soma): foto aérea do campus para a vista 3D
    add("opcional", "Software e serviços", "Foto aérea: aerolevantamento contratado",
        "Aerofotogrametria com processamento (CATSER 930): R$ 6.750,00 por 1,47 km² (Prefeitura de Ibiam/SC, 2026), nos 1,34 km² do campus",
        P("campus_km2"), "km²", arred(P("aerolev_preco") / P("aerolev_area")), "BRL", "única", 12, "UFAC",
        "p37_aerofotogrametria_ibiam_2026", "citado")
    add("opcional", "Equipamentos", "Foto aérea: drone próprio para mapeamento",
        "4 motores, câmera de 20 MP com sensor de 1 polegada (item 614916); processamento em software livre (OpenDroneMap); SISANT e DECEA",
        1, "drone", P("drone_preco"), "BRL", "única", 12, "UFAC", "p37_drone_20mp_mediana", "citado")
    add("opcional", "Software e serviços", "Foto aérea: parceiro com drone",
        "Unidade da UFAC ou órgão com drone de mapeamento (ex.: secretaria do Estado do Acre com 4 drones de asa fixa, 26/11/2026), por acordo",
        1, "levantamento", 0, "BRL", "única", 12, "parceiro", "p37_drone_seict_ac_2026", "citado")
    # rodada 4 (07/12/2026): guia 3D (holograma) com vídeo de pessoa; opcional, a gravação também sai numa parede verde lisa
    add("opcional", "Materiais", "Guia 3D: fundo verde para gravar a pessoa",
        "Fundo chroma key 2 x 3 m de poliéster (uma loja; a cotar no Compras.gov.br); uma parede lisa pintada de verde também serve",
        1, "fundo", 139.99, "BRL", "única", 12, "LASI", "p37_fundo_chroma_key", "citado")

    # ---- Reserva (10% das compras de bens e materiais de implantação, por cenário)
    for cen in ("minimo", "recomendado", "escala"):
        base = [i for i in I if i["cen"] == cen and i["rec"] == "única" and i["cat"] in ("Materiais", "Equipamentos")
                and i["valor"].v > 0]
        if not base:
            continue
        soma = sum((i["qtd"] * i["valor"] for i in base[1:]), base[0]["qtd"] * base[0]["valor"])
        add(cen, "Outros", "Reserva para frete e variação de preço", "10% das compras de implantação (premissa, como no doc 05)",
            P("reserva"), "fração", soma, "BRL", "única", 12, "LASI", "doc 05", "premissa")
    return I


def material_placa3d():
    """Filamento de uma placa 3D (regra do makerspace, projeto 3.5: gramas / 1000 x preço do kg)."""
    return arred(P("placa3d_g") / 1000 * P("pla_preco_kg"))


def energia_placa3d():
    """Energia de uma placa 3D (regra do makerspace: potência / 1000 x horas x tarifa)."""
    return arred(P("impressora_w") / 1000 * P("placa3d_h") * P("tarifa_b3"))


def total_item(i, ptax_usd=None, iof_cartao=None, iof_ufac=None):
    """Mesma conta das colunas Câmbio, IOF, Valor em R$ e Total da aba Itens."""
    cambio = P("ptax_usd") if i["moeda"] == "USD" else (P("ptax_eur") if i["moeda"] == "EUR" else X(1))
    iof = X(0) if i["moeda"] == "BRL" else (P("iof_ufac") if i["pag"] == "UFAC" else P("iof_cartao"))
    unit = i["valor"] * cambio * (1 + iof)
    if i["rec"] == "mensal":
        return unit, i["qtd"] * unit * i["meses"]
    return unit, i["qtd"] * unit


# ---------------------------------------------------------------- economia (por ano)
def economia(pes):
    hm = pes["horas_manutencao"]
    calouros = P("calouros") * P("uso_mapa") * P("minutos_poupados") / P("minutos_por_hora")
    hora_est = P("bolsa_valor") / (P("bolsa_horas") * P("semanas_ano") / 12)
    linhas = [
        ("Manutenção do mapa e do cadastro feita pela equipe, sem contratar empresa",
         {c: hm[c] * P("hst_min") for c in ("minimo", "recomendado", "escala")},
         "Horas por ano das tarefas recorrentes do PRODUCAO.md §10 (avisos, revisão, QR, grade, piloto, operação, "
         "registros) x R$ 150,00 por hora de serviço técnico (contrato MGI); com o teto de R$ 180,00 seria 20% a mais"),
        ("Licença de plataforma comercial de mapa de campus evitada",
         {"minimo": P("mappedin_usd") * 12 * P("ptax_usd") * (1 + P("iof_ufac")),
          "recomendado": P("mappedin_usd") * 12 * P("ptax_usd") * (1 + P("iof_ufac")),
          "escala": P("mappedin_usd") * 12 * P("ptax_usd") * (1 + P("iof_ufac")) * 2},
         "US$ 85 por mapa por mês (Mappedin Advanced, preço de lista mínimo) x 12 x PTAX, paga pela UFAC (IOF 0%); "
         "no Escala, 2 mapas (Rio Branco e Campus Floresta)"),
        ("Horas de servidores para montar à mão a ocupação das salas",
         {c: P("horas_compilar") * 2 * P("hora_tae") for c in ("minimo", "recomendado", "escala")},
         "8 h por semestre (premissa) x 2 semestres x R$ 49,67 por hora de TAE; o painel de ocupação faz a conta"),
        ("Tempo dos calouros procurando salas (economia de tempo, não é dinheiro)",
         {c: calouros * hora_est for c in ("minimo", "recomendado", "escala")},
         "2.650 vagas x 54% que usam o mapa x 10 min (premissa) = 238,5 h x R$ 13,46 por hora (valor da hora de "
         "estudante pela bolsa PIBIT: R$ 700 / 52 h por mês)"),
        ("Mapa impresso de bolso que não precisa ser feito",
         {c: P("calouros") * P("preco_folheto") for c in ("minimo", "recomendado", "escala")},
         "Premissa da equipe LASI: 1 folheto 15 x 21 cm por vaga ofertada x R$ 0,34 (mediana de compras públicas); "
         "só vale se a recepção fosse imprimir mapa"),
    ]
    return linhas, calouros, hora_est


# ---------------------------------------------------------------- laboratório (não precisa de laboratório próprio)
def laboratorio():
    linhas = [
        ("Sala existente da LASI ou do CCET (bancada compartilhada)", X(1), "sala", X(0), "premissa",
         "A equipe trabalha nos próprios computadores; o projeto não tem bancada fixa"),
        ("Armário de aço para guardar o kit de campo e o piloto", X(1), "armário", X(1098.93), "compra_armario_aco_ufpa_2026",
         "Mediana de 180 compras de universidades e institutos federais (base comum)"),
        ("Trenas laser (kit de campo)", P("trenas"), "trena", X(160.0), "p37_trena_laser_40m", "Mediana de 5 compras"),
        ("Placas ESP32", P("pontos_piloto"), "placa", X(47.45), "p37_esp32_modulo", "Mediana de 12 compras"),
        ("Sensores PIR HC-SR501", P("pontos_piloto"), "sensor", X(12.0), "p37_pir_mediana", "Mediana de 5 lojas"),
        ("Sensores ToF VL53L1X", P("tof_qtd"), "sensor", X(121.16), "p37_tof_vl53l1x_usinainfo", "Um preço só (IN 65, art. 6º, § 5º)"),
        ("Fontes USB 5 V", P("pontos_piloto"), "fonte", X(15.77), "p37_fonte_5v_usb", "Mediana de 3 compras"),
        ("Filamento PLA dos cases", P("pla_kg"), "kg", P("pla_preco_kg"), "p37_pla_mediana", "Mediana de 3 lojas"),
    ]
    total = sum((q * v for _, q, _, v, _, _ in linhas[1:]), linhas[0][1] * linhas[0][3])
    kwh = P("pontos_piloto") * P("esp32_w") * P("horas_mes") / 1000
    return {"linhas": linhas, "total": total, "kwh": kwh, "mensal_b3": kwh * P("tarifa_b3"), "mensal_a4": kwh * P("tarifa_a4_fp")}


# ---------------------------------------------------------------- software (COCOMO II.2000 nominal)
SLOC = 25375  # medir_codigo.py em 06/12/2026, depois da expansão (era 11.280 em 05/12/2026); código do app, sem testes nem deploy


def software():
    sf = X(18.97, "Software!$C$6")
    a, b, c, d = X(2.94, "Software!$C$4"), X(0.91, "Software!$C$5"), X(3.67, "Software!$C$8"), X(0.28, "Software!$C$9")
    ksloc = X(SLOC / 1000, "(Software!$C$3/1000)")
    e = b + X(0.01) * sf
    pm = X(2.94 * (SLOC / 1000) ** e.v, f"({a.f}*{ksloc.f}^{e.f})")
    tdev = X(3.67 * pm.v ** (0.28 + 0.2 * (e.v - 0.91)), f"({c.f}*{pm.f}^({d.f}+0.2*({e.f}-{b.f})))")
    horas = pm * X(152, "Software!$C$7")
    return {"e": e, "pm": pm, "tdev": tdev, "horas": horas, "vmin": horas * P("hst_min"), "vmax": horas * P("hst_max")}


# ---------------------------------------------------------------- servidores (alternativas)
def servidores():
    """(opção, configuração, US$ por hora ou por mês, moeda, R$ por mês com IOF de cartão, fonte, nota)."""
    lin = []

    def usd_h(nome, conf, usd_hora, fonte, nota=""):
        v = X(usd_hora) * P("horas_mes") * P("ptax_usd") * (1 + P("iof_cartao"))
        lin.append((nome, conf, f"US$ {str(usd_hora).replace('.', ',')} por hora", v, fonte, nota))

    def usd_m(nome, conf, usd_mes, fonte, nota=""):
        v = X(usd_mes) * P("ptax_usd") * (1 + P("iof_cartao"))
        lin.append((nome, conf, f"US$ {usd_mes:g} por mês", v, fonte, nota))

    lin.append(("VM do NTI", "a combinar (1 vCPU, 1 a 2 GB)", "sem preço publicado", X(0), "doc 05; PRODUCAO.md §3",
                "Sem custo direto para a liga; o custo institucional não é publicado"))
    lin.append(("Oracle Cloud Always Free", "até 2 OCPU Arm e 12 GB, 200 GB de disco", "gratuito", X(0), "oci_always_free_a1",
                "Instância ociosa por 7 dias pode ser recuperada pela Oracle"))
    lin.append(("Parcela da máquina compartilhada (7 MVPs)", "1/7 de BV2-4-10 (2 vCPU, 4 GB)", "R$ 82,99 por mês",
                arred(P("vm_compartilhada") / P("mvps_compartilhando")), "magalu_bv2_4_10_se1", "Opção comum aos 7 documentos"))
    lin.append(("Magalu Cloud BV1-1-10", "1 vCPU, 1 GB, 10 GB (mínimo do PRODUCAO.md)", "R$ 34,99 por mês", X(34.99),
                "magalu_bv1_1_10_se1", "Em R$, com impostos"))
    lin.append(("Magalu Cloud BV1-2-10", "1 vCPU, 2 GB, 10 GB (recomendado do PRODUCAO.md)", "R$ 44,99 por mês", P("vm_propria"),
                "magalu_bv1_2_10_se1", "Em R$, com impostos"))
    usd_h("AWS Lightsail 1 GB", "2 vCPU, 1 GB, IPv4, São Paulo", 0.0094, "aws_lightsail_1gb_sa")
    usd_h("AWS Lightsail 2 GB", "2 vCPU, 2 GB, IPv4, São Paulo", 0.01612, "aws_lightsail_2gb_sa")
    usd_h("Azure B1s", "1 vCPU, 1 GB, Brazil South", 0.0168, "azure_b1s_brazilsouth", "Sem disco gerenciado e sem IP público")
    usd_h("Google Cloud e2-micro", "2 vCPU compartilhadas, 1 GB, São Paulo", 0.0132963, "gcp_e2_micro_sp", "Sem disco")
    usd_m("DigitalOcean 1 GB", "1 vCPU, 1 GB (sem região no Brasil)", 6.0, "do_droplet_1gb")
    usd_m("DigitalOcean 2 GB", "2 vCPU, 2 GB (sem região no Brasil)", 18.0, "do_droplet_2gb_2vcpu")
    return lin


TILES = [
    ("Servidor público do OpenStreetMap", "R$ 0", "p37_osm_politica_tiles",
     "Atribuição, User-Agent e cache; proibido baixar em massa ou pré-carregar; sem garantia (\"no SLA\") e pode bloquear sem aviso. Serve o MVP e o uso normal (meta K5 de 2.000 sessões por mês)."),
    ("Tiles próprios no servidor do Mapa (TILE_DIR)", "R$ 0 a mais (disco do servidor)", "p37_pmtiles_formato",
     "O app já serve /tiles/{z}/{x}/{y}.png com TILE_DIR (CONFORMIDADE A13). Um arquivo PMTiles é um arquivo único servido como estático; o recorte do campus ocupa pouco do disco de 10 GB. Pede horas da F2 para gerar e atualizar."),
    ("PMTiles em armazenamento de objetos", "R$ 0,10 por GiB-mês", "magalu_object_storage_se1",
     "Alternativa ao disco do servidor; a leitura usa pedidos HTTP Range, então o servidor de arquivos precisa aceitar Range."),
    ("MapTiler Cloud Flex", "US$ 30 por mês = R$ 175,88 com IOF do cartão", "p37_maptiler_flex",
     "Serviço pago, só se o tráfego passar do que a política do OSM aceita e o NTI não puder servir os tiles. O plano gratuito é para uso não comercial e põe o logo no mapa."),
]
