"""Rotinas agendadas do Mapa do Campus.

Uso: python tarefas.py <rotina>
  backup       cópia online do SQLite em BACKUP_DIR, conferida com integrity_check, e dos arquivos enviados (DATA_DIR/uploads,
               DATA_DIR/plantas_fundo e DATA_DIR/acervo sem tmp: cópia incremental em BACKUP_DIR/arquivos, com a lista
               mapa-*.arquivos.json ao lado do banco); apaga cópias com mais de BACKUP_MANTER_DIAS
  emails       envia os e-mails pendentes da caixa de saída (lote, com novas tentativas e espera crescente)
  coletar      atualiza os dados públicos (OpenStreetMap, páginas e PDF da UFAC, cópia do mapa oficial) e guarda a
               distribuição nova do NURCA na ocupação planejada
  limpeza      retenção (LGPD): apaga ou anonimiza dados pessoais vencidos (prazos no .env)
  lembretes    resumo diário para a equipe: avisos perto do prazo de 15 dias (K7), atrasados e QR codes danificados
  piloto       agrega as contagens do piloto por hora e avisa quando um contador para de enviar (R8)
  indicadores  guarda os indicadores K1 a K12 do mês (histórico)
  verificar    verificação prévia (linhas OK / AVISO / ERRO); termina com código 1 se houver ERRO
  loop         roda cada rotina no seu intervalo, num processo só (Docker e Windows)
               opções: --so emails,piloto (só essas)  --ciclos N (para depois de N voltas; para testes)
Cada execução fica registrada na tabela tarefas_execucoes (rotina, início, fim, situação, resumo, erro).
"""
import argparse
import signal
import sys
import time
from datetime import datetime, timedelta

import config
import operacao

PARAR = {'agora': False}


def _app():
    from app import create_app
    return create_app()


def rodar_uma(app, nome):
    import rotinas
    with app.app_context():
        try:
            resumo = rotinas.rodar(nome)
        except Exception as erro:  # noqa: BLE001 - o erro já ficou em tarefas_execucoes
            print('%s: ERRO %s: %s' % (nome, erro.__class__.__name__, erro))
            return 1
    print('%s: %s' % (nome, resumo))
    return 0


def verificar():
    cfg = config.completa()
    itens = operacao.verificar(cfg)
    operacao.imprimir(itens)
    import os
    if os.path.isfile(cfg['DB_PATH']):
        app = _app()
        import rotinas
        with app.app_context():
            try:
                rotinas.rodar('verificar')
            except Exception:  # noqa: BLE001 - o resultado já foi impresso; o registro guarda o erro
                pass
    return 1 if operacao.tem_erro(itens) else 0


def _proximas(app, nomes):
    """Próxima execução de cada rotina, a partir da última registrada (reiniciar o loop não repete tudo)."""
    import sqlite3

    import rotinas
    agora = config.agora()
    saida = {}
    con = sqlite3.connect(app.config['DB_PATH'], timeout=15)
    con.row_factory = sqlite3.Row
    try:
        for nome in nomes:
            r = operacao.ultima_execucao(con, nome)
            intervalo = timedelta(minutes=rotinas.INTERVALOS_MIN[nome])
            if r is None:
                saida[nome] = agora
                if nome == 'coletar':
                    # primeira volta: só coleta se os dados públicos já passaram do intervalo
                    idade = operacao.idade_dados(app.config['DATA_DIR'])['osm']['idade_horas']
                    if idade is not None and idade < intervalo.total_seconds() / 3600:
                        saida[nome] = agora + intervalo - timedelta(hours=idade)
            else:
                saida[nome] = datetime.fromisoformat(r['inicio']) + intervalo
    finally:
        con.close()
    return saida


def loop(so=None, ciclos=0, pausa=15):
    import rotinas
    nomes = [n for n in rotinas.INTERVALOS_MIN if not so or n in so]
    app = _app()
    proximas = _proximas(app, nomes)
    print('Loop das rotinas: %s (Ctrl+C para parar)' % ', '.join(nomes))

    def parar(*_):
        PARAR['agora'] = True
    signal.signal(signal.SIGTERM, parar)
    signal.signal(signal.SIGINT, parar)
    volta = 0
    while not PARAR['agora']:
        agora = config.agora()
        for nome in nomes:
            if PARAR['agora']:
                break
            if proximas[nome] <= agora:
                rodar_uma(app, nome)
                proximas[nome] = config.agora() + timedelta(minutes=rotinas.INTERVALOS_MIN[nome])
        volta += 1
        if ciclos and volta >= ciclos:
            break
        for _ in range(pausa):
            if PARAR['agora']:
                break
            time.sleep(1)
    app.extensions['uso'].descarregar()
    print('Loop encerrado.')
    return 0


def main(argv=None):
    import rotinas
    p = argparse.ArgumentParser(description='Rotinas agendadas do Mapa do Campus.')
    p.add_argument('rotina', choices=sorted(list(rotinas.ROTINAS) + ['loop']))
    p.add_argument('--so', default='', help='no loop: só estas rotinas, separadas por vírgula')
    p.add_argument('--ciclos', type=int, default=0, help='no loop: para depois de N voltas (0 = sem fim)')
    p.add_argument('--pausa', type=int, default=15, help='no loop: segundos entre as voltas')
    a = p.parse_args(argv)
    if a.rotina == 'verificar':
        return verificar()
    if a.rotina == 'loop':
        so = {x.strip() for x in a.so.split(',') if x.strip()}
        invalidas = so - set(rotinas.INTERVALOS_MIN)
        if invalidas:
            p.error('rotina desconhecida no --so: %s' % ', '.join(sorted(invalidas)))
        return loop(so, a.ciclos, max(1, a.pausa))
    return rodar_uma(_app(), a.rotina)


if __name__ == '__main__':
    sys.exit(main())
