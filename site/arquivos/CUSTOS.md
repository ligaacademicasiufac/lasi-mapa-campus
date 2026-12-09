# Custos do Mapa do Campus (projeto 3.7)

LASI · UFAC · projeto 3.7, Mapeamento Inteligente do Campus. Preços consultados em 05/12/2026; os da expansão pedida pela equipe LASI (placa 3D, arquivos enviados e foto aérea), em 06/12/2026; os da rodada 4 (imagem aérea do satélite e fundo verde do guia 3D), em 08/12/2026 (horário do Acre). Dólar a R$ 5,6645, média da PTAX de novembro/2026 (`ptax_usd_media_202611`). Todas as contas estão na planilha [planilha_custos.xlsx](planilha_custos.xlsx), com fórmulas; as referências, com o trecho literal de cada fonte, estão em [fontes_projeto.json](fontes_projeto.json) e na base comum da LASI. A lista numerada de fontes está na seção 11.

## 1. Resumo

| Linha | Mínimo | Recomendado (2027) | Escala (2028) |
|---|---|---|---|
| Implantação (uma vez) | R$ 140,25 | R$ 3.102,92 | R$ 4.335,33 |
| Custo por mês (média do ano, bolsas incluídas) | R$ 1,06 | R$ 1.092,22 | R$ 1.816,44 |
| Custo por ano (recorrente, bolsas incluídas) | R$ 12,75 | R$ 13.106,69 | R$ 21.797,22 |
| Bolsas por ano (bolsistas) | R$ 0,00 (0) | R$ 8.400,00 (1) | R$ 16.800,00 (2) |
| **Total do primeiro ano** | **R$ 153,00** | **R$ 16.209,61** | **R$ 26.132,55** |
| Tempo de servidores (custo econômico, não é desembolso) | R$ 12.551,26 | R$ 12.551,26 | R$ 25.102,52 |
| Economia por ano | R$ 40.984,09 | R$ 40.984,09 | R$ 68.961,88 |


O Escala mostra só o que se gasta em 2028, com o Recomendado já feito em 2027. "Custo por mês" é o gasto recorrente do ano dividido por 12.

O dinheiro do projeto compra três coisas: as placas com QR code nas portas, o kit do piloto de ocupação (contadores ESP32 com sensores) e os eventos (lanche dos mapathons e a apresentação em evento nacional). A expansão pedida pela equipe em 05/12/2026 acrescenta pouco: filamento e energia das placas 3D com Braille e o espaço dos arquivos enviados, R$ 209,55 no primeiro ano do Recomendado e R$ 460,80 no Escala, com a reserva. A rodada 4 (07/12/2026) não compra nada: a imagem aérea do mapa 3D vem de graça do satélite CBERS-4A (INPE, CC BY 4.0), e as fotos das ocorrências e os vídeos do guia 3D cabem no volume previsto, com a cópia fora da máquina subindo de 1 para 2 GiB; a foto aérea por drone e o fundo verde do guia ficam como opção, fora dos totais (seção 4.6). A bolsa PIBIT de R$ 700,00 por mês é 52% do primeiro ano do Recomendado; o servidor custa R$ 11,86 por mês na máquina dividida pelos 7 MVPs. O jeito mais barato de começar é o Mínimo: VM do NTI, voluntários com horas de extensão, adesivos em vez de placas e o Wi-Fi do NTI no lugar dos sensores, por R$ 153,00 no primeiro ano. O software já existe: contratar uma empresa para fazê-lo custaria de R$ 2.348.050,92 a R$ 2.817.661,11 (seção 7).

## 2. O que já existe e o que falta para ir ao ar

**Já existe.** O MVP é um app web completo (Flask, SQLite, Leaflet e MapLibre sobre o OpenStreetMap), não um protótipo: mapa e busca, página de cada prédio e sala, QR codes, "Informar erro", rota a pé com opção sem escadas, levantamento em campo no celular, ocupação planejada a partir do PDF do NURCA, piloto de ocupação com travas de LGPD, indicadores K1 a K12, contas com papéis, backups e rotinas. A expansão pedida pela equipe LASI em 05/12/2026 acrescentou a vista 3D só do campus, estacionamentos, pesquisa e pontos do campus, as plantas internas com a rota até a sala e o guia com câmera, as histórias dos lugares, a placa 3D do QR code com Braille e o patrimônio por sala. Na matriz de conformidade (CONFORMIDADE.md), 200 das 246 linhas (182 dos documentos e 64 da expansão) estão em "Atende" e 14 em "Atende (por importação)". O PRODUCAO.md traz as medições: 81 MB de memória, rotas mais pesadas com 160 ms no p95 com 10 pedidos simultâneos e banco que cresce menos de 15 MB por ano. Por isso o servidor pode ser pequeno.

**Falta para ir ao ar** (nenhum item é de programação):

- NTI: subdomínio ufac.br e VM, ou a máquina compartilhada da LASI; SMTP institucional. O `BASE_URL` definitivo vai dentro dos QR codes: precisa ser definido antes de imprimir as placas.
- PREFCAM: aprovar o dicionário de dados, autorizar os QR codes nas portas e mandar a lista oficial de blocos (K1). Segurança do campus: validar a lista de exclusões.
- Equipe: levantamento em campo das salas (K2 começa em 0 de 95) e mapathons para os blocos sem prédio.
- Piloto em tempo real: RIPD aprovado (coordenação e Procuradoria) e o contador instalado ou o Wi-Fi do NTI.
- Lançamento (2027.2): tiles próprios ou do NTI, porque o servidor público do OSM não garante serviço para tráfego alto (seção 4.3).
- Expansão: HTTPS no endereço público (o celular só libera câmera, GPS, bússola e microfone em contexto seguro), levantamento das plantas internas e das vagas, conferência do Braille da primeira placa e o CSV do sistema de patrimônio da UFAC.

**O mapa oficial da UFAC.** A UFAC já tem um mapa interativo em sistemas.ufac.br/mapa (`ufac_mapa_campus_existente`), com cerca de 69 pontos sobre a API do Google Maps (doc 01). O MVP não o substitui à força: ele acrescenta o que o mapa oficial não tem (salas com capacidade, recursos e acessibilidade, QR code na porta, canal de correção, rota a pé, ocupação planejada e dados abertos para baixar) e usa o mapa oficial como fonte (pela cópia do Internet Archive, porque o robots.txt de sistemas.ufac.br proíbe robôs). Os dois podem conviver: o NTI pode pôr no mapa oficial um link "ver salas" para a página do bloco no MVP, e o MVP já guarda o nome e o código de cada ponto do mapa oficial.

## 3. Implantação

Itens comprados uma vez. Preços de compras públicas do último ano (mediana, IN SEGES/ME nº 65/2021, art. 5º e 6º) ou de 3 lojas; a coluna Fonte traz o id da referência.


**Mínimo**: R$ 140,25


| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Bibliotecas e dados | Flask, SQLite, waitress, Leaflet 1.9.4, MapLibre GL JS 5.24.1, three.js 0.185.0 e dados do OSM (ODbL): licenças livres | 1 pacote | R$ 0,00 | única | R$ 0,00 | LASI | PRODUCAO.md §2 |
| Edição e análise de mapas | Editor iD, JOSM e QGIS (software livre) | 1 pacote | R$ 0,00 | única | R$ 0,00 | LASI | doc 05 |
| Imagem aérea do campus (vista aérea do mapa 3D) | CBERS-4A/WPM, 2 m por pixel, cena de 06/07/2025 do INPE (Brazil Data Cube), licença CC BY 4.0, recorte guardado no app | 1 cena | R$ 0,00 | única | R$ 0,00 | LASI | `p37_cbers4a_inpe_bdc` |
| Adesivos com QR code nas portas do CCET | Vinil 14 x 12 cm impresso em cores | 30 adesivos | R$ 4,25 | única | R$ 127,50 | LASI | `p37_adesivo_vinil_14x12` |
| Kit de campo | Celulares da equipe (tela de levantamento) e trena emprestada da PREFCAM ou da Engenharia Civil | 1 kit | R$ 0,00 | única | R$ 0,00 | parceiro | premissa da equipe LASI |
| Piloto de ocupação em tempo real | Opção A do doc 10: contagem agregada do Wi-Fi exportada pelo NTI (sem hardware) | 1 piloto | R$ 0,00 | única | R$ 0,00 | UFAC | doc 10 §7 |
| Reserva para frete e variação de preço | 10% das compras de implantação (premissa, como no doc 05) | 10% | R$ 127,50 | única | R$ 12,75 | LASI | doc 05 |


**Recomendado (2027)**: R$ 3.102,92


| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Placas com QR code das portas do CCET | PVC 15 x 20 cm com proteção contra intempéries, QR impresso | 30 placas | R$ 10,99 | única | R$ 329,70 | LASI | `p37_placa_pvc_15x20` |
| Placas com QR code das demais salas de aula | 95 salas do NURCA menos as 14 do CCET | 81 placas | R$ 10,99 | única | R$ 890,19 | UFAC | `p37_placa_pvc_15x20` |
| Banner do lançamento | Lona 90 x 120 cm | 1 banner | R$ 48,34 | única | R$ 48,34 | LASI | `p37_banner_lona_90x120` |
| Cartazes A3 do lançamento público (2027.2) | Couchê, 4/0 cores | 30 cartazes | R$ 4,22 | única | R$ 126,60 | LASI | `p37_cartaz_a3` |
| Trena laser do kit de campo | Alcance 40 m, cálculo de área | 2 trenas | R$ 160,00 | única | R$ 320,00 | UFAC | `p37_trena_laser_40m` |
| Placa ESP32 do contador | Módulo ESP32 com Wi-Fi (opção B e C do doc 10) | 6 placas | R$ 47,45 | única | R$ 284,70 | UFAC | `p37_esp32_modulo` |
| Sensor de presença PIR HC-SR501 | Ocupado ou livre (opção B) | 6 sensores | R$ 12,00 | única | R$ 72,00 | UFAC | `p37_pir_mediana` |
| Sensor ToF VL53L1X | Conta entradas e saídas na porta (opção C) | 4 sensores | R$ 121,16 | única | R$ 484,64 | UFAC | `p37_tof_vl53l1x_usinainfo` |
| Fonte USB 5 V | Uma por ponto de medição | 6 fontes | R$ 15,77 | única | R$ 94,62 | UFAC | `p37_fonte_5v_usb` |
| Filamento PLA dos cases | Impressos no makerspace (projeto 3.5) | 0,50 kg | R$ 111,00 | única | R$ 55,50 | LASI | `p37_pla_mediana` |
| Placas 3D com QR, Braille e letras em relevo (portas do CCET) | Impressas no makerspace (projeto 3.5): 31,5 g de PLA por placa (placa3d.py, opções padrão), ao lado da placa de PVC | 30 placas | R$ 3,50 | única | R$ 105,00 | LASI | `p37_pla_mediana` |
| Energia da impressão das placas 3D | 2,8 h x 150 W por placa (Bambu Lab A1 Mini), tarifa B3 sem tributos | 30 placas | R$ 0,35 | única | R$ 10,50 | UFAC | `p37_a1mini_potencia` |
| Reserva para frete e variação de preço | 10% das compras de implantação (premissa, como no doc 05) | 10% | R$ 2.811,29 | única | R$ 281,13 | LASI | doc 05 |


**Escala (2028)**: R$ 4.335,33


| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Placas com QR code (laboratórios, setores e Campus Floresta) | PVC 15 x 20 cm | 300 placas | R$ 10,99 | única | R$ 3.297,00 | UFAC | `p37_placa_pvc_15x20` |
| Banner do lançamento no Campus Floresta | Lona 90 x 120 cm | 1 banner | R$ 48,34 | única | R$ 48,34 | LASI | `p37_banner_lona_90x120` |
| Cartazes A3 do lançamento no Campus Floresta | Couchê, 4/0 cores | 30 cartazes | R$ 4,22 | única | R$ 126,60 | LASI | `p37_cartaz_a3` |
| Trena laser do kit de campo do Campus Floresta | Alcance 40 m | 1 trena | R$ 160,00 | única | R$ 160,00 | UFAC | `p37_trena_laser_40m` |
| Placas 3D com QR e Braille nas demais salas do NURCA | 95 salas do NURCA menos as 14 do CCET; 31,5 g de PLA por placa | 81 placas | R$ 3,50 | única | R$ 283,50 | LASI | `p37_pla_mediana` |
| Energia da impressão das placas 3D | 2,8 h x 150 W por placa, tarifa B3 sem tributos | 81 placas | R$ 0,35 | única | R$ 28,35 | UFAC | `p37_a1mini_potencia` |
| Reserva para frete e variação de preço | 10% das compras de implantação (premissa, como no doc 05) | 10% | R$ 3.915,44 | única | R$ 391,54 | LASI | doc 05 |


Por que placa de PVC e não adesivo ou acrílico: a placa de PVC 15 x 20 cm com proteção contra intempéries (`p37_placa_pvc_15x20`, R$ 10,99, mediana de 22 compras) aguenta melhor a porta e a limpeza do que o adesivo de vinil 14 x 12 cm (`p37_adesivo_vinil_14x12`, R$ 4,25, mediana de 12 compras de até 1.000 unidades), que fica no Mínimo. Placas de acrílico 30 x 20 cm saíram por R$ 24,38 (mediana de 10 compras, item 628079 do catálogo): o dobro, sem ganho para um QR.

**Placas 3D com QR, Braille e letras em relevo (expansão).** O MVP gera a placa de cada QR code em STL (`placa3d.py`) para o makerspace (projeto 3.5) imprimir. Com as opções padrão (módulo de 2 mm, letras de 15 mm, dois furos), a placa das salas do CCET tem 93 x 132 mm e no máximo 31,5 g de PLA. Pela regra do makerspace (função `custo_uso` do projeto 3.5: gramas x preço do kg, mais potência x horas x tarifa), cada placa gasta R$ 3,50 de filamento (R$ 111,00 o kg, `p37_pla_mediana`) e R$ 0,35 de energia (2,8 h a 150 W, `p37_a1mini_potencia`, na tarifa B3 sem tributos): R$ 3,85 por placa, menos que o adesivo de vinil do Mínimo (R$ 4,25). O limite é o tempo de impressora: as 30 placas do CCET (Recomendado) tomam 84 h e as 81 das demais salas do NURCA (Escala) 226,8 h; por isso as 300 portas novas do Escala ficam com a placa de PVC (840 h de impressora). A placa 3D vai ao lado da placa de PVC: a de PVC é lida de longe, e a tátil fica na faixa de 1,20 m a 1,60 m do piso (NBR 9050). Se a equipe preferir só a placa 3D nas portas do CCET, a placa de PVC delas sai e a implantação do Recomendado cai R$ 362,67 (com a reserva). Onde bate sol ou chuva, o PETG aguenta mais e custa R$ 99,89 o kg (`p37_petg_mediana`, mediana de 3 lojas, a mesma do projeto 3.5). A tela da placa no app mostra só o filamento, a R$ 113,90 o kg (uma loja, 06/12/2026); o fatiador dá a massa e o tempo reais.

**Celulares e tablets.** Nenhum é comprado: os documentos do projeto não pedem. O guia com câmera roda no celular de quem visita o campus, e o editor de plantas, o gravador das histórias e a conferência do patrimônio rodam no navegador dos celulares da equipe e de quem cuida do patrimônio. O guia precisa de GPS e bússola e o gravador, de microfone, que os celulares comuns têm. O Mínimo já conta com os celulares da equipe no kit de campo.

O kit do piloto segue o doc 10, seção 7: o ESP32 com PIR diz se o espaço está ocupado (opção B) e o ToF na porta conta entradas e saídas (opção C). Se o NTI exportar a contagem do Wi-Fi (opção A, a preferida do doc 10), o kit não é comprado e a implantação do Recomendado cai R$ 1.029,56 (com a reserva). Procuramos também um contador comercial de pessoas: a página da Rubix não existe mais, os anúncios do Mercado Livre e da Amazon não mostram preço sem JavaScript e o catálogo de compras públicas não tem esse item; por isso ele ficou de fora.

## 4. Operação por mês e por ano

### 4.1 Gastos recorrentes por cenário


**Mínimo**: R$ 12,75 por ano


| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total no ano | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Subdomínio ufac.br | Pedido ao NTI (doc 06) | 1 ano | R$ 0,00 | anual | R$ 0,00 | UFAC | `registrobr_dominio_ano` |
| Certificado TLS | Let's Encrypt, renovação automática (Caddy) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `letsencrypt_certificado` |
| E-mail das rotinas | Conta institucional Google da UFAC (SMTP) com o NTI | 1 ano | R$ 0,00 | anual | R$ 0,00 | UFAC | `ufac_email_google` |
| Monitor de disponibilidade de /saude | UptimeRobot, plano gratuito (50 monitores) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `uptimerobot_free` |
| Repositório e Actions | GitHub Free na organização da LASI | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `github_free_org` |
| Tiles do mapa | Servidor público do OpenStreetMap, dentro da política de uso (cache, atribuição, sem baixar em massa) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `p37_osm_politica_tiles` |
| Treinamento da equipe em OpenStreetMap | LearnOSM e onboarding do YouthMappers (material aberto) | 1 turma | R$ 0,00 | anual | R$ 0,00 | LASI | doc 05 |
| Servidor | VM do NTI (1 vCPU, 1 GB, 10 GB pelo PRODUCAO.md §3); custo institucional não publicado | 1 mês | R$ 0,00 | mensal, 12 meses | R$ 0,00 | UFAC | PRODUCAO.md §3 |
| Backups fora da máquina | Armazenamento do NTI | 1 mês | R$ 0,00 | mensal, 12 meses | R$ 0,00 | UFAC | PRODUCAO.md §6 |
| Reposição de adesivos | 10% dos instalados por ano (risco R7) | 3 adesivos | R$ 4,25 | anual | R$ 12,75 | LASI | `p37_adesivo_vinil_14x12` |
| Lanche dos mapathons | Sem lanche, ou com apoio do CCET ou da PROEX (alternativa do doc 05) | 1 evento | R$ 0,00 | anual | R$ 0,00 | parceiro | doc 05 |
| Equipe voluntária | Horas certificadas pela PROEX (Paec) e AACC; sem bolsa | 1 equipe | R$ 0,00 | anual | R$ 0,00 | LASI | doc 04 §7 |


**Recomendado (2027)**: R$ 13.106,69 por ano


| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total no ano | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Subdomínio ufac.br | Pedido ao NTI (doc 06) | 1 ano | R$ 0,00 | anual | R$ 0,00 | UFAC | `registrobr_dominio_ano` |
| Certificado TLS | Let's Encrypt, renovação automática (Caddy) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `letsencrypt_certificado` |
| E-mail das rotinas | Conta institucional Google da UFAC (SMTP) com o NTI | 1 ano | R$ 0,00 | anual | R$ 0,00 | UFAC | `ufac_email_google` |
| Monitor de disponibilidade de /saude | UptimeRobot, plano gratuito (50 monitores) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `uptimerobot_free` |
| Repositório e Actions | GitHub Free na organização da LASI | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `github_free_org` |
| Tiles do mapa | Servidor público do OpenStreetMap, dentro da política de uso (cache, atribuição, sem baixar em massa) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `p37_osm_politica_tiles` |
| Treinamento da equipe em OpenStreetMap | LearnOSM e onboarding do YouthMappers (material aberto) | 1 turma | R$ 0,00 | anual | R$ 0,00 | LASI | doc 05 |
| Servidor compartilhado | 1/7 de uma Magalu Cloud BV2-4-10 com os 7 MVPs (o Mapa usa ~81 MB, PRODUCAO.md §9) | 1 mês | R$ 11,86 | mensal, 12 meses | R$ 142,32 | LASI | `magalu_bv2_4_10_se1` |
| Domínio .br | Enquanto o NTI não cede o subdomínio; o endereço vai nos QR codes impressos | 1 ano | R$ 40,00 | anual | R$ 40,00 | LASI | `registrobr_dominio_ano` |
| Backups fora da máquina | Magalu Cloud Object Storage, 14 cópias diárias (< 250 MB) | 0,25 GiB-mês | R$ 0,10 | mensal, 12 meses | R$ 0,30 | LASI | `magalu_object_storage_se1` |
| Reposição de placas | 10% das instaladas por ano (risco R7) | 12 placas | R$ 10,99 | anual | R$ 131,88 | UFAC | `p37_placa_pvc_15x20` |
| Energia do piloto | 6 contadores ESP32 ligados 24 h (pior caso), tarifa B3 sem tributos | 1 mês | R$ 2,88 | mensal, 3 meses | R$ 8,64 | UFAC | `p37_esp32_corrente` |
| Kit lanche dos mapathons | 2 mapathons da Fase 1 (25 pessoas) e a OSMGeoWeek (40) | 90 pessoas | R$ 20,00 | anual | R$ 1.800,00 | LASI | `p37_kit_lanche_ac` |
| Apresentação em evento nacional | 1 estudante (State of the Map Brasil ou SBSI), passagem e estadia | 1 estudante | R$ 2.500,00 | anual | R$ 2.500,00 | edital | `ufac_auxilio_evento_discente_2026` |
| Bolsa PIBIT da frente F3 e da operação | R$ 700 por mês, 12 h por semana, 12 meses (edital PROPEG nº 14/2026) | 1 bolsista | R$ 700,00 | mensal, 12 meses | R$ 8.400,00 | edital | `ufac_pibiti_2026` |
| Reposição de placas 3D | 10% das instaladas por ano (risco R7), filamento e energia | 3 placas | R$ 3,85 | anual | R$ 11,55 | LASI | `p37_pla_mediana` |
| Volume extra para os arquivos enviados | Magalu Cloud Block Storage NVMe 1K: gravações, fotos, termos, fundos de planta, fotos das ocorrências e vídeos do guia 3D, e a cópia deles no backup local | 10 GiB-mês | R$ 0,58 | mensal, 12 meses | R$ 69,60 | LASI | `p37_magalu_block_nvme1k_se1` |
| Cópia dos arquivos enviados fora da máquina | Magalu Cloud Object Storage (2 GiB em 2027, PRODUCAO.md §11.2 e §13) | 2 GiB-mês | R$ 0,10 | mensal, 12 meses | R$ 2,40 | LASI | `magalu_object_storage_se1` |


**Escala (2028)**: R$ 21.797,22 por ano


| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total no ano | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Subdomínio ufac.br | Pedido ao NTI (doc 06) | 1 ano | R$ 0,00 | anual | R$ 0,00 | UFAC | `registrobr_dominio_ano` |
| Certificado TLS | Let's Encrypt, renovação automática (Caddy) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `letsencrypt_certificado` |
| E-mail das rotinas | Conta institucional Google da UFAC (SMTP) com o NTI | 1 ano | R$ 0,00 | anual | R$ 0,00 | UFAC | `ufac_email_google` |
| Monitor de disponibilidade de /saude | UptimeRobot, plano gratuito (50 monitores) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `uptimerobot_free` |
| Repositório e Actions | GitHub Free na organização da LASI | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `github_free_org` |
| Tiles do mapa | Servidor público do OpenStreetMap, dentro da política de uso (cache, atribuição, sem baixar em massa) | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `p37_osm_politica_tiles` |
| Treinamento da equipe em OpenStreetMap | LearnOSM e onboarding do YouthMappers (material aberto) | 1 turma | R$ 0,00 | anual | R$ 0,00 | LASI | doc 05 |
| Servidor próprio do Mapa | Magalu Cloud BV1-2-10 (1 vCPU, 2 GB, 10 GB): API para o Portal 3.4, tiles próprios e dois campi | 1 mês | R$ 44,99 | mensal, 12 meses | R$ 539,88 | LASI | `magalu_bv1_2_10_se1` |
| Domínio .br | Renovação | 1 ano | R$ 40,00 | anual | R$ 40,00 | LASI | `registrobr_dominio_ano` |
| Backups fora da máquina | Magalu Cloud Object Storage (dois campi: o dobro) | 0,50 GiB-mês | R$ 0,10 | mensal, 12 meses | R$ 0,60 | LASI | `magalu_object_storage_se1` |
| Tiles próprios | Arquivo de tiles no disco do servidor (TILE_DIR), sem custo a mais | 1 ano | R$ 0,00 | anual | R$ 0,00 | LASI | `p37_pmtiles_formato` |
| Energia do piloto | 6 contadores ESP32, ano inteiro | 1 mês | R$ 2,88 | mensal, 12 meses | R$ 34,56 | UFAC | `p37_esp32_corrente` |
| Reposição de placas | 10% das instaladas por ano | 42 placas | R$ 10,99 | anual | R$ 461,58 | UFAC | `p37_placa_pvc_15x20` |
| Kit lanche dos mapathons | OSMGeoWeek (40) e mapathon do Campus Floresta (25) | 65 pessoas | R$ 20,00 | anual | R$ 1.300,00 | LASI | `p37_kit_lanche_ac` |
| Relato em evento nacional | 1 estudante (doc 02, Fase 3) | 1 estudante | R$ 2.500,00 | anual | R$ 2.500,00 | edital | `ufac_auxilio_evento_discente_2026` |
| Bolsas PIBIT (Rio Branco e Campus Floresta) | R$ 700 por mês, 12 h por semana, 12 meses; uma por campus | 2 bolsistas | R$ 700,00 | mensal, 12 meses | R$ 16.800,00 | edital | `ufac_pibiti_2026` |
| Reposição de placas 3D | 10% das instaladas por ano (CCET e demais salas do NURCA) | 12 placas | R$ 3,85 | anual | R$ 46,20 | LASI | `p37_pla_mediana` |
| Volume extra para os arquivos enviados | Magalu Cloud Block Storage NVMe 1K no servidor próprio | 10 GiB-mês | R$ 0,58 | mensal, 12 meses | R$ 69,60 | LASI | `p37_magalu_block_nvme1k_se1` |
| Cópia dos arquivos enviados fora da máquina | Magalu Cloud Object Storage (dois campi: o dobro) | 4 GiB-mês | R$ 0,10 | mensal, 12 meses | R$ 4,80 | LASI | `magalu_object_storage_se1` |


Itens de valor zero continuam na tabela para mostrar quem cuida deles. O e-mail das rotinas usa a conta Google institucional da UFAC (`ufac_email_google`, precisa do NTI); sem ela, o Brevo gratuito manda 300 e-mails por dia (`brevo_free_emails_dia`), muito acima do que o app envia (cerca de 1.000 por ano, PRODUCAO.md §9). O GitHub Education dá o plano Team de graça se a LASI precisar (`github_education_team`).

### 4.2 Servidor

O PRODUCAO.md (seções 3 e 9) mediu o app com 81 MB de memória e recomenda 1 vCPU, 1 GB de RAM (2 GB se dividir a máquina) e 10 GB de disco. Opções, convertidas com a PTAX de novembro e IOF de 3,5% quando a liga paga com cartão (`iof_cartao_internacional`); se a UFAC pagar com o cartão institucional, o IOF é zero (`iof_cartao_orgao_publico`):


| Opção | Configuração | Preço publicado | R$ por mês | Fonte | Nota |
|---|---|---|---|---|---|
| VM do NTI | a combinar (1 vCPU, 1 a 2 GB) | sem preço publicado | R$ 0,00 | doc 05; PRODUCAO.md §3 | Sem custo direto para a liga; o custo institucional não é publicado |
| Oracle Cloud Always Free | até 2 OCPU Arm e 12 GB, 200 GB de disco | gratuito | R$ 0,00 | `oci_always_free_a1` | Instância ociosa por 7 dias pode ser recuperada pela Oracle |
| Parcela da máquina compartilhada (7 MVPs) | 1/7 de BV2-4-10 (2 vCPU, 4 GB) | R$ 82,99 por mês | R$ 11,86 | `magalu_bv2_4_10_se1` | Opção comum aos 7 documentos |
| Magalu Cloud BV1-1-10 | 1 vCPU, 1 GB, 10 GB (mínimo do PRODUCAO.md) | R$ 34,99 por mês | R$ 34,99 | `magalu_bv1_1_10_se1` | Em R$, com impostos |
| Magalu Cloud BV1-2-10 | 1 vCPU, 2 GB, 10 GB (recomendado do PRODUCAO.md) | R$ 44,99 por mês | R$ 44,99 | `magalu_bv1_2_10_se1` | Em R$, com impostos |
| AWS Lightsail 1 GB | 2 vCPU, 1 GB, IPv4, São Paulo | US$ 0,0094 por hora | R$ 40,23 | `aws_lightsail_1gb_sa` |  |
| AWS Lightsail 2 GB | 2 vCPU, 2 GB, IPv4, São Paulo | US$ 0,01612 por hora | R$ 68,99 | `aws_lightsail_2gb_sa` |  |
| Azure B1s | 1 vCPU, 1 GB, Brazil South | US$ 0,0168 por hora | R$ 71,90 | `azure_b1s_brazilsouth` | Sem disco gerenciado e sem IP público |
| Google Cloud e2-micro | 2 vCPU compartilhadas, 1 GB, São Paulo | US$ 0,0132963 por hora | R$ 56,91 | `gcp_e2_micro_sp` | Sem disco |
| DigitalOcean 1 GB | 1 vCPU, 1 GB (sem região no Brasil) | US$ 6 por mês | R$ 35,18 | `do_droplet_1gb` |  |
| DigitalOcean 2 GB | 2 vCPU, 2 GB (sem região no Brasil) | US$ 18 por mês | R$ 105,53 | `do_droplet_2gb_2vcpu` |  |


**Opção compartilhada (a mesma nos 7 documentos).** Os 7 MVPs cabem numa Magalu Cloud BV2-4-10 (`magalu_bv2_4_10_se1`, R$ 82,99 por mês): somam cerca de 2 GB de memória no pico. A parte de cada projeto é R$ 82,99 / 7 = **R$ 11,86 por mês**. É o servidor do Recomendado. No Escala, com a API para o Portal 3.4, tiles próprios e dois campi, o Mapa passa para uma BV1-2-10 só dele (`magalu_bv1_2_10_se1`, R$ 44,99). No Mínimo, a VM do NTI não custa nada para a liga; a Oracle Always Free também é R$ 0 (`oci_always_free_a1`), mas pode recuperar instâncias ociosas.

Backups: 14 cópias diárias somam menos de 250 MB (PRODUCAO.md §9). No armazenamento de objetos da Magalu (`magalu_object_storage_se1`, R$ 0,10 por GiB-mês) isso dá R$ 0,03 por mês. Domínio: o subdomínio ufac.br do NTI é R$ 0; um .br custa R$ 40,00 por ano (`registrobr_dominio_ano`). TLS pelo Let's Encrypt, R$ 0 (`letsencrypt_certificado`). Monitor de /saude no UptimeRobot gratuito (`uptimerobot_free`).

**Arquivos enviados (expansão).** Gravações, fotos e termos das histórias, fotos dos pontos e dos bens e os fundos das plantas ficam no disco do servidor e entram no backup, em cópia incremental (PRODUCAO.md, seção 11.2): cerca de 2 GiB em 2027 (premissa da integração), o dobro com a cópia local. Como o disco de 10 GB da máquina compartilhada é dos 7 MVPs, o Recomendado acrescenta um volume de 10 GiB (Magalu Cloud Block Storage NVMe 1K, R$ 0,58 por GiB-mês, `p37_magalu_block_nvme1k_se1`, consulta de 06/12/2026): R$ 5,80 por mês. A cópia fora da máquina vai para o armazenamento de objetos: R$ 0,20 por mês (R$ 0,40 no Escala, com dois campi). No Mínimo, os arquivos ficam no disco da VM e no armazenamento de backups do NTI (R$ 0).

### 4.3 Tiles do mapa: servidor público do OSM ou tiles próprios

O fundo do mapa (as imagens quadradas, os tiles) vem hoje de tile.openstreetmap.org. A política de uso da OSMF (`p37_osm_politica_tiles`) aceita o uso normal com atribuição, User-Agent identificado e cache, mas proíbe baixar tiles em massa ou oferecer pré-carga, diz que não há garantia de serviço e que pode bloquear sem aviso quem degradar o serviço. Para o lançamento na recepção de 2027.2, o PRODUCAO.md (seção 8) já pede tiles próprios ou do NTI.


| Opção | Custo | Fonte | Como funciona |
|---|---|---|---|
| Servidor público do OpenStreetMap | R$ 0 | `p37_osm_politica_tiles` | Atribuição, User-Agent e cache; proibido baixar em massa ou pré-carregar; sem garantia ("no SLA") e pode bloquear sem aviso. Serve o MVP e o uso normal (meta K5 de 2.000 sessões por mês). |
| Tiles próprios no servidor do Mapa (TILE_DIR) | R$ 0 a mais (disco do servidor) | `p37_pmtiles_formato` | O app já serve /tiles/{z}/{x}/{y}.png com TILE_DIR (CONFORMIDADE A13). Um arquivo PMTiles é um arquivo único servido como estático; o recorte do campus ocupa pouco do disco de 10 GB. Pede horas da F2 para gerar e atualizar. |
| PMTiles em armazenamento de objetos | R$ 0,10 por GiB-mês | `magalu_object_storage_se1` | Alternativa ao disco do servidor; a leitura usa pedidos HTTP Range, então o servidor de arquivos precisa aceitar Range. |
| MapTiler Cloud Flex | US$ 30 por mês = R$ 175,88 com IOF do cartão | `p37_maptiler_flex` | Serviço pago, só se o tráfego passar do que a política do OSM aceita e o NTI não puder servir os tiles. O plano gratuito é para uso não comercial e põe o logo no mapa. |


O custo de tiles próprios é de horas da F2, não de dinheiro: o recorte do campus é pequeno perto dos 10 GB do servidor. Não medimos o tamanho do arquivo de tiles do campus; quando a F2 gerar o arquivo, o valor real entra no PRODUCAO.md.

### 4.4 Energia

O servidor na nuvem já inclui a energia. O que consome energia da UFAC é o piloto: 6 contadores ESP32 ligados 24 horas. No pior caso (Wi-Fi transmitindo o tempo todo, 240 mA a 3,3 V pela folha de dados da Espressif, `p37_esp32_corrente`) cada um gasta 0,792 W; os 6 somam 3,47 kWh por mês. Na tarifa B3 da Energisa Acre sem tributos, R$ 829,71 por MWh (`energisa_b3_tusd_2026` e `energisa_b3_te_2026`), isso dá R$ 2,88 por mês. O campus provavelmente é do grupo A (A4 verde fora de ponta, R$ 269,33 por MWh, `energisa_a4_verde_fponta_tusd_2026` e `energisa_a4_verde_fponta_te_2026`), o que daria R$ 0,93; isso não está confirmado. As duas tarifas valem até 12/12/2026 e mudam no reajuste de 13/12/2026.

### 4.5 Manutenção

A manutenção é feita pela equipe: 202 horas por ano de tarefas recorrentes no Recomendado (avisos, revisão, QR codes, grade, piloto, operação e registros, PRODUCAO.md §10). Ela entra como horas na seção 5 e como economia na seção 7. Atualizar o código e rodar as migrações também faz parte da operação do servidor (PRODUCAO.md, seção 6).

### 4.6 Imagem aérea e opções fora dos totais

**Imagem aérea (rodada 4, 07/12/2026).** A camada "Vista aérea" do mapa 3D usa uma cena do satélite CBERS-4A (câmera WPM, produto fundido de 2 m por pixel, 06/07/2025), publicada pelo INPE no Brazil Data Cube com licença CC BY 4.0 (`p37_cbers4a_inpe_bdc`): custo zero, com o crédito do INPE no canto do mapa. O recorte do campus fica guardado no app; nada é baixado de fora. Antes dela, o OpenAerialMap não tinha imagem do campus, a Esri pede conta e proíbe guardar a imagem e o Sentinel-2 tem 10 m por pixel.

**Opções.** Para mais detalhe que 2 m (telhados, calçadas, vagas), há três caminhos de foto aérea; nenhum entra nos totais dos cenários. O doc 10 (seção 2) só admite drone se a base estiver muito ruim, com autorização da PREFCAM e da segurança e as regras da ANAC (cadastro no SISANT, RBAC-E nº 94) e do DECEA (SARPAS); o equipamento precisa ser homologado pela ANATEL. A área do campus é de 1,34 km² (relação 9579465 do OSM). O guia 3D pelo QR (rodada 4) pode mostrar o vídeo de uma pessoa gravado com fundo verde: o fundo também fica como opção, porque uma parede lisa pintada de verde serve.

| Item | Especificação | Quantidade | Valor unitário | Recorrência | Total | Pagador | Fonte |
|---|---|---|---|---|---|---|---|
| Foto aérea: aerolevantamento contratado | Aerofotogrametria com processamento (CATSER 930): R$ 6.750,00 por 1,47 km² (Prefeitura de Ibiam/SC, 2026), nos 1,34 km² do campus | 1,34 km² | R$ 4.591,84 | única | R$ 6.154,35 | UFAC | `p37_aerofotogrametria_ibiam_2026` |
| Foto aérea: drone próprio para mapeamento | 4 motores, câmera de 20 MP com sensor de 1 polegada (item 614916); processamento em software livre (OpenDroneMap); SISANT e DECEA | 1 drone | R$ 13.337,00 | única | R$ 13.337,00 | UFAC | `p37_drone_20mp_mediana` |
| Foto aérea: parceiro com drone | Unidade da UFAC ou órgão com drone de mapeamento (ex.: secretaria do Estado do Acre com 4 drones de asa fixa, 26/11/2026), por acordo | 1 levantamento | R$ 0,00 | única | R$ 0,00 | parceiro | `p37_drone_seict_ac_2026` |
| Guia 3D: fundo verde para gravar a pessoa | Fundo chroma key 2 x 3 m de poliéster (uma loja; a cotar no Compras.gov.br); uma parede lisa pintada de verde também serve | 1 fundo | R$ 139,99 | única | R$ 139,99 | LASI | `p37_fundo_chroma_key` |

O preço do aerolevantamento vem de uma compra só (Prefeitura de Ibiam/SC, abril de 2026: 1,47 km² com o processamento): no último ano o serviço de aerofotogrametria do catálogo federal (item 930) teve 4 compras e as outras três têm outro escopo (`p37_aerofotogrametria_ibiam_2026`). O drone é a mediana de 13 compras de universidades e institutos federais do último ano (`p37_drone_20mp_mediana`); o processamento das fotos em ortomosaico pode ser feito com software livre (OpenDroneMap), e os tiles servidos pelo próprio app (`ORTOFOTO_URL=/tiles/{z}/{x}/{y}.png`, PRODUCAO.md, seção 11.8). Antes de comprar, um parceiro com drone sai mais barato: em 26/11/2026 uma secretaria do Estado do Acre comprou 4 drones de asa fixa para mapeamento (`p37_drone_seict_ac_2026`). O fundo verde tem o preço de uma loja só (`p37_fundo_chroma_key`, 08/12/2026), a cotar no Compras.gov.br antes de comprar; gravar e transcrever um vídeo de 90 s leva cerca de 1 hora da equipe (premissa do pacote do guia 3D, a conferir no primeiro).

## 5. Pessoas e bolsas

Papéis e carga do doc 04 (seção 2):


| Papel | Quantidade | Carga semanal | O que faz no Mapa |
|---|---|---|---|
| Coordenador(a) docente | 1 | 2 h | Registro na Paec, ofícios no SEI, RIPD, certificados (servidor: custo econômico) |
| Líder do projeto (discente) | 1 | 6 a 8 h | Backlog, contato com setores, relatórios |
| Gestor(a) ágil | 1 | 3 a 4 h | Sprints, atas, indicadores, Registros |
| F1 Cartografia e Dados | 3 a 4 | 4 a 6 h | Mapathons, OSM, dicionário, levantamento em campo |
| F2 Web/PWA | 3 a 4 | 4 a 6 h | App, QR codes, servidor, tiles |
| F3 Ocupação e IoT (Fase 2) | 2 a 3 | 4 a 6 h | Piloto, contadores, privacidade técnica |
| F4 Gestão Espacial e Integração | 1 a 2 | 3 a 4 h | PREFCAM, NURCA, PROGRAD, painel de ocupação |
| Comunicação e Parcerias; Tesouraria | 1 + 1 | 2 a 3 h; 1 a 2 h | ASCOM, YouthMappers; compras pela PRAD |


Horas recorrentes do sistema em produção (PRODUCAO.md, seção 10, teto de cada faixa), por ano:


| Tarefa | Quem | 2027 (Rio Branco) | 2028 (Rio Branco) | 2028 (Campus Floresta) |
|---|---|---|---|---|
| Responder os avisos de erro em até 15 dias (K7) | F1 e F4 | 104,0 | 104,0 | 104,0 |
| Levantamento em campo das salas (K2) | F1 e F4 | 35,0 | 0,0 | 35,0 |
| Revisão semestral do cadastro com a PREFCAM (K4) | F1, F4 e PREFCAM | 20,0 | 20,0 | 20,0 |
| Mapathons (evento e preparação) | F1 | 24,0 | 8,0 | 8,0 |
| QR codes: instalar, conferir e repor (K6) | F2 | 12,0 | 12,0 | 12,0 |
| Grade do NURCA e painel para a reunião (K9) | F4 | 6,0 | 6,0 | 6,0 |
| Piloto: checklist dos contadores, alertas e calibração (K10) | F3 | 24,0 | 24,0 | 0,0 |
| Operação do servidor e teste de restauração | F2 (admin) | 30,0 | 30,0 | 0,0 |
| Registros (reuniões, mapathons, aprovações) | Gestor(a) ágil | 6,0 | 6,0 | 6,0 |
| **Total** |  | **261,0** | **210,0** | **191,0** |
| Por semana (÷ 52) |  | 5,02 | 4,04 | 3,67 |


A preparação dos mapathons (4 h por evento) é premissa da equipe LASI: o PRODUCAO.md diz "+ preparação" sem número. No Campus Floresta, as tarefas de campo se repetem (levantamento, avisos, revisão, QR codes, grade, registros) e o servidor e o piloto continuam únicos (premissa da equipe LASI).

O trabalho de campo da expansão (plantas internas, vagas dos estacionamentos, laboratórios, histórias e placas 3D; horas por item no PRODUCAO.md, seção 10) não entra nesta tabela, porque depende de quantos prédios e histórias a equipe escolher fazer. Exemplo (premissa da integração): as plantas dos 9 prédios com salas já ligadas ao cadastro, com 2 andares cada e 3,25 h por andar (levantamento, desenho e revisão), as vagas e os laboratórios (5,5 h) e 10 histórias de 2,5 h somam 89,0 h em 2027; com elas, a carga fica em 6,73 h por semana e o número de bolsistas não muda.

**Bolsa.** O doc 05 prevê uma bolsa de iniciação científica para a frente F3 (Ocupação e IoT). O edital que serve é o PIBIT/UFAC ([Edital PROPEG nº 14/2026](https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-iniciacao-cientifica-desenvolvimento-tecnologico-e-inovacao-2026-2027/edital-propeg-n-14_2026-pibit.pdf)): R$ 700,00 por mês (`ufac_pibiti_2026`), 12 meses de setembro a agosto e 12 horas por semana (`p37_pibit_2026_carga`); são 12 bolsas na UFAC e cada orientador(a) tem 1 cota e 1 voluntário. O PIBIC ([Edital PROPEG nº 12/2026](https://www3.ufac.br/propeg/2026/edital-propeg-no-12-2026-pibic-programa-institucional-de-iniciacao-cientifica-2026-2027/edital-propeg-n-12_2026-pibic.pdf)) paga o mesmo valor com a mesma carga e tem 215 bolsas (`p37_pibic_2026_carga`). Número de bolsistas = horas por semana ÷ 12 h do edital, arredondado para cima: em 2027, 5,02 h ÷ 12 = 0,42, ou seja, **1 bolsista**; em 2028, um por campus (4,04 h e 3,67 h por semana), **2 bolsistas**, porque o trabalho de campo em Cruzeiro do Sul não se faz de Rio Branco. A bolsa paga 12 h; o resto da carga do doc 04 é voluntária. Bolsa não é salário: não há encargos (`norma_lei10973_art9`, `norma_lei11788_art3`), por isso entra pelo valor de face.

**Alternativa voluntária (Mínimo).** Toda a equipe pode ser voluntária, com certificado de extensão pela PROEX no fluxo contínuo ([Edital PROEX nº 01/2026](https://www3.ufac.br/proex/2026/edital-daex-proex-no-01-2026-apoio-a-realizacao-de-acoes-de-extensao-fluxo-continuo), até 350 h por certificado de ação, doc 04 §7) e horas de AACC. A ação de extensão não recebe dinheiro (doc 05, premissa 4).

**Tempo de servidores (custo econômico).** A UFAC já paga esses salários; o valor mostra quanto do tempo deles o projeto usa, e não entra nos totais em dinheiro:


| Quem | Horas por ano | Custo-hora | Mínimo e Recomendado | Escala |
|---|---|---|---|---|
| Coordenação docente (doc 04: 2 h por semana) | 104 | R$ 119,73 (`doc_rt_de_a1_doutorado_2026`) | R$ 12.451,92 | R$ 24.903,84 (mais um(a) coordenador(a) no Campus Floresta, premissa) |
| PREFCAM na revisão de dados (doc 04: 1 h por semestre) | 2 | R$ 49,67 (`tae_e_inicial_2026`) | R$ 99,34 | R$ 198,68 (também a direção do Campus Floresta) |
| **Total** |  |  | **R$ 12.551,26** | **R$ 25.102,52** |


O custo-hora segue o método da base comum: (remuneração x (13 + 1/3) x 1,28 + 12 x R$ 1.192,00) ÷ 12 ÷ 173,33 h (`aux_alimentacao_2026`, `rpps_contribuicao_uniao`, `servidor_jornada_semanal`).

## 6. Laboratório

O Mapa do Campus **não precisa de laboratório próprio**: o trabalho é no campo (celular e trena) e no computador de cada pessoa da equipe, e o piloto fica instalado no espaço escolhido com o NTI. Por isso só aparece a opção de uma bancada numa sala que já existe (sala da LASI ou do CCET), com o armário para guardar o kit. Construir uma sala não faz sentido para este projeto.


| Item | Quantidade | Valor unitário | Total | Fonte |
|---|---|---|---|---|
| Sala existente da LASI ou do CCET (bancada compartilhada) | 1 | R$ 0,00 | R$ 0,00 | premissa da equipe LASI |
| Armário de aço para guardar o kit de campo e o piloto | 1 | R$ 1.098,93 | R$ 1.098,93 | `compra_armario_aco_ufpa_2026` |
| Trenas laser (kit de campo) | 2 | R$ 160,00 | R$ 320,00 | `p37_trena_laser_40m` |
| Placas ESP32 | 6 | R$ 47,45 | R$ 284,70 | `p37_esp32_modulo` |
| Sensores PIR HC-SR501 | 6 | R$ 12,00 | R$ 72,00 | `p37_pir_mediana` |
| Sensores ToF VL53L1X | 4 | R$ 121,16 | R$ 484,64 | `p37_tof_vl53l1x_usinainfo` |
| Fontes USB 5 V | 6 | R$ 15,77 | R$ 94,62 | `p37_fonte_5v_usb` |
| Filamento PLA dos cases | 0,50 | R$ 111,00 | R$ 55,50 | `p37_pla_mediana` |
| **Total** |  |  | **R$ 2.410,39** |  |


A maior parte desse total já está no Recomendado (trenas e kit do piloto); só o armário é a mais. Custo por mês depois de pronta: a energia do piloto, R$ 2,88 na tarifa B3 (3,47 kWh, seção 4.4).

## 7. Quanto economiza

| O que deixa de ser gasto | Mínimo | Recomendado (2027) | Escala (2028) | Como foi calculado |
|---|---|---|---|---|
| Manutenção do mapa e do cadastro feita pela equipe, sem contratar empresa | R$ 30.300,00 | R$ 30.300,00 | R$ 52.500,00 | Horas por ano das tarefas recorrentes do PRODUCAO.md §10 (avisos, revisão, QR, grade, piloto, operação, registros) x R$ 150,00 por hora de serviço técnico (contrato MGI); com o teto de R$ 180,00 seria 20% a mais |
| Licença de plataforma comercial de mapa de campus evitada | R$ 5.777,79 | R$ 5.777,79 | R$ 11.555,58 | US$ 85 por mapa por mês (Mappedin Advanced, preço de lista mínimo) x 12 x PTAX, paga pela UFAC (IOF 0%); no Escala, 2 mapas (Rio Branco e Campus Floresta) |
| Horas de servidores para montar à mão a ocupação das salas | R$ 794,72 | R$ 794,72 | R$ 794,72 | 8 h por semestre (premissa) x 2 semestres x R$ 49,67 por hora de TAE; o painel de ocupação faz a conta |
| Tempo dos calouros procurando salas (economia de tempo, não é dinheiro) | R$ 3.210,58 | R$ 3.210,58 | R$ 3.210,58 | 2.650 vagas x 54% que usam o mapa x 10 min (premissa) = 238,5 h x R$ 13,46 por hora (valor da hora de estudante pela bolsa PIBIT: R$ 700 / 52 h por mês) |
| Mapa impresso de bolso que não precisa ser feito | R$ 901,00 | R$ 901,00 | R$ 901,00 | Premissa da equipe LASI: 1 folheto 15 x 21 cm por vaga ofertada x R$ 0,34 (mediana de compras públicas); só vale se a recepção fosse imprimir mapa |
| **Total por ano** | **R$ 40.984,09** | **R$ 40.984,09** | **R$ 68.961,88** |  |


Fontes das linhas: horas do PRODUCAO.md §10 e `contrato_hst_agil_mgi_2026` (R$ 150,00) e `contrato_hst_manutencao_ufmg_2026` (R$ 180,00); preço do Mappedin em `p37_mappedin_advanced` (os planos Plus e Pro custam US$ 25 e US$ 165 por mapa por mês; o Concept3D e o MazeMap não publicam preço, e a página de preços do Mappedin diz que campus com vários prédios têm preço sob consulta, `p37_mappedin_pricing`); custo-hora de TAE (`tae_e_inicial_2026`); vagas em `p37_ufac_vagas_2022`; uso do mapa na primeira semana em `p37_concept3d_primeira_semana` (dado de fornecedor); folheto em `p37_folheto_15x21`.

A linha dos calouros é tempo, não dinheiro que volta ao caixa: 238,5 horas por ano valorizadas a R$ 13,46 por hora, o valor da hora de estudante pela bolsa (R$ 700 ÷ 52 h por mês). A linha do mapa impresso só vale se a alternativa fosse imprimir um mapa por calouro. Sem essas duas linhas, a economia do Recomendado fica em R$ 36.872,51 por ano. O estudo da UNSW citado no doc 01 fala em até 52% de economia no custo de salas com alocação pela presença real; não contamos isso porque depende de decisões da PROGRAD que o mapa só informa.

Comparação de mercado: manter o sistema com um programador CLT custaria R$ 6.124,29 de salário de admissão (`mercado_programador_br`) x 1,62 (`clt_encargos_in5_submodulo22`) = R$ 9.921,35 por mês, R$ 119.056,20 por ano. As horas contratadas (linha 1) são a régua mais barata e por isso a usada.


### Quanto valeria contratar este software


Pelo COCOMO II.2000 com todos os fatores nominais (Model Definition Manual, Boehm et al., USC; `p37_cocomo_constantes` e `p37_cocomo_152h`): o app tem 25.375 linhas de código (medir_codigo.py em 06/12/2026, depois da expansão, sem testes nem deploy; eram 11.280 em 05/12/2026). E = 0,91 + 0,01 x 18,97 = 1,0997; esforço = 2,94 x 25,375^E = **102,98 pessoas-mês**; prazo = 3,67 x PM^(0,28 + 0,2 x (E - 0,91)) = **16,0 meses**; horas = PM x 152 = 15.654 h. A R$ 150,00 a R$ 180,00 por hora de serviço técnico, contratar o mesmo software custaria de **R$ 2.348.050,92 a R$ 2.817.661,11**. Esse valor não é economia por ano: é quanto o que já está pronto valeria se fosse encomendado.

## 8. Como alavancar

O Escala é a Fase 3 dos documentos (2028, doc 02): Campus Floresta em Cruzeiro do Sul com o LabGAMA, API para o Portal Acadêmico (3.4), conjunto de dados aberto publicado e a rotina de atualização passada para um setor da UFAC. O que muda e quando:

- **Jan a jun/2028**: mapa do Campus Floresta (mapathon com 25 pessoas, levantamento em campo, 1 trena, banner e cartazes), segunda bolsa PIBIT com orientador(a) no Campus Floresta, servidor próprio (BV1-2-10) com tiles próprios e a API para o Portal 3.4.
- **Jul a dez/2028**: placas nas 300 portas restantes (laboratórios, setores e Campus Floresta, número do doc 05 a confirmar com a PREFCAM), publicação dos dados abertos e relato num evento nacional.
- Gasto de 2028: R$ 4.335,33 de implantação e R$ 21.797,22 por ano, R$ 26.132,55 no total.

De onde pode vir o dinheiro, por necessidade:


| Necessidade | Fonte | Situação |
|---|---|---|
| Bolsa da frente F3 e da operação (12 meses) | [Edital PROPEG nº 14/2026, PIBIT/UFAC](https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-iniciacao-cientifica-desenvolvimento-tecnologico-e-inovacao-2026-2027/edital-propeg-n-14_2026-pibit.pdf): R$ 700,00, 12 meses, 12 h por semana, 12 bolsas; ou o [PIBIC](https://www3.ufac.br/propeg/2026/edital-propeg-no-12-2026-pibic-programa-institucional-de-iniciacao-cientifica-2026-2027/edital-propeg-n-12_2026-pibic.pdf) (215 bolsas) | A edição 2026/2027 abriu em maio/2026 e as bolsas começaram em 01/09/2026; a de 2027/2028 deve seguir o mesmo calendário. Exige docente orientador(a) com 40 h ou dedicação exclusiva e plano de trabalho |
| Placas com QR code de todas as salas | PREFCAM e PROPLAN (interesse direto da gestão, doc 05), compra pela PRAD | Proposta com o painel de ocupação planejada na Fase 2 |
| Kit do piloto (ESP32, sensores, fontes) | Compra pela PRAD com tombamento, recurso do CCET ou da PROPLAN; empréstimo de kits da Engenharia Elétrica (doc 05) | Só se o NTI não exportar o Wi-Fi (opção A, R$ 0) |
| Lanche dos mapathons | Apoio do CCET ou da PROEX a evento de extensão; a ação registrada no [fluxo contínuo](https://www3.ufac.br/proex/2026/edital-daex-proex-no-01-2026-apoio-a-realizacao-de-acoes-de-extensao-fluxo-continuo) não recebe recurso, só certificação | Pedido por evento; sem apoio, o mapathon acontece sem lanche |
| Apresentação em evento nacional | [Edital Daex/Proex nº 11/2026](https://www3.ufac.br/proex/2026/edital-daex-proex-no-11-2026-apoio-para-apresentacao-de-trabalhos-em-eventos): até R$ 2.500,00 por discente do Campus Rio Branco e R$ 3.000,00 do Campus Floresta, parcela única (`ufac_auxilio_evento_discente_2026`) | Edital anual; até 30 discentes em 2026 |
| Bolsas para mapathons nos bairros (setembro a dezembro) | [Edital Daex/Proex nº 14/2026, Ações Regionais](https://www3.ufac.br/proex/2026/edital-daex-proex-n-o-14-2026-acoes-regionais-de-extensao-universitaria/edital-regional.pdf): 2 bolsistas por 4 meses, R$ 700,00 | Só para ações nos bairros listados no edital (ex.: Cidade do Povo): serve a um mapathon do bairro com a comunidade, não ao campus |
| Campus Floresta, API e dados abertos (2028) | [FAPAC](https://fapac.ac.gov.br/) (editais estaduais); [CNPq](https://www.gov.br/cnpq/pt-br) (chamadas de extensão e popularização da ciência); P&D da Lei nº 8.387/1991 via CAPDA/SUFRAMA: a UFAC é ICT credenciada (Resolução nº 47/2024/CAPDA, [lista de ICTs](https://www.gov.br/suframa/pt-br/assuntos/pdi/capda/credenciadas/icts), consultada em 05/12/2026) | Acompanhar com a coordenação docente; não há chamada aberta para o tema em dez/2026 |
| Servidor, domínio e backups | Caixa da LASI (R$ 11,86 por mês, R$ 40,00 por ano e R$ 0,03 por mês) ou VM do NTI sem custo direto | Decisão da diretoria da LASI |
| Trabalho de campo e comunidade | Rede YouthMappers e comunidade OSM Brasil (doc 05 e doc 08): apoios a trabalho de campo e material de mapathon | Edições futuras a confirmar; pedido do capítulo da UFAC |


Fontes gerais da liga: `00_GERAL_LASI/04_Fontes_de_Financiamento_e_Editais.md`.

## 9. Comparação com o orçamento de outubro

| Item | Outubro (doc 05) | Agora (05/12/2026) | O que mudou e por quê |
|---|---|---|---|
| Adesivos com QR do CCET | R$ 112,00 por cento de adesivos 5 x 5 cm (Fenix Design Studio) | Placa PVC 15 x 20 cm a R$ 10,99 no Recomendado; adesivo 14 x 12 cm a R$ 4,25 no Mínimo | Placa resiste mais (risco R7). Preços de compras públicas (IN 65/2021) |
| QR das demais salas | 300 adesivos (estimativa da equipe) | 81 placas em 2027 (95 salas do NURCA menos as 14 do CCET) e 300 portas em 2028 | O MVP já conhece as 95 salas do NURCA; os 300 ficam para laboratórios, setores e Campus Floresta |
| Lanche dos mapathons | R$ 12,00 por pessoa (estimativa) | R$ 20,00 por pessoa (kit lanche, `p37_kit_lanche_ac`) | Mediana de 3 compras no Acre no último ano |
| Banner em lona 90 x 120 cm | R$ 103,00 (gráfica on-line, frete à parte) | R$ 48,34 (`p37_banner_lona_90x120`) | Mediana de 26 compras de universidades e institutos federais |
| Placa ESP32 | R$ 51,00 (Digikits) | R$ 47,45 (`p37_esp32_modulo`); Digikits hoje R$ 48,90 | Mediana de 12 compras de universidades e institutos federais |
| Sensor PIR HC-SR501 | R$ 12,00 (Digikits) | R$ 12,00 (`p37_pir_mediana`) | Mediana de 5 lojas: não mudou |
| Sensor ToF VL53L1X | R$ 60,00 (estimativa, preço não localizado) | R$ 121,16 (`p37_tof_vl53l1x_usinainfo`) | Preço real de uma loja com estoque; dobrou |
| Fonte USB 5 V | R$ 25,00 (estimativa) | R$ 15,77 (`p37_fonte_5v_usb`) | Mediana de 3 compras |
| Cases dos sensores | R$ 50,00 (estimativa) | R$ 55,50 (0,5 kg x R$ 111,00, `p37_pla_mediana`) | Mediana de 3 lojas |
| Cartazes A3 | R$ 4,00 (estimativa) | R$ 4,22 (`p37_cartaz_a3`) | Mediana de 8 compras de até 1.000 unidades |
| Bolsa de iniciação científica | R$ 700 x 12 (tabela do CNPq) | R$ 700 x 12, PIBIT UFAC, 12 h por semana | Edital PROPEG nº 14/2026; no Escala, uma bolsa por campus |
| Passagem e hospedagem no evento | R$ 2.500,00 + 3 diárias de R$ 250,00 (estimativas) | R$ 2.500,00 (`ufac_auxilio_evento_discente_2026`) | Auxílio do Edital Proex nº 11/2026, parcela única |
| Hospedagem do app | GitHub Pages e VM do NTI ou VPS do 3.4 (R$ 0) | R$ 11,86 por mês (parcela da máquina dos 7 MVPs), domínio R$ 40,00 por ano, backup R$ 0,03 por mês | O app precisa de servidor (cadastro, avisos, ocupação, contas: CONFORMIDADE O02) |
| Reserva técnica | R$ 80,00 + R$ 400,00 | 10% das compras de implantação | Mesma ideia, agora proporcional |
| Itens da expansão (dez/2026) | - | Placas 3D com Braille (filamento e energia), volume e cópia dos arquivos enviados; foto aérea como opção fora dos totais | Pedido da equipe LASI de 05/12/2026 (CONFORMIDADE.md, linhas XA, XB e XC) |
| Itens da rodada 4 (dez/2026) | - | Imagem aérea do satélite CBERS-4A (R$ 0), cópia dos arquivos enviados de 1 para 2 GiB; fundo verde do guia 3D como opção | Pedido da equipe LASI de 07/12/2026 (CONFORMIDADE.md, linhas XM e XH) |
| Itens novos | - | Trenas laser, reposição de placas, energia do piloto, backups | Vieram do PRODUCAO.md (levantamento em campo, backups) e do doc 09 (risco R7) |
| Total | R$ 14.699,00 (nov/2026 a 2028) | R$ 16.209,61 (2027) + R$ 26.132,55 (2028) | Servidor, placas para as 95 salas e duas bolsas no Escala |


O orçamento de outubro somava R$ 895,00 no MVP e R$ 13.804,00 na Expansão (R$ 8.400,00 de bolsa), R$ 14.699,00 de nov/2026 a 2028. Agora, o Recomendado (2027) soma R$ 16.209,61 e o Escala (2028) R$ 26.132,55: R$ 42.342,16 nos dois anos. A diferença vem de três coisas: o servidor passou a ser necessário (o app não é site estático), as placas cobrem as 95 salas do NURCA já em 2027 e o Escala tem duas bolsas (uma por campus). Os itens que eram "estimativa da equipe" agora têm fonte.

## 10. Premissas e método

- **Câmbio**: US$ 1 = R$ 5,6645, média da PTAX de novembro/2026 (`ptax_usd_media_202611`); € 1 = R$ 6,2574 (`ptax_eur_media_202611`). Não há item em euro.
- **IOF**: 3,5% quando a liga ou uma pessoa paga com cartão (`iof_cartao_internacional`); 0% quando a UFAC paga com o cartão institucional (`iof_cartao_orgao_publico`). A planilha escolhe pelo pagador de cada linha.
- **Bolsas**: R$ 700,00 por mês, 12 meses e 12 h por semana (editais PROPEG nº 12 e 14/2026). Sem encargos.
- **Custo-hora de servidor**: TAE nível E, padrão 1, sem IQ, R$ 49,67; docente Classe A, DE, doutorado, R$ 119,73 (método da base comum). Só como custo econômico.
- **Mercado**: CLT = salário x 1,62 (`clt_encargos_in5_submodulo22`); serviço técnico contratado de R$ 150,00 a R$ 180,00 por hora.
- **Preços** (IN SEGES/ME nº 65/2021): compras públicas do último ano (05/12/2025 a 05/12/2026, art. 5º, II; os da expansão, 06/12/2025 a 06/12/2026), conjunto de universidades e institutos federais quando há 3 ou mais preços, senão todas as compras públicas; mediana (art. 6º). Compras de milhares de unidades ficaram de fora quando a nossa quantidade é pequena (art. 6º, § 4º). Sem compra pública, 3 lojas com data e hora (art. 5º, III). Com menos de 3 preços, a justificativa está na linha (art. 6º, § 5º, `p37_in65_art6_par5`): só o sensor ToF.
- **Arredondamento**: valores unitários com 2 casas; totais somados sem arredondar e arredondados no fim.
- **Custo por mês** = custo recorrente do ano ÷ 12. **Primeiro ano** = implantação + custo do ano.
- **Escala** = gasto de 2028, com o Recomendado já feito em 2027.
- **Energia**: Energisa Acre B3 sem tributos, válida até 12/12/2026; a tarifa muda em 13/12/2026.

Premissas da equipe LASI (cada uma com o motivo; mudam na aba Premissas da planilha):


| Premissa | Valor | Por quê |
|---|---|---|
| Semanas por ano | 52 semanas | Convenção: as horas semanais do doc 04 e do PRODUCAO.md valem o ano todo, como na base comum (40 h x 52 / 12). |
| MVPs na máquina compartilhada | 7 MVPs | Convenção comum: os 7 MVPs somam cerca de 2 GB de memória no pico. |
| Portas a mais na Fase 3 (laboratórios, setores e Campus Floresta) | 300 placas | Estimativa da equipe no doc 05 (300 adesivos para as demais salas), mantida até a PREFCAM mandar a lista oficial. |
| Reposição de placas por ano (vandalismo e desgaste, risco R7) | 10% | Premissa da equipe LASI: o doc 09 pede reposição semestral, mas não diz quantas; 10% ao ano até o inventário do app (/equipe/qrcodes) dar o número real. |
| Reserva para frete e variação de preço | 10% | O doc 05 usava cerca de 10% dos itens pagos; premissa da equipe LASI. |
| Participantes do mapathon do Campus Floresta (2028) | 25 pessoas | Premissa da equipe LASI: mesmo tamanho dos mapathons da Fase 1. |
| Trenas laser do kit de campo (Rio Branco) | 2 trenas | Premissa da equipe LASI: uma por dupla de levantamento (PRODUCAO.md, seção 10: 25 a 35 h de campo). |
| Minutos poupados por calouro que usa o mapa | 10 minutos | Premissa da equipe LASI: uma procura de sala a menos na primeira semana. Não há medição na UFAC; o K5 e os avisos ajudam a conferir. |
| Horas de servidor para montar à mão a ocupação das salas | 8 horas por semestre | Premissa da equipe LASI: um dia de trabalho por semestre para passar o PDF do NURCA (95 salas, 3 turnos) para planilha e calcular a taxa de reserva, que o painel faz sozinho. |
| Preparação de cada mapathon | 4 horas por evento | Premissa da equipe LASI: o PRODUCAO.md diz "+ preparação" sem número; igual à duração do evento. |
| Tempo de impressão de uma placa 3D | 2,80 horas por placa | Premissa do placa3d.py (12 g por hora, mais 10 min de aquecimento e troca de cor): 161 a 168 min para as mesmas 14 salas; usa 168 min. O fatiador dá o tempo real. |
| Arquivos enviados em 2027 (gravações, fotos, termos, fundos de planta, fotos das ocorrências e vídeos do guia 3D) | 2 GiB | Estimativa de 08/12/2026: os 0,6 GiB da integração (30 histórias de 4,5 MB, 100 fotos de pontos de 0,8 MB, 40 fundos de planta de 1,5 MB e 600 fotos de bens de 0,6 MB), mais as fotos das ocorrências (cerca de 0,2 GiB: 50 por mês com 1,5 foto de 0,3 MB, apagadas 180 dias depois do fechamento) e 20 vídeos de pessoa do guia 3D de 20 MB (0,4 GiB): cerca de 1,2 GiB; arredondado para 2 GiB. |
| Volume extra no servidor para os arquivos enviados e as cópias locais | 10 GiB | Premissa da integração: o disco de 10 GB da máquina compartilhada é dos 7 MVPs; os arquivos e a cópia deles no backup ocupam o dobro do volume dos arquivos, e 10 GiB dão folga para alguns anos. |


## 11. Fontes

1. `ptax_usd_media_202611`: Banco Central do Brasil - SGS, série 3698. [https://api.bcb.gov.br/dados/serie/bcdata.sgs.3698/dados?formato=json&dataInicial=01/08/20...](https://api.bcb.gov.br/dados/serie/bcdata.sgs.3698/dados?formato=json&dataInicial=01/08/2026&dataFinal=30/11/2026). Acesso: 2026-12-05 16:01 UTC-5.
2. `ufac_mapa_campus_existente`: UFAC - Sistemas Institucionais, página Serviços. [https://sistemas.ufac.br/home/servicos/](https://sistemas.ufac.br/home/servicos/). Acesso: 2026-12-05 16:37 UTC-5.
3. `p37_cbers4a_inpe_bdc`: INPE, Brazil Data Cube, catálogo STAC (coleção CB4A-WPM-PCA-FUSED-1). [https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-PCA-FUSED-1](https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-PCA-FUSED-1). Acesso: 2026-12-08 00:30 UTC-5.
4. `p37_adesivo_vinil_14x12`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 2102. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tamanhoPagina=500&tipo=codigoPdm&codigo=2102&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05). Acesso: 2026-12-05 20:32 UTC-5.
5. `p37_placa_pvc_15x20`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 10832. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tamanhoPagina=500&tipo=codigoPdm&codigo=10832&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05). Acesso: 2026-12-05 20:32 UTC-5.
6. `p37_banner_lona_90x120`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 15691. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoP...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoPdm&codigo=15691&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05&pagina=1&tamanhoPagina=500). Acesso: 2026-12-05 21:35 UTC-5.
7. `p37_cartaz_a3`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 4659. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoP...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoPdm&codigo=4659&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05&pagina=1&tamanhoPagina=500). Acesso: 2026-12-05 21:35 UTC-5.
8. `p37_trena_laser_40m`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 16203. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tamanhoPagina=500&tipo=codigoPdm&codigo=16203&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05). Acesso: 2026-12-05 20:34 UTC-5.
9. `p37_esp32_modulo`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 18663. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=2&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=2&tamanhoPagina=500&tipo=codigoPdm&codigo=18663&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05). Acesso: 2026-12-05 20:30 UTC-5.
10. `p37_pir_mediana`: Mediana de 5 lojas on-line (ids p37_pir_*). [https://www.digikits.com.br/sensor-pir-hc-sr501](https://www.digikits.com.br/sensor-pir-hc-sr501). Acesso: 2026-12-05 20:35 UTC-5.
11. `p37_tof_vl53l1x_usinainfo`: Módulo Sensor de Distância ToF VL53L1X, I²C, 3,3–5 V, até 4 m - Usinainfo. [https://www.usinainfo.com.br/sensores-de-proximidade-e-distancia/sensor-de-distancia-a-las...](https://www.usinainfo.com.br/sensores-de-proximidade-e-distancia/sensor-de-distancia-a-laser-vl53l1x). Acesso: 2026-12-05 20:35 UTC-5.
12. `p37_fonte_5v_usb`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 7709. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tamanhoPagina=500&tipo=codigoPdm&codigo=7709&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05). Acesso: 2026-12-05 20:32 UTC-5.
13. `p37_pla_mediana`: Mediana de 3 lojas on-line (ids p37_pla_*). [https://www.m3d.com.br/collections/filamento-multfila-pla/products.json](https://www.m3d.com.br/collections/filamento-multfila-pla/products.json). Acesso: 2026-12-05 22:41 UTC-5.
14. `p37_a1mini_potencia`: Bambu Lab - A1 mini Technical Specifications. [https://bambulab.com/en/a1-mini/tech-specs](https://bambulab.com/en/a1-mini/tech-specs). Acesso: 2026-12-05 19:40 UTC-5.
15. `p37_petg_mediana`: Mediana de 3 lojas on-line (ids p37_petg_*). [https://www.m3d.com.br/collections/filamento-multfila-petg/products.json](https://www.m3d.com.br/collections/filamento-multfila-petg/products.json). Acesso: 2026-12-05 19:54 UTC-5.
16. `registrobr_dominio_ano`: Registro.br - Sobre domínios. [https://registro.br/dominio/](https://registro.br/dominio/). Acesso: 2026-12-05 16:16 UTC-5.
17. `letsencrypt_certificado`: Let's Encrypt - página inicial. [https://letsencrypt.org/](https://letsencrypt.org/). Acesso: 2026-12-05 16:16 UTC-5.
18. `ufac_email_google`: UFAC - Sistemas Institucionais, página Serviços. [https://sistemas.ufac.br/home/servicos/](https://sistemas.ufac.br/home/servicos/). Acesso: 2026-12-05 16:37 UTC-5.
19. `uptimerobot_free`: UptimeRobot - Pricing. [https://uptimerobot.com/pricing/](https://uptimerobot.com/pricing/). Acesso: 2026-12-05 16:17 UTC-5.
20. `github_free_org`: GitHub Docs - GitHub's plans. [https://docs.github.com/en/get-started/learning-about-github/githubs-plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans). Acesso: 2026-12-05 16:17 UTC-5.
21. `p37_osm_politica_tiles`: Tile Usage Policy. [https://operations.osmfoundation.org/policies/tiles/](https://operations.osmfoundation.org/policies/tiles/). Acesso: 2026-12-05 22:38 UTC-5.
22. `magalu_bv2_4_10_se1`: Magalu Cloud - Docs, Preços e cobrança de Virtual Machines. [https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricin...](https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricing). Acesso: 2026-12-05 16:19 UTC-5.
23. `magalu_object_storage_se1`: Magalu Cloud - Docs, Preços e cobrança do Object Storage. [https://docs.magalu.cloud/docs/storage/object-storage/additional-explanations/price](https://docs.magalu.cloud/docs/storage/object-storage/additional-explanations/price). Acesso: 2026-12-05 16:19 UTC-5.
24. `p37_esp32_corrente`: Espressif Systems - ESP32 Series Datasheet v5.3 (PDF), tabela 5-4. [https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf](https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf). Acesso: 2026-12-05 21:34 UTC-5.
25. `p37_kit_lanche_ac`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (3_consultarServico), CATSER 3697 e 12807, estado AC. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?codigoItemCat...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?codigoItemCatalogo=3697&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05&estado=AC&pagina=1&tamanhoPagina=500). Acesso: 2026-12-05 21:35 UTC-5.
26. `ufac_auxilio_evento_discente_2026`: UFAC - Edital Daex/Proex nº 11/2026 - Apoio para Apresentação de Trabalhos em Eventos. [https://www3.ufac.br/proex/2026/edital-daex-proex-no-11-2026-apoio-para-apresentacao-de-tr...](https://www3.ufac.br/proex/2026/edital-daex-proex-no-11-2026-apoio-para-apresentacao-de-trabalhos-em-eventos). Acesso: 2026-11-28 13:06 UTC-5.
27. `ufac_pibiti_2026`: UFAC - Edital PROPEG nº 14/2026 - PIBIT 2026/2027. [https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-...](https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-iniciacao-cientifica-desenvolvimento-tecnologico-e-inovacao-2026-2027/edital-propeg-n-14_2026-pibit.pdf). Acesso: 2026-12-05 16:31 UTC-5.
28. `p37_magalu_block_nvme1k_se1`: Magalu Cloud - API pública de SKUs (list price). [https://api.magalu.cloud/sku/v0/skus](https://api.magalu.cloud/sku/v0/skus). Acesso: 2026-12-06 13:04 UTC-5.
29. `magalu_bv1_2_10_se1`: Magalu Cloud - Docs, Preços e cobrança de Virtual Machines. [https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricin...](https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricing). Acesso: 2026-12-05 16:19 UTC-5.
30. `p37_pmtiles_formato`: PMTiles Concepts | Protomaps Docs. [https://docs.protomaps.com/pmtiles/](https://docs.protomaps.com/pmtiles/). Acesso: 2026-12-05 22:38 UTC-5.
31. `brevo_free_emails_dia`: Brevo - Pricing. [https://www.brevo.com/pricing/](https://www.brevo.com/pricing/). Acesso: 2026-12-05 16:17 UTC-5.
32. `github_education_team`: GitHub Docs - About GitHub Education for teachers. [https://docs.github.com/en/education/about-github-education/github-education-for-teachers/...](https://docs.github.com/en/education/about-github-education/github-education-for-teachers/about-github-education-for-teachers). Acesso: 2026-12-05 16:17 UTC-5.
33. `iof_cartao_internacional`: Decreto nº 6.306/2007 (Regulamento do IOF), art. 15-B, inciso VII - texto compilado no Planalto. [https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306.htm](https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306.htm). Acesso: 2026-12-05 16:03 UTC-5.
34. `iof_cartao_orgao_publico`: Decreto nº 6.306/2007, art. 15-B, inciso VIII - texto compilado no Planalto. [https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306.htm](https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306.htm). Acesso: 2026-12-05 16:03 UTC-5.
35. `oci_always_free_a1`: Oracle Cloud Infrastructure Docs - Always Free Resources. [https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.h...](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm). Acesso: 2026-12-05 16:16 UTC-5.
36. `magalu_bv1_1_10_se1`: Magalu Cloud - Docs, Preços e cobrança de Virtual Machines. [https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricin...](https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricing). Acesso: 2026-12-05 16:19 UTC-5.
37. `aws_lightsail_1gb_sa`: AWS Price List API - AmazonLightsail, região sa-east-1. [https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonLightsail/current/sa-east-1/...](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonLightsail/current/sa-east-1/index.json). Acesso: 2026-12-05 16:13 UTC-5.
38. `aws_lightsail_2gb_sa`: AWS Price List API - AmazonLightsail, região sa-east-1. [https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonLightsail/current/sa-east-1/...](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonLightsail/current/sa-east-1/index.json). Acesso: 2026-12-05 16:13 UTC-5.
39. `azure_b1s_brazilsouth`: Azure Retail Prices API (prices.azure.com). [https://prices.azure.com/api/retail/prices?$filter=armRegionName%20eq%20%27brazilsouth%27%...](https://prices.azure.com/api/retail/prices?$filter=armRegionName%20eq%20%27brazilsouth%27%20and%20armSkuName%20eq%20%27Standard_B1s%27%20and%20priceType%20eq%20%27Consumption%27%20and%20serviceName%20eq%20%27Virtual%20Machines%27&currencyCode=USD). Acesso: 2026-12-05 16:13 UTC-5.
40. `gcp_e2_micro_sp`: Google Cloud - Preços de VMs de uso geral (tabela E2 com região São Paulo selecionada). [https://cloud.google.com/products/compute/pricing/general-purpose](https://cloud.google.com/products/compute/pricing/general-purpose). Acesso: 2026-12-05 16:25 UTC-5.
41. `do_droplet_1gb`: DigitalOcean - Droplet Pricing. [https://www.digitalocean.com/pricing/droplets](https://www.digitalocean.com/pricing/droplets). Acesso: 2026-12-05 16:16 UTC-5.
42. `do_droplet_2gb_2vcpu`: DigitalOcean - Droplet Pricing. [https://www.digitalocean.com/pricing/droplets](https://www.digitalocean.com/pricing/droplets). Acesso: 2026-12-05 16:16 UTC-5.
43. `p37_maptiler_flex`: Flexible pricing for maps, data processing & storage | MapTiler. [https://www.maptiler.com/cloud/pricing/](https://www.maptiler.com/cloud/pricing/). Acesso: 2026-12-05 22:38 UTC-5.
44. `energisa_b3_tusd_2026`: ANEEL - Dados Abertos, Tarifas de Aplicação das Distribuidoras (REH nº 3.318/2026), datastore_search. [https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-...](https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-4b9b-a637-054e7a5234f4&filters=%7B%22SigAgente%22%3A+%22EAC%22%2C+%22DscBaseTarifaria%22%3A+%22Tarifa+de+Aplica%C3%A7%C3%A3o%22%2C+%22DscSubGrupo%22%3A+%22B3%22%2C+%22DatInicioVigencia%22%3A+%222026-08-26%22%7D&limit=200). Acesso: 2026-12-05 16:40 UTC-5.
45. `energisa_b3_te_2026`: ANEEL - Dados Abertos, Tarifas de Aplicação das Distribuidoras (REH nº 3.318/2026), datastore_search. [https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-...](https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-4b9b-a637-054e7a5234f4&filters=%7B%22SigAgente%22%3A+%22EAC%22%2C+%22DscBaseTarifaria%22%3A+%22Tarifa+de+Aplica%C3%A7%C3%A3o%22%2C+%22DscSubGrupo%22%3A+%22B3%22%2C+%22DatInicioVigencia%22%3A+%222026-08-26%22%7D&limit=200). Acesso: 2026-12-05 16:40 UTC-5.
46. `energisa_a4_verde_fponta_tusd_2026`: ANEEL - Dados Abertos, Tarifas de Aplicação das Distribuidoras (REH nº 3.318/2026), datastore_search. [https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-...](https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-4b9b-a637-054e7a5234f4&filters=%7B%22SigAgente%22%3A+%22EAC%22%2C+%22DscBaseTarifaria%22%3A+%22Tarifa+de+Aplica%C3%A7%C3%A3o%22%2C+%22DscSubGrupo%22%3A+%22A4%22%2C+%22DatInicioVigencia%22%3A+%222026-08-26%22%7D&limit=200). Acesso: 2026-12-05 16:40 UTC-5.
47. `energisa_a4_verde_fponta_te_2026`: ANEEL - Dados Abertos, Tarifas de Aplicação das Distribuidoras (REH nº 3.318/2026), datastore_search. [https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-...](https://dadosabertos.aneel.gov.br/api/3/action/datastore_search?resource_id=fcf2906c-7c32-4b9b-a637-054e7a5234f4&filters=%7B%22SigAgente%22%3A+%22EAC%22%2C+%22DscBaseTarifaria%22%3A+%22Tarifa+de+Aplica%C3%A7%C3%A3o%22%2C+%22DscSubGrupo%22%3A+%22A4%22%2C+%22DatInicioVigencia%22%3A+%222026-08-26%22%7D&limit=200). Acesso: 2026-12-05 16:40 UTC-5.
48. `p37_aerofotogrametria_ibiam_2026`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (3_consultarServico), CATSER 930 (aerofotogrametria). [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?codigoItemCat...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?codigoItemCatalogo=930&dataCompraInicio=2025-12-06&dataCompraFim=2026-12-06&pagina=1&tamanhoPagina=500). Acesso: 2026-12-06 13:35 UTC-5.
49. `p37_drone_20mp_mediana`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 16741 (veículos teleguiados). [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoP...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoPdm&codigo=16741&dataCompraInicio=2025-12-06&dataCompraFim=2026-12-06&pagina=1&tamanhoPagina=500). Acesso: 2026-12-06 13:36 UTC-5.
50. `p37_drone_seict_ac_2026`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 16741 (veículos teleguiados). [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoP...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoPdm&codigo=16741&dataCompraInicio=2025-12-06&dataCompraFim=2026-12-06&pagina=1&tamanhoPagina=500). Acesso: 2026-12-06 13:36 UTC-5.
51. `p37_fundo_chroma_key`: Amazon.com.br, fundo fotográfico Sou Foto TVD-230 (EAN 7908461702408). [https://www.amazon.com.br/dp/B0C545WMHB](https://www.amazon.com.br/dp/B0C545WMHB). Acesso: 2026-12-08 00:35 UTC-5.
52. `p37_pibit_2026_carga`: Edital PROPEG nº 14/2026 (PIBIT/UFAC 2026/2027): duração, vigência e carga horária. [https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-...](https://www3.ufac.br/propeg/2026/edital-propeg-no-14-2026-pibit-programa-institucional-de-iniciacao-cientifica-desenvolvimento-tecnologico-e-inovacao-2026-2027/edital-propeg-n-14_2026-pibit.pdf). Acesso: 2026-11-28 (texto do PDF coletado pelo radar do MVP 3.3, data/radar_textos.json).
53. `p37_pibic_2026_carga`: Edital PROPEG nº 12/2026 (PIBIC 2026/2027): duração, vigência e carga horária. [https://www3.ufac.br/propeg/2026/edital-propeg-no-12-2026-pibic-programa-institucional-de-...](https://www3.ufac.br/propeg/2026/edital-propeg-no-12-2026-pibic-programa-institucional-de-iniciacao-cientifica-2026-2027/edital-propeg-n-12_2026-pibic.pdf). Acesso: 2026-11-28 (texto do PDF coletado pelo radar do MVP 3.3, data/radar_textos.json).
54. `norma_lei10973_art9`: Lei nº 10.973/2004 - Planalto. [https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.973.htm](https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.973.htm). Acesso: 2026-12-05 16:12 UTC-5.
55. `norma_lei11788_art3`: Lei nº 11.788/2008 - Planalto. [https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2008/lei/l11788.htm](https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2008/lei/l11788.htm). Acesso: 2026-12-05 16:07 UTC-5.
56. `doc_rt_de_a1_doutorado_2026`: Lei nº 12.772/2012, Anexo IV, Tabela III (DE), alínea c (incluída pela Lei nº 15.141/2025) - Planalto. [https://www.planalto.gov.br/ccivil_03/_Ato2011-2014/2012/Lei/Anexos/ANL12772-4-6.htm](https://www.planalto.gov.br/ccivil_03/_Ato2011-2014/2012/Lei/Anexos/ANL12772-4-6.htm). Acesso: 2026-12-05 16:06 UTC-5.
57. `tae_e_inicial_2026`: Lei nº 11.091/2005, Anexo I-D (incluído pela Lei nº 15.141/2025) - Planalto. [https://www.planalto.gov.br/ccivil_03/_Ato2004-2006/2005/Lei/anexo/AnexoI-Lei11091.htm](https://www.planalto.gov.br/ccivil_03/_Ato2004-2006/2005/Lei/anexo/AnexoI-Lei11091.htm). Acesso: 2026-12-05 16:06 UTC-5.
58. `aux_alimentacao_2026`: MGI - notícia 'Governo publica portaria que aumenta auxílio-alimentação...' (01/04/2026). [https://www.gov.br/gestao/pt-br/assuntos/noticias/2026/abril/governo-publica-portaria-que-...](https://www.gov.br/gestao/pt-br/assuntos/noticias/2026/abril/governo-publica-portaria-que-aumenta-auxilio-alimentacao-dos-servidores-publicos-federais-aumento-e-de-160-em-quatro-anos). Acesso: 2026-12-05 16:37 UTC-5.
59. `rpps_contribuicao_uniao`: Lei nº 10.887/2004, art. 8º - Planalto. [https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.887.htm](https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.887.htm). Acesso: 2026-12-05 16:07 UTC-5.
60. `servidor_jornada_semanal`: Lei nº 8.112/1990, art. 19 - Planalto. [https://www.planalto.gov.br/ccivil_03/leis/l8112cons.htm](https://www.planalto.gov.br/ccivil_03/leis/l8112cons.htm). Acesso: 2026-12-05 16:07 UTC-5.
61. `compra_armario_aco_ufpa_2026`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), UNIVERSIDADE FEDERAL DO PARA/PA (UASG 153063), idCompra 15306305002362026, item 97. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tamanhoPagina=500&tipo=codigoPdm&codigo=309&idCompra=15306305002362026). Acesso: 2026-12-05 16:39 UTC-5.
62. `contrato_hst_agil_mgi_2026`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (3_consultarServico), CENTRAL DE COMPRAS - SEGES - ME (UASG 201057), idCompra 20105706000042026, item 2. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?pagina=1&tama...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?pagina=1&tamanhoPagina=500&codigoItemCatalogo=30001&idCompra=20105706000042026). Acesso: 2026-12-05 16:40 UTC-5.
63. `contrato_hst_manutencao_ufmg_2026`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (3_consultarServico), ADMINISTRACAO GERAL/UFMG (UASG 153254), idCompra 15325407002792026, item 1. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?pagina=1&tama...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico?pagina=1&tamanhoPagina=500&codigoItemCatalogo=25992&idCompra=15325407002792026). Acesso: 2026-12-05 16:40 UTC-5.
64. `p37_mappedin_advanced`: Mappedin Launches Multi-Building Venue Mapping | Mappedin. [https://www.mappedin.com/resources/news/mappedin-launches-multi-building-venue-mapping/](https://www.mappedin.com/resources/news/mappedin-launches-multi-building-venue-mapping/). Acesso: 2026-12-05 22:38 UTC-5.
65. `p37_mappedin_pricing`: Indoor mapping pricing | Mappedin. [https://www.mappedin.com/pricing/](https://www.mappedin.com/pricing/). Acesso: 2026-12-05 22:38 UTC-5.
66. `p37_ufac_vagas_2022`: UFAC/PROPLAN - Ufac em Números 2022 (PDF). [https://www.ufac.br/site/ufac/proplan/ufac-em-numeros/ufac-em-numeros-2022.pdf/@@download/...](https://www.ufac.br/site/ufac/proplan/ufac-em-numeros/ufac-em-numeros-2022.pdf/@@download/file). Acesso: 2026-12-05 21:34 UTC-5.
67. `p37_concept3d_primeira_semana`: Interactive Campus Maps for Higher Education | Concept3D. [https://concept3d.com/use-cases/higher-education/interactive-campus-maps/](https://concept3d.com/use-cases/higher-education/interactive-campus-maps/). Acesso: 2026-12-05 22:38 UTC-5.
68. `p37_folheto_15x21`: Compras.gov.br - Dados Abertos, Pesquisa de Preços (1_consultarMaterial), PDM 7701. [https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tam...](https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina=1&tamanhoPagina=500&tipo=codigoPdm&codigo=7701&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-05). Acesso: 2026-12-05 20:34 UTC-5.
69. `mercado_programador_br`: Portal Salário (salario.com.br), com dados do Novo CAGED/MTE. [https://www.salario.com.br/profissao/programador-de-sistemas-de-informacao-cbo-317110/](https://www.salario.com.br/profissao/programador-de-sistemas-de-informacao-cbo-317110/). Acesso: 2026-12-05 16:34 UTC-5.
70. `clt_encargos_in5_submodulo22`: IN SEGES/MP nº 5/2017, Anexo VII-D, Submódulo 2.2 - Portal de Compras do Governo Federal. [https://www.gov.br/compras/pt-br/acesso-a-informacao/legislacao/instrucoes-normativas/inst...](https://www.gov.br/compras/pt-br/acesso-a-informacao/legislacao/instrucoes-normativas/instrucao-normativa-no-5-de-26-de-maio-de-2017-atualizada). Acesso: 2026-12-05 16:12 UTC-5.
71. `p37_cocomo_constantes`: COCOMO II Model Definition Manual (Boehm et al., USC Center for Software Engineering), Table 62. [https://rose-hulman.edu/class/cs/csse372/201310/Homework/CII_modelman2000.pdf](https://rose-hulman.edu/class/cs/csse372/201310/Homework/CII_modelman2000.pdf). Acesso: 2026-12-05 21:33 UTC-5.
72. `p37_cocomo_152h`: COCOMO II Model Definition Manual (Boehm et al., USC Center for Software Engineering), seção 2. [https://rose-hulman.edu/class/cs/csse372/201310/Homework/CII_modelman2000.pdf](https://rose-hulman.edu/class/cs/csse372/201310/Homework/CII_modelman2000.pdf). Acesso: 2026-12-05 21:33 UTC-5.
73. `ptax_eur_media_202611`: Banco Central do Brasil - API PTAX (Olinda), CotacaoMoedaPeriodo (moeda EUR). [https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoMoedaPeriodo(moeda=@m...](https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?@moeda='EUR'&@dataInicial='11-01-2026'&@dataFinalCotacao='12-05-2026'&$format=json). Acesso: 2026-12-05 16:01 UTC-5.
74. `p37_in65_art6_par5`: INSTRUÇÃO NORMATIVA SEGES/ME Nº 65, DE 7 DE JULHO DE 2021 — Portal de Compras do Governo Federal. [https://www.gov.br/compras/pt-br/acesso-a-informacao/legislacao/instrucoes-normativas/inst...](https://www.gov.br/compras/pt-br/acesso-a-informacao/legislacao/instrucoes-normativas/instrucao-normativa-sege). Acesso: 2026-12-05 21:33 UTC-5.

Documentos do projeto (leitura): `Projetos_LASI_UFAC/07_Mapeamento_Inteligente_Campus/` (docs 01 a 10, `05_Orcamento_itens.csv`) e, no MVP, `PRODUCAO.md`, `CONFORMIDADE.md` e `README.md`. Medição do código: `medir_codigo.py` (base comum da LASI), 06/12/2026. Placa 3D: `placa3d.py` do MVP (massa e tempo de cada placa).
