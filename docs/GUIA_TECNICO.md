> Guia técnico completo do MVP, com o histórico de cada rodada. Para começar, veja o [README](../README.md). Ferramentas e notas internas da equipe aparecem só pelo nome.

# Mapa do Campus (MVP 3.7 da LASI/UFAC)

App web do projeto 3.7, "Mapeamento Inteligente do Campus": mapa aberto do campus Rio Branco da UFAC sobre o
OpenStreetMap, com busca por prédio, serviço e sala, página de cada prédio e de cada sala (a página que o QR code
da porta abre), rota a pé com opção sem escadas, cadastro de salas pela equipe com levantamento em campo no celular,
folha de QR codes, fila de "Informar erro", ocupação planejada das salas (distribuição do NURCA por turno ou grade
de horários em CSV), piloto de ocupação em tempo real (contador com token, só depois do RIPD aprovado), indicadores
K1 a K12 do doc 09 e o pacote de produção (contas individuais, auditoria, e-mails, rotinas, backups, `/saude`).

A expansão pedida pela equipe LASI em 05/12/2026 acrescentou: a vista do campus em 3D só com os dados do campus,
os estacionamentos, as salas de pesquisa e tudo o que há no campus (pacote A); as plantas internas desenhadas pela
equipe, a rota até a sala por dentro do prédio, o QR code como "você está aqui" e o guia com câmera (AR) no celular
(pacote B); as histórias dos lugares, contadas por uma pessoa que autorizou ou pela voz sintética do navegador, a
placa 3D do QR code com Braille para o makerspace e o patrimônio por sala para quem cuida dele (pacote C). A
integração de 06/12/2026 juntou os três, simplificou o cabeçalho e pôs os arquivos enviados no backup.

A passada de interface de 06 e 07/12/2026 pôs a sala em primeiro lugar (Como chegar, Ver na planta e Guia com câmera
no topo da página da sala), cortou 35,3% das palavras visíveis nas telas principais (de 15.939 para 10.313, com o
texto movido para seções que abrem), trouxe o menu do celular, a folha do prédio por baixo do mapa, tabelas com filtro
e ordenação, avisos flutuantes e diálogo antes de apagar, e criou o modo demonstração com troca de usuário com um
clique (seção "Modo demonstração e troca de usuário").

A rodada 4 (07 e 08/12/2026, pedido da equipe LASI) trouxe o **mapa 3D em camadas**, andar por andar, com as salas das
plantas publicadas e os banheiros; as **ocorrências** no estilo do Waze (estudantes e servidores avisam um problema em 3
toques, com foto, e a equipe trata numa fila); a **vista aérea** do satélite CBERS-4A; o **guia 3D pelo QR code** (um
personagem que conta a história do lugar, com câmera ou sem); a **navegação com câmera** com seta 3D e trilha no chão;
e a navegação que ensina (cabeçalho com 5 itens e busca, barra de abas no celular, "Quem é você?" na inicial e um tour
por persona). Seção "Mapa 3D, ocorrências, vista aérea e guia 3D".

A rodada 5 (08/12/2026) respondeu "todas aquelas coisas que pedi em AR [...] onde estão?": a inicial virou uma central
(a busca **"Para onde você vai?"** e 6 blocos: Ir para uma sala, Mapa 3D com andares, Câmera, Banheiros, Reportar
problema e Guia 3D), o cabeçalho leva a Mapa, Ir para uma sala, Mapa 3D, **Câmera** e Reportar, a Câmera junta o leitor
do QR da porta, o guia com câmera e o guia 3D, e o mapa 3D ganhou a barra **Mapa | Satélite | Pergaminho**. As telas
têm 41% menos palavras (equipe: 32% menos), frases em caixa normal, listas de 10 com "Mostrar todos", uma faixa de
demonstração de uma linha e um tour por ponto de vista. O agente Salas fez os andares e as salas divididas (plantas
sugeridas para demonstração) e a rota até a sala, passo a passo (`/ir`). Seção "Rodada 5: achar tudo".

A conformidade com os documentos de planejamento, linha por linha, está em [CONFORMIDADE.md](CONFORMIDADE.md). A
operação em servidor (instalação, rotinas, segurança, medições) está em [PRODUCAO.md](PRODUCAO.md).

Tudo o que aparece vem de uma fonte pública citada na tela (com a data da coleta) ou do uso real do app pela
equipe. O banco de dados vai migrado (até a 0007; a 0008 e a 0009, do guia 3D e do mapa 3D, entram quando o app abre o
banco) e vazio: sem contas, sem QR codes, sem avisos, sem salas conferidas, sem plantas, histórias, bens, banheiros,
ocorrências ou guias 3D. Os usuários e registros de teste do modo demonstração ficam só no banco da demonstração
(`data/demonstracao.db`, fora do Git) e têm "Demonstração LASI" no nome.

## O que é real

Coleta feita em 28/11/2026 (horário do Acre, UTC-5).

| Fonte | O que traz | Números |
|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/relation/9579465), relação 9579465 (Universidade Federal do Acre), pela Overpass API (instância VK Maps), licença ODbL | contornos e nomes dos prédios, corredores cobertos, estacionamentos, lagos, paradas de ônibus e as vias usadas nas rotas | 119 prédios no campus (40 com nome próprio, 7 com o nome genérico "UFAC", 72 sem nome); 12 corredores cobertos; 14 estacionamentos; 6 paradas de ônibus; 307 vias na área; dentro do campus só 3 caminhos de pedestres, 0 escadas e 0 entradas de prédio mapeadas. Coleta às 13h44; base do OSM de 13h42 |
| [Distribuição dos Cursos de Graduação por Bloco e Sala, 2º semestre de 2026](https://www.ufac.br/site/academico/calendario-academico) (NURCA, PDF de 30/10/2026, publicado em 05/11/2026) | salas de cada bloco, com curso, código do curso e período em cada turno (ocupação planejada, sem nomes de pessoas) | 19 blocos e 95 salas (87 com turmas); 14 salas usadas por cursos do CCET |
| Páginas dos 4 cursos do CCET na PROGRAD | "Localização da coordenação" e horário de atendimento | Sistemas de Informação: Bloco A06, térreo, sala 04; Engenharia Civil: Bloco G01; Engenharia Elétrica: Bloco D02; Matemática: Bloco B03 |
| [Comunicado da Reitoria de 06/11/2026](https://www.ufac.br/site/comunicados-informes/2026/comunicado-reitoria-8) | nome antigo e código atual de blocos (ex.: Omar Sabino = Bloco G1) | 6 blocos |
| [Cursos de graduação](https://www.ufac.br/site/cursos) | qual curso é de qual centro (para saber quais salas são usadas por cursos do CCET) | 6 centros do campus Rio Branco |
| Mapa oficial da UFAC ([sistemas.ufac.br/mapa](https://sistemas.ufac.br/mapa/)), pela cópia pública do Internet Archive de 16/12/2025 | nomes antigos, códigos e posição dos blocos | 69 pontos; 66 caem num prédio do OSM (dentro do contorno ou a até 20 m) |
| Planejamento do projeto (docs 01, 02, 09 e 10 do projeto 3.7) | regras, não dados: modelo de dados de espaços, indicadores K1 a K7, meta de 30 QR codes no CCET até 30/04/2027, prazo de 15 dias para responder avisos | aparece nas telas como planejamento |

Sobre o mapa oficial: o robots.txt de sistemas.ufac.br tem `Disallow: /` para todos os robôs. Por isso o coletor
nunca acessa esse site. Ele usa a cópia do Internet Archive, e a equipe pode importar a página salva no navegador
(área da equipe, Dados). Pelo mesmo motivo (robots.txt), o coletor não usa a API de edição do OSM
(api.openstreetmap.org) nem a instância overpass-api.de; usa instâncias da Overpass que permitem acesso automático.

### Dados da expansão (06/12/2026)

| Fonte | O que traz | Números |
|---|---|---|
| OpenStreetMap, 1 consulta à Overpass (instância VK Maps) em 06/12/2026 às 02h36, base do OSM de 07h34 UTC, ODbL (`data/osm_extra.json`) | tudo dentro da relação 9579465: prédios com todas as etiquetas, áreas verdes, água, esporte, vias e caminhos, estacionamentos, entradas, escadas, rampas e pontos | 119 prédios (1 com `height`, 2 com `building:levels`, 0 com `roof:*`); 59 áreas; 72 vias; 107 pontos (54 árvores, 27 bancos e mesas, 6 lixeiras, 6 paradas, 6 telefones e outros); 14 estacionamentos, 0 com vagas; 0 entradas, 0 escadas, 0 rampas |
| [Laboratórios multiusuário da PROPPI](https://www.ufac.br/site/ufac/proppi/laboratorio-multiusuario), em 06/12/2026 às 02h41 (`data/proppi_laboratorios.json`) | nome, sigla, descrição, áreas, texto de localização e link, sem nomes, telefones e e-mails | 14 laboratórios (6 no campus Rio Branco); nenhuma página diz o prédio: todos "localização a conferir" |
| Histórias de fontes públicas (`data/historias_fontes.json`, pesquisa de 06/12/2026) | 3 textos escritos pela equipe a partir de fontes citadas: a origem da Ufac (1964 a 1974) e José Guiomard dos Santos, no Bloco A03 (Reitoria), e Djalma Batista, no bloco da Agronomia | entram "em revisão" pelo botão da equipe; o banco entregue não tem nenhuma |
| OpenAerialMap (consulta de 06/12/2026) | foto aérea aberta do campus | 0 imagens |
| [CBERS-4A, câmera WPM, produto fundido de 2 m](https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-PCA-FUSED-1/items/CBERS4A_WPM_PCA_RGB321_20250706_233_126) (INPE, Brazil Data Cube, licença CC BY 4.0), pesquisa de 07/12/2026 | imagem de satélite do campus para a camada "Vista aérea" do mapa 3D | cena 233/126 de 06/07/2025, 2 m por pixel, recortada pelo contorno do campus no OSM e com contraste ajustado pela equipe; 66 KB em `static/mapa3d/`, sem nada baixado de fora |
| "Grafia Braille para a Língua Portuguesa" (MEC) e ABNT NBR 9050 | celas do Braille grau 1 e medidas do ponto, da cela e das letras em relevo | medidas conferidas no texto de 2015 da NBR 9050; a primeira placa precisa da conferência de quem lê Braille |

Altura dos prédios na maquete 3D: `height` do OSM, senão `building:levels` x 3 m, senão os andares do levantamento,
senão 1 andar com o rótulo "altura estimada" (117 dos 119 prédios hoje). Categoria de cada prédio: a definida pela
equipe, a etiqueta do OSM, o nome, o mapa oficial ou o NURCA, nesta ordem, e a tela diz de onde veio (50 prédios ficam
em "Outros"). Plantas internas, histórias gravadas, bens do patrimônio, vagas contadas e pontos da equipe vêm só do uso
real do app e começam vazios.

### Salas do CCET: o que as fontes dizem

O app não supõe quais blocos são do CCET. Ele marca como "usada por curso do CCET" a sala que a distribuição do
NURCA põe para Sistemas de Informação, Matemática, Engenharia Civil ou Engenharia Elétrica (os cursos do CCET na
página de cursos da UFAC). Na distribuição de 2026.2:

- Bloco Jersey Nazareno, salas 2 a 5: Matemática e Sistemas de Informação. O nome bate com o ponto
  "BLOCO A07 - Jersey Nazareno de Brito Nunes" do mapa oficial, então o app liga ao Bloco A07 do OSM, marcado
  "a conferir".
- Bloco 75, salas 1 a 5: Engenharia Civil. Nenhuma fonte diz onde fica o Bloco 75.
- Bloco do CCJSA, salas 1 e 2 no térreo e 3 a 5 no 1º andar: Engenharia Elétrica. Também sem prédio no mapa.
- As 4 coordenações vêm das páginas dos cursos. O Bloco D02 (Engenharia Elétrica) não aparece no OSM nem no mapa
  oficial; os outros três códigos aparecem.
- Laboratórios: o próprio PDF diz que o ensalamento de laboratórios é feito por cada coordenação. Não há lista
  pública, então os laboratórios entram pelo cadastro da equipe ("Novo espaço").

Capacidade, recursos e acessibilidade de sala nenhuma estão em fonte pública: aparecem como "não levantado" até a
equipe conferir no local.

### Como as fontes se juntam

- Cada ponto do mapa oficial é encaixado no prédio do OSM pela posição. O prédio ganha o código do bloco que está no
  nome do OSM ("Bloco A06 - ..."), na etiqueta `ref` do OSM, no título do mapa oficial ("BLOCO G02 - NAI...") ou no
  comunicado da Reitoria. Hoje são 40 códigos: 30 do nome no OSM, 8 do mapa oficial e 2 do comunicado. Três
  prédios têm um código no OSM e outro no ponto do mapa oficial que cai neles (M01, B03 e M02); a lista aparece na
  área da equipe, em Dados.
- O NURCA usa nomes antigos dos blocos. O app só liga um bloco do NURCA a um prédio quando o nome bate com outra
  fonte: 6 dos 19 blocos (Jersey Nazareno, Multidisciplinar, Djalma Batista, Walter Félix II, Nely Catunda e
  Francisco Mangabeira, este pelo comunicado da Reitoria). Essas ligações aparecem como "a conferir" até a equipe
  confirmar na tela Blocos. Os outros 13 blocos ficam sem prédio no mapa até alguém conferir no local.

## Telas

Cabeçalho (rodada 4, 07/12/2026): **Mapa, Mapa 3D, Como chegar, Lugares e Ocorrências**, mais **Equipe** e a busca.
"Como chegar" tem as abas Rota a pé, Guia com câmera e Prédios por dentro; "Lugares" tem Todos os lugares, Salas agora,
Estacionamentos, Pesquisa, No campus e Histórias. Sobre, Dados abertos e o dicionário ficam no rodapé. De 1280 px para
cima o cabeçalho mostra ícones e o campo de busca; de 1024 a 1279 px, só os rótulos e a lupa; de 641 a 1023 px, o botão
"Menu". No celular (até 640 px), uma barra de abas fica embaixo: **Mapa, 3D, Chegar, Reportar e Mais** (o "Mais" abre
uma folha com a busca, Lugares, Histórias, Banheiros, Ocorrências abertas, a área da equipe, Sobre e Dados abertos).

Interface (passada de 06 e 07/12/2026): cada tela começa pela ação principal, com no máximo uma linha de descrição; o
resto fica em "Como funciona" (seções que abrem e fecham) ou na página Sobre. Números aparecem em cartões, a situação em
selo com texto (nunca só cor), históricos em linha do tempo e legendas em chips. As tabelas da equipe têm cabeçalho
fixo, ordenação, filtro enquanto se digita e estado vazio com um próximo passo. Confirmações aparecem em avisos
flutuantes; apagar, revogar e tirar do ar pedem confirmação num diálogo do site. A tecla "/" leva à busca. Páginas de
erro 403, 404, 429 e 500 com busca e caminho de volta. Tudo funciona sem JavaScript, respeita
`prefers-reduced-motion` e mantém a CSP sem `unsafe-inline`; nenhuma biblioteca nova (só o que já está em `static/`).
Componentes e medidas comuns em `static/css/interface.css` (sobre as variáveis de `lasi.css`) e o comportamento em
`static/js/app.js`.

Públicas:

| Tela | Endereço | O que faz |
|---|---|---|
| Mapa | `/` | Prédios do OSM no roxo da LASI com os códigos dos blocos, busca enquanto digita (salas primeiro quando a pessoa digita "sala" ou um número), "Quem é você?" (Estudante: achar a sala no 3D; Servidor: reportar um problema; Visitante: como chegar; Equipe: área da equipe), filtros e legenda em chips e cartão do prédio escolhido. No celular o prédio escolhido abre numa folha por baixo do mapa, com Ver salas, Como chegar e Página do prédio |
| Lugares | `/lugares` | Lista dos lugares com nome, por categoria (a mesma informação do mapa, em texto) |
| Busca | `/buscar?q=` | Busca sem acento por código ("A06", "a 6"), nome atual ou antigo, serviço (NAI, restaurante, biblioteca), sala ("jersey sala 2", código da porta definido pela equipe) e paradas de ônibus |
| Prédio | `/local/<chave>` | Uma linha de ações (Como chegar, Planta interna, Histórias, Ver em 3D, Guia com câmera) e logo depois as salas em cartões por andar, com chips por andar; nomes no OSM, no mapa oficial e no NURCA, código do bloco e de onde veio, acessibilidade do bloco em selos, mini mapa, a história do prédio, link para corrigir no OSM e Informar erro (os nomes, as fontes e o formulário ficam em seções que abrem) |
| Sala | `/sala/<chave>` | A página que o QR da porta abre. No topo: prédio, andar, selos (QR lido, "Turma até ..." com o curso, "Livre agora no plano" ou "Fora do horário das aulas", lugares) e as três ações grandes, Como chegar, Ver na planta (ou Ver o prédio) e Guia com câmera, mais "Reportar problema aqui" e "Ver em 3D". Depois: o convite "Ver o guia" do guia 3D (em destaque para quem leu o QR), "Você está aqui" e a história do lugar quando a pessoa chega pelo QR, mini mapa com o ponto da porta, faixa do piloto quando houver contador, uso planejado por turno (NURCA), "Sobre a sala" com a acessibilidade item por item, "Na sala, pelo patrimônio" (o resumo de recursos que a equipe escolheu) e Informar erro (com confirmação e resposta por e-mail, se a pessoa quiser). Uso por turno, fonte e formulário ficam em seções que abrem |
| QR code | `/q/<código>` | Endereço curto impresso no QR (ex.: `/q/Q0001`). Leva à página da sala ou do prédio e conta a leitura. Quem chega pelo QR vê a história do lugar logo no topo; se o QR está numa planta, vê "Você está aqui" e o guia parte dali |
| Como chegar | `/rota` | Rota a pé de um prédio, parada de ônibus ou da localização do celular até um prédio ou sala (até a porta, quando a equipe gravou o ponto); opção sem escadas; distância e minutos em cartões de número; passo a passo; aviso dos trechos sem caminho no OSM e de rota conferida em campo com o projeto 3.2 e o NAI; "Como a rota é calculada" e o formulário da equipe em seções que abrem |
| Salas agora | `/agora` | Ocupação planejada neste horário (Acre): salas com turma e livres no plano, por bloco; situação do piloto |
| Piloto | `/agora/piloto` | Perguntas frequentes do piloto em tempo real (o que mede, o que nunca coleta, retenção, finalidade) e a faixa do espaço do piloto; "aguardando sensor" até chegar dado |
| Dados | `/dados` | Fontes, datas, números e downloads: CSV das salas e GeoJSON dos lugares (ODbL) |
| Dicionário | `/dados/dicionario` | Dicionário de dados de espaços (campos, valores permitidos, quem atualiza, obrigatórios), marcado "a validar" até a aprovação da PREFCAM ser registrada; CSV |
| Sobre | `/sobre` | Como funciona, o que já está pronto e o que falta, como ajudar e privacidade (LGPD) |
| Mapa 3D | `/vista` | O campus em 3D, andar por andar (rodada 4; seção "Mapa 3D, ocorrências, vista aérea e guia 3D"): cada prédio sobe um bloco por andar; tocar num prédio abre a pilha de andares (prédio inteiro, cada andar, separar os andares) e as salas das plantas publicadas aparecem com nome e ícone; 13 camadas; estilo moderno ou pergaminho; mini mapa com o norte; "Banheiro mais perto"; "Reportar aqui"; imagem PNG da maquete. Fora do contorno do campus fica coberto, sem mapa da cidade. Endereço com `#predio=A06`. No celular, tela cheia com uma folha por baixo; com menos de 24 quadros por segundo, o modo leve tira detalhes |
| Cartão da sala | `/vista/sala?chave=` | Abre na folha do mapa 3D: o que é a sala, a importância (etiqueta da equipe), quem usa agora e a próxima turma (NURCA), lugares, recursos, acessibilidade, andar, o banheiro mais perto e Como chegar |
| Banheiros | `/banheiros` | Os banheiros por prédio e andar, com os tipos (masculino, feminino, acessível, família, fraldário), em texto; a mesma informação do mapa 3D |
| Ocorrências | `/ocorrencias`, `/ocorrencias/nova` | Problemas abertos no campus (mapa e lista, com ícone e idade) e o reporte em 3 toques: o que aconteceu, onde (localização do celular, ponto no mapa, prédio da lista ou a sala do QR) e até 3 fotos com uma frase; "Também vi isso" e "Já foi resolvido". Estrutura pede o e-mail da UFAC confirmado por link; segurança pode ser sem identificação e mostra antes os telefones de emergência |
| Minhas ocorrências | `/ocorrencias/minhas`, `/ocorrencias/<protocolo>`, `/ocorrencias/acompanhar` | Situação de cada ocorrência, linha do tempo e avisos no app; quem reportou sem identificação acompanha pelo protocolo e pelo código mostrado uma vez na tela de recebida |
| Guia 3D | `/holograma/<tipo>/<chave>` | O guia 3D do lugar (abre pelo "Ver o guia" da sala ou do prédio que o QR abriu): com a câmera (AR do celular ou AR simplificado), em 3D sem câmera ou em texto; legendas, fatos reais com a fonte, Pausar e Como chegar no fim |
| Vista em lista | `/vista/lista` | A mesma informação em texto: prédios por categoria, com a altura e de onde veio a categoria, salas, pesquisa e estacionamentos |
| Estacionamentos | `/estacionamentos` | Mapa e cartões: vagas, PcD e pessoa idosa (do OSM ou do levantamento; os mínimos legais aparecem só como referência), coberto, acesso, cobrança, os 3 blocos mais perto a pé e Como chegar |
| Pesquisa | `/pesquisa` | Laboratórios e salas de pesquisa por bloco (PROPPI, mapa oficial, OSM e cadastro), "a conferir" até o levantamento |
| No campus | `/campus`, `/campus/ponto/<id>` | Tudo o que há no campus por grupo e tipo (contagens, lista, mapa): pontos do OSM e os da equipe (reprografia, cantinas, ponto de táxi...), com horário, fotos e fonte; tudo entra na busca |
| Prédios por dentro | `/interior`, `/interior/<prédio>` | Prédios com planta publicada; planta por andar em SVG, salas em texto, "Como chegar à sala" a partir da entrada ou do QR lido, opção sem escadas, passo a passo com troca de andar e "Vindo de fora do prédio?" (rota do campus até a sala) |
| Guia com câmera | `/ar` | Destino e partida (GPS ou o QR lido); seta sobre a imagem da câmera, distância e instrução; com a camada 3D (rodada 4), seta 3D, trilha de marcas no chão, o guia 3D andando junto, vibração antes das curvas, voz se a pessoa ligar e o AR do celular (WebXR) quando o aparelho tem; modo só bússola com GPS fraco; modo sem câmera e passos em texto; nada sai do celular |
| Histórias | `/historias`, `/historia/<id>` | Histórias publicadas por lugar; página com foto e crédito, tocador da gravação (ou a voz sintética do navegador, e a página diz qual), transcrição, fontes, Como chegar, 3D e planta, e o formulário "Você aparece nesta história ou viu um erro?" |
| Saúde | `/saude` | JSON para monitoramento: ok, degradado ou erro (503), versão, banco, idade dos dados, último backup, e-mails pendentes |

O site é um PWA: instalável no celular, com service worker que guarda as páginas abertas e o extrato do mapa para o
sinal fraco (página "Sem conexão" quando a página ainda não foi guardada). Nunca guarda a área da equipe, o login, as
gravações das histórias, o vídeo de pessoa do guia 3D nem nada abaixo de `/ocorrencias/` (fotos de quem reportou,
formulário com o envio, tela de recebida com o código de acompanhamento, "Minhas ocorrências" e os links de uso único).

Área da equipe (`/equipe`, login em `/entrar`): abas agrupadas numa linha (Painel, Campo, Espaços, Avisos, Histórias,
Patrimônio, Ocupação, Registros, Dados), com as sub-abas de cada grupo e uma trilha (breadcrumbs) em cada tela, menos
no painel. Cada tela da equipe tem o botão "?" com 3 linhas de ajuda (rodada 4).

| Tela | O que faz |
|---|---|
| Painel | "Para fazer" primeiro (pendências com contagem), as últimas mudanças em linha do tempo, com quem fez, e os K1 a K12 do doc 09 em cartões (com a meta O3 dos QR codes); a fórmula de cada um fica em "Como cada indicador é calculado" |
| Campo | Levantamento em campo no celular: escolhe o bloco (os 13 blocos do NURCA sem prédio aparecem marcados "a conferir no local"), confirma em qual prédio do mapa ele fica, confere a acessibilidade do prédio e passa sala por sala (código da porta, andar, lugares, recursos, acessibilidade, setor, horário e o ponto da porta pelo GPS). Cada sala salva ganha a data do dia e entra em K2, K3 e K4 |
| Salas | Lista com filtros e CSV completo; cadastro completo de cada espaço; cria laboratório ou setor, tira do mapa e apaga |
| Blocos | Liga cada bloco do NURCA a um prédio do mapa (ou marca "o prédio ainda não está no mapa") |
| QR codes | Folha A4 (plaquinha ou adesivo), situação (gerado, instalado, danificado, removido), SVG, CSV, leituras e troca de destino sem reimprimir |
| Avisos | Fila do "Informar erro" com prazo de 15 dias (K7); cada mudança de situação manda e-mail para quem deixou contato; o contato é apagado ao encerrar |
| Ocorrências (Avisos > Ocorrências) | Fila `/equipe/ocorrencias/` (rodada 4): números no topo, atrasadas em vermelho, filtros (situação, categoria, setor, prazo), mapa com pontos e mapa de calor, galeria de fotos, situação (nova, em análise, encaminhada ao setor, resolvida, descartada) com linha do tempo, setor (PREFCAM, segurança, NTI, limpeza), notas internas, e-mail para quem reportou pela caixa de saída, prazo por categoria, CSV sem dados pessoais e auditoria. Texto, fotos e ponto exato das ocorrências de segurança só para a administração |
| Banheiros e salas 3D (Espaços) | `/equipe/mapa3d/` (rodada 4): banheiros por prédio e andar (tipos, porta pelo GPS, rascunho ou no mapa) e a importância de cada sala (etiqueta e peso), que dão a cor e o tamanho do nome no mapa 3D |
| Ocupação | Painel para PREFCAM e PROGRAD: taxa de reserva por sala (horas reservadas / horas disponíveis), mapa de calor por bloco e turno, salas com baixa e alta reserva, comparação entre semestres, planejado x real do piloto, importação da grade de horários em CSV (com modelo), datas do período letivo e exportação |
| Piloto | Situação e travas (RIPD, autorização de instalação, FAQ), contadores com token, K10 dos últimos 7 dias, importação das contagens do NTI em CSV, série por hora, suspensão imediata em caso de incidente |
| Registros | Aprovações (dicionário, QR codes, exclusões, RIPD, instalação), reuniões de gestão (K9), mapathons (K12), auditoria de acessibilidade do 3.2 (K8), incidentes com os passos do plano de resposta (K11) e rotas conferidas em campo; lista de exclusões (prédios e pontos fora do mapa público, com a validação da segurança); indicadores K1 a K12 com histórico mensal e CSV |
| Dados | Atualizar os dados públicos, importar a página do mapa oficial, importar a lista oficial de blocos da PREFCAM (K1) e qualidade da base |
| Administração | Contas (criar com convite, papel, desativar, link de senha), auditoria com filtros e CSV, operação (rotinas, backup, pré-voo, idade dos dados) e caixa de saída de e-mails; Configurações (endereço dos QR codes) |
| Vista e pontos | Estacionamentos a levantar no celular (vagas, reservadas, coberto, acesso), laboratórios da PROPPI a conferir e a categoria de cada prédio; cadastro de pontos do campus (rascunho, publicado, retirado), até 4 fotos por ponto, posição pelo GPS |
| Plantas | Prédios com contorno no OSM e a situação de cada andar; editor de planta (seção "Plantas internas" abaixo); versões com envio para revisão, aprovação pela coordenação, devolução com nota, tirar do ar e restaurar; imagem de fundo interna; QR codes colocados nas plantas |
| Histórias | Lista por situação, editor, gravador no navegador, fotos com crédito e licença, autorizações com o termo para imprimir, revogação, pedidos do público e as histórias de fontes públicas a trazer |
| Guia 3D (Histórias > Guia 3D) | `/equipe/holograma` (rodada 4): lugares com história publicada e a situação do guia (automático, rascunho, publicado, fora do ar); em cada lugar, a história, os fatos automáticos com a fonte, até 6 fatos da equipe, o vídeo de pessoa com fundo verde (só com a autorização assinada), a prévia, publicar (coordenação) e tirar do ar com motivo |
| Placa 3D | Em cada QR code (`/equipe/placas/<código>`): prévia, opções, Braille, números da placa e o `placa.stl` para o makerspace |
| Patrimônio | Só para o papel `patrimonio` e o admin: bens por sala, importação do CSV do sistema de patrimônio da UFAC, conferência no celular, relatórios por sala e por bloco, exportação e o resumo público de recursos |

### Contas e papéis

Cada pessoa entra com a própria conta (e-mail e senha de 10 caracteres ou mais; sessão de 8 horas; bloqueio de 15
minutos depois de 5 erros por e-mail ou por IP). Papéis, pela matriz RACI do doc 04: `admin` (contas e
configurações), `equipe` (F1, F2 e F4), `ocupacao` (F3, piloto em tempo real) e `leitura` (PREFCAM, PROGRAD,
coordenação). A expansão acrescentou o papel `patrimonio` (inventário dos bens por sala, só leitura no resto) e a
permissão `publicar` do `admin` (a coordenação publica histórias e plantas). Em desenvolvimento, no próprio
computador e enquanto não existe nenhuma conta, a área da equipe abre sem
login com a faixa "Modo local sem contas"; com uma conta criada, ou com `AMBIENTE=producao`, o login é obrigatório.
A variável `ADMIN_PASSWORD` da fase 1 não é mais usada.

```
python gerenciar.py usuario-criar --email voce@ufac.br --nome "Seu nome" --papel admin
python gerenciar.py usuario-listar | usuario-desativar --email ... | usuario-redefinir --email ...
```

A rodada 4 não criou papel. Permissões novas: `ocorrencias` (tratar a fila: `admin`, `equipe` e `ocupacao`) e
`ocorrencias_seguranca` (texto, fotos e ponto exato das ocorrências de segurança: só `admin`). Quem reporta uma
ocorrência não tem conta: entra pelo e-mail da UFAC confirmado por link.

## Rodada 6: maquete, trajeto entre andares e editor

Pedido do usuário em 08/12/2026: o mapa mais "maquete", salas bem divididas e informadas, zoom maior, editar as
medidas, classificar melhor e "navegar do térreo até o andar 1 e ficar fácil de observar a trajetória". Requisitos XQ
(maquete) e XE (editor) no [CONFORMIDADE.md](CONFORMIDADE.md). Notas: as notas internas da equipe.

### Maquete do prédio

- **`/maquete/<prédio>`** (exemplo: `/maquete/A07`): cada andar é uma laje com o contorno real; salas na cor do uso, com
  paredes (a parede comum entre duas salas sai uma vez), portas como vão, corredores neutros e poços de escada e
  elevador. Nomes com ícone ("Sala 5", "Laboratório 2"), só nos andares à vista; os menores somem quando batem.
- Controles: arrastar gira, dois dedos ou botão direito movem, roda, pinça, + e − aproximam até uma sala;
  "Centralizar"; "Todos | Térreo | 1º andar" com os andares afastados; "Tirar o teto"; a legenda por uso também filtra.
- Toque ou Enter numa sala abre o cartão (folha de baixo no celular): nome, uso, andar, área, turma agora (NURCA),
  "Ir até aqui", "Ver na planta" e "Página da sala". Teclado: setas giram, + e − aproximam, Tab percorre a lista de
  salas por andar, Esc fecha o cartão. Sem WebGL ou sem JavaScript: a lista de salas e as plantas 2D.
- Dados: `/api/maquete/<prédio>.json` (contorno por andar, salas sem as restritas, corredores, portas, entradas,
  escadas, rampas e elevadores com o grupo entre andares, banheiros, QR; andar de 3,2 m e parede de 0,15 m).
  three.js 0.185 guardado no projeto, sem addons (controles próprios).
- Entradas: "Maquete 3D" na página do prédio, "Ver na maquete" na página da sala, abas "Maquete 3D | Planta 2D" em
  `/interior/<prédio>` e "Abrir maquete" no cartão do prédio no mapa 3D.

### Trajeto entre andares

- `/maquete/<prédio>?para=<andar>:<sala>&de=<andar>:<entrada>&sem_escadas=1`, o "Ir até aqui" do cartão e o "Ver na
  maquete" de `/ir/<destino>`. Exemplo: `/maquete/A07?para=sala:jersey-nazareno-sala-5&de=0:e1` (térreo ao 1º andar).
- Linha grossa com setas da entrada pelo corredor, trecho vertical na escada ou no elevador, sala de destino em amarelo,
  outros andares claros e um marcador que anda (parado com movimento reduzido).
- "Passo N de M" com Anterior e Próximo (ou as setas), a câmera em cada passo, "Ver trajeto inteiro", "Sem escadas"
  (elevador ou rampa) e "Saindo de". Em `/ir/<destino>`, os passos de dentro mostram a maquete em aparelho capaz; a
  planta 2D fica a um toque e é a única vista em aparelho fraco (o three.js nem é baixado).

### Editor de medidas e usos (equipe)

- `/equipe/plantas/<prédio>/<andar>`: escolher a sala e arrastar bordas e cantos, ou digitar largura, comprimento e
  posição em metros (de 5 em 5 cm, área ao vivo); girar 90°, duplicar, dividir ao meio, juntar com a vizinha; setas
  movem 10 cm (Shift: 1 m); desfazer e refazer.
- 13 usos com ícone, cor e nome (`interior.USOS`, também em `/api/plantas/usos.json`); classificar várias salas de uma
  vez; nome, número, capacidade, acessível e a sala do NURCA.
- Conferência ao salvar: sala fora do contorno ou sobreposta impede publicar. Prévia 3D do andar com o módulo da
  maquete. Tudo fica no rascunho até a coordenação publicar; salvar e publicar entram na auditoria.

### Desempenho

| Medida (Edge sem placa de vídeo) | Antes | Depois |
|---|---|---|
| Primeiro JSON do mapa 3D (`/api/mapa3d.json`) | 1.135 KB | 227 KB |
| Marcadores na tela, vista padrão | 581 | 45 |
| Marcadores, "Separar andares" sem prédio | 2.545 | 46 |
| Quadros por segundo girando 3 s, vista padrão | 5,3 | 21,3 |

As salas de um prédio chegam só quando ele é escolhido (`/api/mapa3d/predio/<chave>.json`, 23 KB no A07). Na maquete:
geometrias unidas por andar e nomes só nos andares à vista; `/maquete/A07` tem 116 KB de HTML e a API, 18 KB.
Notas: as notas internas da equipe.

### Como fazer os tours da rodada 6

Na demonstração (`demonstrar.bat`), a faixa "Demonstração · Você: ..." tem "Trocar" e "Tour"; o site abre direto por
`/demonstracao/entrar/<persona>?tour=<tour>`. "O que ver" tem 28 itens; os novos são "Maquete do prédio", "Trajeto
entre andares" e "Editar medidas e classificar salas".

| Tour | O que mostra da rodada 6 |
|---|---|
| Primeira visita (`primeira-visita`) | "A maquete do prédio" com o trajeto até uma sala |
| Visitante (`visitante`) | "A maquete do prédio" no lugar da planta 2D |
| Estudante (`estudante`) | "Suba até o 1º andar": o trajeto na maquete |
| Equipe de campo (`equipe`) | o rascunho do andar, medidas e uso da sala, salvar e conferir |
| Administração (`admin`) | o editor do andar e "Publicar sem erros" |

## Rodada 5: achar tudo

Pedido do usuário em 08/12/2026: "ser mais abstraída e fácil de entender sem muitas palavras" e "levar em conta todo
tipo de usuário", na demonstração e na página oficial. Notas e números: as notas internas da equipe.

| Onde | O que tem |
|---|---|
| Inicial (`/`) | "Para onde você vai?" (vai para `/ir`), 6 blocos grandes (ícone e rótulo), o mapa embaixo; os filtros ficam em "Camadas" |
| Cabeçalho | Mapa, Ir para uma sala, Mapa 3D, Câmera, Reportar, Mais (Ocorrências abertas, Lugares, Salas agora, Histórias, Banheiros, Estacionamentos, Pesquisa, No campus, Sobre, Dados) e Equipe |
| Celular | barra de abas Mapa, Ir à sala, 3D, Câmera e Mais (com a busca, Reportar e a área da equipe) |
| Câmera (`/camera`) | "Ler o QR da porta" (`/camera/qr`: leitor no navegador onde houver BarcodeDetector e o código impresso, também sem JavaScript), "Ir com a câmera" (`/ar`) e "Guia 3D" (`/camera/guia-3d`, os lugares com guia publicado); no computador, "Funciona no celular", o QR desta página e uma prévia de cada opção. Só o leitor libera a câmera (Permissions-Policy) |
| Selo "Guia 3D" | nos lugares com guia publicado: Lugares, busca, sala, prédio e cartão do prédio no 3D; leva ao guia |
| Mapa 3D | barra Mapa \| Satélite \| Pergaminho (`?fundo=satelite` ou `pergaminho`), 5 camadas à vista e "Mais camadas" |
| Faixa da demonstração | uma linha: "Demonstração · Você: <persona>", Trocar, Tour e O que ver; no celular, "Demonstração · <persona>" e "Opções" |

Tudo o que as rodadas 3 a 5 trouxeram fica a até 2 toques da inicial, com rótulo visível. Listas longas mostram as 10
primeiras linhas e "Mostrar todos (N)" (funciona sem JavaScript, `?todas=1`); nas tabelas da equipe com filtro, o filtro
procura em todas as linhas. Uma tela negada na demonstração diz quem você é e oferece "Trocar usuário".

### Andares, salas divididas e "Ir para uma sala" (agente Salas)

- **Plantas sugeridas, só na demonstração** (`plantas_sugeridas.py`, pelo `demo-preparar`): 64 prédios, 40 com 2
  andares, 1.964 salas dentro do contorno real, corredor, portas, escada e elevador, banheiros em todo andar; as salas
  reais do NURCA no andar delas. Tudo leva o selo "Planta sugerida" e a fonte "Sugestão LASI para demonstração ·
  aguarda o levantamento da equipe". Na equipe, "Começar pela sugestão" cria um rascunho, que nunca é publicado sozinho.
- **`/ir`**: a busca "Para onde você vai?" (número da sala, bloco, curso, laboratório, "banheiro acessível") e
  `/ir/<destino>`: de onde você sai (localização, QR, prédio), um passo por tela no celular com o trecho do mapa ou da
  planta, o andar que troca sozinho, "Sem escadas", "Com câmera", "Ver em 3D" e "Você chegou". "Ir até aqui" é o botão
  principal da sala e do prédio.
- **Plantas fáceis de ler**: cor por uso com legenda, nomes simples ("Sala 5"), em pé no celular, tela cheia com pinça.
  Detalhes e números: as notas internas da equipe.

Conferido para todo tipo de usuário (WCAG 2.2 AA e ABNT NBR 17225:2025): axe sério e crítico 0 nas telas públicas, da
equipe e de produção, nas larguras de 320 a 1366 px; tarefa principal só pelo teclado (`tests/test_descoberta_teclado.py`);
zoom de 200% e 400% sem rolagem lateral; cores forçadas do Windows (bordas, ícones e foco visíveis); movimento reduzido;
um `h1` por tela e campos com rótulo; alvos de toque de 44 px nas ações principais.

## Mapa 3D, ocorrências, vista aérea e guia 3D

Rodada 4 (07 e 08/12/2026). Requisitos XM (mapa 3D, ocorrências e vista aérea), XH (guia 3D e navegação com câmera) e
XN (navegação que ensina) no [CONFORMIDADE.md](CONFORMIDADE.md); operação em [PRODUCAO.md](PRODUCAO.md), seção 13.

### Mapa 3D em camadas

1. Mapa 3D (`/vista`): arraste para girar e use dois dedos para aproximar. Cada prédio sobe um bloco por andar. Os
   andares vêm do OSM (`building:levels` ou a altura), do levantamento em campo ou das plantas publicadas; sem nada
   disso, ficam "estimados" (1 andar, em tom claro).
2. Toque num prédio. A pilha de andares tem "Prédio inteiro", cada andar e "Separar" (os andares se afastam, como numa
   maquete aberta). Escolher um andar tira os de cima e mostra as salas dele, com o nome e o ícone da importância.
   Só as plantas publicadas viram salas; os outros andares dizem "planta não levantada". Banheiros, escadas, rampas,
   elevadores e entradas acessíveis aparecem como marcadores.
3. Camadas (13): prédios, andares, salas, banheiros, acessibilidade, estacionamentos, pesquisa, pontos de serviço, verde
   e água, ocorrências, rotas e caminhos, vista aérea e nomes. O botão de estilo troca o moderno pelo pergaminho; o mini
   mapa mostra o norte. A escolha fica no próprio aparelho.
4. Toque numa sala: o cartão diz o que ela é, a importância, quem usa agora e a próxima turma (NURCA), lugares,
   recursos, acessibilidade, o banheiro mais perto e Como chegar. "Banheiro mais perto" também parte da localização
   do celular. A lista em texto fica em `/banheiros`.
5. "Imagem da maquete" baixa um PNG do campus inteiro em 3D, no estilo da tela (é a imagem de abertura do site).

A importância das salas (aula, laboratório, pesquisa, atendimento, administrativo, apoio, com peso discreta, normal ou
destaque) e os banheiros por andar (masculino, feminino, acessível, família, fraldário) vêm do cadastro da equipe
(Espaços > Banheiros e salas 3D) e das plantas publicadas. Nada é inventado: sem cadastro, o mapa não mostra.

### Ocorrências: reportar e a fila da equipe

1. Ocorrências > "Reportar um problema" (`/ocorrencias/nova`), ou "Reportar problema aqui" na sala que o QR abriu.
   Problemas de estrutura pedem o e-mail da UFAC (`ufac.br` e os subdomínios, como `sou.ufac.br`) confirmado por um link
   de uso único, que vale 30 minutos. Ocorrências de segurança podem ir sem identificação: a tela mostra o protocolo e
   um código de acompanhamento uma vez só.
2. Três toques. **O quê**: estrutura (goteira, infiltração, rachadura, piso, iluminação, elétrica, porta ou janela,
   acessibilidade, banheiro, limpeza, ar-condicionado), segurança (furto ou roubo, pessoa suspeita, briga, assédio, área
   escura) ou outro. **Onde**: localização do celular, ponto no mapa, prédio da lista ou a sala do QR. **Foto**: até 3,
   comprimidas no navegador, com uma frase de até 500 caracteres. O servidor confere o tipo pelo conteúdo e tira os
   metadados (GPS e câmera). O formulário pede para não fotografar rostos nem placas de carro: o que aparece na foto é
   responsabilidade de quem envia.
3. Segurança: antes do formulário, a faixa com 190 (Polícia Militar), 193 (Bombeiros), 192 (SAMU) e 180 (Central de
   Atendimento à Mulher). O app não substitui a ligação. Não achamos canal público da segurança do campus (busca de
   07/12/2026): a tela diz "canal da segurança do campus a confirmar" até alguém preencher `OCORRENCIAS_CANAL_SEGURANCA`.
4. Mapa público: só ocorrências abertas e dentro da validade da categoria (de 1 dia, pessoa suspeita, a 90 dias,
   rachadura), sem texto, sem foto e sem quem reportou. Furto, briga, pessoa suspeita e área escura aparecem como área
   aproximada de cerca de 150 m e só 2 horas depois; assédio nunca aparece no mapa. "Também vi isso" estende a validade;
   três "Já foi resolvido" fecham uma ocorrência de estrutura (a equipe pode reabrir). Até 6 reportes por hora por
   pessoa ou por endereço IP.
5. A equipe trata em Avisos > Ocorrências. Cada mudança de situação vira aviso no app ("Minhas ocorrências") e e-mail
   pela caixa de saída. Retenção (LGPD), contada do fechamento: quem reportou deixa de estar ligado à ocorrência em 30
   dias; as fotos e o texto das ocorrências de segurança saem em 180 dias.

Web Push não foi feito: precisa de chaves VAPID e de criptografia (ECDSA P-256 e aes128gcm) que a biblioteca padrão do
Python não tem. Ficam os avisos no app e o e-mail.

### Vista aérea

A camada "Vista aérea" do mapa 3D mostra uma cena do satélite **CBERS-4A** (câmera WPM, produto fundido de 2 m por
pixel, 06/07/2025), publicada pelo **INPE** no Brazil Data Cube com licença **CC BY 4.0**. A equipe LASI recortou a
cena pelo contorno do campus no OSM e ajustou o contraste. O arquivo (66 KB) fica em `static/mapa3d/`: nada é baixado de
fora e a CSP não muda. Com a camada ligada, o canto do mapa mostra o crédito que a licença pede: "Imagem CBERS-4A/WPM de
06/07/2025 © INPE (CC BY 4.0)". O rodapé do site de demonstração repete o crédito, com o recorte e o contraste da
equipe LASI.

Por que essa imagem (pesquisa de 07/12/2026): o OpenAerialMap não tinha imagem do campus; a Esri World Imagery pede
conta e não deixa guardar a imagem; o Sentinel-2 é livre, mas tem 10 m por pixel. Para mais detalhe, só um voo de drone
(documento de custos, opção fora dos totais).

### Guia 3D pelo QR code (holograma)

1. O QR da porta ou do prédio (`/q/<código>`) abre a sala ou o prédio com "O guia 3D conta a história daqui". Toque em
   "Ver o guia" (`/holograma/<tipo>/<chave>`).
2. Escolha como ver. **Com a câmera**: no Android com ARCore (WebXR), o guia fica no chão, onde você tocar; no iPhone e
   nos outros (AR simplificado), a câmera de trás fica no fundo e o guia, preso pelos sensores; arrastar move e a pinça
   muda o tamanho. **Em 3D sem câmera**: o guia gira com o dedo. **Em texto**: a história e os fatos, sem JavaScript.
3. O guia é um personagem original, desenhado no código (three.js 0.185.0, MIT), com visual de holograma. Ele conta a
   história publicada do lugar: com a gravação de uma pessoa que autorizou (a boca segue o áudio) ou com a voz
   sintética do navegador, que a tela identifica. Legendas sempre. Cartões com fatos reais (turma de agora, andar,
   salas do andar, banheiros, horário, capacidade), cada um com a fonte.
4. Pessoa como holograma (opcional): vídeo com fundo verde, só com a autorização assinada que cobre voz e imagem. O
   verde sai no celular. Revogar a autorização tira o vídeo do ar e do disco. Nada de rosto sintético nem voz clonada.
5. Lugar sem história publicada: "Este lugar ainda não tem história", com Ver o lugar e Como chegar.

A equipe ajusta a história, os fatos e o vídeo em Histórias > Guia 3D; a coordenação publica.

### Navegação com câmera (AR)

No guia com câmera (`/ar`), antes de "Começar", três opções: "Seta 3D e trilha no chão", "O guia anda com você e aponta o
caminho" e "Instruções por voz" (desligada por padrão). Na tela: a seta 3D com o mesmo ângulo da seta 2D, marcas no chão
a cada 2 m até 22 m à frente, "Depois: <próximo passo>", vibração 8 m antes de cada curva e, na chegada, o guia comemora
e oferece "Ouvir a história deste lugar". O botão "AR do celular" só aparece onde há WebXR. A bússola passa por um filtro
de Kalman simples, que tira o tremido sem atrasar as viradas. Se a câmera parar sozinha (outro app pegou a câmera, uma
ligação), o guia liga de novo até 2 vezes e depois segue só com a seta. O passo a passo do guia está em "Guia com câmera
(AR)", mais abaixo.

### Tours da demonstração

No modo demonstração há um tour por ponto de vista (rodada 5, tour.js 1.1): **Primeira visita** (6 telas, sem login:
a busca, os blocos, o 3D com andares, a Câmera, o guia 3D e o custo), **Tour do visitante** (8), **do estudante** (6),
**da administração** (9, com contas, auditoria, operação e e-mails), **da equipe de campo** (6), **de ocupação e IoT**,
**do patrimônio** e **de somente leitura** (5 cada). O primeiro passo de cada persona diz o ponto de vista ("Você é
estudante: ..."); o balão mostra de quem é o tour ("Tour do estudante · 2 de 6") e tem o botão "Ouvir", que lê o passo
com a voz do navegador. No fim, "Veja pelo olhar de outra pessoa" leva a outro tour.

Como fazer cada um: na faixa, "Tour" começa o tour da persona atual (no celular, em "Opções"); `/demonstracao` tem
"Começar o tour" em cada persona; o site abre direto por `/demonstracao/entrar/<persona>?tour=<tour>` (a troca pede
confirmação, com POST e CSRF; a Primeira visita usa a persona visitante). "O que ver" lista o que o mapa quer mostrar
(28 itens desde a rodada 6, agrupados por ponto de vista) e marca o que já foi visto. Testes: `tests/test_tours.py` e
o testador de tours da LASI (1366 e 390 px).

### Ver no celular

Câmera, GPS, bússola e sensores de movimento só funcionam em contexto seguro: HTTPS, ou `localhost` no próprio
computador. Pelo IP do computador com `http://`, o celular abre as telas, mas o guia com câmera, o guia 3D com câmera e
a localização do mapa 3D e do reporte não funcionam.

Para a demonstração (celular na mesma rede Wi-Fi, com as demonstrações da LASI ligadas por `rodar\iniciar_tudo.ps1`):

```
# ferramenta interna de celular da LASI (não vem neste repositório)
# ferramenta interna de celular da LASI (não vem neste repositório)
```

O `-Ligar` liga um proxy HTTPS com certificado feito neste computador (sistema 3.7 em `https://<IP do Wi-Fi>:9037`,
site em `https://<IP do Wi-Fi>:9137`) e abre uma página com os códigos QR. Na primeira vez em cada endereço, o celular
avisa que a conexão não é particular: toque em "Avançado" e "Continuar". O Firewall do Windows pergunta se o Python pode
receber conexões: permita só em redes privadas. Enquanto estiver ligado, qualquer pessoa na mesma rede abre a
demonstração (só dados de teste): desligue ao terminar. Aberto pelo celular, o site troca os links `127.0.0.1` pelo
endereço do proxy. Limite: o Chrome não registra o service worker com certificado aceito à mão, então o PWA não guarda
páginas nesse modo.

Fora da demonstração, o caminho é o de produção: `servir.py` atrás de Caddy ou nginx com HTTPS (PRODUCAO.md, seções 4,
5 e 13).

## Guia com câmera, plantas internas, histórias, placa 3D e patrimônio

### Guia com câmera (AR)

1. No celular, abra Como chegar > Guia com câmera (`/ar`) pelo endereço com HTTPS: câmera, GPS e bússola só funcionam
   em contexto seguro.
2. Escolha o destino (sala, prédio, banheiro ou banheiro acessível; a busca funciona sem JavaScript) e de onde você
   sai: o GPS, ao ar livre, ou o último QR code lido, dentro do prédio. Marque "sem escadas" se precisar.
3. Toque em "Começar". O celular pede a câmera e a localização; no iPhone, também a bússola.
4. A seta sobre a imagem da câmera aponta para o próximo trecho, com a distância e a instrução. Ao ar livre a posição
   vem do GPS. Dentro do prédio a seta é aproximada e se corrige quando você lê o próximo QR code (o Chrome do Android lê
   pela própria tela do guia; no iPhone, leia com o app da câmera e toque em "Continuar o guia").
5. GPS com erro de mais de 30 m: o guia avisa e passa para o modo só bússola, e você toca em "Cheguei aqui" a cada
   passo. Sem câmera, a mesma seta e os passos em texto. Ler o QR da sala de destino marca a chegada.

Nada sai do celular: o servidor recebe só o destino e manda a árvore de caminhos; o aparelho escolhe sozinho de onde sai.

### Plantas internas (editor)

1. Equipe > Plantas > o prédio (só os que têm contorno no OSM) > o andar. O quadro já vem georreferenciado e girado para
   o lado principal do contorno; o andar mais perto aparece em cinza por baixo.
2. Ferramentas: Selecionar (V), Sala retângulo (R), Sala polígono (G), Corredor (C), Porta (P), Entrada (E), Escada (S),
   Rampa (A), Elevador (L), Banheiro (B) e QR code (Q). Funciona com mouse, toque (dois dedos dão zoom) e teclado (as
   setas movem o cursor ou o item escolhido, Enter desenha, Shift+Enter conclui, Esc cancela, Delete apaga, Ctrl+Z e
   Ctrl+Y desfazem e refazem).
3. Ligue cada sala à sala do cadastro, dê o mesmo nome à escada, rampa ou elevador nos andares que ela liga, marque o
   que é acessível e ponha os QR codes onde as placas estão coladas (são as âncoras do guia).
4. Cada salvamento mostra a conferência (andar sem entrada, sala sem porta, escada sem par, sala sem caminho até a
   entrada). Envie para revisão; a coordenação (papel admin) publica ou devolve com nota. As versões ficam no histórico e
   podem voltar como rascunho. Se duas pessoas editam o mesmo andar, a segunda recebe aviso e não sobrescreve.
5. A planta da PREFCAM (PNG, JPEG ou WebP até 2,5 MB) pode ficar por baixo como fundo, só para a equipe e com o termo de
   uso registrado; ela nunca vai ao público. O público vê o desenho da equipe.

### Histórias

1. Equipe > Histórias > Nova: o lugar (prédio, sala ou ponto do mapa) e o título. Escreva o resumo, o texto e as fontes
   (uma por linha: título | endereço | data de acesso).
2. "Gravar ou enviar": grava no navegador (até 20 minutos; o áudio fica no aparelho até tocar em Enviar) ou envia MP3,
   M4A, Ogg ou WebM até 15 MB. Toda gravação tem transcrição. Sem gravação, a página usa a voz sintética do navegador e
   diz isso.
3. "Nova autorização" gera o termo do caso (voz, imagem, texto narrado, nome, dados sensíveis, menor com responsável).
   Imprima em duas vias, colha a assinatura e registre o termo digitalizado; ligue a autorização à gravação e às fotos
   com pessoas. Fotos levam legenda, crédito e licença e perdem os metadados (como o GPS).
4. Envie para revisão; a coordenação publica. A história aparece na página do lugar, no mapa 3D, no topo da página que
   o QR code da porta abre e no guia 3D do lugar.
5. Revogação (pela página da autorização, quando a própria pessoa pede, inclusive pelo formulário público da história):
   tira a história do ar e apaga a gravação e as fotos ligadas. As 3 histórias de fontes públicas entram pelo botão
   "Trazer para a revisão".

### Placa 3D com Braille

Equipe > QR codes > o código > Placa 3D. Escolha o texto (o código ou o nome da sala), o módulo do QR (2, 2,5 ou 3 mm),
a altura das letras (15, 20 ou 25 mm) e os furos. A tela mostra a prévia, os pontos de cada cela Braille, o tamanho, os
triângulos, a massa e o tempo estimados. O `placa.stl` (milímetros) vai para o fatiador do makerspace (projeto 3.5):
troque o filamento na altura de 3,0 mm (topo da base) para o relevo escuro sobre a base clara; PLA em lugar coberto,
PETG onde bate sol ou chuva; camadas de 0,12 a 0,16 mm. Instale ao lado da porta, do lado da maçaneta, com o centro
entre 1,20 m e 1,60 m do piso (NBR 9050). A primeira placa deve ser conferida por quem lê Braille.

### Patrimônio (uso interno)

Para o papel `patrimonio` e o admin. Equipe > Patrimônio: importe o CSV exportado pelo sistema de patrimônio da UFAC
(o app sugere qual coluna é qual e pede a sala do mapa de cada localização do arquivo) ou cadastre os bens. Para
conferir uma sala no celular: abra a sala (ou leia o QR da porta por foto), marque cada bem (encontrado, não encontrado,
estado mudou), registre o que está ali mas é de outra sala e o bem sem cadastro (no Chrome do Android o código de barras
da plaqueta é lido por foto), conclua com o nome de quem conferiu e imprima o relatório com as divergências. Nada disso
vai a página pública, à busca ou aos dados abertos; a página da sala mostra só o resumo escolhido em "Resumo público"
(ex.: "Projetor: sim").

## Rotas a pé

A rota é o caminho mais curto (Dijkstra) num grafo montado com o extrato do OSM:

- as vias que pedestres podem usar (calçadas, caminhos, ruas internas, corredores de estacionamento, avenidas com
  peso maior); vias com `foot=no` ou acesso privado ficam de fora;
- os 12 corredores cobertos, mapeados como área: dá para andar pela borda e por dentro. No OSM um corredor costuma
  terminar num prédio e o seguinte começar do outro lado; o app liga corredores a até 20 m um do outro ou de uma via;
- trechos retos pelas áreas abertas (gramados, pátios, estacionamentos) entre cantos de prédios e nós das vias que
  se enxergam, até 60 m cada, sem atravessar prédio nem lago. São 7.503 trechos entre 790 cantos de prédios e lagos
  e os nós das vias, calculados quando o app recebe o primeiro pedido de rota (cerca de 0,3 s). Sem eles, como quase
  não há calçadas no OSM, ir do Bloco B05 ao A07 (130 m em linha reta) daria mais de 900 m pelas ruas; com eles dá
  161 m.

O que não está mapeado no OSM aparece tracejado no mapa, custa 1,5 vez o comprimento e a tela avisa quantos metros
da rota são assim. A opção "sem escadas" não usa `highway=steps` nem `wheelchair=no`, evita trechos sem pavimento e
dá peso 2 aos trechos tracejados (pode haver degrau ou meio-fio que ninguém mapeou), então prefere os caminhos
mapeados. Hoje não há escada mapeada no campus, então a diferença vem só desse peso. Quem usa a localização do
celular de dentro de um prédio sai pelos cantos desse prédio. A posição do celular vai só no pedido da rota e não
fica salva.

Quando a equipe grava o ponto da porta no levantamento em campo, a rota até uma sala termina na porta, e não no
contorno do prédio.

## Como rodar

No Windows, dê dois cliques em `iniciar.bat`. No Linux ou macOS, rode `sh iniciar.sh`. O script cria o ambiente
Python fora da pasta (Windows: `%LOCALAPPDATA%\LASI\lasi-mapa-campus\venv`; Linux/macOS:
`~/.local/share/lasi/lasi-mapa-campus/venv`), instala as bibliotecas, abre http://127.0.0.1:5037/ no navegador
e liga o app em modo de desenvolvimento.

Na mão:

```
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt     (Linux/macOS: venv/bin/python ...)
venv\Scripts\python app.py                                  (desenvolvimento)
venv\Scripts\python servir.py                               (produção, com waitress; ver PRODUCAO.md)
```

Precisa do Python 3.11 ou mais novo. A pasta já vem com o extrato dos dados públicos (pasta `data/`), então o mapa
funciona na primeira vez, mesmo sem internet. Sem internet, o fundo de tiles do OSM não carrega e o app desenha o
extrato salvo (prédios, vias, lagos e o contorno do campus), com um aviso no mapa.

Rotinas (`python tarefas.py <rotina>`): `backup`, `emails`, `coletar`, `limpeza` (retenção LGPD), `lembretes` (avisos
perto do prazo), `piloto` (série por hora e alerta de contador parado), `indicadores` (histórico mensal), `verificar`
(pré-voo) e `loop` (todas, cada uma no seu intervalo). Detalhes em PRODUCAO.md. O `backup` leva também os arquivos
enviados (fotos, fundos das plantas, gravações, termos, fotos das ocorrências e vídeos do guia 3D), em cópia
incremental, e `gerenciar.py restaurar` devolve banco e arquivos juntos (PRODUCAO.md, seções 11.2 e 13). A `limpeza`
cuida também da retenção das ocorrências.

Testes (433, com pytest, 21 deles no navegador): `python -B -m pytest -p no:cacheprovider` (o `pytest.ini` já põe `-q`). Cobrem a leitura do PDF do NURCA e das páginas da
UFAC, o processamento do OSM e do mapa oficial, a junção das fontes, a busca, o grafo e as rotas, o cadastro, os QR
codes, os avisos, os indicadores, as contas e permissões, o bloqueio, a auditoria, a caixa de e-mails, backup e
restauração, a migração do banco da fase 1, `/saude`, cabeçalhos, limites, o pré-voo, as rotinas, a ocupação planejada,
o piloto, o levantamento em campo, os registros, a lista de exclusões, a contagem de acessos e o PWA; da expansão, a
vista e os coletores novos, os pontos da equipe, as plantas, as rotas por dentro, o guia com câmera (câmera falsa,
GPS fixo e bússola sintética), as histórias e autorizações, o STL e o Braille da placa, o patrimônio, a navegação do
cabeçalho e o backup dos arquivos enviados; da passada de interface, o modo demonstração (19 testes em
`tests/test_demonstracao.py`), as salas antes do prédio na busca, a página 404 com busca, a ordenação das tabelas e o
mapa por baixo do cabeçalho e da folha do celular; da rodada 4, o mapa 3D (andares, salas, banheiros, banheiro mais
perto, camadas e, no Edge, o canvas, a pilha de andares, a vista aérea com o crédito e o PNG da maquete), as
ocorrências (validação, link de uso único, fotos, limite por hora, caminho anônimo, privacidade da camada pública, fila,
caixa de saída, retenção, cabeçalhos, pastas fora do Git e da imagem, nada abaixo de `/ocorrencias/` no cache do PWA e
o reporte em 3 toques no celular), o guia 3D e a navegação com câmera (câmera falsa, sensores sintéticos, vídeo com
fundo verde, filtro de Kalman, a câmera que para sozinha e volta), os tours e o cabeçalho novo.
No fim da suíte, `tests/conftest.py` confere que o `data/mapa.db` do pacote não mudou (hash SHA-256). O teste ponta a
ponta (`tests/test_e2e.py`) sobe `servir.py` em produção numa porta livre e usa o Microsoft Edge pelo Playwright
(`pip install playwright`; pula sem o Edge).

## Modo demonstração e troca de usuário

Para mostrar o app sem dados reais: dê dois cliques em `demonstrar.bat` (Linux e macOS: `sh demonstrar.sh`). O script
usa o mesmo ambiente Python do `iniciar.bat`, prepara o banco da demonstração e abre
http://127.0.0.1:5037/demonstracao. Para recomeçar do zero: `demonstrar.bat --novo`.

- **Banco e pasta próprios**: `data/demonstracao.db` (cópia do banco do pacote, migrada) e `data/demonstracao/`
  (extratos copiados, arquivos enviados, backups, logs e e-mails), os dois fora do Git e da imagem Docker. O
  `data/mapa.db` do pacote nunca muda.
- **Personas**, uma por papel, mais o visitante e o estudante: Administração (`admin`), Equipe de campo (`equipe`),
  Ocupação e IoT (`ocupacao`), Patrimônio (`patrimonio`), Somente leitura (`leitura`), Visitante (sem conta) e Estudante
  (rodada 4: quem reporta ocorrências, sem conta da equipe). Nome "Demonstração · <papel>", e-mail
  `<papel>@demonstracao.example.org` (domínio reservado, RFC 2606) e senha aleatória que ninguém conhece: só se entra
  trocando de usuário. Cada persona tem o seu tour (seção "Tours da demonstração").
- **Trocar usuário**: menu no alto de toda página, com o papel e uma linha do que cada um pode fazer. Um clique (POST com
  CSRF) abre uma sessão nova com aquela persona, grava "troca de usuário (demonstração)" na auditoria e leva à tela
  inicial dela. A faixa "Demonstração: usuários e dados de teste. Nada aqui é real." aparece em toda página. A
  Administração vê também "Recomeçar demonstração", que copia de novo o banco do pacote e refaz os dados de teste.
- **Dados de teste** em todos os estados de cada fluxo (QR codes gerados, instalados e danificados; salas conferidas;
  plantas em rascunho, em revisão e publicadas no Bloco A07, com desenho fictício; histórias; bens e conferências;
  avisos; pontos; um estacionamento contado; da rodada 4, 4 banheiros, 4 salas com importância, 7 ocorrências em todas
  as situações e 2 guias 3D, um com a gravação de teste), sempre com "Demonstração LASI" no nome. O vídeo de pessoa da
  demonstração é uma figura de formas sobre fundo verde, não uma pessoa. Os dados públicos (OSM, NURCA,
  PROPPI, mapa oficial) continuam os reais. Rodar `python gerenciar.py demo-preparar` de novo não duplica nada.
- **Barreiras**: só com `AMBIENTE=demonstracao`; o app não sobe se o banco for o do pacote; `HOST` fora do computador
  exige `DEMO_PUBLICA=1`; fora desse modo as rotas da troca respondem 404; `tarefas.py verificar` mostra AVISO; os
  e-mails ficam na caixa de saída e a coleta pelo botão fica desligada. Em produção, uma conta de teste no banco é
  ERRO. Servidor público de demonstração: PRODUCAO.md, seção 12.

Em desenvolvimento (`iniciar.bat`), sem nenhuma conta, a área da equipe continua abrindo com a faixa "Modo local sem
contas", como antes.

## Como atualizar os dados

```
python coletar.py              (tudo)
python coletar.py osm          (só uma parte: osm, ufac, oficial, osm_extra ou proppi)
python coletar.py --mapa-oficial pagina-salva.html
```

Ou pelo botão "Atualizar dados" na área da equipe. A coleta espera 1,1 s entre pedidos aos sites da UFAC, respeita o
robots.txt de cada site, usa o User-Agent `LASI-UFAC-MVP/1.0 (+https://github.com/ligaacademicasiufac)`, tem tempo
limite em todo pedido, guarda as respostas em `data/cache/` por 12 horas e, se uma fonte falhar, mantém o arquivo
anterior. Quando o NURCA publicar a distribuição do próximo semestre, a coleta pega o link mais recente do
Calendário Acadêmico. Se o formato do PDF mudar, as linhas que o leitor não entendeu aparecem como aviso no registro.

Se a distribuição nova mudar o nome de um bloco, as salas desse bloco ganham chaves novas. Os QR codes já colados
continuam valendo porque levam o endereço curto `/q/Q0001`: na página do QR, a equipe aponta para a sala nova.

Arquivos da pasta `data/`:

| Arquivo | O que é |
|---|---|
| `osm_campus.json` | extrato processado do OpenStreetMap |
| `ufac_espacos.json` | NURCA, coordenações, centros e comunicado da Reitoria |
| `mapa_oficial.json` | pontos do mapa oficial (cópia do Internet Archive ou página importada pela equipe) |
| `coleta.json` | situação da última coleta de cada fonte |
| `osm_extra.json` | extrato do OSM de tudo dentro do campus (pacote A): prédios com todas as etiquetas, verde, água, esporte, vias, estacionamentos e pontos |
| `proppi_laboratorios.json` | laboratórios multiusuário da PROPPI (pacote A), sem nomes nem telefones |
| `historias_fontes.json` | 3 histórias escritas pela equipe a partir de fontes públicas citadas (pacote C), para a coordenação publicar |
| `uploads/`, `plantas_fundo/`, `acervo/` | arquivos enviados pela equipe (fotos dos pontos, fundos das plantas, gravações, fotos e termos das histórias, fotos dos bens; vídeos de pessoa do guia 3D em `uploads/holograma/`); entram no backup; fora do Git e da imagem Docker |
| `ocorrencias/` | fotos das ocorrências enviadas por estudantes e servidores (rodada 4); entram no backup; fora do Git e da imagem Docker; saem 180 dias depois do fechamento |
| `mapa.db` | banco SQLite do uso real (vai vazio; fora do Git) |
| `.secret_key` | chave de sessão criada na primeira execução quando não há `SECRET_KEY` (fora do Git) |
| `cache/` | respostas baixadas pela coleta, criada quando a coleta roda (fora do Git) |
| `backups/` | cópias do banco, listas `.arquivos.json` e a pasta `arquivos/` com as cópias dos arquivos enviados (fora do Git) |

## Como publicar num servidor

Veja [PRODUCAO.md](PRODUCAO.md): Docker Compose com Caddy (HTTPS automático), Linux com systemd e Caddy ou nginx, ou
Windows Server com o Agendador de Tarefas; primeira conta, DNS e HTTPS, rotina de backups, monitoramento de `/saude`,
retenção (LGPD), resposta a incidente, checklist de go-live e as medições de memória, latência e disco.

## Variáveis de ambiente

A lista completa, com comentários, está em [.env.example](../.env.example). As principais:

| Variável | Para que serve | Padrão |
|---|---|---|
| `AMBIENTE` | `desenvolvimento`, `producao` (login sempre obrigatório e pré-voo que impede subir com ERRO) ou `demonstracao` (só pelo `demonstrar.bat`; nunca em produção) | `desenvolvimento` |
| `DEMO_PUBLICA` | só no modo demonstração: `1` permite `HOST` fora do computador, para um servidor público de demonstração numa máquina separada (PRODUCAO.md, seção 12) | `0` |
| `HOST`, `PORT` | endereço e porta | `127.0.0.1`, `5037` |
| `SECRET_KEY` | assina o cookie de sessão; obrigatória em produção | gerada em `data/.secret_key` (só desenvolvimento) |
| `BASE_URL` | endereço público com https (vai nos QR codes e nos e-mails); obrigatório em produção | endereço atual |
| `TRUST_PROXY`, `COOKIE_SECURE` | proxy reverso na frente; cookie só em HTTPS e HSTS | `0`; `COOKIE_SECURE=1` em produção |
| `EMAIL_MODO`, `SMTP_*`, `EMAIL_EQUIPE` | caixa de saída: `arquivo`, `smtp` ou `desligado` | `arquivo` (desenvolvimento), `smtp` (produção) |
| `BACKUP_DIR`, `BACKUP_MANTER_DIAS`, `LOG_DIR`, `LOG_NIVEL` | backups e logs | `data/backups`, 14, `data/logs`, `INFO` |
| `WAITRESS_THREADS` | threads do servidor de produção | 8 |
| `*_RETENCAO_DIAS`, `AVISO_CONTATO_DIAS`, `OCUPACAO_BRUTA_DIAS`, `LOGIN_FALHAS_DIAS` | retenção por tipo de dado | ver `.env.example` |
| `TILE_URL`, `TILE_DIR` | fundo do mapa; `off` desliga; `/tiles/{z}/{x}/{y}.png` com `TILE_DIR` serve tiles próprios | tiles públicos do OSM |
| `SENSOR_OFFLINE_MIN` | minutos sem leitura até o alerta do contador do piloto | 30 |
| `DATA_DIR`, `DB_PATH`, `OVERPASS_URL` | pasta dos dados (também a dos arquivos enviados), banco e instância da Overpass | `data/`, `data/mapa.db`, VK Maps e Private.coffee |
| `ORTOFOTO_URL`, `ORTOFOTO_ATRIBUICAO` | foto aérea opcional por tiles (modelo XYZ e crédito), além da vista aérea CBERS-4A que já vem no app; vazio desliga | desligada |
| `OCORRENCIAS_DOMINIOS` | domínios aceitos no e-mail de quem reporta (vale também para os subdomínios) | `ufac.br` |
| `OCORRENCIAS_CANAL_SEGURANCA` | canal da segurança do campus mostrado na faixa de emergência; vazio mostra "a confirmar" | vazio |
| `OCORRENCIAS_ANONIMIZAR_DIAS`, `OCORRENCIAS_FOTOS_DIAS`, `OCORRENCIAS_TEXTO_SEGURANCA_DIAS`, `OCORRENCIAS_RELATOR_DIAS` | retenção das ocorrências, em dias: as três primeiras contam do fechamento; a última, do último uso do e-mail de quem reporta sem ocorrência aberta (PRODUCAO.md, seção 13) | 30, 180, 180, 180 |

O app lê um arquivo `.env` simples na pasta, se existir. Variável definida no sistema vale mais que o `.env`.

## Segurança e privacidade

- Servidor em 127.0.0.1 por padrão, atrás de um proxy com HTTPS em produção. Contas individuais com papéis; senhas com
  hash (Werkzeug); sessão nova a cada login, 8 horas no máximo; bloqueio depois de 5 erros; auditoria de entradas,
  mudanças, exportações, configurações e contas, com IP truncado.
- Token CSRF em todo POST; SQL com parâmetros; Jinja com autoescape; CSP sem `unsafe-inline` (só scripts e estilos do
  próprio site; imagens também da origem dos tiles), nosniff, Referrer-Policy, Permissions-Policy (localização só onde é
  usada), COOP e HSTS; limites por IP no login, nos avisos, nos links de senha e nas rotas (página 429).
- "Informar erro" pede o mínimo: o texto (sem e-mails, telefones ou CPF), o lugar e um e-mail opcional, usado só para a
  confirmação e a resposta e apagado quando o aviso é encerrado (ou em 90 dias). As páginas públicas nunca mostram
  e-mail nem telefone.
- Contagem de acessos (K5) e leituras de QR code são só números por dia: sem cookie de contagem, sem IP, sem aparelho.
  A localização do celular na rota não é guardada; no levantamento em campo, só o ponto da porta.
- Piloto: nada antes do RIPD aprovado; contagem agregada; identificadores recusados; público vê só a faixa; brutas por
  90 dias.
- Espaços restritos e lugares da lista de exclusões saem do mapa, da busca, das rotas e dos arquivos abertos.
- Leaflet, MapLibre GL JS (build CSP, sem `blob:` nem `unsafe-eval`) e as fontes estão em `static/`, e os ícones são
  desenhados pelo próprio app (`icones.py`); nada vem de CDN.
- Expansão: câmera e sensores de movimento só no guia (`/ar`); microfone só no gravador das histórias; localização
  também no guia e no formulário de ponto da equipe; `media-src 'self' blob:` só onde há áudio ou câmera. Câmera,
  posição e QR lido ficam no celular: o servidor recebe só o destino do guia.
- Arquivos enviados (fotos, fundos de planta, gravações, termos) conferidos pelo conteúdo e pelo tamanho, guardados fora
  de `static/` com nome aleatório, sem os metadados das fotos (GPS), servidos com o tipo gravado, `nosniff` e CSP
  `sandbox`, nunca executados; entram no backup e ficam fora do Git e da imagem Docker.
- Voz e foto de pessoa só com autorização por escrito (Código Civil, art. 20; LGPD, arts. 7º, 8º, 11 e 14; Lei nº
  9.610/1998 para o texto narrado); a revogação tira a história do ar e apaga os arquivos ligados.
- Patrimônio é interno: nunca em página pública, na busca, no mapa ou nos dados abertos; a sala mostra só o resumo de
  recursos que a equipe escolher.
- A planta da PREFCAM entra só como fundo do editor, para a equipe, com o termo de uso registrado; a planta pública é o
  desenho esquemático da equipe, publicado pela coordenação. Sala restrita não aparece nem é passagem do guia.
- Ocorrências (rodada 4): o público nunca vê texto, foto nem quem reportou; segurança só como área aproximada, 2 horas
  depois, e assédio nunca no mapa; detalhes de segurança só para a administração; e-mails, telefones e CPF recusados no
  texto; fotos sem metadados, em `data/ocorrencias/` (fora de `static/`, do Git e da imagem Docker), servidas só para
  quem reportou e para a equipe, com `default-src 'none'; img-src 'self'; sandbox` e `no-store`; tudo abaixo de
  `/ocorrencias/` fica fora do cache do PWA; retenção automática na rotina `limpeza`.
- Guia 3D: câmera e sensores só no guia 3D e no `/ar`; microfone continua só no gravador; sem `unsafe-eval` nem `blob:`
  (o three.js não precisa); câmera, sensores e posição ficam no celular. Vídeo de pessoa só com autorização assinada
  (voz e imagem), conferido pelo conteúdo (H.264, VP9 ou AV1; até 30 MB e 3 minutos), servido com `sandbox`, `nosniff`
  e `Cross-Origin-Resource-Policy: same-origin`, fora do cache do PWA, e apagado na revogação.

## Limites conhecidos

- As rotas dependem do OSM: dentro do campus há 3 caminhos de pedestres, 0 escadas e 0 entradas mapeadas. Os trechos
  por área aberta são retas calculadas pelos contornos dos prédios. Por isso aparecem tracejados e com aviso.
- 13 dos 19 blocos do NURCA não têm prédio no mapa, entre eles o Bloco 75 e o Bloco do CCJSA, onde Engenharia Civil e
  Engenharia Elétrica têm aula; a coordenação de Engenharia Elétrica (Bloco D02) também não. O levantamento em campo
  resolve; enquanto isso ficam marcados "a conferir".
- A ocupação planejada vem da distribuição do NURCA por turno: a sala conta como reservada no turno inteiro. A grade de
  horários em CSV (quando o NURCA/PROGRAD enviar) dá o horário exato. Não há integração direta com o SIGAA.
- Capacidade, recursos e acessibilidade das salas só existem depois da visita da equipe (K2 começa em 0%).
- O piloto em tempo real está pronto para receber dados, mas não há contador instalado nem RIPD aprovado: as páginas
  mostram "aguardando sensor". A rede separada para IoT e a exportação de Wi-Fi dependem do NTI.
- Os tiles públicos do OpenStreetMap servem para pouco tráfego; para o lançamento, use tiles próprios (`TILE_DIR`) ou do
  NTI. O doc 10 sugere PMTiles; o app usa Leaflet com tiles raster (alternativa prevista no doc).
- O doc 10 prevê PostGIS na Fase 2; este MVP usa SQLite, que comporta com folga o volume medido (PRODUCAO.md, seção 9).
- Login institucional (LDAP/SSO do NTI) ainda não existe: contas próprias, com o ponto de troca em `contas.autenticar()`.
- Campus Floresta e a API para o Portal 3.4 são da Fase 3 (2028).
- Expansão: nenhuma planta interna foi levantada ainda (as telas usam um desenho de demonstração); 117 dos 119 prédios
  têm altura estimada; o OSM do campus não tem vagas, entradas nem rampas; os 6 laboratórios da PROPPI no campus estão
  "a conferir".
- O guia dentro do prédio é aproximado: a posição vem do último QR code lido e a direção, da bússola (sem Wi-Fi, beacons
  nem contagem de passos; o doc 01 deixa o posicionamento indoor para depois de 2027). Ler o QR dentro do guia só no
  Chrome do Android. O guia e o gravador foram testados no Edge com câmera e microfone falsos; falta testar em celulares
  reais.
- A voz sintética depende das vozes instaladas no celular (o Edge sem interface não tem nenhuma). O Braille segue a
  tabela da Grafia Braille, mas o PDF do MEC baixado veio incompleto: a primeira placa precisa da conferência de quem lê
  Braille; as medidas foram conferidas no texto de 2015 da NBR 9050.
- Patrimônio: só a importação do CSV do sistema da UFAC (o formato real ainda não foi visto); o código de barras da
  plaqueta é lido por foto só no Chrome do Android.
- Fotos não são recodificadas (o servidor não tem Pillow): os metadados saem pela estrutura do arquivo.
- MapLibre GL JS 5.24.1 é da série 5; a série 6 não tem mais o build CSP.
- Rodada 4: banheiros, importância das salas e plantas começam vazios, então o mapa 3D real mostra só prédios e andares
  até a equipe cadastrar; a vista aérea tem 2 m por pixel (dá para ver prédios e áreas, não detalhes); o canal público da
  segurança do campus não foi achado ("a confirmar"); não há Web Push; o AR do celular (WebXR) e o AR simplificado foram
  testados só no Edge com câmera e sensores falsos (o Edge de teste não tem WebXR); no AR simplificado o guia fica preso
  pela orientação, não pela posição, e não fica atrás de objetos reais; o iPhone não vibra (o Safari não tem
  `navigator.vibrate`).

## Próximos passos

1. Fazer o levantamento em campo das 14 salas do CCET e das 4 coordenações; confirmar as 6 ligações automáticas e
   localizar o Bloco 75, o Bloco do CCJSA e o Bloco D02.
2. Registrar a aprovação do dicionário pela PREFCAM e a autorização dos QR codes; gerar e instalar os 30 QR codes do
   CCET (meta de 30/04/2027).
3. Pedir à PREFCAM a lista oficial de blocos (importar em Dados para o K1 de verdade) e ao NURCA/PROGRAD a grade de
   horários em CSV (modelo em Ocupação).
4. Subdomínio e VM com o NTI; `BASE_URL` antes de imprimir; SMTP institucional; tiles próprios para o lançamento.
5. Mapathon #MapaUFAC: calçadas, passagens entre os corredores, entradas, escadas, rampas e a etiqueta `ref` com o
   código de cada bloco. O próximo `python coletar.py osm` traz tudo para cá.
6. Fase 2: RIPD e FAQ do piloto aprovados, contador instalado no espaço escolhido com o NTI, reunião com PREFCAM e
   PROGRAD usando o painel (K9).
7. Expansão: levantar e publicar as plantas dos prédios com salas do CCET (começar pelo A07), com a revisão de
   segurança da PREFCAM; colar QR codes também nos cruzamentos, escadas e elevadores para o guia se corrigir.
8. Contar as vagas dos 14 estacionamentos e conferir os 6 laboratórios da PROPPI no levantamento; corrigir no OSM os 10
   estacionamentos chamados "Parking X".
9. Conferir e publicar as 3 histórias de fontes públicas; gravar as primeiras histórias com o termo assinado.
10. Imprimir a primeira placa 3D no makerspace (projeto 3.5) e conferir o Braille com o NAI ou o projeto 3.2 antes das
    outras.
11. Pedir ao setor de patrimônio o CSV do sistema e dar o papel `patrimonio` a quem vai conferir as salas.
12. Testar o guia com câmera, o guia 3D (Android com ARCore e iPhone), o reporte com foto e o gravador em celulares
    reais, pelo endereço com HTTPS, com o projeto 3.2.
13. Rodada 4: cadastrar os banheiros por andar e a importância das salas no levantamento; confirmar com a segurança do
    campus o canal oficial e preencher `OCORRENCIAS_CANAL_SEGURANCA`; combinar com a PREFCAM, a segurança, o NTI e a
    limpeza quem trata cada categoria e o prazo; publicar o guia 3D dos lugares com história publicada.

## Estrutura

```
app.py            cria o app Flask (configuração, segurança, filtros, páginas de erro) e o servidor de desenvolvimento
servir.py         servidor de produção (waitress), com pré-voo
tarefas.py        rotinas agendadas (backup, emails, coletar, limpeza, lembretes, piloto, indicadores, verificar, loop)
gerenciar.py      contas, migrações e restauração de backup
publico.py        páginas públicas, QR curto, arquivos abertos, dicionário, PWA (/sw.js, /offline), /saude e tiles próprios
equipe.py         área da equipe (painel, salas, blocos, QR codes, avisos, dados, configurações)
levantamento.py   levantamento em campo no celular
ocupacao.py       ocupação planejada (NURCA, grade CSV, taxas, mapa de calor) e piloto (contadores, leituras, faixas, K10)
ocupacao_rotas.py telas e API da ocupação e do piloto
registros.py      aprovações, K8, K9, K11, K12, exclusões, rotas conferidas e indicadores
indicadores.py    K1 a K12 do doc 09 e histórico mensal
acesso.py, admin.py, contas.py, auditoria.py, emails.py, uso.py    login, administração, contas, auditoria, e-mails, K5
operacao.py, rotinas.py, migracoes.py, logs.py                     pré-voo, /saude, backup, rotinas, migrações, logs
base.py           junta os extratos de data/ (locais, códigos, blocos do NURCA, mapa em GeoJSON, grafo das rotas)
cadastro.py       cadastro da equipe sobre os dados públicos, QR codes, avisos e indicadores K2 a K7
rotas.py          grafo de caminhos, áreas abertas e rota mais curta (Dijkstra), com opção sem escadas
busca.py, texto.py, geo.py   busca sem acento, comparação de nomes e geometria
coletar.py        coleta (linha de comando e botão da equipe); coleta/ tem um módulo por fonte
db.py, migracoes/ banco SQLite e migrações (0001 é o schema da fase 1)
config.py, seguranca.py, tarefa.py, qr.py, icones.py
vista.py, pontos.py   pacote A: vista do campus (MapLibre), estacionamentos, pesquisa, "No campus" e pontos da equipe
coleta/osm_extra.py, coleta/proppi.py   pacote A: extrato do OSM dentro do campus e laboratórios da PROPPI
interior.py, interior_equipe.py, interior_grafo.py, ar.py   pacote B: plantas, editor, rotas por dentro e guia com câmera
historias.py, placa3d.py, braille.py, patrimonio.py   pacote C: histórias, placa 3D (STL com Braille) e patrimônio
demonstracao.py   modo demonstração: personas, troca de usuário, dados de teste e barreiras (demonstrar.bat, demonstrar.sh)
mapa3d.py         rodada 4: mapa 3D em camadas (andares, salas, banheiros, importância das salas, vista aérea, cartão da sala)
ocorrencias.py    rodada 4: ocorrências (reporte, link de uso único, camada pública, fila da equipe, e-mails, retenção)
holograma.py      rodada 4: guia 3D pelo QR code (fatos, vídeo de pessoa, publicação) e camada 3D do guia com câmera
mapa3d_navegacao.py   rodada 4: tours por persona, lista "O que dá para ver" e ajuda "?" das telas da equipe
static/js/mapa3d.js, ocorrencia_*.js, holograma*.js, ar_nav*.js   telas da rodada 4; static/vendor/three/ (three.js
                  0.185.0), static/tour/ (tours), static/mapa3d/ (vista aérea CBERS-4A); migrações 0008 e 0009
static/css/interface.css, static/js/app.js   componentes da passada de interface (menu do celular, avisos flutuantes,
                  diálogo, tabelas com filtro e ordenação, folha do celular, páginas de erro)
deploy/           Dockerfile, docker-compose.yml, Caddyfile, nginx.conf, systemd/, windows/instalar.ps1
templates/, static/ (css, fontes, js, ícones do PWA, Leaflet 1.9.4, MapLibre GL JS 5.24.1, three.js 0.185.0), data/, tests/
```

Licenças: código MIT; dados do OpenStreetMap ODbL 1.0; imagem CBERS-4A © INPE, CC BY 4.0; componentes de terceiros em
`static/LICENCAS.txt`.

## Custos e site de demonstração

- Documento de custos: [custos/CUSTOS.md](../custos/CUSTOS.md), também em PDF ([custos/CUSTOS.pdf](../custos/CUSTOS.pdf)). A
  planilha de planejamento, com fórmulas, é [custos/planilha_custos.xlsx](../custos/planilha_custos.xlsx) (mude os valores
  na aba Premissas); as referências do projeto, com o trecho literal de cada fonte, estão em `custos/fontes_projeto.json`.
- Cenário Recomendado (2027): **R$ 16.209,61 no primeiro ano** (R$ 3.102,92 de implantação e R$ 13.106,69 por ano, dos
  quais R$ 8.400,00 são a bolsa PIBIT). A expansão de 05/12/2026 entra com filamento e energia das placas 3D com
  Braille (regra de custo por impressão do makerspace, projeto 3.5) e o volume e a cópia dos arquivos enviados. A
  rodada 4 passou o espaço dos arquivos enviados de 1 para 2 GiB (fotos das ocorrências e vídeos do guia 3D: R$ 1,20 a
  mais no ano), pôs a imagem CBERS-4A com custo zero e deixou o fundo verde para gravar a pessoa do guia 3D como opção,
  fora dos totais. Escala (2028): R$ 26.132,55.
  A foto aérea do campus fica como opção, fora dos totais: aerolevantamento contratado (R$ 6.154,35), drone próprio
  (R$ 13.337,00) ou um parceiro que já tem drone (R$ 0). Celulares e tablets não entram: o guia com câmera roda no
  celular de quem visita, e o editor de plantas, o gravador e a conferência do patrimônio, nos celulares da equipe.
- Site de demonstração: abra `site/index.html` no navegador (não precisa de servidor). Para publicar, suba a pasta
  `site/` no GitHub Pages ou em qualquer hospedagem de arquivos estáticos. A versão 3 (08/12/2026) segue a trilha de 6
  passos (Entenda, Veja funcionando, Experimente, Por dentro, É real?, Custos e adoção), com glossário, a maquete
  ilustrada como imagem de abertura, os vídeos do mapa 3D com as ocorrências e do guia 3D com a navegação, as telas
  dos dois pacotes da rodada 4 e os botões que abrem a demonstração no tour de cada persona; o conteúdo fica em
  `site/_fonte/conteudo.json`.
- Para refazer depois de mudar um preço: `python custos/_fonte/gerar_custos.py` (planilha, `custos/resumo.json` e
  CUSTOS.md) e depois `python site/_fonte/gerar_site.py --pdf` (CUSTOS.pdf e as páginas do site). A verificação por
  amostragem da fase 2B está em `site/_fonte/verificacao_amostra.md`.
