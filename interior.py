"""Plantas internas por prédio e andar (pacote B, Guia): versões, validação, desenho em SVG e páginas públicas.

- A equipe desenha cada andar no levantamento em campo (interior_equipe.py), sobre o contorno do prédio no OSM.
- Cada andar tem versões: rascunho, em revisão e publicada (a administração do projeto aprova). Só a publicada vai
  ao público. Nenhuma planta vem pronta: todo prédio começa com "Planta ainda não levantada".
- O público vê /interior/<prédio>: andares, salas, recursos acessíveis e "Como chegar à sala" dentro do prédio,
  a partir da entrada ou do QR code lido ("você está aqui"), com opção sem escadas.
- Espaços restritos e prédios da lista de exclusões seguem as mesmas regras do resto do mapa: o prédio oculto não
  tem página interna; a sala restrita aparece sem nome e não é destino nem passagem.
"""
import json
import math
import re
import threading
from collections import OrderedDict

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, url_for
from markupsafe import Markup, escape

import cadastro
import config
import db
import geo
import icones
import interior_grafo as ig

bp = Blueprint('interior', __name__)

# ícones Lucide (ISC, os mesmos de icones.py) que só as telas do pacote B usam
for _nome, _svg in {
    'layers': "<path d='M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z'/>"
              "<path d='M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12'/>"
              "<path d='M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17'/>",
    'undo-2': "<path d='M9 14 4 9l5-5'/><path d='M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11'/>",
    'redo-2': "<path d='m15 14 5-5-5-5'/><path d='M20 9H9.5A5.5 5.5 0 0 0 4 14.5A5.5 5.5 0 0 0 9.5 20H13'/>",
    'save': "<path d='M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z'/>"
            "<path d='M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7'/><path d='M7 3v4a1 1 0 0 0 1 1h7'/>",
    'trash-2': "<path d='M10 11v6'/><path d='M14 11v6'/><path d='M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6'/><path d='M3 6h18'/>"
               "<path d='M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2'/>",
    'image': "<rect width='18' height='18' x='3' y='3' rx='2' ry='2'/><circle cx='9' cy='9' r='2'/><path d='m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21'/>",
    'rotate-ccw': "<path d='M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8'/><path d='M3 3v5h5'/>",
    # rodada 6 (Editor): dividir e juntar salas no editor
    'split': "<path d='M16 3h5v5'/><path d='M8 3H3v5'/><path d='M12 22v-8.3a4 4 0 0 0-1.172-2.872L3 3'/><path d='m15 9 6-6'/>",
    'merge': "<path d='m8 6 4-4 4 4'/><path d='M12 2v10.3a4 4 0 0 1-1.172 2.872L4 22'/><path d='m20 22-5-5'/>",
    'compass': "<circle cx='12' cy='12' r='10'/><path d='m16.24 7.76-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z'/>",
    'camera': "<path d='M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997"
              "a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z'/><circle cx='12' cy='13' r='3'/>",
}.items():
    icones.SVG.setdefault(_nome, _svg)

SITUACOES = {'rascunho': 'Rascunho', 'em_revisao': 'Em revisão', 'publicada': 'Publicada', 'substituida': 'Substituída',
             'descartada': 'Descartada'}
TIPOS = {
    'sala': 'Sala ou espaço', 'corredor': 'Corredor', 'porta': 'Porta', 'entrada': 'Entrada do prédio', 'escada': 'Escada',
    'rampa': 'Rampa', 'elevador': 'Elevador', 'banheiro': 'Banheiro', 'qr': 'QR code (âncora)',
}
# Uso de cada sala desenhada: a tabela única da rodada 6 (Editor e Maquete usam estas chaves; /api/plantas/usos.json).
# cor: tom claro de preenchimento (o nome da sala em #1c1c1f passa do AA; a parede #4b4c63 passa de 3:1, ver o teste);
# icone: nome Lucide de icones.py (cor, ícone e palavra andam juntos); destino: a sala é destino do "Ir para uma sala";
# pelo_ponto: o destino é o ponto desenhado (banheiro: o ponto do banheiro). As 6 chaves da rodada 5 continuam iguais.
USOS = {
    'aula': {'rotulo': 'Sala de aula', 'cor': '#e4e5fb', 'icone': 'presentation', 'destino': True},
    'informatica': {'rotulo': 'Laboratório de informática', 'cor': '#dcebfc', 'icone': 'monitor', 'destino': True},
    'laboratorio': {'rotulo': 'Laboratório', 'cor': '#d7f0e3', 'icone': 'flask-conical', 'destino': True},
    'auditorio': {'rotulo': 'Auditório', 'cor': '#eee0fa', 'icone': 'theater', 'destino': True},
    'biblioteca': {'rotulo': 'Biblioteca e estudo', 'cor': '#fbe2ee', 'icone': 'library', 'destino': True},
    'administrativo': {'rotulo': 'Administração e secretaria', 'cor': '#fbeccb', 'icone': 'briefcase', 'destino': True},
    'coordenacao': {'rotulo': 'Coordenação', 'cor': '#fde1cc', 'icone': 'id-card', 'destino': True},
    'professores': {'rotulo': 'Sala de professores', 'cor': '#d6f1ec', 'icone': 'users', 'destino': True},
    'apoio': {'rotulo': 'Apoio e serviços', 'cor': '#eceef2', 'icone': 'wrench', 'destino': True},
    'copa': {'rotulo': 'Copa e convivência', 'cor': '#e9f2d3', 'icone': 'coffee', 'destino': True},
    'deposito': {'rotulo': 'Depósito', 'cor': '#ece4da', 'icone': 'package', 'destino': False},
    'banheiro': {'rotulo': 'Banheiro', 'cor': '#d3ecf7', 'icone': 'bath', 'destino': False, 'pelo_ponto': 'banheiro'},
    'circulacao': {'rotulo': 'Escada e elevador', 'cor': '#dcdce4', 'icone': 'footprints', 'destino': False},
}
USO_PADRAO = 'aula'
USO_DO_TIPO = {'sala_aula': 'aula', 'auditorio': 'auditorio', 'laboratorio': 'laboratorio', 'pesquisa': 'laboratorio',
               'setor': 'administrativo', 'servico': 'apoio'}
# o banheiro é destino pelo ponto do banheiro; escada, elevador e depósito não são destino
SEM_DESTINO = tuple(k for k, u in USOS.items() if not u['destino'])
# palavras do nome que dizem o uso (sala sugerida, sala do cadastro): a primeira que aparece no nome vale
USO_PELO_NOME = (
    ('coordenacao', ('coordenacao', 'coordenadoria')),
    ('professores', ('sala dos professores', 'sala de professores', 'sala do professor', 'professores')),
    ('informatica', ('informatica', 'computacao', 'computadores')),
    ('laboratorio', ('laboratorio', 'lab')),
    ('auditorio', ('auditorio', 'anfiteatro', 'miniauditorio')),
    ('biblioteca', ('biblioteca', 'acervo', 'sala de estudo', 'salao de estudo', 'sala de leitura')),
    ('copa', ('copa', 'convivencia', 'cantina', 'refeitorio', 'lanchonete')),
    ('deposito', ('deposito', 'almoxarifado', 'arquivo morto')),
    ('banheiro', ('banheiro', 'sanitario', 'vestiario')),
    ('administrativo', ('secretaria', 'direcao', 'gabinete', 'protocolo', 'atendimento', 'recepcao')),
)


def _sem_acento(t):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', (t or '').lower()) if unicodedata.category(c) != 'Mn')


def uso_pelo_nome(nome, padrao=None):
    """Uso que o nome da sala diz ("Coordenação de Matemática" -> coordenacao), ou padrao. Laboratório de informática
    vence o laboratório comum; "Sala 5" e nomes sem palavra conhecida ficam com padrao."""
    t = ' %s ' % ' '.join(re.sub(r'[^a-z0-9]+', ' ', _sem_acento(nome)).split())
    for uso, palavras in USO_PELO_NOME:
        if any(' %s ' % p in t for p in palavras):
            return uso
    return padrao


def usos_lista(chaves=None):
    """Usos na ordem da tabela (legenda, editor, /api/plantas/usos.json), com o desenho do ícone para o JavaScript."""
    saida = []
    for k, u in USOS.items():
        if chaves is not None and k not in chaves:
            continue
        saida.append({'chave': k, 'rotulo': u['rotulo'], 'cor': u['cor'], 'icone': u['icone'], 'destino': u['destino'],
                      'pelo_ponto': u.get('pelo_ponto', ''), 'icone_svg': icones.SVG.get(u['icone'], '')})
    return saida
PRIORIDADE_ICONE = {'entrada_principal': 0, 'elevador': 1, 'escada': 2, 'rampa': 3, 'banheiro_acessivel': 4, 'entrada': 5,
                    'banheiro': 6, 'qr': 7}
ANDAR_MIN, ANDAR_MAX = -3, 30
MAX_ELEMENTOS = 800
MAX_PONTOS_SALA = 100
MAX_PONTOS_CORREDOR = 200
MAX_JSON_BYTES = 600_000
FOLGA_M = 20.0                     # elementos podem ficar até 20 m fora da caixa do contorno (calçada, rampa externa)
RE_ID = re.compile(r'^[a-z][a-z0-9-]{0,23}$')
RE_QR = re.compile(r'^Q\d{4,6}$')
RE_CONTROLE = re.compile(r'[\x00-\x1f\x7f]')


class ErroPlanta(ValueError):
    """Erro de validação ou de fluxo, com mensagem em português para a tela."""


def base():
    return current_app.extensions['repositorio'].atual()


def nome_andar(andar):
    n = ig.nome_andar(andar)
    return n[:1].upper() + n[1:] if n else ''


# =============================================================================================== prédios
def predio(b, chave):
    """Local do mapa que pode ter planta: prédio com contorno no OSM."""
    loc = b.local(chave)
    if loc is None or loc.tipo != 'predio' or not loc.aneis:
        return None
    return loc


def predio_publico(b, chave):
    loc = predio(b, chave)
    if loc is None or loc.chave in cadastro.locais_ocultos():
        return None
    return loc


def predios_elegiveis(b):
    return [l for l in b.locais_ordenados() if l.tipo == 'predio' and l.aneis]


def nome_curto(loc):
    if loc is None:
        return ''
    return ('Bloco %s' % loc.codigo) if loc.codigo and loc.codigo not in loc.nome else loc.nome


def georef_novo(loc):
    return ig.Georef.do_contorno([poli[0] for poli in loc.aneis])


def contorno_plano(loc, georef):
    return ig.contorno_no_plano(loc.aneis, georef)


# =============================================================================================== leitura do banco
def _linha(r):
    if r is None:
        return None
    d = dict(r)
    try:
        d['dados'] = json.loads(d['dados'] or '{}')
    except ValueError:
        d['dados'] = {}
    d['dados'].setdefault('elementos', [])
    return d


def planta_por_id(pid):
    return _linha(db.um('SELECT * FROM planta WHERE id = ?', (pid,)))


def publicadas(chave):
    """{andar: linha} das versões publicadas do prédio."""
    return {r['andar']: _linha(r) for r in db.todos("SELECT * FROM planta WHERE local_chave = ? AND situacao = 'publicada' ORDER BY andar", (chave,))}


def aberta(chave, andar):
    return _linha(db.um("SELECT * FROM planta WHERE local_chave = ? AND andar = ? AND situacao IN ('rascunho', 'em_revisao')", (chave, andar)))


def versoes(chave, andar=None):
    if andar is None:
        linhas = db.todos('SELECT * FROM planta WHERE local_chave = ? ORDER BY andar, versao DESC', (chave,))
    else:
        linhas = db.todos('SELECT * FROM planta WHERE local_chave = ? AND andar = ? ORDER BY versao DESC', (chave, andar))
    return [_linha(r) for r in linhas]


def resumo():
    """{chave: {andar: {'publicada': versão ou None, 'aberta': situação ou None, 'atualizado_em'}}} sem ler o JSON."""
    saida = {}
    for r in db.todos("SELECT local_chave, andar, versao, situacao, atualizado_em, publicado_em FROM planta "
                      "WHERE situacao IN ('rascunho', 'em_revisao', 'publicada') ORDER BY local_chave, andar"):
        item = saida.setdefault(r['local_chave'], {}).setdefault(r['andar'], {'publicada': None, 'aberta': None, 'versao_aberta': None,
                                                                              'publicada_em': None, 'atualizado_em': ''})
        if r['situacao'] == 'publicada':
            item['publicada'], item['publicada_em'] = r['versao'], r['publicado_em']
        else:
            item['aberta'], item['versao_aberta'] = r['situacao'], r['versao']
        item['atualizado_em'] = max(item['atualizado_em'], r['atualizado_em'] or '')
    return saida


def assinatura_publicadas():
    """Muda quando qualquer planta é publicada ou substituída (chave dos caches). Leva o caminho do banco: o cache
    é do processo e não pode misturar dois bancos (testes, cópia de demonstração)."""
    r = db.um("SELECT COUNT(*) AS n, COALESCE(MAX(id), 0) AS m, COALESCE(MAX(publicado_em), '') AS p, "
              "COALESCE(GROUP_CONCAT(id), '') AS ids FROM planta WHERE situacao = 'publicada'")
    return '%s|%d-%d-%s-%s' % (current_app.config.get('DB_PATH', ''), r['n'], r['m'], r['p'], r['ids'])


def assinatura_qr():
    """Muda quando um QR code é criado ou removido (uma âncora com QR removido deixa de valer na hora)."""
    r = db.um("SELECT COUNT(*) AS n, COALESCE(GROUP_CONCAT(CASE WHEN status = 'removido' THEN codigo END), '') AS fora FROM qr_code")
    return '%d|%s' % (r['n'], r['fora'])


def andares_sugeridos(b, loc):
    """Andares para o editor: os que já têm planta, os das salas ligadas ao prédio e os do cadastro do bloco ou do OSM."""
    andares = {0}
    andares.update(r['andar'] for r in db.todos('SELECT DISTINCT andar FROM planta WHERE local_chave = ?', (loc.chave,)))
    for s in cadastro.salas_do_local(b, loc.chave, so_publicas=False):
        if s['andar'] is not None and ANDAR_MIN <= int(s['andar']) <= ANDAR_MAX:
            andares.add(int(s['andar']))
    total = cadastro.bloco(loc.chave).get('andares')
    if not total:
        try:
            total = int(float(loc.tags.get('building:levels', '') or 0))
        except ValueError:
            total = 0
    for a in range(min(int(total or 0), 10)):
        andares.add(a)
    return sorted(andares)


# =============================================================================================== contexto de validação
def salas_do_predio(b, chave):
    """{chave da sala: sala} de todas as salas ligadas ao prédio (inclusive restritas: a equipe vê todas)."""
    return {s['chave']: s for s in cadastro.salas_do_local(b, chave, so_publicas=False)}


def qrs_do_predio(b, chave):
    """{código: linha} dos QR codes (não removidos) que apontam para o prédio ou para uma sala dele."""
    salas = set(salas_do_predio(b, chave))
    saida = {}
    for r in db.todos("SELECT * FROM qr_code WHERE status != 'removido' ORDER BY codigo"):
        if (r['alvo_tipo'] == 'local' and b.local(r['alvo_chave']) is not None and b.local(r['alvo_chave']).chave == chave) or \
                (r['alvo_tipo'] == 'sala' and r['alvo_chave'] in salas):
            saida[r['codigo']] = dict(r)
    return saida


# =============================================================================================== validação
def _texto(v, n):
    if v is None:
        return ''
    if not isinstance(v, str):
        raise ErroPlanta('Texto inválido.')
    return ' '.join(RE_CONTROLE.sub(' ', v).split())[:n]


def _numero(v, lo, hi, nome='coordenada'):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ErroPlanta('Número inválido em %s.' % nome)
    if not lo <= v <= hi:
        raise ErroPlanta('%s fora da área do prédio.' % nome.capitalize())
    return round(float(v), 2)


def _ponto(v, caixa, nome):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise ErroPlanta('Ponto inválido em %s.' % nome)
    return [_numero(v[0], caixa[0], caixa[2], nome), _numero(v[1], caixa[1], caixa[3], nome)]


def _sim_nao(v):
    return v if v in (True, False) else None


def validar(dados, georef, salas_ok=None, qrs_ok=None):
    """Confere e limpa o desenho que veio do editor ou de um arquivo importado.

    Devolve (dados limpos, avisos). Erro de estrutura levanta ErroPlanta. Os avisos não impedem salvar."""
    if not isinstance(dados, dict):
        raise ErroPlanta('O desenho precisa ser um objeto JSON.')
    elementos = dados.get('elementos')
    if not isinstance(elementos, list):
        raise ErroPlanta('Falta a lista de elementos.')
    if len(elementos) > MAX_ELEMENTOS:
        raise ErroPlanta('No máximo %d elementos por andar.' % MAX_ELEMENTOS)
    caixa = (-FOLGA_M, -FOLGA_M, georef.largura + FOLGA_M, georef.altura + FOLGA_M)
    vistos = set()
    limpos = []
    for i, e in enumerate(elementos):
        if not isinstance(e, dict):
            raise ErroPlanta('Elemento %d inválido.' % (i + 1))
        tipo = e.get('tipo')
        if tipo not in TIPOS:
            raise ErroPlanta('Tipo de elemento desconhecido: %s.' % _texto(str(tipo), 20))
        eid = e.get('id')
        if not isinstance(eid, str) or not RE_ID.match(eid) or eid in vistos:
            raise ErroPlanta('Identificador inválido ou repetido no elemento %d.' % (i + 1))
        vistos.add(eid)
        nome = '%s %s' % (TIPOS[tipo].lower(), eid)
        item = {'id': eid, 'tipo': tipo}
        if e.get('sugerido') is True:
            item['sugerido'] = True                # peça da planta sugerida (rodada 5): ainda não conferida em campo
        if tipo in ('sala', 'corredor'):
            pts = e.get('pontos')
            minimo, maximo = (3, MAX_PONTOS_SALA) if tipo == 'sala' else (2, MAX_PONTOS_CORREDOR)
            if not isinstance(pts, list) or not minimo <= len(pts) <= maximo:
                raise ErroPlanta('%s precisa de %d a %d pontos.' % (nome.capitalize(), minimo, maximo))
            item['pontos'] = [_ponto(p, caixa, nome) for p in pts]
            if tipo == 'sala':
                item['rotulo'] = _texto(e.get('rotulo'), 60)
                sala = e.get('sala') or ''
                if not isinstance(sala, str) or len(sala) > 120:
                    raise ErroPlanta('Sala ligada inválida em %s.' % nome)
                if sala and salas_ok is not None and sala not in salas_ok:
                    raise ErroPlanta('A sala ligada em %s não é deste prédio.' % nome)
                item['sala'] = sala
                if e.get('uso') in USOS:
                    item['uso'] = e['uso']
                # rodada 6 (D3, classificar): número, capacidade e acessível (sim, não, não sei = sem a chave)
                numero = _texto(e.get('numero'), 12)
                if numero:
                    item['numero'] = numero
                cap = e.get('capacidade')
                if cap not in (None, ''):
                    if isinstance(cap, bool) or not isinstance(cap, (int, float)) or not 0 <= cap <= 5000 or cap != int(cap):
                        raise ErroPlanta('Capacidade inválida em %s (um número inteiro de 0 a 5000).' % nome)
                    item['capacidade'] = int(cap)
                if _sim_nao(e.get('acessivel')) is not None:
                    item['acessivel'] = bool(e['acessivel'])
            else:
                item['degrau'] = bool(e.get('degrau'))
        else:
            item['ponto'] = _ponto(e.get('ponto'), caixa, nome)
            if tipo in ('entrada', 'banheiro'):
                item['rotulo'] = _texto(e.get('rotulo'), 60)
                item['acessivel'] = _sim_nao(e.get('acessivel'))
            if tipo == 'entrada':
                item['principal'] = bool(e.get('principal'))
            if tipo in ig.VERTICAIS:
                item['grupo'] = _texto(e.get('grupo'), 30) or TIPOS[tipo]
            if tipo == 'qr':
                codigo = (e.get('codigo') or '').strip().upper() if isinstance(e.get('codigo'), str) else ''
                if codigo and not RE_QR.match(codigo):
                    raise ErroPlanta('Código de QR inválido em %s.' % nome)
                if codigo and qrs_ok is not None and codigo not in qrs_ok:
                    raise ErroPlanta('O QR code %s não aponta para este prédio nem para uma sala dele (ou foi removido).' % codigo)
                item['codigo'] = codigo
        limpos.append(item)
    codigos = [e['codigo'] for e in limpos if e['tipo'] == 'qr' and e.get('codigo')]
    if len(codigos) != len(set(codigos)):
        raise ErroPlanta('O mesmo QR code aparece em dois pontos do andar.')
    return {'formato': 1, 'georef': georef.como_dict(), 'elementos': limpos}


def avisos(dados, andar, georef, outros_andares=None, salas_info=None, contorno=None):
    """Avisos do desenho (não impedem salvar): sala sem porta, ponto solto, escada sem par, QR sem código... e, desde a
    rodada 6, as regras das medidas (conferir_medidas; a do contorno só quando o contorno vem junto)."""
    saida = []
    elementos = dados['elementos']
    plantas = {andar: (georef, elementos)}
    for a, (g, els) in (outros_andares or {}).items():
        if a != andar:
            plantas[a] = (g, els)
    gp = ig.GrafoPredio('_', plantas)
    portas = [tuple(e['ponto']) for e in elementos if e['tipo'] in ('porta', 'entrada')]
    if andar == min(plantas) and not any(e['tipo'] == 'entrada' for e in elementos):
        saida.append({'elem': None, 'texto': 'Nenhuma entrada do prédio neste andar.'})
    if not any(e['tipo'] == 'corredor' for e in elementos) and elementos:
        saida.append({'elem': None, 'texto': 'Nenhum corredor: sem corredor não há caminho entre as portas.'})
    ligadas = {}
    for e in elementos:
        if e['tipo'] == 'sala':
            poli = [tuple(p) for p in e['pontos']]
            if ig.area(poli) < 0.5:
                saida.append({'elem': e['id'], 'texto': 'Sala muito pequena (menos de 0,5 m²).'})
            if e.get('uso') != 'circulacao' and not any(ig.distancia_ao_contorno(p, poli) <= ig.PORTA_PAREDE_M for p in portas):
                saida.append({'elem': e['id'], 'texto': '%s sem porta.' % (e.get('rotulo') or 'Sala')})
            if e.get('sala'):
                ligadas.setdefault(e['sala'], []).append(e['id'])
                s = (salas_info or {}).get(e['sala'])
                if s is not None and not s.get('publica'):
                    saida.append({'elem': e['id'], 'texto': 'Ligada a um espaço restrito: no público aparece sem nome.'})
            elif not e.get('rotulo'):
                saida.append({'elem': e['id'], 'texto': 'Sala sem nome e sem ligação com o cadastro.'})
        elif e['tipo'] == 'qr' and not e.get('codigo'):
            saida.append({'elem': e['id'], 'texto': 'Âncora sem QR code escolhido.'})
    for chave_sala, ids in ligadas.items():
        if len(ids) > 1:
            saida.append({'elem': ids[1], 'texto': 'Duas salas do desenho ligadas ao mesmo espaço do cadastro.'})
    for a, eid, motivo in gp.avisos:
        if a != andar:
            continue
        if motivo == 'solto':
            saida.append({'elem': eid, 'texto': 'Ponto sem ligação com corredor, sala ou porta.'})
        elif motivo == 'vertical_sem_par':
            saida.append({'elem': eid, 'texto': 'Escada, rampa ou elevador sem o mesmo nome em outro andar.'})
    # salas que não chegam a nenhuma entrada (nem por escada ou elevador)
    entradas = [n for n in gp.entradas()]
    if entradas:
        alcance = gp.alcancaveis(entradas)
        for e in elementos:
            if e['tipo'] == 'sala' and e.get('uso') != 'circulacao':
                nid = gp.no_do_elemento.get((andar, e['id']))
                if nid and nid not in alcance and gp.adj.get(nid):
                    saida.append({'elem': e['id'], 'texto': 'Sem caminho até uma entrada do prédio.'})
    saida.extend(conferir_medidas(elementos, contorno, salas_info))
    return saida


# ----------------------------------------------------------------------------------------------- medidas (rodada 6, D2)
# As mesmas três regras rodam ao vivo no editor (planta-editor.js, conferirMedidas) e aqui, a cada salvamento.
TOLERANCIA_CONTORNO_M = 0.3        # canto até 30 cm fora do contorno (o traço da parede no OSM) ainda conta como dentro
SOBREPOSICAO_MIN_M2 = 0.05         # menos que isso é parede encostada, não sobreposição


def _m(v):
    return ('%.1f' % v).replace('.', ',')


def _nome_sala(e, salas_info=None):
    s = (salas_info or {}).get(e.get('sala') or '')
    return e.get('rotulo') or (nome_simples(s) if s else '') or 'Sala %s' % e['id']


def _dentro_contorno(p, contorno):
    """Dentro do prédio: dentro de um número ímpar de anéis (pátio interno é furo) ou a até 30 cm de uma parede."""
    if sum(1 for anel in contorno if len(anel) >= 3 and ig.dentro(p, anel)) % 2 == 1:
        return True
    return any(len(anel) >= 2 and ig.distancia_ao_contorno(p, anel) <= TOLERANCIA_CONTORNO_M for anel in contorno)


def _convexo(poli):
    sinal, n = 0, len(poli)
    for i in range(n):
        a, b, c = poli[i], poli[(i + 1) % n], poli[(i + 2) % n]
        z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(z) > 1e-9:
            s = 1 if z > 0 else -1
            if sinal and s != sinal:
                return False
            sinal = s
    return True


def _recortar(sujeito, recorte):
    """Sutherland-Hodgman: a parte do polígono sujeito que fica dentro do polígono convexo recorte."""
    n = len(recorte)
    sentido = 1 if sum(recorte[i][0] * recorte[(i + 1) % n][1] - recorte[(i + 1) % n][0] * recorte[i][1] for i in range(n)) > 0 else -1
    saida = [tuple(p) for p in sujeito]
    for i in range(n):
        a, b = recorte[i], recorte[(i + 1) % n]

        def lado(p):
            return sentido * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) >= -1e-9

        def corte(p, q):
            den = (p[0] - q[0]) * (a[1] - b[1]) - (p[1] - q[1]) * (a[0] - b[0])
            if abs(den) < 1e-12:
                return q
            t = ((p[0] - a[0]) * (a[1] - b[1]) - (p[1] - a[1]) * (a[0] - b[0])) / den
            return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
        entrada, saida = saida, []
        for j in range(len(entrada)):
            p, q = entrada[j - 1], entrada[j]
            if lado(q):
                if not lado(p):
                    saida.append(corte(p, q))
                saida.append(q)
            elif lado(p):
                saida.append(corte(p, q))
        if not saida:
            break
    return saida


def area_sobreposta(a, b):
    """Área (m²) comum a duas salas: exata quando uma delas é convexa (retângulo); senão, contada numa grade fina."""
    xa, ya, xb, yb = [p[0] for p in a], [p[1] for p in a], [p[0] for p in b], [p[1] for p in b]
    x0, x1, y0, y1 = max(min(xa), min(xb)), min(max(xa), max(xb)), max(min(ya), min(yb)), min(max(ya), max(yb))
    if x1 - x0 <= 1e-6 or y1 - y0 <= 1e-6:
        return 0.0
    for sujeito, recorte in ((a, b), (b, a)):
        if _convexo(recorte):
            parte = _recortar(sujeito, recorte)
            return ig.area(parte) if len(parte) >= 3 else 0.0
    passo = max(0.1, math.sqrt((x1 - x0) * (y1 - y0) / 20000.0))
    n, y = 0, y0 + passo / 2
    while y < y1:
        x = x0 + passo / 2
        while x < x1:
            if ig.dentro((x, y), a) and ig.dentro((x, y), b):
                n += 1
            x += passo
        y += passo
    return n * passo * passo


def _distancia_a_linha(p, pontos):
    return min(ig.projetar(p, pontos[i], pontos[i + 1])[0] for i in range(len(pontos) - 1)) if len(pontos) >= 2 else math.inf


def conferir_medidas(elementos, contorno=None, salas_info=None):
    """Regras das medidas (rodada 6): sala dentro do contorno do prédio, salas sem sobreposição e toda sala que é destino
    com porta numa parede que dá para um corredor. Cada aviso diz a sala e o porquê; 'regra' separa os três tipos."""
    saida = []
    salas = [e for e in elementos if e['tipo'] == 'sala' and len(e.get('pontos') or []) >= 3]
    polis = {e['id']: [tuple(p) for p in e['pontos']] for e in salas}
    if contorno:
        for e in salas:
            fora = [p for p in polis[e['id']] if not _dentro_contorno(p, contorno)]
            if fora:
                saida.append({'elem': e['id'], 'regra': 'contorno', 'texto': '%s sai do contorno do prédio (canto em x %s m, y %s m).'
                              % (_nome_sala(e, salas_info), _m(fora[0][0]), _m(fora[0][1]))})
    for i, a in enumerate(salas):
        for b in salas[i + 1:]:
            comum = area_sobreposta(polis[a['id']], polis[b['id']])
            if comum >= SOBREPOSICAO_MIN_M2:
                saida.append({'elem': a['id'], 'regra': 'sobreposicao', 'outro': b['id'], 'texto': '%s e %s se sobrepõem (%s m²).'
                              % (_nome_sala(a, salas_info), _nome_sala(b, salas_info), _m(comum))})
    corredores = [[tuple(p) for p in e['pontos']] for e in elementos if e['tipo'] == 'corredor' and len(e.get('pontos') or []) >= 2]
    portas = [tuple(e['ponto']) for e in elementos if e['tipo'] in ('porta', 'entrada') and e.get('ponto')]
    if corredores:
        for e in salas:
            if not USOS[uso_da_sala(e, (salas_info or {}).get(e.get('sala') or ''))]['destino']:
                continue
            poli = polis[e['id']]
            na_parede = [p for p in portas if ig.distancia_ao_contorno(p, poli) <= ig.PORTA_PAREDE_M]
            if not na_parede:
                continue                           # "sem porta" já tem aviso próprio
            perto = min(_distancia_a_linha(p, c) for p in na_parede for c in corredores)
            if perto <= ig.LIGACAO_PORTA_M:
                continue
            encosta = min(_distancia_a_linha(p, c) for p in poli for c in corredores) <= ig.LIGACAO_PORTA_M or any(
                ig.distancia_ao_contorno(q, poli) <= ig.LIGACAO_PORTA_M for c in corredores for q in c)
            if encosta:
                texto = '%s: a porta não fica na parede do corredor (está a %s m dele).' % (_nome_sala(e, salas_info), _m(perto))
            else:
                texto = '%s não encosta em nenhum corredor: a porta precisa dar para um corredor.' % _nome_sala(e, salas_info)
            saida.append({'elem': e['id'], 'regra': 'porta_corredor', 'texto': texto})
    return saida


# Decisão da coordenação (rodada 6, 08/12/2026): sala fora do contorno e salas sobrepostas impedem "Aprovar e publicar";
# sala de destino sem porta para um corredor é aviso (no editor e na revisão). Salvar e enviar para revisão seguem livres.
REGRAS_QUE_IMPEDEM = ('contorno', 'sobreposicao')


def conferencia_da_revisao(dados, contorno=None, salas_info=None):
    """As regras das medidas separadas para a revisão: {'impedem': [...], 'avisos': [...]}, itens como em conferir_medidas."""
    medidas = conferir_medidas(dados.get('elementos') or [], contorno, salas_info)
    return {'impedem': [a for a in medidas if a['regra'] in REGRAS_QUE_IMPEDEM],
            'avisos': [a for a in medidas if a['regra'] not in REGRAS_QUE_IMPEDEM]}


# =============================================================================================== escrita e fluxo
def _agora():
    return config.agora().isoformat(timespec='seconds')


def salvar(loc, andar, dados_limpos, nota='', fonte='', quem='', esperado=None):
    """Grava o rascunho do andar (cria versão nova se não houver rascunho aberto). esperado: atualizado_em que o
    editor carregou ('' quando abriu sem rascunho); se o rascunho mudou depois disso (outra pessoa salvou), recusa
    para não sobrescrever. None: sem conferência (importação de arquivo, restauração)."""
    if not ANDAR_MIN <= andar <= ANDAR_MAX:
        raise ErroPlanta('Andar fora do intervalo.')
    texto_json = json.dumps(dados_limpos, ensure_ascii=False, separators=(',', ':'))
    if len(texto_json.encode('utf-8')) > MAX_JSON_BYTES:
        raise ErroPlanta('Desenho grande demais.')
    agora = _agora()
    atual = aberta(loc.chave, andar)
    if atual:
        if esperado is not None and esperado != atual['atualizado_em']:
            raise ErroPlanta('Outra pessoa salvou este rascunho em %s. Recarregue a página para ver a versão nova antes de salvar.'
                             % atual['atualizado_em'].replace('T', ' ')[:16])
        db.executar("UPDATE planta SET dados = ?, nota = ?, fonte = ?, situacao = 'rascunho', atualizado_em = ?, atualizado_por = ? WHERE id = ?",
                    (texto_json, nota[:300], fonte[:300], agora, quem, atual['id']))
        return planta_por_id(atual['id'])
    n = db.um('SELECT COALESCE(MAX(versao), 0) AS v FROM planta WHERE local_chave = ? AND andar = ?', (loc.chave, andar))['v'] + 1
    cur = db.executar('INSERT INTO planta (local_chave, andar, versao, situacao, dados, fonte, nota, criado_em, criado_por, atualizado_em, atualizado_por) '
                      "VALUES (?, ?, ?, 'rascunho', ?, ?, ?, ?, ?, ?, ?)",
                      (loc.chave, andar, n, texto_json, fonte[:300], nota[:300], agora, quem, agora, quem))
    return planta_por_id(cur.lastrowid)


def enviar(linha, quem):
    if linha['situacao'] != 'rascunho':
        raise ErroPlanta('Só um rascunho pode ir para revisão.')
    if not linha['dados']['elementos']:
        raise ErroPlanta('O andar está vazio.')
    db.executar("UPDATE planta SET situacao = 'em_revisao', enviado_em = ?, enviado_por = ?, nota_revisao = '' WHERE id = ?",
                (_agora(), quem, linha['id']))


def publicar(linha, quem):
    if linha['situacao'] != 'em_revisao':
        raise ErroPlanta('Só uma versão em revisão pode ser publicada.')
    con = db.obter()
    agora = _agora()
    con.execute('BEGIN IMMEDIATE')
    try:
        con.execute("UPDATE planta SET situacao = 'substituida' WHERE local_chave = ? AND andar = ? AND situacao = 'publicada'",
                    (linha['local_chave'], linha['andar']))
        con.execute("UPDATE planta SET situacao = 'publicada', publicado_em = ?, publicado_por = ? WHERE id = ?", (agora, quem, linha['id']))
        con.execute('COMMIT')
    except Exception:
        con.execute('ROLLBACK')
        raise
    _caches_limpar()


def devolver(linha, quem, nota):
    if linha['situacao'] != 'em_revisao':
        raise ErroPlanta('Só uma versão em revisão pode ser devolvida.')
    nota = _texto(nota, 300)
    if len(nota) < 5:
        raise ErroPlanta('Escreva o que precisa mudar (pelo menos 5 caracteres).')
    db.executar("UPDATE planta SET situacao = 'rascunho', nota_revisao = ?, atualizado_em = ?, atualizado_por = ? WHERE id = ?",
                (nota, _agora(), quem, linha['id']))


def descartar(linha, quem):
    if linha['situacao'] not in ('rascunho', 'em_revisao'):
        raise ErroPlanta('Só um rascunho aberto pode ser descartado.')
    db.executar("UPDATE planta SET situacao = 'descartada', atualizado_em = ?, atualizado_por = ? WHERE id = ?", (_agora(), quem, linha['id']))


def despublicar(linha, quem):
    """Tira a versão publicada do ar (por exemplo, a pedido da segurança). Fica no histórico como substituída."""
    if linha['situacao'] != 'publicada':
        raise ErroPlanta('Esta versão não está publicada.')
    db.executar("UPDATE planta SET situacao = 'substituida', atualizado_em = ?, atualizado_por = ? WHERE id = ?", (_agora(), quem, linha['id']))
    _caches_limpar()


def restaurar(linha, loc, quem):
    """Rascunho novo com o desenho de uma versão antiga."""
    if aberta(linha['local_chave'], linha['andar']):
        raise ErroPlanta('Já existe um rascunho aberto neste andar. Descarte ou publique antes de restaurar outra versão.')
    return salvar(loc, linha['andar'], linha['dados'], nota='restaurada da versão %d' % linha['versao'], fonte=linha['fonte'], quem=quem)


# =============================================================================================== leitura pública
_CACHE = OrderedDict()
_TRAVA = threading.Lock()


def _caches_limpar():
    with _TRAVA:
        _CACHE.clear()


def _cache(chave, fazer, maximo=320):         # rodada 5: com as plantas sugeridas, uns 70 prédios por banco de demonstração
    with _TRAVA:
        if chave in _CACHE:
            _CACHE.move_to_end(chave)
            return _CACHE[chave]
    valor = fazer()
    with _TRAVA:
        _CACHE[chave] = valor
        while len(_CACHE) > maximo:
            _CACHE.popitem(last=False)
    return valor


def nome_simples(s):
    """Nome da sala para a planta e a rota: 'Sala 5', nunca o código ('A07-05' fica na página da sala)."""
    nome = s.get('nome') or ''
    if nome.startswith('Coordenação do curso de '):
        nome = 'Coordenação de ' + nome[len('Coordenação do curso de '):]
    return nome or s.get('codigo') or 'Sala'


def uso_da_sala(e, s=None):
    """Uso da sala desenhada (rodada 6): o que a equipe escolheu no desenho; sem escolha, o do cadastro (tipo, afinado
    pelo nome: "Coordenação de ..." é coordenação) quando ligada; senão o que o nome desenhado diz; senão sala de aula."""
    if e.get('uso') in USOS:
        return e['uso']
    if s is not None and s.get('tipo') in USO_DO_TIPO:
        return uso_pelo_nome(s.get('nome') or '', USO_DO_TIPO[s['tipo']])
    return uso_pelo_nome(e.get('rotulo') or '', USO_PADRAO)


def contagem_usos(b):
    """{chave do prédio: {uso: número de salas}} do desenho atual de cada andar (o rascunho aberto, senão o publicado),
    para a lista de plantas da equipe (rodada 6, D3). Salas restritas contam: a lista é da equipe."""
    atual = {}
    for r in db.todos("SELECT local_chave, andar, situacao, dados FROM planta WHERE situacao IN ('rascunho', 'em_revisao', 'publicada')"):
        k = (r['local_chave'], r['andar'])
        if k not in atual or r['situacao'] != 'publicada':
            atual[k] = r['dados']
    salas = salas_por_predio(b) if atual else {}
    saida = {}
    for (chave, _), texto in atual.items():
        try:
            elementos = json.loads(texto or '{}').get('elementos') or []
        except ValueError:
            continue
        cont = saida.setdefault(chave, {})
        info = salas.get(chave, {})
        for e in elementos:
            if isinstance(e, dict) and e.get('tipo') == 'sala':
                u = uso_da_sala(e, info.get(e.get('sala') or ''))
                cont[u] = cont.get(u, 0) + 1
    return saida


def rotulos_salas(dados, salas, publico=True):
    """{id do elemento: {'rotulo', 'url', 'restrita', 'chave', 'uso'}} das salas do desenho."""
    saida = {}
    for e in dados['elementos']:
        if e['tipo'] != 'sala':
            continue
        s = salas.get(e.get('sala') or '')
        restrita = s is not None and not s['publica']
        rotulo = e.get('rotulo') or ''
        if s is not None and not rotulo:
            rotulo = nome_simples(s)
        if publico and restrita:
            rotulo = ''
        url = url_for('publico.sala', chave=s['chave']) if s is not None and s['publica'] else ''
        saida[e['id']] = {'rotulo': rotulo, 'url': url, 'restrita': restrita, 'chave': s['chave'] if s is not None else '',
                          'uso': uso_da_sala(e, s)}
    return saida


class PredioPublico:
    """Prédio com as plantas publicadas montado para as páginas públicas e o AR (guardado em cache)."""

    def __init__(self, b, loc, publicadas_, salas):
        self.loc = loc
        self.andares = sorted(publicadas_)
        self.plantas = publicadas_
        self.georefs = {a: ig.Georef.de_dict(p['dados']['georef']) for a, p in publicadas_.items()}
        self.contornos = {a: contorno_plano(loc, g) for a, g in self.georefs.items()}
        self.rotulos = {a: rotulos_salas(p['dados'], salas) for a, p in publicadas_.items()}
        bloqueados = {e for a in self.rotulos for e, r in self.rotulos[a].items() if r['restrita']}
        self.grafo = ig.GrafoPredio(loc.chave, {a: (self.georefs[a], p['dados']['elementos']) for a, p in publicadas_.items()},
                                    bloqueados=bloqueados)
        # rodada 5: planta sugerida pelo app (demonstração ou rascunho "Começar pela sugestão"), ainda sem levantamento
        self.sugerida = any(e.get('sugerido') for p in publicadas_.values() for e in p['dados']['elementos'])
        # rodada 5: a sala desenhada sem ligação com o cadastro ("Sala 12", "Laboratório 2") abre o passo a passo do /ir
        if 'ir.rota' in current_app.view_functions:
            try:
                for a, rots in self.rotulos.items():
                    for eid, r in rots.items():
                        if not r['url'] and not r['restrita'] and r['rotulo'] and r.get('uso') not in SEM_DESTINO:
                            r['url'] = url_for('ir.rota', destino='planta:%s:%d:%s' % (loc.chave, a, eid))
            except RuntimeError:                   # fora de um pedido (tarefas de linha de comando): sem os links
                pass

    def elementos(self, andar):
        return self.plantas[andar]['dados']['elementos']

    def destinos(self):
        """Salas (que não são restritas) e banheiros, por andar, para a lista "Para onde"."""
        saida = []
        for a in self.andares:
            for e in self.elementos(a):
                if e['tipo'] == 'sala':
                    r = self.rotulos[a].get(e['id'], {})
                    if r.get('restrita') or not r.get('rotulo') or r.get('uso') in SEM_DESTINO:
                        continue
                    saida.append({'valor': '%d:%s' % (a, e['id']), 'nome': r['rotulo'], 'andar': a, 'sala': r.get('chave', ''),
                                  'tipo': 'sala'})
        saida.sort(key=lambda d: (d['andar'], texto_ordem(d['nome'])))
        return saida

    def entradas(self):
        saida = []
        for a in self.andares:
            for e in self.elementos(a):
                if e['tipo'] == 'entrada':
                    saida.append({'valor': '%d:%s' % (a, e['id']), 'nome': e.get('rotulo') or 'Entrada', 'andar': a,
                                  'acessivel': e.get('acessivel'), 'principal': e.get('principal')})
        saida.sort(key=lambda d: (not d['principal'], d['andar'], d['nome']))
        return saida

    def banheiros(self, so_acessiveis=False):
        return [self.grafo.no_do_elemento[(a, e['id'])] for a in self.andares for e in self.elementos(a)
                if e['tipo'] == 'banheiro' and (not so_acessiveis or e.get('acessivel') is True)]

    def no(self, valor):
        """'0:s3' -> id do nó no grafo (ou None)."""
        andar, _, eid = (valor or '').partition(':')
        try:
            andar = int(andar)
        except ValueError:
            return None
        return self.grafo.no_do_elemento.get((andar, eid))

    def no_da_sala(self, chave_sala):
        for a in self.andares:
            for eid, r in self.rotulos[a].items():
                if r.get('chave') == chave_sala and not r['restrita']:
                    return self.grafo.no_do_elemento.get((a, eid))
        return None

    def recursos(self):
        """Contagem por andar dos recursos de acessibilidade e serviços desenhados."""
        saida = []
        for a in self.andares:
            els = self.elementos(a)
            c = {t: 0 for t in ('entrada', 'entrada_acessivel', 'escada', 'rampa', 'elevador', 'banheiro', 'banheiro_acessivel')}
            for e in els:
                if e['tipo'] in c:
                    c[e['tipo']] += 1
                if e['tipo'] == 'entrada' and e.get('acessivel') is True:
                    c['entrada_acessivel'] += 1
                if e['tipo'] == 'banheiro' and e.get('acessivel') is True:
                    c['banheiro_acessivel'] += 1
            saida.append((a, c))
        return saida

    def usos_presentes(self, andares=None):
        """Chaves de uso das salas visíveis (não restritas) dos andares, na ordem da tabela: o que a legenda mostra."""
        vistos = {r.get('uso') for a in (andares or self.andares) for r in self.rotulos.get(a, {}).values() if not r.get('restrita')}
        return [k for k in USOS if k in vistos]


def salas_por_predio(b):
    """{chave do prédio: {chave da sala: sala}} de uma vez só (o mesmo que salas_do_predio para cada prédio)."""
    saida = {}
    for s in cadastro.salas(b):
        if s['local'] is not None:
            saida.setdefault(s['local'].chave, {})[s['chave']] = s
    return saida


def predio_com_planta(b, chave, salas=None):
    """PredioPublico do prédio (só plantas publicadas), ou None se não houver planta publicada ou o prédio for oculto.
    salas: as salas do prédio já lidas (predios_publicados lê o cadastro uma vez para todos)."""
    loc = predio_publico(b, chave)
    if loc is None:
        return None
    pubs = publicadas(loc.chave)
    if not pubs:
        return None
    salas = salas_do_predio(b, loc.chave) if salas is None else salas
    restritas = tuple(sorted(k for k, s in salas.items() if not s['publica']))
    ligadas = tuple(sorted((k, s['codigo'] or '', s['nome']) for k, s in salas.items()))     # nome ou código da sala mudou
    chave_cache = ('predio', current_app.config.get('DB_PATH', ''), loc.chave, b.versao, tuple(sorted((a, p['id']) for a, p in pubs.items())),
                   restritas, ligadas)
    return _cache(chave_cache, lambda: PredioPublico(b, loc, pubs, salas))


def predios_publicados(b):
    """{chave: PredioPublico} de todos os prédios com planta publicada (fora da lista de exclusões)."""
    chaves = [r['local_chave'] for r in db.todos("SELECT DISTINCT local_chave FROM planta WHERE situacao = 'publicada'")]
    todas = salas_por_predio(b) if len(chaves) > 1 else None
    saida = {}
    for c in chaves:
        loc = b.local(c)
        p = predio_com_planta(b, c, salas=todas.get(loc.chave, {}) if todas is not None and loc is not None else None)
        if p is not None:
            saida[p.loc.chave] = p
    return saida


def ancoras(b):
    """{código do QR: dados da âncora} de todas as plantas publicadas. QR removido não vale como âncora."""
    def montar():
        ativos = {r['codigo'] for r in db.todos("SELECT codigo FROM qr_code WHERE status != 'removido'")}
        saida = {}
        for chave, pp in predios_publicados(b).items():
            for a in pp.andares:
                for e in pp.elementos(a):
                    if e['tipo'] == 'qr' and e.get('codigo') in ativos:
                        saida[e['codigo']] = {'codigo': e['codigo'], 'local': chave, 'andar': a, 'elem': e['id'], 'xy': e['ponto'],
                                              'predio_nome': pp.loc.nome, 'predio_curto': nome_curto(pp.loc), 'andar_nome': nome_andar(a),
                                              'lonlat': pp.georefs[a].lonlat(*e['ponto'])}
        return saida
    ocultos = tuple(sorted(cadastro.locais_ocultos()))
    return _cache(('ancoras', b.versao, assinatura_publicadas(), ocultos, assinatura_qr()), montar)


def texto_ordem(t):
    return re.sub(r'\d+', lambda m: m.group(0).zfill(4), t or '').lower()


# =============================================================================================== desenho em SVG
def _pts(lista):
    return ' '.join('%.2f,%.2f' % (p[0], p[1]) for p in lista)


SIMBOLOS = {
    'entrada': "<path d='M5 12h11'/><path d='m12 7 5 5-5 5'/><path d='M19 4v16'/>",
    'escada': "<path d='M4 19h4v-4h4v-4h4V7h4'/>",
    'rampa': "<path d='M3 19 21 7'/><path d='M3 19h18'/>",
    'elevador': "<rect x='5' y='3' width='14' height='18' rx='1.5'/><path d='m9 9 3-3 3 3'/><path d='m9 15 3 3 3-3'/>",
    'banheiro': "<circle cx='8' cy='5' r='1.6'/><path d='M6 9h4l-.5 5H9v6H7v-6h-.5z'/><circle cx='16' cy='5' r='1.6'/><path d='M16 9l-3 6h6z'/><path d='M15 15v5'/><path d='M17 15v5'/>",
    'acessivel': "<circle cx='12' cy='4.5' r='1.6'/><path d='M12 7v6h5l2 5'/><path d='M8 10.5a6 6 0 1 0 7.5 8'/>",
    'qr': "<rect x='4' y='4' width='6' height='6'/><rect x='14' y='4' width='6' height='6'/><rect x='4' y='14' width='6' height='6'/><path d='M14 14h2v2h-2z'/><path d='M18 18h2v2h-2z'/><path d='M14 18h2'/><path d='M18 14h2'/>",
}


def simbolos_svg():
    """Bloco <svg> escondido com os símbolos usados pelas plantas da página (uma vez por página)."""
    corpo = ''.join("<symbol id='guia-sym-%s' viewBox='0 0 24 24'><g fill='none' stroke='currentColor' stroke-width='2' "
                    "stroke-linecap='round' stroke-linejoin='round'>%s</g></symbol>" % (k, v) for k, v in SIMBOLOS.items())
    return Markup("<svg class='guia-simbolos' aria-hidden='true' focusable='false' width='0' height='0'>%s</svg>" % corpo)


def _quebrar(rotulo, limite=13):
    """Rótulo longo em até 2 linhas, quebrando no espaço mais perto do meio."""
    if len(rotulo) <= limite or ' ' not in rotulo:
        return [rotulo]
    meio = len(rotulo) / 2.0
    espacos = [i for i, c in enumerate(rotulo) if c == ' ']
    i = min(espacos, key=lambda k: abs(k - meio))
    return [rotulo[:i], rotulo[i + 1:]]


def _lado_da_porta(p, salas):
    """Direção (unitária) da parede onde a porta está: o lado da sala mais perto. None se a porta não encosta em sala."""
    melhor = None
    for poli in salas:
        n = len(poli)
        for i in range(n):
            a, b = poli[i], poli[(i + 1) % n]
            d, _, _ = ig.projetar(p, a, b)
            if d <= ig.PORTA_PAREDE_M and (melhor is None or d < melhor[0]):
                comp = ig.distancia(a, b) or 1.0
                melhor = (d, ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp))
    return melhor[1] if melhor else None


def desenhar(dados, georef, contorno, rotulos, andar, nome_predio, publico=True, rota=None, aqui=None, destaque=None, sufixo='',
             em_pe=False):
    """SVG de um andar. rota: [{'passo': k, 'pontos': [(x, y)...]}]; aqui: (x, y) do QR lido; destaque: id da sala.

    Rodada 5 (plantas "bonitas e fáceis de ler"): sala pintada pelo uso, com legenda (palavra e cor); paredes nítidas;
    portas como vão na parede; rótulo simples ("Sala 5"), em até 2 linhas, com o tamanho guardado em data-fs (o
    planta.js esconde o que ficaria com menos de 13 px e mostra no zoom); destino com cor forte e alfinete; rota grossa
    com setas e o número de cada passo; "Você está aqui"; norte e escala. em_pe: a mesma planta girada 90 graus (prédio
    comprido no celular fica em pé e ocupa a largura). Os traços têm espessura fixa na tela (vector-effect)."""
    w0, h0 = max(georef.largura, 4.0), max(georef.altura, 4.0)
    if em_pe:
        w, h = h0, w0

        def T(p):
            return (h0 - p[1], p[0])
    else:
        w, h = w0, h0

        def T(p):
            return (p[0], p[1])
    lado = max(w, h)
    fonte = max(0.7, min(1.4, lado / 38.0))
    cap_rotulo = min(2.2, max(1.0, lado / 30.0))
    idt = 'planta-%s%s%s' % (str(andar).replace('-', 'm'), sufixo, '-em-pe' if em_pe else '')
    elementos = dados['elementos']
    salas = [e for e in elementos if e['tipo'] == 'sala']
    com_links = publico and any((rotulos.get(e['id']) or {}).get('url') for e in salas)
    partes = ["<svg class='guia-planta%s' viewBox='0 0 %.2f %.2f' role='%s' aria-labelledby='%s-t %s-d' preserveAspectRatio='xMidYMid meet'"
              " data-andar='%s' data-vb-w='%.2f' data-vb-h='%.2f'>"     # data-largura não: o app.js usa para barras
              % (' guia-planta-em-pe' if em_pe else '', w, h, 'group' if com_links else 'img', idt, idt, andar, w, h),
              "<title id='%s-t'>%s</title>" % (idt, escape('Planta do %s: %s' % (ig.nome_andar(andar), nome_predio))),
              "<desc id='%s-d'>%s</desc>" % (idt, escape('%d salas desenhadas. A lista em texto está logo abaixo da planta.' % len(salas)))]
    partes.append("<rect class='guia-fundo' x='0' y='0' width='%.2f' height='%.2f'/>" % (w, h))
    for anel in contorno:
        partes.append("<polygon class='guia-contorno' points='%s'/>" % _pts([T(p) for p in anel]))
    # corredores por baixo das salas (faixa clara)
    for e in elementos:
        if e['tipo'] == 'corredor':
            partes.append("<polyline class='guia-corredor%s' points='%s'/>" % (' is-degrau' if e.get('degrau') else '',
                                                                              _pts([T(p) for p in e['pontos']])))
    textos = []
    for e in salas:
        r = rotulos.get(e['id'], {})
        uso = r.get('uso') if r.get('uso') in USOS else uso_da_sala(e)
        classes = 'guia-sala guia-uso-%s' % uso
        if r.get('restrita'):
            classes += ' is-restrita'
        if destaque and e['id'] == destaque:
            classes += ' is-destino'
        poli = [T(tuple(p)) for p in e['pontos']]
        c = ig.ponto_interior(poli)
        xs = [p[0] for p in poli]
        ys = [p[1] for p in poli]
        largura_sala, altura_sala = max(xs) - min(xs), max(ys) - min(ys)
        rotulo = r.get('rotulo') or ''
        # rodada 6: a cor vem da tabela USOS (atributo de apresentação; o CSS só muda os estados: restrita, destino, foco)
        corpo = "<polygon points='%s' fill='%s'/>" % (_pts(poli), USOS[uso]['cor'])
        if rotulo:
            # tamanho sem JavaScript: o maior que cabe na sala (até cap_rotulo metros); o planta.js troca pelo tamanho
            # na tela (13 a 16 px) e esconde o que não cabe (volta no zoom). data-*: centro, caixa da sala e letras.
            linhas = _quebrar(rotulo)
            maior = max(len(x) for x in linhas)
            destino = bool(destaque and e['id'] == destaque)
            fs = max(0.35, min(cap_rotulo, 0.92 * largura_sala / (0.56 * max(maior, 3)), 0.8 * altura_sala / (1.25 * len(linhas) + 0.2)))
            y0 = c[1] - (len(linhas) - 1) * fs * 0.62 + fs * 0.35 + (fs * 0.9 if destino else 0.0)   # destino: o nome sob o alfinete
            spans = ''.join("<tspan x='%.2f' y='%.2f'>%s</tspan>" % (c[0], y0 + k * fs * 1.24, escape(t)) for k, t in enumerate(linhas))
            textos.append("<text class='guia-rotulo%s' font-size='%.2f' data-fs='%.2f' data-elem='%s' data-cx='%.2f' data-cy='%.2f' "
                          "data-w='%.2f' data-h='%.2f' data-n='%d'>%s</text>"
                          % (' is-destino' if destino else '', fs, fs, escape(e['id']), c[0], c[1], largura_sala, altura_sala, maior, spans))
        if r.get('url') and publico:
            partes.append("<a href='%s' class='%s' data-elem='%s'><title>%s</title>%s</a>" % (escape(r['url']), classes, escape(e['id']),
                                                                                             escape(rotulo or 'Sala'), corpo))
        else:
            partes.append("<g class='%s' data-elem='%s'>%s</g>" % (classes, escape(e['id']), corpo))
    # portas: vão na parede (sem bolinha)
    polis = [[T(tuple(p)) for p in e['pontos']] for e in salas]
    for e in elementos:
        if e['tipo'] != 'porta':
            continue
        p = T(tuple(e['ponto']))
        d = _lado_da_porta(p, polis)
        if d is None:
            partes.append("<circle class='guia-porta' cx='%.2f' cy='%.2f' r='%.2f'/>" % (p[0], p[1], max(0.3, fonte * 0.32)))
            continue
        meia = 0.45
        partes.append("<line class='guia-vao' x1='%.2f' y1='%.2f' x2='%.2f' y2='%.2f'/>" % (p[0] - d[0] * meia, p[1] - d[1] * meia,
                                                                                           p[0] + d[0] * meia, p[1] + d[1] * meia))
    # rota: linha grossa, setas no sentido do caminho e o número de cada passo
    for trecho in rota or ():
        if len(trecho['pontos']) >= 2:
            partes.append("<polyline class='guia-rota-linha' data-passo='%d' points='%s'/>" % (trecho['passo'],
                                                                                              _pts([T(p) for p in trecho['pontos']])))
    for trecho in rota or ():
        pts = [T(p) for p in trecho['pontos']]
        if trecho['passo'] < 0 or len(pts) < 2:
            continue
        andado, proxima = 0.0, 2.5
        for a, b in zip(pts, pts[1:]):
            comp = ig.distancia(a, b)
            while comp > 0.01 and andado + comp >= proxima:
                t = (proxima - andado) / comp
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                giro = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
                partes.append("<path class='guia-rota-seta' data-passo='%d' data-tam='%.2f' d='M%.2f %.2fL%.2f 0L%.2f %.2f' "
                              "transform='translate(%.2f %.2f) rotate(%.1f)'/>"
                              % (trecho['passo'], fonte * 0.6, -fonte * 0.32, -fonte * 0.3, fonte * 0.22, -fonte * 0.32, fonte * 0.3, x, y, giro))
                proxima += max(5.0, fonte * 4.5)
            andado += comp
    numeros = {}
    for trecho in rota or ():
        if trecho['passo'] >= 0 and trecho['pontos'] and trecho['passo'] not in numeros:
            numeros[trecho['passo']] = T(trecho['pontos'][0])
    for k, p in sorted(numeros.items()):
        partes.append("<g class='guia-passo-num' data-passo='%d' transform='translate(%.2f %.2f)'><circle r='%.2f'/>"
                      "<text y='%.2f' font-size='%.2f'>%d</text></g>" % (k, p[0], p[1], fonte * 0.62, fonte * 0.27, fonte * 0.75, k + 1))
    partes.extend(textos)
    # pontos: entrada, escada, rampa, elevador, banheiro, QR (ícone num círculo; o planta.js mantém pelo menos 24 px)
    tam = max(1.6, fonte * 1.7)
    for e in elementos:
        t = e['tipo']
        if t not in ig.PONTUAIS or t == 'porta':
            continue
        if t == 'qr' and publico and not e.get('codigo'):
            continue
        x, y = T(tuple(e['ponto']))
        classe = 'guia-ponto guia-ponto-%s' % t
        if t in ('entrada', 'banheiro') and e.get('acessivel') is True:
            classe += ' is-acessivel'
        nome = e.get('rotulo') or e.get('grupo') or TIPOS[t]
        if t == 'qr':
            nome = 'QR code %s: leia para saber onde você está' % e.get('codigo', '')
        simbolo = 'acessivel' if t == 'banheiro' and e.get('acessivel') is True else t
        # data-p: prioridade quando os ícones se encostam na tela (o planta.js esconde o de menor prioridade até o zoom)
        prioridade = PRIORIDADE_ICONE.get('entrada_principal' if t == 'entrada' and e.get('principal') else
                                          'banheiro_acessivel' if t == 'banheiro' and e.get('acessivel') is True else t, 9)
        partes.append("<g class='%s' data-elem='%s' data-x='%.2f' data-y='%.2f' data-p='%d' transform='translate(%.2f %.2f)'><title>%s</title>"
                      "<g class='guia-icone' data-tam='%.2f'><circle r='%.2f'/><use href='#guia-sym-%s' x='%.2f' y='%.2f' width='%.2f' "
                      "height='%.2f'/></g></g>"
                      % (classe, escape(e['id']), x, y, prioridade, x, y, escape(nome), tam, tam * 0.62, simbolo, -tam / 2, -tam / 2, tam, tam))
    for marca in rota or ():
        # marcas com data-tam: o planta.js as mantém com o mesmo tamanho na tela em qualquer zoom
        if marca.get('inicio'):
            p = T(marca['pontos'][0])
            partes.append("<g class='guia-rota-inicio' data-tam='%.2f' transform='translate(%.2f %.2f)'><circle r='%.2f'/></g>"
                          % (fonte * 1.2, p[0], p[1], fonte * 0.6))
        if marca.get('fim'):
            p = T(marca['pontos'][-1])
            partes.append("<g class='guia-rota-fim' data-tam='%.2f' transform='translate(%.2f %.2f)'><circle r='%.2f'/></g>"
                          % (fonte * 1.2, p[0], p[1], fonte * 0.7))
    if destaque:
        alvo = next((e for e in salas if e['id'] == destaque), None)
        if alvo is not None:
            c = ig.ponto_interior([T(tuple(p)) for p in alvo['pontos']])
            s = fonte * 1.5
            partes.append("<g class='guia-alfinete' data-tam='%.2f' transform='translate(%.2f %.2f)'><title>Destino</title>"
                          "<path d='M0 0C-%.2f -%.2f -%.2f -%.2f 0 -%.2f C%.2f -%.2f %.2f -%.2f 0 0Z'/><circle cy='-%.2f' r='%.2f'/></g>"
                          % (s * 1.7, c[0], c[1], s * 0.55, s * 0.9, s * 0.6, s * 1.7, s * 1.7, s * 0.6, s * 1.7, s * 0.55, s * 0.9,
                             s * 1.22, s * 0.26))
    if aqui:
        p = T(tuple(aqui))
        partes.append("<g class='guia-aqui' data-tam='%.2f' transform='translate(%.2f %.2f)'><circle class='guia-aqui-onda' r='%.2f'/>"
                      "<circle class='guia-aqui-ponto' r='%.2f'/><text class='guia-aqui-texto' y='%.2f' font-size='%.2f'>Você está aqui</text></g>"
                      % (fonte * 1.2, p[0], p[1], fonte * 1.6, fonte * 0.6, -fonte * 2.0, fonte * 1.0))
    # norte e escala (o planta.js leva os dois para os cantos da parte visível)
    giro = georef.giro_norte + (90.0 if em_pe else 0.0)
    partes.append(rosa_norte(w - fonte * 3.0, fonte * 3.0, giro, fonte))
    escala = 5 if lado < 60 else 10
    partes.append("<g class='guia-escala'><path d='M%.2f %.2f h%.2f'/><text x='%.2f' y='%.2f' font-size='%.2f'>%d m</text></g>"
                  % (fonte, h - fonte, escala, fonte + escala / 2, h - fonte * 1.5, fonte * 0.8, escala))
    partes.append('</svg>')
    return Markup(''.join(partes))


def rosa_norte(x, y, giro, f):
    """Seta do norte girada num círculo, com o "N" em pé na ponta. data-tam: o planta.js leva para o canto da parte
    visível e mantém o mesmo tamanho na tela."""
    rad = math.radians(giro)
    tx, ty = math.sin(rad) * f * 2.5, -math.cos(rad) * f * 2.5 + f * 0.45
    return ("<g class='guia-norte' data-tam='%.2f' transform='translate(%.2f %.2f)'><title>Norte</title><circle class='guia-norte-fundo' r='%.2f'/>"
            "<path transform='rotate(%.1f)' d='M0 %.2f L%.2f %.2f L0 %.2f L%.2f %.2f Z'/><text x='%.2f' y='%.2f' font-size='%.2f'>N</text></g>"
            % (f * 5.6, x, y, f * 1.6, giro, -f * 1.4, f * 0.75, f * 0.95, f * 0.4, -f * 0.75, f * 0.95, tx, ty, f * 1.3))


def caixa_do_trecho(pontos, georef, em_pe=False, margem=4.0):
    """Retângulo [x, y, largura, altura] (no quadro do SVG, em pé ou não) em volta dos pontos, com margem."""
    if not pontos:
        return None
    if em_pe:
        h0 = max(georef.altura, 4.0)
        pts = [(h0 - p[1], p[0]) for p in pontos]
    else:
        pts = [tuple(p) for p in pontos]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs) - margem, max(xs) + margem, min(ys) - margem, max(ys) + margem
    minimo = 18.0                                  # passo curto (escada, chegada): mostra também as salas em volta
    if x1 - x0 < minimo:
        x0, x1 = (x0 + x1 - minimo) / 2, (x0 + x1 + minimo) / 2
    if y1 - y0 < minimo:
        y0, y1 = (y0 + y1 - minimo) / 2, (y0 + y1 + minimo) / 2
    return [round(x0, 2), round(y0, 2), round(x1 - x0, 2), round(y1 - y0, 2)]


def vale_em_pe(georef):
    """Prédio comprido (1,6 vez mais largo que fundo) ganha a versão em pé para o celular."""
    return georef.largura >= 1.6 * georef.altura


# =============================================================================================== rotas internas
def _rota_desenho(pp, caminho, passos):
    """Trechos da rota por andar, um polyline por passo, para o SVG e para o realce passo a passo do JavaScript."""
    por_andar = {}
    for k, p in enumerate(passos):
        ini = 0 if k == 0 else p['inicio']
        fim = len(caminho) - 1 if p['seta'] == 'chegada' else p['fim']
        if p['seta'] == 'chegada' and k > 0:
            ini = passos[k - 1]['fim']
        nos = caminho[ini:fim + 1]
        grupos = []
        for n in nos:
            if not grupos or grupos[-1][0] != n['andar']:
                grupos.append((n['andar'], []))
            grupos[-1][1].append(n['xy'])
        for andar, pts in grupos:
            por_andar.setdefault(andar, []).append({'passo': k, 'pontos': pts})
    if caminho:
        por_andar.setdefault(caminho[0]['andar'], []).append({'passo': -1, 'pontos': [caminho[0]['xy']], 'inicio': True})
        por_andar.setdefault(caminho[-1]['andar'], []).append({'passo': -1, 'pontos': [caminho[-1]['xy']], 'fim': True})
    return por_andar


def rota_interna(pp, origem, destino, sem_escadas=False):
    """origem: '0:e1' ou 'qr:Q0001'; destino: '0:s3', 'sala:<chave>', 'banheiro' ou 'banheiro_acessivel'.
    Devolve dict com passos, caminho e desenho, ou {'erro': ...}."""
    if origem.startswith('qr:'):
        a = ancoras(base()).get(origem[3:])
        no_origem = pp.grafo.no_do_elemento.get((a['andar'], a['elem'])) if a and a['local'] == pp.loc.chave else None
        tipo_inicio = 'qr'
    else:
        no_origem = pp.no(origem)
        tipo_inicio = ''
    if destino in ('banheiro', 'banheiro_acessivel'):
        alvos = pp.banheiros(destino == 'banheiro_acessivel')
        nome = 'banheiro acessível' if destino == 'banheiro_acessivel' else 'banheiro'
    elif destino.startswith('sala:'):
        n = pp.no_da_sala(destino[5:])
        alvos = [n] if n else []
        nome = ''
        if n:
            no_sala = pp.grafo.nos[n]
            nome = pp.rotulos.get(no_sala['andar'], {}).get(no_sala['elem'], {}).get('rotulo') or no_sala['rotulo']
    else:
        n = pp.no(destino)
        alvos = [n] if n and pp.grafo.nos[n]['tipo'] == 'sala' else []
        nome = ''
        if alvos:
            andar = pp.grafo.nos[n]['andar']
            nome = pp.rotulos[andar].get(pp.grafo.nos[n]['elem'], {}).get('rotulo', '')
            if pp.rotulos[andar].get(pp.grafo.nos[n]['elem'], {}).get('restrita'):
                alvos = []
    if not no_origem:
        return {'erro': 'Escolha de onde você sai.'}
    if not alvos:
        return {'erro': 'Escolha para onde você vai.'}
    r = pp.grafo.rota(no_origem, alvos, sem_escadas)
    if not r:
        if sem_escadas:
            return {'erro': 'Não há caminho sem escadas desenhado até esse destino. Tire a opção "sem escadas" ou avise a equipe.'}
        return {'erro': 'Não há caminho desenhado entre esses pontos. Avise a equipe pelo "Informar erro" da página do prédio.'}
    nos, metros = r
    caminho = ig.caminho_interno(pp.grafo, nos)
    if not nome:
        fim = pp.grafo.nos[nos[-1]]
        nome = fim['rotulo'] or ('banheiro' if fim['tipo'] == 'banheiro' else 'destino')
    passos = ig.instrucoes(caminho, nome, tipo_inicio)
    return {'passos': passos, 'caminho': caminho, 'metros': round(ig.metros_do_caminho(caminho)), 'desenho': _rota_desenho(pp, caminho, passos),
            'nome': nome, 'andares': sorted({n['andar'] for n in caminho}), 'destino_andar': caminho[-1]['andar'],
            'sem_escadas': sem_escadas}


def rota_de_fora(b, pp, de, destino, sem_escadas=False):
    """Rota completa: de um prédio ou parada (rotas a pé do OSM) até a melhor entrada, e dali até o destino."""
    import publico
    import seguranca
    pts_de, nome_de, local_de, _ = publico.resolver_ponto(b, de)
    if not pts_de:
        return {'erro': 'Escolha de onde você vem.'}
    if local_de is not None and local_de.chave == pp.loc.chave:
        return {'erro': 'Você já está neste prédio: escolha uma entrada ou leia um QR code.'}
    if seguranca.LIMITE_ROTAS.estourou(seguranca.ip_cliente()):
        return {'erro': 'Muitos pedidos de rota em pouco tempo. Espere um minuto.'}
    seguranca.LIMITE_ROTAS.contar(seguranca.ip_cliente())
    melhor = None
    for ent in pp.entradas():
        if sem_escadas and ent['acessivel'] is False:
            continue
        no_ent = pp.no(ent['valor'])
        interno = rota_interna(pp, ent['valor'], destino, sem_escadas)
        if interno.get('erro'):
            continue
        n = pp.grafo.nos[no_ent]
        fora = pp.grafo.ponto_externo(no_ent, pp.contornos[n['andar']])
        ll = pp.georefs[n['andar']].lonlat(*fora)
        externo = b.grafo.rota(pts_de, [ll], acessivel=sem_escadas, rotulos=('partida', ent['nome'].lower()))
        if externo.get('erro'):
            continue
        total = externo['distancia_m'] + interno['metros']
        if melhor is None or total < melhor[0]:
            melhor = (total, ent, externo, interno)
    if melhor is None:
        return {'erro': 'Não encontrei rota até uma entrada deste prédio com o que está mapeado.'}
    total, ent, externo, interno = melhor
    return {'externo': externo, 'interno': interno, 'entrada': ent, 'nome_de': nome_de, 'total_m': round(total),
            'minutos': max(1, round(total / 67.0))}


# =============================================================================================== páginas públicas
@bp.get('/api/plantas/usos.json')
def api_usos():
    """Tabela dos usos das salas (rodada 6): chave, rótulo, cor, ícone Lucide (nome e desenho) e se é destino."""
    resp = jsonify({'formato': 1, 'padrao': USO_PADRAO, 'usos': usos_lista()})
    resp.headers['Cache-Control'] = 'public, max-age=3600'
    return resp


@bp.app_template_global('usos_planta')
def usos_planta(chaves=None):
    """Para a legenda das plantas (interior_macros.legenda): sem chaves, os 6 usos de sempre (rodada 5)."""
    return usos_lista(chaves if chaves is not None else ('aula', 'laboratorio', 'administrativo', 'apoio', 'banheiro', 'circulacao'))


@bp.get('/interior')
def lista():
    b = base()
    pubs = predios_publicados(b)
    lista_ = sorted(pubs.values(), key=lambda p: (p.loc.codigo == '', p.loc.codigo, p.loc.nome))
    total = len([l for l in predios_elegiveis(b) if not l.sem_nome and l.chave not in cadastro.locais_ocultos()])
    return render_template('interior_lista.html', predios=lista_, total=total, nome_andar=nome_andar, nome_curto=nome_curto)


@bp.get('/interior/<chave>')
def ver(chave):
    b = base()
    loc = predio_publico(b, chave)
    if loc is None:
        abort(404)
    if loc.chave != chave:
        return redirect(url_for('interior.ver', chave=loc.chave, **request.args), code=301)
    pp = predio_com_planta(b, loc.chave)
    if pp is None:
        return render_template('interior_ver.html', loc=loc, pp=None, nome_curto=nome_curto(loc), nome_andar=nome_andar)
    sem_escadas = request.args.get('sem_escadas') == '1'
    aqui = (request.args.get('aqui') or '').strip().upper()
    ancora = ancoras(b).get(aqui) if RE_QR.match(aqui or '') else None
    if ancora and ancora['local'] != pp.loc.chave:
        ancora = None
    para = (request.args.get('para') or '').strip()[:140]
    de = (request.args.get('de') or '').strip()[:140]
    de_fora = (request.args.get('de_fora') or '').strip()[:140]
    entradas = pp.entradas()
    if not de:
        de = 'qr:%s' % ancora['codigo'] if ancora else (entradas[0]['valor'] if entradas else '')
    destinos = pp.destinos()
    rota = externo = None
    erro = ''
    if para.startswith('sala:'):
        alvo = next((d for d in destinos if d['sala'] == para[5:]), None)
        para = alvo['valor'] if alvo else para
    if para and de_fora:
        r = rota_de_fora(b, pp, de_fora, para, sem_escadas)
        if r.get('erro'):
            erro = r['erro']
        else:
            externo, rota = r, r['interno']
    elif para:
        r = rota_interna(pp, de, para, sem_escadas)
        if r.get('erro'):
            erro = r['erro']
        else:
            rota = r
    destaque = None
    if rota:
        fim = rota['caminho'][-1]
        destaque = fim['elem'] if fim['tipo'] == 'sala' else None
    andar_ativo = request.args.get('andar', type=int)
    if andar_ativo not in pp.andares:
        andar_ativo = rota['caminho'][0]['andar'] if rota else (ancora['andar'] if ancora else pp.andares[0] if 0 not in pp.andares else 0)
    svgs = []
    for a in pp.andares:
        args = dict(rota=(rota or {}).get('desenho', {}).get(a), aqui=ancora['xy'] if ancora and ancora['andar'] == a else None,
                    destaque=destaque)
        dados_a, g_a = pp.plantas[a]['dados'], pp.georefs[a]
        svgs.append((a, desenhar(dados_a, g_a, pp.contornos[a], pp.rotulos[a], a, pp.loc.nome, **args),
                     desenhar(dados_a, g_a, pp.contornos[a], pp.rotulos[a], a, pp.loc.nome, em_pe=True, **args) if vale_em_pe(g_a) else None))
    import publico
    locais, paradas = publico.opcoes_rota(b)
    usos_legenda = usos_lista(pp.usos_presentes())         # rodada 6: legenda e dados da página pela tabela USOS
    dados_js = {'passos': (rota or {}).get('passos', []), 'andares': pp.andares, 'andar': andar_ativo,
                'usos': [{k: u[k] for k in ('chave', 'rotulo', 'cor', 'icone', 'destino')} for u in usos_legenda],
                'ar': url_for('ar.guia', para=_para_ar(pp, para), aqui=ancora['codigo'] if ancora else None,
                              sem_escadas='1' if sem_escadas else None) if rota else ''}
    dados_rota_externa = externo['externo'] if externo else {}
    salas_por_andar = {a: [d for d in destinos if d['andar'] == a] for a in pp.andares}
    # abas dos andares sem JavaScript: o mesmo endereço, só com o andar trocado
    argumentos = {k: v for k, v in request.args.items() if k in ('para', 'de', 'de_fora', 'aqui', 'sem_escadas') and v}
    links_andar = {a: url_for('interior.ver', chave=loc.chave, andar=a, **argumentos) + '#planta' for a in pp.andares}
    # rodada 5: "onde fica" no campus, o 1º dos três níveis (campus, prédio e andar, sala), o mesmo desenho do /ir
    campus = None
    if pp.loc.aneis:
        import ir
        campus = ir.Campus(b, [tuple(pp.loc.centro)], destaque=pp.loc).svg([], [], None, ident='interior-campus')
    return render_template('interior_ver.html', loc=loc, pp=pp, svgs=svgs, destinos=destinos, entradas=entradas, de=de, para=para,
                           links_andar=links_andar, campus=campus, usos_legenda=usos_legenda,
                           sem_escadas=sem_escadas, rota=rota, erro=erro, ancora=ancora, andar_ativo=andar_ativo, simbolos=simbolos_svg(),
                           nome_curto=nome_curto(loc), nome_andar=nome_andar, dados_js=dados_js, externo=externo,
                           dados_rota_externa=dados_rota_externa, de_fora=de_fora, locais=locais, paradas=paradas,
                           salas_por_andar=salas_por_andar, recursos=pp.recursos(), tem_banheiro=bool(pp.banheiros()),
                           tem_banheiro_acessivel=bool(pp.banheiros(True)))


def _para_ar(pp, para):
    """Valor de destino para o AR a partir do destino da página interna."""
    if para in ('banheiro', 'banheiro_acessivel'):
        return para
    andar, _, eid = para.partition(':')
    try:
        andar = int(andar)
    except ValueError:
        return para
    r = pp.rotulos.get(andar, {}).get(eid, {})
    if r.get('chave'):
        return 'sala:%s' % r['chave']
    return 'planta:%s:%d:%s' % (pp.loc.chave, andar, eid)


# =============================================================================================== ligações com outras páginas
def info_do_local(chave):
    """Para a página do prédio: andares publicados e o endereço da vista interna (ou None)."""
    b = base()
    loc = b.local(chave)
    if loc is None:
        return None
    pp = predio_com_planta(b, loc.chave)
    if pp is None:
        return None
    return {'url': url_for('interior.ver', chave=pp.loc.chave), 'andares': [nome_andar(a) for a in pp.andares],
            'ar': url_for('ar.guia', para='local:%s' % pp.loc.chave)}


def info_da_sala(chave_sala):
    """Para a página da sala: a sala está numa planta publicada? Devolve endereços da planta e do AR."""
    b = base()
    s = cadastro.sala(b, chave_sala)
    if s is None or not s['publica'] or s['local'] is None:
        return None
    pp = predio_com_planta(b, s['local'].chave)
    no = pp.no_da_sala(chave_sala) if pp else None
    alvo = 'sala:%s' % chave_sala
    if not no:
        return {'url': '', 'ar': url_for('ar.guia', para=alvo), 'andar': ''}
    n = pp.grafo.nos[no]
    return {'url': url_for('interior.ver', chave=pp.loc.chave, para='%d:%s' % (n['andar'], n['elem']), andar=n['andar']) + '#rota',
            'ar': url_for('ar.guia', para=alvo), 'andar': nome_andar(n['andar'])}


def info_ancora(codigo):
    codigo = (codigo or '').strip().upper()
    if not RE_QR.match(codigo):
        return None
    a = ancoras(base()).get(codigo)
    if not a:
        return None
    return dict(a, url=url_for('interior.ver', chave=a['local'], aqui=codigo, andar=a['andar']), ar=url_for('ar.guia', aqui=codigo))


@bp.record_once
def _registrar(estado):
    app = estado.app
    app.jinja_env.globals.update(interior_do_local=info_do_local, interior_da_sala=info_da_sala, interior_ancora=info_ancora)
    import uso
    uso.PAGINAS.update({'interior.lista', 'interior.ver'})      # K5: as páginas internas contam como páginas do mapa


def blueprints():
    """Os três blueprints do pacote B, registrados por app.py: público, equipe (/equipe/plantas) e AR (/ar)."""
    import ar
    import interior_equipe
    return (bp, interior_equipe.bp, ar.bp)
