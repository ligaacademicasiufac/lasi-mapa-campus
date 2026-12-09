"""Operação do Mapa do Campus pela linha de comando.

  python gerenciar.py usuario-criar --email E --nome N --papel P [--senha-arquivo ARQ]
        pede a senha duas vezes (ou lê a primeira linha de ARQ); papéis: admin, equipe, ocupacao, leitura
  python gerenciar.py usuario-listar
  python gerenciar.py usuario-desativar --email E
  python gerenciar.py usuario-redefinir --email E      imprime um link de uso único para a pessoa definir a senha
  python gerenciar.py migrar                           aplica as migrações pendentes
  python gerenciar.py restaurar ARQUIVO                restaura um backup: o banco e os arquivos enviados da lista
                                                       mapa-*.arquivos.json ao lado dele (antes guarda o banco e os
                                                       arquivos atuais em BACKUP_DIR/antes-da-restauracao-*); pare o
                                                       servidor antes
  python gerenciar.py demo-preparar [--novo]           só com AMBIENTE=demonstracao: banco data/demonstracao.db (cópia do
                                                       pacote, migrada), personas e dados de teste; --novo recomeça do zero
"""
import argparse
import getpass
import sys
from pathlib import Path

import config


def _app():
    from app import create_app
    return create_app()


def _registrar(acao, detalhe):
    import auditoria
    auditoria.registrar(acao, detalhe, categoria='conta', usuario=(None, 'gerenciar.py (servidor)'))


def usuario_criar(a):
    import contas
    if a.senha_arquivo:
        senha = Path(a.senha_arquivo).read_text(encoding='utf-8').splitlines()[0] if Path(a.senha_arquivo).is_file() else ''
        repetida = senha
    else:
        senha = getpass.getpass('Senha (mínimo %d caracteres): ' % contas.SENHA_MINIMA)
        repetida = getpass.getpass('Repita a senha: ')
    app = _app()
    with app.app_context():
        try:
            contas.validar_senha(senha, repetida)
            uid = contas.criar(a.nome, a.email, a.papel, senha=senha)
        except contas.ErroConta as e:
            print('Não deu para criar: %s' % e)
            return 1
        _registrar('conta criada', '%s (%s)' % (a.email.lower(), a.papel))
    print('Conta #%d criada: %s (%s).' % (uid, a.email.lower(), a.papel))
    return 0


def usuario_listar(_a):
    import contas
    app = _app()
    with app.app_context():
        linhas = contas.listar()
    if not linhas:
        print('Nenhuma conta.')
    for u in linhas:
        print('%-4d %-40s %-9s %-11s último acesso: %s' % (u['id'], u['email'], u['papel'], 'ativa' if u['ativo'] else 'desativada',
                                                          (u['ultimo_acesso_em'] or 'nunca')[:16]))
    return 0


def usuario_desativar(a):
    import contas
    app = _app()
    with app.app_context():
        u = contas.por_email(a.email)
        if not u:
            print('Não há conta com esse e-mail.')
            return 1
        try:
            contas.mudar_ativo(u['id'], False)
        except contas.ErroConta as e:
            print(str(e))
            return 1
        _registrar('conta desativada', u['email'])
    print('Conta de %s desativada (as sessões abertas caem no próximo pedido).' % u['email'])
    return 0


def usuario_redefinir(a):
    import contas
    import db
    app = _app()
    with app.app_context():
        u = contas.por_email(a.email)
        if not u or not u['ativo']:
            print('Não há conta ativa com esse e-mail.')
            return 1
        token = contas.novo_link(u['id'], 'redefinir' if u['senha_hash'] else 'convite')
        base = db.ler_config('base_url') or app.config.get('BASE_URL') or 'http://%s:%s' % (app.config['HOST'], app.config['PORT'])
        _registrar('link de senha gerado', u['email'])
    print('Link de uso único para %s (vale %d horas):' % (u['email'], contas.LINK_HORAS))
    print(contas.url_link(base, token))
    return 0


def migrar(_a):
    import migracoes
    cfg = config.completa()
    feitas = migracoes.aplicar(cfg['DB_PATH'])
    print('Migrações aplicadas agora: %s' % (', '.join(feitas) if feitas else 'nenhuma (o banco já estava em dia)'))
    return 0


def restaurar(a):
    import operacao
    cfg = config.completa()
    try:
        r = operacao.restaurar(cfg, a.arquivo)
    except (FileNotFoundError, RuntimeError) as e:
        print('Não deu para restaurar: %s' % e)
        return 1
    print('Banco restaurado de %s.' % a.arquivo)
    if r['reserva']:
        print('O banco que estava em uso foi copiado para %s.' % r['reserva'])
    if r['migracoes']:
        print('Migrações aplicadas no banco restaurado: %s' % ', '.join(r['migracoes']))
    arq = r.get('arquivos')
    if arq is None:
        print('Este backup não tem a lista de arquivos enviados (é só do banco): fotos, plantas, gravações e termos ficaram como estavam.')
    else:
        print('Arquivos enviados: %d restaurado(s), %d já estavam iguais, %d tirado(s) da pasta. Os arquivos de antes ficaram '
              'guardados na lista %s.' % (arq['restaurados'], arq['mantidos'], arq['removidos'], arq['reserva']))
    if r.get('revogacoes_perdidas'):
        print('ATENÇÃO: %d autorização(ões) de história revogada(s) depois deste backup voltaram a valer no banco restaurado: %s. '
              'Revogue de novo em /equipe/historias/autorizacoes/<número> antes de abrir o site (LGPD, art. 8º, § 5º).'
              % (len(r['revogacoes_perdidas']), ', '.join('#%d' % i for i in r['revogacoes_perdidas'])))
    app = _app()
    with app.app_context():
        import auditoria
        auditoria.registrar('backup restaurado', Path(a.arquivo).name, categoria='operacao', usuario=(None, 'gerenciar.py (servidor)'))
    return 0


def demo_preparar(a):
    """Modo demonstração: banco data/demonstracao.db (cópia do pacote, migrada), personas e dados de teste."""
    import demonstracao
    cfg = config.completa()
    if cfg.get('AMBIENTE') != 'demonstracao':
        print('Só no modo demonstração: rode com AMBIENTE=demonstracao (o demonstrar.bat e o demonstrar.sh fazem isso).')
        return 1
    try:
        criados = demonstracao.montar(cfg, novo=a.novo)
    except demonstracao.ErroDemonstracao as e:
        print('Não deu para preparar a demonstração: %s' % e)
        return 1
    print('Demonstração pronta em %s (%s).' % (cfg['DB_PATH'], ', '.join('%s: %d' % kv for kv in sorted(criados.items()))
                                                if criados else 'nada novo: já estava preparada'))
    print('Usuários de teste (entram só pelo menu "Trocar usuário"): %s.' % ', '.join(p['email'] for p in demonstracao.personas() if p['email']))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description='Operação do Mapa do Campus.')
    sub = p.add_subparsers(dest='comando', required=True)
    c = sub.add_parser('usuario-criar', help='cria uma conta da equipe')
    c.add_argument('--email', required=True)
    c.add_argument('--nome', required=True)
    c.add_argument('--papel', required=True, choices=['admin', 'equipe', 'ocupacao', 'leitura', 'patrimonio'])   # patrimonio: pacote C
    c.add_argument('--senha-arquivo', help='lê a senha da primeira linha deste arquivo (em vez de perguntar)')
    c.set_defaults(f=usuario_criar)
    sub.add_parser('usuario-listar', help='lista as contas').set_defaults(f=usuario_listar)
    d = sub.add_parser('usuario-desativar', help='desativa uma conta')
    d.add_argument('--email', required=True)
    d.set_defaults(f=usuario_desativar)
    r = sub.add_parser('usuario-redefinir', help='imprime um link de uso único para definir a senha')
    r.add_argument('--email', required=True)
    r.set_defaults(f=usuario_redefinir)
    sub.add_parser('migrar', help='aplica as migrações pendentes').set_defaults(f=migrar)
    x = sub.add_parser('restaurar', help='restaura um backup (pare o servidor antes)')
    x.add_argument('arquivo')
    x.set_defaults(f=restaurar)
    dp = sub.add_parser('demo-preparar', help='modo demonstração: personas e dados de teste (AMBIENTE=demonstracao)')
    dp.add_argument('--novo', action='store_true', help='recomeça do zero: copia de novo o banco do pacote')
    dp.set_defaults(f=demo_preparar)
    a = p.parse_args(argv)
    return a.f(a)


if __name__ == '__main__':
    sys.exit(main())
