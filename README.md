# Mapa do Campus da UFAC

Mapa aberto do campus Rio Branco: busca por prédio, serviço e sala, rota a pé (com opção sem escadas), maquete 3D com a
rota até a sala, QR code na porta de cada sala, guia com câmera no celular e avisos de problemas no campus.

MVP do projeto 3.7 da **LASI** (Liga Acadêmica de Sistemas de Informação da UFAC). O plano completo para a Reitoria
(proposta, custos, equipamentos, equipe e próximos anos) está em [plano/plano.pdf](plano/plano.pdf).

## Ver funcionando

| Sistema | Comando | Endereço |
|---|---|---|
| Windows | dois cliques em `demonstrar.bat` | http://127.0.0.1:5037/demonstracao |
| Linux ou macOS | `sh demonstrar.sh` | http://127.0.0.1:5037/demonstracao |

Precisa do [Python 3.11](https://www.python.org/downloads/) ou mais novo e de internet na primeira vez. O script cria o
ambiente Python fora da pasta, prepara usuários e dados de teste em `data/demonstracao.db` e `data/demonstracao/`
(fora do Git) e abre o navegador. Cada persona tem um tour guiado; `demonstrar.bat --novo` recomeça do zero.

## O que já faz

- **Mapa 2D e 3D** (MapLibre e three.js, sem serviço externo) com busca sem acento e rota a pé pelo OpenStreetMap.
- **Por dentro dos prédios**: plantas por andar, 64 plantas sugeridas com 1.964 salas, editor da equipe e maquete 3D com
  a rota entre andares; "Ir para uma sala" (`/ir`) com o passo a passo.
- **Câmera**: QR code da porta ("você está aqui"), guia com câmera (AR) e guia 3D; placa do QR com Braille para
  imprimir em 3D (STL).
- **Ocupação**: distribuição oficial das salas (NURCA) e piloto de ocupação em tempo real.
- **Avisos no campus**: problemas informados pelo público; relatos de segurança só aparecem como área aproximada depois
  de 2 h e relatos de assédio nunca ficam públicos.
- **Acervo**: histórias dos lugares com autorização e patrimônio por sala; indicadores K1 a K12; contas com papéis,
  auditoria, cópias de segurança e `/saude`.

## Pastas e arquivos

| Pasta | O que tem |
|---|---|
| `templates/`, `static/` | páginas (Jinja2), CSS, JavaScript, Leaflet, MapLibre, three.js, ícones e fontes |
| `data/` | banco do pacote e o extrato dos dados públicos (OpenStreetMap, salas do NURCA, laboratórios da PROPPI) |
| `coleta/` | coletores dos dados públicos (`python coletar.py`) |
| `demonstracao_arquivos/` | arquivos usados só no modo demonstração |
| `migracoes/` | migrações do banco |
| `tests/` | testes automáticos (pytest e Playwright; o axe-core dos testes fica em `tests/vendor`) |
| `custos/` | custos e equipamentos por cenário: documento, PDF e planilha com fórmulas |
| `site/` | site estático de apresentação |
| `deploy/` | Docker, Caddy, nginx, systemd e Windows |
| `docs/` | [guia técnico](docs/GUIA_TECNICO.md), [produção](docs/PRODUCAO.md) e [matriz de conformidade](docs/CONFORMIDADE.md) |
| `plano/` | plano do projeto para a Reitoria (LaTeX e PDF) |

O código fica na raiz, um arquivo por assunto:

| Assunto | Arquivos |
|---|---|
| Entrada | `app.py` (desenvolvimento), `servir.py` (produção, waitress), `gerenciar.py`, `tarefas.py`, `coletar.py` |
| Mapa, busca e rotas | `base.py`, `busca.py`, `geo.py`, `rotas.py`, `pontos.py`, `vista.py`, `mapa3d.py`, `mapa3d_navegacao.py`, `texto.py`, `uso.py` |
| Por dentro dos prédios | `interior.py`, `interior_equipe.py`, `interior_grafo.py`, `plantas_sugeridas.py`, `maquete.py`, `ir.py`, `cadastro.py`, `levantamento.py` |
| Câmera, QR e placas | `camera.py`, `qr.py`, `ar.py`, `holograma.py`, `placa3d.py`, `braille.py` |
| Ocupação e avisos | `ocupacao.py`, `ocupacao_rotas.py`, `ocorrencias.py` |
| Acervo | `historias.py`, `patrimonio.py` |
| Páginas e indicadores | `publico.py`, `equipe.py`, `admin.py`, `acesso.py`, `indicadores.py`, `registros.py` |
| Contas e segurança | `contas.py`, `seguranca.py`, `auditoria.py` |
| Operação | `operacao.py`, `rotinas.py`, `tarefa.py`, `emails.py`, `logs.py`, `migracoes.py`, `db.py`, `config.py` |
| Demonstração | `demonstracao.py`, `icones.py` |

## Dados

`data/` traz o extrato de dados públicos: OpenStreetMap (relação da UFAC, licença ODbL), a distribuição dos cursos por
bloco e sala publicada pelo NURCA e a lista de laboratórios da PROPPI. `python coletar.py` atualiza tudo.

## Testes

```
python -m pip install -r requirements.txt
python -m pip install playwright
python -m playwright install chromium
python -m pytest
```

532 testes. Sem o Playwright, os testes de navegador são pulados.

## Usar de verdade

`iniciar.bat` (ou `sh iniciar.sh`) roda sem os dados de teste. Para um servidor, siga [docs/PRODUCAO.md](docs/PRODUCAO.md).

## Licenças

Código sob licença MIT ([LICENSE](LICENSE)), da LASI/UFAC. Dados do OpenStreetMap: © colaboradores do OpenStreetMap,
ODbL 1.0. Leaflet (BSD-2-Clause), MapLibre GL JS (BSD-3-Clause), three.js (MIT) e axe-core dos testes (MPL-2.0), com as licenças nas pastas
`static/vendor` e `tests/vendor`. Ícones Lucide (ISC) e fonte Fredoka (SIL OFL).
