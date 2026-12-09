"""Pacote B (Guia): planta de demonstração usada pelos testes e pelas telas (este arquivo não tem testes).

Desenho fictício sobre o contorno real do Bloco A07 no OpenStreetMap (quadro de 83,4 x 21,1 m, prédio de x = 3 a 80,4 e
y = 3,1 a 18,1). Fonte marcada "Demonstração LASI": não é o levantamento do prédio e só entra em bancos temporários.

Térreo: corredor leste-oeste em y = 10,6 e um corredor curto da entrada principal (lado norte, x = 40) até ele; Salas 2
e 3 do cadastro (NURCA) ao norte, a "Coordenação (demonstração)" ao norte do outro lado do hall; escada e elevador ao
sul do corredor; dois banheiros (um acessível); entrada oeste com degrau; QR codes na entrada principal e na Sala 2.
1º andar: o mesmo corredor, Salas 4 e 5 do cadastro, "Laboratório (demonstração)", a mesma escada e o mesmo elevador
e um QR code perto da Sala 5.
"""
PREDIO = 'A07'
FONTE = 'Demonstração LASI: desenho fictício para testes e telas, não é o levantamento do prédio'
SALAS = {'s2': 'jersey-nazareno-sala-2', 's3': 'jersey-nazareno-sala-3', 's4': 'jersey-nazareno-sala-4', 's5': 'jersey-nazareno-sala-5'}


def ret(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def terreo(qr_predio='', qr_sala2=''):
    return [
        {'id': 'c1', 'tipo': 'corredor', 'pontos': [[4.5, 10.6], [79.0, 10.6]]},
        {'id': 'c2', 'tipo': 'corredor', 'pontos': [[40.0, 4.0], [40.0, 10.6]]},
        {'id': 's2', 'tipo': 'sala', 'pontos': ret(3.0, 3.1, 15.0, 9.6), 'rotulo': '', 'sala': SALAS['s2']},
        {'id': 's3', 'tipo': 'sala', 'pontos': ret(15.0, 3.1, 27.0, 9.6), 'rotulo': '', 'sala': SALAS['s3']},
        {'id': 's9', 'tipo': 'sala', 'pontos': ret(43.0, 3.1, 55.0, 9.6), 'rotulo': 'Coordenação (demonstração)', 'sala': ''},
        {'id': 'p1', 'tipo': 'porta', 'ponto': [12.0, 9.6]},
        {'id': 'p2', 'tipo': 'porta', 'ponto': [24.0, 9.6]},
        {'id': 'p3', 'tipo': 'porta', 'ponto': [46.0, 9.6]},
        {'id': 'e1', 'tipo': 'entrada', 'ponto': [40.0, 3.1], 'rotulo': 'Entrada principal', 'acessivel': True, 'principal': True},
        {'id': 'e2', 'tipo': 'entrada', 'ponto': [3.0, 10.6], 'rotulo': 'Entrada oeste', 'acessivel': False, 'principal': False},
        {'id': 'es1', 'tipo': 'escada', 'ponto': [31.0, 12.2], 'grupo': 'Escada 1'},
        {'id': 'el1', 'tipo': 'elevador', 'ponto': [35.0, 12.2], 'grupo': 'Elevador'},
        {'id': 'b1', 'tipo': 'banheiro', 'ponto': [49.0, 12.0], 'rotulo': 'Banheiro acessível', 'acessivel': True},
        {'id': 'b2', 'tipo': 'banheiro', 'ponto': [52.0, 12.0], 'rotulo': 'Banheiro', 'acessivel': False},
        {'id': 'q1', 'tipo': 'qr', 'ponto': [38.6, 4.0], 'codigo': qr_predio},
        {'id': 'q2', 'tipo': 'qr', 'ponto': [13.0, 9.8], 'codigo': qr_sala2},
    ]


def primeiro(qr_sala5=''):
    return [
        {'id': 'c1', 'tipo': 'corredor', 'pontos': [[4.5, 10.6], [79.0, 10.6]]},
        {'id': 's4', 'tipo': 'sala', 'pontos': ret(3.0, 3.1, 15.0, 9.6), 'rotulo': '', 'sala': SALAS['s4']},
        {'id': 's5', 'tipo': 'sala', 'pontos': ret(15.0, 3.1, 27.0, 9.6), 'rotulo': '', 'sala': SALAS['s5']},
        {'id': 's8', 'tipo': 'sala', 'pontos': ret(43.0, 3.1, 55.0, 9.6), 'rotulo': 'Laboratório (demonstração)', 'sala': ''},
        {'id': 'p1', 'tipo': 'porta', 'ponto': [12.0, 9.6]},
        {'id': 'p2', 'tipo': 'porta', 'ponto': [24.0, 9.6]},
        {'id': 'p3', 'tipo': 'porta', 'ponto': [46.0, 9.6]},
        {'id': 'es1', 'tipo': 'escada', 'ponto': [31.0, 12.2], 'grupo': 'Escada 1'},
        {'id': 'el1', 'tipo': 'elevador', 'ponto': [35.0, 12.2], 'grupo': 'Elevador'},
        {'id': 'q1', 'tipo': 'qr', 'ponto': [25.0, 9.8], 'codigo': qr_sala5},
    ]


def gerar_qrs():
    """QR codes do prédio, da Sala 2 e da Sala 5 (dentro de um app_context)."""
    import cadastro
    return {'predio': cadastro.gerar_qr('local', PREDIO)['codigo'], 'sala2': cadastro.gerar_qr('sala', SALAS['s2'])['codigo'],
            'sala5': cadastro.gerar_qr('sala', SALAS['s5'])['codigo']}


EMAIL = 'demonstracao@example.org'
SENHA = 'frase de teste do guia'
EXTRATOS = ('osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json', 'coleta.json', 'osm_extra.json', 'proppi_laboratorios.json')


def servidor_de_demonstracao(pasta, porta):
    """Para os testes no navegador: copia os extratos públicos para `pasta`, publica a planta de demonstração (num
    processo à parte, como a equipe faria), cria a conta "Demonstração LASI" com gerenciar.py e sobe servir.py em
    produção. Devolve (processo, endereço). Pare com parar_servidor(processo)."""
    import os
    import shutil
    import subprocess
    import sys
    import time
    import urllib.request
    from pathlib import Path
    mvp = Path(__file__).resolve().parent.parent
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome in EXTRATOS:
        if (mvp / 'data' / nome).is_file():
            shutil.copy(mvp / 'data' / nome, pasta / nome)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'EMAIL_', 'BACKUP_', 'LOG_', 'TILE_', 'ORTOFOTO_')) and k not in (
        'AMBIENTE', 'SECRET_KEY', 'BASE_URL', 'DATA_DIR', 'DB_PATH', 'HOST', 'PORT', 'ADMIN_PASSWORD', 'TRUST_PROXY', 'COOKIE_SECURE')}
    env.update({'AMBIENTE': 'producao', 'SECRET_KEY': 'guia-e2e-' + 'k' * 56, 'BASE_URL': 'https://mapa.teste.invalid', 'DATA_DIR': str(pasta),
                'HOST': '127.0.0.1', 'PORT': str(porta), 'EMAIL_MODO': 'arquivo', 'TILE_URL': 'off', 'WAITRESS_THREADS': '4',
                'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'})
    codigo = ('import sys\nsys.path.insert(0, %r)\nsys.path.insert(0, %r)\nfrom app import create_app\nimport test_interior_dados as d\n'
              'print(d.publicar_demo(create_app({"DATA_DIR": %r, "DB_PATH": %r})))\n') % (
        str(mvp), str(mvp / 'tests'), str(pasta), str(pasta / 'mapa.db'))
    subprocess.run([sys.executable, '-B', '-c', codigo], cwd=mvp, env=env, check=True, capture_output=True)
    senha = pasta.parent / 'senha-guia.txt'
    senha.write_text(SENHA + '\n', encoding='utf-8')
    subprocess.run([sys.executable, '-B', 'gerenciar.py', 'usuario-criar', '--email', EMAIL, '--nome', 'Demonstração LASI', '--papel', 'admin',
                    '--senha-arquivo', str(senha)], cwd=mvp, env=env, check=True, capture_output=True)
    log = open(pasta.parent / 'servidor-guia.log', 'wb')
    proc = subprocess.Popen([sys.executable, '-B', 'servir.py'], cwd=mvp, env=env, stdout=log, stderr=subprocess.STDOUT)
    proc.log = log
    base = 'http://localhost:%d' % porta
    for _ in range(160):
        try:
            with urllib.request.urlopen(base + '/saude', timeout=2) as r:
                if r.status == 200:
                    return proc, base
        except OSError:
            if proc.poll() is not None:
                break
            time.sleep(0.25)
    parar_servidor(proc)
    raise RuntimeError('o servidor não subiu: %s' % (pasta.parent / 'servidor-guia.log').read_text(encoding='utf-8', errors='replace')[-2000:])


def parar_servidor(proc):
    import os
    import subprocess
    if os.name == 'nt':                       # o python do venv abre um processo filho: derruba a árvore
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    if getattr(proc, 'log', None):
        proc.log.close()


def porta_livre():
    import socket
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


def publicar_demo(app, andares=(0, 1), quem='demonstracao@example.org'):
    """Grava, envia e publica a planta de demonstração (os mesmos passos da equipe, sem passar pelas telas).
    Devolve os códigos dos QR codes. Precisa de um pedido ativo (url_for) ou cria um."""
    import interior
    with app.test_request_context('/'):
        b = app.extensions['repositorio'].atual()
        loc = interior.predio(b, PREDIO)
        qrs = gerar_qrs()
        georef = interior.georef_novo(loc)
        salas = set(interior.salas_do_predio(b, loc.chave))
        validos = interior.qrs_do_predio(b, loc.chave)
        desenhos = {0: terreo(qrs['predio'], qrs['sala2']), 1: primeiro(qrs['sala5'])}
        for andar in andares:
            limpo = interior.validar({'elementos': desenhos[andar]}, georef, salas, validos)
            linha = interior.salvar(loc, andar, limpo, nota='demonstração', fonte=FONTE, quem=quem)
            interior.enviar(linha, quem)
            interior.publicar(interior.planta_por_id(linha['id']), quem)
    return qrs
