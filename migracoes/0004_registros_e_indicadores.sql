-- Registros que alimentam os indicadores do doc 09, contagem de acessos sem cookies (K5),
-- lista oficial de blocos da PREFCAM (K1), levantamento em campo e lista de exclusões.

-- K5: contagem diária por página. Sem cookie, sem IP, sem identificador.
CREATE TABLE acesso_diario (
    dia TEXT NOT NULL,
    pagina TEXT NOT NULL,
    visualizacoes INTEGER NOT NULL DEFAULT 0,
    entradas INTEGER NOT NULL DEFAULT 0,   -- vistas que chegaram de fora do site (estimativa de sessões)
    PRIMARY KEY (dia, pagina)
);

-- K1: lista oficial de blocos enviada pela PREFCAM (importada em CSV)
CREATE TABLE bloco_oficial (
    codigo TEXT PRIMARY KEY,
    nome TEXT NOT NULL DEFAULT '',
    centro TEXT NOT NULL DEFAULT '',
    observacao TEXT NOT NULL DEFAULT '',
    fonte TEXT NOT NULL DEFAULT '',
    importado_em TEXT NOT NULL
);

-- K9: reuniões de gestão (PREFCAM, PROGRAD...) e se o painel foi usado
CREATE TABLE reuniao_gestao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    setores TEXT NOT NULL,
    usou_painel INTEGER NOT NULL DEFAULT 0,
    ata_referencia TEXT NOT NULL DEFAULT '',
    decisoes TEXT NOT NULL DEFAULT '',
    registrado_em TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT ''
);

-- K12: mapathons (só números; a lista de presença com nomes fica fora do app)
CREATE TABLE mapathon (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    nome TEXT NOT NULL,
    participantes INTEGER NOT NULL CHECK (participantes >= 0),
    edicoes INTEGER,
    relatorio_referencia TEXT NOT NULL DEFAULT '',
    registrado_em TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT ''
);

-- K8: resultado da auditoria de acessibilidade do projeto 3.2
CREATE TABLE auditoria_acessibilidade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    versao TEXT NOT NULL DEFAULT '',
    itens_criticos INTEGER NOT NULL CHECK (itens_criticos >= 0),
    itens_criticos_atendidos INTEGER NOT NULL CHECK (itens_criticos_atendidos >= 0),
    relatorio_referencia TEXT NOT NULL DEFAULT '',
    observacao TEXT NOT NULL DEFAULT '',
    registrado_em TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT ''
);

-- histórico mensal dos indicadores (rotina "indicadores")
CREATE TABLE indicador_mensal (
    mes TEXT NOT NULL,
    indicador TEXT NOT NULL,
    valor REAL,
    numerador REAL,
    denominador REAL,
    calculado_em TEXT NOT NULL,
    PRIMARY KEY (mes, indicador)
);

-- lista de exclusões: prédios ou pontos que saem do mapa público (salas usam visibilidade = restrita)
CREATE TABLE local_oculto (
    local_chave TEXT PRIMARY KEY,
    motivo TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT ''
);

-- rotas acessíveis conferidas em campo (com o projeto 3.2 e o NAI)
CREATE TABLE rota_conferida (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    de TEXT NOT NULL,
    para TEXT NOT NULL,
    sem_escadas INTEGER NOT NULL DEFAULT 1,
    data TEXT NOT NULL,
    quem_conferiu TEXT NOT NULL,           -- projeto ou setor (ex.: projeto 3.2 e NAI)
    resultado TEXT NOT NULL DEFAULT 'ok' CHECK (resultado IN ('ok', 'com_obstaculos')),
    observacao TEXT NOT NULL DEFAULT '',
    registrado_em TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT ''
);

-- levantamento em campo: ponto da porta (geometria do espaço, doc 10) e quando foi conferido no local
ALTER TABLE sala ADD COLUMN porta_lon REAL;
ALTER TABLE sala ADD COLUMN porta_lat REAL;
ALTER TABLE sala ADD COLUMN levantado_por TEXT NOT NULL DEFAULT '';
