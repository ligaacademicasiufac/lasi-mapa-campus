"""Rotinas agendadas (python tarefas.py <rotina>). Cada uma roda dentro do contexto do app e devolve um resumo."""
from datetime import date, timedelta

from flask import current_app

import auditoria
import cadastro
import config
import contas
import db
import emails
import operacao

INTERVALOS_MIN = {          # tarefas.py loop: de quanto em quanto tempo cada rotina roda
    'emails': 1,
    'piloto': 5,
    'lembretes': 24 * 60,
    'backup': 24 * 60,
    'limpeza': 24 * 60,
    'indicadores': 24 * 60,
    'verificar': 6 * 60,
    'coletar': 7 * 24 * 60,
}


def _cfg():
    return current_app.config


def _base():
    return current_app.extensions['repositorio'].atual()


def r_backup():
    r = operacao.fazer_backup(_cfg())
    return '%s (%s bytes); %d arquivo(s) enviado(s), %d copiado(s) agora; %d cópia(s) antiga(s) apagada(s)' % (
        r['arquivo'], r['bytes'], r['arquivos'], r['arquivos_novos'], r['apagados'])


def r_emails():
    r = emails.enviar_pendentes(_cfg())
    return 'modo %s: %d enviado(s), %d falha(s), %d adiado(s)' % (r['modo'], r['enviados'], r['falhas'], r['adiados'])


def r_coletar():
    import coletar
    import ocupacao
    resultado = coletar.executar(pasta=_cfg()['DATA_DIR'], registrar=lambda t: None)
    nova = current_app.extensions['repositorio'].recarregar()
    ocupacao.sincronizar_nurca(nova)
    partes = ['%s %s' % (p, 'ok' if r['ok'] else 'falhou') for p, r in resultado.items()]
    if not all(r['ok'] for r in resultado.values()):
        raise RuntimeError('coleta com falha: ' + '; '.join('%s: %s' % (p, r['mensagem']) for p, r in resultado.items() if not r['ok']))
    return ', '.join(partes)


def r_limpeza():
    """Retenção (LGPD) por tipo de dado; prazos em config.RETENCAO_PADRAO e no .env."""
    cfg = _cfg()
    agora = config.agora()

    def antes(dias):
        return (agora - timedelta(days=int(dias))).isoformat(timespec='seconds')

    feito = {}
    feito['auditoria'] = db.executar('DELETE FROM auditoria WHERE quando < ?', (antes(cfg['AUDITORIA_RETENCAO_DIAS']),)).rowcount
    feito['login_falhas'] = db.executar('DELETE FROM login_falhas WHERE quando < ?', (antes(cfg['LOGIN_FALHAS_DIAS']),)).rowcount
    feito['links_senha'] = db.executar('DELETE FROM redefinicoes WHERE expira_em < ? OR usado_em < ?',
                                       (antes(7), antes(7))).rowcount
    feito['contato_avisos'] = db.executar("UPDATE correcao SET contato = '' WHERE contato != '' AND criado_em < ?",
                                          (antes(cfg['AVISO_CONTATO_DIAS']),)).rowcount
    feito['ocupacao_bruta'] = db.executar('DELETE FROM ocupacao_observada WHERE janela_inicio < ?',
                                          (antes(cfg['OCUPACAO_BRUTA_DIAS']),)).rowcount
    feito['tarefas'] = db.executar("DELETE FROM tarefas_execucoes WHERE inicio < ? AND situacao != 'rodando'",
                                   (antes(cfg['TAREFAS_RETENCAO_DIAS']),)).rowcount
    feito.update(emails.limpar(cfg))
    for extra in current_app.extensions.get('limpeza_extra', ()):     # ocorrências (07/12/2026): fotos, textos e quem reportou
        feito.update(extra(cfg))
    return ', '.join('%s: %d' % (k, v) for k, v in feito.items())


def r_lembretes():
    """Resumo diário para quem edita: avisos perto do prazo de 15 dias (K7), atrasados e QR codes danificados."""
    hoje = config.hoje()
    abertos = db.todos("SELECT * FROM correcao WHERE status IN ('novo', 'em_analise') ORDER BY criado_em")
    perto, atrasados = [], []
    for a in abertos:
        idade = (hoje - date.fromisoformat(a['criado_em'][:10])).days
        if idade > cadastro.DIAS_K7:
            atrasados.append((a, idade))
        elif idade >= cadastro.DIAS_K7 - 5:
            perto.append((a, idade))
    danificados = db.todos("SELECT codigo FROM qr_code WHERE status = 'danificado' ORDER BY codigo")
    if not (perto or atrasados or danificados):
        return 'nada a lembrar'
    base_url = (db.ler_config('base_url') or _cfg().get('BASE_URL') or 'http://%s:%s' % (_cfg()['HOST'], _cfg()['PORT'])).rstrip('/')
    linhas = ['Resumo do Mapa do Campus em %s.' % hoje.strftime('%d/%m/%Y'), '']
    if atrasados:
        linhas.append('Avisos de erro com mais de %d dias (contam contra o K7):' % cadastro.DIAS_K7)
        linhas += ['- %s (%d dias): %s' % (a['protocolo'], idade, a['alvo_nome']) for a, idade in atrasados]
        linhas.append('')
    if perto:
        linhas.append('Avisos que vencem nos próximos dias:')
        linhas += ['- %s (%d dias): %s' % (a['protocolo'], idade, a['alvo_nome']) for a, idade in perto]
        linhas.append('')
    if danificados:
        linhas.append('QR codes marcados como danificados, para repor: %s' % ', '.join(r['codigo'] for r in danificados))
        linhas.append('')
    linhas.append('Fila de avisos: %s/equipe/avisos' % base_url)
    destinos = set(contas.emails_com_permissao('editar'))
    if _cfg().get('EMAIL_EQUIPE'):
        destinos.add(_cfg()['EMAIL_EQUIPE'])
    for para in sorted(destinos):
        emails.enfileirar(para, 'Mapa do Campus: %d aviso(s) pedem atenção' % (len(perto) + len(atrasados)), '\n'.join(linhas),
                          referencia='lembrete:%s' % hoje.isoformat())
    return '%d atrasado(s), %d perto do prazo, %d QR danificado(s); %d destinatário(s)' % (
        len(atrasados), len(perto), len(danificados), len(destinos))


def r_piloto():
    import ocupacao
    horas = ocupacao.agregar_horas()
    alertas = ocupacao.verificar_sensores(_cfg())
    return '%d hora(s) agregada(s); %d alerta(s) de sensor sem leitura' % (horas, alertas)


def r_indicadores():
    import indicadores
    n = indicadores.guardar_mes(_base())
    return '%d indicador(es) do mês guardado(s)' % n


def r_verificar():
    itens = operacao.verificar(_cfg())
    erros = [i for i in itens if i[0] == 'ERRO']
    avisos = [i for i in itens if i[0] == 'AVISO']
    resumo = '%d ok, %d aviso(s), %d erro(s)' % (len(itens) - len(erros) - len(avisos), len(avisos), len(erros))
    if erros:
        raise RuntimeError(resumo + ': ' + '; '.join('%s: %s' % (i[1], i[2]) for i in erros))
    return resumo


ROTINAS = {'backup': r_backup, 'emails': r_emails, 'coletar': r_coletar, 'limpeza': r_limpeza, 'lembretes': r_lembretes,
           'piloto': r_piloto, 'indicadores': r_indicadores, 'verificar': r_verificar}


def rodar(nome):
    """Roda a rotina registrando em tarefas_execucoes. Devolve o resumo (ou levanta o erro)."""
    with operacao.execucao(_cfg()['DB_PATH'], nome) as estado:
        estado['resumo'] = ROTINAS[nome]()
    if nome in ('backup', 'coletar', 'limpeza'):
        auditoria.registrar('rotina %s' % nome, estado['resumo'], categoria='operacao')
    return estado['resumo']
