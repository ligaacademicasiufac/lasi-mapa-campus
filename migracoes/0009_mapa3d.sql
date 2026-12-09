-- Mapa 3D em camadas e ocorrências (pedido da equipe LASI, 07/12/2026).
-- 1) Banheiros por prédio e andar, cadastrados pela equipe no levantamento em campo (nada vem pronto).
-- 2) Importância das salas: etiquetas que a equipe define (aula, laboratório, pesquisa, atendimento, administrativo,
--    apoio) e um peso visual de 1 a 3 no mapa.
-- 3) Ocorrências (problemas estruturais e de segurança), no estilo do Waze: fotos fora de static/, linha do tempo,
--    votos "também vi isso" e "já foi resolvido", quem reportou (e-mail da UFAC confirmado por link de uso único, ou
--    anônimo nas ocorrências de segurança) e notificações no app. Retenção e anonimização na rotina "limpeza".
CREATE TABLE banheiro (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    local_chave TEXT NOT NULL,                 -- prédio do mapa (chave da base pública)
    andar INTEGER NOT NULL DEFAULT 0 CHECK (andar BETWEEN -3 AND 30),
    nome TEXT NOT NULL DEFAULT '',             -- ex.: "Banheiros do corredor norte"
    tipos TEXT NOT NULL DEFAULT '',            -- lista separada por vírgula: masculino, feminino, acessivel, familia, fraldario
    lon REAL,                                  -- ponto da porta (levantamento em campo); sem ponto, vale o centro do prédio
    lat REAL,
    observacao TEXT NOT NULL DEFAULT '',
    fonte TEXT NOT NULL DEFAULT '',            -- como foi levantado (campo, data)
    situacao TEXT NOT NULL DEFAULT 'publicado' CHECK (situacao IN ('rascunho', 'publicado', 'retirado')),
    verificado_em TEXT,
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX banheiro_local ON banheiro (local_chave, andar);

CREATE TABLE sala_importancia (
    sala_chave TEXT PRIMARY KEY,
    etiquetas TEXT NOT NULL DEFAULT '',        -- aula, laboratorio, pesquisa, atendimento, administrativo, apoio
    peso INTEGER NOT NULL DEFAULT 2 CHECK (peso BETWEEN 1 AND 3),
    observacao TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT ''
);

-- quem reporta: e-mail da UFAC confirmado por link de uso único (só o hash do link fica no banco)
CREATE TABLE relator (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    criado_em TEXT NOT NULL,
    confirmado_em TEXT,
    ultimo_uso_em TEXT
);
CREATE TABLE relator_link (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    criado_em TEXT NOT NULL,
    expira_em TEXT NOT NULL,
    usado_em TEXT
);
CREATE INDEX relator_link_email ON relator_link (email, criado_em);

CREATE TABLE ocorrencia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    protocolo TEXT NOT NULL UNIQUE,            -- OC-AAAA-NNNNN
    grupo TEXT NOT NULL CHECK (grupo IN ('estrutura', 'seguranca', 'outro')),
    categoria TEXT NOT NULL,
    situacao TEXT NOT NULL DEFAULT 'nova' CHECK (situacao IN ('nova', 'em_analise', 'encaminhada', 'resolvida', 'descartada')),
    lon REAL NOT NULL,
    lat REAL NOT NULL,
    precisao_m REAL,                           -- precisão do GPS, quando o lugar veio da localização
    origem_lugar TEXT NOT NULL DEFAULT 'mapa' CHECK (origem_lugar IN ('mapa', 'gps', 'sala', 'predio')),
    local_chave TEXT NOT NULL DEFAULT '',
    sala_chave TEXT NOT NULL DEFAULT '',
    andar INTEGER,
    descricao TEXT NOT NULL DEFAULT '',
    anonima INTEGER NOT NULL DEFAULT 0,
    relator_id INTEGER REFERENCES relator (id) ON DELETE SET NULL,
    acompanhamento_hash TEXT NOT NULL DEFAULT '',   -- código de acompanhamento da ocorrência anônima (só o hash)
    setor TEXT NOT NULL DEFAULT '',            -- prefcam, seguranca, nti, limpeza, outro
    responsavel TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    fechado_em TEXT,
    expira_em TEXT NOT NULL,                   -- some da camada pública depois disso (validade por categoria)
    publica_desde TEXT NOT NULL,               -- segurança: só aparece (como área aproximada) depois de um atraso
    confirmacoes INTEGER NOT NULL DEFAULT 0,
    votos_resolvido INTEGER NOT NULL DEFAULT 0,
    anonimizada_em TEXT,
    fotos_apagadas_em TEXT
);
CREATE INDEX ocorrencia_situacao ON ocorrencia (situacao, grupo, criado_em);
CREATE INDEX ocorrencia_relator ON ocorrencia (relator_id);

CREATE TABLE ocorrencia_foto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ocorrencia_id INTEGER NOT NULL REFERENCES ocorrencia (id) ON DELETE CASCADE,
    arquivo TEXT NOT NULL UNIQUE,              -- nome aleatório em DATA_DIR/ocorrencias (fora de static/)
    tipo TEXT NOT NULL CHECK (tipo IN ('image/jpeg', 'image/png', 'image/webp')),
    bytes INTEGER NOT NULL,
    largura INTEGER,
    altura INTEGER,
    criado_em TEXT NOT NULL
);
CREATE INDEX ocorrencia_foto_ocorrencia ON ocorrencia_foto (ocorrencia_id);

-- linha do tempo: criação, mudanças de situação e de setor, notas internas, votos e e-mails
CREATE TABLE ocorrencia_evento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ocorrencia_id INTEGER NOT NULL REFERENCES ocorrencia (id) ON DELETE CASCADE,
    quando TEXT NOT NULL,
    tipo TEXT NOT NULL,                        -- criada, situacao, setor, nota, voto, email, anonimizada, fotos
    de TEXT NOT NULL DEFAULT '',
    para TEXT NOT NULL DEFAULT '',
    texto TEXT NOT NULL DEFAULT '',
    interno INTEGER NOT NULL DEFAULT 0,        -- 1: só a equipe vê
    quem TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ocorrencia_evento_ocorrencia ON ocorrencia_evento (ocorrencia_id, quando);

-- um voto por pessoa e por ocorrência (chave = hash da sessão ou de quem reportou; nunca o IP)
CREATE TABLE ocorrencia_voto (
    ocorrencia_id INTEGER NOT NULL REFERENCES ocorrencia (id) ON DELETE CASCADE,
    chave TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('confirma', 'resolvido')),
    quando TEXT NOT NULL,
    PRIMARY KEY (ocorrencia_id, chave, tipo)
);

-- notificações no app: para quem reportou (mudança de situação) e para a equipe (ocorrência nova)
CREATE TABLE notificacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    para_tipo TEXT NOT NULL CHECK (para_tipo IN ('relator', 'equipe')),
    para_id INTEGER,                           -- relator.id (equipe: NULL, vale para quem tem a permissão)
    ocorrencia_id INTEGER REFERENCES ocorrencia (id) ON DELETE CASCADE,
    texto TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    lida_em TEXT
);
CREATE INDEX notificacao_para ON notificacao (para_tipo, para_id, lida_em);
