# Mapa do Campus em produção

Guia de operação do MVP 3.7 da LASI/UFAC ("Mapeamento Inteligente do Campus"), versão 2.0.0, revisão de 05/12/2026,
com a expansão de 05 e 06/12/2026 (vista 3D, plantas internas e guia com câmera, histórias, placa 3D e patrimônio):
o que ela muda na operação está na seção 11. O modo demonstração (06 e 07/12/2026), que nunca vai para produção, e o
servidor público de demonstração estão na seção 12.
Os arquivos de `deploy/` (Docker, Caddy, nginx, systemd e o script do Windows) **não foram executados nesta máquina**:
ela não tem Docker nem Linux. Foram escritos contra os comandos que existem no código e conferidos à mão; o script do
Windows teve a sintaxe conferida pelo parser do PowerShell. O servidor de produção (`servir.py`), as rotinas
(`tarefas.py`) e a linha de comando (`gerenciar.py`) foram executados e medidos aqui, no Windows 11.

## 1. Arquitetura

```mermaid
flowchart LR
  N[Navegador e celular<br/>PWA, QR codes nas portas] -- HTTPS --> P[Proxy HTTPS<br/>Caddy ou nginx do NTI]
  P -- HTTP 127.0.0.1:5037 --> A[App Flask no waitress<br/>servir.py]
  N -- tiles do mapa --> T[Tiles: OpenStreetMap<br/>ou TILE_DIR/servidor do NTI]
  S[Contador do piloto<br/>ESP32 ou exportação do NTI] -- HTTPS POST com token --> P
  A <--> D[(SQLite data/mapa.db<br/>cadastro, contas, ocupação)]
  A <--> F[(Arquivos enviados<br/>uploads, plantas_fundo, acervo)]
  A --> J[Extratos públicos<br/>data/*.json]
  R[Rotinas<br/>tarefas.py loop ou timer] <--> D
  R --> B[(Backups<br/>banco e arquivos, data/backups)]
  F --> B
  R -- SMTP --> M[Servidor de e-mail<br/>institucional]
  R -- coleta semanal --> O[Overpass API<br/>OpenStreetMap]
  R -- coleta semanal, 1 pedido/s --> U[www.ufac.br<br/>NURCA, cursos, comunicado]
  R -- coleta semanal --> W[Internet Archive<br/>cópia do mapa oficial]
  R --> J
```

- O app nunca envia e-mail nem coleta dados dentro do pedido HTTP: grava na caixa de saída (`emails`) e as rotinas
  enviam. A coleta pelo botão "Atualizar dados" roda numa thread do próprio app, uma de cada vez.
- O navegador só busca fora do app os tiles do mapa (CSP `img-src` libera apenas a origem de `TILE_URL`). A vista 3D
  (MapLibre, guardada em `static/vendor/maplibre`) não busca nada fora; com `ORTOFOTO_URL`, a origem da foto aérea
  entra só nas páginas da vista. Câmera, GPS, bússola e microfone ficam no aparelho (seção 11).
- `sistemas.ufac.br` (mapa oficial) não é acessado: o robots.txt dele proíbe robôs. A equipe pode importar a página
  salva no navegador.

## 2. Componentes, portas e arquivos

| Componente | Comando | Porta / caminho |
|---|---|---|
| Servidor web (waitress, 8 threads) | `python servir.py` | 127.0.0.1:5037 (`HOST`, `PORT`) |
| Rotinas | `python tarefas.py loop` (Docker, Windows) ou timer do systemd com `tarefas.py loop --ciclos 1` a cada minuto | sem porta |
| Linha de comando | `python gerenciar.py ...` (contas, migrar, restaurar) | sem porta |
| Proxy HTTPS | Caddy (`deploy/Caddyfile`) ou nginx (`deploy/nginx.conf`) | 80 e 443 |
| Banco | SQLite | `data/mapa.db` |
| Migrações | `migracoes/0001..0009_*.sql` (0008 guia 3D e 0009 mapa 3D e ocorrências, rodada 4), aplicadas ao subir e por `gerenciar.py migrar` | tabela `schema_migrations` |
| Extratos públicos | `coletar.py` / rotina `coletar` | `data/osm_campus.json`, `data/ufac_espacos.json`, `data/mapa_oficial.json`, `data/osm_extra.json`, `data/proppi_laboratorios.json`, `data/coleta.json`; `data/historias_fontes.json` (histórias de fontes públicas, escrito pela equipe) |
| Backups | rotina `backup` | `data/backups/mapa-AAAAMMDD-HHMMSS.db`, a lista `mapa-AAAAMMDD-HHMMSS.arquivos.json` e as cópias dos arquivos em `data/backups/arquivos/` (`BACKUP_DIR`) |
| Arquivos enviados | telas da equipe (pontos, plantas, histórias, patrimônio, guia 3D) e o reporte de ocorrências | `data/uploads/pontos/`, `data/uploads/holograma/`, `data/plantas_fundo/`, `data/acervo/historias`, `termos`, `patrimonio` e `tmp`, `data/ocorrencias/` (seções 11.2 e 13.1) |
| Logs | rotação 5 MB x 5 | `data/logs/app.log` (`LOG_DIR`) e saída padrão |
| E-mails em arquivo (modo `arquivo`) | rotina `emails` | `data/outbox/*.eml` (`EMAIL_DIR`) |
| Saúde | `GET /saude` | JSON público, 200 (ok/degradado) ou 503 (erro) |
| Ingestão do piloto | `POST /api/ocupacao/leituras` | cabeçalho `Authorization: Bearer <token do contador>` |
| Modo demonstração (nunca em produção) | `demonstrar.bat`, `sh demonstrar.sh` ou `gerenciar.py demo-preparar` | `data/demonstracao.db` e `data/demonstracao/` (seção 12) |

Rotinas e intervalos no `loop` (`rotinas.INTERVALOS_MIN`): `emails` 1 min, `piloto` 5 min, `verificar` 6 h,
`backup`, `limpeza`, `lembretes` e `indicadores` 1 vez por dia, `coletar` 1 vez por semana. Cada execução fica em
`tarefas_execucoes` e aparece em `/equipe/operacao`.

## 3. Requisitos do servidor

Pelas medições da seção 9 (processo do app com 81 MB depois de 1.250 pedidos; rotas mais pesadas com 145 a 160 ms no
p95 com 10 pedidos simultâneos; banco que cresce menos de 15 MB por ano):

| Item | Mínimo | Recomendado |
|---|---|---|
| CPU | 1 vCPU | 1 vCPU (2 se dividir a VM com o Portal 3.4) |
| Memória | 1 GB (app ~81 MB + rotinas ~75 MB + proxy + sistema) | 2 GB |
| Disco | 5 GB | 10 GB (sistema, código ~2 MB, banco < 50 MB em 3 anos, 14 backups diários, logs 25 MB), mais o dobro dos arquivos enviados (eles e a cópia em `data/backups/arquivos`; estimativa de 1 GiB em 2027, seção 11.2) |
| Sistema | Linux com Python 3.11 (ou Docker), ou Windows Server com Python 3.11 | Debian 12 ou Ubuntu 24.04 com Docker |
| Rede | saída HTTPS para Overpass, www.ufac.br, web.archive.org e SMTP institucional; entrada 80/443 | subdomínio ufac.br pedido ao NTI |

O doc 05 prevê VM do NTI ou a VPS de contingência do projeto 3.4. O Mapa cabe com folga na mesma VPS.

## 4. Instalação

### A. Docker Compose (recomendado)

1. Copie a pasta do MVP para o servidor (ex.: `/opt/3.7-mapa-campus`).
2. `cp .env.example .env` e preencha: `AMBIENTE=producao`, `SECRET_KEY` (32+ caracteres:
   `python3 -c "import secrets; print(secrets.token_hex(32))"`), `BASE_URL=https://<subdomínio>`, `DOMINIO=<subdomínio>`,
   `EMAIL_MODO=smtp` e `SMTP_*` com a conta institucional, `EMAIL_EQUIPE` (opcional).
3. `docker compose --project-directory . -f deploy/docker-compose.yml up -d --build`. Na primeira subida o volume `dados` recebe o extrato
   público e o banco vazio que vêm com o MVP (`deploy/entrypoint.sh`) e as migrações rodam.
4. `docker compose --project-directory . -f deploy/docker-compose.yml exec app python tarefas.py verificar`: nenhuma linha ERRO.
5. Crie a primeira conta (seção 5). O Caddy pede o certificado sozinho quando o DNS do `DOMINIO` aponta para a máquina.

### B. Linux com systemd e Caddy ou nginx

1. `sudo useradd --system --home /opt/3.7-mapa-campus mapa` e copie a pasta para `/opt/3.7-mapa-campus` (dono `mapa`).
2. `python3.11 -m venv /opt/3.7-mapa-campus/venv && /opt/3.7-mapa-campus/venv/bin/pip install -r requirements.txt`.
3. Crie o `.env` como no passo A2 (com `TRUST_PROXY=1`).
4. `sudo -u mapa venv/bin/python gerenciar.py migrar` e `sudo -u mapa venv/bin/python tarefas.py verificar`.
5. Copie `deploy/systemd/3.7-mapa-campus.service`, `3.7-mapa-campus-tarefas.service` e `.timer` para
   `/etc/systemd/system/`, depois `sudo systemctl daemon-reload` e
   `sudo systemctl enable --now 3.7-mapa-campus.service 3.7-mapa-campus-tarefas.timer`.
6. Proxy: Caddy (`deploy/Caddyfile`, trocando `app:5037` por `127.0.0.1:5037`) ou nginx (`deploy/nginx.conf`, com os
   caminhos do certificado do NTI).

### C. Windows Server

1. Instale o Python 3.11, copie a pasta (ex.: `C:\Servicos\3.7-mapa-campus`) e crie o ambiente:
   `py -3.11 -m venv venv` e `venv\Scripts\python -m pip install -r requirements.txt`.
2. Crie o `.env` (passo A2) e rode `venv\Scripts\python tarefas.py verificar`.
3. Num PowerShell de administrador, na pasta do MVP:
   `powershell -ExecutionPolicy Bypass -File deploy\windows\instalar.ps1 -Python "C:\Servicos\3.7-mapa-campus\venv\Scripts\python.exe" -Usuario "SERVIDOR\mapa"`.
   Ele registra `MapaCampus-Servidor` (ao ligar, com reinício) e `MapaCampus-Rotinas` (a cada minuto).
4. Proxy HTTPS: IIS com ARR ou nginx para Windows na frente de 127.0.0.1:5037, com `TRUST_PROXY=1`.

## 5. Primeiro acesso, DNS e HTTPS

- Peça ao NTI o subdomínio (doc 06, seção 1) e aponte o DNS para o servidor. `BASE_URL` precisa ser esse endereço
  com `https://`: ele vai dentro dos QR codes impressos e dos links dos e-mails. **Defina antes de imprimir QR codes.**
- Primeira conta de administração:
  `python gerenciar.py usuario-criar --email <email institucional> --nome "<nome>" --papel admin` (pede a senha duas
  vezes; mínimo 10 caracteres). As outras contas são criadas pela tela `/equipe/usuarios`: a pessoa recebe um link de
  uso único (24 h) para escolher a senha. Sem e-mail ligado, `python gerenciar.py usuario-redefinir --email ...`
  imprime o link.
- Papéis: `admin` (contas, auditoria, operação, configurações), `equipe` (F1, F2 e F4: cadastro, campo, QR, avisos,
  grade, registros), `ocupacao` (F3: o que a equipe faz mais contadores, tokens e ligar o piloto), `leitura` (PREFCAM,
  PROGRAD, coordenação docente).
- Login institucional (doc 10, seção 8): depende do NTI. O ponto de troca é `contas.autenticar()`; um provedor LDAP ou
  SSO entra ali e devolve a mesma conta local (o papel continua no app).

## 6. Rotina

- **Backups**: diários (`tarefas.py backup`), cópia online pela API de backup do SQLite, conferida com
  `PRAGMA integrity_check`, mais os arquivos enviados (seção 11.2); ficam 14 dias (`BACKUP_MANTER_DIAS`). O doc 10 pede
  pelo menos semanal. Copie a pasta de backups inteira (os `.db`, as listas `.arquivos.json` e a pasta `arquivos/`)
  para fora da máquina (armazenamento do NTI ou de objetos) uma vez por semana.
- **Teste de restauração** (a cada 3 meses): pare o servidor, `python gerenciar.py restaurar data/backups/<arquivo>.db`
  (o banco em uso é copiado antes para `data/backups/antes-da-restauracao-*.db` e os arquivos atuais ficam na lista
  `antes-da-restauracao-*.arquivos.json`), suba de novo e confira `/saude`, uma página de sala com cadastro e uma foto
  ou gravação. Se o comando avisar que uma autorização revogada voltou a valer, revogue de novo antes de abrir o site.
- **Dados públicos**: a rotina `coletar` roda 1 vez por semana (OSM, NURCA, cursos, comunicado e cópia do mapa
  oficial; respostas em cache por 12 h; 1 pedido por segundo para ufac.br). Quando o NURCA publica a distribuição do
  semestre novo, ela entra sozinha na ocupação planejada e o semestre anterior fica para a comparação. Depois de um
  mapathon, rode `python tarefas.py coletar` ou o botão em Dados.
- **Atualizar o código**: pare o servidor, substitua os arquivos (o `data/` e o `.env` ficam), rode
  `python gerenciar.py migrar` (o servidor também aplica as migrações ao subir) e `python tarefas.py verificar`, suba.
- **Logs**: `data/logs/app.log` (5 MB x 5), uma linha por pedido com método, caminho sem query string, status, tempo e o
  id do pedido. O erro 500 mostra esse id na tela; procure por ele no log. Tokens de link de senha aparecem como `***`.
- **Monitoramento**: aponte qualquer verificador de disponibilidade (ou o monitoramento do NTI) para `GET /saude`:
  200 com `status` ok ou degradado (backup com mais de 48 h, rotina com erro, e-mail com falha, dados com mais de 120
  dias), 503 com `erro` (banco ilegível). A tela `/equipe/operacao` mostra a última execução de cada rotina, o último
  backup, a fila de e-mails, a idade dos dados e o pré-voo.

## 7. Segurança e LGPD

| Dado | Onde | Retenção |
|---|---|---|
| E-mail opcional de quem avisa um erro | `correcao.contato` | apagado ao encerrar o aviso ou em 90 dias (`AVISO_CONTATO_DIAS`) |
| Destinatário dos e-mails enviados | `emails.para` | apagado 30 dias depois (`EMAILS_RETENCAO_DIAS`); mensagens apagadas em 1 ano |
| Auditoria (conta, ação, IP truncado) | `auditoria` | 1 ano (`AUDITORIA_RETENCAO_DIAS`) |
| Tentativas de login erradas (e-mail, IP truncado) | `login_falhas` | 30 dias (`LOGIN_FALHAS_DIAS`) |
| Links de senha (só o hash) | `redefinicoes` | apagados 7 dias depois de vencer ou ser usados |
| Contagens brutas do piloto (sem identificador) | `ocupacao_observada` | 90 dias (`OCUPACAO_BRUTA_DIAS`, doc 10 seção 7) |
| Série por hora do piloto | `ocupacao_hora` | sem prazo (a definir no RIPD) |
| Acessos por página e dia (K5) e leituras de QR | `acesso_diario`, `leitura_qr` | sem prazo (não há dado pessoal) |
| Histórico das rotinas | `tarefas_execucoes` | 180 dias |
| E-mail opcional de quem pede retirada ou correção de uma história | `historia_pedido.contato` | apagado ao encerrar o pedido ou em 90 dias (`AVISO_CONTATO_DIAS`) |
| Contato de quem autoriza voz, imagem ou texto | `historia_autorizacao.contato` | apagado na revogação |
| Gravações e fotos das histórias | `data/acervo/historias` | enquanto a autorização valer; a revogação apaga do disco |
| Termo de autorização assinado | `data/acervo/termos` | registro da autorização e da revogação (a definir com a Procuradoria) |
| Patrimônio (bens, fotos, conferências) | tabelas `patrimonio_*`, `data/acervo/patrimonio` | uso interno, sem prazo; nunca público |
| Ligação entre a ocorrência e quem reportou; votos ("Também vi isso", "Já foi resolvido") | `ocorrencia.relator_id`, `ocorrencia_voto` | 30 dias depois do fechamento (`OCORRENCIAS_ANONIMIZAR_DIAS`) |
| Fotos das ocorrências | `data/ocorrencias`, `ocorrencia_foto` | 180 dias depois do fechamento (`OCORRENCIAS_FOTOS_DIAS`) |
| Texto das ocorrências de segurança | `ocorrencia.descricao` | 180 dias depois do fechamento (`OCORRENCIAS_TEXTO_SEGURANCA_DIAS`); ficam a categoria, a área e a data |
| E-mail de quem reporta | `relator` | 180 dias sem uso e sem ocorrência aberta (`OCORRENCIAS_RELATOR_DIAS`) |
| Links de confirmação do e-mail (só o hash) | `relator_link` | valem 30 minutos; apagados em 7 dias |
| Avisos no app (ocorrências) | `notificacao` | 90 dias |
| Vídeo de pessoa do guia 3D | `data/uploads/holograma`, `holograma_video` | enquanto a autorização valer; a revogação e a troca do vídeo apagam do disco; envios pela metade em 24 h |
| Backups | `data/backups` | 14 dias (também as cópias dos arquivos enviados) |

A rotina `limpeza` aplica esses prazos todo dia. Visitantes não recebem cookie de contagem; o único cookie é o de sessão
(formulários e área da equipe). IPs de visitantes não são guardados (só o IP truncado de quem tenta entrar na área da
equipe). Cabeçalhos: CSP sem `unsafe-inline`, `frame-ancestors 'none'`, `form-action 'self'`, nosniff, Referrer-Policy,
Permissions-Policy por rota (localização só em Como chegar, no levantamento, no formulário de ponto da equipe, no guia,
no mapa 3D, no reporte de ocorrência e no cadastro de banheiros; câmera e sensores só no guia `/ar` e no guia 3D;
microfone só no gravador das histórias; seções 11.3 e 13.3), COOP e HSTS com `COOKIE_SECURE=1`.

**Piloto em tempo real**: não recebe nada antes de registrar o RIPD aprovado e a autorização de instalação (Registros).
Contagem só agregada; envios com campos como `mac`, `ip`, `usuario`, `email`, `device` são recusados; o público vê só a
faixa.

**Incidente de dados** (doc 09, seção 2): 1) suspender a coleta (botão em `/equipe/piloto`, qualquer conta da equipe;
registra o incidente e avisa por e-mail as contas de ocupação); 2) avisar a coordenação docente e o NTI no mesmo dia
(nti@ufac.br, redes.nti@ufac.br); 3) registrar o que foi exposto, quando e para quem (Registros, Incidentes);
4) comunicar a Procuradoria Federal junto à UFAC e o encarregado de dados (procuradoria@ufac.br) para avaliar
comunicação à ANPD e aos titulares (LGPD, art. 48); 5) corrigir a causa e só retomar com nova aprovação do RIPD
(o app exige uma aprovação registrada depois da suspensão). Contatos só por canais institucionais.

## 8. Checklist de go-live

- [ ] Subdomínio e HTTPS funcionando; `BASE_URL` igual ao endereço público.
- [ ] `.env` com `AMBIENTE=producao`, `SECRET_KEY` própria, `TRUST_PROXY=1`, SMTP institucional, `ADMIN_PASSWORD` vazio.
- [ ] Nada do modo demonstração: `AMBIENTE` nunca `demonstracao`, `DEMO_PUBLICA` ausente ou `0`, `DB_PATH` apontando
      para o banco real (nunca `data/demonstracao.db`) e nenhuma conta `@demonstracao.example.org` (o `verificar` dá ERRO).
- [ ] `python tarefas.py verificar` sem ERRO; os AVISOs lidos e aceitos.
- [ ] Primeira conta admin criada; contas da equipe com o papel certo; nenhuma conta de teste.
- [ ] Rotinas rodando (loop, timer ou Agendador); `/equipe/operacao` mostra backup e e-mails do dia.
- [ ] `/saude` no monitoramento do NTI ou num verificador externo.
- [ ] Teste de restauração feito uma vez.
- [ ] Lista de exclusões validada pela segurança do campus (Registros) antes de abrir ao público.
- [ ] Dicionário de dados aprovado pela PREFCAM registrado (Registros); autorização dos QR codes registrada antes de instalar.
- [ ] Tiles: para tráfego alto (lançamento na recepção de 2027.2), `TILE_URL` apontando para tiles próprios ou do NTI.
- [ ] Piloto: RIPD e FAQ aprovados e autorização de instalação registrados antes de ligar.
- [ ] Guia com câmera testado em Android e iPhone reais pelo endereço com HTTPS (câmera, GPS, bússola) e o gravador
      das histórias (microfone).
- [ ] Plantas de prédios com laboratórios, depósitos ou salas de rede revistas com a PREFCAM e a segurança antes de
      publicar; primeira placa 3D conferida por quem lê Braille.
- [ ] Papel `patrimonio` só para quem cuida do patrimônio; backup com arquivos (lista `.arquivos.json`) feito e
      restaurado uma vez.
- [ ] Ocorrências (seção 13): canal oficial da segurança do campus confirmado e em `OCORRENCIAS_CANAL_SEGURANCA`;
      setores e prazos combinados com PREFCAM, segurança, NTI e limpeza; só quem deve ver detalhes de segurança com o
      papel `admin`; SMTP institucional testado com um aviso de mudança de situação.
- [ ] Guia 3D e navegação com câmera testados em Android com ARCore e em iPhone pelo endereço com HTTPS; vídeo de
      pessoa só com o termo assinado (voz e imagem).

## 9. Dimensionamento medido

Medido em 05/12/2026 nesta máquina (Windows 11, Python 3.11.9, waitress 3.0.2 com 8 threads), com `servir.py` em
`AMBIENTE=producao` sobre uma cópia temporária dos dados (extrato público completo, banco migrado com a distribuição
do NURCA 2026.2 já guardada: 1.109 linhas de ocupação planejada). Outros seis agentes usavam a mesma máquina ao mesmo
tempo, então os números têm ruído: rodei a medição duas vezes e a tabela traz o pior valor de cada item.

Método: script Python com `requests` e 10 threads em `127.0.0.1:5137`; 300 pedidos por rota (50 para a rota a pé, que
tem limite de 60 cálculos por minuto por IP); um pedido de aquecimento antes de cada rota; memória = soma do working
set do processo do servidor e do processo filho do Python do venv (Win32_Process), antes e depois das rajadas.

| Rota | Tamanho | p50 | p95 | Pedidos/s (10 simultâneos) |
|---|---|---|---|---|
| `/` (mapa) | 10,7 KB | 12,0 ms | 14,0 ms | 816 |
| `/api/mapa.json` (extrato do mapa) | 156 KB | 59,9 ms | 84,0 ms | 163 |
| `/sala/<chave>` (página que o QR abre) | 17,3 KB | 18,1 ms | 39,7 ms | 472 |
| `/buscar?q=jersey sala 2` | 7,3 KB | 120,7 ms | 158,5 ms | 82 |
| `/rota?de=...&para=...` (Dijkstra) | 25,4 KB | 112,5 ms | 160,3 ms | 86 |

| Item | Medido |
|---|---|
| Memória do servidor parado | 80,2 MB (pior das duas rodadas; a outra deu 72,8 MB) |
| Memória depois das rajadas (1.250 pedidos por rodada) | 80,7 MB |
| Erros nas rajadas | 0 |
| Banco vazio migrado (entregue) | 248 KB até a 0004; 452 KB até a 0007 (06/12/2026, 49 tabelas vazias); com a distribuição do NURCA guardada na primeira subida, cerca de 200 KB a mais |
| Extratos públicos (`data/*.json`) | 267 KB; 421 KB com os da expansão (`osm_extra.json` 141 KB, `proppi_laboratorios.json` 6 KB, `historias_fontes.json` 6 KB) |
| Pasta do MVP inteira | cerca de 2 MB |

Crescimento do banco por registro (linhas sintéticas numa cópia do banco temporário, depois de `VACUUM`):

| Registro | Bytes por linha | Volume esperado | Por ano |
|---|---|---|---|
| Aviso de erro (`correcao`) | 262 | 300 por ano (estimativa) | 0,1 MB |
| Acesso por página e dia (`acesso_diario`) | 86 | até 150 páginas x 365 dias | até 4,7 MB |
| Contagem bruta do piloto (15 min) | 220 | 96 por dia por contador, guardadas 90 dias | 1,9 MB fixos |
| Série por hora do piloto | 110 | 8.760 por contador | 1,0 MB |
| Auditoria | 209 | 20.000 por ano, guardada 1 ano | 4,2 MB fixos |
| E-mail | 524 | 1.000 por ano | 0,5 MB |
| Espaço cadastrado pela equipe | 360 | 1.000 no total | 0,4 MB |

Total: menos de 15 MB por ano; com 14 backups diários, menos de 250 MB de disco.

Coleta dos dados públicos: **não foi executada nesta revisão** (regra do projeto: não repetir a coleta completa sem
necessidade). Pedidos por coleta completa, contados no código: OSM 3 (robots.txt e 2 consultas Overpass), UFAC 9
(robots.txt, calendário acadêmico, PDF do NURCA, página de cursos, 4 páginas de curso do CCET e o comunicado), Internet
Archive 3 (robots.txt, disponibilidade e a página arquivada): 15 pedidos, 9 deles para www.ufac.br com 1,1 s entre um e
outro. Duração estimada: de 1 a 5 minutos, dominada pela Overpass (tempo limite de 150 s por consulta). Na coleta da
fase 1 (28/11/2026), a parte do OSM começou às 13h44 e a da UFAC às 13h47.

**Recomendação**: 1 vCPU, 1 GB de RAM (2 GB se dividir a máquina com o Portal 3.4) e 10 GB de disco. A meta do doc 09 é
2.000 sessões por mês (K5); mesmo um pico de recepção de calouros com centenas de pessoas na mesma hora fica muito
abaixo dos 80 pedidos por segundo das rotas mais pesadas.

## 10. Operação e pessoas

Tarefas recorrentes que o sistema precisa em produção. Cargas da equipe vêm do doc 04 (seção 2); o tempo de cada
tarefa do sistema é estimativa da equipe que fez esta revisão, a validar no primeiro semestre de uso.

| Tarefa | Quem (doc 04) | Frequência | Horas estimadas |
|---|---|---|---|
| Responder os avisos de erro dentro de 15 dias (K7) | F1 e F4 | contínua | 1 a 2 h/semana (mais na recepção de calouros) |
| Levantamento em campo das salas (K2): 95 salas do NURCA, laboratórios e setores | F1 e F4 | até dez/2027 | cerca de 15 min por sala: 25 a 35 h no total |
| Revisão semestral do cadastro com a PREFCAM (K4) | F1, F4 e PREFCAM | semestral | 8 a 10 h por semestre |
| Conferir os blocos sem prédio no mapa e corrigir no OSM (mapathon) | F1 | 2 mapathons no MVP, 1 por ano depois | 3 a 4 h por evento + preparação |
| QR codes: instalar, conferir e repor (R7, K6) | F2 | mensal | 1 h/mês |
| Importar a grade ou conferir a distribuição nova do NURCA; preparar o painel para a reunião (K9) | F4 | semestral e antes de cada reunião | 2 a 3 h por semestre |
| Piloto: checklist dos contadores, responder alertas, calibrar o Wi-Fi (R8, K10) | F3 | mensal | 2 h/mês (Fase 2) |
| Operação do servidor: olhar `/equipe/operacao`, e-mails com falha, atualizar o código, teste de restauração | F2 (admin) | semanal e trimestral | 30 min/semana + 1 h por trimestre |
| Registros (reuniões, mapathons, auditoria do 3.2, aprovações) | Gestor(a) ágil | mensal | 30 min/mês |
| Expansão: levantar e desenhar a planta de um andar (bloco como o A07) | F1 | por andar | 1 a 2 h no local + 1 h de desenho; revisão da coordenação 15 min |
| Expansão: contar as vagas dos 14 estacionamentos e conferir os 6 laboratórios da PROPPI | F1 | uma vez e na revisão semestral | 3,5 h + 2 h |
| Expansão: história gravada (entrevista, termo assinado, transcrição, revisão) | F4 e coordenação | por história | 2 a 3 h (estimativa) |
| Expansão: imprimir e instalar placas 3D | F2 e makerspace (3.5) | por placa | 2 h 47 de impressora (premissa) + 10 min de instalação |
| Expansão: conferência do patrimônio de uma sala | quem tem o papel `patrimonio` | por sala | 15 a 30 min (estimativa, depende do número de bens) |

Carga semanal das frentes pelo doc 04: F1 e F2 com 3 a 4 pessoas de 4 a 6 h cada, F3 com 2 a 3 pessoas de 4 a 6 h (Fase
2), F4 com 1 a 2 pessoas de 3 a 4 h, líder do projeto 6 a 8 h, gestor(a) ágil 3 a 4 h, coordenação docente 2 h. As
tarefas acima cabem nessa carga; a bolsa de IC prevista no doc 05 (R$ 700 por mês) é da frente F3.

## 11. Expansão de 05 e 06/12/2026: o que muda na operação

Pacotes A (vista do campus, 3D, estacionamentos, pesquisa e "No campus"), B (plantas internas, rotas dentro do prédio, QR
code como âncora e guia com câmera) e C (histórias, placa 3D com Braille e patrimônio), juntados na integração de
06/12/2026. Telas e rotas no README; requisitos XA, XB, XC e XI no CONFORMIDADE.md.

### 11.1 Bibliotecas guardadas no projeto

- **MapLibre GL JS 5.24.1** (BSD-3-Clause), build CSP: `maplibre-gl-csp.js` (950 KB; 242 KB com gzip),
  `maplibre-gl-csp-worker.js` (447 KB; 121 KB com gzip) e `maplibre-gl.css` (68 KB), em `static/vendor/maplibre/` com a
  licença; versão, origem (pacote do npm) e integridade em `static/vendor/LEIAME.md`. Nada vem de CDN. A CSP continua sem
  `blob:` e sem `unsafe-eval`: o worker vem de `'self'`. Carregada só em `/vista`, `/estacionamentos`, `/pesquisa` e
  `/campus`; o PWA guarda os arquivos depois da primeira visita.
- A série 6 da MapLibre não tem mais o build CSP: atualizar para ela exige carregar a biblioteca como módulo ES.
- Rótulos dos prédios são marcadores HTML: nenhum glifo é baixado de fora.

### 11.2 Arquivos enviados: pastas, limites, tamanho e backup

| Pasta | O que guarda | Pacote | Limite | Quem vê |
|---|---|---|---|---|
| `data/uploads/pontos/` | fotos dos pontos da equipe ("No campus") | A | 2,5 MB por foto, até 4 por ponto | o público, quando o ponto está publicado |
| `data/plantas_fundo/` | imagem de fundo do editor (planta da PREFCAM) | B | 2,5 MB, uma por andar | só a equipe |
| `data/acervo/historias/` | gravações e fotos das histórias | C | gravação até 15 MB (em partes de 1 MB), foto até 2,5 MB | o público, com a história publicada e a autorização assinada |
| `data/acervo/termos/` | termos de autorização assinados (PDF ou foto) | C | 2,5 MB | só a equipe (download auditado) |
| `data/acervo/patrimonio/` | fotos dos bens | C | 2,5 MB | só o papel `patrimonio` e o admin |
| `data/acervo/tmp/` | envios em partes e importações de CSV ainda não concluídas | C | apagados em 24 h | ninguém; fica fora do backup |
| `data/uploads/holograma/` | vídeos de pessoa do guia 3D (rodada 4, seção 13.1) | guia 3D | 30 MB e 3 minutos, em partes de 1 MB | o público, com o guia publicado e a autorização assinada |
| `data/ocorrencias/` | fotos das ocorrências (rodada 4, seção 13.1) | mapa 3D | 3 por ocorrência, 1,2 MB cada | quem reportou e a equipe; nunca o público |

Em todas: nome aleatório, tipo conferido pelo conteúdo (assinatura do arquivo), nada em `static/`, servidos por rota
com o tipo gravado, `nosniff` e `Content-Security-Policy: default-src 'none'; sandbox`, nunca executados; fotos sem
EXIF, GPS e XMP. Cada pedido continua limitado a 3 MB no app e 4 MB no proxy (`client_max_body_size 4m`).

**Volume esperado** (estimativa da integração para 2027; `python tarefas.py verificar` mostra o real na linha
"Arquivos"): 30 histórias com 5 minutos de gravação (64 kbit/s, 2,4 MB), 2 fotos e o termo, cerca de 135 MB; 100 fotos
de pontos de 0,8 MB, 80 MB; 40 fundos de planta de 1,5 MB, 60 MB; 600 fotos de bens de 0,6 MB, 360 MB. Total perto de
0,6 GiB. Com a rodada 4 (seção 13.1), cerca de 1,2 GiB; o documento de custos usa 2 GiB.

**Backup** (`python tarefas.py backup`, rotina diária): além do banco, copia os arquivos dessas pastas (menos `tmp`) para
`data/backups/arquivos/<sha256>` e grava a lista `mapa-AAAAMMDD-HHMMSS.arquivos.json` ao lado da cópia do banco. A cópia
é incremental: cada conteúdo é guardado uma vez e arquivo de mesmo tamanho e data não é relido. Quando uma cópia do
banco vence (`BACKUP_MANTER_DIAS`, 14), a lista dela vai junto e as cópias de arquivo que nenhuma lista usa são
apagadas. A pasta de backups fica perto do tamanho dos arquivos enviados mais o que foi apagado nos últimos 14 dias.

**Restauração** (`python gerenciar.py restaurar data/backups/mapa-AAAAMMDD-HHMMSS.db`, com o servidor parado): confere
antes se todas as cópias da lista existem (se faltar alguma, para sem mexer em nada); restaura o banco; deixa as pastas
iguais à lista (arquivo que não estava no backup sai da pasta, arquivo que mudou volta ao que era). Antes, guarda o banco
atual (`antes-da-restauracao-*.db`) e a lista dos arquivos atuais (`antes-da-restauracao-*.arquivos.json`): nada se perde.
Backup de antes de 06/12/2026 (só o banco): os arquivos ficam como estão e o comando avisa.

**Revogação e backup**: uma gravação ou foto apagada por revogação continua nas cópias até elas vencerem (14 dias).
Restaurar um backup de antes da revogação traz de volta a autorização e o arquivo: o comando avisa ("ATENÇÃO: ... voltaram
a valer") e a equipe revoga de novo antes de abrir o site (LGPD, art. 8º, § 5º).

Para levar os backups a outra máquina, copie a pasta inteira (`*.db`, `*.arquivos.json` e `arquivos/`). O `.gitignore`
e o `.dockerignore` deixam as pastas de arquivos enviados de fora, e o Dockerfile não as põe na semente do volume.

### 11.3 Cabeçalhos por rota

| Rota | Permissions-Policy | CSP e outros |
|---|---|---|
| todas as outras | `geolocation=(), camera=(), microphone=()` | a padrão (só `'self'`, sem `unsafe-inline`, sem `blob:`) |
| `/rota`, levantamento em campo, formulário de ponto da equipe | `geolocation=(self)` | |
| `/ar` (guia com câmera) | `camera=(self), geolocation=(self), accelerometer=(self), gyroscope=(self), magnetometer=(self)`; microfone continua `()` | `media-src 'self' blob:` |
| `/equipe/historias/<id>/gravar` (gravador) | `microphone=(self)`; câmera e localização `()` | `media-src 'self' blob:`, `no-store` |
| `/historia/<id>` e o editor da história | a padrão | `media-src 'self' blob:` |
| `/vista`, `/estacionamentos`, `/pesquisa`, `/campus` com `ORTOFOTO_URL` | a padrão | origem da foto aérea em `img-src` e `connect-src` |
| fotos, gravações, termos e fundos de planta | | `default-src 'none'; sandbox`, `nosniff`, `Cross-Origin-Resource-Policy: same-origin`; os da equipe e os de rascunho com `private, no-store` |
| `/equipe/patrimonio/...` | | `Cache-Control: no-store`, `X-Robots-Tag: noindex, nofollow` |

As rotas da rodada 4 (mapa 3D, ocorrências e guia 3D) estão na seção 13.3.

### 11.4 HTTPS e celulares

- Câmera (`getUserMedia`), GPS, bússola e microfone só funcionam em contexto seguro: HTTPS ou `localhost`. Em produção
  o pré-voo já exige `BASE_URL` com `https://` e `COOKIE_SECURE=1`; atrás do Caddy ou do nginx (com `TRUST_PROXY=1`) o
  guia e o gravador funcionam. Pelo IP da máquina sem HTTPS, não.
- iPhone: a bússola pede permissão no toque em "Começar"; não há WebXR (o guia não usa). Android:
  `deviceorientationabsolute`. Dentro do prédio a seta é aproximada e se corrige no próximo QR code.
- Ler QR code e código de barras pela câmera do navegador (`BarcodeDetector`) só existe no Chrome do Android; nos outros,
  a pessoa usa o app da câmera do celular ou digita o número.
- O servidor recebe só o destino do guia: câmera, posição e QR lido ficam no celular (dito na tela).
- Testar o guia e o gravador em Android e iPhone reais, pelo endereço com HTTPS, antes de divulgar (com o projeto 3.2).

### 11.5 Tamanhos servidos e compressão

| Recurso | Tamanho | Com gzip | Onde |
|---|---|---|---|
| `/api/vista.json` | 176 KB | 26 KB | vista e páginas do pacote A |
| `/ar/arvore.json?para=` | cerca de 160 KB (com a planta de demonstração) | 40 KB | guia, por destino (conta no limite de 60 rotas por minuto por IP) |
| `maplibre-gl-csp.js` e o worker | 950 KB e 447 KB | 242 KB e 121 KB | só nas páginas da vista |
| `ar.js`, `ar-calc.js`, `planta.js`, `guia.css`, `acervo.css`, `historia.js` | 27, 15, 6, 24, 15 e 8 KB | | páginas públicas do guia e das histórias |
| `planta-editor.js`, `historia_gravador.js`, `patrimonio.js` | 49, 13 e 8 KB | | só a equipe |
| `placa.stl` | 220 a 350 KB por placa | | só a equipe |

O Caddy do `deploy/` já comprime (`encode zstd gzip`) e guarda `/static/` por 7 dias; no nginx, `gzip_types` já tem
`application/json` e `application/javascript`.

### 11.6 Coletas, memória e rotinas

- A rotina `coletar` (semanal) faz 1 consulta a mais à Overpass (`osm_extra`, tudo dentro do contorno do campus) e 7
  pedidos a mais ao site da UFAC (laboratórios multiusuário da PROPPI, 1,1 s entre eles, robots.txt respeitado). Se
  falhar, o arquivo anterior fica.
- O guia guarda em memória, por processo, até 48 prédios montados e 24 árvores de caminhos; a publicação de uma planta
  limpa esses caches.
- Nenhuma rotina nova. `tarefas.py verificar` mostra a linha "Arquivos" (quantos e quanto espaço) e avisa quando o último
  backup tem só o banco.
- Service worker: gravações e fotos das histórias (`/historia/<id>/midia/...`) e a área da equipe nunca entram no cache
  (rodada 4: também o vídeo de pessoa do guia 3D e tudo abaixo de `/ocorrencias/`, seção 13.5).

### 11.7 Papéis e variáveis

- Papel novo `patrimonio`: inventário dos bens, só leitura no resto da área da equipe. A permissão `publicar` (publicar
  histórias e plantas) é do `admin`.
- `ORTOFOTO_URL` (modelo XYZ com `{z}/{x}/{y}`; vazio desliga) e `ORTOFOTO_ATRIBUICAO`. Foto aérea servida pelo próprio
  app: `ORTOFOTO_URL=/tiles/{z}/{x}/{y}.png` com `TILE_DIR`; sem origem externa, a CSP não muda.

### 11.8 Foto aérea do campus (opcional)

Desde a rodada 4 (07/12/2026), o mapa 3D já traz a camada "Vista aérea" com uma cena do satélite CBERS-4A de 2 m por
pixel (INPE, CC BY 4.0), guardada no próprio app (seção 13.6). As opções abaixo valem para uma foto com mais detalhe.
Em 06/12/2026 o OpenAerialMap não tinha imagem aberta do campus. Opções, nenhuma ligada:

1. Levantamento com drone pela equipe ou por um parceiro, processado com software livre (OpenDroneMap ou WebODM) em
   tiles XYZ. Drone com mais de 250 g: cadastro no SISANT da ANAC (RBAC-E nº 94), autorização de voo no DECEA (SARPAS) e
   equipamento homologado pela ANATEL, além da autorização da Reitoria e da PREFCAM para fotografar o campus. O doc 10
   (seção 2) só admite drone se a base estiver muito ruim. Preços na opção do documento de custos (fora dos totais).
2. Ortofoto oficial do município, do Estado ou do IBGE, se houver uma com licença que permita publicar.
3. Publicar o levantamento próprio no OpenAerialMap (CC BY 4.0) para outros usarem.

## 12. Modo demonstração (06 e 07/12/2026)

O modo demonstração (`AMBIENTE=demonstracao`) existe para mostrar o app: usuários e dados de teste e troca de usuário
com um clique, sem senha. **Nunca use em produção** nem aponte o modo demonstração para o banco real.

### 12.1 O que impede o uso errado

- Banco e pasta próprios: `DB_PATH=data/demonstracao.db` e `DATA_DIR=data/demonstracao` (padrões do modo, fora do Git e
  da imagem Docker). O app não sobe se `DB_PATH` for o banco do pacote (`data/mapa.db`) ou se `DATA_DIR` for a pasta
  `data/` do pacote; a cópia do banco do pacote é aberta só para leitura e o banco do pacote nunca muda (a suíte de
  testes confere o hash dele no fim).
- `HOST` fora do próprio computador (qualquer coisa além de `127.0.0.1`, `localhost` e `::1`) exige `DEMO_PUBLICA=1`.
- Fora do modo demonstração, `/demonstracao`, `/demonstracao/trocar` e `/demonstracao/recomecar` respondem 404 e não
  existe o menu "Trocar usuário".
- A sessão da demonstração usa outro cookie (`mapa_lasi_demo`); cada troca pede o token CSRF, abre uma sessão nova e
  grava "troca de usuário (demonstração)" na auditoria. Só a persona Administração vê "Recomeçar demonstração".
- E-mails ficam na caixa de saída (`EMAIL_MODO=smtp` vira `arquivo`) e o botão "Atualizar dados" não coleta nada (a
  demonstração usa a cópia dos extratos do pacote).
- `python tarefas.py verificar` mostra AVISO no modo demonstração, e o `servir.py` não sobe com ERRO nesse modo, como
  em produção. Em produção, uma conta `@demonstracao.example.org` no banco é ERRO: sinal de que o banco da demonstração
  foi parar no lugar do real.

### 12.2 No próprio computador

`demonstrar.bat` (Linux e macOS: `sh demonstrar.sh`) cria o ambiente Python fora da pasta, roda
`gerenciar.py demo-preparar` (na primeira vez ou com `--novo`: cópia do banco do pacote, migrações, personas e dados de
teste) e abre http://127.0.0.1:5037/demonstracao. Personas, uma por papel: Administração (`admin`), Equipe de campo
(`equipe`), Ocupação e IoT (`ocupacao`), Patrimônio (`patrimonio`), Somente leitura (`leitura`) e Visitante (sem conta),
com e-mail `<papel>@demonstracao.example.org` (domínio reservado pela RFC 2606) e senha aleatória que ninguém conhece.
Os registros de teste têm "Demonstração LASI" no nome; os dados públicos continuam os reais.

### 12.3 Servidor público de demonstração

Só numa máquina separada da de produção (outra VM ou outro contêiner, sem acesso ao banco real, aos backups nem ao
`.env` de produção). Qualquer visitante pode trocar de usuário e virar Administração, então nada real entra ali: nem
fotos, gravações, termos assinados ou bens de verdade.

1. Copie o projeto como ele vem no pacote (o `data/mapa.db` do pacote vai vazio). Não copie o `.env` nem o banco de
   produção.
2. `.env` próprio: `AMBIENTE=demonstracao`, `DEMO_PUBLICA=1`, `SECRET_KEY` própria (32 caracteres ou mais, diferente da
   de produção), `COOKIE_SECURE=1`, `TRUST_PROXY=1`, `EMAIL_MODO=arquivo`. No Docker, `HOST=0.0.0.0` e
   `DATA_DIR=/app/data/demonstracao` (a imagem usa `/app/data`, que o modo recusa).
3. `python gerenciar.py demo-preparar --novo` e depois `python servir.py`, atrás de Caddy ou nginx com HTTPS num
   endereço só da demonstração. Nunca use o `BASE_URL` de produção: ele vai impresso nos QR codes das portas.
4. Não ligue o `tarefas.py loop` com SMTP. A CSP, os limites por IP e os outros cabeçalhos são os da produção; com
   `COOKIE_SECURE=1` o app manda também o HSTS.
5. Recomece depois de cada apresentação: botão "Recomeçar demonstração" (persona Administração) ou, com o app parado,
   `python gerenciar.py demo-preparar --novo`.
6. Para desligar, pare o processo e apague `data/demonstracao.db*` e `data/demonstracao/` dessa máquina.

## 13. Rodada 4 (07 e 08/12/2026): mapa 3D, ocorrências, guia 3D e celular

Dois pacotes, a pedido da equipe LASI: o mapa 3D em camadas (andares, salas das plantas publicadas, banheiros,
importância das salas, vista aérea) com as ocorrências no estilo do Waze, e o guia 3D pelo QR code com a camada 3D do
guia com câmera. Telas no README; requisitos XM, XH e XN no CONFORMIDADE.md. Migrações novas, aplicadas ao subir:
`0008_holograma.sql` e `0009_mapa3d.sql`. Nenhuma rotina nova: a retenção das ocorrências roda dentro da `limpeza`
(diária) e os envios de vídeo pela metade saem a cada envio novo.

### 13.1 Fotos das ocorrências e vídeos de pessoa: pastas, limites e backup

| Pasta | O que guarda | Limite | Quem vê |
|---|---|---|---|
| `data/ocorrencias/` | fotos das ocorrências: JPEG, PNG ou WebP, tipo conferido pelo conteúdo, sem EXIF, GPS e XMP, nome aleatório | 3 por ocorrência, 1,2 MB cada (o navegador comprime antes, até 1.600 px; o pedido inteiro tem até 3 MB) | quem reportou (sessão do e-mail confirmado) e a equipe; as de segurança, só a administração; nunca o público |
| `data/uploads/holograma/` | vídeos de pessoa do guia 3D: MP4 (H.264) ou WebM (VP9 ou AV1), conferidos pelo conteúdo; HEVC recusado | 30 MB e 3 minutos, em partes de 1 MB (sem JavaScript, até 2,5 MB) | o público, com o guia publicado e a autorização assinada (voz e imagem); a equipe vê o do rascunho |
| `data/uploads/holograma/*.parte` | envios de vídeo pela metade | apagados em 24 h | ninguém; fora do backup |

- **Backup e restauração.** As duas pastas entram na rotina `backup` (`operacao.PASTAS_ARQUIVOS`: `uploads` e
  `ocorrencias`), na cópia incremental da seção 11.2, e voltam com `gerenciar.py restaurar`. Arquivos `.parte` e `.tmp`
  ficam de fora.
- **Fora do Git e da imagem Docker.** `.gitignore` e `.dockerignore` têm `data/ocorrencias/` e `data/uploads/` (teste
  `test_fotos_das_ocorrencias_e_outros_envios_ficam_fora_do_git_e_da_imagem`, que confere também as outras pastas de
  arquivos enviados).
- **O que foi apagado continua nas cópias até elas vencerem** (`BACKUP_MANTER_DIAS`, 14 dias): a foto que a retenção
  apagou e o vídeo apagado por revogação. Restaurar um backup antigo pode trazer de volta uma foto vencida (a próxima
  `limpeza` apaga de novo) ou uma autorização revogada com o vídeo dela (o `restaurar` avisa; revogue de novo antes de
  abrir o site, seção 11.2).
- **Volume em 2027** (estimativa do documento de custos, 08/12/2026): fotos das ocorrências, cerca de 0,2 GiB (50 por
  mês, 1,5 foto de 0,3 MB, apagadas 180 dias depois do fechamento); 20 vídeos de pessoa de 20 MB, 0,4 GiB. Com o que a
  seção 11.2 já previa, cerca de 1,2 GiB; o documento de custos usa 2 GiB. `python tarefas.py verificar` mostra o real
  na linha "Arquivos".

### 13.2 Retenção das ocorrências (LGPD)

A rotina `limpeza` aplica os prazos todo dia (tabela da seção 7). Contados do fechamento da ocorrência (resolvida ou
descartada):

| Prazo | O que acontece | Variável |
|---|---|---|
| 30 dias | quem reportou deixa de estar ligado à ocorrência (fica "anonimizada" na linha do tempo); os votos saem | `OCORRENCIAS_ANONIMIZAR_DIAS` |
| 180 dias | as fotos saem do disco e do banco | `OCORRENCIAS_FOTOS_DIAS` |
| 180 dias | o texto das ocorrências de segurança sai; ficam a categoria, a área e a data | `OCORRENCIAS_TEXTO_SEGURANCA_DIAS` |

Fora isso: o e-mail de quem reporta sai depois de 180 dias sem uso e sem ocorrência aberta (`OCORRENCIAS_RELATOR_DIAS`);
os links de confirmação valem 30 minutos e saem em 7 dias; os avisos no app, em 90 dias; os e-mails da caixa de saída
seguem a seção 7. Ocorrência aberta não perde nada: a equipe fecha ou descarta. No mapa público, cada categoria tem
uma validade própria (de 1 dia, pessoa em atitude suspeita, a 90 dias, rachadura; "Também vi isso" estende), e o
assédio nunca aparece. Mudar um prazo: a variável no `.env` e reiniciar.

### 13.3 Cabeçalhos por rota (rodada 4)

Conferidos em 08/12/2026 com o app de teste. O resto segue a seção 11.3.

| Rota | Permissions-Policy | CSP e outros |
|---|---|---|
| `/vista` (mapa 3D) | `geolocation=(self)` (banheiro mais perto, "Reportar aqui"); câmera e microfone `()` | a padrão: WebGL da MapLibre com o worker de `'self'`, vista aérea do próprio app, sem origem nova |
| `/ocorrencias/nova` | `geolocation=(self)` | `img-src 'self' data: blob:` (prévia das fotos comprimidas no navegador); `Cache-Control: no-store` |
| `/ocorrencias/<protocolo>`, `/recebida/...`, `/minhas`, `/entrar`, `/confirmar/...`, `/acompanhar` | a padrão | `Cache-Control: no-store` |
| `/ocorrencias/foto/<arquivo>`, `/equipe/ocorrencias/foto/<arquivo>` | | `default-src 'none'; img-src 'self'; sandbox`, `nosniff`, `no-store` |
| `/ocorrencias` e `/api/ocorrencias.json` | a padrão | sem texto, foto nem quem reportou; a API com `no-cache` |
| `/equipe/mapa3d/banheiro/...` | `geolocation=(self)` (a porta pelo GPS) | `no-store` |
| `/holograma/<tipo>/<chave>` e a prévia da equipe | `camera=(self), accelerometer=(self), gyroscope=(self), magnetometer=(self), xr-spatial-tracking=(self)`; localização e microfone `()` | a padrão (o three.js não usa `eval`, workers nem `blob:`; a câmera vai ao `<video>` por `srcObject`) |
| `/holograma/video/<id>` | | `default-src 'none'; sandbox`, `nosniff`, `Cross-Origin-Resource-Policy: same-origin`, pedidos Range; `no-cache` no publicado, `private, no-store` no rascunho |
| `/ar` | a da seção 11.3 mais `xr-spatial-tracking=(self)` | `media-src 'self' blob:` |

### 13.4 HTTPS e celulares

- Câmera, GPS, bússola, sensores de movimento e WebXR só funcionam em contexto seguro (HTTPS ou `localhost`). Pelo IP
  da máquina com `http://`, o celular abre as páginas, mas o guia com câmera, o guia 3D com câmera, a localização do
  mapa 3D e do reporte e o service worker não funcionam. Em produção, o pré-voo já exige `BASE_URL` com `https://` e
  `COOKIE_SECURE=1`, atrás do Caddy ou do nginx (`TRUST_PROXY=1`).
- iPhone: a permissão dos sensores aparece no toque em "Ver com a câmera" (guia 3D) ou em "Começar" (`/ar`); não há
  WebXR nem vibração. Android: WebXR só no Chrome com o ARCore ("Google Play Services for AR").
- Demonstração no celular, sem servidor: `rodar\celular.ps1 -Ligar` das ferramentas da LASI liga um proxy HTTPS com
  certificado próprio na rede Wi-Fi (sistema 3.7 em `https://<IP>:9037`, site em `:9137`); o celular aceita o aviso do
  certificado na primeira vez. Nesse modo o Chrome não registra o service worker. Desligue com `-Desligar` (README,
  "Ver no celular").
- Testar em Android com ARCore e em iPhone reais antes de divulgar (com o projeto 3.2): o Edge dos testes não tem
  WebXR e usa câmera e sensores falsos.

### 13.5 Service worker

Nunca guarda: a área da equipe, o login, as gravações das histórias, o vídeo de pessoa do guia 3D
(`/holograma/video/`) e tudo abaixo de `/ocorrencias/`: as fotos de quem reportou, o formulário com o envio, a tela de
recebida (que mostra o código de acompanhamento uma vez), "Minhas ocorrências" e os links de uso único. A página
`/ocorrencias` e a camada pública `/api/ocorrencias.json` (sem dado pessoal) seguem a regra das páginas públicas (rede
primeiro, cópia sem rede). Na ativação, o service worker apaga as cópias que uma versão anterior tenha guardado de rotas
que hoje ficam de fora (a lista `NUNCA` do `sw.js`, onde está `/ocorrencias/`). Testes: `test_service_worker_nao_guarda_fotos_nem_envios_nem_telas_de_quem_reporta` (todas as rotas das
ocorrências e as de envio) e, no Edge, o reporte em 3 toques confere o cache depois de enviar.

### 13.6 Vista aérea, tamanhos servidos e compressão

- Vista aérea: `static/mapa3d/aerea-ufac-cbers4a-20250706.webp` (66 KB), recorte de uma cena CBERS-4A/WPM de 2 m de
  06/07/2025 (INPE, Brazil Data Cube, CC BY 4.0). O crédito "Imagem CBERS-4A/WPM de 06/07/2025 © INPE (CC BY 4.0)"
  aparece no canto do mapa com a camada ligada; não tire. Nada é baixado de fora. Trocar por uma cena mais nova: mesmo
  recorte e mesmo crédito, com a data nova, em `mapa3d.AEREA`.

| Recurso | Tamanho | Com gzip | Onde |
|---|---|---|---|
| `/api/mapa3d.json` | 82 KB com o banco vazio (cresce com plantas e banheiros) | 12 KB | mapa 3D |
| `mapa3d.js`, `mapa3d.css` | 52 e 11 KB | 15 e 3 KB | mapa 3D |
| `ocorrencia_nova.js`, `ocorrencia_mapa.js`, `ocorrencias.css` | 14, 8 e 9 KB | 4, 3 e 2 KB | ocorrências |
| three.js (`three.module.min.js` e `three.core.min.js`) | 357 e 376 KB | 85 e 99 KB | só no guia 3D e no `/ar` |
| `holograma.js`, `ar_nav.js` | 29 e 18 KB | 9 e 6 KB | guia 3D e `/ar` |
| `tour.js`, `tour.css` | 21 e 6 KB | 6 e 2 KB | só no modo demonstração |

O Caddy do `deploy/` já comprime (`encode zstd gzip`); no nginx, `gzip_types` já tem `application/json` e
`application/javascript`.

### 13.7 Ocorrências na operação

- **Quem trata**: permissão `ocorrencias` (papéis `admin`, `equipe` e `ocupacao`); texto, fotos e ponto exato das
  ocorrências de segurança só com `ocorrencias_seguranca` (só `admin`). Ocorrência de segurança manda e-mail na hora,
  sem o texto, para quem tem essa permissão e para `EMAIL_EQUIPE`.
- **Quem reporta**: e-mail dos domínios de `OCORRENCIAS_DOMINIOS` (padrão `ufac.br`, com os subdomínios), confirmado
  por link de uso único; segurança também sem identificação. Limites por hora: 6 reportes por pessoa ou IP, 5 links por
  IP e 3 por e-mail, 40 votos por IP.
- **Faixa de emergência**: 190, 193, 192 e 180 (fontes: Anatel e Ministério das Mulheres, citadas na tela). Preencha
  `OCORRENCIAS_CANAL_SEGURANCA` com o canal oficial da segurança do campus quando ele for confirmado; vazio, a tela diz
  "a confirmar".
- **Notificações**: avisos no app e e-mail pela caixa de saída (rotina `emails`). Web Push não foi feito: precisa de
  chaves VAPID e de criptografia (ECDSA P-256 e aes128gcm) que a biblioteca padrão do Python não tem.
- **Prazos da equipe** por categoria (de 2 horas, briga e pessoa suspeita, a 168 horas, infiltração, rachadura, área
  escura e outro) e o setor sugerido (PREFCAM, segurança, limpeza) estão em `ocorrencias.CATEGORIAS`; o NTI e "outro
  setor" entram pelo encaminhamento. Combine com os setores antes de abrir.
