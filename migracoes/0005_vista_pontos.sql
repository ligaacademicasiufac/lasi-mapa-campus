-- Pacote A da expansão (05/12/2026): vista do campus, estacionamentos, pesquisa e pontos que o OSM não tem.
-- Tudo começa vazio: as linhas vêm do levantamento em campo e do cadastro da equipe.
-- pontos cadastrados pela equipe (reprografia, cantinas, pontos de táxi...), com horário, fotos e fonte
CREATE TABLE ponto_equipe (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria TEXT NOT NULL,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    local_chave TEXT NOT NULL DEFAULT '',      -- prédio do mapa onde fica (opcional)
    andar INTEGER,
    lon REAL,                                  -- posição: GPS no local ou o centro do prédio
    lat REAL,
    horario TEXT NOT NULL DEFAULT '',
    acessivel TEXT NOT NULL DEFAULT '' CHECK (acessivel IN ('', 'sim', 'nao', 'parcial')),
    fonte TEXT NOT NULL,                       -- ex.: levantamento em campo em 06/12/2026; página do setor
    fonte_url TEXT NOT NULL DEFAULT '',
    situacao TEXT NOT NULL DEFAULT 'rascunho' CHECK (situacao IN ('rascunho', 'publicado', 'retirado')),
    verificado_em TEXT,                        -- AAAA-MM-DD, conferido no local
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ponto_equipe_situacao ON ponto_equipe (situacao, categoria);
-- fotos dos pontos: arquivo em DATA_DIR/uploads/pontos (fora de static/), conferido pelo conteúdo, sem metadados
CREATE TABLE ponto_foto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ponto_id INTEGER NOT NULL REFERENCES ponto_equipe (id) ON DELETE CASCADE,
    arquivo TEXT NOT NULL UNIQUE,              -- nome aleatório gerado pelo app
    tipo TEXT NOT NULL CHECK (tipo IN ('image/jpeg', 'image/png', 'image/webp')),
    bytes INTEGER NOT NULL,
    largura INTEGER,
    altura INTEGER,
    descricao TEXT NOT NULL DEFAULT '',        -- texto alternativo
    credito TEXT NOT NULL,                     -- quem fez a foto (setor ou projeto)
    licenca TEXT NOT NULL,
    sem_pessoas INTEGER NOT NULL DEFAULT 1 CHECK (sem_pessoas = 1),   -- foto com pessoa identificável não entra aqui
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ponto_foto_ponto ON ponto_foto (ponto_id);
-- levantamento em campo dos estacionamentos do OSM: o que o OSM não tem (vagas, vagas reservadas, cobertura, acesso)
CREATE TABLE estacionamento_levantamento (
    osm TEXT PRIMARY KEY,                      -- way/123 ou relation/123 do OpenStreetMap
    vagas_total INTEGER CHECK (vagas_total IS NULL OR vagas_total BETWEEN 0 AND 5000),
    vagas_pcd INTEGER CHECK (vagas_pcd IS NULL OR vagas_pcd >= 0),
    vagas_idosos INTEGER CHECK (vagas_idosos IS NULL OR vagas_idosos >= 0),
    vagas_moto INTEGER CHECK (vagas_moto IS NULL OR vagas_moto >= 0),
    coberto TEXT NOT NULL DEFAULT '' CHECK (coberto IN ('', 'sim', 'nao', 'parcial')),
    acesso TEXT NOT NULL DEFAULT '' CHECK (acesso IN ('', 'livre', 'servidores', 'restrito')),
    cobranca TEXT NOT NULL DEFAULT '' CHECK (cobranca IN ('', 'sim', 'nao')),
    observacoes TEXT NOT NULL DEFAULT '',
    levantado_em TEXT NOT NULL,                -- AAAA-MM-DD
    levantado_por TEXT NOT NULL DEFAULT ''
);
-- categoria do prédio definida pela equipe (vale mais que a das fontes; a tela mostra de onde veio)
CREATE TABLE predio_categoria (
    local_chave TEXT PRIMARY KEY,
    categoria TEXT NOT NULL,
    observacao TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT ''
);
-- prédio de cada laboratório multiusuário da PROPPI, conferido no local (local_chave vazio = não está num prédio do mapa)
CREATE TABLE laboratorio_local (
    chave TEXT PRIMARY KEY,                    -- chave do laboratório em data/proppi_laboratorios.json
    local_chave TEXT NOT NULL DEFAULT '',
    andar INTEGER,
    sala TEXT NOT NULL DEFAULT '',
    observacao TEXT NOT NULL DEFAULT '',
    conferido_em TEXT NOT NULL,
    conferido_por TEXT NOT NULL DEFAULT ''
);
