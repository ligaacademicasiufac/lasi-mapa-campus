"""Caixa de saída de e-mails. Os pedidos HTTP só enfileiram; a rotina `python tarefas.py emails` envia.

EMAIL_MODO:
- arquivo (padrão em desenvolvimento): grava um .eml em data/outbox/ e marca como enviado;
- smtp: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, SMTP_SEGURANCA (starttls, ssl ou nenhuma);
- desligado: nada sai; as mensagens ficam pendentes.
Tentativas com espera crescente (5, 10, 20, 40 min); depois de 5 falhas a mensagem fica como "falhou".
"""
import re
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

import config
import db

MAX_TENTATIVAS = 5
ESPERA_BASE_MIN = 5
RE_EMAIL = re.compile(r'^[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}$')
SITUACOES = {'pendente': 'Pendente', 'enviado': 'Enviado', 'falhou': 'Falhou', 'cancelado': 'Cancelado'}
RODAPE = ('\n\n--\nMapa do Campus, projeto 3.7 da LASI (Liga Acadêmica de Sistemas de Informação) da UFAC.\n'
          'Mensagem automática.')


def enfileirar(para, assunto, texto, referencia=''):
    """Põe a mensagem na fila. Devolve o id ou None se o endereço é inválido."""
    para = (para or '').strip()
    if not RE_EMAIL.match(para) or len(para) > 200:
        return None
    cur = db.executar('INSERT INTO emails (para, assunto, texto, referencia, criado_em, situacao) VALUES (?, ?, ?, ?, ?, ?)',
                      (para, assunto[:200], texto + RODAPE, referencia[:120], db.agora_iso(), 'pendente'))
    return cur.lastrowid


def _remetente(cfg):
    return cfg.get('SMTP_FROM') or 'Mapa do Campus <nao-responda@mapa-campus.invalid>'


def montar(cfg, linha):
    msg = EmailMessage()
    msg['From'] = _remetente(cfg)
    msg['To'] = linha['para']
    msg['Subject'] = linha['assunto']
    msg['Date'] = formatdate(localtime=False)
    msg['Message-ID'] = make_msgid(domain='mapa-campus.local')
    msg['Auto-Submitted'] = 'auto-generated'
    msg.set_content(linha['texto'], charset='utf-8')
    return msg


def _enviar_smtp(cfg, msg):
    seg = cfg.get('SMTP_SEGURANCA', 'starttls')
    host, porta = cfg.get('SMTP_HOST'), int(cfg.get('SMTP_PORT') or 587)
    if not host:
        raise RuntimeError('SMTP_HOST não definido')
    contexto = ssl.create_default_context()
    if seg == 'ssl':
        servidor = smtplib.SMTP_SSL(host, porta, timeout=20, context=contexto)
    else:
        servidor = smtplib.SMTP(host, porta, timeout=20)
    try:
        if seg == 'starttls':
            servidor.starttls(context=contexto)
        if cfg.get('SMTP_USER'):
            servidor.login(cfg['SMTP_USER'], cfg.get('SMTP_PASSWORD', ''))
        servidor.send_message(msg)
    finally:
        try:
            servidor.quit()
        except (smtplib.SMTPException, OSError):
            pass


def _gravar_arquivo(cfg, linha, msg):
    pasta = Path(cfg.get('EMAIL_DIR') or Path(cfg['DATA_DIR']) / 'outbox')
    pasta.mkdir(parents=True, exist_ok=True)
    nome = '%06d-%s.eml' % (linha['id'], config.agora().strftime('%Y%m%d-%H%M%S'))
    (pasta / nome).write_bytes(bytes(msg))
    return nome


def _erro_limpo(erro, cfg):
    """Mensagem de erro sem senha nem usuário do SMTP."""
    texto = '%s: %s' % (erro.__class__.__name__, erro)
    for segredo in (cfg.get('SMTP_PASSWORD'), cfg.get('SMTP_USER')):
        if segredo:
            texto = texto.replace(segredo, '***')
    return texto[:300]


def enviar_pendentes(cfg, limite=50, enviar_smtp=None):
    """Envia o lote. Devolve {'enviados', 'falhas', 'adiados', 'modo'}."""
    modo = cfg.get('EMAIL_MODO', 'arquivo')
    resultado = {'enviados': 0, 'falhas': 0, 'adiados': 0, 'modo': modo}
    if modo == 'desligado':
        resultado['adiados'] = db.um("SELECT COUNT(*) AS n FROM emails WHERE situacao = 'pendente'")['n']
        return resultado
    agora = config.agora()
    linhas = db.todos("SELECT * FROM emails WHERE situacao = 'pendente' AND (proxima_tentativa_em IS NULL OR proxima_tentativa_em <= ?) "
                      'ORDER BY id LIMIT ?', (agora.isoformat(timespec='seconds'), int(limite)))
    enviar_smtp = enviar_smtp or _enviar_smtp
    for linha in linhas:
        msg = montar(cfg, linha)
        try:
            if modo == 'smtp':
                enviar_smtp(cfg, msg)
            else:
                _gravar_arquivo(cfg, linha, msg)
        except Exception as erro:  # noqa: BLE001 - cada falha fica registrada na própria mensagem
            tentativas = linha['tentativas'] + 1
            situacao = 'falhou' if tentativas >= MAX_TENTATIVAS else 'pendente'
            proxima = (agora + timedelta(minutes=ESPERA_BASE_MIN * 2 ** (tentativas - 1))).isoformat(timespec='seconds')
            db.executar('UPDATE emails SET tentativas = ?, situacao = ?, proxima_tentativa_em = ?, ultimo_erro = ? WHERE id = ?',
                        (tentativas, situacao, proxima, _erro_limpo(erro, cfg), linha['id']))
            resultado['falhas'] += 1
            continue
        db.executar("UPDATE emails SET situacao = 'enviado', enviado_em = ?, tentativas = tentativas + 1, ultimo_erro = '' WHERE id = ?",
                    (config.agora().isoformat(timespec='seconds'), linha['id']))
        resultado['enviados'] += 1
    return resultado


def reenviar(id_email):
    db.executar("UPDATE emails SET situacao = 'pendente', tentativas = 0, proxima_tentativa_em = NULL, ultimo_erro = '' "
                "WHERE id = ? AND situacao IN ('falhou', 'cancelado', 'enviado')", (id_email,))


def cancelar(id_email):
    db.executar("UPDATE emails SET situacao = 'cancelado' WHERE id = ? AND situacao IN ('pendente', 'falhou')", (id_email,))


def contagem():
    return {r['situacao']: r['n'] for r in db.todos('SELECT situacao, COUNT(*) AS n FROM emails GROUP BY situacao')}


def pendente_mais_antigo():
    r = db.um("SELECT MIN(criado_em) AS m FROM emails WHERE situacao = 'pendente'")
    return r['m'] if r else None


def limpar(cfg, hoje=None):
    """LGPD: apaga o destinatário dos e-mails já tratados depois de EMAILS_RETENCAO_DIAS e os .eml antigos."""
    dias = int(cfg.get('EMAILS_RETENCAO_DIAS', 30))
    limite = (config.agora() - timedelta(days=dias)).isoformat(timespec='seconds')
    cur = db.executar("UPDATE emails SET para = 'removido@retencao.invalid' WHERE situacao IN ('enviado', 'falhou', 'cancelado') "
                      "AND criado_em < ? AND para != 'removido@retencao.invalid'", (limite,))
    apagados = db.executar("DELETE FROM emails WHERE criado_em < ? AND situacao != 'pendente'",
                           ((config.agora() - timedelta(days=365)).isoformat(timespec='seconds'),)).rowcount
    arquivos = 0
    pasta = Path(cfg.get('EMAIL_DIR') or Path(cfg['DATA_DIR']) / 'outbox')
    if pasta.is_dir():
        corte = datetime.now().timestamp() - dias * 86400
        for arq in pasta.glob('*.eml'):
            if arq.stat().st_mtime < corte:
                arq.unlink()
                arquivos += 1
    return {'destinatarios_apagados': cur.rowcount, 'mensagens_apagadas': apagados, 'arquivos_eml': arquivos}
