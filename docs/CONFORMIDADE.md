# Conformidade com os documentos do projeto 3.7 (Mapa do Campus)

Revisão da fase 2A, de 05/12/2026. "Antes" é o estado do MVP entregue na fase 1 (28/11/2026); "Agora" é o estado
depois desta revisão. A expansão pedida pela equipe LASI em 05/12/2026 (vista 3D, plantas internas e guia com
câmera, histórias, placa 3D e patrimônio) e a integração de 06/12/2026 têm a seção própria no fim, com "Antes" igual
ao MVP de 05/12/2026 e "Agora" depois da integração. A passada de interface (06/12/2026, linhas XU) e a rodada 4
(07/12/2026: mapa 3D em camadas, ocorrências, vista aérea, guia 3D pelo QR e navegação; linhas XM, XH e XN) também têm
seções próprias, cada uma com o seu "Antes". Situação de todas as linhas em 08/12/2026.

Documentos lidos: `01_Visao_Geral_e_Justificativa.md`, `02_Planejamento_e_Cronograma.md`, `03_Passo_a_Passo.md`,
`04_Estrutura_e_Divisao_da_Equipe.md`, `05_Orcamento.md`, `06_Setores_UFAC_e_Contatos.md`,
`07_Casos_Reais_e_Benchmarking.md`, `08_Rede_de_Parcerias_e_Network.md`, `09_Riscos_e_Indicadores.md` e
`10_Arquitetura_Tecnica_Mapa_e_Ocupacao.md` (pasta `Projetos_LASI_UFAC/07_Mapeamento_Inteligente_Campus`),
`00_GERAL_LASI/05_Base_Legal_e_Normas.md`, `00_GERAL_LASI/02_Estrutura_Organizacional_LASI.md` e os slides 37, 50 e 51
e a demonstração do `Roteiro de apresentação v4.md`.

Situações: Atende; Atende (por importação), quando o dado vem de um sistema ou setor que o app não alcança e o
caminho que funciona hoje é importar o arquivo que ele exporta; Atende em parte; Não atende; Tarefa de pessoas
(reuniões, ofícios, aprovações); Depende de terceiro (quem está na observação).

Os nomes de teste em "Como verificar" estão em `tests/`; rode `python -m pytest -p no:cacheprovider`.

## Doc 01: visão geral, objetivos, escopo e alinhamento legal

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| V01 | 01 §2 O1 | Mapa web (PWA) do campus Rio Branco sobre base OpenStreetMap | Atende em parte | Atende | `/`, `/static/manifest.webmanifest`, `/sw.js`; `test_pwa_manifest_service_worker_e_offline` | Antes não havia manifest nem service worker. Os 100% de prédios no OSM são o K1 (mapathons) |
| V02 | 01 §2 O2 | Salas e laboratórios com atributos padronizados (CCET no MVP; todas até dez/2027) | Atende | Atende | `/equipe/salas`, `/equipe/levantamento`; `test_sala_conferida_em_campo_completa_o_cadastro_e_ganha_a_porta` | Novo: levantamento em campo no celular. Preencher é trabalho de campo |
| V03 | 01 §2 O3 | Portas com QR code ativo (cerca de 30 no CCET) | Atende | Atende | `/equipe/qrcodes`, `/q/Q0001`; `test_qr_codes_folha_svg_e_leitura` | Novo: aviso quando a autorização de instalação não está registrada |
| V04 | 01 §2 O4 | Painel de ocupação planejada (horários das turmas) para PREFCAM e PROGRAD | Não atende | Atende | `/equipe/ocupacao`; `test_taxa_de_reserva_mapa_de_calor_e_painel` | Ser "usado em reunião de gestão" é o K9 (registro) |
| V05 | 01 §2 O5 | Ocupação em tempo real com dados agregados e anônimos em 1 espaço | Não atende | Atende (por importação) | `/equipe/piloto`, `POST /api/ocupacao/leituras`; `test_piloto_recebe_contagem_e_publica_so_a_faixa` | Contador ESP32 pela API com token ou CSV exportado pelo NTI. Ligar o piloto depende do RIPD aprovado e do contador instalado |
| V06 | 01 §2 O6 | Acessos ao mapa (2.000 por mês no 2º semestre de 2027) | Não atende | Atende | `/equipe/indicadores` (K5); `test_k5_conta_visitas_sem_cookie_nem_ip` | Contagem própria sem cookies nem IP |
| V07 | 01 §3 | Prédios, blocos, entradas, serviços (RU, biblioteca, NAI, paradas), busca e link compartilhável por local | Atende | Atende | `/`, `/lugares`, `/buscar`, `/local/<chave>`; `test_paginas_publicas_abrem` | Entradas: 0 mapeadas no OSM (mapathon) |
| V08 | 01 §3 | Cadastro próprio de salas com dicionário de dados aprovado pela PREFCAM | Atende em parte | Atende | `/dados/dicionario`, Registros > Aprovações; `test_aprovacoes_do_piloto_so_com_papel_de_ocupacao` | Dicionário publicado como "a validar" até a aprovação da PREFCAM ser registrada (tarefa da PREFCAM) |
| V09 | 01 §3 | QR code abre a página do espaço com o botão "informar erro" | Atende | Atende | `/q/<código>`, `/sala/<chave>#informar-erro`; `test_aviso_de_erro_salva_e_mostra_protocolo` |  |
| V10 | 01 §3 | Rotas a pé e rotas acessíveis (com o projeto 3.2) | Atende em parte | Atende | `/rota?...&sem_escadas=1`, Registros > Rotas conferidas; `test_rota_conferida_aparece_na_tela_de_rotas` | A qualidade depende das escadas, rampas e calçadas mapeadas no OSM |
| V11 | 01 §3 | Ocupação planejada a partir dos horários das turmas (NURCA/PROGRAD) | Atende em parte | Atende (por importação) | `/agora`, `/equipe/ocupacao`; `test_distribuicao_do_nurca_vira_ocupacao_planejada`, `test_importar_grade_csv_substitui_o_turno_e_compara_semestres` | PDF público do NURCA por turno, ou a grade em CSV; substitui a integração com o sistema acadêmico |
| V12 | 01 §3 | Piloto com contagens agregadas, sem identificar pessoas | Não atende | Atende | `test_piloto_recebe_contagem_e_publica_so_a_faixa` (campo `mac` recusado) |  |
| V13 | 01 §3 e §7 | Campus Floresta (Fase 3) | Não atende | Não atende | - | Fase 3 (2028), fora desta revisão |
| V14 | 01 §3 | Fora do escopo: câmeras, rastreamento individual, controle de acesso e reserva oficial | Atende | Atende | Revisão do código | Nada disso existe. O guia com câmera da expansão (XB12) usa a câmera do celular só na tela de quem usa; nada é gravado nem enviado (XB16) |
| V15 | 01 §3 | Áreas sensíveis fora do mapa, por decisão com a PREFCAM e a segurança | Atende em parte | Atende | `/equipe/exclusoes`; `test_exclusao_tira_o_predio_de_todo_o_publico` | Validação pela segurança registrada; aviso quando a lista muda depois |
| V16 | 01 §6 LGPD | Ocupação só com contagens agregadas; RIPD antes do piloto; nada de MAC, imagem ou nome | Não atende | Atende | `test_piloto_nao_liga_sem_ripd_e_nao_recebe_dados` | O RIPD em si é tarefa da coordenação e da Procuradoria |
| V17 | 01 §6 LBI | Acessibilidade por prédio e rotas acessíveis; site avaliado pelo projeto 3.2 | Atende em parte | Depende de terceiro | Checklists em `/local` e `/sala`; Registros > K8 | Partes do app prontas; falta a auditoria do projeto 3.2 |
| V18 | 01 §6 Governo Digital e LAI | Dados abertos; base de espaços publicada, exceto áreas sensíveis | Atende | Atende | `/dados`, `/dados/salas.csv`, `/dados/locais.geojson`, `/dados/dicionario.csv` |  |
| V19 | 01 §6 extensão | Registro como projeto de extensão na Paec e certificação | Tarefa de pessoas | Tarefa de pessoas | - | Coordenação docente |

## Docs 02 e 03: planejamento, cronograma, metas e passo a passo

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| P01 | 02 §2 Fase 1; 03 #15 e #19 | PWA beta com busca, categorias, página por local e link compartilhável | Atende em parte | Atende | `/`, `/sw.js`, `/offline` |  |
| P02 | 02 §2; 03 #14 e #17 | Dicionário de dados (campos, valores permitidos, quem atualiza) aprovado pela PREFCAM | Atende em parte | Atende | `/dados/dicionario`; `test_dicionario_publico_sem_aprovacao_e_proposta` | Aprovação: tarefa da PREFCAM, registrada no app |
| P03 | 02 §2; 03 #18 | Cadastro piloto das salas e laboratórios do CCET (campo + plantas) | Atende em parte | Atende | `/equipe/levantamento`; `test_sala_conferida_em_campo_completa_o_cadastro_e_ganha_a_porta` | Área (m²) da planta no cadastro |
| P04 | 03 #20 | ~30 QR codes no CCET com autorização da direção do centro e da PREFCAM | Atende em parte | Atende | `/equipe/qrcodes`, Registros > Aprovações (qr_ccet) | A autorização é tarefa de pessoas; o app avisa enquanto não está registrada |
| P05 | 03 #21 | Coletar erros pelo botão "informar erro" na recepção de calouros | Atende | Atende | `/avisar`; `test_aviso_com_email_confirma_e_responde_pela_caixa_de_saida` | Novo: confirmação e resposta por e-mail |
| P06 | 02 §2; 03 #22 | Avaliação de acessibilidade e usabilidade com o projeto 3.2 | Depende de terceiro | Depende de terceiro | Registros > Auditoria do 3.2 (K8) | Projeto 3.2 |
| P07 | 03 #24 | Pedir ao NURCA/PROGRAD a grade de horários em formato aberto | Tarefa de pessoas | Tarefa de pessoas | `/equipe/ocupacao/modelo.csv` (modelo para enviar junto) | Coordenação docente e F4 |
| P08 | 03 #26; 02 §5 meta 6 | FAQ público do piloto | Não atende | Atende | `/agora/piloto` | Texto marcado "proposta da equipe LASI, a validar" até o RIPD ser registrado |
| P09 | 03 #25 e #26 | Desenho do piloto com o NTI; RIPD enviado à Procuradoria/encarregado de dados | Tarefa de pessoas | Tarefa de pessoas | - | F3, coordenação, NTI e Procuradoria |
| P10 | 02 §2 Fase 2; 03 #29 | Todas as salas de aula do campus Rio Branco cadastradas até 15/12/2027 | Atende em parte | Atende | K2 no painel; `/equipe/salas?f=incompletas` | O app está pronto; o levantamento é trabalho de campo |
| P11 | 02 §2; 03 #30 | Painel de ocupação planejada com nota metodológica (até 30/09/2027) | Não atende | Atende | `/equipe/ocupacao`, `/agora` | Nota: fonte, limitação do turno inteiro e "informativo" |
| P12 | 02 §2; 03 #31 | Rotas acessíveis principais com o 3.2 e o NAI (camada de rotas acessíveis) | Atende em parte | Atende | `/rota` (formulário da equipe), Registros > Rotas conferidas | Conferir em campo é tarefa do 3.2 e do NAI |
| P13 | 02 §2; 03 #32 | Piloto em 1 espaço só depois do RIPD aprovado, com FAQ público | Não atende | Atende (por importação) | `/equipe/piloto`; `test_suspender_exige_nova_aprovacao_para_retomar` | Contador físico ou exportação do NTI ainda não existem |
| P14 | 02 §2; 03 #16, #23 e #33 | Mapathons (2 no MVP, OSMGeoWeek) | Tarefa de pessoas | Tarefa de pessoas | Registros > Mapathons (K12) | F1 e CP |
| P15 | 03 #34 | Apresentar o painel à PREFCAM e à PROGRAD e coletar decisões (ata) | Tarefa de pessoas | Tarefa de pessoas | Registros > Reuniões (K9) | Coordenação e F4 |
| P16 | 02 §5 meta 4 | 2.000 acessos por mês medidos por analytics sem cookies de rastreamento | Não atende | Atende | K5 em `/equipe/indicadores` |  |
| P17 | 02 §5 meta 3 | 30 QR codes até 30/04/2027, com taxa de leitura mensal | Atende | Atende | Painel (O3 e K6); histórico mensal em `/equipe/indicadores` |  |
| P18 | 02 §4 plano B | Sem plantas: levantamento em campo validado pela PREFCAM | Atende em parte | Atende | `/equipe/levantamento` |  |
| P19 | 02 §4 plano B | Sem horários do NURCA: coleta manual dos horários publicados pelas coordenações | Não atende | Atende (por importação) | `POST /equipe/ocupacao/grade`; `test_importar_grade_csv_substitui_o_turno_e_compara_semestres` | A equipe monta o CSV no modelo |
| P20 | 02 §4 plano B | Sem Wi-Fi do NTI: poucos sensores ESP32 em um espaço | Não atende | Atende | API do contador; `test_k10_agregacao_e_alerta_de_contador_parado` | O firmware do ESP32 fica com a F3 |
| P21 | 02 §3, 03 fase 0 | Fase 0: coordenação, Paec, ofícios no SEI, reuniões com PREFCAM e NTI | Tarefa de pessoas | Tarefa de pessoas | - |  |
| P22 | 03 "dicas" | Nunca instalar QR ou sensor sem autorização escrita; nada de coleta de pessoas antes do RIPD | Não atende | Atende | Travas do piloto; aviso nos QR codes |  |
| P23 | 03 #27; 02 §1 portões | Relatório do MVP e revisão do portão de fase com indicadores | Não atende | Atende | `/equipe/indicadores` (histórico mensal e CSV) | O relatório é escrito pela equipe |

## Doc 04 e 00/02: papéis, matriz RACI e rituais

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| E01 | 04 §2; 00/02 §3 | Papéis: coordenação, líder, gestor(a) ágil, frentes F1 a F4, comunicação, tesouraria | Não atende | Atende | `/equipe/usuarios`; `test_papeis_e_permissoes` | Papéis do app: admin, equipe (F1, F2, F4), ocupacao (F3), leitura (PREFCAM, PROGRAD, CD) |
| E02 | 04 §3 RACI | Dicionário e cadastro: F1 e F4 executam, PREFCAM aprova | Atende em parte | Atende | Papel equipe; aprovação registrada; PREFCAM com conta de leitura |  |
| E03 | 04 §3 RACI | PWA e QR codes: F2 executa | Atende em parte | Atende | Papel equipe |  |
| E04 | 04 §3 RACI | Horários das turmas e painel: F2 e F4 executam; PREFCAM e PROGRAD consultados | Não atende | Atende | Equipe importa a grade; leitura vê `/equipe/ocupacao` |  |
| E05 | 04 §3 RACI | Piloto e RIPD: F3 e líder executam, coordenação aprova, NTI aprova o Wi-Fi | Não atende | Atende | Papel ocupacao; `test_aprovacoes_do_piloto_so_com_papel_de_ocupacao` | Qualquer pessoa da equipe pode suspender a coleta |
| E06 | 04 §4 | Revisão de dados semestral com a PREFCAM | Atende em parte | Atende | `/equipe/salas?f=vencidas`, K4 | O ritual é da equipe |
| E07 | 04 §6 | Termo de confidencialidade para quem acessa plantas ou dados do NTI | Tarefa de pessoas | Tarefa de pessoas | - | O editor de plantas registra o termo de uso de cada imagem de fundo (XB07); assinar o termo de confidencialidade continua com a equipe |
| E08 | 00/02 §2 e §5 | PMO: indicadores e portões de fase | Atende em parte | Atende | `/equipe/indicadores`, `/equipe/indicadores.csv` |  |
| E09 | 00/02 §7 | Saída de membros com passagem de bastão | Não atende | Atende | Desativar conta (`/equipe/usuarios`, `gerenciar.py usuario-desativar`); `test_sessao_vence_em_8_horas_e_desativar_derruba` |  |

## Docs 05 e 06: orçamento, hospedagem e setores da UFAC

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| O01 | 05 §3 | Hospedagem: VM do NTI ou VPS compartilhada com o 3.4 | Depende de terceiro | Depende de terceiro | PRODUCAO.md, `deploy/` | NTI. Pacote pronto (Docker, systemd, Windows); requisitos medidos |
| O02 | 05 §1 e §3 | MVP em GitHub Pages (estático) | Atende em parte | Atende em parte | - | O app precisa de servidor (cadastro, avisos, ocupação, contas). O site estático de demonstração é da fase 2B |
| O03 | 05 §5 | Ocupação em tempo real sem sensores: contagem agregada de Wi-Fi exportada pelo NTI | Não atende | Atende (por importação) | `POST /equipe/piloto/leituras`; `test_importar_contagens_do_nti_em_csv` |  |
| O04 | 05 §2 | Software e licenças a custo zero | Atende | Atende | `requirements.txt` | Flask, SQLite, waitress, Leaflet, OSM |
| S01 | 06 §1 PREFCAM | Lista oficial de blocos (base do K1) | Não atende | Atende (por importação) | `POST /equipe/dados/blocos-oficiais`; `test_lista_oficial_da_prefcam_vira_k1` | Ofício no SEI (tarefa de pessoas); o CSV substitui a integração |
| S02 | 06 §1 NURCA | Grade de horários por sala em formato aberto, sem dados de estudantes | Atende em parte | Atende (por importação) | Importação da grade; colunas de pessoas recusadas (`test_grade_com_dados_de_pessoas_e_recusada`) |  |
| S03 | 06 §1 NTI; §5 | Contagem de dispositivos por ponto de acesso a cada 10 a 15 minutos, sem MAC, IP ou login | Não atende | Atende (por importação) | Importação de contagens; colunas de identificadores recusadas |  |
| S04 | 06 §1 NTI | Subdomínio ufac.br e hospedagem | Depende de terceiro | Depende de terceiro | `BASE_URL`, PRODUCAO.md §5 | NTI |
| S05 | 06 §1 segurança do campus | Quais áreas não podem aparecer; validação antes do lançamento | Atende em parte | Atende | `/equipe/exclusoes` | Validação é tarefa da segurança |
| S06 | 06 §1 PROAFE/NAI | Validar rotas acessíveis e a acessibilidade por prédio | Tarefa de pessoas | Tarefa de pessoas | Registros > Rotas conferidas |  |
| S07 | 06 §1 Procuradoria | Parecer sobre o RIPD do piloto | Tarefa de pessoas | Tarefa de pessoas | Trava em `/equipe/piloto` |  |
| S08 | 06 §1 PROPLAN | Indicadores de espaço para o PDI e o ANUFAC | Atende em parte | Atende | `/equipe/ocupacao/reservas.csv`, `/equipe/indicadores.csv` |  |
| S09 | 06 §1 Diretoria de Obras | Plantas só como referência interna | Atende | Atende | Campo área (m²); nada publicado | Na expansão, a planta da PREFCAM pode ser fundo do editor só para a equipe, com o termo de uso registrado (XB07); o público vê o desenho esquemático da equipe |

## Docs 07 e 08: casos reais e rede de parcerias

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| C01 | 07 lição 3 (IFMTmaps) | QR code com canal de correção | Atende | Atende | `/q/<código>`, Informar erro |  |
| C02 | 07 lição 7, caso 11 (UNSW) | Planejado x real como pergunta central do painel | Não atende | Atende | `/equipe/ocupacao` (planejado x real); `test_planejado_x_real` | Mostra "aguardando sensor" até haver leituras |
| C03 | 07 lição 8 | Responsável pela atualização de cada prédio e revisão semestral | Atende em parte | Atende | Cadastro do prédio; filtro de salas vencidas |  |
| C04 | 07 lição 9 | Medir o uso no início do semestre | Não atende | Atende | K5 por mês e por página |  |
| C05 | 07 lição 6, casos 9 e 10 | Privacidade do piloto: agregação por espaço, anonimização na origem, finalidade restrita, FAQ | Não atende | Atende | `/agora/piloto`; recusa de identificadores |  |
| C06 | 08 §2 | Dados e código abertos | Atende | Atende | `/dados`, licença no README |  |
| C07 | 08 §3 | Contatos só por canais institucionais; CRM da liga | Tarefa de pessoas | Tarefa de pessoas | - | CRM fora do app |
| C08 | 07 lição 1 | Apoio formal da PREFCAM antes do lançamento | Tarefa de pessoas | Tarefa de pessoas | - |  |

## Doc 09: indicadores K1 a K12

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| I01 | 09 §3 K1 | Cobertura de prédios: prédios no OSM / prédios da lista oficial da PREFCAM | Atende em parte | Atende (por importação) | Painel e `/equipe/indicadores` | Sem a lista, aparece o aproximado (pontos do mapa oficial com prédio no OSM: 66 de 69) |
| I02 | 09 §3 K2 | Salas de aula com cadastro completo / total | Atende | Atende | Painel | Hoje 0 de 95 (nenhuma sala conferida no local) |
| I03 | 09 §3 K3 | Registros com todos os campos obrigatórios / total (95%) | Atende | Atende | Painel; dicionário marca os obrigatórios |  |
| I04 | 09 §3 K4 | Locais verificados nos últimos 6 meses / total (90%) | Atende em parte | Atende | `/equipe/indicadores` | Agora conta salas e prédios |
| I05 | 09 §3 K5 | Sessões por mês (analytics sem cookies) | Não atende | Atende | `test_k5_conta_visitas_sem_cookie_nem_ip` | Entradas no site (visualizações sem Referer do próprio site) |
| I06 | 09 §3 K6 | Leituras por mês / QR codes instalados | Atende | Atende | Painel |  |
| I07 | 09 §3 K7 | Erros resolvidos em até 15 dias / recebidos (80%) | Atende | Atende | `/equipe/avisos`; `test_lembrete_de_prazo_vai_para_quem_edita` | Novo: e-mails ao autor e lembrete diário à equipe |
| I08 | 09 §3 K8 | Itens WCAG 2.2 AA atendidos na auditoria do 3.2 | Não atende | Atende | Registros > Auditoria do 3.2 | O dado vem do relatório do projeto 3.2 |
| I09 | 09 §3 K9 | Reuniões de gestão que usaram o painel | Não atende | Atende | Registros > Reuniões |  |
| I10 | 09 §3 K10 | Disponibilidade do dado do piloto (minutos com leitura / minutos de funcionamento) | Não atende | Atende | `test_k10_agregacao_e_alerta_de_contador_parado` | "Aguardando sensor" enquanto não há contador |
| I11 | 09 §3 K11 | Incidentes de dados pessoais (meta 0) | Não atende | Atende | Registros > Incidentes |  |
| I12 | 09 §3 K12 | Participantes em mapathons no ano (40) | Não atende | Atende | Registros > Mapathons | Só números; listas de presença fora do app |
| I13 | 09 §3 frequência | Acompanhamento mensal, semestral e por evento | Não atende | Atende | Rotina `indicadores`; histórico em `/equipe/indicadores` |  |
| I14 | 09 §3 | K1, K2, K5 e K10 decidem os portões das Fases 1 e 2 | Atende em parte | Atende | `/equipe/indicadores` |  |

## Doc 09: riscos e plano de resposta

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| R01 | 09 R1 | Só contagens agregadas; anonimização na origem; RIPD antes; FAQ; sem câmeras | Não atende | Atende | Piloto; `/agora/piloto` |  |
| R02 | 09 R3 | Responsável por prédio, revisão semestral, informar erro, última verificação | Atende em parte | Atende | Cadastro do prédio, filtro de vencidas, avisos |  |
| R03 | 09 R6 | Lista de exclusões validada pela segurança antes de publicar | Atende em parte | Atende | `/equipe/exclusoes` |  |
| R04 | 09 R7 | Inventário e reposição de QR codes | Atende | Atende | `/equipe/qrcodes`; lembrete de QR danificado |  |
| R05 | 09 R8 | Alerta de sensor offline no painel | Não atende | Atende | Rotina `piloto`; `test_k10_agregacao_e_alerta_de_contador_parado` |  |
| R06 | 09 R9 | Baixa adoção: QR codes, link compartilhável, medir o uso | Atende em parte | Atende | K5; PWA | Divulgação é tarefa da CP e da ASCOM |
| R07 | 09 R11 | Documentação no repositório | Atende | Atende | README, PRODUCAO.md, CONFORMIDADE.md |  |
| R08 | 09 R12 | Sem API comercial nem conta pessoal | Atende | Atende | OSM, Leaflet local |  |
| R09 | 09 R13 | Ocupação planejada como informativa; fonte oficial no NURCA/PROGRAD | Atende | Atende | `/agora`, página da sala |  |
| R10 | 09 §2 | Resposta a incidente: suspender, avisar coordenação e NTI, registrar, comunicar o encarregado, retomar só com nova aprovação | Não atende | Atende | `/equipe/piloto` (suspender), Registros > Incidentes; `test_incidente_segue_os_passos_e_so_encerra_com_a_causa_corrigida` |  |

## Doc 10: arquitetura técnica do mapa e da ocupação

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| A01 | 10 §1 | Fontes: OSM, plantas, cadastro, horários das turmas e contagens agregadas | Atende em parte | Atende (por importação) | `/dados`, importações da equipe |  |
| A02 | 10 §2 | Base no OSM sob a ODbL, com atribuição | Atende | Atende | Rodapé, `/dados` |  |
| A03 | 10 §2 | Convenções de etiquetas (building, name, ref, entrance, footway, steps, wheelchair, amenity, #MapaUFAC) | Atende | Atende | `coleta/osm.py` | O app lê essas etiquetas; aplicá-las no OSM é dos mapathons |
| A04 | 10 §2 | Atributos institucionais na base própria, não no OSM | Atende | Atende | Tabelas `sala` e `bloco` |  |
| A05 | 10 §3 bloco | bloco: código, nome, centro, osm_id, geometria, acessibilidade, responsável, última verificação | Atende | Atende | `/equipe/locais/<chave>`, levantamento |  |
| A06 | 10 §3 espaco | espaco com todos os campos, inclusive geometria (ponto ou polígono) | Atende em parte | Atende | Ponto da porta no levantamento; `/api/mapa.json` (portas) | Geometria como ponto da porta; na expansão, também o polígono da sala na planta interna (XB02) |
| A07 | 10 §3 | ocupacao_planejada: espaço, dia, início, fim, período, origem, sem nomes | Não atende | Atende | Tabela `ocupacao_planejada` |  |
| A08 | 10 §3 | ocupacao_observada: janela, método, valor agregado, faixa publicada | Não atende | Atende | Tabela `ocupacao_observada` | PIR só publica vazio ou em uso |
| A09 | 10 §3 | qr_code: código, espaço, instalação, situação | Atende | Atende | Tabela `qr_code` |  |
| A10 | 10 §3 | correcao sem dados pessoais obrigatórios | Atende | Atende | Tabela `correcao` |  |
| A11 | 10 §3 | Dicionário completo (valores permitidos e quem atualiza) aprovado antes do cadastro do CCET | Atende em parte | Atende | `/dados/dicionario` |  |
| A12 | 10 §4 | Mapa web com MapLibre ou Leaflet (raster) | Atende | Atende | `static/vendor/leaflet`, `static/vendor/maplibre` | Expansão: MapLibre GL JS na vista 3D (XA01, XA20) |
| A13 | 10 §4 | Tiles do extrato OSM em PMTiles servidos como arquivo estático | Atende em parte | Atende em parte | `TILE_URL`, `TILE_DIR` (`/tiles/{z}/{x}/{y}.png`); `test_tiles_proprios_mudam_a_csp_e_sao_servidos` | Tiles raster próprios ou do NTI; PMTiles (vetorial) não adotado |
| A14 | 10 §4 | GeoJSON (MVP) e PostGIS com API (Fase 2) | Atende em parte | Atende em parte | `/api/mapa.json`, `/dados/locais.geojson` | SQLite em vez de PostGIS: comporta o volume medido (PRODUCAO.md §9) |
| A15 | 10 §4 | Busca no navegador (MVP) e na API (Fase 2) | Atende | Atende | `/api/busca` |  |
| A16 | 10 §4 | PWA instalável que funciona com sinal fraco | Não atende | Atende | `/sw.js`, `/offline` |  |
| A17 | 10 §4 | Painel (Grafana ou Metabase) para PREFCAM e PROGRAD | Não atende | Atende | `/equipe/ocupacao`, CSV para o Metabase | Painel próprio em vez de Grafana/Metabase |
| A18 | 10 §4 | Analytics sem cookies e auto-hospedado | Não atende | Atende | Tabela `acesso_diario` | Contagem própria em vez do Umami |
| A19 | 10 §4 | Hospedagem: VM do NTI ou VPS (Fase 2), com pacote de implantação | Não atende | Atende | `deploy/`, PRODUCAO.md §4 | Não executado nesta máquina (sem Docker nem Linux); a VM depende do NTI (O01) |
| A20 | 10 §4 | Extração pela Overpass API | Atende | Atende | `coletar.py osm` |  |
| A21 | 10 §5 | Motor de rota a pé na Fase 2; no MVP, abrir a navegação do celular | Atende | Atende | `/rota`; `test_rota_entre_predios_tem_passos` | Dijkstra próprio sobre o OSM, mais links para o app de mapas |
| A22 | 10 §5 | Perfil acessível que evita escadas e prefere rampas | Atende em parte | Atende em parte | `test_rota_sem_escadas_contorna` | Rampas e meios-fios quase não estão no OSM (mapathon com o 3.2). Dentro dos prédios com planta, a rota sem escadas usa rampa e elevador (XB09) |
| A23 | 10 §6.1 | NURCA/PROGRAD exportam a grade em CSV, sem nomes | Atende em parte | Atende (por importação) | Importação da grade |  |
| A24 | 10 §6.2 | Por sala: horas reservadas / horas disponíveis | Não atende | Atende | `/equipe/ocupacao/reservas.csv` | Horas disponíveis = janelas dos turnos do NURCA (77,8 h por semana) |
| A25 | 10 §6.3 | Mapa de calor por bloco e horário, salas com baixa e alta reserva, comparação entre semestres | Não atende | Atende | `/equipe/ocupacao` | Limiares 30% e 80%: proposta a validar |
| A26 | 10 §6.4 | Dado informativo; a fonte oficial continua no sistema acadêmico | Atende | Atende | Avisos em `/agora` e no painel |  |
| A27 | 10 §7 opção A | Wi-Fi agregado: o NTI exporta a contagem por ponto de acesso a cada 10 a 15 min | Não atende | Atende (por importação) | Importação de contagens | Calibração "dispositivos por pessoa" por contador |
| A28 | 10 §7 opções B e C | ESP32 com PIR ou ToF enviando contagens (MQTT com TLS) | Não atende | Atende em parte | API HTTPS com token | O aparelho envia por HTTPS; broker MQTT não incluído |
| A29 | 10 §7 opção D | Check-in por QR sem identificação | Não atende | Não atende | - | Opção não escolhida pelo doc (a A é a preferencial) |
| A30 | 10 §7 opção E | Câmeras fora do escopo | Atende | Atende | - | O guia com câmera (XB12) não conta pessoas: a imagem fica só na tela do celular de quem usa (XB16) |
| A31 | 10 §7 regra 1 | Nenhum identificador de dispositivo armazenado; agregação na origem | Não atende | Atende | Recusa de campos como mac, ip, device |  |
| A32 | 10 §7 regra 2 | Publicar só faixas, nunca contagens baixas exatas | Não atende | Atende | Página da sala com contador |  |
| A33 | 10 §7 regra 3 | Finalidade restrita: gestão e informação, proibido controle de frequência | Não atende | Atende | `/agora/piloto` |  |
| A34 | 10 §7 regra 4 | Retenção: brutas 90 dias, série por hora sem prazo | Não atende | Atende | Rotina `limpeza` |  |
| A35 | 10 §7 regra 5 | FAQ público e RIPD aprovados antes da instalação | Não atende | Atende | Trava em `/equipe/piloto` |  |
| A36 | 10 §7 | Rede separada para IoT | Depende de terceiro | Depende de terceiro | - | NTI |
| A37 | 10 §8 | HTTPS em tudo; segredos fora do repositório | Atende em parte | Atende | Pré-voo (BASE_URL https, SECRET_KEY); HSTS; `.gitignore` |  |
| A38 | 10 §8 | Painel e edição com login institucional; leitura pública do mapa | Atende em parte | Atende em parte | `/entrar`, `contas.autenticar()` | Contas próprias com papéis; o login institucional depende do NTI |
| A39 | 10 §8 | Lista de exclusões validada pela segurança antes de cada publicação | Atende em parte | Atende | `/equipe/exclusoes` |  |
| A40 | 10 §8 | Backup semanal do cadastro | Não atende | Atende | `python tarefas.py backup`; `test_backup_integro_e_restauracao_guarda_o_banco_atual` | Diário, 14 cópias |
| A41 | 10 §8 | Monitoramento de disponibilidade e de sensores offline | Não atende | Atende | `/saude`; rotina `piloto` |  |
| A42 | 10 §8 | Registro de mudanças e "última verificação" em cada local | Atende | Atende | Painel (registro com autor), `/equipe/auditoria` |  |
| A43 | 10 §8 | Revisão automática de dependências | Não atende | Atende em parte | `.github/dependabot.yml` | Ativar no repositório da LASI |
| A44 | 10 §9 Fase 1 | PWA, páginas por local, QR codes, informar erro, analytics sem cookies | Atende em parte | Atende | Linhas V01, V09, I05 |  |
| A45 | 10 §9 Fase 2 | API, todas as salas, ocupação planejada, painel, rotas, piloto com RIPD | Não atende | Atende em parte | Linhas V04, V05, A14 | Sem PostGIS; piloto pronto mas sem contador e sem RIPD |
| A46 | 10 §9 Fase 3 | Campus Floresta, API para o Portal 3.4, dados abertos publicados, navegação indoor | Atende em parte | Atende em parte | `/dados`, `/dados/dicionario.csv`, `/interior/<prédio>` | Dados abertos e, na expansão, o guia dentro dos prédios pelo QR code e pela bússola (XB08 a XB13), sem posicionamento indoor; Campus Floresta e API ficam para 2028 |

## 00/05: base legal e normas

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| L01 | 00/05 §1 LGPD | Coletar o mínimo de dados pessoais, com finalidade clara | Atende | Atende | Formulário de aviso; PRODUCAO.md §7 | Novo: retenção automática |
| L02 | 00/05 §1 e §4 LGPD | RIPD quando houver risco (3.7: piloto de ocupação) | Não atende | Atende | Trava do piloto | Escrever o RIPD é tarefa da coordenação |
| L03 | 00/05 §1 LGPD | Nada de dados pessoais em repositórios públicos | Atende | Atende | Banco entregue vazio; `.gitignore`, `.dockerignore`; `test_fotos_das_ocorrencias_e_outros_envios_ficam_fora_do_git_e_da_imagem` | Expansão: `data/uploads/`, `data/plantas_fundo/` e `data/acervo/` (fotos, gravações e termos assinados) ficam fora do Git e da imagem Docker. Rodada 4: também `data/ocorrencias/` (fotos das ocorrências); os vídeos de pessoa do guia 3D ficam em `data/uploads/holograma/` |
| L04 | 00/05 §1 LAI | Mapas respeitam informações classificadas | Atende em parte | Atende | Lista de exclusões |  |
| L05 | 00/05 §1 LBI e §2 eMAG/WCAG 2.2 | Produto acessível (WCAG 2.2 AA) | Atende em parte | Depende de terceiro | Rótulos, foco visível, teclado, contraste, sem barra fixa sobre o foco | Auditoria do projeto 3.2 |
| L06 | 00/05 §1 Governo Digital | Dados abertos e padrões abertos | Atende | Atende | CSV, GeoJSON, dicionário |  |
| L07 | 00/05 §4 | Licença aberta definida (ODbL/Apache para o 3.7) | Atende em parte | Atende em parte | README (licenças) | Dados ODbL; código MIT desde a fase 1: trocar para Apache é decisão da equipe |
| L08 | 00/05 §1 e §4 | Compras pela PRAD e tombamento (sensores) | Tarefa de pessoas | Tarefa de pessoas | - |  |
| L09 | 00/05 §4 | Autorização de espaço e segurança (PREFCAM) | Não atende | Atende | Registros > Aprovações; travas | A autorização em si é tarefa de pessoas |
| L10 | 00/05 §1 | Termo de adesão ao voluntariado | Tarefa de pessoas | Tarefa de pessoas | - |  |

## Roteiro de apresentação v4 (slides 50 e 51 e demonstração)

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| T01 | Slide 50 | Achar qualquer sala pelo celular | Atende | Atende | Busca, `/sala/<chave>`, telas de celular |  |
| T02 | Slide 50 | Cadastro único de salas e laboratórios | Atende | Atende | `/equipe/salas` |  |
| T03 | Slide 50 | Busca de salas e rotas acessíveis no celular | Atende | Atende | `/rota?...&sem_escadas=1` |  |
| T04 | Slide 50 | QR codes nas portas | Atende | Atende | `/equipe/qrcodes` |  |
| T05 | Slide 50 | Ocupação planejada contra a real | Não atende | Atende | `/equipe/ocupacao` | O "real" aparece quando houver contador |
| T06 | Slide 50 | Chegar depois ao monitoramento em tempo real | Não atende | Atende (por importação) | `/equipe/piloto` |  |
| T07 | Slide 50 | Primeira entrega: app beta com prédios, salas do CCET e cerca de 30 QR codes | Atende | Atende | `/`, K2, O3 |  |
| T08 | Slide 51 | QR na porta abre a sala com capacidade, recursos e acessibilidade e segue a rota no mapa aberto | Atende | Atende | `/q/<código>`, `/sala/<chave>`, `/rota` | Capacidade e recursos aparecem depois do levantamento; a rota vai até a porta |
| T09 | Slide 51 | Canal para as pessoas apontarem erros (como o IFMTmaps) | Atende | Atende | Informar erro |  |
| T10 | Slide 51 | Painel de ocupação planejada contra a real (UNSW) | Não atende | Atende | `/equipe/ocupacao` |  |
| T11 | Demonstração | Buscar "A06-102" e abrir a página da sala | Atende em parte | Atende em parte | `/buscar?q=A06` | O código A06-102 não está em fonte pública; a busca acha o Bloco A06 e acha a sala quando a equipe grava o código da porta |
| T12 | Demonstração | Prédios do OpenStreetMap aparecem mesmo sem internet | Atende | Atende | Extrato salvo; PWA |  |

## Base de produção pedida nesta revisão (brief da fase 2A; doc 10 §8)

| ID | Fonte (doc e seção) | O que o documento pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| B01 | Brief: contas | Contas individuais com papéis no lugar da senha única | Não atende | Atende | `/equipe/usuarios`; `tests/test_contas.py` |  |
| B02 | Brief: login | /entrar e /sair, sessão de 8 h, sessão nova no login, bloqueio de 15 min depois de 5 erros, senha de 10+, link de senha | Não atende | Atende | `test_bloqueio_depois_de_5_falhas_por_email_e_por_ip`, `test_admin_cria_conta_com_convite_e_link_vale_uma_vez` |  |
| B03 | Brief: modo local | Sem contas, em desenvolvimento e no próprio computador: abre com a faixa "Modo local sem contas" | Não atende | Atende | `test_modo_local_some_quando_existe_conta_e_nunca_vale_em_producao` |  |
| B04 | Brief: auditoria | Quem fez o quê e quando, com filtros, IP truncado e retenção de 1 ano | Atende em parte | Atende | `/equipe/auditoria`; `test_auditoria_registra_mudancas_e_exportacoes_com_filtro` |  |
| B05 | Brief: administração | Telas de usuários, operação e e-mails | Não atende | Atende | `/equipe/usuarios`, `/equipe/operacao`, `/equipe/emails` |  |
| B06 | Brief: e-mails | Caixa de saída com modos arquivo, smtp e desligado, tentativas com espera crescente | Não atende | Atende | `test_smtp_com_falha_tenta_de_novo_e_desiste_depois_de_5` | Não há mensagem de assinatura neste projeto (sem link de descadastro) |
| B07 | Brief: rotinas | tarefas.py com backup, emails, coletar, limpeza, rotinas do projeto, verificar e loop, registradas em tarefas_execucoes | Não atende | Atende | `test_rotinas_backup_emails_limpeza_e_registro`, `test_loop_roda_uma_volta_so_das_rotinas_pedidas` |  |
| B08 | Brief: backup | Backup online com integrity_check, limpeza das antigas e restauração | Não atende | Atende | `gerenciar.py restaurar`; `test_backup_apaga_copias_antigas` | Expansão: os arquivos enviados entram no backup e na restauração (XI02) |
| B09 | Brief: migrações | migracoes/NNNN_*.sql, schema_migrations, banco da fase 1 atualizado sem perder linhas | Não atende | Atende | `test_migracao_do_banco_da_fase_1_sem_perder_linhas` | Testado com a cópia do banco entregue antes desta revisão |
| B10 | Brief: saúde | GET /saude com ok, degradado (200) e erro (503) | Não atende | Atende | `test_saude_ok_degradado_e_erro` |  |
| B11 | Brief: cabeçalhos | CSP sem inline, nosniff, Referrer-Policy, Permissions-Policy, COOP, HSTS | Atende em parte | Atende | `test_cabecalhos_completos_e_geolocalizacao_so_onde_usa` |  |
| B12 | Brief: limites | Limite por IP no login e nos formulários públicos, página 429 | Atende em parte | Atende | `test_limite_do_formulario_de_login_da_429`, `test_limite_de_avisos_por_hora` |  |
| B13 | Brief: erros e logs | Páginas 403, 404, 429 e 500 (com id do pedido); log com rotação e linha de acesso sem tokens | Atende em parte | Atende | `test_erro_500_mostra_codigo_do_pedido`, `test_log_de_acesso_sem_token_nem_senha` |  |
| B14 | Brief: servidor | servir.py (waitress) com pré-voo que impede subir em produção com ERRO | Não atende | Atende | `test_servir_recusa_producao_com_erro`, `tests/test_e2e.py` |  |
| B15 | Brief: implantação | Dockerfile, docker-compose, Caddyfile, nginx.conf, systemd e script do Windows | Não atende | Atende | `deploy/` | Não executados aqui (sem Docker nem Linux); o .ps1 passou no parser |
| B16 | Brief: LGPD | Rotina de retenção por tipo de dado | Atende em parte | Atende | `python tarefas.py limpeza` |  |
| B17 | Brief: banco | Banco entregue migrado e vazio, sem contas | Atende | Atende | `data/mapa.db` | Migrado até a 0007 em 06/12/2026, sem contas nem linhas de uso |
| B18 | Brief: configuração | .env.example com todas as variáveis e comentários | Atende em parte | Atende | `.env.example` |  |

## Expansão pedida pela equipe LASI, 05-06/12/2026

Pedido da equipe (05/12/2026): QR code 3D que conta a história do lugar, salas de cada bloco com vista por dentro e guia,
AR que mostra em tempo real para onde ir, vista aérea só do campus, detalhes dos bens para quem cuida do patrimônio,
visualização 3D mais fácil, estacionamentos, salas de pesquisa e mais informação dentro do campus. Os documentos de
planejamento não tinham esses itens (o doc 01 deixa a navegação indoor por posicionamento para depois de 2027): são
requisitos novos. Foram feitos em três pacotes, A (Mapa), B (Guia) e C (Acervo), e juntados na integração de 06/12/2026,
que também simplificou o cabeçalho e pôs os arquivos enviados no backup (linhas XI, pedido de 06/12/2026).

"Antes" é o MVP entregue em 05/12/2026 (fase 2A), antes da expansão; "Agora" é o estado depois dos três pacotes e da
integração. Requisito de tela ou dado que não existia ficou "Não atende" em "Antes"; requisito transversal que a base já
cumpria nas telas antigas (cabeçalhos por rota, lista de exclusões, auditoria, acessibilidade, migrações, uso sem
internet) ficou "Atende em parte". Telas e vídeos de cada pacote: `fase3\3.7\Mapa\telas`, `Guia\telas` e `Acervo\telas`
na pasta de trabalho da LASI.

### Pacote A (Mapa): vista do campus, 3D, estacionamentos, pesquisa e "No campus"

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XA01 | Pedido da equipe LASI, 05/12/2026 | Vista aérea só do campus, sem mapa da cidade em volta | Não atende | Atende | `/vista`; `test_api_da_vista_tem_so_dados_do_campus`, `test_vista_3d_sem_pedidos_para_fora_e_com_teclado` | Antes o mapa usava os tiles da cidade. Agora: 0 pedidos para fora do site no teste com o Edge |
| XA02 | Pedido da equipe LASI, 05/12/2026 | Foto aérea real só quando a equipe configurar (drone ou ortofoto) e se a licença permitir | Não atende | Atende | `ORTOFOTO_URL`; `test_csp_e_permissions_policy_por_rota` | Desligada por padrão. OpenAerialMap sem imagem do campus em 06/12/2026 |
| XA03 | Pedido da equipe LASI, 05/12/2026 | Visualização 3D mais fácil de entender: altura, cor por categoria, legenda | Não atende | Atende | `/vista`; `test_altura_segue_a_ordem_do_pedido`, `test_categoria_mostra_de_onde_veio_e_a_equipe_vale_mais` | 117 de 119 alturas estimadas até o levantamento de andares |
| XA04 | Pedido da equipe LASI, 05/12/2026 | Câmeras prontas (visão geral, entrada principal, cada bloco), bússola e recomeçar | Não atende | Atende | `/vista` | Entrada: contorno "Bloco C05 - Pórtico de Entrada" |
| XA05 | Pedido da equipe LASI, 05/12/2026 | Painel do prédio: salas por andar, serviços, pesquisa, planta, histórias, rota | Atende em parte | Atende | `/vista/painel?predio=A06`; `test_painel_do_predio_salas_pesquisa_e_estacionamento` | Antes só a página do prédio tinha salas por andar e Como chegar |
| XA06 | Pedido da equipe LASI, 05/12/2026 | Alternativa em texto e teclado para a tela WebGL | Não atende | Atende | `/vista/lista`; `test_lista_em_texto_tem_a_mesma_informacao`, `test_vista_3d_sem_pedidos_para_fora_e_com_teclado` | Sem WebGL, aviso com link para a lista |
| XA07 | Pedido da equipe LASI, 05/12/2026 | Estacionamentos: onde ficam, vagas, reservadas, coberto, acesso, blocos perto a pé, rota | Atende em parte | Atende | `/estacionamentos`; `test_levantamento_do_estacionamento_e_referencia_legal` | Antes os 14 estacionamentos do OSM só apareciam no mapa. Vagas: 0 contadas no OSM, entram pelo levantamento; mínimos legais só como referência |
| XA08 | Pedido da equipe LASI, 05/12/2026 | Equipe completa os estacionamentos no levantamento em campo | Não atende | Atende | `/equipe/vista/estacionamento/<osm>`; `test_telas_da_equipe_pedem_login_papel_e_csrf` | Contar no local é Tarefa de pessoas |
| XA09 | Pedido da equipe LASI, 05/12/2026 | Salas de pesquisa e laboratórios por bloco, "a conferir" até confirmar | Atende em parte | Atende | `/pesquisa`; `test_pesquisa_comeca_a_conferir_e_a_equipe_confirma_o_predio`, `test_sala_de_pesquisa_do_cadastro_entra_na_pesquisa` | Antes laboratórios só pelo cadastro. 28 espaços, 0 conferidos: confirmar o local é Tarefa de pessoas |
| XA10 | Pedido da equipe LASI, 05/12/2026 | Coletor da lista de laboratórios multiusuário da PROPPI | Não atende | Atende | `coleta/proppi.py`; `test_pagina_do_laboratorio_sem_nomes_nem_telefones`, `test_coletor_da_proppi_pede_so_as_paginas_do_campus_rio_branco` | Sem nomes, telefones e e-mails |
| XA11 | Pedido da equipe LASI, 05/12/2026 | Coletor do OSM com tudo dentro do campus, uma consulta, data e ODbL | Atende em parte | Atende | `coleta/osm_extra.py`; `test_processa_a_resposta_gravada_com_fonte_data_e_odbl`, `test_coletar_faz_uma_consulta_e_grava_o_extrato` | Antes o coletor trazia prédios, vias, estacionamentos, lagos e paradas, sem pontos nem etiquetas de altura |
| XA12 | Pedido da equipe LASI, 05/12/2026 | Mais informação: tudo no campus por categoria, pontos que o OSM não tem, horário, fotos, fonte; tudo na busca | Atende em parte | Atende | `/campus`; `test_ponto_rascunho_publicado_retirado_com_foto`, `test_busca_acha_pontos_estacionamentos_e_laboratorios` | Cadastro da equipe começa vazio |
| XA13 | Pedido da equipe LASI, 05/12/2026 | Fotos conferidas pelo conteúdo e pelo tamanho, fora de `static/`, servidas com o tipo certo e `nosniff`, sem metadados | Não atende | Atende | `test_foto_conferida_pelo_conteudo_e_sem_metadados`, `test_webp_sem_exif` | JPEG mantém só a orientação |
| XA14 | Pedido da equipe LASI, 05/12/2026 | Página do bloco: salas primeiro, por andar, com filtros e links | Atende em parte | Atende | `/local/A07`; `test_pagina_do_bloco_mostra_as_salas_primeiro_com_filtros_e_links` | Antes as salas por andar ficavam no meio da página, sem filtros |
| XA15 | Pedido da equipe LASI, 05/12/2026 | CSP e Permissions-Policy por rota | Atende em parte | Atende | `test_csp_e_permissions_policy_por_rota`; e2e com 0 violações | Sem `blob:` nem `unsafe-eval` |
| XA16 | Pedido da equipe LASI, 05/12/2026 | Lista de exclusões vale na vista, no painel, na busca e na pesquisa | Atende em parte | Atende | `test_lista_de_exclusoes_some_da_vista_e_da_busca` | |
| XA17 | Pedido da equipe LASI, 05/12/2026 | Auditoria de toda mudança do pacote | Atende em parte | Atende | `test_ponto_rascunho_publicado_retirado_com_foto`, `test_levantamento_do_estacionamento_e_referencia_legal` | |
| XA18 | Pedido da equipe LASI, 05/12/2026 | Migrações aplicam toda versão pendente | Atende | Atende | `test_migracoes_aplicam_cada_versao_que_falta_e_nao_so_a_maior` | `migracoes.py` já aplicava por conjunto; teste novo |
| XA19 | Pedido da equipe LASI, 05/12/2026 | Funciona sem internet (sem tiles de fora) | Atende em parte | Atende | e2e; o PWA guarda `/api/vista.json` e os arquivos da MapLibre depois da primeira visita | |
| XA20 | Pedido da equipe LASI, 05/12/2026 | Biblioteca de terceiros guardada no projeto com licença, versão e origem | Atende em parte | Atende | `static/vendor/LEIAME.md`, `static/vendor/maplibre/LICENSE.txt`, `static/LICENCAS.txt` | MapLibre GL JS 5.24.1 (BSD-3-Clause), integridade do npm conferida |

### Pacote B (Guia): plantas internas, rotas dentro do prédio, QR code como âncora e guia com câmera

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XB01 | Pedido da equipe LASI, 05/12/2026 | Planta por prédio e andar, desenhada pela equipe sobre o contorno georreferenciado do OSM, começando vazia | Não atende | Atende | `/equipe/plantas/A07/0`; `test_todo_predio_comeca_sem_planta`, `test_quadro_novo_cobre_o_predio_com_margem_de_3_m`, `test_georef_ida_e_volta_e_rumos`, `test_angulo_principal_do_contorno` | 0 plantas levantadas (Tarefa de pessoas) |
| XB02 | Pedido da equipe LASI, 05/12/2026 | Salas (retângulo ou polígono) ligadas ao cadastro, corredores, portas, escadas, rampas, elevadores, banheiros, entradas e QR codes | Não atende | Atende | `test_validar_recusa_desenho_invalido_e_limpa_textos`, `test_editor_com_mouse_teclado_e_toque` | |
| XB03 | Pedido da equipe LASI, 05/12/2026 | Editor em SVG com mouse e toque, encaixe, desfazer e alternativa de teclado para mover | Não atende | Atende | `test_editor_com_mouse_teclado_e_toque` | Edge com mouse, teclado e toque no celular |
| XB04 | Pedido da equipe LASI, 05/12/2026 | Versões: rascunho, revisão e publicada; aprovação pela coordenação; histórico; devolver com nota; tirar do ar; restaurar | Não atende | Atende | `test_rascunho_revisao_publicacao_e_historico`, `test_papeis_ver_desenhar_e_publicar`, `test_migracao_0006_uma_publicada_e_um_rascunho_por_andar` | Aprova quem tem `publicar` (admin) |
| XB05 | Pedido da equipe LASI, 05/12/2026 | Duas pessoas no mesmo andar não sobrescrevem o trabalho uma da outra | Não atende | Atende | `test_editor_nao_sobrescreve_o_rascunho_de_outra_pessoa` | 409 com recado |
| XB06 | Pedido da equipe LASI, 05/12/2026 | Auditoria de toda mudança das plantas | Atende em parte | Atende | `test_rascunho_revisao_publicacao_e_historico`, `test_imagem_de_fundo_so_para_a_equipe` | |
| XB07 | Pedido da equipe LASI, 05/12/2026 | Planta da PREFCAM como fundo só para a equipe, com termo; conferida pelo conteúdo e tamanho; fora de `static/`; tipo certo e `nosniff`; nunca pública | Não atende | Atende | `test_imagem_de_fundo_so_para_a_equipe` | PNG, JPEG ou WebP até 2,5 MB |
| XB08 | Pedido da equipe LASI, 05/12/2026 | Vista pública por dentro: andares, salas, recursos acessíveis | Não atende | Atende | `/interior/A07`; `test_vista_publica_rota_sem_escadas_e_guia` | |
| XB09 | Pedido da equipe LASI, 05/12/2026 | Como chegar à sala dentro do prédio: menor caminho da entrada ou do QR, sem escadas, passos com distância, curvas e troca de andar, desenhado na planta | Não atende | Atende | `test_rota_com_escada_e_sem_escadas_pelo_elevador`, `test_passos_a_partir_do_qr_e_da_sala`, `test_vista_por_dentro_passo_a_passo_e_celular` | |
| XB10 | Pedido da equipe LASI, 05/12/2026 | Rota completa: campus, entrada, sala | Atende em parte | Atende | `test_rota_completa_do_campus_ate_a_sala` | Antes a rota a pé terminava na porta quando a equipe gravava o ponto; agora segue por dentro, também a partir do "Como chegar" |
| XB11 | Pedido da equipe LASI, 05/12/2026 | QR code como âncora: `/q/<código>` mostra "você está aqui" na planta e o guia parte dali | Não atende | Atende | `test_qr_ancora_mostra_voce_esta_aqui` | QR removido deixa de valer na hora |
| XB12 | Pedido da equipe LASI, 05/12/2026 | Guia com câmera ao ar livre: seta para o próximo ponto, distância, instrução, chegada; GPS e bússola com permissão no toque | Não atende | Atende | `test_guia_com_camera_falsa_gps_fixo_e_bussola_sintetica` | Sem WebXR (não funciona no iPhone) |
| XB13 | Pedido da equipe LASI, 05/12/2026 | Guia dentro do prédio: último QR mais a bússola, aviso de que é aproximado, nova âncora no próximo QR | Não atende | Atende | idem; `test_arvore_leva_do_gps_e_do_qr_ate_a_sala` | |
| XB14 | Pedido da equipe LASI, 05/12/2026 | Mostrar a precisão; GPS ruim avisa e passa para o modo só bússola | Não atende | Atende | `test_guia_com_camera_falsa_gps_fixo_e_bussola_sintetica` (precisão de 60 m) | |
| XB15 | Pedido da equipe LASI, 05/12/2026 | Modo sem câmera e passos em texto | Não atende | Atende | idem; `test_pagina_do_guia_sem_javascript` | |
| XB16 | Pedido da equipe LASI, 05/12/2026 | Câmera, posição e QR lido não saem do celular | Não atende | Atende | `test_arvore_nunca_recebe_a_posicao`; e2e confere que o pedido leva só o destino | Dito na tela do guia |
| XB17 | Pedido da equipe LASI, 05/12/2026 | Contas da seta e dos passos iguais no celular e no servidor | Não atende | Atende | `test_contas_do_celular_iguais_as_do_python`, `test_rumo_da_bussola_pela_formula_do_w3c`, `test_rumos_da_planta_batem_com_o_mapa` | |
| XB18 | Pedido da equipe LASI, 05/12/2026 | Câmera, localização e sensores só na página do guia; `media-src 'self' blob:` só nela | Atende em parte | Atende | `test_camera_e_localizacao_so_na_pagina_do_guia` | 0 violações da CSP no Edge |
| XB19 | Pedido da equipe LASI, 05/12/2026 | Espaço restrito e prédio da lista de exclusões fora do público, também como passagem | Atende em parte | Atende | `test_sala_restrita_e_predio_oculto_no_publico`, `test_sala_restrita_nao_e_passagem`, `test_destinos_do_guia` | |
| XB20 | Pedido da equipe LASI, 05/12/2026 | Alternativa em texto, teclado, rótulos, foco visível, contraste AA, celular primeiro | Atende em parte | Atende | e2e (celular sem vazar para os lados, leitor de tela anuncia); listas em texto nas telas com SVG ou câmera | Falta teste com leitor de tela real (Tarefa de pessoas, com o projeto 3.2) |
| XB21 | Pedido da equipe LASI, 05/12/2026 | Guia em produção só com HTTPS (câmera, GPS e bússola pedem contexto seguro) | Atende em parte | Atende | Pré-voo (`BASE_URL` com `https://` e `COOKIE_SECURE=1` em produção); PRODUCAO.md, seção 11 | Testar em Android e iPhone reais antes de divulgar |

### Pacote C (Acervo): histórias dos lugares, placa 3D com Braille e patrimônio por sala

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XC01 | Pedido da equipe LASI, 05/12/2026 | História de um prédio, de uma sala ou de um ponto do mapa: título, resumo, texto, transcrição, narração, fotos, fontes e época | Não atende | Atende | `/equipe/historias/nova`, `/historia/<id>`; `test_historia_de_rascunho_ate_publicada` | Banco entregue sem histórias |
| XC02 | Pedido da equipe LASI, 05/12/2026 | Gravação de uma pessoa real, enviada (MP3, M4A, Ogg ou WebM até 15 MB) ou gravada no navegador, sempre com transcrição | Não atende | Atende | `/equipe/historias/<id>/gravar`; `test_gravacao_em_partes_autorizacao_e_revogacao`, `test_audio_reconhecido_pelo_conteudo`, `test_audio_falso_e_recusado`, `test_envio_em_partes_recusa_o_que_nao_e_audio_e_partes_erradas`, `test_gravar_publicar_e_ouvir_a_historia` | Envio em partes de 1 MB: os limites de 3 MB do app e de 4 MB do proxy continuam |
| XC03 | Pedido da equipe LASI, 05/12/2026 | Sem gravação, a voz sintética do navegador (Web Speech API, pt-BR) lê o texto, com o rótulo "voz sintética do navegador" | Não atende | Atende | `/historia/<id>`; `test_frases_para_a_voz_sintetica` | O Edge sem interface não tem vozes; falta ouvir num celular real |
| XC04 | Pedido da equipe LASI, 05/12/2026 | Fotos com legenda, crédito e licença, conferidas pelo conteúdo e sem metadados; foto com pessoa só com autorização de imagem | Não atende | Atende | `test_fotos_sem_metadados`, `test_foto_com_pessoa_precisa_de_autorizacao_e_perde_o_gps` | O navegador reduz a foto a 2.000 px |
| XC05 | Pedido da equipe LASI, 05/12/2026 | Fluxo rascunho, em revisão e publicada; publicar e devolver só pela coordenação; retirar do ar | Não atende | Atende | `test_historia_de_rascunho_ate_publicada`, `test_permissoes_por_pagina` | Publica quem tem `publicar` (admin) |
| XC06 | Pedido da equipe LASI, 05/12/2026 | Autorização por escrito gerada a partir do caso (voz, imagem, texto narrado, nome, dados sensíveis, menor com responsável), para imprimir, com o termo assinado guardado | Não atende | Atende | `/equipe/historias/autorizacoes/<id>/termo`; `test_gravacao_em_partes_autorizacao_e_revogacao` | Código Civil, art. 20; LGPD, arts. 7º, 8º, 11 e 14; Lei nº 9.610/1998, arts. 29, 49 e 50 |
| XC07 | Pedido da equipe LASI, 05/12/2026 | Revogação tira a história do ar e apaga do disco a gravação e as fotos ligadas; pedido do público pela página da história | Não atende | Atende | `test_gravacao_em_partes_autorizacao_e_revogacao`, `test_pedido_de_retirada_pelo_publico` | E-mail do pedido apagado ao encerrar ou em 90 dias |
| XC08 | Pedido da equipe LASI, 05/12/2026 | Página pública da história, lista por lugar e ligação na página que o QR abre, na página do prédio e no mapa | Não atende | Atende | `/historias`, `/q/<código>`, `/api/historias.json`; `test_historia_de_sala_aparece_na_pagina_do_qr`, `test_gravar_publicar_e_ouvir_a_historia` | Pelo QR, a história aparece logo depois do cabeçalho da sala |
| XC09 | Pedido da equipe LASI, 05/12/2026 | Começar só com história pública real, citada e com a fonte | Não atende | Atende | `data/historias_fontes.json`; `test_historias_de_fontes_publicas_entram_em_revisao` | 3 histórias (Reitoria e Bloco Djalma Batista) entram em revisão; a coordenação confere e publica |
| XC10 | Pedido da equipe LASI, 05/12/2026 | Auditoria de toda mudança das histórias, autorizações, arquivos, placas e patrimônio | Atende em parte | Atende | `test_historia_de_rascunho_ate_publicada`, `test_importacao_com_colunas_e_salas`, `test_patrimonio_nunca_vai_ao_publico`, `test_telas_da_placa` | Termo aberto e CSV exportado entram como exportação |
| XC11 | Pedido da equipe LASI, 05/12/2026 | Microfone só no gravador; `media-src 'self' blob:` só onde há áudio; arquivos servidos com o tipo gravado, `nosniff` e CSP `sandbox`, nunca executados | Atende em parte | Atende | `test_permissoes_por_pagina`, `test_gravacao_em_partes_autorizacao_e_revogacao` | Gravações e fotos fora do cache do PWA |
| XC12 | Pedido da equipe LASI, 05/12/2026 | Placa 3D de cada QR code em STL binário (mm): base, QR em relevo (módulo de 2 mm ou mais, zona de silêncio de 4 módulos), nome em Braille grau 1 e em letras em relevo, furos para fixar, opções de tamanho, prévia SVG e notas de impressão | Não atende | Atende | `/equipe/placas/Q0001`; `test_stl_binario_valido`, `test_qr_com_modulo_minimo_e_zona_de_silencio`, `test_svg_da_previa`, `test_telas_da_placa`, `test_placa_3d_e_conferencia_no_celular` | "Sala 2" com as opções padrão: 93 x 132 mm e cerca de 31 g |
| XC13 | Pedido da equipe LASI, 05/12/2026 | Malha pequena e válida: módulos vizinhos juntados em caixas, casca fechada, sem triângulo degenerado, caixa delimitadora certa | Não atende | Atende | `test_modulos_vizinhos_viram_caixas_que_cobrem_o_qr_exato`, `test_base_e_uma_casca_fechada_com_o_volume_certo`, `test_ponto_braille_e_calota_fechada` | 441 módulos escuros em 159 caixas na placa "Sala 2" |
| XC14 | Pedido da equipe LASI, 05/12/2026 | Braille do português (grau 1 com letras acentuadas, maiúsculas e números) e medidas da ABNT NBR 9050 | Não atende | Atende | `test_braille_letras_acentuadas_do_portugues`, `test_braille_maiusculas_numeros_e_separadores`, `test_braille_dimensoes_da_nbr_9050`, `test_letras_e_braille_seguem_a_nbr_9050` | Conferir a primeira placa com quem lê Braille e as medidas no texto de 2020 (Tarefa de pessoas) |
| XC15 | Pedido da equipe LASI, 05/12/2026 | Placa só para a equipe; download registrado | Não atende | Atende | `test_placa_so_para_a_equipe`, `test_telas_da_placa` | |
| XC16 | Pedido da equipe LASI, 05/12/2026 | Patrimônio interno por sala com papel novo `patrimonio` e a administração: tombamento, descrição, categoria, marca, modelo, série, estado, situação, setor, aquisição, valor, fotos, observações e última conferência | Não atende | Atende | `/equipe/patrimonio`; `test_quem_acessa_o_patrimonio`, `test_cadastro_de_bem_e_foto_sem_metadados` | Começa vazio |
| XC17 | Pedido da equipe LASI, 05/12/2026 | Importação do CSV do sistema de patrimônio da UFAC com o passo das colunas (ponto de troca da integração) e exportação CSV | Não atende | Atende (por importação) | `/equipe/patrimonio/importar`; `test_importacao_com_colunas_e_salas`, `test_adivinha_colunas_e_salas`, `test_estado_de_conservacao_do_sistema`, `test_importacao_recusa_arquivo_que_nao_e_csv` | O formato real do CSV da UFAC ainda não foi visto; o passo das colunas serve a qualquer CSV |
| XC18 | Pedido da equipe LASI, 05/12/2026 | Conferência no celular: abre a sala ou lê o QR, bens esperados, encontrado, não encontrado, em outra sala, estado mudou, bem sem cadastro; código de barras pelo BarcodeDetector; relatório por sala e por bloco para imprimir e assinar | Não atende | Atende | `test_conferencia_no_celular_e_relatorio`, `test_qr_da_porta_abre_a_sala_no_patrimonio`, `test_placa_3d_e_conferencia_no_celular` | BarcodeDetector só no Chrome do Android; sem ele, a pessoa digita o número |
| XC19 | Pedido da equipe LASI, 05/12/2026 | Patrimônio nunca em página pública nem nos dados abertos; a página da sala só mostra o resumo escolhido pela equipe | Não atende | Atende | `test_patrimonio_nunca_vai_ao_publico` | "Projetor: sim", sem tombamento nem valor |
| XC20 | Pedido da equipe LASI, 05/12/2026 | Papel novo sem perder contas; migração 0007 em bancos antigos; migrações aplicadas por conjunto | Atende em parte | Atende | `test_migracao_0007_preserva_contas_e_aceita_o_papel_patrimonio`, `test_banco_da_fase_1_recebe_a_0007`, `test_todo_papel_do_app_cabe_no_banco`, `test_migracao_aplica_toda_versao_pendente_mesmo_abaixo_da_maior` | As migrações já eram por conjunto; o papel é novo |
| XC21 | Pedido da equipe LASI, 05/12/2026 | Alternativa sem JavaScript, teclado, rótulos, foco visível e celular primeiro nas telas do pacote | Atende em parte | Atende | tocador com o `<audio>` do navegador e o texto; envio simples sem JavaScript; e2e no celular sem vazar para os lados | Falta teste com leitor de tela real (projeto 3.2) |

### Integração (06/12/2026)

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XI01 | Pedido da equipe LASI, 06/12/2026 | Cabeçalho que cabe em 1366 px e no celular, com todas as páginas ainda alcançáveis | Atende | Atende | `tests/test_navegacao.py` (31 testes, dois no Edge de 390 a 1366 px) | Antes da expansão eram 7 itens; com os pacotes chegou a 10 e "Equipe" saía da tela. Na integração ficaram 6 seções. Rodada 4 (07 e 08/12/2026): Mapa, Mapa 3D, Como chegar, Lugares, Ocorrências, "Equipe" e a busca, e a barra de abas no celular (linhas XN05 a XN07) |
| XI02 | Pedido da equipe LASI, 06/12/2026 | Fotos dos pontos, fundos das plantas, gravações, fotos e termos das histórias e fotos dos bens no backup e na restauração | Atende | Atende | `python tarefas.py backup`, `python gerenciar.py restaurar`; `tests/test_backup_arquivos.py` | Antes da expansão não havia arquivo enviado e o backup do banco cobria tudo. Agora a cópia é incremental, a restauração guarda o estado anterior e avisa revogação que volta a valer |

## Passada de interface e modo demonstração (pedido da equipe LASI, 06/12/2026)

Pedido da equipe (06/12/2026): "melhore o IHM das páginas, informações melhores de se entender, não muito texto, site
mais dinâmico, protótipos mais polidos e funcionais, melhorias internas, usuários de cada pode ser trocado facilmente
(já que é MVP)". "Antes" é o MVP de 06/12/2026 depois da integração (avaliação de 06/12/2026, 14h20); "Agora" é o
estado de 07/12/2026. Medição com o Edge pelo Playwright nas 51 telas, em 1366 x 768 e 390 x 844, com o mesmo banco de
teste antes e depois (palavras visíveis em `main`, contraste, rótulos, foco, alvos menores que 24 px e rolagem lateral a
320 px); os números, as telas de antes e depois e as notas estão em `fase3\ui\3.7-mapa-campus` na pasta de trabalho da
LASI.

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XU01 | Pedido da equipe LASI, 06/12/2026 | IHM: cada tela começa pela ação principal, com no máximo uma linha de descrição; a sala com Como chegar, Ver na planta e Guia com câmera a um toque | Atende em parte | Atende | `/sala/jersey-nazareno-sala-5`, `/q/Q0001`, `/local/A07`; `tests/test_interior.py::test_qr_ancora_mostra_voce_esta_aqui` (ações do topo) | Antes a planta e o guia ficavam num cartão abaixo do cabeçalho e a página da sala chegava a 4.939 px de altura no celular |
| XU02 | Pedido da equipe LASI, 06/12/2026 | Não muito texto: pelo menos 35% menos palavras visíveis nas telas principais, sem perder informação | Não atende | Atende | medição antes e depois nas 22 telas principais em 1366 px: 15.939 e 10.273 palavras (35,5% a menos) | O texto foi para "Como funciona" (seções que abrem), abas e a página Sobre; avisos legais e da LGPD continuam no ponto de coleta |
| XU03 | Pedido da equipe LASI, 06/12/2026 | Informação mais fácil de entender: números em cartões, situação em selo com texto, históricos em linha do tempo, legendas em chips | Atende em parte | Atende | `/rota`, `/estacionamentos`, `/pesquisa`, `/equipe/` (últimas mudanças), `/equipe/historias` | O selo sempre tem texto, nunca só cor; o painel já tinha os indicadores em cartões |
| XU04 | Pedido da equipe LASI, 06/12/2026 | Tabelas com cabeçalho fixo, ordenação, filtro enquanto se digita e estado vazio com um próximo passo | Não atende | Atende | `/equipe/salas`, `/equipe/qrcodes`, `/equipe/plantas/`; `tests/test_navegacao.py::test_tabela_ordena_so_colunas_com_titulo_visivel` | Sem JavaScript a tabela aparece inteira, como antes |
| XU05 | Pedido da equipe LASI, 06/12/2026 | Site mais dinâmico, por melhoria progressiva: "/" leva à busca, folha do prédio por baixo do mapa no celular, avisos flutuantes, diálogo do site antes de apagar, revogar ou tirar do ar | Atende em parte | Atende | `/` a 390 px; `static/js/app.js`; CSP sem `unsafe-inline` (`tests/test_operacao.py::test_cabecalhos_completos_e_geolocalizacao_so_onde_usa`) | A busca enquanto se digita já existia; apagar usava o `confirm()` do navegador. Nenhuma biblioteca nova; respeita `prefers-reduced-motion`; tudo funciona sem JavaScript |
| XU06 | Pedido da equipe LASI, 06/12/2026 | Cabeçalho com menu no celular; abas da equipe agrupadas e trilha (breadcrumbs) | Atende em parte | Atende | `tests/test_navegacao.py::test_cabecalho_cabe_inteiro_do_tablet_ao_computador_e_no_celular_vira_barra_de_abas` (rodada 4: no celular, a barra de abas) | Antes, no celular, a faixa do menu rolava de lado e escondia 3 das 6 seções; a equipe tinha 14 abas em duas linhas e nenhuma trilha |
| XU07 | Pedido da equipe LASI, 06/12/2026 | Acessibilidade WCAG 2.2 AA nas telas novas: alvos de 24 px, reflow a 320 px, foco visível, contraste e rótulos | Atende em parte | Atende em parte | medição antes e depois nas 51 telas: telas que rolam de lado a 320 px, 12 e 0; alvos menores que 24 px no celular, 146 e 77 (nas 22 principais, 98 e 24; na vista 3D, 58 e 0); contraste, rótulos e foco sem problemas antes e depois | Os alvos que sobram são links de lista e de tabela com 19 a 22 px de altura (pesquisa, lista da vista, salas agora, QR codes) e as caixas de marcar de 18 px na edição da sala; ficam para a próxima passada, com o projeto 3.2 |
| XU08 | Pedido da equipe LASI, 06/12/2026 | Páginas de erro 403, 404, 429 e 500 com código, uma frase, busca e caminho de volta | Atende em parte | Atende | `/pagina-que-nao-existe`; `tests/test_http.py::test_pagina_de_erro_tem_busca_e_caminho_de_volta`, `tests/test_operacao.py::test_erro_500_mostra_codigo_do_pedido` | Antes o erro tinha o título, a mensagem e só o botão "Voltar ao mapa", sem busca |
| XU09 | Pedido da equipe LASI, 06/12/2026 | Usuários de cada papel trocados com um clique (é MVP): modo demonstração com uma persona por papel e o visitante | Não atende | Atende | `demonstrar.bat`; menu "Trocar usuário"; `tests/test_demonstracao.py::test_cada_persona_entra_pela_troca_e_tem_as_permissoes_do_papel`, `test_troca_pede_csrf_abre_sessao_nova_e_fica_na_auditoria` | Personas Administração, Equipe de campo, Ocupação e IoT, Patrimônio, Somente leitura e Visitante (sem conta); e-mail no domínio reservado demonstracao.example.org; senha que ninguém conhece; troca por POST com CSRF, sessão nova e auditoria |
| XU10 | Pedido da equipe LASI, 06/12/2026 | O modo demonstração não chega à produção: rotas só nele, banco próprio, HOST público só com autorização explícita, aviso no pré-voo | Não atende | Atende | `tests/test_demonstracao.py::test_sem_troca_de_usuario_fora_da_demonstracao`, `test_demonstracao_recusa_o_banco_do_pacote_e_host_publico`, `test_verificar_avisa_demonstracao_e_producao_recusa_contas_de_teste`; hash do `data/mapa.db` conferido no fim da suíte (`tests/conftest.py`) | Fora do modo as rotas respondem 404; o app recusa o banco do pacote; `HOST` fora do computador exige `DEMO_PUBLICA=1`; `verificar` dá AVISO e, em produção, ERRO com conta de teste no banco (PRODUCAO.md, seção 12) |
| XU11 | Pedido da equipe LASI, 06/12/2026 | Dados de teste em todos os estados de cada fluxo, marcados, sem misturar com o real | Não atende | Atende | `python gerenciar.py demo-preparar`; `tests/test_demonstracao.py::test_dados_de_teste_em_todos_os_estados_e_com_a_marca`, `test_preparar_de_novo_nao_duplica_nada`, `test_banco_do_pacote_nao_tem_contas_nem_dados` | Tudo com "Demonstração LASI" no nome, só no banco da demonstração; os dados públicos continuam os reais |
| XU12 | Pedido da equipe LASI, 06/12/2026 | Busca: quem digita "sala", "lab" ou um número vê as salas antes do prédio | Atende em parte | Atende | `/buscar?q=sala 5`; `tests/test_busca.py::test_quem_digita_sala_ou_numero_ve_a_sala_antes_do_predio` | Antes, um prédio cujo texto também casava vinha antes da sala |
| XU13 | Pedido da equipe LASI, 06/12/2026 | Mapa sem cobrir o cabeçalho fixo nem a folha do prédio no celular | Não atende | Atende | `tests/test_navegacao.py::test_mapa_fica_por_baixo_do_cabecalho_e_da_folha_do_celular` (Edge, 1366 e 390 px) | Defeito achado em 07/12/2026: as camadas do Leaflet (z-index 200 a 1000) pintavam por cima do cabeçalho quando a página rolava e por cima da folha do celular; o contêiner do mapa agora isola as camadas |
| XU14 | Pedido da equipe LASI, 06/12/2026 | Melhorias internas: defeitos achados na passada, cada um com teste | Não atende | Atende | `tests/test_demonstracao.py::test_paginas_mostram_a_demonstracao` (K6), `tests/test_ocupacao.py::test_pagina_agora_e_sala_mostram_o_plano`, `tests/test_navegacao.py::test_tabela_ordena_so_colunas_com_titulo_visivel` | K6 com vírgula decimal (saía "20.7"); o selo "Turma até ..." voltou a mostrar o curso; o teste da sala dependia da hora (falhava em horário de aula) e agora fixa o relógio; coluna sem título visível não ganha botão de ordenar de 14 px |
| XU15 | Pedido da equipe LASI, 06/12/2026 | Site de demonstração mais dinâmico e com pouco texto | Atende em parte | Atende | `site/index.html`; `python site/_fonte/gerar_site.py` (0 erros); `testar_js.py` da LASI (carrossel, abas, imagem ampliada, menu do celular) | Gerador v2 da LASI; abertura com a tela principal, cartões, números, carrossel dos quatro fluxos, vídeo de 48 s e telas do modo demonstração |

## Rodada 4: mapa 3D em camadas, ocorrências, vista aérea, guia 3D e navegação (pedido da equipe LASI, 07/12/2026)

Pedidos da equipe (07/12/2026, literais): "tem que haver mais detalhes porque os blocos têm prédios de 1 a 2 andares e
várias salas com cada sala tendo sua importância, onde estão os banheiros [...] chance de reportar problemas estruturais
pela universidade se você é estudante, e os adm conseguem ver as reclamações e sobre o que se trata com foto e tudo [...]
tipo um Waze [...] ter o 3D do mapa no sentido de visualizar bem [...] vendo camada [...] Fora uma imagem aérea legal da
universidade também"; "o QR code aparece uma imagem AR 3D pelo celular onde é possível ver um personagem [...] falando
sobre o bloco, lab ou o que for, como se fosse um 'holograma' [...] e navegação em tempo real AR para chegar"; e, para
os 7 MVPs, navegação que siga um aprendizado natural, demonstrações fáceis de entender, celular e menos texto.
"Antes" é o MVP de 07/12/2026 depois da passada de interface; "Agora" é o estado de 08/12/2026. As linhas XM são do
pacote Mapa 3D, as XH do pacote Holograma (notas em `fase4\3.7-holograma\NOTAS.md`, na pasta de trabalho da LASI) e as XN
da navegação (`fase4\3.7-mapa3d\NOTAS.md`, com as medidas antes e depois).

### Mapa 3D em camadas, salas e banheiros, ocorrências e vista aérea

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XM01 | Pedido da equipe LASI, 07/12/2026 | Mapa 3D em camadas, estilo próprio: cada prédio sobe andar por andar (1 ou 2), pelo levantamento em campo, pelo `building:levels` do OSM ou "estimado" | Atende em parte | Atende | `/vista`; `tests/test_mapa3d.py::test_sem_planta_cada_predio_tem_andares_estimados_ou_do_osm_e_nenhuma_sala`; `tests/test_mapa3d_e2e.py::test_mapa_3d_andares_salas_camadas_e_maquete` | Antes a maquete tinha altura e cor por categoria, sem andares. 118 prédios; sem dado, "andar estimado" |
| XM02 | Pedido da equipe LASI, 07/12/2026 | Pilha de andares: tirar o telhado e ver o térreo e o 1º andar separados (vista separada) | Não atende | Atende | `tests/test_mapa3d_e2e.py::test_mapa_3d_andares_salas_camadas_e_maquete` (o andar muda a cena; separar) | Animação respeita `prefers-reduced-motion` |
| XM03 | Pedido da equipe LASI, 07/12/2026 | Salas desenhadas em cada andar a partir das plantas publicadas, com nome e ícone (sala de aula, laboratório, banheiro, banheiro acessível, bebedouro, coordenação, escada, rampa, elevador); sem planta, "planta não levantada" | Não atende | Atende | `tests/test_mapa3d.py::test_planta_publicada_desenha_as_salas_por_andar_dentro_do_predio`, `test_sala_restrita_aparece_sem_nome_e_sem_cartao` | Só planta publicada pela coordenação; sala restrita sem nome e sem cartão |
| XM04 | Pedido da equipe LASI, 07/12/2026 | Painel de camadas: prédios, andares, salas, banheiros, acessibilidade, estacionamentos, pesquisa, pontos de serviço, verde e água, ocorrências, rotas, vista aérea e nomes | Atende em parte | Atende | `tests/test_mapa3d.py::test_pagina_da_vista_tem_as_camadas_e_libera_so_a_localizacao`; e2e (camadas ligam e desligam) | Antes: verde, água, vias, estacionamentos, pontos e nomes. Agora 13 camadas, guardadas no aparelho |
| XM05 | Pedido da equipe LASI, 07/12/2026 | Paleta pergaminho e moderna (alternância), câmera que voa até o prédio, rótulos de frente para a câmera, bússola e mini mapa | Atende em parte | Atende | `/vista`; e2e (pergaminho) | Antes havia bússola e câmeras prontas. Visual original, sem elementos de terceiros |
| XM06 | Pedido da equipe LASI, 07/12/2026 | Celular em tela cheia com folha embaixo; desempenho de 30 quadros por segundo num celular médio, com menos detalhe quando fica lento | Atende em parte | Atende | `/vista` a 390 px; "modo leve" abaixo de 24 quadros por segundo | Falta medir num celular médio real (com o projeto 3.2) |
| XM07 | Pedido da equipe LASI, 07/12/2026 | Cartão da sala: o que é, quem usa (curso, turma de agora e a próxima pelo NURCA), lugares, recursos, acessibilidade, andar, banheiro mais perto e Como chegar | Atende em parte | Atende | `tests/test_mapa3d.py::test_cartao_da_sala_com_banheiro_perto_e_como_chegar` | Antes só a página da sala |
| XM08 | Pedido da equipe LASI, 07/12/2026 | Importância da sala: etiquetas da equipe (aula, laboratório, pesquisa, atendimento, administrativo, apoio) e peso visual no mapa | Não atende | Atende | `tests/test_mapa3d.py::test_importancia_da_cor_e_o_peso_da_sala`, `test_importancia_da_sala_pela_equipe_e_leitura_nao_muda` | Cadastro em `/equipe/mapa3d/`, com auditoria |
| XM09 | Pedido da equipe LASI, 07/12/2026 | Banheiros por andar (masculino, feminino, acessível, família, fraldário) no mapa e "Banheiro mais perto" de uma sala ou da posição | Atende em parte | Atende | `tests/test_mapa3d.py::test_banheiros_do_cadastro_e_da_planta_e_o_mais_perto_prefere_o_mesmo_andar`, `test_lista_de_banheiros_e_o_painel_do_predio`, `test_equipe_cadastra_banheiro_com_validacao_e_auditoria` | Antes o banheiro existia só como ponto da planta. Nada inventado: o banco entregue não tem banheiro; vem do levantamento |
| XM10 | Pedido da equipe LASI, 07/12/2026 | Reportar problema em 3 toques (categoria, lugar, foto) com e-mail da UFAC confirmado por link de uso único; sem identificação nas de segurança | Não atende | Atende | `tests/test_ocorrencias.py::test_estrutura_pede_email_da_ufac_confirmado`, `test_link_vencido_nao_vale`; `tests/test_mapa3d_e2e.py::test_reporte_em_tres_toques_no_celular` | Antes só havia "Informar erro" de dados do mapa. Link vale 30 min |
| XM11 | Pedido da equipe LASI, 07/12/2026 | Categorias de estrutura (11) e de segurança (5) e "outro"; lugar pelo mapa, pela localização do celular ou pela sala do QR | Não atende | Atende | `tests/test_ocorrencias.py::test_validacao_do_lugar_do_texto_e_da_categoria` | Fora do campus (300 m de folga) é recusado |
| XM12 | Pedido da equipe LASI, 07/12/2026 | Até 3 fotos, comprimidas no navegador, sem metadados, conferidas pelo conteúdo e pelo tamanho, fora de `static/`, com aviso sobre rostos e placas | Não atende | Atende | `tests/test_ocorrencias.py::test_fotos_validadas_pelo_conteudo_e_sem_metadados` | 1,2 MB por foto; o pedido inteiro tem 3 MB |
| XM13 | Pedido da equipe LASI, 07/12/2026 | Segurança: faixa de emergência com 190, 193 e 192 (e o 180 no assédio) antes do formulário; canal da segurança do campus se houver um público | Não atende | Atende | `/ocorrencias/nova?categoria=furto_roubo`; `tests/test_ocorrencias.py::test_assedio_nunca_vai_ao_mapa_publico_e_mostra_o_180` | Fontes: Anatel e Ministério das Mulheres. Canal público da segurança do campus não encontrado (busca de 07/12/2026): a tela diz "a confirmar" e há `OCORRENCIAS_CANAL_SEGURANCA` |
| XM14 | Pedido da equipe LASI, 07/12/2026 | Camada pública com ícone e idade; "Também vi isso" (+1) e "Já foi resolvido"; validade por categoria | Não atende | Atende | `tests/test_ocorrencias.py::test_estrutura_aparece_como_ponto_sem_texto_e_vence_pela_categoria`, `test_votos_mais_um_e_tres_ja_resolvido_fecham` | 3 "já foi resolvido" fecham |
| XM15 | Pedido da equipe LASI, 07/12/2026 | Furto e roubo no mapa público só como área aproximada e com atraso; detalhe só para a equipe | Não atende | Atende | `tests/test_ocorrencias.py::test_seguranca_anonima_com_codigo_e_area_aproximada_depois_do_atraso`, `test_seguranca_nao_aceita_votos_do_publico`, `test_fila_pede_login_e_segura_os_detalhes_de_seguranca` | Área de 150 m, 2 h depois; assédio nunca vai ao mapa; texto, foto e ponto exato só para a coordenação (`admin`) |
| XM16 | Pedido da equipe LASI, 07/12/2026 | Fila da equipe: lista e mapa, filtros, galeria, situação com linha do tempo, setor (PREFCAM, segurança, NTI, limpeza), notas internas, mapa de calor, CSV, prazo por categoria e auditoria | Não atende | Atende | `tests/test_ocorrencias.py::test_fluxo_da_equipe_situacao_setor_nota_email_e_auditoria`, `test_csv_sem_email_e_com_seguranca_aproximada` | CSV sem e-mail, com a segurança em área aproximada |
| XM17 | Pedido da equipe LASI, 07/12/2026 | Notificações no app e e-mail pela caixa de saída a cada mudança de situação; Web Push opcional | Não atende | Atende | `tests/test_ocorrencias.py::test_fluxo_da_equipe_situacao_setor_nota_email_e_auditoria` | Web Push não foi feito: pede chaves VAPID e criptografia fora da biblioteca padrão (PRODUCAO.md, seção 13) |
| XM18 | Pedido da equipe LASI, 07/12/2026 | LGPD: retenção por categoria, anonimização de quem reportou depois de fechar, nada pessoal no público | Não atende | Atende | `tests/test_ocorrencias.py::test_limpeza_anonimiza_apaga_fotos_e_textos_vencidos`, `test_fotos_das_ocorrencias_e_outros_envios_ficam_fora_do_git_e_da_imagem`, `test_service_worker_nao_guarda_fotos_nem_envios_nem_telas_de_quem_reporta`; `tests/test_mapa3d_e2e.py` (cache do PWA depois do reporte) | 30 dias para desligar quem reportou; fotos e texto de segurança em 180 dias (PRODUCAO.md, seção 13). 08/12/2026: `data/ocorrencias/` fora do Git e da imagem Docker, e nada abaixo de `/ocorrencias/` no cache do PWA |
| XM19 | Pedido da equipe LASI, 07/12/2026 | Imagem aérea aberta do campus, com a licença registrada; camada "Vista aérea" recortada pelo campus, com o crédito na tela | Não atende | Atende | `tests/test_mapa3d.py::test_vista_aerea_com_licenca_e_arquivo_local`; `tests/test_mapa3d_e2e.py` (crédito do INPE no canto só com a camada ligada) | CBERS-4A, câmera WPM, 2 m por pixel, cena de 06/07/2025, do INPE pelo Brazil Data Cube (CC BY 4.0). Antes: OpenAerialMap sem imagem do campus e só a opção do drone |
| XM20 | Pedido da equipe LASI, 07/12/2026 | Maquete ilustrada do campus inteiro em PNG, exportada pelo próprio app (imagem de abertura do site) | Não atende | Atende | e2e (PNG da maquete); `site/midia/00-maquete-ilustrada.webp` | Estilos pergaminho e moderno, com o crédito do OSM (e do INPE com a vista aérea) |
| XM21 | Pedido da equipe LASI, 07/12/2026 | CSP e permissões por rota: localização só no mapa 3D, no reporte e no formulário do banheiro; fotos servidas com `sandbox` | Atende | Atende | `tests/test_ocorrencias.py::test_cabecalhos_do_formulario_e_paginas_publicas`, `tests/test_mapa3d.py::test_formulario_do_banheiro_libera_a_localizacao` | Conferido também por HTTPS (linha XN08) |
| XM22 | Pedido da equipe LASI, 07/12/2026 | Persona "Estudante" na demonstração e dados de teste de ocorrências, banheiros e importância das salas | Não atende | Atende | `tests/test_ocorrencias.py::test_persona_estudante_da_demonstracao`, `tests/test_mapa3d.py::test_demonstracao_cria_banheiros_e_importancia_sem_duplicar` | Tudo com "Demonstração LASI", só no banco da demonstração |
| XM23 | Pedido da equipe LASI, 07/12/2026 | Testes de camadas, andares, banheiros, ocorrências (validação, fotos, limite, sem identificação, privacidade, fila, e-mail, retenção) e CSP; no navegador, o 3D e o reporte no celular | Não atende | Atende | `tests/test_mapa3d.py`, `tests/test_ocorrencias.py` e `tests/test_mapa3d_e2e.py` (no Edge) | Limite de 6 reportes por hora por aparelho em `test_limite_de_reportes_por_hora` |

### Guia 3D pelo QR code (holograma) e navegação com câmera

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XH01 | Pedido da equipe LASI, 07/12/2026 | QR code da porta ou do prédio abre o guia 3D do lugar ("Ver o guia") | Atende em parte | Atende | `/q/<código>`; `test_qr_da_porta_oferece_ver_o_guia` | Antes o QR abria a sala ou o prédio com a história em áudio. Convite em destaque para quem leu o QR |
| XH02 | Pedido da equipe LASI, 07/12/2026 | Personagem 3D original (sem personagem de terceiros nem semelhança com pessoa real), com respirar, piscar, acenar, falar e visual de holograma | Não atende | Atende | `static/js/holograma_guia3d.js`; `test_guia_3d_sem_camera_desenha_fala_e_mostra_os_fatos` | Montado no código (three.js 0.185.0, MIT) |
| XH03 | Pedido da equipe LASI, 07/12/2026 | O guia fala pela história publicada: gravação com autorização (boca pelo nível do áudio) ou voz sintética rotulada (boca pelas palavras), com legendas sincronizadas | Atende em parte | Atende | `test_guia_automatico_conta_a_historia_publicada_com_voz_sintetica`, `test_gravacao_da_pessoa_com_legendas_da_transcricao_e_fatos_da_equipe`, `test_ar_simplificado_com_camera_falsa_sensores_e_gravacao` | Antes a história tinha tocador e transcrição. Sem voz no aparelho, legendas no ritmo de leitura e aviso na tela |
| XH04 | Pedido da equipe LASI, 07/12/2026 | Cartões de fatos reais (salas do andar, banheiros perto, horário quando houver) | Não atende | Atende | `test_lugar_sem_historia_mostra_o_estado_vazio_e_os_fatos`, `test_gravacao_da_pessoa_com_legendas_da_transcricao_e_fatos_da_equipe` | Cada fato com a fonte; sem dado, sem cartão |
| XH05 | Pedido da equipe LASI, 07/12/2026 | AR com WebXR `immersive-ar` e hit-test onde existe (Android com ARCore) | Não atende | Atende | `holograma.js` (`iniciarXR`); o Edge de teste não tem WebXR | Falta conferir num Android com ARCore (linha XH18) |
| XH06 | Pedido da equipe LASI, 07/12/2026 | AR simplificado no iPhone e nos outros: câmera no fundo, guia preso pelos sensores, pinça e arrastar | Não atende | Atende | `test_ar_simplificado_com_camera_falsa_sensores_e_gravacao`; por HTTPS, `fase4\3.7-mapa3d\ferramentas\https_celular.py` | Permissão dos sensores no toque (iPhone); falta celular real |
| XH07 | Pedido da equipe LASI, 07/12/2026 | Modo 3D sem câmera e modo texto (acessibilidade), texto sem JavaScript | Não atende | Atende | `test_guia_3d_sem_camera_desenha_fala_e_mostra_os_fatos`, `test_modo_texto_funciona_sem_javascript` | Teclado: setas giram, + e - mudam o tamanho; Esc fecha |
| XH08 | Pedido da equipe LASI, 07/12/2026 | Pessoa real como holograma: vídeo com fundo verde tirado no celular, só com autorização assinada (voz e imagem); revogação tira do ar e apaga | Não atende | Atende | `test_video_so_vai_ao_publico_com_autorizacao_assinada_e_sai_na_revogacao`, `test_video_de_pessoa_aparece_sem_o_fundo_verde` | Nada de rosto sintético |
| XH09 | Pedido da equipe LASI, 07/12/2026 | Envio do vídeo conferido pelo conteúdo e pelo tamanho, guardado fora de `static/` | Não atende | Atende | `test_conferencia_do_video_pelo_conteudo`, `test_envio_em_partes_guarda_fora_de_static_e_recusa_o_que_nao_e_video` | MP4 (H.264) ou WebM, até 30 MB e 3 min, em partes de 1 MB |
| XH10 | Pedido da equipe LASI, 07/12/2026 | Conteúdo só de histórias publicadas e dados reais; estado vazio "Este lugar ainda não tem história" com o caminho para gravar | Não atende | Atende | `test_lugar_sem_historia_mostra_o_estado_vazio_e_os_fatos` | |
| XH11 | Pedido da equipe LASI, 07/12/2026 | Equipe: escolher história e fatos, enviar vídeo e termo, prévia, publicar (coordenação), retirar com motivo, auditoria | Não atende | Atende | `test_papeis_ver_salvar_e_publicar`, `test_retirar_do_ar_pede_motivo_e_tira_o_convite`, `test_fatos_da_equipe_sao_conferidos` | Publica quem tem `publicar` (admin) |
| XH12 | Pedido da equipe LASI, 07/12/2026 | Navegação AR: seta 3D, trilha no chão, distância e instrução, vibração nas curvas, chegada com o guia | Atende em parte | Atende | `test_camada_3d_do_guia_com_camera_curva_e_chegada`, `test_marcas_da_trilha_e_aviso_antes_da_curva` | Antes: seta 2D, distância e instrução (pacote B) |
| XH13 | Pedido da equipe LASI, 07/12/2026 | Bússola suavizada (Kalman simples no rumo) e precisão do GPS na tela | Atende em parte | Atende | `test_filtro_do_rumo_suaviza_segue_viradas_e_trata_a_volta`, `test_contas_do_celular_iguais_as_do_python`, `test_guia_com_camera_falsa_gps_fixo_e_bussola_sintetica` | Antes: média exponencial (0,25) e precisão na tela |
| XH14 | Pedido da equipe LASI, 07/12/2026 | "O guia anda com você" apontando o caminho; instruções por voz sob demanda | Não atende | Atende | `test_camada_3d_do_guia_com_camera_curva_e_chegada` | Voz desligada por padrão |
| XH15 | Pedido da equipe LASI, 07/12/2026 | Navegação em WebXR quando houver, AR simplificado, só bússola e texto sempre | Atende em parte | Atende | `ar_nav.js` (`abrirXR`); testes do pacote B | Antes: AR simplificado, só bússola e texto (pacote B). Re-âncora em cada QR, com pulso no chão; WebXR falta celular real |
| XH16 | Pedido da equipe LASI, 07/12/2026 | Câmera só no guia 3D e no /ar; microfone só no gravador; sem `unsafe-eval` nem `blob:` em workers | Atende | Atende | `test_camera_so_no_guia_3d_e_no_ar_microfone_so_no_gravador`; por HTTPS, `https_celular.py` (0 falhas, 08/12/2026) | three.js sem eval nem workers (conferido) |
| XH17 | Pedido da equipe LASI, 07/12/2026 | Celular primeiro: tela cheia com áreas seguras, botões de 48 px, legenda com fundo escuro, nada rola de lado a 320 px | Não atende | Atende | `test_modo_texto_funciona_sem_javascript` (320 px) e `verificar_telas.py` (5 larguras, axe 0) | Falta leitor de tela real (projeto 3.2) |
| XH18 | Pedido da equipe LASI, 07/12/2026 | Teste em celulares reais (Android com ARCore e iPhone) antes de divulgar | Não atende | Tarefa de pessoas | | Com o projeto 3.2, pelo endereço com HTTPS |

### Navegação que ensina, celular e menos texto

Medidas com o `verificar_telas.py` da LASI (5 larguras, palavras a 390 x 844 px, axe-core 4.14.1), nas mesmas 18 telas
públicas e 6 da equipe, antes (07/12/2026, 22h47) e depois (08/12/2026), no modo demonstração.

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XN01 | Pedido da equipe LASI, 07/12/2026 | Ordem de aprendizado no app e no site: o que é, ver funcionando, experimentar, por dentro, é real, custos | Atende em parte | Atende | `site/` (trilha de 6 passos); `/` ("Quem é você?"); `tests/test_tours.py` | Nada importante a mais de 2 cliques do início (`tests/test_navegacao.py::test_toda_pagina_do_menu_antigo_fica_a_dois_cliques_do_inicio`, no computador e no celular) |
| XN02 | Pedido da equipe LASI, 07/12/2026 | Início como escolha: "Quem é você?" com a tarefa principal de cada público | Não atende | Atende | `tests/test_tours.py::test_pagina_inicial_e_uma_escolha_quem_e_voce` | Estudante, servidor, visitante e equipe |
| XN03 | Pedido da equipe LASI, 07/12/2026 | Demonstração que se explica: escolha de persona com "Começar o tour", um tour por persona, checklist "O que dá para ver" e ajuda "?" com 3 linhas nas telas da equipe | Atende em parte | Atende | `tests/test_tours.py` (12 testes); o testador de tours da LASI nos 7 tours, a 1366 e 390 px | Antes só a troca de usuário. A ajuda não fala de "Trocar usuário" fora da demonstração |
| XN04 | Pedido da equipe LASI, 07/12/2026 | Menos texto: até cerca de 80 palavras acima da dobra a 390 px nas telas principais e 35% menos palavras | Atende em parte | Atende em parte | `verificar_telas.py`, antes e depois: 18 telas públicas com 5.733 e 5.835 palavras; acima da dobra, 980 e 957 | O corte de 35% foi feito na passada de interface (XU02). Nesta rodada entraram o mapa 3D, as ocorrências e o guia 3D sem aumentar o texto das telas (+1,8%). Passam de 80 na dobra: `/vista/lista` (85) e `/sobre` (94), antes e depois |
| XN05 | Pedido da equipe LASI, 07/12/2026 | Cabeçalho igual nos 7: marca, até 5 itens, busca, "Trocar usuário" na demonstração, conta; página atual marcada | Atende em parte | Atende | `tests/test_navegacao.py::test_cabecalho_tem_cinco_secoes_a_conta_e_a_busca`, `test_secao_e_aba_marcadas_em_cada_pagina` (22 páginas, também no celular) | Antes: 6 seções, sem busca |
| XN06 | Pedido da equipe LASI, 07/12/2026 | Sem rolagem lateral em 320, 375, 768, 1024 e 1366 px; nada escondido no menu | Atende em parte | Atende | `verificar_telas.py`: páginas com rolagem, 1 e 0 (públicas), 6 e 0 (equipe); `tests/test_navegacao.py::test_cabecalho_cabe_inteiro_do_tablet_ao_computador_e_no_celular_vira_barra_de_abas` | De 901 a 1366 px o menu rolava por dentro e "Equipe" ficava fora da tela; agora 1280 px ou mais com ícones e campo de busca, 1024 a 1279 px só os rótulos e a lupa, 641 a 1023 px o botão "Menu" |
| XN07 | Pedido da equipe LASI, 07/12/2026 | Celular: barra de abas com 4 destinos e "Mais", folha acima da barra, alvos de 24 px (44 px nas ações), campos de 16 px | Atende em parte | Atende | `tests/test_navegacao.py::test_celular_tem_barra_de_abas_e_a_folha_mais` e o teste no Edge a 390 px | A folha "Mais" marca a página atual; na equipe, os grupos ficam numa linha que rola de lado (palavras da equipe acima da dobra a 390 px: 272 e 226) |
| XN08 | Pedido da equipe LASI, 07/12/2026 | Câmera, bússola e GPS no celular por HTTPS: cada página libera só o que usa e começa | Atende | Atende | `fase4\3.7-mapa3d\ferramentas\https_celular.py` com o `proxy_tls.py` da LASI e o Edge com câmera falsa: 0 falhas | `/ar`: câmera, localização e sensores; guia 3D: câmera e sensores; `/vista`, `/rota` e o reporte: localização |
| XN09 | Pedido da equipe LASI, 07/12/2026 | axe sério e crítico: 0 | Não atende | Atende | `verificar_telas.py`: 3 sérios e 4 críticos antes; 0 e 0 depois, nas 24 telas e nas 14 telas novas | Corrigido: rótulos e marcas do mapa que ficavam uns sobre os outros ou sob os controles, e a planta com links dentro de `role="img"` |
| XN10 | Pedido da equipe LASI, 07/12/2026 | Alvos de toque de 24 px ou com o espaço livre de 24 px (WCAG 2.5.8) | Atende em parte | Atende | `verificar_telas.py`: alvos < 24 px, 206 e 132 (públicas) e 23 e 0 (equipe), todos com o espaço livre | Os que sobram são links de lista e de tabela com 20 a 22 px de altura, separados |
| XN11 | Pedido da equipe LASI, 07/12/2026 | Site v3 com a trilha padrão, glossário, bloco de demonstração, telas e vídeos dos dois pacotes | Atende em parte | Atende | `python site/_fonte/gerar_site.py` (0 erros); `testar_js.py` da LASI | Abertura com a maquete ilustrada exportada pelo app |

### Salas, andares e o caminho até a sala (rodada 5, agente Salas)

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XS01 | Pedido da equipe LASI, 08/12/2026 | Andares e salas divididas em todo prédio com nome ou código; pode sugerir onde não se sabe (só demonstração) | Não atende | Atende | `tests/test_salas_demo.py::test_toda_planta_sugerida_fica_dentro_do_contorno_e_tudo_se_alcanca` | 64 prédios, 1.964 salas, pelo fluxo normal no `demo-preparar`; fonte "Sugestão LASI para demonstração · aguarda o levantamento da equipe"; selo "Planta sugerida" |
| XS02 | Pedido da equipe LASI, 08/12/2026 | Salas reais no andar delas; blocos do NURCA sem prédio com localização sugerida, sempre a conferir | Atende em parte | Atende | `test_salas_reais_no_andar_delas_e_blocos_do_nurca_com_localizacao_sugerida` | 98 de 99 salas reais; 13 blocos sugeridos só no banco da demonstração (config `nurca_sugestoes`) |
| XS03 | Pedido da equipe LASI, 08/12/2026 | "Para onde você vai?": sala por número, bloco, curso, coordenação, laboratório, banheiro e banheiro acessível | Não atende | Atende | `test_para_onde_voce_vai_acha_sala_bloco_curso_e_banheiro` | `/ir`; 10 primeiros e "Mostrar todas (N)" |
| XS04 | Pedido da equipe LASI, 08/12/2026 | Ir até uma sala de forma rápida e bem guiada: passo a passo com o trecho do mapa ou da planta, andar que troca sozinho, chegada e sem escadas | Atende em parte | Atende | `test_rota_de_outro_predio_ate_a_sala_tem_fora_entrada_escada_e_chegada`; `test_sem_escadas_usa_o_elevador`; `test_salas_e2e.py::test_passo_a_passo_no_celular_troca_o_desenho_e_o_andar_sozinho` | `/ir/<destino>`; o caminho é o mesmo do guia com câmera (`interior_grafo.arvore`) |
| XS05 | Pedido da equipe LASI, 08/12/2026 | Planta bonita e fácil de ver: cor por uso com legenda, nome simples com 13 px ou mais, em pé no celular, ícones de 24 px, norte e escala, tela cheia | Não atende | Atende | `test_salas_e2e.py::test_planta_em_pe_ocupa_a_largura_do_celular_com_nomes_de_13_px_ou_mais`; `test_planta_no_computador_tem_a_largura_toda` | Antes: faixa de cerca de 120 px com "A07-02" no celular |
| XS06 | Pedido da equipe LASI, 08/12/2026 | Sala, prédio e cartão da sala no 3D levam ao passo a passo ("Ir até aqui"); o 3D abre o andar do destino | Não atende | Atende | `tests/test_mapa3d.py::test_cartao_da_sala_com_banheiro_perto_e_como_chegar` | Sala sugerida sem cadastro também abre "Ir até aqui" no 3D |
| XS07 | Pedido da equipe LASI, 08/12/2026 | Ponte para o levantamento: "Começar pela sugestão" cria rascunho para a equipe conferir, nunca publica sozinho | Não atende | Atende | `test_comecar_pela_sugestao_cria_rascunho_e_nunca_publica` | Permissão editar, CSRF e auditoria; vale para prédio sem nome |
| XS08 | Pedido da equipe LASI, 08/12/2026 | Tarefa principal só com o teclado; sem rolagem lateral a 320 px; axe sério e crítico 0 nas telas novas | Não atende | Atende | `test_ir_para_uma_sala_so_com_o_teclado`; `test_sem_rolagem_lateral_a_320_px`; `verificar_telas.py` | Medidas nas NOTAS do agente Salas |

### Achar tudo, telas mais simples e tours por ponto de vista (rodada 5, agente Descoberta)

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XD01 | Pedido da equipe LASI, 08/12/2026 | Inicial como central: a busca "Para onde você vai?" e 6 blocos (Ir para uma sala, Mapa 3D com andares, Câmera, Banheiros, Reportar problema, Guia 3D); filtros do mapa num botão "Camadas" | Atende em parte | Atende | `tests/test_descoberta_navegacao.py::test_inicial_e_uma_central_com_busca_seis_blocos_e_camadas` | Antes: "Quem é você?" e o mapa com o painel de filtros; nada levava à câmera, ao guia 3D nem à vista aérea |
| XD02 | Pedido da equipe LASI, 08/12/2026 | Cabeçalho com até 5 itens e Equipe, barra de abas no celular, "Mais" com o resto; tudo das rodadas 3 a 5 a até 2 toques da inicial, com rótulo visível | Atende em parte | Atende | `tests/test_navegacao.py` (cabeçalho, abas, item marcado, dois cliques) | Mapa, Ir para uma sala, Mapa 3D, Câmera, Reportar; "Salas agora", "Pesquisa" e "No campus" entraram no "Mais" |
| XD03 | Pedido da equipe LASI, 08/12/2026 | Câmera num lugar só: ler o QR da porta, ir com a câmera (AR) e guia 3D; no computador, "Funciona no celular", o QR da página e uma prévia de cada opção | Não atende | Atende | `test_camera_tem_as_tres_opcoes_e_o_qr_desta_pagina`; `test_leitor_de_qr_libera_a_camera_so_para_ele_e_aceita_o_codigo` | A câmera é liberada (Permissions-Policy) só no leitor; o código impresso funciona sem JavaScript |
| XD04 | Pedido da equipe LASI, 08/12/2026 | Guia 3D visível: selo "Guia 3D" nos lugares que têm guia (listas, sala, prédio, 3D) e uma lista pública | Não atende | Atende | `test_lista_dos_guias_3d_e_o_selo_nos_lugares`; `test_sem_guia_publicado_a_lista_diz_o_proximo_passo` | A mesma regra do convite "Ver o guia" (`holograma.oferta`) |
| XD05 | Pedido da equipe LASI, 08/12/2026 | Barra do mapa 3D "Mapa | Satélite | Pergaminho" à vista; o painel mostra as 5 camadas mais úteis e "Mais camadas" | Atende em parte | Atende | `tests/test_mapa3d_e2e.py`; `/vista?fundo=satelite` | Antes, a imagem aérea e o pergaminho ficavam entre 13 camadas |
| XD06 | Pedido da equipe LASI, 08/12/2026 | Menos palavras (30% nas telas públicas, 25% na equipe), títulos de até 5 palavras, listas de 10 com "Mostrar todos (N)" sem JavaScript | Atende em parte | Atende | `verificar_telas.py`: públicas 7.570 > 4.503 (-41%), equipe 11.499 > 7.866 (-32%); `test_listas_longas_mostram_10_e_o_link_mostrar_todas`, `test_outras_listas_publicas_mostram_10_e_todas_sem_javascript`, `test_tabelas_da_equipe_mostram_10_linhas_e_o_filtro_procura_em_todas` | Até 50 palavras na primeira tela do celular nas telas de tarefa; as de conteúdo (guia 3D, sala, reporte) ficam entre 56 e 93 (NOTAS da Descoberta) |
| XD07 | Pedido da equipe LASI, 08/12/2026 | Caixa normal em botões, abas, selos e títulos (maiúsculas só na marca e no `h1`), espaçamento de letras até .02em | Não atende | Atende | um script interno da equipe nos 9 CSS | British Dyslexia Association, Dyslexia Style Guide 2023 |
| XD08 | Pedido da equipe LASI, 08/12/2026 | Faixa da demonstração de uma linha; no celular até 48 px, com "Opções" | Não atende | Atende | `test_faixa_da_demonstracao_tem_uma_linha_e_as_frases_no_menu` | De cerca de 115 px para 45 px no celular |
| XD09 | Pedido da equipe LASI, 08/12/2026 | Todo tipo de usuário: só teclado, zoom de 200% e 400%, cores forçadas, movimento reduzido, leitor de tela, toque, celular fraco e papéis | Atende em parte | Atende | `tests/test_descoberta_teclado.py`; `verificar_telas.py` (683 e 320 px, `--cores-forcadas`); `test_tela_negada_diz_por_que_e_oferece_trocar_usuario_na_demonstracao` | Leitor de tela e celulares reais: tarefa de pessoas, com o projeto 3.2 |
| XD10 | Pedido da equipe LASI, 08/12/2026 | Página oficial tão clara quanto a demonstração: sem a faixa, estados vazios com um próximo passo | Atende em parte | Atende | `test_fora_da_demonstracao_a_inicial_e_a_mesma_sem_faixa`; `verificar_telas.py` em produção (axe 0, nada acima de 80 palavras na primeira tela) |  |
| XD11 | Pedido da equipe LASI, 08/12/2026 | Tours que mostram tudo, de cada ponto de vista: `MOSTRAR` (25 itens), "Primeira visita" sem login, um tour por persona começando por "Você é ...", "Veja pelo olhar de outra pessoa" | Atende em parte | Atende | `tests/test_tours.py`; o testador de tours da LASI 1.1 nos 8 tours, a 1366 e 390 px | Matriz de cobertura nas NOTAS da Descoberta |
| XD12 | Pedido da equipe LASI, 08/12/2026 | Site v3.1 com telas e vídeos novos (Câmera, 3D com andares) e os nomes novos dos tours | Atende em parte | Atende | `python site/_fonte/gerar_site.py` (0 erros); o testador de JavaScript da LASI |  |

### A maquete do prédio e a rota entre andares (rodada 6, agente Maquete)

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XQ01 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Prédio "estilo maquete": salas bem divididas (piso na cor do uso, paredes, portas como vão), nome com ícone, zoom fundo, andares afastados, "Tirar o teto", legenda que filtra | Não atende | Atende | `tests/test_maquete_pagina.py`; um script interno da equipe (Edge: legenda, teclado, Esc, teto, 390 px) | `/maquete/<prédio>`; antes só a planta 2D em faixa |
| XQ02 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Dados da maquete das plantas publicadas; sala restrita fora; parede comum desenhada uma vez | Não atende | Atende | `tests/test_maquete_api.py` | `/api/maquete/<prédio>.json`; na demonstração, as plantas sugeridas |
| XQ03 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Funciona sem JavaScript e sem WebGL; CSP estrita; só bibliotecas vendorizadas | Não atende | Atende | `tests/test_maquete_pagina.py` (lista em texto, cartão por `?sala=`, sem `style=`) | three.js 0.185 sem addons; o JS muda estilo só pelo CSSOM (`el.style`) |
| XQ04 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Prévia 3D do andar no editor das plantas | Não atende | Atende | um script interno da equipe; `tests/test_editor_classificar_e2e.py::test_previa_3d_so_carrega_ao_abrir_acompanha_o_rascunho_e_cai_no_2d_sem_webgl` | `montarAndar` no `maquete.js`; o editor liga a prévia pelo `planta-previa.js` (XE05) |
| XQ05 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Escolher uma sala no 1º andar e ver o trajeto desde o térreo: tubo com setas, subida pela escada ou pelo elevador, sala em destaque, passo a passo com Anterior e Próximo, "Sem escadas" | Não atende | Atende | `tests/test_maquete_rota.py` (cruza andares pelo grupo da escada; sem escadas vai pelo elevador); `tests/test_maquete_e2e.py` (Edge: pixels, passos, setas, 390 px, sem erro no console) | `/maquete/<prédio>?para=<andar>:<id>&de=<entrada>`; "Ir até aqui" do cartão; marcador parado com movimento reduzido |
| XQ06 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Chegar à maquete pelas páginas do prédio, da sala, da planta, do mapa 3D e do `/ir/<destino>` | Não atende | Atende | `tests/test_maquete_rota.py::test_entradas_da_maquete_no_predio_na_sala_na_planta_e_no_mapa_3d`, `test_ir_tem_ver_na_maquete_com_a_entrada_e_sem_escadas`, `test_ir_traz_a_maquete_embutida_nos_passos_de_dentro`; `tests/test_maquete_e2e.py` (Edge) | No `/ir/<destino>` a maquete aparece nos passos de dentro em aparelho capaz; a planta 2D fica a um toque |

### Editar as medidas e classificar as salas (rodada 6, agente Editor)

| ID | Fonte | O que o pedido pede | Antes | Agora | Como verificar | Observação |
|---|---|---|---|---|---|---|
| XE01 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Uma tabela de usos das salas para o editor, as plantas e a maquete (cor, ícone e palavra; 13 usos, os 6 antigos continuam) | Não atende | Atende | `tests/test_editor_usos.py`; `/api/plantas/usos.json` | `interior.USOS`; legenda das plantas 2D pela tabela |
| XE02 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Editar as dimensões: largura, comprimento e posição em metros (passo de 5 cm, área ao vivo), alças nos cantos e bordas, setas, girar, duplicar, dividir, juntar, encaixe na parede, no corredor e na grade | Não atende | Atende | `tests/test_editor_medidas.py`; `tests/test_editor_medidas_e2e.py` (Edge) | Falta dividir por uma linha desenhada e juntar salas que não formam retângulo |
| XE03 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Conferir as medidas: sala dentro do contorno, sem sobreposição, porta na parede do corredor; a mensagem diz a sala e o porquê | Não atende | Atende | `tests/test_editor_medidas.py`; `tests/test_editor_revisao.py` | Decisão da coordenação: fora do contorno e sobreposição impedem "Aprovar e publicar"; a porta é aviso; enviar para revisão segue livre |
| XE04 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Classificar: uso com cor e ícone, nome e número, capacidade, acessível (sim, não, não sei), ligação com a sala do NURCA ou da coordenação; várias salas de uma vez; contagem por uso na lista de plantas | Não atende | Atende | `tests/test_editor_classificar.py`; `tests/test_editor_classificar_e2e.py` (Edge) | Desfazer volta a classificação; tudo fica no rascunho até a coordenação publicar |
| XE05 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Prévia 3D do andar no editor, ao vivo; página leve | Não atende | Atende | `tests/test_editor_classificar_e2e.py::test_previa_3d_so_carrega_ao_abrir_acompanha_o_rascunho_e_cai_no_2d_sem_webgl` | O three.js só carrega ao abrir a prévia (`planta-previa.js` com o `montarAndar` da maquete); sem WebGL, prévia 2D |
| XE06 | Pedido da equipe LASI, 08/12/2026 (rodada 6); BRIEF_R6_ABSTRATO | Telas da equipe das plantas fáceis de ler: grupos com ícone e cor, nada de texto longo, 10 linhas e "Mostrar todas (N)" | Não atende | Atende | `tests/test_editor_telas.py`; `verificar_telas.py` nas 5 larguras (0 blocos com mais de 30 palavras) | Lista de plantas de 2092 para 358 palavras a 390 px |
| XE07 | Pedido da equipe LASI, 08/12/2026 (rodada 6) | Editor pelo teclado e no celular (390 px), axe sem violação séria ou crítica | Atende em parte | Atende | `tests/test_editor_teclado_e2e.py` (Edge) | No celular o item escolhido vira uma folha presa embaixo, com "Fechar" |

## Resumo

Documentos do projeto e base de produção (182 linhas; "Antes" é a fase 1, de 28/11/2026):

| Situação | Antes | Agora |
|---|---|---|
| Atende | 45 | 137 |
| Atende (por importação) | 0 | 13 |
| Atende em parte | 50 | 11 |
| Não atende | 70 | 2 |
| Tarefa de pessoas | 13 | 13 |
| Depende de terceiro | 4 | 6 |
| **Total** | **182** | **182** |

Expansão pedida pela equipe LASI (64 linhas: XA01 a XA20, XB01 a XB21, XC01 a XC21, XI01 e XI02; "Antes" é o MVP de
05/12/2026):

| Situação | Antes | Agora |
|---|---|---|
| Atende | 3 | 63 |
| Atende (por importação) | 0 | 1 |
| Atende em parte | 21 | 0 |
| Não atende | 40 | 0 |
| Tarefa de pessoas | 0 | 0 |
| Depende de terceiro | 0 | 0 |
| **Total** | **64** | **64** |

Passada de interface e modo demonstração (15 linhas: XU01 a XU15; "Antes" é o MVP de 06/12/2026 depois da integração):

| Situação | Antes | Agora |
|---|---|---|
| Atende | 0 | 14 |
| Atende (por importação) | 0 | 0 |
| Atende em parte | 8 | 1 |
| Não atende | 7 | 0 |
| Tarefa de pessoas | 0 | 0 |
| Depende de terceiro | 0 | 0 |
| **Total** | **15** | **15** |

Rodada 4: mapa 3D, ocorrências, vista aérea, guia 3D e navegação (52 linhas: XM01 a XM23, XH01 a XH18 e XN01 a XN11;
"Antes" é o MVP de 07/12/2026 depois da passada de interface):

| Situação | Antes | Agora |
|---|---|---|
| Atende | 3 | 50 |
| Atende (por importação) | 0 | 0 |
| Atende em parte | 19 | 1 |
| Não atende | 30 | 0 |
| Tarefa de pessoas | 0 | 1 |
| Depende de terceiro | 0 | 0 |
| **Total** | **52** | **52** |

Todas as linhas agora (313): Atende 264, Atende (por importação) 14, Atende em parte 13, Não atende 2, Tarefa de
pessoas 14, Depende de terceiro 6. As linhas da expansão que dependem de trabalho de campo (plantas, vagas, local dos
laboratórios, histórias gravadas, conferência do Braille, banheiros por andar) estão em "Atende" porque o app está
pronto; a observação de cada uma diz o que falta fazer no campus. A XU07 fica "Atende em parte" até as caixas de marcar
de 18 px da edição da sala passarem de 24 px; a XN04, até as telas principais terem 35% menos palavras que hoje. O guia 3D
e o AR (XH05, XH06, XH15) estão prontos, mas só foram conferidos no Edge com câmera falsa: falta o teste em celulares
reais (XH18).

## O que mudou nesta revisão

- **Ocupação planejada (doc 10, seção 6; O4)**: a distribuição do NURCA por turno vira a tabela `ocupacao_planejada`
  a cada semestre (o anterior fica para comparar); importação da grade de horários em CSV, com modelo; taxa de reserva
  por sala, mapa de calor por bloco e turno, salas com baixa e alta reserva, comparação entre semestres; página pública
  "Salas agora" e o "agora" na página de cada sala.
- **Piloto em tempo real (doc 10, seção 7; O5, K10)**: contadores com token (API HTTPS) ou importação do CSV do NTI;
  nada é aceito antes de registrar o RIPD e a autorização de instalação; identificadores recusados; público vê só a
  faixa; "aguardando sensor" até chegar dado; série por hora, retenção de 90 dias, K10, alerta de contador parado,
  suspensão imediata e plano de resposta a incidente; planejado x real no painel.
- **Levantamento em campo no celular (K2, K3, K4)**: confirma o prédio de cada bloco do NURCA, confere a acessibilidade
  do prédio e cada sala, com o ponto da porta pelo GPS (a rota passa a terminar na porta).
- **Indicadores**: K1 pela lista oficial da PREFCAM (importação), K4 com prédios, K5 com contagem sem cookies, K8, K9,
  K11 e K12 por registros da equipe, K10 do piloto, histórico mensal e CSV.
- **Dicionário de dados, aprovações e exclusões**: dicionário público ("a validar" até a PREFCAM aprovar); registro
  das aprovações e autorizações; lista de exclusões com prédios e pontos, validação da segurança e aviso quando muda.
- **PWA**: manifest, ícones, service worker e página "Sem conexão".
- **Base de produção**: contas individuais e papéis do doc 04, auditoria, caixa de saída de e-mails (confirmação e
  resposta dos avisos, lembretes de prazo, alertas, links de senha), rotinas (`tarefas.py`), backups, migrações (com o
  banco da fase 1), `/saude`, cabeçalhos completos, limites com página 429, logs com rotação, `servir.py` com pré-voo,
  `gerenciar.py`, arquivos de implantação e PRODUCAO.md com medições.

## O que mudou na expansão (05 e 06/12/2026)

- **Vista do campus (pacote A)**: `/vista` em MapLibre só com dados do campus (fora do contorno fica coberto), "Vista
  aérea" e "Maquete 3D" com altura e cor por categoria, painel do prédio, `/vista/lista` em texto; estacionamentos,
  pesquisa e "No campus" com o cadastro de pontos da equipe; coletores `osm_extra` e `proppi`; salas primeiro na página
  do bloco.
- **Por dentro e guia com câmera (pacote B)**: editor de plantas por prédio e andar com versões e aprovação, vista
  pública por dentro com rota até a sala (sem escadas, com troca de andar), QR code como âncora e `/ar` com câmera,
  GPS e bússola, modo sem câmera e passos em texto; nada sai do celular.
- **Acervo (pacote C)**: histórias com gravação autorizada ou voz sintética do navegador, termo de autorização e
  revogação que apaga os arquivos, placa 3D em STL com QR em relevo e Braille, patrimônio interno por sala com
  importação do CSV, conferência no celular e relatório.
- **Integração**: cabeçalho com seis seções e abas, Dados e Sobre no rodapé; arquivos enviados no backup e na
  restauração; `.gitignore` e `.dockerignore` sem arquivos enviados; banco entregue migrado até a 0007.

## O que mudou na passada de interface (06 e 07/12/2026)

- **Telas**: a sala com as três ações no topo; o bloco com as salas por andar logo depois das ações; a busca com as
  salas primeiro e o atalho "/"; números em cartões, selos com texto, legendas em chips e históricos em linha do tempo;
  texto longo em seções que abrem. Palavras visíveis nas 22 telas principais: de 15.939 para 10.273.
- **Componentes**: menu do celular, folha do prédio por baixo do mapa (mapa principal e vista 3D), trilha e abas
  agrupadas na equipe, tabelas com cabeçalho fixo, ordenação e filtro, avisos flutuantes, diálogo antes de apagar e
  páginas de erro com busca, em `static/css/interface.css` e `static/js/app.js`, sobre as variáveis de `lasi.css`.
- **Modo demonstração**: `demonstrar.bat` e `demonstrar.sh`, personas por papel, menu "Trocar usuário", faixa em toda
  página, dados de teste em todos os estados e as barreiras que o mantêm fora da produção (PRODUCAO.md, seção 12).
- **Correções com teste**: mapa por baixo do cabeçalho e da folha do celular, K6 com vírgula, curso no selo "Turma
  até", teste da sala sem depender da hora, ordenação só nas colunas com título visível, salas antes do prédio na busca.
- **Site de demonstração v2**: menos texto, carrossel, vídeo e telas do modo demonstração.

## O que mudou na rodada 4 (07 e 08/12/2026)

- **Mapa 3D em camadas** (`/vista`, XM01 a XM09): andares por prédio, pilha de andares e vista separada, salas das
  plantas publicadas com nome e ícone, importância das salas, banheiros por andar e "Banheiro mais perto", 13 camadas,
  pergaminho e moderno, mini mapa, modo leve e a maquete ilustrada em PNG.
- **Ocorrências** (`/ocorrencias`, XM10 a XM18): reporte em 3 toques com foto, e-mail da UFAC por link de uso único,
  segurança sem identificação com a faixa de emergência, camada pública com +1 e "já foi resolvido", área aproximada com
  atraso, fila da equipe com prazo, setor, notas, e-mail, mapa de calor e CSV, e os prazos de guarda da LGPD.
- **Vista aérea** (XM19): CBERS-4A do INPE, 2 m por pixel, CC BY 4.0, com o crédito no mapa.
- **Guia 3D e navegação com câmera** (XH01 a XH18): personagem pelo QR, AR simplificado, WebXR, pessoa com fundo verde
  só com autorização, seta 3D e trilha no `/ar`.
- **Navegação que ensina** (XN01 a XN11): cabeçalho com 5 itens e busca que cabe de 641 a 1920 px, barra de abas e folha
  "Mais" no celular, "Quem é você?", 7 tours, checklist e ajuda, axe sério e crítico em 0 e o site v3.

## O que ainda depende de outros

- **NTI**: subdomínio e VM (O01, S04), exportação agregada do Wi-Fi ou rede separada para os sensores (A36), login
  institucional (A38).
- **Rodada 4**: canal público da segurança do campus para as ocorrências (XM13); banheiros e plantas levantados em
  campo e a revisão de segurança da PREFCAM antes de publicar (XM03, XM09); testes do guia 3D e do AR em Android com
  ARCore e iPhone, com o projeto 3.2 (XH18); medida de quadros por segundo num celular médio (XM06).
- **Procuradoria e coordenação docente**: RIPD do piloto (S07, P09). **PREFCAM**: lista oficial de blocos, aprovação
  do dicionário, autorização dos QR codes; **segurança do campus**: validação da lista de exclusões.
- **NURCA/PROGRAD**: grade de horários em CSV (a distribuição por turno já funciona).
- **Projeto 3.2 e NAI**: auditoria de acessibilidade (K8) e conferência das rotas acessíveis.
- **Expansão**: levantamento das plantas e dos estacionamentos em campo; revisão de segurança da PREFCAM antes de
  publicar a planta de prédios com laboratórios ou depósitos; conferência do Braille por quem lê Braille (NAI ou
  projeto 3.2); CSV do sistema de patrimônio da UFAC; autorizações por escrito de quem gravar histórias; testes do
  guia em Android e iPhone reais; foto aérea só com drone autorizado (ANAC, DECEA, PREFCAM) ou ortofoto com licença.
- **Decisões da equipe**: licença do código (MIT hoje; o checklist do doc 05 diz Apache), limiares de baixa e alta
  reserva (30% e 80%), texto do FAQ do piloto, Fase 3 (Campus Floresta, API para o Portal 3.4), quem publica plantas e
  histórias (hoje a permissão `publicar` é do `admin`, que também cuida das contas e da operação; um papel próprio de
  coordenação separaria as duas coisas) e se haverá um servidor público de demonstração (PRODUCAO.md, seção 12.3).
