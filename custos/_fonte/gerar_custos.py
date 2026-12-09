#!/usr/bin/env python3
"""Gera custos/planilha_custos.xlsx, custos/resumo.json e custos/CUSTOS.md do projeto 3.7 a partir de uma lista só
de premissas e itens (custos/_fonte/modelo.py). Quando um preço mudar, troque o valor em modelo.py (ou a referência
em custos/fontes_projeto.json) e rode de novo:

    python custos/_fonte/gerar_custos.py

Depois, abra a planilha no Excel (ou rode tools/excel_recalcular.ps1) para recalcular as fórmulas, e gere o PDF com
python site/_fonte/gerar_site.py --pdf. Precisa do openpyxl.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import modelo as M  # noqa: E402
from modelo import P, X  # noqa: E402
import textos as T  # noqa: E402

FONTE = Path(__file__).resolve().parent
CUSTOS = FONTE.parent
MVP = CUSTOS.parent
ACRE = dt.timezone(dt.timedelta(hours=-5))
CENARIOS = [("minimo", "Mínimo"), ("recomendado", "Recomendado (2027)"), ("escala", "Escala (2028)")]
COL = {"minimo": "B", "recomendado": "C", "escala": "D"}
BRL = '"R$" #,##0.00'
NEG = Font(bold=True)
CAB = PatternFill("solid", fgColor="E8E0F5")


# ---------------------------------------------------------------- referências
def carregar_refs():
    proj = json.loads((CUSTOS / "fontes_projeto.json").read_text(encoding="utf-8"))["referencias"]
    copia = FONTE / "referencias_comuns_usadas.json"
    comum_arq = Path(os.environ.get("LASI_BASE_PRECOS") or FONTE / "sem_base_comum")  # base comum de preços (opcional)
    comuns = json.loads(comum_arq.read_text(encoding="utf-8"))["referencias"] if comum_arq.exists() else \
        json.loads(copia.read_text(encoding="utf-8"))["referencias"]
    return {r["id"]: r for r in proj}, {r["id"]: r for r in comuns}, copia


def r2(v):
    return round(float(v) + 1e-9, 2)


def brl(v):
    s = f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + s


def num(v, casas=0):
    return f"{float(v):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- planilha
def largura(ws, larguras):
    for i, w in enumerate(larguras, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def cabecalho(ws, linha, nomes):
    for j, n in enumerate(nomes, start=1):
        c = ws.cell(row=linha, column=j, value=n)
        c.font = NEG
        c.fill = CAB
        c.alignment = Alignment(wrap_text=True, vertical="top")


def montar_planilha(itens, pes, eco, lab, sw, serv, refs_usadas, comparacao):
    wb = Workbook()
    # ---- Resumo (escrita no fim, depois de saber as células das outras abas)
    ws_r = wb.active
    ws_r.title = "Resumo"
    ws_p = wb.create_sheet("Premissas")
    ws_i = wb.create_sheet("Itens")
    ws_pe = wb.create_sheet("Pessoas")
    ws_l = wb.create_sheet("Laboratorio")
    ws_e = wb.create_sheet("Economia")
    ws_s = wb.create_sheet("Software")
    ws_f = wb.create_sheet("Fontes")
    ws_c = wb.create_sheet("Comparacao_outubro")
    ws_v = wb.create_sheet("Servidores")

    # ---- Premissas
    ws_p["A1"] = "Premissas e parâmetros (mude aqui; as outras abas usam estas células)"
    ws_p["A1"].font = Font(bold=True, size=13)
    ws_p["A2"] = "Tipo: citado (referência com trecho literal), medido (PRODUCAO.md ou medir_codigo.py), planejamento (documentos do projeto), premissa da equipe LASI, cálculo."
    cabecalho(ws_p, 4, ["Chave", "Parâmetro", "Unidade", "Valor", "Fonte (id)", "Tipo", "Nota"])
    for k, (ch, desc, val, un, fonte, tipo, nota) in enumerate(M.PREMISSAS):
        lin = M.LINHA0 + k
        ws_p.cell(lin, 1, ch)
        ws_p.cell(lin, 2, desc)
        ws_p.cell(lin, 3, un)
        c = ws_p.cell(lin, 4, val)
        if un.startswith("R$"):
            c.number_format = '#,##0.00###'
        ws_p.cell(lin, 5, fonte)
        ws_p.cell(lin, 6, tipo)
        ws_p.cell(lin, 7, nota)
    ws_p.freeze_panes = "A5"
    largura(ws_p, [20, 52, 22, 12, 34, 13, 90])

    # ---- Pessoas
    ws_pe["A1"] = "Pessoas: horas recorrentes (PRODUCAO.md §10, doc 04), bolsistas e tempo de servidores"
    ws_pe["A1"].font = Font(bold=True, size=13)
    cabecalho(ws_pe, 3, ["Tarefa", "Quem (doc 04)", "Horas por ano 2027 (Rio Branco)", "Horas por ano 2028 (Rio Branco)",
                         "Horas por ano 2028 (Campus Floresta)", "Entra na economia (manutenção recorrente)?"])
    lin = 4
    for (tarefa, quem, h27, h28, hfl, recorr) in pes["linhas"]:
        ws_pe.cell(lin, 1, tarefa)
        ws_pe.cell(lin, 2, quem)
        ws_pe.cell(lin, 3, "=" + h27.f)
        ws_pe.cell(lin, 4, "=" + h28.f)
        ws_pe.cell(lin, 5, "=" + hfl.f)
        ws_pe.cell(lin, 6, "sim" if recorr else "não")
        lin += 1
    ult = lin - 1
    ws_pe.cell(lin, 1, "Total de horas no ano").font = NEG
    for col in "CDE":
        ws_pe[f"{col}{lin}"] = f"=SUM({col}4:{col}{ult})"
    lin_tot = lin
    lin += 1
    ws_pe.cell(lin, 1, "Horas por semana")
    for col in "CDE":
        ws_pe[f"{col}{lin}"] = f"={col}{lin_tot}/{P('semanas_ano').f}"
    lin_sem = lin
    lin += 1
    ws_pe.cell(lin, 1, "Bolsistas necessários (horas por semana / 12 h do edital, arredondado para cima)")
    for col in "CDE":
        ws_pe[f"{col}{lin}"] = f"=ROUNDUP({col}{lin_sem}/{P('bolsa_horas').f},0)"
    lin_b = lin
    lin += 2
    cabecalho(ws_pe, lin, ["Resultado por cenário", "Mínimo", "Recomendado (2027)", "Escala (2028)", "Como"])
    lin += 1
    ws_pe.cell(lin, 1, "Bolsistas")
    ws_pe.cell(lin, 2, 0)
    ws_pe.cell(lin, 3, f"=C{lin_b}")
    ws_pe.cell(lin, 4, f"=D{lin_b}+E{lin_b}")
    ws_pe.cell(lin, 5, "Mínimo: voluntários. Escala: um bolsista por campus, porque o trabalho de campo de Cruzeiro do Sul não pode ser feito de Rio Branco.")
    cel_bolsistas = {"minimo": f"Pessoas!$B${lin}", "recomendado": f"Pessoas!$C${lin}", "escala": f"Pessoas!$D${lin}"}
    lin += 1
    ws_pe.cell(lin, 1, "Horas por ano de manutenção recorrente (base da economia)")
    hm_rec = "+".join(f"C{l}" for l in range(4, ult + 1) if pes["linhas"][l - 4][5])
    hm_esc = "+".join(f"D{l}+E{l}" for l in range(4, ult + 1) if pes["linhas"][l - 4][5])
    ws_pe.cell(lin, 2, "=" + hm_rec)
    ws_pe.cell(lin, 3, "=" + hm_rec)
    ws_pe.cell(lin, 4, "=" + hm_esc)
    ws_pe.cell(lin, 5, "Só as linhas marcadas 'sim': tarefas que uma empresa contratada faria todo ano.")
    cel_hman = {"minimo": f"Pessoas!$B${lin}", "recomendado": f"Pessoas!$C${lin}", "escala": f"Pessoas!$D${lin}"}
    lin += 2
    cabecalho(ws_pe, lin, ["Tempo de servidores (custo econômico, não é desembolso)", "Mínimo", "Recomendado (2027)",
                           "Escala (2028)", "Como"])
    lin += 1
    cd = f"{P('cd_horas').f}*{P('semanas_ano').f}*{P('hora_docente').f}"
    pf = f"{P('prefcam_horas').f}*2*{P('hora_tae').f}"
    ws_pe.cell(lin, 1, "Coordenação docente (2 h por semana, doc 04)")
    ws_pe.cell(lin, 2, "=" + cd)
    ws_pe.cell(lin, 3, "=" + cd)
    ws_pe.cell(lin, 4, f"=2*{cd}")
    ws_pe.cell(lin, 5, "R$ 119,73 por hora x 2 h x 52 semanas; no Escala, mais um(a) coordenador(a) no Campus Floresta (premissa)")
    l1 = lin
    lin += 1
    ws_pe.cell(lin, 1, "PREFCAM na revisão de dados (1 h por semestre, doc 04)")
    ws_pe.cell(lin, 2, "=" + pf)
    ws_pe.cell(lin, 3, "=" + pf)
    ws_pe.cell(lin, 4, f"=2*{pf}")
    ws_pe.cell(lin, 5, "R$ 49,67 por hora de TAE x 1 h x 2 semestres; no Escala, também a direção do Campus Floresta")
    lin += 1
    ws_pe.cell(lin, 1, "Total").font = NEG
    for col in "BCD":
        ws_pe[f"{col}{lin}"] = f"={col}{l1}+{col}{l1 + 1}"
    cel_serv = {"minimo": f"Pessoas!$B${lin}", "recomendado": f"Pessoas!$C${lin}", "escala": f"Pessoas!$D${lin}"}
    for row in ws_pe.iter_rows(min_row=l1, max_row=lin, min_col=2, max_col=4):
        for c in row:
            c.number_format = BRL
    ws_pe.freeze_panes = "A4"
    largura(ws_pe, [62, 22, 20, 20, 22, 60])

    # ---- Itens
    cols = ["Cenário (id)", "Categoria", "Item", "Especificação", "Quantidade", "Unidade", "Valor unitário", "Moeda",
            "Câmbio", "IOF", "Valor unitário em R$", "Recorrência", "Meses no ano", "Total no ano 1 em R$", "Pagador",
            "Fonte (id)", "Tipo"]
    cabecalho(ws_i, 1, cols)
    for k, it in enumerate(itens):
        lin = k + 2
        ws_i.cell(lin, 1, it["cen"])
        ws_i.cell(lin, 2, it["cat"])
        ws_i.cell(lin, 3, it["item"])
        ws_i.cell(lin, 4, it["espec"])
        if it["cat"] == "Pessoas e bolsas" and it["qtd"].v > 0:
            ws_i.cell(lin, 5, "=" + cel_bolsistas[it["cen"]])
        else:
            q = it["qtd"]
            ws_i.cell(lin, 5, ("=" + q.f) if not re.fullmatch(r"-?[\d.]+", q.f) else q.v)
        ws_i.cell(lin, 6, it["unid"])
        if it["item"].startswith("Reserva"):
            ws_i.cell(lin, 7, f'=SUMIFS($N:$N,$A:$A,"{it["cen"]}",$L:$L,"única",$B:$B,"Materiais")'
                              f'+SUMIFS($N:$N,$A:$A,"{it["cen"]}",$L:$L,"única",$B:$B,"Equipamentos")')
        else:
            v = it["valor"]
            ws_i.cell(lin, 7, ("=" + v.f) if not re.fullmatch(r"-?[\d.]+", v.f) else v.v)
        ws_i.cell(lin, 8, it["moeda"])
        ws_i.cell(lin, 9, f'=IF(H{lin}="USD",{P("ptax_usd").f},IF(H{lin}="EUR",{P("ptax_eur").f},1))')
        ws_i.cell(lin, 10, f'=IF(H{lin}="BRL",0,IF(O{lin}="UFAC",{P("iof_ufac").f},{P("iof_cartao").f}))')
        ws_i.cell(lin, 11, f"=G{lin}*I{lin}*(1+J{lin})")
        ws_i.cell(lin, 12, it["rec"])
        m = it["meses"]
        ws_i.cell(lin, 13, ("=" + m.f) if not re.fullmatch(r"-?[\d.]+", m.f) else m.v)
        ws_i.cell(lin, 14, f'=IF(L{lin}="mensal",E{lin}*K{lin}*M{lin},E{lin}*K{lin})')
        ws_i.cell(lin, 15, it["pag"])
        ws_i.cell(lin, 16, it["fonte"])
        ws_i.cell(lin, 17, it["tipo"])
        for col in (7, 11, 14):
            ws_i.cell(lin, col).number_format = BRL
        ws_i.cell(lin, 10).number_format = "0.0%"
    ws_i.freeze_panes = "A2"
    ws_i.auto_filter.ref = f"A1:Q{len(itens) + 1}"
    largura(ws_i, [13, 20, 44, 60, 11, 11, 14, 7, 9, 7, 15, 11, 8, 16, 10, 30, 11])

    # ---- Laboratório
    ws_l["A1"] = "Laboratório: o projeto não precisa de laboratório próprio (só a sala compartilhada)"
    ws_l["A1"].font = Font(bold=True, size=13)
    cabecalho(ws_l, 3, ["Item", "Quantidade", "Unidade", "Valor unitário", "Total", "Fonte (id)", "Nota"])
    lin = 4
    for (item, q, un, v, fonte, nota) in lab["linhas"]:
        ws_l.cell(lin, 1, item)
        ws_l.cell(lin, 2, ("=" + q.f) if not re.fullmatch(r"-?[\d.]+", q.f) else q.v)
        ws_l.cell(lin, 3, un)
        ws_l.cell(lin, 4, v.v).number_format = BRL
        ws_l.cell(lin, 5, f"=B{lin}*D{lin}").number_format = BRL
        ws_l.cell(lin, 6, fonte)
        ws_l.cell(lin, 7, nota)
        lin += 1
    ws_l.cell(lin, 1, "Total para montar a bancada compartilhada").font = NEG
    ws_l.cell(lin, 5, f"=SUM(E4:E{lin - 1})").number_format = BRL
    cel_lab_total = f"Laboratorio!$E${lin}"
    lin += 2
    ws_l.cell(lin, 1, "Energia por mês do piloto (kWh): pontos x W x 730 h / 1000")
    ws_l.cell(lin, 5, "=" + lab["kwh"].f)
    lk = lin
    lin += 1
    ws_l.cell(lin, 1, "Custo por mês depois de pronto, tarifa B3 sem tributos")
    ws_l.cell(lin, 5, f"=E{lk}*{P('tarifa_b3').f}").number_format = BRL
    cel_lab_mensal = f"Laboratorio!$E${lin}"
    lin += 1
    ws_l.cell(lin, 1, "Se o campus for grupo A4 verde, fora de ponta (não confirmado)")
    ws_l.cell(lin, 5, f"=E{lk}*{P('tarifa_a4_fp').f}").number_format = BRL
    largura(ws_l, [58, 11, 10, 14, 14, 30, 60])

    # ---- Economia
    ws_e["A1"] = "Quanto economiza por ano (fórmula e premissa em cada linha)"
    ws_e["A1"].font = Font(bold=True, size=13)
    cabecalho(ws_e, 3, ["Item", "Mínimo", "Recomendado (2027)", "Escala (2028)", "Como"])
    lin = 4
    for k, (item, vals, como) in enumerate(eco):
        ws_e.cell(lin, 1, item)
        for cen, _ in CENARIOS:
            if k == 0:
                f = f"={cel_hman[cen]}*{P('hst_min').f}"
            else:
                f = "=" + vals[cen].f
            ws_e[f"{COL[cen]}{lin}"] = f
            ws_e[f"{COL[cen]}{lin}"].number_format = BRL
        ws_e.cell(lin, 5, como)
        lin += 1
    ws_e.cell(lin, 1, "Total por ano").font = NEG
    for cen, _ in CENARIOS:
        ws_e[f"{COL[cen]}{lin}"] = f"=SUM({COL[cen]}4:{COL[cen]}{lin - 1})"
        ws_e[f"{COL[cen]}{lin}"].number_format = BRL
    cel_eco = {cen: f"Economia!${COL[cen]}${lin}" for cen, _ in CENARIOS}
    largura(ws_e, [62, 16, 18, 16, 110])

    # ---- Software
    ws_s["A1"] = "Quanto valeria contratar este software (COCOMO II.2000, fatores nominais)"
    ws_s["A1"].font = Font(bold=True, size=13)
    cabecalho(ws_s, 2, ["Parâmetro", "Fonte", "Valor"])
    linhas_sw = [
        (3, "Linhas de código do app (sem testes nem deploy)", "medir_codigo.py, 06/12/2026 (depois da expansão)", M.SLOC),
        (4, "A", "p37_cocomo_constantes", 2.94),
        (5, "B", "p37_cocomo_constantes", 0.91),
        (6, "Soma dos 5 fatores de escala nominais (3,72 + 3,04 + 4,24 + 3,29 + 4,68)", "p37_cocomo_constantes", 18.97),
        (7, "Horas por pessoa-mês", "p37_cocomo_152h", 152),
        (8, "C", "p37_cocomo_constantes", 3.67),
        (9, "D", "p37_cocomo_constantes", 0.28),
        (10, "E = B + 0,01 x soma dos fatores", "cálculo", "=C5+0.01*C6"),
        (11, "Esforço (pessoas-mês) = A x KSLOC^E", "cálculo", "=C4*(C3/1000)^C10"),
        (12, "Prazo (meses) = C x PM^(D + 0,2 x (E - B))", "cálculo", "=C8*C11^(C9+0.2*(C10-C5))"),
        (13, "Horas = PM x 152", "cálculo", "=C11*C7"),
        (14, "Valor mínimo (R$ 150,00 por hora)", "contrato_hst_agil_mgi_2026", f"=C13*{P('hst_min').f}"),
        (15, "Valor máximo (R$ 180,00 por hora)", "contrato_hst_manutencao_ufmg_2026", f"=C13*{P('hst_max').f}"),
    ]
    for lin, nome, fonte, val in linhas_sw:
        ws_s.cell(lin, 1, nome)
        ws_s.cell(lin, 2, fonte)
        ws_s.cell(lin, 3, val)
    ws_s["C14"].number_format = BRL
    ws_s["C15"].number_format = BRL
    largura(ws_s, [70, 36, 18])

    # ---- Fontes
    cabecalho(ws_f, 1, ["Nº", "Id", "Título", "URL", "Acesso", "Trecho literal", "Tipo"])
    for k, (n, r) in enumerate(refs_usadas):
        lin = k + 2
        ws_f.cell(lin, 1, n)
        ws_f.cell(lin, 2, r["id"])
        ws_f.cell(lin, 3, r.get("fonte") or r.get("descricao"))
        ws_f.cell(lin, 4, r.get("url"))
        ws_f.cell(lin, 5, r.get("acesso"))
        ws_f.cell(lin, 6, (r.get("trecho") or "")[:3000])
        ws_f.cell(lin, 7, r.get("tipo_fonte"))
    ws_f.freeze_panes = "A2"
    largura(ws_f, [5, 32, 50, 60, 22, 90, 16])

    # ---- Comparação com outubro
    cabecalho(ws_c, 1, ["Item", "Outubro (doc 05)", "Agora (05/12/2026)", "O que mudou e por quê"])
    for k, linha in enumerate(comparacao):
        for j, v in enumerate(linha, start=1):
            ws_c.cell(k + 2, j, v)
    ws_c.freeze_panes = "A2"
    largura(ws_c, [40, 34, 40, 90])

    # ---- Servidores
    cabecalho(ws_v, 1, ["Opção", "Configuração", "Preço publicado", "R$ por mês (US$ x PTAX x 1,035 no cartão da liga)",
                        "Fonte (id)", "Nota"])
    for k, (nome, conf, preco, v, fonte, nota) in enumerate(serv):
        lin = k + 2
        ws_v.cell(lin, 1, nome)
        ws_v.cell(lin, 2, conf)
        ws_v.cell(lin, 3, preco)
        ws_v.cell(lin, 4, ("=" + v.f) if not re.fullmatch(r"-?[\d.]+", v.f) else v.v).number_format = BRL
        ws_v.cell(lin, 5, fonte)
        ws_v.cell(lin, 6, nota)
    largura(ws_v, [40, 44, 22, 22, 26, 60])

    # ---- Resumo
    ws_r["A1"] = "3.7 Mapeamento Inteligente do Campus: resumo de custos"
    ws_r["A1"].font = Font(bold=True, size=14)
    ws_r["A2"] = ("Como usar: mude valores só na aba Premissas (ou o valor unitário de um item na aba Itens). Tudo aqui "
                  "são fórmulas (SUMIFS sobre Itens). Preços de 05/12/2026 (os da expansão, de 06/12/2026; os da rodada 4, de "
                  "08/12/2026); US$ 1 = R$ 5,6645. "
                  "As linhas do cenário 'opcional' (foto aérea por drone e fundo verde do guia 3D) ficam fora dos totais.")
    ws_r["A2"].alignment = Alignment(wrap_text=True)
    ws_r.merge_cells("A2:D2")
    ws_r.row_dimensions[2].height = 45
    ws_r["A3"] = "id do cenário"
    for cen, _ in CENARIOS:
        ws_r[f"{COL[cen]}3"] = cen
    cabecalho(ws_r, 4, ["Linha"] + [n for _, n in CENARIOS])
    linhas = [
        (5, "Implantação (uma vez)", lambda c: f'=SUMIFS(Itens!$N:$N,Itens!$A:$A,{c}$3,Itens!$L:$L,"única")'),
        (6, "Custo por mês (média do ano, bolsas incluídas)", lambda c: f"={c}7/12"),
        (7, "Custo por ano (recorrente, bolsas incluídas)", lambda c: f'=SUMIFS(Itens!$N:$N,Itens!$A:$A,{c}$3,Itens!$L:$L,"<>única")'),
        (8, "Bolsas por ano", lambda c: f'=SUMIFS(Itens!$N:$N,Itens!$A:$A,{c}$3,Itens!$B:$B,"Pessoas e bolsas")'),
        (9, "Número de bolsistas", None),
        (10, "Total do primeiro ano", lambda c: f"={c}5+{c}7"),
        (11, "Tempo de servidores (custo econômico, não é desembolso)", None),
        (12, "Economia por ano", None),
    ]
    for lin, rot, fn in linhas:
        ws_r.cell(lin, 1, rot)
        for cen, _ in CENARIOS:
            c = COL[cen]
            if lin == 9:
                f = "=" + cel_bolsistas[cen]
            elif lin == 11:
                f = "=" + cel_serv[cen]
            elif lin == 12:
                f = "=" + cel_eco[cen]
            else:
                f = fn(c)
            ws_r[f"{c}{lin}"] = f
            ws_r[f"{c}{lin}"].number_format = "0" if lin == 9 else BRL
    ws_r["A10"].font = NEG
    ws_r["A14"] = "Laboratório (bancada compartilhada, se fosse preciso montar)"
    ws_r["B14"] = "=" + cel_lab_total
    ws_r["B14"].number_format = BRL
    ws_r["A15"] = "Custo por mês da bancada depois de pronta (energia do piloto)"
    ws_r["B15"] = "=" + cel_lab_mensal
    ws_r["B15"].number_format = BRL
    ws_r["A16"] = "Valor do software (COCOMO II): mínimo e máximo"
    ws_r["B16"] = "=Software!C14"
    ws_r["C16"] = "=Software!C15"
    ws_r["B16"].number_format = BRL
    ws_r["C16"].number_format = BRL
    ws_r.freeze_panes = "A5"
    largura(ws_r, [60, 18, 22, 18])
    wb.save(CUSTOS / "planilha_custos.xlsx")
    celulas = [f"Resumo!{COL[c]}{l}" for l in range(5, 13) for c, _ in CENARIOS] + ["Resumo!B14", "Resumo!B15", "Resumo!B16", "Resumo!C16"]
    (FONTE / "celulas_resumo.json").write_text(json.dumps(celulas), encoding="utf-8")
    return celulas


# ---------------------------------------------------------------- principal
def main():
    proj, comuns, copia = carregar_refs()
    pes = M.pessoas()
    itens = M.itens(pes)
    eco, calouros_h, hora_est = M.economia(pes)
    lab = M.laboratorio()
    sw = M.software()
    serv = M.servidores()

    tot = {}
    for cen, nome in CENARIOS:
        imp = sum(M.total_item(i)[1].v for i in itens if i["cen"] == cen and i["rec"] == "única")
        an = sum(M.total_item(i)[1].v for i in itens if i["cen"] == cen and i["rec"] != "única")
        bol = sum(M.total_item(i)[1].v for i in itens if i["cen"] == cen and i["cat"] == "Pessoas e bolsas")
        eco_c = sum(v[cen].v for _, v, _ in eco)
        tot[cen] = {"implantacao": r2(imp), "anual": r2(an), "mensal": r2(an / 12), "bolsas_ano": r2(bol),
                    "bolsistas": int(round(pes["bolsistas"][cen].v)), "primeiro_ano": r2(imp + an),
                    "servidores": r2(pes["servidores"][cen].v), "economia": r2(eco_c)}

    ctx = dict(M=M, P=P, X=X, pes=pes, itens=itens, eco=eco, lab=lab, sw=sw, serv=serv, tot=tot, proj=proj, comuns=comuns,
               calouros_h=calouros_h, hora_est=hora_est, brl=brl, num=num, CENARIOS=CENARIOS, r2=r2)
    md, ids_citados, comparacao = T.custos_md(ctx)

    # referências citadas (numeradas pela primeira aparição)
    todas = {**comuns, **proj}
    usadas = []
    vistos = set()
    for rid in ids_citados:
        if rid in todas and rid not in vistos:
            vistos.add(rid)
            usadas.append(todas[rid])
    numeradas = [(k + 1, r) for k, r in enumerate(usadas)]
    md = md.replace("{{FONTES}}", T.lista_fontes(numeradas))
    (CUSTOS / "CUSTOS.md").write_text(md, encoding="utf-8")
    copia.write_text(json.dumps({"nota": "Cópia das referências comuns (custos_ref/referencias.json) citadas pelo projeto 3.7, para o script rodar sem a pasta de trabalho.",
                                 "referencias": [r for r in usadas if r["id"] in comuns]}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    celulas = montar_planilha(itens, pes, eco, lab, sw, serv, numeradas, comparacao)

    agora = dt.datetime.now(ACRE).replace(microsecond=0).isoformat()
    resumo = T.resumo_json(ctx, agora)
    (CUSTOS / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf-8")
    esperado = {}
    for cen, _ in CENARIOS:
        c = COL[cen]
        t = tot[cen]
        for lin, chave in [(5, "implantacao"), (6, "mensal"), (7, "anual"), (8, "bolsas_ano"), (9, "bolsistas"),
                           (10, "primeiro_ano"), (11, "servidores"), (12, "economia")]:
            esperado[f"Resumo!{c}{lin}"] = t[chave]
    esperado["Resumo!B14"] = r2(lab["total"].v)
    esperado["Resumo!B15"] = r2(lab["mensal_b3"].v)
    esperado["Resumo!B16"] = r2(sw["vmin"].v)
    esperado["Resumo!C16"] = r2(sw["vmax"].v)
    (FONTE / "esperado_resumo.json").write_text(json.dumps(esperado, indent=1), encoding="utf-8")
    for cen, nome in CENARIOS:
        t = tot[cen]
        print(f"{nome:20s} implantação {brl(t['implantacao']):>14} | mês {brl(t['mensal']):>12} | ano {brl(t['anual']):>13} | "
              f"bolsas {brl(t['bolsas_ano']):>12} ({t['bolsistas']}) | 1º ano {brl(t['primeiro_ano']):>13} | "
              f"servidores {brl(t['servidores'])} | economia {brl(t['economia'])}")
    print("laboratório", brl(lab["total"].v), "por mês", brl(lab["mensal_b3"].v), "| software", brl(sw["vmin"].v), "a", brl(sw["vmax"].v))
    print(len(itens), "itens;", len(numeradas), "fontes citadas;", "células do Resumo:", ",".join(celulas))


if __name__ == "__main__":
    main()
