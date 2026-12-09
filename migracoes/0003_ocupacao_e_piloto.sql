-- Ocupação planejada (doc 10, seção 6) e piloto de ocupação em tempo real (doc 10, seção 7).

-- um período letivo importado (distribuição do NURCA por turno ou grade em CSV)
CREATE TABLE periodo_letivo (
    periodo TEXT PRIMARY KEY,              -- ex.: 2026.2
    documento TEXT NOT NULL DEFAULT '',    -- título e data do documento de origem
    data_documento TEXT,
    inicio TEXT,                           -- datas do período no calendário acadêmico (a equipe informa)
    fim TEXT,
    importado_em TEXT NOT NULL
);

-- ocupacao_planejada do doc 10: sala, dia, início, fim, período e origem. Sem nomes de estudantes ou docentes.
CREATE TABLE ocupacao_planejada (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    periodo TEXT NOT NULL,
    sala_chave TEXT NOT NULL,
    bloco TEXT NOT NULL DEFAULT '',        -- bloco como a fonte chama (agrupa o mapa de calor)
    dia_semana INTEGER NOT NULL CHECK (dia_semana BETWEEN 0 AND 6),   -- 0 = segunda-feira
    inicio TEXT NOT NULL,                  -- HH:MM
    fim TEXT NOT NULL,
    turno TEXT NOT NULL DEFAULT '',
    curso TEXT NOT NULL DEFAULT '',        -- curso ou turma
    origem TEXT NOT NULL CHECK (origem IN ('nurca_turno', 'grade_csv'))
);
CREATE INDEX ocupacao_planejada_periodo ON ocupacao_planejada (periodo, origem);
CREATE INDEX ocupacao_planejada_sala ON ocupacao_planejada (sala_chave, dia_semana);

-- contador do piloto (ESP32 com PIR ou ToF, exportação agregada de Wi-Fi do NTI ou check-in)
CREATE TABLE sensor (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    sala_chave TEXT NOT NULL,
    metodo TEXT NOT NULL CHECK (metodo IN ('wifi_agregado', 'pir', 'tof', 'checkin')),
    capacidade_ref INTEGER,                -- base das faixas; sem ela usa a capacidade do cadastro da sala
    fator REAL NOT NULL DEFAULT 1.0,       -- calibração do Wi-Fi: dispositivos por pessoa (dispositivo não é pessoa)
    janela_min INTEGER NOT NULL DEFAULT 15,
    funcionamento TEXT NOT NULL DEFAULT 'seg-sex 07:00-22:30',
    token_hash TEXT NOT NULL DEFAULT '',
    token_criado_em TEXT,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL,
    ultimo_envio_em TEXT,
    alerta_offline_em TEXT
);

-- ocupacao_observada do doc 10: só o valor agregado da janela, nunca identificador de dispositivo
CREATE TABLE ocupacao_observada (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_id INTEGER NOT NULL REFERENCES sensor (id) ON DELETE CASCADE,
    sala_chave TEXT NOT NULL,
    janela_inicio TEXT NOT NULL,
    janela_fim TEXT NOT NULL,
    metodo TEXT NOT NULL,
    valor INTEGER NOT NULL CHECK (valor >= 0),
    -- faixas do doc 10; "ocupado" é a única faixa possível de presença do PIR (ele não conta pessoas)
    faixa TEXT NOT NULL CHECK (faixa IN ('vazio', 'baixo', 'medio', 'alto', 'ocupado')),
    recebido_em TEXT NOT NULL,
    origem TEXT NOT NULL DEFAULT 'api' CHECK (origem IN ('api', 'importacao'))
);
CREATE UNIQUE INDEX ocupacao_observada_janela ON ocupacao_observada (sensor_id, janela_inicio);
CREATE INDEX ocupacao_observada_sala ON ocupacao_observada (sala_chave, janela_inicio);

-- série agregada por hora (mantida depois que as contagens brutas vencem)
CREATE TABLE ocupacao_hora (
    sala_chave TEXT NOT NULL,
    hora TEXT NOT NULL,                    -- AAAA-MM-DDTHH, horário do Acre
    leituras INTEGER NOT NULL,
    media REAL NOT NULL,
    maximo INTEGER NOT NULL,
    minutos_com_dado INTEGER NOT NULL,
    faixa TEXT NOT NULL,
    PRIMARY KEY (sala_chave, hora)
);

-- aprovações e autorizações que o planejamento exige antes de agir (RIPD, dicionário, QR, exclusões...)
CREATE TABLE aprovacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,
    data TEXT NOT NULL,
    quem_aprovou TEXT NOT NULL,            -- setor ou instância (PREFCAM, Procuradoria, direção do CCET...)
    referencia TEXT NOT NULL,              -- processo SEI, despacho, ata ou e-mail institucional
    observacao TEXT NOT NULL DEFAULT '',
    registrado_em TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT '',
    revogada_em TEXT
);
CREATE INDEX aprovacao_tipo ON aprovacao (tipo, data);

-- incidentes de dados pessoais (K11) e o plano de resposta do doc 09, seção 2
CREATE TABLE incidente (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    descricao TEXT NOT NULL,
    dados_afetados TEXT NOT NULL DEFAULT '',
    exposto_para TEXT NOT NULL DEFAULT '',
    coordenacao_nti_avisados_em TEXT,
    encarregado_comunicado_em TEXT,
    causa_corrigida_em TEXT,
    suspendeu_piloto INTEGER NOT NULL DEFAULT 0,
    situacao TEXT NOT NULL DEFAULT 'aberto' CHECK (situacao IN ('aberto', 'encerrado')),
    registrado_em TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT ''
);
