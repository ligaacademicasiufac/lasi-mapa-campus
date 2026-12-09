"""Textos de CUSTOS.md e de resumo.json do projeto 3.7. Os números vêm sempre do modelo (modelo.py)."""
from __future__ import annotations

import re

URL_PIBIT = ("https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-iniciacao-cientifica-"
             "desenvolvimento-tecnologico-e-inovacao-2026-2027/edital-propeg-n-14_2026-pibit.pdf")
URL_PIBIC = ("https://www3.ufac.br/propeg/2026/edital-propeg-no-12-2026-pibic-programa-institucional-de-iniciacao-cientifica-"
             "2026-2027/edital-propeg-n-12_2026-pibic.pdf")
URL_PROEX01 = "https://www3.ufac.br/proex/2026/edital-daex-proex-no-01-2026-apoio-a-realizacao-de-acoes-de-extensao-fluxo-continuo"
URL_PROEX11 = "https://www3.ufac.br/proex/2026/edital-daex-proex-no-11-2026-apoio-para-apresentacao-de-trabalhos-em-eventos"
URL_PROEX14 = "https://www3.ufac.br/proex/2026/edital-daex-proex-n-o-14-2026-acoes-regionais-de-extensao-universitaria/edital-regional.pdf"
URL_CAPDA = "https://www.gov.br/suframa/pt-br/assuntos/pdi/capda/credenciadas/icts"


def _tab(cab, linhas):
    s = "| " + " | ".join(cab) + " |\n|" + "|".join("---" for _ in cab) + "|\n"
    for l in linhas:
        s += "| " + " | ".join(str(c) for c in l) + " |\n"
    return s


def _qtd(v):
    return f"{v:,.2f}".rstrip("0").rstrip(",").replace(",", "X").replace(".", ",").replace("X", ".") if v != int(v) else \
        f"{int(v):,}".replace(",", ".")


def _q(v):
    v = float(v)
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}".replace(",", ".")
    return f"{v:.2f}".replace(".", ",")


PLURAL = {"adesivo": "adesivos", "placa": "placas", "cartaz": "cartazes", "trena": "trenas", "sensor": "sensores",
          "fonte": "fontes", "pessoa": "pessoas", "estudante": "estudantes", "bolsista": "bolsistas", "banner": "banners",
          "mês": "meses", "ano": "anos", "kit": "kits", "evento": "eventos", "turma": "turmas", "pacote": "pacotes",
          "drone": "drones", "levantamento": "levantamentos"}
# trabalho de campo da expansão no exemplo da seção 5 (premissa da integração): 18 andares de planta x 3,25 h, vagas e
# laboratórios 5,5 h (notas do pacote A) e 10 histórias x 2,5 h
EXTRA_EXPANSAO_H = 18 * 3.25 + 5.5 + 10 * 2.5


def _bolsistas(horas_ano):
    import math
    return math.ceil(round(horas_ano / 52 / 12, 9))


ITENS_EXPANSAO = ("Placas 3D", "Energia da impressão das placas 3D", "Reposição de placas 3D", "Volume extra para os arquivos enviados",
                  "Cópia dos arquivos enviados fora da máquina")


def custo_expansao(ctx, cen):
    """Primeiro ano dos itens da expansão num cenário, com os 10% de reserva sobre as compras de implantação deles."""
    M, P = ctx["M"], ctx["P"]
    itens = [i for i in ctx["itens"] if i["cen"] == cen and i["item"].startswith(ITENS_EXPANSAO)]
    total = sum(M.total_item(i)[1].v for i in itens)
    compras = sum(M.total_item(i)[1].v for i in itens if i["rec"] == "única" and i["cat"] in ("Materiais", "Equipamentos"))
    return total + compras * P("reserva").v


def placas_3d_md(ctx):
    """Parágrafo da placa 3D (seção 3), com os números do modelo."""
    M, P, brl, num = ctx["M"], ctx["P"], ctx["brl"], ctx["num"]
    mat, ene = M.material_placa3d().v, M.energia_placa3d().v
    n_rec = P("qr_ccet").v
    n_esc = P("salas_nurca").v - P("salas_ccet_nurca").v
    h = P("placa3d_h").v
    return (f"**Placas 3D com QR, Braille e letras em relevo (expansão).** O MVP gera a placa de cada QR code em STL "
            f"(`placa3d.py`) para o makerspace (projeto 3.5) imprimir. Com as opções padrão (módulo de 2 mm, letras de 15 mm, "
            f"dois furos), a placa das salas do CCET tem 93 x 132 mm e no máximo {num(P('placa3d_g').v, 1)} g de PLA. Pela "
            f"regra do makerspace (função `custo_uso` do projeto 3.5: gramas x preço do kg, mais potência x horas x tarifa), "
            f"cada placa gasta {brl(mat)} de filamento (R$ 111,00 o kg, `p37_pla_mediana`) e {brl(ene)} de energia "
            f"({num(h, 1)} h a 150 W, `p37_a1mini_potencia`, na tarifa B3 sem tributos): {brl(mat + ene)} por placa, menos "
            f"que o adesivo de vinil do Mínimo (R$ 4,25). O limite é o tempo de impressora: as {num(n_rec)} placas do CCET "
            f"(Recomendado) tomam {num(n_rec * h)} h e as {num(n_esc)} das demais salas do NURCA (Escala) {num(n_esc * h, 1)} h; "
            f"por isso as 300 portas novas do Escala ficam com a placa de PVC ({num(300 * h)} h de impressora). A placa 3D vai "
            f"ao lado da placa de PVC: a de PVC é lida de longe, e a tátil fica na faixa de 1,20 m a 1,60 m do piso (NBR "
            f"9050). Se a equipe preferir só a placa 3D nas portas do CCET, a placa de PVC delas sai e a implantação do "
            f"Recomendado cai {brl(n_rec * 10.99 * 1.1)} (com a reserva). Onde bate sol ou chuva, o PETG aguenta mais e custa "
            f"R$ 99,89 o kg (`p37_petg_mediana`, mediana de 3 lojas, a mesma do projeto 3.5). A tela da placa no app mostra "
            f"só o filamento, a R$ 113,90 o kg (uma loja, 06/12/2026); o fatiador dá a massa e o tempo reais.\n\n")


def foto_aerea_md(ctx):
    """Seção 4.6: imagem aérea (de graça, do satélite) e as opções fora dos totais (drone e fundo verde do guia 3D)."""
    M, P, brl, num = ctx["M"], ctx["P"], ctx["brl"], ctx["num"]
    s = ("### 4.6 Imagem aérea e opções fora dos totais\n\n"
         "**Imagem aérea (rodada 4, 07/12/2026).** A camada \"Vista aérea\" do mapa 3D usa uma cena do satélite CBERS-4A "
         "(câmera WPM, produto fundido de 2 m por pixel, 06/07/2025), publicada pelo INPE no Brazil Data Cube com licença "
         "CC BY 4.0 (`p37_cbers4a_inpe_bdc`): custo zero, com o crédito do INPE no canto do mapa. O recorte do campus fica "
         "guardado no app; nada é baixado de fora. Antes dela, o OpenAerialMap não tinha imagem do campus, a Esri pede conta "
         "e proíbe guardar a imagem e o Sentinel-2 tem 10 m por pixel.\n\n"
         "**Opções.** Para mais detalhe que 2 m (telhados, calçadas, vagas), há três caminhos de foto aérea; nenhum entra nos "
         "totais dos cenários. O doc 10 (seção 2) só admite drone se a base estiver muito ruim, com autorização da PREFCAM "
         "e da segurança e as regras da ANAC (cadastro no SISANT, RBAC-E nº 94) e do DECEA (SARPAS); o equipamento precisa "
         "ser homologado pela ANATEL. A área do campus é de "
         f"{num(P('campus_km2').v, 2)} km² (relação 9579465 do OSM). O guia 3D pelo QR (rodada 4) pode mostrar o vídeo de "
         "uma pessoa gravado com fundo verde: o fundo também fica como opção, porque uma parede lisa pintada de verde serve.\n\n")
    cab = ["Item", "Especificação", "Quantidade", "Valor unitário", "Recorrência", "Total", "Pagador", "Fonte"]
    s += _tab(cab, tabela_itens(ctx, "opcional", "única"))
    s += ("\nO preço do aerolevantamento vem de uma compra só (Prefeitura de Ibiam/SC, abril de 2026: 1,47 km² com o "
          "processamento): no último ano o serviço de aerofotogrametria do catálogo federal (item 930) teve 4 compras e as "
          "outras três têm outro escopo (`p37_aerofotogrametria_ibiam_2026`). O drone é a mediana de 13 compras de "
          "universidades e institutos federais do último ano (`p37_drone_20mp_mediana`); o processamento das fotos em "
          "ortomosaico pode ser feito com software livre (OpenDroneMap), e os tiles servidos pelo próprio app "
          "(`ORTOFOTO_URL=/tiles/{z}/{x}/{y}.png`, PRODUCAO.md, seção 11.8). Antes de comprar, um parceiro com drone sai mais "
          "barato: em 26/11/2026 uma secretaria do Estado do Acre comprou 4 drones de asa fixa para mapeamento "
          "(`p37_drone_seict_ac_2026`). O fundo verde tem o preço de uma loja só (`p37_fundo_chroma_key`, 08/12/2026), a "
          "cotar no Compras.gov.br antes de comprar; gravar e transcrever um vídeo de 90 s leva cerca de 1 hora da equipe "
          "(premissa do pacote do guia 3D, a conferir no primeiro).\n")
    return s


def qtd_unid(v, unid):
    if unid == "fração":
        return f"{_q(v * 100)}%"
    return f"{_q(v)} {unid if abs(v - 1) < 1e-9 else PLURAL.get(unid, unid)}"


def fonte_md(f):
    if f == "premissa":
        return "premissa da equipe LASI"
    return f"`{f}`" if re.fullmatch(r"[a-z0-9_]+", f) else f


def tabela_itens(ctx, cen, rec, cats=None, mostrar_zero=True):
    M, brl = ctx["M"], ctx["brl"]
    lin = []
    for i in ctx["itens"]:
        if i["cen"] != cen or (rec == "única") != (i["rec"] == "única"):
            continue
        if cats and i["cat"] not in cats:
            continue
        unit, total = M.total_item(i)
        if not mostrar_zero and total.v == 0:
            continue
        rec_txt = i["rec"] if i["rec"] != "mensal" else f"mensal, {_q(i['meses'].v)} meses"
        lin.append([i["item"], i["espec"], qtd_unid(i["qtd"].v, i["unid"]), brl(unit.v), rec_txt, brl(total.v), i["pag"],
                    fonte_md(i["fonte"])])
    return lin


def custos_md(ctx):
    M, P, brl, num, tot, pes, eco, lab, sw = (ctx[k] for k in ("M", "P", "brl", "num", "tot", "pes", "eco", "lab", "sw"))
    mi, re_, es = tot["minimo"], tot["recomendado"], tot["escala"]
    hora_est = ctx["hora_est"].v
    s = []
    s.append("# Custos do Mapa do Campus (projeto 3.7)\n")
    s.append("LASI · UFAC · projeto 3.7, Mapeamento Inteligente do Campus. Preços consultados em 05/12/2026; os da expansão "
             "pedida pela equipe LASI (placa 3D, arquivos enviados e foto aérea), em 06/12/2026; os da rodada 4 (imagem "
             "aérea do satélite e fundo verde do guia 3D), em 08/12/2026 (horário do "
             "Acre). Dólar a R$ 5,6645, média da PTAX de novembro/2026 (`ptax_usd_media_202611`). Todas as contas estão "
             "na planilha [planilha_custos.xlsx](planilha_custos.xlsx), com fórmulas; as referências, com o trecho "
             "literal de cada fonte, estão em [fontes_projeto.json](fontes_projeto.json) e na base comum da LASI. A "
             "lista numerada de fontes está na seção 11.\n")
    # 1
    s.append("## 1. Resumo\n")
    s.append(_tab(["Linha", "Mínimo", "Recomendado (2027)", "Escala (2028)"], [
        ["Implantação (uma vez)", brl(mi["implantacao"]), brl(re_["implantacao"]), brl(es["implantacao"])],
        ["Custo por mês (média do ano, bolsas incluídas)", brl(mi["mensal"]), brl(re_["mensal"]), brl(es["mensal"])],
        ["Custo por ano (recorrente, bolsas incluídas)", brl(mi["anual"]), brl(re_["anual"]), brl(es["anual"])],
        ["Bolsas por ano (bolsistas)", f"{brl(mi['bolsas_ano'])} (0)", f"{brl(re_['bolsas_ano'])} ({re_['bolsistas']})",
         f"{brl(es['bolsas_ano'])} ({es['bolsistas']})"],
        ["**Total do primeiro ano**", f"**{brl(mi['primeiro_ano'])}**", f"**{brl(re_['primeiro_ano'])}**", f"**{brl(es['primeiro_ano'])}**"],
        ["Tempo de servidores (custo econômico, não é desembolso)", brl(mi["servidores"]), brl(re_["servidores"]), brl(es["servidores"])],
        ["Economia por ano", brl(mi["economia"]), brl(re_["economia"]), brl(es["economia"])],
    ]))
    s.append(f"\nO Escala mostra só o que se gasta em 2028, com o Recomendado já feito em 2027. \"Custo por mês\" é o "
             f"gasto recorrente do ano dividido por 12.\n\n"
             f"O dinheiro do projeto compra três coisas: as placas com QR code nas portas, o kit do piloto de ocupação "
             f"(contadores ESP32 com sensores) e os eventos (lanche dos mapathons e a apresentação em evento nacional). "
             f"A expansão pedida pela equipe em 05/12/2026 acrescenta pouco: filamento e energia das placas 3D com Braille "
             f"e o espaço dos arquivos enviados, {brl(custo_expansao(ctx, 'recomendado'))} no primeiro ano do Recomendado e "
             f"{brl(custo_expansao(ctx, 'escala'))} no Escala, com a reserva. A rodada 4 (07/12/2026) não compra nada: a imagem "
             f"aérea do mapa 3D vem de graça do satélite CBERS-4A (INPE, CC BY 4.0), e as fotos das ocorrências e os vídeos do "
             f"guia 3D cabem no volume previsto, com a cópia fora da máquina subindo de 1 para 2 GiB; a foto aérea por drone e "
             f"o fundo verde do guia ficam como opção, fora dos totais (seção 4.6). "
             f"A bolsa PIBIT de R$ 700,00 por mês é {round(re_['bolsas_ano'] / re_['primeiro_ano'] * 100)}% do primeiro ano "
             f"do Recomendado; o servidor custa {brl(P('vm_compartilhada').v / 7)} por mês na máquina dividida pelos 7 MVPs. "
             f"O jeito mais barato de começar é o Mínimo: VM do NTI, voluntários com horas de extensão, adesivos em vez de "
             f"placas e o Wi-Fi do NTI no lugar dos sensores, por {brl(mi['primeiro_ano'])} no primeiro ano. O software já "
             f"existe: contratar uma empresa para fazê-lo custaria de {brl(sw['vmin'].v)} a {brl(sw['vmax'].v)} (seção 7).\n")
    # 2
    s.append("## 2. O que já existe e o que falta para ir ao ar\n")
    s.append("**Já existe.** O MVP é um app web completo (Flask, SQLite, Leaflet e MapLibre sobre o OpenStreetMap), não um "
             "protótipo: mapa e busca, página de cada prédio e sala, QR codes, \"Informar erro\", rota a pé com opção sem escadas, "
             "levantamento em campo no celular, ocupação planejada a partir do PDF do NURCA, piloto de ocupação com "
             "travas de LGPD, indicadores K1 a K12, contas com papéis, backups e rotinas. A expansão pedida pela equipe LASI "
             "em 05/12/2026 acrescentou a vista 3D só do campus, estacionamentos, pesquisa e pontos do campus, as plantas "
             "internas com a rota até a sala e o guia com câmera, as histórias dos lugares, a placa 3D do QR code com Braille "
             "e o patrimônio por sala. Na matriz de conformidade (CONFORMIDADE.md), 200 das 246 linhas (182 dos documentos e "
             "64 da expansão) estão em \"Atende\" e 14 em \"Atende (por importação)\". O PRODUCAO.md traz as medições: 81 MB "
             "de memória, rotas mais pesadas com 160 ms no p95 com 10 pedidos simultâneos e banco que cresce menos de 15 MB "
             "por ano. Por isso o servidor pode ser pequeno.\n\n"
             "**Falta para ir ao ar** (nenhum item é de programação):\n\n"
             "- NTI: subdomínio ufac.br e VM, ou a máquina compartilhada da LASI; SMTP institucional. O `BASE_URL` "
             "definitivo vai dentro dos QR codes: precisa ser definido antes de imprimir as placas.\n"
             "- PREFCAM: aprovar o dicionário de dados, autorizar os QR codes nas portas e mandar a lista oficial de blocos "
             "(K1). Segurança do campus: validar a lista de exclusões.\n"
             "- Equipe: levantamento em campo das salas (K2 começa em 0 de 95) e mapathons para os blocos sem prédio.\n"
             "- Piloto em tempo real: RIPD aprovado (coordenação e Procuradoria) e o contador instalado ou o Wi-Fi do NTI.\n"
             "- Lançamento (2027.2): tiles próprios ou do NTI, porque o servidor público do OSM não garante serviço para "
             "tráfego alto (seção 4.3).\n"
             "- Expansão: HTTPS no endereço público (o celular só libera câmera, GPS, bússola e microfone em contexto seguro), "
             "levantamento das plantas internas e das vagas, conferência do Braille da primeira placa e o CSV do sistema de "
             "patrimônio da UFAC.\n\n"
             "**O mapa oficial da UFAC.** A UFAC já tem um mapa interativo em sistemas.ufac.br/mapa "
             "(`ufac_mapa_campus_existente`), com cerca de 69 pontos sobre a API do Google Maps (doc 01). O MVP não o "
             "substitui à força: ele acrescenta o que o mapa oficial não tem (salas com capacidade, recursos e "
             "acessibilidade, QR code na porta, canal de correção, rota a pé, ocupação planejada e dados abertos para "
             "baixar) e usa o mapa oficial como fonte (pela cópia do Internet Archive, porque o robots.txt de "
             "sistemas.ufac.br proíbe robôs). Os dois podem conviver: o NTI pode pôr no mapa oficial um link \"ver salas\" "
             "para a página do bloco no MVP, e o MVP já guarda o nome e o código de cada ponto do mapa oficial.\n")
    # 3
    s.append("## 3. Implantação\n")
    s.append("Itens comprados uma vez. Preços de compras públicas do último ano (mediana, IN SEGES/ME nº 65/2021, art. 5º "
             "e 6º) ou de 3 lojas; a coluna Fonte traz o id da referência.\n")
    cab = ["Item", "Especificação", "Quantidade", "Valor unitário", "Recorrência", "Total", "Pagador", "Fonte"]
    for cen, nome in ctx["CENARIOS"]:
        s.append(f"\n**{nome}**: {brl(tot[cen]['implantacao'])}\n\n")
        s.append(_tab(cab, tabela_itens(ctx, cen, "única", mostrar_zero=(cen == "minimo"))))
    s.append("\nPor que placa de PVC e não adesivo ou acrílico: a placa de PVC 15 x 20 cm com proteção contra intempéries "
             "(`p37_placa_pvc_15x20`, R$ 10,99, mediana de 22 compras) aguenta melhor a porta e a limpeza do que o "
             "adesivo de vinil 14 x 12 cm (`p37_adesivo_vinil_14x12`, R$ 4,25, mediana de 12 compras de até 1.000 "
             "unidades), que fica no Mínimo. Placas de acrílico 30 x 20 cm saíram por R$ 24,38 (mediana de 10 compras, "
             "item 628079 do catálogo): o dobro, sem ganho para um QR.\n\n"
             + placas_3d_md(ctx) +
             "**Celulares e tablets.** Nenhum é comprado: os documentos do projeto não pedem. O guia com câmera roda no "
             "celular de quem visita o campus, e o editor de plantas, o gravador das histórias e a conferência do "
             "patrimônio rodam no navegador dos celulares da equipe e de quem cuida do patrimônio. O guia precisa de GPS e "
             "bússola e o gravador, de microfone, que os celulares comuns têm. O Mínimo já conta com os celulares da equipe "
             "no kit de campo.\n\n"
             "O kit do piloto segue o doc 10, seção 7: o ESP32 com PIR diz se o espaço está ocupado (opção B) e o ToF na "
             "porta conta entradas e saídas (opção C). Se o NTI exportar a contagem do Wi-Fi (opção A, a preferida do "
             "doc 10), o kit não é comprado e a implantação do Recomendado cai "
             f"{brl(sum(ctx['M'].total_item(i)[1].v for i in ctx['itens'] if i['cen'] == 'recomendado' and i['cat'] == 'Equipamentos' and 'Trena' not in i['item']) * 1.1)} "
             "(com a reserva). Procuramos também um contador comercial de pessoas: a página da Rubix não existe mais, os "
             "anúncios do Mercado Livre e da Amazon não mostram preço sem JavaScript e o catálogo de compras públicas não "
             "tem esse item; por isso ele ficou de fora.\n")
    # 4
    s.append("## 4. Operação por mês e por ano\n")
    s.append("### 4.1 Gastos recorrentes por cenário\n")
    cab2 = ["Item", "Especificação", "Quantidade", "Valor unitário", "Recorrência", "Total no ano", "Pagador", "Fonte"]
    for cen, nome in ctx["CENARIOS"]:
        s.append(f"\n**{nome}**: {brl(tot[cen]['anual'])} por ano\n\n")
        s.append(_tab(cab2, tabela_itens(ctx, cen, "recorrente")))
    s.append("\nItens de valor zero continuam na tabela para mostrar quem cuida deles. O e-mail das rotinas usa a conta "
             "Google institucional da UFAC (`ufac_email_google`, precisa do NTI); sem ela, o Brevo gratuito manda 300 "
             "e-mails por dia (`brevo_free_emails_dia`), muito acima do que o app envia (cerca de 1.000 por ano, "
             "PRODUCAO.md §9). O GitHub Education dá o plano Team de graça se a LASI precisar (`github_education_team`).\n")
    s.append("### 4.2 Servidor\n")
    s.append("O PRODUCAO.md (seções 3 e 9) mediu o app com 81 MB de memória e recomenda 1 vCPU, 1 GB de RAM (2 GB se "
             "dividir a máquina) e 10 GB de disco. Opções, convertidas com a PTAX de novembro e IOF de 3,5% quando a "
             "liga paga com cartão (`iof_cartao_internacional`); se a UFAC pagar com o cartão institucional, o IOF é zero "
             "(`iof_cartao_orgao_publico`):\n\n")
    s.append(_tab(["Opção", "Configuração", "Preço publicado", "R$ por mês", "Fonte", "Nota"],
                  [[n, c, p, brl(v.v), fonte_md(f), nota]
                   for n, c, p, v, f, nota in ctx["serv"]]))
    s.append(f"\n**Opção compartilhada (a mesma nos 7 documentos).** Os 7 MVPs cabem numa Magalu Cloud BV2-4-10 "
             f"(`magalu_bv2_4_10_se1`, R$ 82,99 por mês): somam cerca de 2 GB de memória no pico. A parte de cada projeto "
             f"é R$ 82,99 / 7 = **{brl(82.99 / 7)} por mês**. É o servidor do Recomendado. No Escala, com a API para o "
             f"Portal 3.4, tiles próprios e dois campi, o Mapa passa para uma BV1-2-10 só dele (`magalu_bv1_2_10_se1`, "
             f"R$ 44,99). No Mínimo, a VM do NTI não custa nada para a liga; a Oracle Always Free também é R$ 0 "
             f"(`oci_always_free_a1`), mas pode recuperar instâncias ociosas.\n\n"
             f"Backups: 14 cópias diárias somam menos de 250 MB (PRODUCAO.md §9). No armazenamento de objetos da Magalu "
             f"(`magalu_object_storage_se1`, R$ 0,10 por GiB-mês) isso dá {brl(0.25 * 0.10)} por mês. Domínio: o "
             f"subdomínio ufac.br do NTI é R$ 0; um .br custa R$ 40,00 por ano (`registrobr_dominio_ano`). TLS pelo "
             f"Let's Encrypt, R$ 0 (`letsencrypt_certificado`). Monitor de /saude no UptimeRobot gratuito "
             f"(`uptimerobot_free`).\n\n"
             f"**Arquivos enviados (expansão).** Gravações, fotos e termos das histórias, fotos dos pontos e dos bens e os "
             f"fundos das plantas ficam no disco do servidor e entram no backup, em cópia incremental (PRODUCAO.md, seção "
             f"11.2): cerca de {num(P('arquivos_gib').v, 0)} GiB em 2027 (premissa da integração), o dobro com a cópia "
             f"local. Como o disco de 10 GB da máquina compartilhada é dos 7 MVPs, o Recomendado acrescenta um volume de "
             f"{num(P('volume_gib').v, 0)} GiB (Magalu Cloud Block Storage NVMe 1K, R$ 0,58 por GiB-mês, "
             f"`p37_magalu_block_nvme1k_se1`, consulta de 06/12/2026): {brl(P('volume_gib').v * P('volume_preco').v)} por "
             f"mês. A cópia fora da máquina vai para o armazenamento de objetos: {brl(P('arquivos_gib').v * P('backup_preco').v)} "
             f"por mês ({brl(2 * P('arquivos_gib').v * P('backup_preco').v)} no Escala, com dois campi). No Mínimo, os "
             f"arquivos ficam no disco da VM e no armazenamento de backups do NTI (R$ 0).\n")
    s.append("### 4.3 Tiles do mapa: servidor público do OSM ou tiles próprios\n")
    s.append("O fundo do mapa (as imagens quadradas, os tiles) vem hoje de tile.openstreetmap.org. A política de uso da "
             "OSMF (`p37_osm_politica_tiles`) aceita o uso normal com atribuição, User-Agent identificado e cache, mas "
             "proíbe baixar tiles em massa ou oferecer pré-carga, diz que não há garantia de serviço e que pode bloquear "
             "sem aviso quem degradar o serviço. Para o lançamento na recepção de 2027.2, o PRODUCAO.md (seção 8) já pede "
             "tiles próprios ou do NTI.\n\n")
    s.append(_tab(["Opção", "Custo", "Fonte", "Como funciona"],
                  [[a, b, f"`{c}`", d] for a, b, c, d in M.TILES]))
    s.append("\nO custo de tiles próprios é de horas da F2, não de dinheiro: o recorte do campus é pequeno perto dos 10 GB "
             "do servidor. Não medimos o tamanho do arquivo de tiles do campus; quando a F2 gerar o arquivo, o valor real "
             "entra no PRODUCAO.md.\n")
    s.append("### 4.4 Energia\n")
    kwh = lab["kwh"].v
    s.append(f"O servidor na nuvem já inclui a energia. O que consome energia da UFAC é o piloto: 6 contadores ESP32 "
             f"ligados 24 horas. No pior caso (Wi-Fi transmitindo o tempo todo, 240 mA a 3,3 V pela folha de dados da "
             f"Espressif, `p37_esp32_corrente`) cada um gasta 0,792 W; os 6 somam {num(kwh, 2)} kWh por mês. Na tarifa "
             f"B3 da Energisa Acre sem tributos, R$ 829,71 por MWh (`energisa_b3_tusd_2026` e `energisa_b3_te_2026`), "
             f"isso dá {brl(lab['mensal_b3'].v)} por mês. O campus provavelmente é do grupo A (A4 verde fora de ponta, "
             f"R$ 269,33 por MWh, `energisa_a4_verde_fponta_tusd_2026` e `energisa_a4_verde_fponta_te_2026`), o que daria "
             f"{brl(lab['mensal_a4'].v)}; isso não está confirmado. As duas tarifas valem até 12/12/2026 e mudam no reajuste "
             f"de 13/12/2026.\n")
    s.append("### 4.5 Manutenção\n")
    s.append(f"A manutenção é feita pela equipe: {num(pes['horas_manutencao']['recomendado'].v)} horas por ano de "
             f"tarefas recorrentes no Recomendado (avisos, revisão, QR codes, grade, piloto, operação e registros, "
             f"PRODUCAO.md §10). Ela entra como horas na seção 5 e como economia na seção 7. Atualizar o código e "
             f"rodar as migrações também faz parte da operação do servidor (PRODUCAO.md, seção 6).\n")
    s.append(foto_aerea_md(ctx))
    # 5
    s.append("## 5. Pessoas e bolsas\n")
    s.append("Papéis e carga do doc 04 (seção 2):\n\n")
    s.append(_tab(["Papel", "Quantidade", "Carga semanal", "O que faz no Mapa"], [
        ["Coordenador(a) docente", "1", "2 h", "Registro na Paec, ofícios no SEI, RIPD, certificados (servidor: custo econômico)"],
        ["Líder do projeto (discente)", "1", "6 a 8 h", "Backlog, contato com setores, relatórios"],
        ["Gestor(a) ágil", "1", "3 a 4 h", "Sprints, atas, indicadores, Registros"],
        ["F1 Cartografia e Dados", "3 a 4", "4 a 6 h", "Mapathons, OSM, dicionário, levantamento em campo"],
        ["F2 Web/PWA", "3 a 4", "4 a 6 h", "App, QR codes, servidor, tiles"],
        ["F3 Ocupação e IoT (Fase 2)", "2 a 3", "4 a 6 h", "Piloto, contadores, privacidade técnica"],
        ["F4 Gestão Espacial e Integração", "1 a 2", "3 a 4 h", "PREFCAM, NURCA, PROGRAD, painel de ocupação"],
        ["Comunicação e Parcerias; Tesouraria", "1 + 1", "2 a 3 h; 1 a 2 h", "ASCOM, YouthMappers; compras pela PRAD"],
    ]))
    s.append("\nHoras recorrentes do sistema em produção (PRODUCAO.md, seção 10, teto de cada faixa), por ano:\n\n")
    s.append(_tab(["Tarefa", "Quem", "2027 (Rio Branco)", "2028 (Rio Branco)", "2028 (Campus Floresta)"],
                  [[t, q, num(a.v, 1), num(b.v, 1), num(c.v, 1)] for t, q, a, b, c, _ in pes["linhas"]] +
                  [["**Total**", "", f"**{num(pes['tot27'].v, 1)}**", f"**{num(pes['tot28rb'].v, 1)}**", f"**{num(pes['tot28fl'].v, 1)}**"],
                   ["Por semana (÷ 52)", "", num(pes['tot27'].v / 52, 2), num(pes['tot28rb'].v / 52, 2), num(pes['tot28fl'].v / 52, 2)]]))
    s.append(f"\nA preparação dos mapathons (4 h por evento) é premissa da equipe LASI: o PRODUCAO.md diz \"+ preparação\" "
             f"sem número. No Campus Floresta, as tarefas de campo se repetem (levantamento, avisos, revisão, QR codes, "
             f"grade, registros) e o servidor e o piloto continuam únicos (premissa da equipe LASI).\n\n"
             f"O trabalho de campo da expansão (plantas internas, vagas dos estacionamentos, laboratórios, histórias e "
             f"placas 3D; horas por item no PRODUCAO.md, seção 10) não entra nesta tabela, porque depende de quantos prédios e "
             f"histórias a equipe escolher fazer. Exemplo (premissa da integração): as plantas dos 9 prédios com salas já "
             f"ligadas ao cadastro, com 2 andares cada e 3,25 h por andar (levantamento, desenho e revisão), as vagas e os "
             f"laboratórios (5,5 h) e 10 histórias de 2,5 h somam {num(EXTRA_EXPANSAO_H, 1)} h em 2027; com elas, a carga fica "
             f"em {num((pes['tot27'].v + EXTRA_EXPANSAO_H) / 52, 2)} h por semana e o número de bolsistas "
             f"{'não muda' if _bolsistas(pes['tot27'].v + EXTRA_EXPANSAO_H) == re_['bolsistas'] else 'passa a %d' % _bolsistas(pes['tot27'].v + EXTRA_EXPANSAO_H)}.\n\n"
             f"**Bolsa.** O doc 05 prevê uma bolsa de iniciação científica para a frente F3 (Ocupação e IoT). O edital que "
             f"serve é o PIBIT/UFAC ([Edital PROPEG nº 14/2026]({URL_PIBIT})): R$ 700,00 por mês (`ufac_pibiti_2026`), 12 "
             f"meses de setembro a agosto e 12 horas por semana (`p37_pibit_2026_carga`); são 12 bolsas na UFAC e cada "
             f"orientador(a) tem 1 cota e 1 voluntário. O PIBIC ([Edital PROPEG nº 12/2026]({URL_PIBIC})) paga o mesmo "
             f"valor com a mesma carga e tem 215 bolsas (`p37_pibic_2026_carga`). Número de bolsistas = horas por semana "
             f"÷ 12 h do edital, arredondado para cima: em 2027, {num(pes['tot27'].v / 52, 2)} h ÷ 12 = "
             f"{num(pes['tot27'].v / 52 / 12, 2)}, ou seja, **{re_['bolsistas']} bolsista**; em 2028, um por campus "
             f"({num(pes['tot28rb'].v / 52, 2)} h e {num(pes['tot28fl'].v / 52, 2)} h por semana), **{es['bolsistas']} "
             f"bolsistas**, porque o trabalho de campo em Cruzeiro do Sul não se faz de Rio Branco. A bolsa paga 12 h; o "
             f"resto da carga do doc 04 é voluntária. Bolsa não é salário: não há encargos (`norma_lei10973_art9`, "
             f"`norma_lei11788_art3`), por isso entra pelo valor de face.\n\n"
             f"**Alternativa voluntária (Mínimo).** Toda a equipe pode ser voluntária, com certificado de extensão pela "
             f"PROEX no fluxo contínuo ([Edital PROEX nº 01/2026]({URL_PROEX01}), até 350 h por certificado de ação, doc "
             f"04 §7) e horas de AACC. A ação de extensão não recebe dinheiro (doc 05, premissa 4).\n\n"
             f"**Tempo de servidores (custo econômico).** A UFAC já paga esses salários; o valor mostra quanto do tempo "
             f"deles o projeto usa, e não entra nos totais em dinheiro:\n\n")
    s.append(_tab(["Quem", "Horas por ano", "Custo-hora", "Mínimo e Recomendado", "Escala"], [
        ["Coordenação docente (doc 04: 2 h por semana)", "104", "R$ 119,73 (`doc_rt_de_a1_doutorado_2026`)",
         brl(2 * 52 * 119.73), brl(2 * 2 * 52 * 119.73) + " (mais um(a) coordenador(a) no Campus Floresta, premissa)"],
        ["PREFCAM na revisão de dados (doc 04: 1 h por semestre)", "2", "R$ 49,67 (`tae_e_inicial_2026`)",
         brl(2 * 49.67), brl(2 * 2 * 49.67) + " (também a direção do Campus Floresta)"],
        ["**Total**", "", "", f"**{brl(re_['servidores'])}**", f"**{brl(es['servidores'])}**"],
    ]))
    s.append("\nO custo-hora segue o método da base comum: (remuneração x (13 + 1/3) x 1,28 + 12 x R$ 1.192,00) ÷ 12 ÷ "
             "173,33 h (`aux_alimentacao_2026`, `rpps_contribuicao_uniao`, `servidor_jornada_semanal`).\n")
    # 6
    s.append("## 6. Laboratório\n")
    s.append("O Mapa do Campus **não precisa de laboratório próprio**: o trabalho é no campo (celular e trena) e no "
             "computador de cada pessoa da equipe, e o piloto fica instalado no espaço escolhido com o NTI. Por isso só "
             "aparece a opção de uma bancada numa sala que já existe (sala da LASI ou do CCET), com o armário para guardar "
             "o kit. Construir uma sala não faz sentido para este projeto.\n\n")
    s.append(_tab(["Item", "Quantidade", "Valor unitário", "Total", "Fonte"],
                  [[it, _q(q.v), brl(v.v), brl(q.v * v.v), fonte_md(f)]
                   for it, q, _, v, f, _ in lab["linhas"]] + [["**Total**", "", "", f"**{brl(lab['total'].v)}**", ""]]))
    s.append(f"\nA maior parte desse total já está no Recomendado (trenas e kit do piloto); só o armário é a mais. Custo "
             f"por mês depois de pronta: a energia do piloto, {brl(lab['mensal_b3'].v)} na tarifa B3 ({num(lab['kwh'].v, 2)} kWh, "
             f"seção 4.4).\n")
    # 7
    s.append("## 7. Quanto economiza\n")
    cab_e = ["O que deixa de ser gasto", "Mínimo", "Recomendado (2027)", "Escala (2028)", "Como foi calculado"]
    linhas_e = [[n, brl(v["minimo"].v), brl(v["recomendado"].v), brl(v["escala"].v), como] for n, v, como in eco]
    linhas_e.append(["**Total por ano**", f"**{brl(mi['economia'])}**", f"**{brl(re_['economia'])}**", f"**{brl(es['economia'])}**", ""])
    s.append(_tab(cab_e, linhas_e))
    s.append(f"\nFontes das linhas: horas do PRODUCAO.md §10 e `contrato_hst_agil_mgi_2026` (R$ 150,00) e "
             f"`contrato_hst_manutencao_ufmg_2026` (R$ 180,00); preço do Mappedin em `p37_mappedin_advanced` (os planos "
             f"Plus e Pro custam US$ 25 e US$ 165 por mapa por mês; o Concept3D e o MazeMap não publicam preço, e a página "
             f"de preços do Mappedin diz que campus com vários prédios têm preço sob consulta, `p37_mappedin_pricing`); "
             f"custo-hora de TAE (`tae_e_inicial_2026`); vagas em `p37_ufac_vagas_2022`; uso do mapa na primeira semana em "
             f"`p37_concept3d_primeira_semana` (dado de fornecedor); folheto em `p37_folheto_15x21`.\n\n"
             f"A linha dos calouros é tempo, não dinheiro que volta ao caixa: {num(ctx['calouros_h'].v, 1)} horas por ano "
             f"valorizadas a {brl(hora_est)} por hora, o valor da hora de estudante pela bolsa (R$ 700 ÷ 52 h por mês). A "
             f"linha do mapa impresso só vale se a alternativa fosse imprimir um mapa por calouro. Sem essas duas linhas, "
             f"a economia do Recomendado fica em {brl(re_['economia'] - eco[3][1]['recomendado'].v - eco[4][1]['recomendado'].v)} "
             f"por ano. O estudo da UNSW citado no doc 01 fala em até 52% de economia no custo de salas com alocação pela "
             f"presença real; não contamos isso porque depende de decisões da PROGRAD que o mapa só informa.\n\n"
             f"Comparação de mercado: manter o sistema com um programador CLT custaria R$ 6.124,29 de salário de "
             f"admissão (`mercado_programador_br`) x 1,62 (`clt_encargos_in5_submodulo22`) = {brl(6124.29 * 1.62)} por mês, "
             f"{brl(6124.29 * 1.62 * 12)} por ano. As horas contratadas (linha 1) são a régua mais barata e por isso a usada.\n\n")
    s.append("### Quanto valeria contratar este software\n\n")
    s.append(f"Pelo COCOMO II.2000 com todos os fatores nominais (Model Definition Manual, Boehm et al., USC; "
             f"`p37_cocomo_constantes` e `p37_cocomo_152h`): o app tem {num(M.SLOC)} linhas de código (medir_codigo.py em "
             f"06/12/2026, depois da expansão, sem testes nem deploy; eram 11.280 em 05/12/2026). E = 0,91 + 0,01 x 18,97 = "
             f"{num(sw['e'].v, 4)}; esforço = 2,94 x {num(M.SLOC / 1000, 3)}^E = **{num(sw['pm'].v, 2)} pessoas-mês**; prazo = 3,67 x PM^(0,28 + 0,2 x (E - 0,91)) = "
             f"**{num(sw['tdev'].v, 1)} meses**; horas = PM x 152 = {num(sw['horas'].v, 0)} h. A R$ 150,00 a R$ 180,00 por "
             f"hora de serviço técnico, contratar o mesmo software custaria de **{brl(sw['vmin'].v)} a {brl(sw['vmax'].v)}**. "
             f"Esse valor não é economia por ano: é quanto o que já está pronto valeria se fosse encomendado.\n")
    # 8
    s.append("## 8. Como alavancar\n")
    s.append(f"O Escala é a Fase 3 dos documentos (2028, doc 02): Campus Floresta em Cruzeiro do Sul com o LabGAMA, API "
             f"para o Portal Acadêmico (3.4), conjunto de dados aberto publicado e a rotina de atualização passada para um "
             f"setor da UFAC. O que muda e quando:\n\n"
             f"- **Jan a jun/2028**: mapa do Campus Floresta (mapathon com 25 pessoas, levantamento em campo, 1 trena, "
             f"banner e cartazes), segunda bolsa PIBIT com orientador(a) no Campus Floresta, servidor próprio (BV1-2-10) com "
             f"tiles próprios e a API para o Portal 3.4.\n"
             f"- **Jul a dez/2028**: placas nas 300 portas restantes (laboratórios, setores e Campus Floresta, número do doc "
             f"05 a confirmar com a PREFCAM), publicação dos dados abertos e relato num evento nacional.\n"
             f"- Gasto de 2028: {brl(es['implantacao'])} de implantação e {brl(es['anual'])} por ano, "
             f"{brl(es['primeiro_ano'])} no total.\n\n"
             f"De onde pode vir o dinheiro, por necessidade:\n\n")
    s.append(_tab(["Necessidade", "Fonte", "Situação"], [[a, b, c] for a, b, c in financiamento()]))
    s.append("\nFontes gerais da liga: `00_GERAL_LASI/04_Fontes_de_Financiamento_e_Editais.md`.\n")
    # 9
    s.append("## 9. Comparação com o orçamento de outubro\n")
    comp = comparacao(ctx)
    s.append(_tab(["Item", "Outubro (doc 05)", "Agora (05/12/2026)", "O que mudou e por quê"], comp))
    s.append(f"\nO orçamento de outubro somava R$ 895,00 no MVP e R$ 13.804,00 na Expansão (R$ 8.400,00 de bolsa), "
             f"R$ 14.699,00 de nov/2026 a 2028. Agora, o Recomendado (2027) soma {brl(re_['primeiro_ano'])} e o Escala "
             f"(2028) {brl(es['primeiro_ano'])}: {brl(re_['primeiro_ano'] + es['primeiro_ano'])} nos dois anos. A diferença vem "
             f"de três coisas: o servidor passou a ser necessário (o app não é site estático), as placas cobrem as 95 salas "
             f"do NURCA já em 2027 e o Escala tem duas bolsas (uma por campus). Os itens que eram \"estimativa da equipe\" "
             f"agora têm fonte.\n")
    # 10
    s.append("## 10. Premissas e método\n")
    s.append("- **Câmbio**: US$ 1 = R$ 5,6645, média da PTAX de novembro/2026 (`ptax_usd_media_202611`); € 1 = R$ 6,2574 "
             "(`ptax_eur_media_202611`). Não há item em euro.\n"
             "- **IOF**: 3,5% quando a liga ou uma pessoa paga com cartão (`iof_cartao_internacional`); 0% quando a UFAC paga "
             "com o cartão institucional (`iof_cartao_orgao_publico`). A planilha escolhe pelo pagador de cada linha.\n"
             "- **Bolsas**: R$ 700,00 por mês, 12 meses e 12 h por semana (editais PROPEG nº 12 e 14/2026). Sem encargos.\n"
             "- **Custo-hora de servidor**: TAE nível E, padrão 1, sem IQ, R$ 49,67; docente Classe A, DE, doutorado, "
             "R$ 119,73 (método da base comum). Só como custo econômico.\n"
             "- **Mercado**: CLT = salário x 1,62 (`clt_encargos_in5_submodulo22`); serviço técnico contratado de R$ 150,00 "
             "a R$ 180,00 por hora.\n"
             "- **Preços** (IN SEGES/ME nº 65/2021): compras públicas do último ano (05/12/2025 a 05/12/2026, art. 5º, II; os da "
             "expansão, 06/12/2025 a 06/12/2026), "
             "conjunto de universidades e institutos federais quando há 3 ou mais preços, senão todas as compras públicas; "
             "mediana (art. 6º). Compras de milhares de unidades ficaram de fora quando a nossa quantidade é pequena (art. "
             "6º, § 4º). Sem compra pública, 3 lojas com data e hora (art. 5º, III). Com menos de 3 preços, a justificativa "
             "está na linha (art. 6º, § 5º, `p37_in65_art6_par5`): só o sensor ToF.\n"
             "- **Arredondamento**: valores unitários com 2 casas; totais somados sem arredondar e arredondados no fim.\n"
             "- **Custo por mês** = custo recorrente do ano ÷ 12. **Primeiro ano** = implantação + custo do ano.\n"
             "- **Escala** = gasto de 2028, com o Recomendado já feito em 2027.\n"
             "- **Energia**: Energisa Acre B3 sem tributos, válida até 12/12/2026; a tarifa muda em 13/12/2026.\n\n"
             "Premissas da equipe LASI (cada uma com o motivo; mudam na aba Premissas da planilha):\n\n")
    s.append(_tab(["Premissa", "Valor", "Por quê"],
                  [[d, f"{_q(v * 100)}%" if u.startswith("fração") else f"{_q(v)} {u}", n]
                   for ch, d, v, u, f, t, n in M.PREMISSAS if t == "premissa" and ch != "minutos_por_hora"]))
    s.append("\n## 11. Fontes\n\n{{FONTES}}")
    md = "\n".join(s)
    ids = re.findall(r"`([a-z0-9_]+)`", md)
    for i in ctx["itens"]:
        ids.append(i["fonte"])
    for p in M.PREMISSAS:
        ids.append(p[4])
    return md, ids, comp


def financiamento():
    return [
        ("Bolsa da frente F3 e da operação (12 meses)",
         f"[Edital PROPEG nº 14/2026, PIBIT/UFAC]({URL_PIBIT}): R$ 700,00, 12 meses, 12 h por semana, 12 bolsas; ou o "
         f"[PIBIC]({URL_PIBIC}) (215 bolsas)",
         "A edição 2026/2027 abriu em maio/2026 e as bolsas começaram em 01/09/2026; a de 2027/2028 deve seguir o mesmo "
         "calendário. Exige docente orientador(a) com 40 h ou dedicação exclusiva e plano de trabalho"),
        ("Placas com QR code de todas as salas",
         "PREFCAM e PROPLAN (interesse direto da gestão, doc 05), compra pela PRAD",
         "Proposta com o painel de ocupação planejada na Fase 2"),
        ("Kit do piloto (ESP32, sensores, fontes)",
         "Compra pela PRAD com tombamento, recurso do CCET ou da PROPLAN; empréstimo de kits da Engenharia Elétrica (doc 05)",
         "Só se o NTI não exportar o Wi-Fi (opção A, R$ 0)"),
        ("Lanche dos mapathons",
         f"Apoio do CCET ou da PROEX a evento de extensão; a ação registrada no [fluxo contínuo]({URL_PROEX01}) não recebe "
         f"recurso, só certificação",
         "Pedido por evento; sem apoio, o mapathon acontece sem lanche"),
        ("Apresentação em evento nacional",
         f"[Edital Daex/Proex nº 11/2026]({URL_PROEX11}): até R$ 2.500,00 por discente do Campus Rio Branco e R$ 3.000,00 "
         f"do Campus Floresta, parcela única (`ufac_auxilio_evento_discente_2026`)",
         "Edital anual; até 30 discentes em 2026"),
        ("Bolsas para mapathons nos bairros (setembro a dezembro)",
         f"[Edital Daex/Proex nº 14/2026, Ações Regionais]({URL_PROEX14}): 2 bolsistas por 4 meses, R$ 700,00",
         "Só para ações nos bairros listados no edital (ex.: Cidade do Povo): serve a um mapathon do bairro com a comunidade, não ao campus"),
        ("Campus Floresta, API e dados abertos (2028)",
         f"[FAPAC](https://fapac.ac.gov.br/) (editais estaduais); [CNPq](https://www.gov.br/cnpq/pt-br) (chamadas de "
         f"extensão e popularização da ciência); P&D da Lei nº 8.387/1991 via CAPDA/SUFRAMA: a UFAC é ICT credenciada "
         f"(Resolução nº 47/2024/CAPDA, [lista de ICTs]({URL_CAPDA}), consultada em 05/12/2026)",
         "Acompanhar com a coordenação docente; não há chamada aberta para o tema em dez/2026"),
        ("Servidor, domínio e backups",
         "Caixa da LASI (R$ 11,86 por mês, R$ 40,00 por ano e R$ 0,03 por mês) ou VM do NTI sem custo direto",
         "Decisão da diretoria da LASI"),
        ("Trabalho de campo e comunidade",
         "Rede YouthMappers e comunidade OSM Brasil (doc 05 e doc 08): apoios a trabalho de campo e material de mapathon",
         "Edições futuras a confirmar; pedido do capítulo da UFAC"),
    ]


def comparacao(ctx):
    brl, tot = ctx["brl"], ctx["tot"]
    return [
        ["Adesivos com QR do CCET", "R$ 112,00 por cento de adesivos 5 x 5 cm (Fenix Design Studio)",
         "Placa PVC 15 x 20 cm a R$ 10,99 no Recomendado; adesivo 14 x 12 cm a R$ 4,25 no Mínimo",
         "Placa resiste mais (risco R7). Preços de compras públicas (IN 65/2021)"],
        ["QR das demais salas", "300 adesivos (estimativa da equipe)",
         "81 placas em 2027 (95 salas do NURCA menos as 14 do CCET) e 300 portas em 2028",
         "O MVP já conhece as 95 salas do NURCA; os 300 ficam para laboratórios, setores e Campus Floresta"],
        ["Lanche dos mapathons", "R$ 12,00 por pessoa (estimativa)", "R$ 20,00 por pessoa (kit lanche, `p37_kit_lanche_ac`)",
         "Mediana de 3 compras no Acre no último ano"],
        ["Banner em lona 90 x 120 cm", "R$ 103,00 (gráfica on-line, frete à parte)", "R$ 48,34 (`p37_banner_lona_90x120`)",
         "Mediana de 26 compras de universidades e institutos federais"],
        ["Placa ESP32", "R$ 51,00 (Digikits)", "R$ 47,45 (`p37_esp32_modulo`); Digikits hoje R$ 48,90",
         "Mediana de 12 compras de universidades e institutos federais"],
        ["Sensor PIR HC-SR501", "R$ 12,00 (Digikits)", "R$ 12,00 (`p37_pir_mediana`)", "Mediana de 5 lojas: não mudou"],
        ["Sensor ToF VL53L1X", "R$ 60,00 (estimativa, preço não localizado)", "R$ 121,16 (`p37_tof_vl53l1x_usinainfo`)",
         "Preço real de uma loja com estoque; dobrou"],
        ["Fonte USB 5 V", "R$ 25,00 (estimativa)", "R$ 15,77 (`p37_fonte_5v_usb`)", "Mediana de 3 compras"],
        ["Cases dos sensores", "R$ 50,00 (estimativa)", "R$ 55,50 (0,5 kg x R$ 111,00, `p37_pla_mediana`)", "Mediana de 3 lojas"],
        ["Cartazes A3", "R$ 4,00 (estimativa)", "R$ 4,22 (`p37_cartaz_a3`)", "Mediana de 8 compras de até 1.000 unidades"],
        ["Bolsa de iniciação científica", "R$ 700 x 12 (tabela do CNPq)", "R$ 700 x 12, PIBIT UFAC, 12 h por semana",
         "Edital PROPEG nº 14/2026; no Escala, uma bolsa por campus"],
        ["Passagem e hospedagem no evento", "R$ 2.500,00 + 3 diárias de R$ 250,00 (estimativas)",
         "R$ 2.500,00 (`ufac_auxilio_evento_discente_2026`)", "Auxílio do Edital Proex nº 11/2026, parcela única"],
        ["Hospedagem do app", "GitHub Pages e VM do NTI ou VPS do 3.4 (R$ 0)",
         "R$ 11,86 por mês (parcela da máquina dos 7 MVPs), domínio R$ 40,00 por ano, backup R$ 0,03 por mês",
         "O app precisa de servidor (cadastro, avisos, ocupação, contas: CONFORMIDADE O02)"],
        ["Reserva técnica", "R$ 80,00 + R$ 400,00", "10% das compras de implantação", "Mesma ideia, agora proporcional"],
        ["Itens da expansão (dez/2026)", "-",
         "Placas 3D com Braille (filamento e energia), volume e cópia dos arquivos enviados; foto aérea como opção fora dos totais",
         "Pedido da equipe LASI de 05/12/2026 (CONFORMIDADE.md, linhas XA, XB e XC)"],
        ["Itens da rodada 4 (dez/2026)", "-",
         "Imagem aérea do satélite CBERS-4A (R$ 0), cópia dos arquivos enviados de 1 para 2 GiB; fundo verde do guia 3D como opção",
         "Pedido da equipe LASI de 07/12/2026 (CONFORMIDADE.md, linhas XM e XH)"],
        ["Itens novos", "-", "Trenas laser, reposição de placas, energia do piloto, backups",
         "Vieram do PRODUCAO.md (levantamento em campo, backups) e do doc 09 (risco R7)"],
        ["Total", "R$ 14.699,00 (nov/2026 a 2028)",
         f"{brl(tot['recomendado']['primeiro_ano'])} (2027) + {brl(tot['escala']['primeiro_ano'])} (2028)",
         "Servidor, placas para as 95 salas e duas bolsas no Escala"],
    ]


def lista_fontes(numeradas):
    s = []
    for n, r in numeradas:
        titulo = (r.get("fonte") or r.get("descricao") or r["id"]).strip()
        if titulo.startswith("http"):
            titulo = (r.get("descricao") or r["id"]).strip()
        url = r.get("url") or ""
        acesso = r.get("acesso") or ""
        link = f"[{url[:90]}{'...' if len(url) > 90 else ''}]({url})" if url.startswith("http") else url
        s.append(f"{n}. `{r['id']}`: {titulo}. {link}. Acesso: {acesso}.")
    s.append("\nDocumentos do projeto (leitura): `Projetos_LASI_UFAC/07_Mapeamento_Inteligente_Campus/` (docs 01 a 10, "
             "`05_Orcamento_itens.csv`) e, no MVP, `PRODUCAO.md`, `CONFORMIDADE.md` e `README.md`. Medição do código: "
             "`medir_codigo.py` (base comum da LASI), 06/12/2026. Placa 3D: `placa3d.py` do MVP (massa e tempo de cada placa).")
    return "\n".join(s) + "\n"


def resumo_json(ctx, agora):
    tot, brl, lab, eco, sw = ctx["tot"], ctx["brl"], ctx["lab"], ctx["eco"], ctx["sw"]
    desc = {
        "minimo": "Voluntários com horas de extensão certificadas, VM do NTI, software livre, 30 adesivos com QR no CCET e o Wi-Fi do NTI no lugar dos sensores.",
        "recomendado": "Plano de 2027 (Fases 1 e 2): placas com QR nas 30 portas do CCET e nas 95 salas do NURCA, placas 3D com Braille nas 30 do CCET, kit do piloto de ocupação, 3 mapathons, evento nacional, 1 bolsa PIBIT, a parcela do servidor compartilhado e o espaço dos arquivos enviados.",
        "escala": "Fase 3 (2028): Campus Floresta, 300 portas a mais, placas 3D nas outras 81 salas do NURCA, servidor próprio com tiles e API para o Portal 3.4, 2 bolsas PIBIT (uma por campus). Mostra só o gasto de 2028, com o Recomendado já feito.",
    }
    cen = []
    for cid, nome in ctx["CENARIOS"]:
        t = tot[cid]
        cen.append({"id": cid, "nome": nome, "descricao": desc[cid], "implantacao": t["implantacao"], "mensal": t["mensal"],
                    "anual": t["anual"], "bolsas_ano": t["bolsas_ano"], "bolsistas": t["bolsistas"],
                    "primeiro_ano": t["primeiro_ano"]})
    itens_lab = []
    for it, q, _, v, f, nota in lab["linhas"]:
        if q.v * v.v == 0:
            continue
        itens_lab.append({"item": f"{it} ({_q(q.v)})", "valor": ctx["r2"](q.v * v.v),
                          "fonte": nota})
    return {
        "projeto": "3.7 Mapeamento Inteligente do Campus",
        "gerado_em": agora,
        "referencia_precos": "Preços consultados em 05/12/2026 (os da expansão, em 06/12/2026); US$ 1 = R$ 5,6645 (PTAX média de novembro/2026).",
        "cenarios": cen,
        "linhas_extras": [
            {"rotulo": "Tempo de servidores (custo econômico, não é desembolso)",
             "valores": {c: tot[c]["servidores"] for c, _ in ctx["CENARIOS"]}},
            {"rotulo": "Economia por ano", "valores": {c: tot[c]["economia"] for c, _ in ctx["CENARIOS"]}},
        ],
        "laboratorio": {
            "titulo": "Não precisa de laboratório próprio: bancada numa sala que já existe",
            "descricao": "O trabalho é no campo (celular e trena) e no computador de cada pessoa da equipe; o piloto fica no espaço escolhido com o NTI. Só aparece a opção de uma bancada numa sala da LASI ou do CCET, com armário para guardar o kit. Construir uma sala não faz sentido para este projeto.",
            "itens": itens_lab,
            "total": ctx["r2"](lab["total"].v),
            "mensal": ctx["r2"](lab["mensal_b3"].v),
            "nota": (f"Trenas e kit do piloto já estão no Recomendado; só o armário é a mais. Custo por mês depois de pronta: "
                     f"energia de {ctx['num'](lab['kwh'].v, 2)} kWh dos 6 contadores ESP32 na tarifa B3 sem tributos; se o "
                     f"campus for grupo A4 (não confirmado), {brl(lab['mensal_a4'].v)}."),
        },
        "economia": {
            "itens": [{"item": n, "valor_ano": ctx["r2"](v["recomendado"].v), "como": como} for n, v, como in eco],
            "total_ano": tot["recomendado"]["economia"],
            "nota": (f"Valores do cenário Recomendado. Mínimo: {brl(tot['minimo']['economia'])} por ano; Escala: "
                     f"{brl(tot['escala']['economia'])} (dois campi). A linha dos calouros é tempo, não dinheiro; sem ela e "
                     f"sem o mapa impresso, a economia do Recomendado é "
                     f"{brl(tot['recomendado']['economia'] - eco[3][1]['recomendado'].v - eco[4][1]['recomendado'].v)}."),
        },
        "software": {
            "sloc": ctx["M"].SLOC, "pessoas_mes": round(sw["pm"].v, 2), "prazo_meses": round(sw["tdev"].v, 2),
            "valor_min": ctx["r2"](sw["vmin"].v), "valor_max": ctx["r2"](sw["vmax"].v),
            "metodo": ("COCOMO II.2000 com fatores nominais (A = 2,94, B = 0,91, soma dos fatores 18,97, C = 3,67, D = 0,28, "
                       "152 h por pessoa-mês; Model Definition Manual, Boehm et al., USC). Horas x R$ 150 (contrato MGI de "
                       "2026) a R$ 180 (contrato UFMG de 2026)."),
        },
        "financiamento": [{"necessidade": a, "fonte": b, "situacao": c} for a, b, c in financiamento()],
        "opcoes": {
            "titulo": "Opções fora dos totais: foto aérea por drone e fundo verde do guia 3D",
            "itens": [{"item": i["item"], "valor": ctx["r2"](ctx["M"].total_item(i)[1].v), "fonte": i["fonte"]}
                      for i in ctx["itens"] if i["cen"] == "opcional"],
        },
        "arquivos": {"md": "CUSTOS.md", "xlsx": "planilha_custos.xlsx", "pdf": "CUSTOS.pdf"},
    }
