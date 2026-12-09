-- Banco de dados do uso real do Mapa do Campus (SQLite). Começa vazio.
-- Os dados públicos coletados (OSM, NURCA, mapa oficial) ficam nos arquivos JSON de data/, não aqui.
-- Modelo do doc 10 (Arquitetura Técnica), seção 3: espaco, bloco, qr_code e correcao.

-- espaco (sala, laboratório, setor...). Para salas importadas do NURCA ou das páginas dos cursos,
-- a linha guarda o que a equipe conferiu ou corrigiu (a chave é a mesma da sala importada).
-- Salas criadas pela equipe têm origem 'equipe'.
CREATE TABLE IF NOT EXISTS sala (
    chave TEXT PRIMARY KEY,
    origem TEXT NOT NULL CHECK (origem IN ('nurca', 'coordenacao', 'equipe')),
    codigo TEXT NOT NULL DEFAULT '',
    nome TEXT NOT NULL DEFAULT '',
    tipo TEXT NOT NULL DEFAULT 'sala_aula',
    local_chave TEXT NOT NULL DEFAULT '',
    bloco_texto TEXT NOT NULL DEFAULT '',
    andar INTEGER,
    capacidade INTEGER,
    area_m2 REAL,
    recursos TEXT,                 -- JSON: lista de recursos; NULL = ainda não levantado
    acessibilidade TEXT,           -- JSON: {item: true/false}; item ausente = não levantado
    setor_responsavel TEXT NOT NULL DEFAULT '',
    horario_funcionamento TEXT NOT NULL DEFAULT '',
    visibilidade TEXT NOT NULL DEFAULT 'publica' CHECK (visibilidade IN ('publica', 'restrita')),
    fonte TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT '',
    ultima_verificacao TEXT,       -- AAAA-MM-DD
    oculta INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

-- bloco: cadastro próprio de um prédio do mapa (o que não vai para o OSM)
CREATE TABLE IF NOT EXISTS bloco (
    local_chave TEXT PRIMARY KEY,
    codigo TEXT NOT NULL DEFAULT '',
    centro TEXT NOT NULL DEFAULT '',
    andares INTEGER,
    acessibilidade TEXT,           -- JSON: {rampa, elevador, banheiro_acessivel, piso_tatil}: true/false
    responsavel_atualizacao TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT '',
    ultima_verificacao TEXT,
    atualizado_em TEXT NOT NULL
);

-- bloco da lista do NURCA -> prédio do mapa, conferido pela equipe (local_chave vazio = sem prédio no mapa)
CREATE TABLE IF NOT EXISTS vinculo_bloco (
    bloco_nurca TEXT PRIMARY KEY,
    local_chave TEXT NOT NULL DEFAULT '',
    confirmado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS qr_code (
    codigo TEXT PRIMARY KEY,
    alvo_tipo TEXT NOT NULL CHECK (alvo_tipo IN ('sala', 'local')),
    alvo_chave TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'gerado' CHECK (status IN ('gerado', 'ativo', 'danificado', 'removido')),
    criado_em TEXT NOT NULL,
    instalado_em TEXT,
    atualizado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS qr_alvo ON qr_code (alvo_tipo, alvo_chave);

-- leituras por dia, sem IP nem cookie (indicador K6)
CREATE TABLE IF NOT EXISTS leitura_qr (
    qr_codigo TEXT NOT NULL REFERENCES qr_code (codigo) ON DELETE CASCADE,
    dia TEXT NOT NULL,
    leituras INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (qr_codigo, dia)
);

-- "Informar erro" das páginas públicas (indicador K7). Contato é opcional e é apagado ao encerrar.
CREATE TABLE IF NOT EXISTS correcao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    protocolo TEXT NOT NULL UNIQUE,
    alvo_tipo TEXT NOT NULL CHECK (alvo_tipo IN ('sala', 'local')),
    alvo_chave TEXT NOT NULL,
    alvo_nome TEXT NOT NULL,
    tipo TEXT NOT NULL,
    descricao TEXT NOT NULL,
    contato TEXT NOT NULL DEFAULT '',
    pelo_qr INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'novo' CHECK (status IN ('novo', 'em_analise', 'resolvido', 'descartado')),
    nota_equipe TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    resolvido_em TEXT,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS config (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

-- registro de mudanças (doc 10, seção 8)
CREATE TABLE IF NOT EXISTS registro (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando TEXT NOT NULL,
    acao TEXT NOT NULL,
    detalhe TEXT NOT NULL DEFAULT ''
);
