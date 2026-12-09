"""Configuração: variáveis de ambiente e um arquivo .env opcional (sem bibliotecas extras).

Nada de segredo fica no código. A lista completa, com comentários, está em .env.example.
"""
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
VERSAO = '2.0.0'
FUSO_ACRE = timezone(timedelta(hours=-5), 'UTC-05:00')   # Acre: UTC-5 fixo, sem horário de verão
TILES_OSM = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
AMBIENTES = ('desenvolvimento', 'producao', 'demonstracao')     # demonstracao: personas e dados de teste (demonstracao.py)
MODOS_EMAIL = ('arquivo', 'smtp', 'desligado')

# retenção por tipo de dado, em dias (LGPD; ver PRODUCAO.md, seção 7)
RETENCAO_PADRAO = {
    'AUDITORIA_RETENCAO_DIAS': 365,      # registro de auditoria
    'EMAILS_RETENCAO_DIAS': 30,          # destinatário dos e-mails enviados é apagado depois disso
    'AVISO_CONTATO_DIAS': 90,            # e-mail opcional de quem avisou um erro, mesmo com o aviso aberto
    'OCUPACAO_BRUTA_DIAS': 90,           # contagens brutas do piloto (doc 10, seção 7, regra 4)
    'LOGIN_FALHAS_DIAS': 30,             # tentativas de login erradas (e-mail e IP truncado)
    'TAREFAS_RETENCAO_DIAS': 180,        # histórico das rotinas
}


def agora():
    """Data e hora atuais no Acre (relógio do sistema)."""
    return datetime.now(FUSO_ACRE)


def hoje():
    return agora().date()


def carregar_env(caminho=None):
    """Lê um .env simples (CHAVE=valor por linha). Não sobrescreve o que já está no ambiente."""
    caminho = Path(caminho) if caminho else PASTA / '.env'
    if not caminho.is_file():
        return
    for linha in caminho.read_text(encoding='utf-8').splitlines():
        linha = linha.strip()
        if not linha or linha.startswith('#') or '=' not in linha:
            continue
        chave, valor = linha.split('=', 1)
        chave, valor = chave.strip(), valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in '"\'':
            valor = valor[1:-1]
        if chave:
            os.environ.setdefault(chave, valor)


def _caminho(valor):
    """Caminho relativo vale a partir da pasta do MVP (o demonstrar.bat passa DB_PATH=data\\demonstracao.db)."""
    if not valor:
        return valor
    p = Path(valor)
    return str(p if p.is_absolute() else PASTA / p)


def _int(valor, padrao):
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return padrao


def ler_config():
    """Dicionário de configuração a partir do ambiente. Variável vazia vale como não definida."""
    def env(chave, padrao=''):
        valor = os.environ.get(chave, '').strip()
        return valor if valor else padrao

    ambiente = env('AMBIENTE', 'desenvolvimento').lower()
    producao = ambiente == 'producao'
    demonstracao = ambiente == 'demonstracao'
    tiles = env('TILE_URL', TILES_OSM)
    # demonstração: extratos copiados, arquivos enviados, backups, logs e e-mails ficam em data/demonstracao (fora do Git)
    dados = _caminho(env('DATA_DIR', str(PASTA / 'data' / 'demonstracao'))) if demonstracao else env('DATA_DIR', str(PASTA / 'data'))
    cfg = {
        'AMBIENTE': ambiente,
        'PRODUCAO': producao,
        'HOST': env('HOST', '127.0.0.1'),
        'PORT': _int(env('PORT', '5037'), 5037),
        'ADMIN_PASSWORD': env('ADMIN_PASSWORD', ''),          # não é mais usado (contas individuais); o pré-voo avisa
        'SECRET_KEY': env('SECRET_KEY', ''),
        'BASE_URL': env('BASE_URL', '').rstrip('/'),
        'TILE_URL': '' if tiles.lower() in ('off', 'nao', 'não', '0') else tiles,
        'TILE_DIR': env('TILE_DIR', ''),
        'DATA_DIR': dados,
        'DB_PATH': _caminho(env('DB_PATH', '')) if demonstracao else env('DB_PATH', ''),
        'DEMO_PUBLICA': env('DEMO_PUBLICA', '0') == '1',      # demonstração com HOST fora do computador (PRODUCAO.md)
        'TRUST_PROXY': env('TRUST_PROXY', '0') == '1',
        'COOKIE_SECURE': env('COOKIE_SECURE', '1' if producao else '0') == '1',
        'EMAIL_MODO': env('EMAIL_MODO', 'smtp' if producao else 'arquivo').lower(),
        'EMAIL_DIR': env('EMAIL_DIR', str(Path(dados) / 'outbox')),
        'SMTP_HOST': env('SMTP_HOST', ''),
        'SMTP_PORT': _int(env('SMTP_PORT', '587'), 587),
        'SMTP_USER': env('SMTP_USER', ''),
        'SMTP_PASSWORD': env('SMTP_PASSWORD', ''),
        'SMTP_FROM': env('SMTP_FROM', ''),
        'SMTP_SEGURANCA': env('SMTP_SEGURANCA', 'starttls').lower(),
        'EMAIL_EQUIPE': env('EMAIL_EQUIPE', ''),             # caixa institucional da equipe (opcional, recebe alertas)
        'BACKUP_DIR': env('BACKUP_DIR', str(Path(dados) / 'backups')),
        'BACKUP_MANTER_DIAS': _int(env('BACKUP_MANTER_DIAS', '14'), 14),
        'LOG_DIR': env('LOG_DIR', str(Path(dados) / 'logs')),
        'LOG_NIVEL': env('LOG_NIVEL', 'INFO').upper(),
        'WAITRESS_THREADS': _int(env('WAITRESS_THREADS', '8'), 8),
        'SENSOR_OFFLINE_MIN': _int(env('SENSOR_OFFLINE_MIN', '30'), 30),
        'OVERPASS_URL': env('OVERPASS_URL', ''),
    }
    for chave, padrao in RETENCAO_PADRAO.items():
        cfg[chave] = _int(env(chave, str(padrao)), padrao)
    return cfg


def completa(sobrescrever=None):
    """Configuração com os caminhos derivados (banco, backups, logs, e-mails) que o app, o servidor e as rotinas usam."""
    carregar_env()
    cfg = ler_config()
    cfg.update(sobrescrever or {})
    pasta = Path(cfg['DATA_DIR'])
    if not cfg.get('DB_PATH'):
        cfg['DB_PATH'] = str(PASTA / 'data' / 'demonstracao.db') if cfg.get('AMBIENTE') == 'demonstracao' else str(pasta / 'mapa.db')
    for chave, padrao in (('BACKUP_DIR', 'backups'), ('LOG_DIR', 'logs'), ('EMAIL_DIR', 'outbox')):
        if not cfg.get(chave):
            cfg[chave] = str(pasta / padrao)
    cfg['PRODUCAO'] = cfg.get('AMBIENTE') == 'producao'
    if cfg.get('AMBIENTE') == 'demonstracao' and cfg.get('EMAIL_MODO') == 'smtp':
        cfg['EMAIL_MODO'] = 'arquivo'          # a demonstração nunca manda e-mail de verdade: tudo fica na caixa de saída
    return cfg


def chave_secreta(pasta_dados, valor=''):
    """SECRET_KEY do ambiente ou uma chave gerada uma vez em data/.secret_key (só para desenvolvimento)."""
    if valor:
        return valor
    arquivo = Path(pasta_dados) / '.secret_key'
    if arquivo.is_file():
        chave = arquivo.read_text(encoding='utf-8').strip()
        if chave:
            return chave
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    chave = secrets.token_hex(32)
    arquivo.write_text(chave, encoding='utf-8')
    return chave
