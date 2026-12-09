"""Servidor de produção do Mapa do Campus (waitress).

Uso: python servir.py
Antes de subir roda a verificação prévia (a mesma de `python tarefas.py verificar`). Com AMBIENTE=producao, qualquer
item ERRO impede o servidor de subir e a lista diz o que corrigir. Threads em WAITRESS_THREADS (padrão 8).
Publique atrás de um proxy com HTTPS (Caddy ou nginx, ver deploy/ e PRODUCAO.md) com TRUST_PROXY=1.
"""
import sys

import config
import operacao


def main():
    cfg = config.completa()
    print('Mapa do Campus %s · ambiente %s' % (config.VERSAO, cfg['AMBIENTE']))
    itens = operacao.verificar(cfg)
    operacao.imprimir(itens)
    if (cfg['PRODUCAO'] or cfg['AMBIENTE'] == 'demonstracao') and operacao.tem_erro(itens):
        print('\nO servidor não sobe em produção nem em demonstração com item ERRO na verificação. Corrija os itens acima '
              '(arquivo .env) e tente de novo.')
        return 1
    from waitress import serve

    from app import create_app
    app = create_app()
    threads = max(1, int(cfg.get('WAITRESS_THREADS') or 8))
    print('Servindo em http://%s:%d/ com %d threads (Ctrl+C para parar)' % (cfg['HOST'], cfg['PORT'], threads))
    serve(app, host=cfg['HOST'], port=cfg['PORT'], threads=threads, ident='', channel_timeout=60,
          connection_limit=200, max_request_body_size=4 * 1024 * 1024)
    return 0


if __name__ == '__main__':
    sys.exit(main())
