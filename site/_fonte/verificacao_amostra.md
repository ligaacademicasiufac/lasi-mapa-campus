# Verificação por amostragem do MVP 3.7 (fase 2B)

Feita em 05/12/2026, entre 23h08 e 23h40 (horário do Acre), por quem escreveu os custos e o site, sem usar as
conclusões da fase 2A. Método: `servir.py` em `AMBIENTE=producao` na porta 5237, sobre uma cópia temporária dos dados
(as notas internas da equipe, banco migrado do zero pelo `gerenciar.py`), Microsoft Edge pelo Playwright
(`verificar_amostra.py` e `verificar_amostra2.py`, evidências em `verificacao_evidencias.json`), os testes citados na
coluna "Como verificar" da matriz (`python -B -m pytest -q -p no:cacheprovider -k ...`, 24 casos, todos passaram) e a
leitura do código. Os registros de teste se chamam "Demonstração LASI" ou "verificação LASI" e só existem no banco
temporário.

Amostra: 12 linhas com situação "Atende" ou "Atende (por importação)": 3 funções centrais, 2 regras, 2 indicadores,
2 itens de segurança e LGPD e as 3 promessas do roteiro de apresentação (slides 50 e 51 e a demonstração).

| Linha | Tipo | O que fiz | Resultado | Evidência |
|---|---|---|---|---|
| V07 | Função central | Abri `/`, `/lugares`, `/buscar?q=A06`, `/local/A06`, `/local/A07`, `/dados` e `/agora`; busquei "a 6"; rodei `test_paginas_publicas_abrem` | Confirmado | As 7 rotas responderam 200; a busca "a 6" leva a `/local/A06`; os 12 casos do teste passaram |
| V09 | Função central | Gerei o QR `Q0001` na folha de QR codes para a sala de teste e abri `/q/Q0001`; enviei um aviso pelo formulário; rodei `test_aviso_de_erro_salva_e_mostra_protocolo` e `test_qr_codes_folha_svg_e_leitura` | Confirmado | `/q/Q0001` responde 302 para `/sala/eq-a06-sala-de-demonstracao-lasi-registro-de-teste?qr=Q0001`, que tem o formulário "Informar erro"; o aviso recebeu o protocolo E-2026-0001; os 2 testes passaram |
| V11 | Função central | Abri `/sala/jersey-nazareno-sala-2` e `/agora`; rodei `test_distribuicao_do_nurca_vira_ocupacao_planejada` | Confirmado | A sala mostra "Uso planejado em 2026.2": Matutino 7:30 às 12:50, Sist. de Informação (30), 8º; Vespertino, Matemática (04); Noturno e Sábado, Filosofia (177). Às 16h44 de sábado o `/agora` mostrava 8 salas com turma e 87 livres no plano (tela da fase 2A, mesmos dados); o teste passou |
| B02 | Regra (limites) | Li `contas.py` e rodei `test_bloqueio_depois_de_5_falhas_por_email_e_por_ip` | Confirmado | `SENHA_MINIMA = 10`, `MAX_FALHAS = 5`, `JANELA_BLOQUEIO_MIN = 15`, `SESSAO_HORAS = 8`, `LINK_HORAS = 24`; o teste passou |
| A25 | Regra (critérios) | Abri `/equipe/ocupacao` e baixei `/equipe/ocupacao/reservas.csv`; rodei `test_taxa_de_reserva_mapa_de_calor_e_painel` | Confirmado | A tela tem "Mapa de calor: parte das salas do bloco reservada em cada turno", "Salas com baixa reserva (abaixo de 30%)", "Salas com alta reserva (80% ou mais)", "Comparação entre semestres" e "Planejado x real (piloto)"; o CSV tem 87 salas com horas reservadas, 77,8 h disponíveis por semana e a taxa (ex.: Bloco Anexo I ao Djalma Batista, Sala 1: 53,3 h, taxa 0,685); o teste passou |
| I01 | Indicador | Abri `/equipe/indicadores`; rodei `test_lista_oficial_da_prefcam_vira_k1` | Confirmado | "K1 · Cobertura de prédios, aproximado: 96%, 66 de 69", como diz a observação da matriz; com a lista da PREFCAM importada, o teste mostra o K1 oficial |
| I05 | Indicador | Abri `/` e `/lugares` sem sessão; rodei `test_k5_conta_visitas_sem_cookie_nem_ip` | Confirmado | Nenhum `Set-Cookie` para o visitante; o teste passou |
| A31 | LGPD | Cadastrei um contador de teste, peguei o token e mandei uma leitura com o campo `mac`, outra sem token e uma válida; abri a página pública da sala; rodei `test_piloto_recebe_contagem_e_publica_so_a_faixa` | Confirmado | Com `mac`: 422, "campos não aceitos (podem identificar pessoas ou aparelhos): mac", 0 gravadas; sem token: 401; válida: 200, 1 gravada; a página pública mostra só a faixa (Baixo), sem número; o teste passou |
| B11 | Segurança | Li os cabeçalhos de `GET /` em produção; rodei `test_cabecalhos_completos_e_geolocalizacao_so_onde_usa` | Confirmado | CSP sem `unsafe-inline`, com `frame-ancestors 'none'` e `form-action 'self'` e imagens só do próprio site e de tile.openstreetmap.org; `nosniff`; `Referrer-Policy: strict-origin-when-cross-origin`; `Permissions-Policy` com `geolocation=()` na página do mapa; COOP `same-origin`; HSTS de 1 ano; o teste passou |
| T01 | Roteiro (slide 50) | Busquei "jersey sala 2" no computador e no celular (390 px); gravei o vídeo 1 | Confirmado | `/buscar?q=jersey sala 2` devolve a sala `/sala/jersey-nazareno-sala-2`; no celular a busca fica no topo do mapa (tela c01) |
| T08 | Roteiro (slide 51) | Depois do levantamento de teste (vídeo 2), abri `/q/Q0001`, segui "Como chegar" e calculei a rota sem escadas do Bloco A06; rodei `test_rota_entre_predios_tem_passos` e `test_rota_sem_escadas_contorna` | Confirmado | A página da sala mostrou 30 lugares, Computadores e Projetor, os itens de acessibilidade em "Sim" e o link para `/rota?...para=sala:...`; a rota teve passo a passo (tela p06); os 2 testes passaram. Capacidade e recursos só aparecem depois do levantamento, como diz a observação da matriz |
| T12 | Roteiro (demonstração) | Abri `/` bloqueando no navegador todo pedido fora do próprio servidor; rodei `test_pwa_manifest_service_worker_e_offline` | Confirmado | 35 pedidos de tiles bloqueados; o mapa desenhou 150 formas (prédios, vias e lagos do extrato de 119 prédios) e mostrou "Sem conexão com o fundo do mapa. Os prédios, as vias e os lagos vêm do extrato salvo neste site." (tela p13); o `/sw.js` guarda `/api/mapa.json`; o teste passou |

**Resultado: 12 de 12 confirmadas, nenhuma diferença do documento.** O navegador não registrou erro de console nem
de página em nenhuma das telas e dos vídeos gravados nesta fase.

Fora da amostra (a linha T11 está como "Atende em parte"): depois de gravar o código de porta "A06-102" na sala de
teste, `/buscar?q=A06-102` achou a sala. Sem esse cadastro, a busca da demonstração do roteiro acha só o Bloco A06,
como a matriz já avisa.
