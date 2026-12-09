-- Pacote C (Acervo), pedido da equipe LASI de 05/12/2026: histórias dos lugares (com autorização por escrito de quem
-- aparece ou narra), pedidos do público sobre uma história, envio de gravações em partes e patrimônio por sala
-- (uso interno). Tudo começa vazio.

-- papel novo "patrimonio" (quem cuida do patrimônio). O SQLite não muda um CHECK: a tabela de contas é refeita
-- com as mesmas colunas e linhas (migracoes.py roda com foreign_keys OFF; redefinicoes continua apontando para usuarios).
CREATE TABLE usuarios_novo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    papel TEXT NOT NULL CHECK (papel IN ('admin', 'equipe', 'ocupacao', 'leitura', 'patrimonio')),
    senha_hash TEXT,
    ativo INTEGER NOT NULL DEFAULT 1,
    sessao_versao INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL,
    senha_definida_em TEXT,
    ultimo_acesso_em TEXT
);
INSERT INTO usuarios_novo (id, nome, email, papel, senha_hash, ativo, sessao_versao, criado_em, senha_definida_em, ultimo_acesso_em)
    SELECT id, nome, email, papel, senha_hash, ativo, sessao_versao, criado_em, senha_definida_em, ultimo_acesso_em FROM usuarios;
-- o contador do AUTOINCREMENT continua de onde estava (um id de conta nunca é reaproveitado na auditoria)
INSERT INTO sqlite_sequence (name, seq)
    SELECT 'usuarios_novo', seq FROM sqlite_sequence WHERE name = 'usuarios'
    AND NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'usuarios_novo');
UPDATE sqlite_sequence SET seq = MAX(seq, COALESCE((SELECT s.seq FROM sqlite_sequence s WHERE s.name = 'usuarios'), 0))
    WHERE name = 'usuarios_novo';
DROP TABLE usuarios;
ALTER TABLE usuarios_novo RENAME TO usuarios;

-- história de um prédio, sala ou ponto. Só aparece no site quando a coordenação publica.
CREATE TABLE historia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alvo_tipo TEXT NOT NULL CHECK (alvo_tipo IN ('local', 'sala', 'ponto')),
    alvo_chave TEXT NOT NULL,
    titulo TEXT NOT NULL,
    resumo TEXT NOT NULL DEFAULT '',            -- uma ou duas frases, no topo da página
    texto TEXT NOT NULL DEFAULT '',             -- a história escrita (é o que a voz sintética lê quando não há gravação)
    transcricao TEXT NOT NULL DEFAULT '',       -- transcrição da gravação (obrigatória quando há gravação)
    narracao TEXT NOT NULL DEFAULT 'sintetica' CHECK (narracao IN ('sintetica', 'gravacao')),
    periodo TEXT NOT NULL DEFAULT '',           -- época de que a história fala (texto livre: "1964", "anos 1980")
    fontes TEXT NOT NULL DEFAULT '[]',          -- JSON: [{"titulo", "url", "acesso"}]
    origem TEXT NOT NULL DEFAULT 'equipe' CHECK (origem IN ('equipe', 'fonte_publica')),
    semente TEXT,                               -- chave da história de fonte pública importada (data/historias_fontes.json)
    situacao TEXT NOT NULL DEFAULT 'rascunho' CHECK (situacao IN ('rascunho', 'revisao', 'publicada', 'retirada')),
    nota_revisao TEXT NOT NULL DEFAULT '',      -- o que a coordenação pediu para ajustar
    motivo_retirada TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT '',
    enviado_em TEXT,
    publicado_em TEXT,
    publicado_por TEXT NOT NULL DEFAULT '',
    retirado_em TEXT
);
CREATE INDEX historia_alvo ON historia (alvo_tipo, alvo_chave, situacao);
CREATE UNIQUE INDEX historia_semente ON historia (semente) WHERE semente IS NOT NULL;

-- autorização por escrito de uma pessoa (Código Civil, art. 20; LGPD, arts. 7 e 11; Lei nº 9.610/1998 para o texto
-- narrado). O termo é gerado pelo app, assinado em papel e guardado digitalizado (fora de static/).
CREATE TABLE historia_autorizacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    historia_id INTEGER NOT NULL REFERENCES historia (id) ON DELETE CASCADE,
    pessoa_nome TEXT NOT NULL,
    menor_de_idade INTEGER NOT NULL DEFAULT 0,
    responsavel_nome TEXT NOT NULL DEFAULT '',  -- quem assina por quem tem menos de 18 anos (LGPD, art. 14)
    contato TEXT NOT NULL DEFAULT '',           -- opcional, só a equipe vê; apagado na revogação
    usa_voz INTEGER NOT NULL DEFAULT 0,
    usa_imagem INTEGER NOT NULL DEFAULT 0,
    usa_texto INTEGER NOT NULL DEFAULT 0,
    usa_nome INTEGER NOT NULL DEFAULT 1,
    dados_sensiveis INTEGER NOT NULL DEFAULT 0, -- a história fala de saúde, religião, opinião política etc. (LGPD, art. 11)
    situacao TEXT NOT NULL DEFAULT 'pendente' CHECK (situacao IN ('pendente', 'assinada', 'revogada')),
    assinada_em TEXT,
    termo_arquivo TEXT,                         -- termo assinado digitalizado (PDF ou imagem)
    termo_mime TEXT,
    termo_bytes INTEGER,
    termo_sha256 TEXT,
    referencia TEXT NOT NULL DEFAULT '',        -- onde está o papel (pasta da LASI, processo SEI)
    revogada_em TEXT,
    revogacao_meio TEXT NOT NULL DEFAULT '',
    revogacao_registrada_por TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX historia_autorizacao_historia ON historia_autorizacao (historia_id, situacao);

-- gravação e fotos da história (arquivos em DATA_DIR/acervo, servidos por rota com o tipo certo)
CREATE TABLE historia_midia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    historia_id INTEGER NOT NULL REFERENCES historia (id) ON DELETE CASCADE,
    tipo TEXT NOT NULL CHECK (tipo IN ('audio', 'foto')),
    arquivo TEXT NOT NULL UNIQUE,
    mime TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    largura_px INTEGER,
    altura_px INTEGER,
    duracao_s REAL,
    legenda TEXT NOT NULL DEFAULT '',           -- foto: o que ela mostra (texto alternativo)
    credito TEXT NOT NULL DEFAULT '',           -- foto: autor ou acervo
    licenca TEXT NOT NULL DEFAULT '',
    com_pessoas INTEGER NOT NULL DEFAULT 0,     -- aparece pessoa identificável: exige autorização assinada
    gravado_no_navegador INTEGER NOT NULL DEFAULT 0,
    ordem INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT '',
    apagado_em TEXT,                            -- o arquivo foi apagado do disco (ex.: autorização revogada)
    motivo_apagado TEXT NOT NULL DEFAULT ''
);
CREATE INDEX historia_midia_historia ON historia_midia (historia_id, tipo);
CREATE TABLE historia_midia_autorizacao (
    midia_id INTEGER NOT NULL REFERENCES historia_midia (id) ON DELETE CASCADE,
    autorizacao_id INTEGER NOT NULL REFERENCES historia_autorizacao (id) ON DELETE CASCADE,
    PRIMARY KEY (midia_id, autorizacao_id)
);

-- pedido do público na página da história (retirada ou correção). E-mail opcional, apagado ao encerrar ou em 90 dias.
CREATE TABLE historia_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    protocolo TEXT NOT NULL UNIQUE,
    historia_id INTEGER NOT NULL REFERENCES historia (id) ON DELETE CASCADE,
    tipo TEXT NOT NULL CHECK (tipo IN ('retirada', 'correcao')),
    descricao TEXT NOT NULL,
    contato TEXT NOT NULL DEFAULT '',
    situacao TEXT NOT NULL DEFAULT 'aberto' CHECK (situacao IN ('aberto', 'encerrado')),
    nota_equipe TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    encerrado_em TEXT
);
CREATE INDEX historia_pedido_situacao ON historia_pedido (situacao, criado_em);

-- envio de uma gravação em partes de até 1 MB (até 15 MB no total): os limites de 3 MB do app e de 4 MB do waitress
-- e do proxy continuam valendo para cada pedido
CREATE TABLE acervo_envio (
    token TEXT PRIMARY KEY,
    historia_id INTEGER NOT NULL REFERENCES historia (id) ON DELETE CASCADE,
    total INTEGER NOT NULL,
    recebido INTEGER NOT NULL DEFAULT 0,
    partes INTEGER NOT NULL DEFAULT 0,
    nome_original TEXT NOT NULL DEFAULT '',
    duracao_s REAL,
    gravado_no_navegador INTEGER NOT NULL DEFAULT 0,
    autorizacao_id INTEGER,
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT ''
);

-- patrimônio por sala (uso interno: nunca em página pública nem nos dados abertos)
CREATE TABLE patrimonio_importacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    arquivo_nome TEXT NOT NULL,
    linhas INTEGER NOT NULL,
    criados INTEGER NOT NULL,
    atualizados INTEGER NOT NULL,
    ignorados INTEGER NOT NULL,
    mapeamento TEXT NOT NULL DEFAULT '{}',      -- JSON: campo do app -> coluna do arquivo
    importado_em TEXT NOT NULL,
    importado_por TEXT NOT NULL DEFAULT ''
);
CREATE TABLE patrimonio_bem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tombamento TEXT NOT NULL UNIQUE,            -- número da plaqueta de tombamento
    descricao TEXT NOT NULL,
    categoria TEXT NOT NULL DEFAULT '',
    marca TEXT NOT NULL DEFAULT '',
    modelo TEXT NOT NULL DEFAULT '',
    numero_serie TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL DEFAULT '' CHECK (estado IN ('', 'novo', 'bom', 'regular', 'ruim', 'inservivel')),
    situacao TEXT NOT NULL DEFAULT 'em_uso' CHECK (situacao IN ('em_uso', 'ocioso', 'em_manutencao', 'baixado')),
    setor_responsavel TEXT NOT NULL DEFAULT '',
    data_aquisicao TEXT,
    valor REAL,                                 -- opcional (R$)
    sala_chave TEXT NOT NULL DEFAULT '',        -- sala do mapa onde o bem está registrado
    local_texto TEXT NOT NULL DEFAULT '',       -- localização como veio do sistema de patrimônio
    observacoes TEXT NOT NULL DEFAULT '',
    ultima_conferencia TEXT,
    origem TEXT NOT NULL DEFAULT 'equipe' CHECK (origem IN ('equipe', 'importacao')),
    importacao_id INTEGER REFERENCES patrimonio_importacao (id),
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    atualizado_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX patrimonio_bem_sala ON patrimonio_bem (sala_chave);
CREATE TABLE patrimonio_foto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bem_id INTEGER NOT NULL REFERENCES patrimonio_bem (id) ON DELETE CASCADE,
    arquivo TEXT NOT NULL UNIQUE,
    mime TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    largura_px INTEGER,
    altura_px INTEGER,
    criado_em TEXT NOT NULL,
    criado_por TEXT NOT NULL DEFAULT ''
);
-- conferência do inventário de uma sala no celular, assinada por quem conferiu
CREATE TABLE patrimonio_conferencia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sala_chave TEXT NOT NULL,
    situacao TEXT NOT NULL DEFAULT 'aberta' CHECK (situacao IN ('aberta', 'concluida')),
    iniciada_em TEXT NOT NULL,
    iniciada_por TEXT NOT NULL DEFAULT '',
    concluida_em TEXT,
    concluida_por TEXT NOT NULL DEFAULT '',
    conferente_nome TEXT NOT NULL DEFAULT '',
    conferente_setor TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX patrimonio_conferencia_sala ON patrimonio_conferencia (sala_chave, situacao);
CREATE TABLE patrimonio_conferencia_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conferencia_id INTEGER NOT NULL REFERENCES patrimonio_conferencia (id) ON DELETE CASCADE,
    bem_id INTEGER REFERENCES patrimonio_bem (id) ON DELETE SET NULL,
    tombamento TEXT NOT NULL,
    resultado TEXT NOT NULL CHECK (resultado IN ('encontrado', 'nao_encontrado', 'outra_sala', 'estado_mudou', 'novo')),
    estado_novo TEXT NOT NULL DEFAULT '',
    descricao TEXT NOT NULL DEFAULT '',         -- bem novo (sem cadastro): o que é
    observacao TEXT NOT NULL DEFAULT '',
    marcado_em TEXT NOT NULL,
    marcado_por TEXT NOT NULL DEFAULT '',
    UNIQUE (conferencia_id, tombamento)
);
-- resumo de recursos que a equipe escolhe mostrar na página pública da sala (ex.: "Projetor: sim").
-- Só a categoria e o rótulo; nenhum dado do bem vai ao público.
CREATE TABLE patrimonio_resumo_publico (
    categoria TEXT PRIMARY KEY,
    rotulo TEXT NOT NULL,
    definido_em TEXT NOT NULL,
    definido_por TEXT NOT NULL DEFAULT ''
);
