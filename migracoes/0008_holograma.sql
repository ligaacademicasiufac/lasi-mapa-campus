-- Guia 3D ("holograma"), pedido da equipe LASI de 07/12/2026: quem lê o QR code de uma porta ou de um prédio vê, no
-- celular, um personagem 3D contando a história publicada do lugar (pacote C) e cartões com fatos reais do cadastro.
-- Opcional: o vídeo de uma pessoa real, gravado com fundo verde e com a autorização assinada (termo do pacote C).
-- Tudo começa vazio. Sem linha aqui, o lugar com história publicada já tem o guia automático (história mais recente e
-- fatos padrão); a linha guarda a escolha da equipe e o que a coordenação publicou.

-- uma linha por lugar: o rascunho da equipe (historia_id, fatos, video_id) e a cópia publicada (JSON em "publicado")
CREATE TABLE holograma_guia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alvo_tipo TEXT NOT NULL CHECK (alvo_tipo IN ('local', 'sala', 'ponto')),
    alvo_chave TEXT NOT NULL,
    historia_id INTEGER REFERENCES historia (id) ON DELETE SET NULL,  -- história que o guia conta (NULL: a publicada mais recente)
    fatos TEXT NOT NULL DEFAULT '[]',          -- JSON: chaves dos fatos automáticos escolhidos e fatos escritos pela equipe
    video_id INTEGER,                          -- vídeo de pessoa (holograma_video.id) ou NULL
    situacao TEXT NOT NULL DEFAULT 'rascunho' CHECK (situacao IN ('rascunho', 'publicado', 'retirado')),
    publicado TEXT,                            -- JSON do que está no ar: {"historia_id", "fatos", "video_id"}
    alterado_depois INTEGER NOT NULL DEFAULT 0, -- o rascunho mudou depois da última publicação
    publicado_em TEXT,
    publicado_por TEXT NOT NULL DEFAULT '',
    retirado_em TEXT,
    motivo_retirada TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT '',
    UNIQUE (alvo_tipo, alvo_chave)
);

-- vídeo de uma pessoa real para aparecer como "holograma" (fundo verde tirado no navegador). Arquivo em
-- DATA_DIR/uploads/holograma, fora de static/, com nome aleatório; tipo conferido pelo conteúdo (MP4 ou WebM).
-- Só vai ao público ligado a uma autorização assinada do pacote C com voz e imagem; revogada, o arquivo é apagado.
CREATE TABLE holograma_video (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guia_id INTEGER NOT NULL REFERENCES holograma_guia (id) ON DELETE CASCADE,
    historia_id INTEGER NOT NULL REFERENCES historia (id) ON DELETE CASCADE,
    autorizacao_id INTEGER REFERENCES historia_autorizacao (id) ON DELETE SET NULL,
    arquivo TEXT NOT NULL UNIQUE,
    mime TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    codec TEXT NOT NULL DEFAULT '',            -- avc1, hvc1, vp8, vp9, av01 (lido do arquivo)
    largura_px INTEGER,
    altura_px INTEGER,
    duracao_s REAL,
    transcricao TEXT NOT NULL DEFAULT '',      -- o que a pessoa fala (legendas; obrigatória para publicar)
    cor_chave TEXT NOT NULL DEFAULT '#00b140', -- cor do fundo que sai (chroma key)
    tolerancia REAL NOT NULL DEFAULT 0.12,
    nome_original TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    apagado_em TEXT,                           -- o arquivo saiu do disco (troca, pedido da equipe ou autorização revogada)
    motivo_apagado TEXT NOT NULL DEFAULT ''
);
CREATE INDEX holograma_video_guia ON holograma_video (guia_id, apagado_em);

-- envio do vídeo em partes de até 1 MB (os limites de 3 MB do app e de 4 MB do proxy continuam valendo por pedido)
CREATE TABLE holograma_envio (
    token TEXT PRIMARY KEY,
    guia_id INTEGER NOT NULL REFERENCES holograma_guia (id) ON DELETE CASCADE,
    total INTEGER NOT NULL,
    recebido INTEGER NOT NULL DEFAULT 0,
    partes INTEGER NOT NULL DEFAULT 0,
    nome_original TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT ''
);
