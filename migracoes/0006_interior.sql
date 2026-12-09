-- Pacote B (Guia): plantas internas desenhadas pela equipe no levantamento em campo, por prédio e andar.
-- Cada andar tem versões: rascunho -> em revisão -> publicada (aprovada pela administração do projeto).
-- A versão publicada anterior vira "substituida" e fica no histórico. O desenho (salas, corredores, portas,
-- escadas, rampas, elevadores, banheiros, entradas e âncoras de QR code) fica em JSON, em metros, num sistema
-- de coordenadas georreferenciado ao contorno do prédio no OpenStreetMap (origem e ângulo guardados no próprio JSON).
CREATE TABLE planta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    local_chave TEXT NOT NULL,                 -- prédio do mapa (chave da base pública)
    andar INTEGER NOT NULL CHECK (andar BETWEEN -3 AND 30),   -- 0 = térreo, -1 = subsolo
    versao INTEGER NOT NULL CHECK (versao >= 1),
    situacao TEXT NOT NULL DEFAULT 'rascunho'
        CHECK (situacao IN ('rascunho', 'em_revisao', 'publicada', 'substituida', 'descartada')),
    dados TEXT NOT NULL,                       -- JSON: georreferência e elementos
    fonte TEXT NOT NULL DEFAULT '',            -- como foi levantada (campo, data; planta da PREFCAM como referência)
    nota TEXT NOT NULL DEFAULT '',             -- o que mudou nesta versão
    nota_revisao TEXT NOT NULL DEFAULT '',     -- motivo da devolução, quando a revisão pede ajuste
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT '',
    enviado_em TEXT,
    enviado_por TEXT NOT NULL DEFAULT '',
    publicado_em TEXT,
    publicado_por TEXT NOT NULL DEFAULT '',
    UNIQUE (local_chave, andar, versao)
);
-- no máximo uma versão publicada e um rascunho aberto por andar
CREATE UNIQUE INDEX planta_uma_publicada ON planta (local_chave, andar) WHERE situacao = 'publicada';
CREATE UNIQUE INDEX planta_um_rascunho ON planta (local_chave, andar) WHERE situacao IN ('rascunho', 'em_revisao');
CREATE INDEX planta_situacao ON planta (situacao, local_chave);
-- imagem de fundo do editor (planta da PREFCAM ou foto da planta afixada): só a equipe vê, nunca vai ao público
-- (doc 10, seção 2: uso interno com termo de uso). O arquivo fica em DATA_DIR/plantas_fundo, fora de static/.
CREATE TABLE planta_fundo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    local_chave TEXT NOT NULL,
    andar INTEGER NOT NULL,
    arquivo TEXT NOT NULL UNIQUE,              -- nome gerado (aleatório) no disco
    tipo TEXT NOT NULL CHECK (tipo IN ('image/png', 'image/jpeg', 'image/webp')),
    bytes INTEGER NOT NULL,
    largura_px INTEGER,
    altura_px INTEGER,
    termo TEXT NOT NULL,                       -- referência do termo de uso interno (processo SEI, ofício ou e-mail)
    origem TEXT NOT NULL DEFAULT '',           -- de onde veio a imagem (ex.: PREFCAM, planta de 2019)
    ajuste TEXT NOT NULL DEFAULT '{}',         -- JSON: posição, largura em metros, rotação e opacidade no editor
    enviado_em TEXT NOT NULL,
    enviado_por TEXT NOT NULL DEFAULT '',
    removido_em TEXT,
    removido_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX planta_fundo_local ON planta_fundo (local_chave, andar);
