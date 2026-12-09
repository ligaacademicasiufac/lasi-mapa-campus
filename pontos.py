"""No campus (pacote A da expansão de 05/12/2026): tudo o que há dentro do campus, por categoria.

- Pontos do OpenStreetMap (data/osm_extra.json): banheiros, bebedouros, bancos para sentar, bicicletários, caixas, paradas,
  lixeiras, árvores, quadras, auditórios, escritórios... com a data da coleta e a atribuição (ODbL).
- Pontos que o OSM não tem, cadastrados pela equipe (reprografia, cantinas, pontos de táxi...), com horário, fotos e fonte.
  Começa vazio. Fluxo: rascunho -> publicado -> retirado; toda mudança vai para a auditoria.

Fotos: JPEG, PNG ou WebP de até 2,5 MB, conferidas pelo conteúdo (assinatura do arquivo e dimensões), sem os metadados
(GPS e câmera; no JPEG fica só a orientação), gravadas com nome aleatório em DATA_DIR/uploads/pontos (fora de static/) e
servidas por /campus/foto/<id> com o tipo certo e nosniff. Foto com pessoa identificável não entra (Código Civil, art. 20):
quem envia confirma isso no formulário.
"""
import secrets
import struct
from pathlib import Path

from flask import Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request, url_for

import auditoria
import cadastro
import config
import db
import geo
import seguranca
import texto

bp = Blueprint('pontos', __name__)
bp_equipe = Blueprint('pontos_equipe', __name__, url_prefix='/equipe/pontos')

GRUPOS = {
    'servicos': 'Serviços', 'alimentacao': 'Alimentação', 'mobilidade': 'Mobilidade', 'acessibilidade': 'Acessibilidade',
    'convivencia': 'Convivência', 'esporte': 'Esporte', 'ensino': 'Ensino e pesquisa', 'saude': 'Saúde', 'natureza': 'Natureza',
    'outros': 'Outros',
}
CORES_GRUPO = {'servicos': '#d99a1e', 'alimentacao': '#e06a3b', 'mobilidade': '#3d6fd1', 'acessibilidade': '#7b4fc4',
               'convivencia': '#8a7a52', 'esporte': '#4c9a3c', 'ensino': '#787bf5', 'saude': '#cf4b7f', 'natureza': '#2f7d4f',
               'outros': '#7d7d8a'}
# tipo -> (nome, ícone, grupo). Os tipos vêm de coleta/osm_extra.py (OSM) e do cadastro da equipe.
TIPOS = {
    'banheiro': ('Banheiro', 'bath', 'servicos'), 'bebedouro': ('Bebedouro', 'droplet', 'servicos'),
    'caixa': ('Caixa eletrônico', 'banknote', 'servicos'), 'agencia': ('Agência bancária', 'landmark', 'servicos'),
    'correio': ('Correio', 'mail', 'servicos'), 'telefone': ('Telefone público', 'phone', 'servicos'),
    'venda': ('Máquina de venda', 'shopping-bag', 'servicos'), 'reprografia': ('Reprografia', 'printer', 'servicos'),
    'loja': ('Loja', 'shopping-bag', 'servicos'), 'recarga': ('Tomada ou recarga', 'plug', 'servicos'),
    'atendimento': ('Atendimento ao público', 'info', 'servicos'), 'escritorio': ('Escritório ou entidade', 'briefcase', 'servicos'),
    'achados': ('Achados e perdidos', 'info', 'servicos'),
    'restaurante': ('Restaurante', 'utensils', 'alimentacao'), 'lanchonete': ('Lanchonete', 'utensils', 'alimentacao'),
    'cafe': ('Café', 'coffee', 'alimentacao'), 'cantina': ('Cantina', 'coffee', 'alimentacao'),
    'parada': ('Parada de ônibus', 'bus', 'mobilidade'), 'taxi': ('Ponto de táxi', 'car', 'mobilidade'),
    'mototaxi': ('Ponto de mototáxi', 'car', 'mobilidade'), 'bicicletario': ('Bicicletário', 'bike', 'mobilidade'),
    'estacionamento': ('Estacionamento', 'square-parking', 'mobilidade'), 'entrada': ('Entrada', 'door-open', 'mobilidade'),
    'travessia': ('Faixa de pedestres', 'route', 'mobilidade'), 'combustivel': ('Posto de combustível', 'car', 'mobilidade'),
    'rampa': ('Rampa ou rebaixamento', 'accessibility', 'acessibilidade'), 'escada': ('Escada', 'route', 'acessibilidade'),
    'elevador': ('Elevador', 'accessibility', 'acessibilidade'),
    'assento': ('Banco para sentar', 'armchair', 'convivencia'), 'abrigo': ('Abrigo', 'umbrella', 'convivencia'),
    'lixeira': ('Lixeira', 'trash-2', 'convivencia'), 'reciclagem': ('Coleta seletiva', 'trash-2', 'convivencia'),
    'fonte': ('Fonte ou chafariz', 'droplet', 'convivencia'), 'convivencia': ('Espaço de convivência', 'trees', 'convivencia'),
    'esporte': ('Esporte', 'trophy', 'esporte'),
    'biblioteca': ('Biblioteca', 'library-big', 'ensino'), 'auditorio': ('Auditório', 'theater', 'ensino'),
    'escola': ('Escola', 'school', 'ensino'), 'pesquisa': ('Pesquisa', 'flask-conical', 'ensino'),
    'farmacia': ('Farmácia', 'pill', 'saude'), 'saude': ('Saúde', 'heart-pulse', 'saude'),
    'arvore': ('Árvore', 'tree-deciduous', 'natureza'),
    'poste': ('Poste de luz', 'map-pin', 'outros'), 'templo': ('Templo', 'map-pin', 'outros'), 'turismo': ('Turismo', 'map-pin', 'outros'),
    'outro': ('Outro ponto', 'map-pin', 'outros'),
}
# o que a equipe cadastra (o que o OSM costuma não ter)
TIPOS_EQUIPE = ('reprografia', 'cantina', 'lanchonete', 'restaurante', 'cafe', 'taxi', 'mototaxi', 'banheiro', 'bebedouro', 'caixa',
                'recarga', 'atendimento', 'achados', 'bicicletario', 'elevador', 'rampa', 'entrada', 'abrigo', 'convivencia', 'outro')
# fora da lista "serviços do prédio" e dos resultados um a um da busca (são muitos e sem nome)
MIUDOS = {'arvore', 'assento', 'lixeira', 'travessia', 'poste'}
SITUACOES = {'rascunho': 'Rascunho', 'publicado': 'Publicado', 'retirado': 'Retirado'}
ACESSIVEL = {'sim': 'Acessível', 'parcial': 'Acesso em parte', 'nao': 'Sem acesso para cadeira de rodas'}
LICENCAS = ('CC BY 4.0', 'CC BY-SA 4.0', 'CC0 1.0', 'Uso autorizado pela UFAC')
FOTO_MAX_BYTES = 2_500_000
FOTOS_POR_PONTO = 4
TIPOS_IMAGEM = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}
ETIQUETAS_PUBLICAS = {'name': 'Nome', 'opening_hours': 'Horário', 'wheelchair': 'Cadeira de rodas', 'description': 'Descrição',
                      'surface': 'Piso', 'covered': 'Coberto', 'capacity': 'Capacidade', 'access': 'Acesso', 'fee': 'Pago',
                      'sport': 'Esporte', 'bench': 'Banco', 'shelter_type': 'Tipo de abrigo', 'level': 'Andar'}


def base():
    return current_app.extensions['repositorio'].atual()


def tipo_info(tipo):
    nome, ic, grupo = TIPOS.get(tipo, TIPOS['outro'])
    return {'tipo': tipo, 'nome': nome, 'icone': ic, 'grupo': grupo, 'grupo_nome': GRUPOS[grupo], 'cor': CORES_GRUPO[grupo]}


# ------------------------------------------------------------------------------------------- leitura
def pontos_osm():
    import vista
    extra = vista.osm_extra() or {}
    saida = [dict(p, origem='osm', id='osm:' + p['osm']) for p in extra.get('pontos', [])]
    # áreas e prédios com ponto de interesse (quadra, anfiteatro, chafariz...) entram pelo centro
    for a in extra.get('areas', []):
        if a.get('ponto') and a['tipo'] != 'estacionamento':
            saida.append({'osm': a['osm'], 'tipo': a['ponto'], 'nome': a.get('nome', ''), 'lonlat': a['centro'], 'tags': a.get('tags', {}),
                          'origem': 'osm', 'id': 'osm:' + a['osm'], 'area': True})
    for p in extra.get('predios', []):
        if p.get('ponto'):
            saida.append({'osm': p['osm'], 'tipo': p['ponto'], 'nome': p.get('nome', ''), 'lonlat': p['centro'], 'tags': p.get('tags', {}),
                          'origem': 'osm', 'id': 'osm:' + p['osm'], 'predio': True})
    return saida


def fonte_osm():
    import vista
    return (vista.osm_extra() or {}).get('fonte') or {}


def pontos_equipe(situacoes=('publicado',)):
    marcas = ','.join('?' for _ in situacoes)
    linhas = [dict(r) for r in db.todos('SELECT * FROM ponto_equipe WHERE situacao IN (%s) ORDER BY nome' % marcas, tuple(situacoes))]
    fotos = {}
    if linhas:
        ids = [r['id'] for r in linhas]
        for f in db.todos('SELECT * FROM ponto_foto WHERE ponto_id IN (%s) ORDER BY id' % ','.join('?' for _ in ids), ids):
            fotos.setdefault(f['ponto_id'], []).append(dict(f))
    for r in linhas:
        r['fotos'] = fotos.get(r['id'], [])
        r['origem'] = 'equipe'
        r['lonlat'] = [r['lon'], r['lat']] if r['lon'] is not None and r['lat'] is not None else None
    return linhas


def contagem_equipe():
    return {r['situacao']: r['n'] for r in db.todos('SELECT situacao, COUNT(*) AS n FROM ponto_equipe GROUP BY situacao')}


def _indice(b):
    """Caixas dos prédios e áreas (em graus), para achar rápido o prédio de um ponto. Guardado por versão dos dados."""
    import vista

    def montar():
        saida = []
        for l in b.locais.values():
            if l.tipo not in ('predio', 'area') or not l.aneis:
                continue
            pts = [c for poli in l.aneis for c in poli[0]]
            saida.append((l, min(c[0] for c in pts), min(c[1] for c in pts), max(c[0] for c in pts), max(c[1] for c in pts)))
        return saida
    return vista._memo('indice_locais', b, montar)


def _predio_do_ponto(b, lonlat, raio=15, so_com_nome=False):
    """Prédio que contém o ponto ou o mais perto dele até `raio` metros (ou None)."""
    p = tuple(lonlat)
    folga = raio / 108000.0 + 1e-6            # metros -> graus (com sobra para a longitude no Acre)
    melhor, dist = None, None
    for l, x0, y0, x1, y1 in _indice(b):
        if so_com_nome and l.sem_nome:
            continue
        if not (x0 - folga <= p[0] <= x1 + folga and y0 - folga <= p[1] <= y1 + folga):
            continue
        d = min(geo.distancia_ao_poligono(p, poli) for poli in l.aneis)
        if d <= raio and (dist is None or d < dist):
            melhor, dist = l, d
    return melhor


def _osm_indexados(b):
    """Pontos do OSM com o prédio onde caem (até 15 m) e o prédio com nome mais perto (até 40 m), por versão dos dados."""
    import vista

    def montar():
        saida, vistos = [], set()
        for p in pontos_osm():
            dentro = _predio_do_ponto(b, p['lonlat'], 15)
            if p.get('predio'):
                # prédio com ponto de interesse (ex.: amenity=restaurant): um por prédio do mapa, mesmo com várias partes no OSM
                chave = b.por_osm.get(p['osm']) or (dentro.chave if dentro is not None else p['osm'])
                if (chave, p['tipo']) in vistos:
                    continue
                vistos.add((chave, p['tipo']))
                dentro = b.local(chave) or dentro
            perto = _predio_do_ponto(b, p['lonlat'], 40, so_com_nome=True)
            saida.append(dict(p, dentro=dentro.chave if dentro is not None else '', perto_chave=perto.chave if perto is not None else '',
                              info=tipo_info(p['tipo'])))
        return saida
    return vista._memo('pontos_osm', b, montar)


def _visivel(b, ponto, ocultos):
    if ponto.get('local_chave') and ponto['local_chave'] in ocultos:
        return False
    if ponto.get('dentro') is not None and 'origem' in ponto and ponto['origem'] == 'osm':
        return ponto['dentro'] not in ocultos
    if ponto.get('lonlat'):
        dentro = _predio_do_ponto(b, ponto['lonlat'], 0)
        if dentro is not None and dentro.chave in ocultos:
            return False
    return True


def todos_publicos(b):
    """Pontos do OSM e da equipe (publicados), sem os que caem num lugar da lista de exclusões."""
    ocultos = cadastro.locais_ocultos()
    saida = [p for p in _osm_indexados(b) if not ocultos or _visivel(b, p, ocultos)]
    for p in pontos_equipe():
        if not p['lonlat'] and p['local_chave']:
            l = b.local(p['local_chave'])
            p['lonlat'] = list(l.centro) if l is not None else None
        if _visivel(b, p, ocultos):
            dentro = b.local(p['local_chave']) if p['local_chave'] else (_predio_do_ponto(b, p['lonlat'], 15) if p['lonlat'] else None)
            saida.append(dict(p, info=tipo_info(p['categoria']), tipo=p['categoria'], id='eq:%d' % p['id'],
                              dentro=dentro.chave if dentro is not None else ''))
    return saida


def feicoes_mapa(b):
    """GeoJSON dos pontos para a vista (as árvores vão numa camada própria)."""
    feicoes = []
    for p in todos_publicos(b):
        if not p.get('lonlat') or p['tipo'] == 'arvore':
            continue
        feicoes.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': p['lonlat']},
                        'properties': {'id': p['id'], 'tipo': p['tipo'], 'grupo': p['info']['grupo'], 'nome': p.get('nome') or p['info']['nome'],
                                       'origem': p['origem'], 'miudo': p['tipo'] in MIUDOS}})
    return {'type': 'FeatureCollection', 'features': feicoes}


def servicos_do_predio(b, local):
    """Pontos dentro do prédio ou a até 15 m dele (sem árvores, bancos, lixeiras e faixas, e sem o próprio prédio quando
    ele mesmo é o ponto, como o restaurante com amenity=restaurant: isso já está na categoria)."""
    return [p for p in todos_publicos(b) if p['tipo'] not in MIUDOS and not (p.get('predio') and p.get('dentro') == local.chave)
            and (p.get('local_chave') == local.chave or p.get('dentro') == local.chave)]


def por_tipo(lista):
    grupos = {}
    for p in lista:
        grupos.setdefault(p['tipo'], []).append(p)
    return grupos


def resumo_campus(b, lista=None):
    """Contagens por grupo e por tipo, e os números de áreas verdes, água e esporte."""
    import vista
    lista = lista if lista is not None else todos_publicos(b)
    tipos = {}
    for p in lista:
        tipos[p['tipo']] = tipos.get(p['tipo'], 0) + 1
    grupos = {k: 0 for k in GRUPOS}
    for t, n in tipos.items():
        grupos[tipo_info(t)['grupo']] += n
    extra = vista.osm_extra() or {}
    areas = extra.get('areas') or []
    verde = [a for a in areas if a['tipo'] in ('grama', 'jardim', 'parque', 'cultivo', 'mata', 'arbustos')]
    return {'tipos': tipos, 'grupos': grupos, 'verde_n': len(verde), 'verde_m2': sum(a.get('area_m2') or 0 for a in verde),
            'agua_n': sum(1 for a in areas if a['tipo'] in ('agua', 'alagado')), 'esporte_n': sum(1 for a in areas if a['tipo'] in ('esporte', 'pista')),
            'caminhos_n': sum(1 for v in extra.get('vias', []) if v.get('caminho')), 'resumo': extra.get('resumo') or {}}


# ------------------------------------------------------------------------------------------- busca
def itens_busca(b):
    import busca
    itens = []
    lista = todos_publicos(b)
    ja_na_busca = {p['osm'] for p in b.pontos}
    contagem = {}
    for p in lista:
        contagem[p['tipo']] = contagem.get(p['tipo'], 0) + 1
    for tipo, n in contagem.items():
        info = tipo_info(tipo)
        itens.append(busca.Item('ponto', 'tipo-' + tipo, info['nome'] + ('s' if n > 1 and not info['nome'].endswith('s') and ' ' not in info['nome'] else ''),
                                '%d no campus · %s' % (n, info['grupo_nome']), url_for('vista.pontos.campus', tipo=tipo) + '#lista',
                                textos=[info['nome'], info['grupo_nome'], tipo], icone=info['icone']))
    for p in lista:
        info = p['info']
        if p['origem'] == 'equipe':
            onde = b.local(p['local_chave']).nome if p.get('local_chave') and b.local(p['local_chave']) else 'No campus'
            itens.append(busca.Item('ponto', p['id'], p['nome'], '%s · %s' % (info['nome'], onde),
                                    url_for('vista.pontos.ponto', ident=p['id'].split(':', 1)[1]),
                                    textos=[info['nome'], p.get('descricao', ''), p.get('horario', '')], icone=info['icone']))
        elif p.get('nome') and p['tipo'] not in MIUDOS and p['osm'] not in ja_na_busca and not p.get('predio'):
            itens.append(busca.Item('ponto', p['id'], p['nome'], '%s · OpenStreetMap' % info['nome'],
                                    url_for('vista.vista') + '#ponto=' + p['id'], textos=[info['nome']], icone=info['icone']))
    return itens


# ------------------------------------------------------------------------------------------- páginas públicas
@bp.get('/campus')
def campus():
    b = base()
    lista = todos_publicos(b)
    tipo = request.args.get('tipo', '')
    grupo = request.args.get('grupo', '')
    if tipo and tipo not in TIPOS:
        tipo = ''
    if grupo and grupo not in GRUPOS:
        grupo = ''
    filtrada = [p for p in lista if (not tipo or p['tipo'] == tipo) and (not grupo or p['info']['grupo'] == grupo)]
    import vista
    filtrada.sort(key=lambda p: (GRUPOS_ORDEM.index(p['info']['grupo']), p['info']['nome'], not p.get('nome'), texto.normalizar(p.get('nome') or '')))
    ocultos = cadastro.locais_ocultos()
    copias = []
    for p in filtrada:                               # cópias: a lista do OSM fica guardada e não muda por pedido
        chave = p.get('perto_chave') if p['origem'] == 'osm' else (p.get('local_chave') or p.get('dentro'))
        perto = b.local(chave) if chave else None
        copias.append(dict(p, perto=perto.nome if perto is not None and not perto.sem_nome and perto.chave not in ocultos else ''))
    filtrada = copias
    return render_template('pontos_campus.html', lista=filtrada, total=len(lista), resumo=resumo_campus(b, lista), tipo=tipo, grupo=grupo,
                           GRUPOS=GRUPOS, CORES_GRUPO=CORES_GRUPO, tipo_info=tipo_info, fonte=fonte_osm(), MIUDOS=MIUDOS,
                           n_estac=len(vista.estacionamentos_osm(b)), n_pesquisa=len(vista.itens_pesquisa(b)),
                           predios=vista.resumo_vista(b), ETIQUETAS=ETIQUETAS_PUBLICAS)


GRUPOS_ORDEM = list(GRUPOS)


def _ponto_publico(ident):
    """Só pontos publicados nas rotas públicas. Rascunho e retirado: a equipe vê pela tela de edição (/equipe/pontos/<id>),
    que o service worker do PWA nunca guarda."""
    if not str(ident).isdigit():
        abort(404)
    p = next((x for x in pontos_equipe(('publicado',)) if x['id'] == int(ident)), None)
    if p is None:
        abort(404)
    return p


@bp.get('/campus/ponto/<ident>')
def ponto(ident):
    b = base()
    p = _ponto_publico(ident)
    l = b.local(p['local_chave']) if p['local_chave'] else None
    if l is not None and l.chave in cadastro.locais_ocultos():
        abort(404)
    return render_template('pontos_ponto.html', p=p, l=l, info=tipo_info(p['categoria']), ACESSIVEL=ACESSIVEL, SITUACOES=SITUACOES)


@bp.get('/campus/foto/<int:fid>')
def foto(fid):
    """Foto de um ponto publicado, servida com o tipo gravado (conferido pelo conteúdo) e nosniff."""
    return _enviar_foto(fid, so_publicadas=True)


def _enviar_foto(fid, so_publicadas):
    f = db.um('SELECT f.*, p.situacao FROM ponto_foto f JOIN ponto_equipe p ON p.id = f.ponto_id WHERE f.id = ?', (fid,))
    if f is None or (so_publicadas and f['situacao'] != 'publicado'):
        abort(404)
    caminho = pasta_fotos() / f['arquivo']
    if not caminho.is_file() or caminho.parent != pasta_fotos():
        abort(404)
    # lida de uma vez (no máximo 2,5 MB): nenhum arquivo fica aberto depois da resposta (no Windows, isso travaria o "apagar")
    resp = Response(caminho.read_bytes(), mimetype=f['tipo'])
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Content-Disposition'] = 'inline; filename="ponto-%d-foto-%d.%s"' % (f['ponto_id'], f['id'], TIPOS_IMAGEM[f['tipo']])
    resp.headers['Cache-Control'] = 'public, max-age=3600' if f['situacao'] == 'publicado' else 'private, no-store'
    return resp


def painel_ponto(b, ident):
    """Dados do painel lateral da vista para um ponto ('osm:node/1' ou 'eq:3')."""
    origem, _, chave = (ident or '').partition(':')
    ocultos = cadastro.locais_ocultos()
    if origem == 'osm':
        p = next((x for x in pontos_osm() if x['osm'] == chave), None)
        if p is None or not _visivel(b, p, ocultos):
            return None
        perto = _predio_do_ponto(b, p['lonlat'], 40)
        tags = {ETIQUETAS_PUBLICAS[k]: v for k, v in (p.get('tags') or {}).items() if k in ETIQUETAS_PUBLICAS and k != 'name'}
        return {'p': p, 'info': tipo_info(p['tipo']), 'perto': perto, 'tags': tags, 'fonte': fonte_osm()}
    if origem == 'eq' and chave.isdigit():
        p = next((x for x in pontos_equipe() if x['id'] == int(chave)), None)
        if p is None or not _visivel(b, p, ocultos):
            return None
        perto = b.local(p['local_chave']) if p['local_chave'] else (_predio_do_ponto(b, p['lonlat'], 40) if p['lonlat'] else None)
        return {'p': p, 'info': tipo_info(p['categoria']), 'perto': perto, 'tags': {}, 'fonte': {}}
    return None


# ------------------------------------------------------------------------------------------- fotos: validação pelo conteúdo
class FotoInvalida(ValueError):
    pass


def pasta_fotos():
    pasta = Path(current_app.config['DATA_DIR']).resolve() / 'uploads' / 'pontos'
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def tipo_da_imagem(dados):
    """Tipo pela assinatura do arquivo (não pelo nome nem pelo que o navegador diz)."""
    if dados[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if dados[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if dados[:4] == b'RIFF' and dados[8:12] == b'WEBP':
        return 'image/webp'
    return ''


def dimensoes(dados, tipo):
    """(largura, altura) lidas do cabeçalho da imagem, ou None se o arquivo não fecha com o formato."""
    try:
        if tipo == 'image/png':
            if dados[12:16] != b'IHDR':
                return None
            return struct.unpack('>II', dados[16:24])
        if tipo == 'image/webp':
            pedaco = dados[12:16]
            if pedaco == b'VP8 ' and dados[23:26] == b'\x9d\x01\x2a':
                w, h = struct.unpack('<HH', dados[26:30])
                return w & 0x3fff, h & 0x3fff
            if pedaco == b'VP8L' and dados[20:21] == b'\x2f':
                bits = struct.unpack('<I', dados[21:25])[0]
                return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
            if pedaco == b'VP8X':
                w = int.from_bytes(dados[24:27], 'little') + 1
                h = int.from_bytes(dados[27:30], 'little') + 1
                return w, h
            return None
        if tipo == 'image/jpeg':
            i = 2
            while i + 9 < len(dados):
                if dados[i] != 0xff:
                    return None
                marca = dados[i + 1]
                if marca in (0xd8, 0x01) or 0xd0 <= marca <= 0xd7:
                    i += 2
                    continue
                tamanho = struct.unpack('>H', dados[i + 2:i + 4])[0]
                if marca in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    h, w = struct.unpack('>HH', dados[i + 5:i + 9])
                    return w, h
                if marca == 0xda:
                    return None
                i += 2 + tamanho
    except struct.error:
        return None
    return None


def _orientacao_exif(seg):
    """Valor da etiqueta Orientation (0x0112) de um segmento APP1 'Exif', ou None."""
    if seg[:6] != b'Exif\x00\x00':
        return None
    tiff = seg[6:]
    ordem = {b'II': '<', b'MM': '>'}.get(tiff[:2])
    if not ordem or len(tiff) < 8:
        return None
    try:
        ifd = struct.unpack(ordem + 'I', tiff[4:8])[0]
        n = struct.unpack(ordem + 'H', tiff[ifd:ifd + 2])[0]
        for k in range(n):
            e = tiff[ifd + 2 + 12 * k: ifd + 14 + 12 * k]
            if len(e) < 12:
                break
            tag, tipo_, _ = struct.unpack(ordem + 'HHI', e[:8])
            if tag == 0x0112 and tipo_ == 3:
                v = struct.unpack(ordem + 'H', e[8:10])[0]
                return v if 1 <= v <= 8 else None
    except struct.error:
        return None
    return None


def _exif_so_orientacao(valor):
    tiff = b'II*\x00' + struct.pack('<I', 8) + struct.pack('<H', 1) + struct.pack('<HHIHH', 0x0112, 3, 1, valor, 0) + struct.pack('<I', 0)
    corpo = b'Exif\x00\x00' + tiff
    return b'\xff\xe1' + struct.pack('>H', len(corpo) + 2) + corpo


def sem_metadados(dados, tipo):
    """Tira GPS, câmera, comentários e XMP. No JPEG fica só a orientação (para a foto não aparecer deitada)."""
    if tipo == 'image/jpeg':
        saida, i, orient = bytearray(b'\xff\xd8'), 2, None
        while i + 4 <= len(dados):
            if dados[i] != 0xff:
                raise FotoInvalida('JPEG com estrutura inesperada.')
            marca = dados[i + 1]
            if marca == 0xda:                       # começo da imagem: copia o resto como está
                if orient and orient != 1:
                    saida[2:2] = _exif_so_orientacao(orient)
                saida += dados[i:]
                return bytes(saida)
            if marca in (0x01,) or 0xd0 <= marca <= 0xd7:
                saida += dados[i:i + 2]
                i += 2
                continue
            tamanho = struct.unpack('>H', dados[i + 2:i + 4])[0]
            seg = dados[i:i + 2 + tamanho]
            if marca == 0xe1:
                orient = orient or _orientacao_exif(seg[4:])
            elif marca == 0xfe or (0xe3 <= marca <= 0xef and marca != 0xee):
                pass                                # comentário e APPn de câmera (APP2 ICC e APP14 Adobe ficam)
            else:
                saida += seg
            i += 2 + tamanho
        raise FotoInvalida('JPEG incompleto.')
    if tipo == 'image/png':
        saida, i = bytearray(dados[:8]), 8
        while i + 8 <= len(dados):
            tamanho = struct.unpack('>I', dados[i:i + 4])[0]
            nome = dados[i + 4:i + 8]
            pedaco = dados[i:i + 12 + tamanho]
            if nome not in (b'tEXt', b'zTXt', b'iTXt', b'eXIf', b'tIME'):
                saida += pedaco
            i += 12 + tamanho
            if nome == b'IEND':
                return bytes(saida)
        raise FotoInvalida('PNG incompleto.')
    if tipo == 'image/webp':
        corpo, i = bytearray(), 12
        while i + 8 <= len(dados):
            nome = dados[i:i + 4]
            tamanho = struct.unpack('<I', dados[i + 4:i + 8])[0]
            pedaco = dados[i:i + 8 + tamanho + (tamanho & 1)]
            if nome == b'VP8X':
                pedaco = bytearray(pedaco)
                pedaco[8] &= ~0x0c & 0xff            # tira as marcas de EXIF e XMP
                corpo += pedaco
            elif nome not in (b'EXIF', b'XMP '):
                corpo += pedaco
            i += 8 + tamanho + (tamanho & 1)
        return b'RIFF' + struct.pack('<I', len(corpo) + 4) + b'WEBP' + bytes(corpo)
    raise FotoInvalida('Formato não aceito.')


def validar_foto(dados):
    """(tipo, largura, altura, bytes limpos). Erros viram FotoInvalida com a mensagem para a tela."""
    if not dados:
        raise FotoInvalida('Escolha uma foto.')
    if len(dados) > FOTO_MAX_BYTES:
        raise FotoInvalida('A foto passa de 2,5 MB. Reduza no celular e tente de novo.')
    tipo = tipo_da_imagem(dados)
    if not tipo:
        raise FotoInvalida('O arquivo não é JPEG, PNG nem WebP (conferido pelo conteúdo, não pelo nome).')
    dim = dimensoes(dados, tipo)
    if not dim or not (32 <= dim[0] <= 8000 and 32 <= dim[1] <= 8000):
        raise FotoInvalida('Não deu para ler as dimensões da imagem (de 32 a 8000 pixels).')
    return tipo, dim[0], dim[1], sem_metadados(dados, tipo)


# ------------------------------------------------------------------------------------------- área da equipe
@bp_equipe.before_request
def _modo_local():
    if getattr(g, 'usuario', None) is None:
        g.modo_local = seguranca.modo_local_permitido()


@bp_equipe.get('/foto/<int:fid>')
@seguranca.so_equipe
def foto_equipe(fid):
    """Foto de qualquer ponto (também rascunho ou retirado), só para a equipe."""
    return _enviar_foto(fid, so_publicadas=False)


@bp_equipe.get('/')
@seguranca.so_equipe
def lista():
    b = base()
    linhas = pontos_equipe(tuple(SITUACOES))
    for p in linhas:
        p['local'] = b.local(p['local_chave']) if p['local_chave'] else None
    return render_template('pontos_equipe_lista.html', linhas=linhas, SITUACOES=SITUACOES, tipo_info=tipo_info,
                           contagem=contagem_equipe())


def _candidatos(b):
    return [l for l in b.locais_ordenados() if l.tipo in ('predio', 'area') and not l.sem_nome]


def _dentro_do_campus(b, lonlat, folga_m=30):
    import vista
    polis = vista.contorno(b)
    if not polis:
        return True
    p = tuple(lonlat)
    return any(geo.distancia_ao_poligono(p, poli) <= folga_m for poli in polis)


def _ler_form(b, atual=None):
    f = request.form
    erros, d = {}, {}
    d['categoria'] = f.get('categoria', '')
    if d['categoria'] not in TIPOS_EQUIPE:
        erros['categoria'] = 'Escolha o tipo do ponto.'
    d['nome'] = ' '.join((f.get('nome') or '').split())[:80]
    if len(d['nome']) < 3:
        erros['nome'] = 'Dê um nome curto (3 a 80 letras), como aparece no local.'
    d['descricao'] = ' '.join((f.get('descricao') or '').split())[:300]
    d['local_chave'] = ''
    l = b.local(f.get('local_chave', '')) if f.get('local_chave') else None
    if f.get('local_chave') and l is None:
        erros['local_chave'] = 'Escolha um prédio da lista.'
    elif l is not None:
        d['local_chave'] = l.chave
    andar = (f.get('andar') or '').strip()
    d['andar'] = int(andar) if andar.isdigit() and int(andar) <= 20 else None
    d['lon'] = d['lat'] = None
    lon, lat = (f.get('lon') or '').strip().replace(',', '.'), (f.get('lat') or '').strip().replace(',', '.')
    if lon or lat:
        try:
            d['lon'], d['lat'] = round(float(lon), 6), round(float(lat), 6)
        except ValueError:
            erros['posicao'] = 'Longitude e latitude precisam ser números (ex.: -67.8657 e -9.9549).'
        else:
            if not _dentro_do_campus(b, (d['lon'], d['lat'])):
                erros['posicao'] = 'A posição está fora do campus. Use o GPS perto do ponto ou escolha o prédio.'
                d['lon'] = d['lat'] = None
    if d['lon'] is None and not d['local_chave'] and 'posicao' not in erros:
        erros['posicao'] = 'Marque a posição pelo GPS ou escolha o prédio onde fica.'
    d['horario'] = ' '.join((f.get('horario') or '').split())[:120]
    d['acessivel'] = f.get('acessivel', '') if f.get('acessivel', '') in ACESSIVEL else ''
    d['fonte'] = ' '.join((f.get('fonte') or '').split())[:200]
    if len(d['fonte']) < 5:
        erros['fonte'] = 'Diga de onde veio a informação (ex.: levantamento em campo em %s).' % config.hoje().strftime('%d/%m/%Y')
    d['fonte_url'] = (f.get('fonte_url') or '').strip()[:300]
    if d['fonte_url'] and not d['fonte_url'].startswith(('https://', 'http://')):
        erros['fonte_url'] = 'O link precisa começar com https://.'
    verif = (f.get('verificado_em') or '').strip()
    d['verificado_em'] = None
    if verif:
        try:
            from datetime import date
            dia = date.fromisoformat(verif)
        except ValueError:
            erros['verificado_em'] = 'Data inválida.'
        else:
            if dia > config.hoje():
                erros['verificado_em'] = 'A data da conferência não pode ser no futuro.'
            else:
                d['verificado_em'] = dia.isoformat()
    return d, erros


CAMPOS = ('categoria', 'nome', 'descricao', 'local_chave', 'andar', 'lon', 'lat', 'horario', 'acessivel', 'fonte', 'fonte_url', 'verificado_em')


@bp_equipe.route('/novo', methods=['GET', 'POST'])
@seguranca.so_equipe
def novo():
    b = base()
    erros = {}
    valores = {'fonte': 'levantamento em campo em %s' % config.hoje().strftime('%d/%m/%Y'), 'verificado_em': config.hoje().isoformat(),
               'local_chave': request.args.get('local', '')}
    if request.method == 'POST':
        valores, erros = _ler_form(b)
        if not erros:
            agora, quem = db.agora_iso(), auditoria.quem()[1][:120]
            situacao = 'publicado' if request.form.get('publicar') == '1' else 'rascunho'
            cur = db.executar('INSERT INTO ponto_equipe (%s, situacao, criado_em, criado_por, atualizado_em, atualizado_por) '
                              'VALUES (%s, ?, ?, ?, ?, ?)' % (', '.join(CAMPOS), ', '.join('?' for _ in CAMPOS)),
                              [valores[c] for c in CAMPOS] + [situacao, agora, quem, agora, quem])
            auditoria.registrar('ponto cadastrado', '%s (%s, %s)' % (valores['nome'], tipo_info(valores['categoria'])['nome'], situacao),
                                categoria='cadastro')
            flash('%s salvo (%s). Agora você pode juntar fotos.' % (valores['nome'], SITUACOES[situacao].lower()), 'ok')
            return redirect(url_for('vista.pontos_equipe.editar', pid=cur.lastrowid) + '#fotos')
    return render_template('pontos_equipe_form.html', p=None, valores=valores, erros=erros, candidatos=_candidatos(b),
                           TIPOS_EQUIPE=TIPOS_EQUIPE, tipo_info=tipo_info, ACESSIVEL=ACESSIVEL, LICENCAS=LICENCAS, hoje=config.hoje())


def _ponto_equipe(pid):
    linha = db.um('SELECT * FROM ponto_equipe WHERE id = ?', (pid,))
    if linha is None:
        abort(404)
    p = dict(linha)
    p['fotos'] = [dict(r) for r in db.todos('SELECT * FROM ponto_foto WHERE ponto_id = ? ORDER BY id', (pid,))]
    return p


@bp_equipe.route('/<int:pid>', methods=['GET', 'POST'])
@seguranca.so_equipe
def editar(pid):
    b = base()
    p = _ponto_equipe(pid)
    erros = {}
    valores = {c: p[c] for c in CAMPOS}
    if request.method == 'POST':
        valores, erros = _ler_form(b, p)
        if not erros:
            agora, quem = db.agora_iso(), auditoria.quem()[1][:120]
            db.executar('UPDATE ponto_equipe SET %s, atualizado_em = ?, atualizado_por = ? WHERE id = ?' % ', '.join('%s = ?' % c for c in CAMPOS),
                        [valores[c] for c in CAMPOS] + [agora, quem, pid])
            mudou = [c for c in CAMPOS if p[c] != valores[c]]
            auditoria.registrar('ponto atualizado', '%s: %s' % (valores['nome'], ', '.join(mudou) or 'sem mudança'), categoria='cadastro')
            flash('%s atualizado.' % valores['nome'], 'ok')
            return redirect(url_for('vista.pontos_equipe.editar', pid=pid))
    return render_template('pontos_equipe_form.html', p=p, valores=valores, erros=erros, candidatos=_candidatos(b),
                           TIPOS_EQUIPE=TIPOS_EQUIPE, tipo_info=tipo_info, ACESSIVEL=ACESSIVEL, LICENCAS=LICENCAS, hoje=config.hoje(),
                           SITUACOES=SITUACOES, FOTOS_POR_PONTO=FOTOS_POR_PONTO)


@bp_equipe.post('/<int:pid>/situacao')
@seguranca.so_equipe
def situacao(pid):
    p = _ponto_equipe(pid)
    nova = request.form.get('situacao', '')
    if nova not in SITUACOES:
        abort(400)
    db.executar('UPDATE ponto_equipe SET situacao = ?, atualizado_em = ?, atualizado_por = ? WHERE id = ?',
                (nova, db.agora_iso(), auditoria.quem()[1][:120], pid))
    auditoria.registrar('ponto %s' % SITUACOES[nova].lower(), p['nome'], categoria='cadastro')
    flash('%s: %s.' % (p['nome'], SITUACOES[nova].lower()), 'ok')
    return redirect(url_for('vista.pontos_equipe.editar', pid=pid))


@bp_equipe.post('/<int:pid>/foto')
@seguranca.so_equipe
def foto_enviar(pid):
    p = _ponto_equipe(pid)
    volta = url_for('vista.pontos_equipe.editar', pid=pid) + '#fotos'
    if len(p['fotos']) >= FOTOS_POR_PONTO:
        flash('Cada ponto aceita até %d fotos. Apague uma antes de enviar outra.' % FOTOS_POR_PONTO, 'erro')
        return redirect(volta)
    f = request.form
    arquivo = request.files.get('foto')
    descricao = ' '.join((f.get('descricao') or '').split())[:200]
    credito = ' '.join((f.get('credito') or '').split())[:120]
    licenca = f.get('licenca', '')
    problemas = []
    if f.get('sem_pessoas') != '1':
        problemas.append('Confirme que a foto não mostra pessoas identificáveis (foto de pessoa precisa de autorização por escrito).')
    if len(descricao) < 5:
        problemas.append('Descreva a foto em poucas palavras (texto alternativo para leitores de tela).')
    if len(credito) < 3:
        problemas.append('Diga quem fez a foto (setor ou projeto).')
    if licenca not in LICENCAS:
        problemas.append('Escolha a licença da foto.')
    dados = arquivo.read(FOTO_MAX_BYTES + 1) if arquivo else b''
    try:
        tipo, largura, altura, limpos = validar_foto(dados)
    except FotoInvalida as erro:
        problemas.append(str(erro))
    if problemas:
        flash(' '.join(problemas), 'erro')
        return redirect(volta)
    nome = '%s.%s' % (secrets.token_hex(16), TIPOS_IMAGEM[tipo])
    destino = pasta_fotos() / nome
    destino.write_bytes(limpos)
    db.executar('INSERT INTO ponto_foto (ponto_id, arquivo, tipo, bytes, largura, altura, descricao, credito, licenca, sem_pessoas, '
                'criado_em, criado_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)',
                (pid, nome, tipo, len(limpos), largura, altura, descricao, credito, licenca, db.agora_iso(), auditoria.quem()[1][:120]))
    auditoria.registrar('foto de ponto enviada', '%s: %s, %d x %d, %d bytes (sem metadados)' % (p['nome'], tipo, largura, altura, len(limpos)),
                        categoria='cadastro')
    flash('Foto enviada (%d x %d). Os metadados (GPS e câmera) foram tirados.' % (largura, altura), 'ok')
    return redirect(volta)


@bp_equipe.post('/<int:pid>/foto/<int:fid>/apagar')
@seguranca.so_equipe
def foto_apagar(pid, fid):
    p = _ponto_equipe(pid)
    f = next((x for x in p['fotos'] if x['id'] == fid), None)
    if f is None:
        abort(404)
    caminho = pasta_fotos() / f['arquivo']
    if caminho.is_file() and caminho.parent == pasta_fotos():
        try:
            caminho.unlink()
        except OSError:
            flash('Não deu para apagar o arquivo agora. Tente de novo em instantes.', 'erro')
            return redirect(url_for('vista.pontos_equipe.editar', pid=pid) + '#fotos')
    db.executar('DELETE FROM ponto_foto WHERE id = ?', (fid,))
    auditoria.registrar('foto de ponto apagada', '%s: foto %d' % (p['nome'], fid), categoria='cadastro')
    flash('Foto apagada.', 'ok')
    return redirect(url_for('vista.pontos_equipe.editar', pid=pid) + '#fotos')
