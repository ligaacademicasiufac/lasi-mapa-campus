"""Operação: verificação prévia (pré-voo), /saude, backup e restauração, histórico das rotinas e limpeza (LGPD)."""
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import traceback
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

import config
import migracoes

NIVEIS = ('OK', 'AVISO', 'ERRO')
TAREFAS = ('backup', 'emails', 'coletar', 'limpeza', 'lembretes', 'piloto', 'indicadores', 'verificar')


def _horas_desde(iso):
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=config.FUSO_ACRE)
    return round((config.agora() - d).total_seconds() / 3600, 1)


def _gravavel(pasta):
    try:
        Path(pasta).mkdir(parents=True, exist_ok=True)
        teste = Path(pasta) / '.teste-escrita'
        teste.write_text('ok', encoding='utf-8')
        teste.unlink()
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ dados públicos e banco
def idade_dados(pasta_dados):
    """Quando cada extrato público foi coletado (osm, ufac, oficial) e a idade em horas."""
    saida = {}
    for parte, arquivo, campo in (('osm', 'osm_campus.json', ('fonte', 'coletado_em')), ('ufac', 'ufac_espacos.json', ('coletado_em',)),
                                  ('oficial', 'mapa_oficial.json', ('coletado_em',))):
        caminho = Path(pasta_dados) / arquivo
        quando = None
        if caminho.is_file():
            try:
                dados = json.loads(caminho.read_text(encoding='utf-8'))
                for c in campo:
                    dados = (dados or {}).get(c)
                quando = dados
            except (OSError, ValueError, AttributeError):
                quando = None
        saida[parte] = {'coletado_em': quando, 'idade_horas': _horas_desde(quando)}
    return saida


def banco_ok(caminho):
    try:
        con = sqlite3.connect('file:%s?mode=ro' % Path(caminho).as_posix(), uri=True, timeout=5)
        try:
            return con.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        finally:
            con.close()
    except sqlite3.Error:
        return False


def ultima_execucao(con, tarefa, so_ok=False):
    sql = 'SELECT * FROM tarefas_execucoes WHERE tarefa = ?' + (" AND situacao = 'ok'" if so_ok else '') + ' ORDER BY id DESC LIMIT 1'
    return con.execute(sql, (tarefa,)).fetchone()


def _con(caminho):
    con = sqlite3.connect(str(caminho), timeout=15)
    con.row_factory = sqlite3.Row
    return con


def ultimo_backup(cfg):
    pasta = Path(cfg['BACKUP_DIR'])
    arquivos = sorted(pasta.glob('mapa-*.db'), key=lambda a: a.stat().st_mtime) if pasta.is_dir() else []
    if not arquivos:
        return None
    a = arquivos[-1]
    quando = datetime.fromtimestamp(a.stat().st_mtime, config.FUSO_ACRE).isoformat(timespec='seconds')
    return {'arquivo': a.name, 'quando': quando, 'idade_horas': _horas_desde(quando), 'bytes': a.stat().st_size, 'total': len(arquivos),
            'com_arquivos': _lista_de_arquivos(a).is_file()}


# ------------------------------------------------------------------ pré-voo
def verificar(cfg):
    """Lista de (nível, item, mensagem). ERRO em produção impede o servidor de subir."""
    itens = []

    def add(nivel, item, msg):
        itens.append((nivel, item, msg))

    prod = cfg.get('PRODUCAO')
    if cfg.get('AMBIENTE') not in config.AMBIENTES:
        add('ERRO', 'AMBIENTE', 'use desenvolvimento, producao ou demonstracao (está "%s")' % cfg.get('AMBIENTE'))
    elif cfg.get('AMBIENTE') == 'demonstracao':
        import demonstracao
        add('AVISO', 'AMBIENTE', 'demonstracao: usuários e dados de teste, troca de usuário sem senha. Nunca use em produção')
        for problema in demonstracao.problemas(cfg):
            add('ERRO', 'Demonstração', problema)
    else:
        add('OK', 'AMBIENTE', cfg['AMBIENTE'])
    chave = cfg.get('SECRET_KEY', '')
    if prod and not chave:
        add('ERRO', 'SECRET_KEY', 'obrigatória em produção: gere com  python -c "import secrets; print(secrets.token_hex(32))"')
    elif prod and len(chave) < 32:
        add('ERRO', 'SECRET_KEY', 'curta demais: use pelo menos 32 caracteres')
    elif not chave:
        add('AVISO', 'SECRET_KEY', 'não definida: em desenvolvimento o app usa data/.secret_key')
    else:
        add('OK', 'SECRET_KEY', 'definida')
    base = cfg.get('BASE_URL', '')
    if prod and not base.startswith('https://'):
        add('ERRO', 'BASE_URL', 'em produção precisa ser o endereço público com https:// (vai dentro dos QR codes)')
    elif not base:
        add('AVISO', 'BASE_URL', 'não definida: os QR codes usam o endereço de quem abriu a página')
    else:
        add('OK', 'BASE_URL', base)
    if prod and not cfg.get('COOKIE_SECURE'):
        add('ERRO', 'COOKIE_SECURE', 'em produção o cookie de sessão só pode andar em HTTPS (COOKIE_SECURE=1)')
    if cfg.get('ADMIN_PASSWORD'):
        add('AVISO', 'ADMIN_PASSWORD', 'não é mais usada: a equipe entra com contas individuais (python gerenciar.py usuario-criar)')
    if prod and cfg.get('HOST') not in ('127.0.0.1', 'localhost', '::1') and not cfg.get('TRUST_PROXY'):
        add('AVISO', 'HOST', 'o app escuta em %s sem proxy: publique atrás do Caddy ou nginx com HTTPS e TRUST_PROXY=1' % cfg.get('HOST'))
    # e-mail
    modo = cfg.get('EMAIL_MODO')
    if modo not in config.MODOS_EMAIL:
        add('ERRO', 'EMAIL_MODO', 'use arquivo, smtp ou desligado (está "%s")' % modo)
    elif modo == 'smtp':
        faltam = [v for v in ('SMTP_HOST', 'SMTP_FROM') if not cfg.get(v)]
        if faltam:
            add('ERRO', 'EMAIL_MODO', 'smtp sem %s' % ', '.join(faltam))
        elif cfg.get('SMTP_SEGURANCA') not in ('starttls', 'ssl', 'nenhuma'):
            add('ERRO', 'SMTP_SEGURANCA', 'use starttls, ssl ou nenhuma')
        else:
            add('OK', 'EMAIL_MODO', 'smtp via %s:%s (%s)' % (cfg['SMTP_HOST'], cfg['SMTP_PORT'], cfg['SMTP_SEGURANCA']))
    elif prod:
        add('AVISO', 'EMAIL_MODO', '%s: as mensagens não saem do servidor (confirmações de aviso, lembretes, links de senha)' % modo)
    else:
        add('OK', 'EMAIL_MODO', modo)
    # pastas
    for var in ('DATA_DIR', 'BACKUP_DIR', 'LOG_DIR'):
        if _gravavel(cfg[var]):
            add('OK', var, 'gravável')
        else:
            add('ERRO', var, 'sem permissão de escrita em %s' % cfg[var])
    # banco
    caminho = cfg.get('DB_PATH') or str(Path(cfg['DATA_DIR']) / 'mapa.db')
    if Path(caminho).is_file():
        if banco_ok(caminho):
            pend = migracoes.pendentes(caminho)
            if pend:
                add('AVISO', 'Banco', 'migrações pendentes: %s (rode python gerenciar.py migrar; o servidor aplica ao subir)' % ', '.join(pend))
            else:
                add('OK', 'Banco', 'íntegro e com todas as migrações')
            con = _con(caminho)
            try:
                tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                if 'usuarios' in tabelas:
                    n = con.execute("SELECT COUNT(*) FROM usuarios WHERE ativo = 1 AND papel = 'admin'").fetchone()[0]
                    if not n:
                        add('AVISO', 'Contas', 'nenhuma conta de administração: python gerenciar.py usuario-criar --papel admin ...')
                    else:
                        add('OK', 'Contas', '%d conta(s) de administração ativa(s)' % n)
                    teste = con.execute("SELECT COUNT(*) FROM usuarios WHERE email LIKE '%@demonstracao.example.org'").fetchone()[0]
                    if teste and cfg.get('AMBIENTE') != 'demonstracao':
                        add('ERRO' if prod else 'AVISO', 'Contas', '%d conta(s) de demonstração neste banco: ele é o da demonstração '
                            '(data/demonstracao.db); use o banco real' % teste)
                if 'tarefas_execucoes' in tabelas:
                    com_erro = []
                    for t in TAREFAS:
                        r = ultima_execucao(con, t)
                        if r is not None and r['situacao'] == 'erro':
                            com_erro.append(t)
                    if com_erro:
                        add('AVISO', 'Rotinas', 'última execução com erro: %s (veja /equipe/operacao)' % ', '.join(com_erro))
                if 'emails' in tabelas:
                    velho = con.execute("SELECT MIN(criado_em) FROM emails WHERE situacao = 'pendente'").fetchone()[0]
                    if velho and (_horas_desde(velho) or 0) > 1 and modo != 'desligado':
                        add('AVISO', 'E-mails', 'há e-mail pendente desde %s: a rotina "emails" está rodando?' % velho[:16])
                    falhas = con.execute("SELECT COUNT(*) FROM emails WHERE situacao = 'falhou'").fetchone()[0]
                    if falhas:
                        add('AVISO', 'E-mails', '%d e-mail(s) com falha definitiva (veja /equipe/emails)' % falhas)
                if 'config' in tabelas:
                    estado = con.execute("SELECT valor FROM config WHERE chave = 'piloto_estado'").fetchone()
                    if estado and estado[0] == 'ativo' and 'sensor' in tabelas:
                        limite = (config.agora() - timedelta(minutes=cfg.get('SENSOR_OFFLINE_MIN', 30))).isoformat(timespec='seconds')
                        parados = con.execute('SELECT nome FROM sensor WHERE ativo = 1 AND (ultimo_envio_em IS NULL OR ultimo_envio_em < ?)',
                                              (limite,)).fetchall()
                        if parados:
                            add('AVISO', 'Piloto', 'sensor sem leitura recente: %s' % ', '.join(r[0] for r in parados))
            finally:
                con.close()
        else:
            add('ERRO', 'Banco', 'o arquivo do banco não passou na verificação de integridade: restaure um backup')
    else:
        add('AVISO', 'Banco', 'ainda não existe: será criado e migrado ao subir')
    # backup
    ub = ultimo_backup(cfg)
    if not ub:
        add('AVISO', 'Backup', 'nenhum backup em %s: agende  python tarefas.py backup' % cfg['BACKUP_DIR'] if not prod else
            'nenhum backup ainda: agende python tarefas.py backup (ou rode tarefas.py loop)')
    elif ub['idade_horas'] is not None and ub['idade_horas'] > 48:
        add('AVISO', 'Backup', 'o último tem %.0f horas' % ub['idade_horas'])
    else:
        add('OK', 'Backup', 'último em %s' % ub['quando'][:16])
    # arquivos enviados pela equipe (fotos dos pontos, fundos das plantas, gravações, fotos e termos das histórias, fotos dos bens)
    enviados = resumo_arquivos(cfg)
    if enviados['n']:
        add('OK', 'Arquivos', '%d arquivo(s) enviado(s), %s MB em uploads, plantas_fundo e acervo'
            % (enviados['n'], ('%.1f' % (enviados['bytes'] / 1024 ** 2)).replace('.', ',')))
        if ub and not ub['com_arquivos']:
            add('AVISO', 'Backup', 'o último backup tem só o banco: rode python tarefas.py backup para copiar também os arquivos enviados')
    # dados públicos
    idades = idade_dados(cfg['DATA_DIR'])
    if not idades['osm']['coletado_em']:
        add('ERRO', 'Dados públicos', 'falta data/osm_campus.json: rode python coletar.py osm')
    else:
        velhos = [p for p, v in idades.items() if v['idade_horas'] and v['idade_horas'] > 24 * 120]
        if velhos:
            add('AVISO', 'Dados públicos', 'coleta com mais de 120 dias: %s (python tarefas.py coletar)' % ', '.join(velhos))
        else:
            add('OK', 'Dados públicos', 'OSM de %s' % str(idades['osm']['coletado_em'])[:10])
    tiles = cfg.get('TILE_URL', '')
    if prod and tiles == config.TILES_OSM:
        add('AVISO', 'TILE_URL', 'tiles públicos do OpenStreetMap: servem só para pouco tráfego; prefira tiles próprios (TILE_DIR) ou do NTI')
    if cfg.get('TILE_DIR') and not Path(cfg['TILE_DIR']).is_dir():
        add('ERRO', 'TILE_DIR', 'pasta de tiles não existe: %s' % cfg['TILE_DIR'])
    try:
        livre = shutil.disk_usage(cfg['DATA_DIR']).free
        if livre < 1024 ** 3:
            add('AVISO', 'Disco', 'menos de 1 GB livre (%.0f MB)' % (livre / 1024 ** 2))
    except OSError:
        pass
    return itens


def tem_erro(itens):
    return any(n == 'ERRO' for n, _, _ in itens)


def imprimir(itens, saida=print):
    for nivel, item, msg in itens:
        saida('%-5s %-16s %s' % (nivel, item, msg))


# ------------------------------------------------------------------ /saude
def saude(cfg):
    """Situação para monitoramento. Nada de caminho, segredo ou dado pessoal."""
    caminho = cfg['DB_PATH']
    ok_banco = banco_ok(caminho)
    corpo = {'status': 'ok', 'versao': config.VERSAO, 'ambiente': cfg.get('AMBIENTE'), 'banco_ok': ok_banco,
             'agora': config.agora().isoformat(timespec='seconds')}
    idades = idade_dados(cfg['DATA_DIR'])
    corpo['dados_publicos'] = {p: v for p, v in idades.items()}
    ub = ultimo_backup(cfg)
    corpo['ultimo_backup'] = {'quando': ub['quando'], 'idade_horas': ub['idade_horas']} if ub else None
    corpo['emails_pendentes'] = None
    corpo['tarefas_com_erro'] = []
    degradado = []
    if ok_banco:
        con = _con(caminho)
        try:
            corpo['emails_pendentes'] = con.execute("SELECT COUNT(*) FROM emails WHERE situacao = 'pendente'").fetchone()[0]
            falhas = con.execute("SELECT COUNT(*) FROM emails WHERE situacao = 'falhou'").fetchone()[0]
            if falhas:
                degradado.append('emails')
            for t in TAREFAS:
                r = ultima_execucao(con, t)
                if r is not None and r['situacao'] == 'erro':
                    corpo['tarefas_com_erro'].append(t)
        except sqlite3.Error:
            ok_banco = False
        finally:
            con.close()
    if not ok_banco:
        corpo['status'] = 'erro'
        corpo['banco_ok'] = False
        return corpo, 503
    if corpo['tarefas_com_erro']:
        degradado.append('tarefas')
    if cfg.get('PRODUCAO') and (not ub or (ub['idade_horas'] or 0) > 48):
        degradado.append('backup')
    if (idades['osm']['idade_horas'] or 0) > 24 * 120:
        degradado.append('dados_publicos')
    if degradado:
        corpo['status'] = 'degradado'
        corpo['motivos'] = degradado
    return corpo, 200


# ------------------------------------------------------------------ arquivos enviados (expansão de 05 e 06/12/2026)
# Pastas de DATA_DIR com o que a equipe envia: fotos dos pontos (pacote A, uploads/pontos), imagens de fundo das plantas
# (pacote B, plantas_fundo) e o acervo (pacote C: gravações e fotos das histórias, termos assinados e fotos dos bens).
# acervo/tmp guarda envios pela metade e importações de CSV ainda não concluídas: fica fora do backup.
PASTAS_ARQUIVOS = ('uploads', 'plantas_fundo', 'acervo/historias', 'acervo/termos', 'acervo/patrimonio',
                   'ocorrencias')         # fotos das ocorrências (07/12/2026)
SUFIXO_LISTA = '.arquivos.json'          # mapa-AAAAMMDD-HHMMSS.db -> mapa-AAAAMMDD-HHMMSS.arquivos.json
PASTA_COPIAS = 'arquivos'                # BACKUP_DIR/arquivos/<2 primeiros do sha256>/<sha256>: cada conteúdo uma vez só


def pastas_arquivos(cfg):
    """[(nome relativo, caminho)] das pastas de arquivos enviados (existam ou não)."""
    dados = Path(cfg['DATA_DIR'])
    acervo = Path(cfg.get('ACERVO_DIR') or dados / 'acervo')
    return [(rel, acervo / rel.split('/', 1)[1] if rel.startswith('acervo/') else dados / rel) for rel in PASTAS_ARQUIVOS]


def _lista_de_arquivos(banco):
    """Lista dos arquivos (manifesto) que acompanha uma cópia do banco."""
    banco = Path(banco)
    return banco.with_name(banco.stem + SUFIXO_LISTA)


def _arquivos_atuais(cfg):
    """{caminho relativo: Path} dos arquivos enviados, sem temporários de escrita ('.parte', '.tmp') nem ocultos."""
    saida = {}
    for rel, pasta in pastas_arquivos(cfg):
        if not pasta.is_dir():
            continue
        for arq in pasta.rglob('*'):
            if arq.is_file() and not arq.name.startswith('.') and not arq.name.endswith(('.parte', '.tmp')):
                saida['%s/%s' % (rel, arq.relative_to(pasta).as_posix())] = arq
    return saida


def resumo_arquivos(cfg):
    """Quantidade e tamanho dos arquivos enviados (pré-voo e PRODUCAO.md)."""
    atuais = _arquivos_atuais(cfg)
    return {'n': len(atuais), 'bytes': sum(a.stat().st_size for a in atuais.values())}


def _copiar_com_hash(origem, destino_tmp):
    h = hashlib.sha256()
    with open(origem, 'rb') as ent, open(destino_tmp, 'wb') as sai:
        for bloco in iter(lambda: ent.read(1024 * 1024), b''):
            h.update(bloco)
            sai.write(bloco)
    return h.hexdigest()


def _guardar_json(caminho, dados):
    tmp = caminho.with_name(caminho.name + '.tmp')
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=0), encoding='utf-8')
    os.replace(tmp, caminho)


def _ler_lista(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def copiar_arquivos(cfg, lista, anterior=None):
    """Copia os arquivos enviados para BACKUP_DIR/arquivos (só o que ainda não tem cópia) e grava a lista `lista` com o
    sha256 de cada um. `anterior` (outra lista) evita reler arquivos de mesmo tamanho e data. Devolve um resumo."""
    pasta = Path(cfg['BACKUP_DIR']) / PASTA_COPIAS
    pasta.mkdir(parents=True, exist_ok=True)
    conhecidos = (anterior or {}).get('arquivos', {})
    itens, novos, total = {}, 0, 0
    for rel, arq in sorted(_arquivos_atuais(cfg).items()):
        st = arq.stat()
        antes = conhecidos.get(rel)
        sha = None
        if antes and antes.get('bytes') == st.st_size and antes.get('mtime_ns') == st.st_mtime_ns:
            sha = antes['sha256']
            if not (pasta / sha[:2] / sha).is_file():
                sha = None
        if sha is None:
            tmp = pasta / ('.copiando-%s' % secrets.token_hex(8))
            try:
                sha = _copiar_com_hash(arq, tmp)
                (pasta / sha[:2]).mkdir(exist_ok=True)
                if (pasta / sha[:2] / sha).is_file():
                    tmp.unlink()
                else:
                    os.replace(tmp, pasta / sha[:2] / sha)
                    novos += 1
            finally:
                tmp.unlink(missing_ok=True)
        itens[rel] = {'sha256': sha, 'bytes': st.st_size, 'mtime_ns': st.st_mtime_ns}
        total += st.st_size
    _guardar_json(Path(lista), {'criado_em': config.agora().isoformat(timespec='seconds'), 'pastas': list(PASTAS_ARQUIVOS),
                               'arquivos': itens})
    return {'arquivos': len(itens), 'novos': novos, 'bytes': total}


def limpar_copias(cfg):
    """Apaga as cópias de arquivos que nenhuma lista de BACKUP_DIR usa mais (as listas vencem junto com os bancos)."""
    pasta_backup = Path(cfg['BACKUP_DIR'])
    usados = set()
    for lista in pasta_backup.glob('*' + SUFIXO_LISTA):
        dados = _ler_lista(lista)
        if dados is None:
            return 0                     # lista ilegível: não apaga nada para não perder cópia que ela usa
        usados.update(i['sha256'] for i in dados.get('arquivos', {}).values())
    apagados = 0
    pasta = pasta_backup / PASTA_COPIAS
    if pasta.is_dir():
        for arq in pasta.glob('*/*'):
            if arq.is_file() and arq.name not in usados:
                arq.unlink()
                apagados += 1
    return apagados


def _revogacoes(caminho, revogadas=True):
    """Ids das autorizações de histórias revogadas (ou, com revogadas=False, das que valem) num banco; vazio se o banco
    ainda não tem a tabela."""
    try:
        con = sqlite3.connect('file:%s?mode=ro' % Path(caminho).as_posix(), uri=True)
        try:
            sql = "SELECT id FROM historia_autorizacao WHERE situacao %s 'revogada'" % ('=' if revogadas else '!=')
            return {r[0] for r in con.execute(sql)}
        finally:
            con.close()
    except sqlite3.Error:
        return set()


def _restaurar_arquivos(cfg, lista, dados, carimbo):
    """Deixa as pastas de arquivos enviados como estavam no backup. Antes, guarda o estado atual numa lista de reserva."""
    origem = Path(lista).parent / PASTA_COPIAS
    reserva = Path(cfg['BACKUP_DIR']) / ('antes-da-restauracao-%s%s' % (carimbo, SUFIXO_LISTA))
    ultima = sorted(Path(cfg['BACKUP_DIR']).glob('mapa-*' + SUFIXO_LISTA), key=lambda a: a.stat().st_mtime)
    copiar_arquivos(cfg, reserva, _ler_lista(ultima[-1]) if ultima else None)
    alvo = {rel: i for rel, i in dados.get('arquivos', {}).items()}
    pastas = dict(pastas_arquivos(cfg))
    restaurados = mantidos = removidos = 0
    for rel, arq in _arquivos_atuais(cfg).items():
        if rel not in alvo:
            arq.unlink()                 # o arquivo novo continua na reserva (lista antes-da-restauracao)
            removidos += 1
    for rel, info in sorted(alvo.items()):
        raiz = next((r for r in pastas if rel.startswith(r + '/')), None)
        if raiz is None:
            continue
        destino = pastas[raiz] / rel[len(raiz) + 1:]
        if destino.is_file() and destino.stat().st_size == info['bytes'] and _sha256(destino) == info['sha256']:
            mantidos += 1
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_name(destino.name + '.tmp')
        shutil.copyfile(origem / info['sha256'][:2] / info['sha256'], tmp)
        os.replace(tmp, destino)
        restaurados += 1
    return {'restaurados': restaurados, 'mantidos': mantidos, 'removidos': removidos, 'reserva': reserva.name}


def _sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, 'rb') as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b''):
            h.update(bloco)
    return h.hexdigest()


# ------------------------------------------------------------------ backup e restauração
def fazer_backup(cfg):
    """Cópia online pela API de backup do SQLite, conferida com integrity_check, mais os arquivos enviados (cópia
    incremental em BACKUP_DIR/arquivos e a lista deles ao lado do banco); apaga cópias antigas."""
    origem = cfg['DB_PATH']
    pasta = Path(cfg['BACKUP_DIR'])
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / ('mapa-%s.db' % config.agora().strftime('%Y%m%d-%H%M%S'))
    n = 1
    while destino.exists():
        destino = pasta / ('mapa-%s-%d.db' % (config.agora().strftime('%Y%m%d-%H%M%S'), n))
        n += 1
    fonte = sqlite3.connect(str(origem), timeout=30)
    copia = sqlite3.connect(str(destino))
    try:
        fonte.backup(copia)
        resultado = copia.execute('PRAGMA integrity_check').fetchone()[0]
    finally:
        copia.close()
        fonte.close()
    if resultado != 'ok':
        destino.unlink(missing_ok=True)
        raise RuntimeError('a cópia não passou no integrity_check: %s' % resultado)
    anteriores = sorted((a for a in pasta.glob('mapa-*' + SUFIXO_LISTA)), key=lambda a: a.stat().st_mtime)
    arquivos = copiar_arquivos(cfg, _lista_de_arquivos(destino), _ler_lista(anteriores[-1]) if anteriores else None)
    apagados = 0
    corte = datetime.now().timestamp() - int(cfg.get('BACKUP_MANTER_DIAS', 14)) * 86400
    for arq in pasta.glob('mapa-*.db'):
        if arq != destino and arq.stat().st_mtime < corte:
            arq.unlink()
            _lista_de_arquivos(arq).unlink(missing_ok=True)
            apagados += 1
    copias_apagadas = limpar_copias(cfg)
    return {'arquivo': destino.name, 'bytes': destino.stat().st_size, 'apagados': apagados, 'arquivos': arquivos['arquivos'],
            'arquivos_novos': arquivos['novos'], 'arquivos_bytes': arquivos['bytes'], 'copias_apagadas': copias_apagadas}


def restaurar(cfg, arquivo):
    """Restaura um backup: o banco e, quando a cópia tem a lista ao lado (backups desde 06/12/2026), os arquivos enviados.
    Antes, copia o banco atual para BACKUP_DIR/antes-da-restauracao-*.db e guarda os arquivos atuais numa lista
    antes-da-restauracao-*.arquivos.json (nada se perde). Confere a cópia dos arquivos antes de mexer em qualquer coisa."""
    arquivo = Path(arquivo)
    if not arquivo.is_file():
        raise FileNotFoundError(str(arquivo))
    con = sqlite3.connect('file:%s?mode=ro' % arquivo.as_posix(), uri=True)
    try:
        if con.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('o arquivo de backup não passou no integrity_check')
    finally:
        con.close()
    lista = _lista_de_arquivos(arquivo)
    dados_lista = _ler_lista(lista) if lista.is_file() else None
    if lista.is_file() and dados_lista is None:
        raise RuntimeError('a lista de arquivos %s está ilegível' % lista.name)
    if dados_lista is not None:
        copias = lista.parent / PASTA_COPIAS
        faltam = sorted(rel for rel, i in dados_lista.get('arquivos', {}).items()
                        if not (copias / i['sha256'][:2] / i['sha256']).is_file())
        if faltam:
            raise RuntimeError('faltam %d arquivo(s) na cópia %s (ex.: %s); copie a pasta inteira de backups'
                               % (len(faltam), copias, ', '.join(faltam[:3])))
    destino = Path(cfg['DB_PATH'])
    pasta = Path(cfg['BACKUP_DIR'])
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = config.agora().strftime('%Y%m%d-%H%M%S')
    reserva = None
    revogadas_antes = _revogacoes(destino) if destino.is_file() else set()
    if destino.is_file():
        reserva = pasta / ('antes-da-restauracao-%s.db' % carimbo)
        atual = sqlite3.connect(str(destino), timeout=30)
        copia = sqlite3.connect(str(reserva))
        try:
            atual.backup(copia)
        finally:
            copia.close()
            atual.close()
    origem = sqlite3.connect(str(arquivo))
    alvo = sqlite3.connect(str(destino), timeout=30)
    try:
        origem.backup(alvo)
    finally:
        alvo.close()
        origem.close()
    aplicadas = migracoes.aplicar(destino)
    arquivos = _restaurar_arquivos(cfg, lista, dados_lista, carimbo) if dados_lista is not None else None
    # autorização revogada depois do backup volta a valer no banco restaurado: a equipe precisa revogar de novo (LGPD, art. 8º, § 5º)
    perdidas = sorted(revogadas_antes & _revogacoes(destino, revogadas=False))
    return {'reserva': str(reserva) if reserva else '', 'migracoes': aplicadas, 'arquivos': arquivos, 'revogacoes_perdidas': perdidas}


# ------------------------------------------------------------------ histórico das rotinas
@contextmanager
def execucao(caminho_db, tarefa):
    """Registra início, fim, situação e resumo de uma rotina em tarefas_execucoes."""
    con = sqlite3.connect(str(caminho_db), timeout=30)
    cur = con.execute('INSERT INTO tarefas_execucoes (tarefa, inicio, situacao) VALUES (?, ?, ?)',
                      (tarefa, config.agora().isoformat(timespec='seconds'), 'rodando'))
    con.commit()
    id_exec = cur.lastrowid
    estado = {'resumo': ''}
    try:
        yield estado
    except Exception as erro:
        con.execute('UPDATE tarefas_execucoes SET fim = ?, situacao = ?, resumo = ?, erro = ? WHERE id = ?',
                    (config.agora().isoformat(timespec='seconds'), 'erro', str(estado.get('resumo', ''))[:500],
                     ('%s: %s\n%s' % (erro.__class__.__name__, erro, traceback.format_exc(limit=4)))[:2000], id_exec))
        con.commit()
        con.close()
        raise
    con.execute('UPDATE tarefas_execucoes SET fim = ?, situacao = ?, resumo = ? WHERE id = ?',
                (config.agora().isoformat(timespec='seconds'), 'ok', str(estado.get('resumo', ''))[:500], id_exec))
    con.commit()
    con.close()


def ultimas_execucoes(con):
    saida = {}
    for t in TAREFAS:
        r = ultima_execucao(con, t)
        saida[t] = dict(r) if r else None
    return saida


def tamanho_banco(cfg):
    p = Path(cfg['DB_PATH'])
    return p.stat().st_size if p.is_file() else 0
