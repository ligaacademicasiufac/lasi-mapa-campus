-- Contas individuais, auditoria, caixa de saída de e-mails e histórico das rotinas (fase 2A).

CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    papel TEXT NOT NULL CHECK (papel IN ('admin', 'equipe', 'ocupacao', 'leitura')),
    senha_hash TEXT,                       -- NULL até a pessoa definir a senha pelo link de convite
    ativo INTEGER NOT NULL DEFAULT 1,
    sessao_versao INTEGER NOT NULL DEFAULT 1,   -- muda ao trocar a senha ou desativar: derruba as sessões abertas
    criado_em TEXT NOT NULL,
    senha_definida_em TEXT,
    ultimo_acesso_em TEXT
);

-- tentativas erradas de login (bloqueio de 15 min depois de 5 por e-mail ou por IP)
CREATE TABLE login_falhas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    ip TEXT NOT NULL DEFAULT ''            -- truncado (último octeto zerado)
);
CREATE INDEX login_falhas_quando ON login_falhas (quando);

-- links de uso único para definir ou redefinir a senha (guardamos só o hash do token)
CREATE TABLE redefinicoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    motivo TEXT NOT NULL DEFAULT 'redefinir' CHECK (motivo IN ('redefinir', 'convite')),
    criado_em TEXT NOT NULL,
    expira_em TEXT NOT NULL,
    usado_em TEXT
);

-- quem fez o quê e quando (login, mudanças nos fluxos da equipe, exclusões, exportações, configurações, contas)
CREATE TABLE auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando TEXT NOT NULL,
    usuario_id INTEGER,
    usuario TEXT NOT NULL DEFAULT '',      -- e-mail da conta, "modo local" ou "sistema"
    categoria TEXT NOT NULL DEFAULT 'cadastro',
    acao TEXT NOT NULL,
    detalhe TEXT NOT NULL DEFAULT '',
    ip TEXT NOT NULL DEFAULT ''            -- truncado
);
CREATE INDEX auditoria_quando ON auditoria (quando);
CREATE INDEX auditoria_categoria ON auditoria (categoria, quando);

-- o registro de mudanças da fase 1 vira auditoria (sem autor, porque havia uma senha única)
INSERT INTO auditoria (quando, usuario, categoria, acao, detalhe)
    SELECT quando, 'equipe (antes das contas)', 'cadastro', acao, detalhe FROM registro ORDER BY id;
DROP TABLE registro;

-- caixa de saída: nenhum e-mail é enviado dentro do pedido HTTP
CREATE TABLE emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    para TEXT NOT NULL,
    assunto TEXT NOT NULL,
    texto TEXT NOT NULL,
    referencia TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    situacao TEXT NOT NULL DEFAULT 'pendente' CHECK (situacao IN ('pendente', 'enviado', 'falhou', 'cancelado')),
    tentativas INTEGER NOT NULL DEFAULT 0,
    proxima_tentativa_em TEXT,
    ultimo_erro TEXT NOT NULL DEFAULT '',
    enviado_em TEXT
);
CREATE INDEX emails_situacao ON emails (situacao, proxima_tentativa_em);

-- cada execução de rotina (tarefas.py)
CREATE TABLE tarefas_execucoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tarefa TEXT NOT NULL,
    inicio TEXT NOT NULL,
    fim TEXT,
    situacao TEXT NOT NULL DEFAULT 'rodando' CHECK (situacao IN ('rodando', 'ok', 'erro')),
    resumo TEXT NOT NULL DEFAULT '',
    erro TEXT NOT NULL DEFAULT ''
);
CREATE INDEX tarefas_execucoes_tarefa ON tarefas_execucoes (tarefa, inicio);
