"""Base pública do mapa, montada a partir dos arquivos de data/ (somente leitura).

- Locais: prédios e áreas do OpenStreetMap, com os pontos do mapa oficial da UFAC encaixados por posição.
- Códigos de bloco (A06, G01...): do nome no OSM, do título no mapa oficial ou do comunicado da Reitoria.
- Blocos e salas da distribuição do NURCA (semestre atual) e as coordenações dos cursos do CCET.
- Ligação automática bloco do NURCA -> local do mapa, só quando os nomes batem; a equipe confere.
- Grafo de vias para as rotas a pé.
A parte que a equipe edita (cadastro, vínculos, QR, avisos) fica no SQLite (ver cadastro.py).
"""
import hashlib
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

import geo
import texto
from coleta.arquivo import ler_json
from rotas import Grafo

ARQ_OSM, ARQ_UFAC, ARQ_OFICIAL = 'osm_campus.json', 'ufac_espacos.json', 'mapa_oficial.json'
DISTANCIA_OFICIAL_M = 20       # ponto do mapa oficial a até 20 m de um prédio do OSM conta como desse prédio
NOMES_GENERICOS = {'ufac'}

CATEGORIAS = {
    'ensino': 'Ensino', 'administracao': 'Administração', 'alimentacao': 'Alimentação', 'cultura': 'Eventos e cultura',
    'biblioteca': 'Biblioteca', 'convivencia': 'Convivência', 'estacionamento': 'Estacionamento', 'outro': 'Outros',
}
AMENITY = {
    'library': ('biblioteca', 'biblioteca livros estudo'),
    'restaurant': ('alimentacao', 'restaurante refeicao almoco jantar ru'),
    'fast_food': ('alimentacao', 'lanchonete lanche quiosque'),
    'cafe': ('alimentacao', 'cafe lanche'),
    'theatre': ('cultura', 'teatro auditorio'),
    'arts_centre': ('cultura', 'centro cultural arte'),
    'exhibition_centre': ('cultura', 'eventos convencoes'),
    'conference_centre': ('cultura', 'eventos conferencias auditorio'),
    'townhall': ('administracao', 'prefeitura administracao'),
    'shelter': ('convivencia', 'quiosque convivencia descanso'),
    'parking': ('estacionamento', 'estacionamento carro'),
}
CATEGORIA_OFICIAL = {'Administrativo': 'administracao', 'Ensino e estudantes': 'ensino', 'Alimentação': 'alimentacao'}
TIPOS_PONTO = {'parada': 'Parada de ônibus', 'banheiro': 'Banheiro', 'caixa': 'Caixa eletrônico', 'banco': 'Banco',
               'cafe': 'Café', 'restaurante': 'Restaurante', 'lanchonete': 'Lanchonete', 'bebedouro': 'Bebedouro',
               'biblioteca': 'Biblioteca', 'farmacia': 'Farmácia', 'saude': 'Saúde', 'bicicletario': 'Bicicletário',
               'telefone': 'Telefone público', 'correio': 'Correio', 'entrada': 'Entrada', 'outro': 'Ponto'}


def fonte_codigo_osm(item):
    """De onde veio o código de um prédio do OSM: do nome ("Bloco A06 - ...") ou da etiqueta ref."""
    return 'etiqueta ref no OpenStreetMap' if item.get('codigo_origem') == 'ref' else 'nome no OpenStreetMap'


def codigo_do_titulo(titulo):
    m = re.match(r'^\s*bloco\s+([a-z])\s*-?\s*(\d{1,2})\b', titulo or '', re.I)
    return '%s%02d' % (m.group(1).upper(), int(m.group(2))) if m else ''


@dataclass
class Local:
    chave: str
    tipo: str                      # predio, area, estacionamento, ponto (ponto do mapa oficial sem prédio no OSM)
    nome_osm: str = ''
    codigo: str = ''
    codigo_fonte: str = ''
    osm: list = field(default_factory=list)
    aneis: list = field(default_factory=list)      # polígonos: [[anel_externo, buracos...], ...]
    centro: tuple = (0.0, 0.0)
    area_m2: int = 0
    tags: dict = field(default_factory=dict)
    oficiais: list = field(default_factory=list)   # pontos do mapa oficial encaixados aqui
    maior: float = -1.0

    @property
    def nome(self):
        if self.nome_osm and self.nome_osm.strip().lower() not in NOMES_GENERICOS:
            return self.nome_osm
        if self.oficiais:
            return self.oficiais[0]['titulo']
        if self.codigo:
            return 'Bloco %s' % self.codigo
        if self.tipo == 'estacionamento':
            return 'Estacionamento sem nome no OSM'
        return 'Prédio sem nome no OSM'

    @property
    def sem_nome(self):
        return not (self.nome_osm and self.nome_osm.strip().lower() not in NOMES_GENERICOS) and not self.oficiais and not self.codigo

    @property
    def categoria(self):
        if self.tipo == 'estacionamento':
            return 'estacionamento'
        amen = self.tags.get('amenity')
        if amen in AMENITY:
            return AMENITY[amen][0]
        for p in self.oficiais:
            if p.get('categoria') in CATEGORIA_OFICIAL:
                return CATEGORIA_OFICIAL[p['categoria']]
        return 'outro'

    @property
    def vertices(self):
        """Pontos candidatos para a chegada da rota: vértices do contorno (ou o próprio ponto)."""
        if not self.aneis:
            return [tuple(self.centro)]
        pts = [tuple(c) for poli in self.aneis for c in poli[0][:-1]]
        return pts or [tuple(self.centro)]

    def nomes(self):
        lista = []
        for n in [self.nome_osm, self.tags.get('short_name', ''), self.tags.get('alt_name', ''), self.tags.get('old_name', '')] + \
                 [p['titulo'] for p in self.oficiais]:
            if n and n not in lista and n.strip().lower() not in NOMES_GENERICOS:
                lista.append(n)
        return lista


class Base:
    """Fotografia dos dados públicos. Recarregada quando a coleta termina."""

    def __init__(self, pasta):
        self.pasta = Path(pasta)
        self.osm = ler_json(self.pasta / ARQ_OSM, None)
        self.ufac = ler_json(self.pasta / ARQ_UFAC, None)
        self.oficial = ler_json(self.pasta / ARQ_OFICIAL, None)
        self.status_coleta = ler_json(self.pasta / 'coleta.json', {}) or {}
        self.versao = self._versao()
        self.locais = {}
        self.por_osm = {}
        self.por_codigo = {}
        self.conflitos = []
        self._montar_locais()
        self._encaixar_oficiais()
        self._codigos_reitoria()
        self.blocos_nurca, self.salas_importadas = self._montar_salas()
        self.pontos = [p for p in (self.osm or {}).get('pontos', []) if p.get('tipo') in TIPOS_PONTO and p.get('tipo') != 'outro']
        self._mapa = None
        self._grafo = None
        self._trava_grafo = threading.Lock()

    # ------------------------------------------------------------------ grafo das rotas a pé
    @property
    def grafo(self):
        """Grafo das rotas, montado no primeiro pedido de rota (leva uns décimos de segundo)."""
        if self._grafo is None:
            with self._trava_grafo:
                if self._grafo is None:
                    self._grafo = self._montar_grafo()
        return self._grafo

    def _montar_grafo(self):
        """Vias e corredores cobertos do OSM; prédios e lagos como obstáculos para os trechos por área aberta."""
        osm = self.osm or {}
        corredores = [poli[0] for a in osm.get('areas', []) if a['tipo'] == 'corredor' for poli in a['aneis']]
        obstaculos = []
        for item in osm.get('predios', []):
            if item.get('tags', {}).get('building') == 'roof':
                continue                   # só cobertura, sem paredes (ex.: o pórtico de entrada): dá para passar por baixo
            loc = self.locais.get(self.por_osm.get(item['osm'], ''))
            rotulo = ''
            if loc is not None and not loc.sem_nome:
                rotulo = ('Bloco %s' % loc.codigo) if loc.codigo else loc.nome
            for poli in item['aneis']:
                obstaculos.append({'anel': poli[0], 'rotulo': rotulo, 'cantos': True})
                obstaculos += [{'anel': buraco, 'rotulo': '', 'cantos': False} for buraco in poli[1:]]
        for a in osm.get('areas', []):
            if a['tipo'] == 'agua':
                obstaculos += [{'anel': poli[0], 'rotulo': '', 'cantos': True} for poli in a['aneis']]
        return Grafo(osm.get('vias', []), corredores, obstaculos, osm.get('contorno') or None)

    # ------------------------------------------------------------------ utilidades
    def _versao(self):
        h = hashlib.sha1()
        for nome in (ARQ_OSM, ARQ_UFAC, ARQ_OFICIAL):
            arq = self.pasta / nome
            if arq.is_file():
                st = arq.stat()
                h.update(('%s:%d:%d' % (nome, st.st_size, st.st_mtime_ns)).encode())
        return h.hexdigest()[:12]

    @property
    def tem_osm(self):
        return bool(self.osm and self.osm.get('predios'))

    def local(self, chave):
        if not chave:
            return None
        if chave in self.locais:
            return self.locais[chave]
        c = str(chave).strip()
        return self.locais.get(c.upper()) or self.locais.get(self.por_codigo.get(c.upper(), ''))

    def locais_ordenados(self):
        def ordem(l):
            return (l.sem_nome, l.codigo == '', l.codigo, texto.normalizar(l.nome))
        return sorted(self.locais.values(), key=ordem)

    # ------------------------------------------------------------------ locais do OSM
    def _novo_ou_existente(self, chave, tipo):
        if chave not in self.locais:
            self.locais[chave] = Local(chave=chave, tipo=tipo)
        return self.locais[chave]

    def _juntar(self, loc, item):
        loc.osm.append(item['osm'])
        loc.aneis.extend(item['aneis'])
        loc.area_m2 += item.get('area_m2', 0) or 0
        if (item.get('area_m2') or 0) > loc.maior:
            loc.maior = item.get('area_m2') or 0
            loc.centro = tuple(item['centro'])
            loc.tags = dict(item.get('tags', {}))
            loc.nome_osm = item.get('nome', '')
        self.por_osm[item['osm']] = loc.chave

    def _montar_locais(self):
        if not self.osm:
            return
        usadas = {}
        for item in self.osm.get('predios', []):
            nome = (item.get('nome') or '').strip()
            generico = not nome or nome.lower() in NOMES_GENERICOS
            if item.get('codigo'):
                chave = item['codigo']
            elif not generico:
                chave = texto.slug(nome)[:60] or item['osm'].replace('/', '-')
                if chave in usadas and usadas[chave] != nome:
                    chave = '%s-%s' % (chave, item['osm'].split('/')[1])
            else:
                chave = ('w' if item['osm'].startswith('way') else 'r') + item['osm'].split('/')[1]
            usadas[chave] = nome
            loc = self._novo_ou_existente(chave, 'predio')
            self._juntar(loc, item)
            if item.get('codigo'):
                loc.codigo, loc.codigo_fonte = item['codigo'], fonte_codigo_osm(item)
                self.por_codigo[item['codigo']] = chave
        for item in self.osm.get('areas', []):
            nome = (item.get('nome') or '').strip()
            if item['tipo'] == 'estacionamento' and nome:
                chave = texto.slug(nome)[:60]
                tipo = 'estacionamento'
            elif item['tipo'] == 'area' and nome:
                chave = item.get('codigo') or texto.slug(nome)[:60]
                tipo = 'area'
            else:
                continue
            if chave in self.locais and self.locais[chave].tipo != tipo:
                chave = '%s-%s' % (chave, item['osm'].split('/')[1])
            loc = self._novo_ou_existente(chave, tipo)
            self._juntar(loc, item)
            if item.get('codigo') and item['codigo'] not in self.por_codigo:
                loc.codigo, loc.codigo_fonte = item['codigo'], fonte_codigo_osm(item)
                self.por_codigo[item['codigo']] = chave

    # ------------------------------------------------------------------ mapa oficial
    def _encaixar_oficiais(self):
        pontos = (self.oficial or {}).get('pontos', [])
        candidatos = [l for l in self.locais.values() if l.tipo in ('predio', 'area')]
        for p in pontos:
            pt = tuple(p['lonlat'])
            alvo, dist = None, None
            for l in candidatos:
                if any(geo.ponto_no_poligono(pt, poli) for poli in l.aneis):
                    if alvo is None or alvo.tipo != 'predio' or (l.tipo == 'predio' and l.area_m2 < alvo.area_m2):
                        alvo, dist = l, 0.0
            if alvo is None:
                for l in candidatos:
                    if l.tipo != 'predio':
                        continue
                    d = min(geo.distancia_ao_poligono(pt, poli) for poli in l.aneis)
                    if d <= DISTANCIA_OFICIAL_M and (dist is None or d < dist):
                        alvo, dist = l, d
            registro = dict(p)
            registro['distancia_m'] = round(dist or 0)
            if alvo is None:
                chave = 'oficial-%s' % (texto.slug(p['titulo'])[:50] or p['n'])
                while chave in self.locais:
                    chave += '-%d' % p['n']
                alvo = Local(chave=chave, tipo='ponto', centro=pt)
                self.locais[chave] = alvo
                registro['como'] = 'sem prédio no OSM a menos de %d m' % DISTANCIA_OFICIAL_M
            else:
                registro['como'] = 'dentro do contorno do OSM' if dist == 0 else 'a %d m do contorno do OSM' % round(dist)
            alvo.oficiais.append(registro)
            codigo = codigo_do_titulo(p['titulo'])
            if codigo:
                if not alvo.codigo and codigo not in self.por_codigo:
                    alvo.codigo, alvo.codigo_fonte = codigo, 'título no mapa oficial da UFAC'
                    self.por_codigo[codigo] = alvo.chave
                elif alvo.codigo and alvo.codigo != codigo:
                    self.conflitos.append('%s: no OSM é %s, mas o ponto "%s" do mapa oficial cai nele com o código %s.' % (
                        alvo.nome, alvo.codigo, p['titulo'], codigo))

    def _codigos_reitoria(self):
        """Comunicado da Reitoria: 'Omar Sabino = Bloco G1'. Se um ponto do mapa oficial tem esse nome, o local ganha o código."""
        itens = (((self.ufac or {}).get('blocos_reitoria') or {}).get('itens')) or []
        for item in itens:
            nome = texto.significativas(item['nome_antigo'])
            if len(nome) < 2:
                continue
            achados = {l.chave for l in self.locais.values() for p in l.oficiais
                       if texto.contidas(nome, texto.significativas(p['titulo']))}
            if len(achados) != 1:
                continue
            loc = self.locais[achados.pop()]
            if not loc.codigo and item['bloco'] not in self.por_codigo:
                loc.codigo = item['bloco']
                loc.codigo_fonte = 'comunicado da Reitoria de %s (%s = Bloco %s)' % (
                    self.ufac['blocos_reitoria'].get('publicado_em', ''), item['nome_antigo'], item['bloco'])
                self.por_codigo[item['bloco']] = loc.chave

    # ------------------------------------------------------------------ NURCA e coordenações
    def _centro_do_curso(self, curso):
        centros = (self.ufac or {}).get('centros') or {}
        alvo = texto.significativas(curso.replace('.', ' '), tirar=('lic', 'bel', 'licenciatura', 'bacharelado'))
        for centro, cursos in centros.items():
            for c in cursos:
                nome = texto.significativas(c, tirar=('licenciatura', 'bacharelado'))
                if alvo and nome and all(any(n.startswith(a) or texto.parecidas(a, n) for n in nome) for a in alvo):
                    return centro
        return ''

    def ligar_bloco(self, nomes):
        """Procura o local do mapa para um bloco do NURCA pelos nomes. Devolve (chave, motivo) ou (None, motivo)."""
        reitoria = (((self.ufac or {}).get('blocos_reitoria') or {}).get('itens')) or []
        for nome in nomes:
            sig = texto.significativas(nome)
            for item in reitoria:
                if texto.mesmas_palavras(sig, texto.significativas(item['nome_antigo'])):
                    chave = self.por_codigo.get(item['bloco'])
                    if chave:
                        return chave, 'o comunicado da Reitoria diz que "%s" é o Bloco %s' % (item['nome_antigo'], item['bloco'])
                    return None, 'o comunicado da Reitoria diz que "%s" é o Bloco %s, mas esse bloco ainda não está no mapa' % (
                        item['nome_antigo'], item['bloco'])
        candidatos = {}
        for nome in nomes:
            sig = texto.significativas(nome)
            if not sig:
                continue
            for l in self.locais.values():
                for outro in l.nomes():
                    s2 = texto.significativas(outro)
                    if texto.mesmas_palavras(sig, s2):
                        candidatos.setdefault(l.chave, (3, 'o nome é igual a "%s"' % outro))
                    elif len(sig) >= 2 and texto.contidas(sig, s2):
                        candidatos.setdefault(l.chave, (2, 'o nome parece com "%s"' % outro))
        if not candidatos:
            return None, 'nenhum nome parecido no OpenStreetMap nem no mapa oficial'
        melhor = max(v[0] for v in candidatos.values())
        topo = [k for k, v in candidatos.items() if v[0] == melhor]
        if len(topo) > 1:
            return None, 'há mais de um prédio com nome parecido (%s)' % ', '.join(self.locais[k].nome for k in topo)
        return topo[0], candidatos[topo[0]][1]

    def _montar_salas(self):
        ufac = self.ufac or {}
        nurca = ufac.get('nurca') or {}
        blocos = {}
        for b in nurca.get('blocos', []):
            chave, motivo = self.ligar_bloco(b.get('nomes') or [b['nome']])
            blocos[b['chave']] = dict(b, auto_local=chave, auto_motivo=motivo)
        fonte_nurca = 'NURCA, distribuição dos cursos por bloco e sala, %s' % (nurca.get('semestre') or '')
        salas = []
        for b in blocos.values():
            b['nome_curto'] = min(b.get('nomes') or [b['nome']], key=len)
        for s in nurca.get('salas', []):
            b = blocos.get(s['bloco'], {})
            cursos = sorted({u['curso'] for u in s['uso']})
            centros = sorted({c for c in (self._centro_do_curso(x) for x in cursos) if c})
            andar_txt = '' if s['andar'] is None else (' (térreo)' if s['andar'] == 0 else ' (%dº piso)' % s['andar'])
            salas.append({
                'chave': s['chave'], 'origem': 'nurca', 'numero': s['numero'], 'nome': 'Sala %s' % s['numero'],
                'bloco_nurca': s['bloco'], 'bloco_nome': b.get('nome_curto', s['bloco']), 'andar': s['andar'],
                'tipo': 'sala_aula', 'uso': s['uso'], 'cursos': cursos, 'centros': centros, 'ccet': 'CCET' in centros,
                'observacoes': b.get('observacoes', []), 'nota': s.get('nota', ''),
                'fonte': '%s (página %d)' % (fonte_nurca, s.get('pagina', 0)), 'fonte_url': nurca.get('fonte_url', ''),
                'titulo_completo': 'Sala %s · %s%s' % (s['numero'], b.get('nome_curto', s['bloco']), andar_txt),
            })
        for c in ufac.get('coordenacoes', []):
            chave = 'coordenacao-%s' % texto.slug(c['curso'])
            salas.append({
                'chave': chave, 'origem': 'coordenacao', 'numero': c.get('sala', ''),
                'nome': 'Coordenação do curso de %s' % c['curso'], 'codigo_bloco': c.get('bloco', ''),
                'bloco_nome': ('Bloco %s' % c['bloco']) if c.get('bloco') else '', 'andar': c.get('andar'),
                'tipo': 'setor', 'uso': [], 'cursos': [c['curso']], 'centros': [c.get('centro', '')], 'ccet': c.get('centro') == 'CCET',
                'horario_funcionamento': c.get('horario_texto', ''), 'setor_responsavel': 'Coordenação de %s' % c['curso'],
                'local_texto': c.get('local_texto', ''), 'observacoes': [],
                'fonte': 'Página do curso de %s na PROGRAD ("Localização da coordenação")' % c['curso'], 'fonte_url': c.get('fonte_url', ''),
                'titulo_completo': 'Coordenação de %s · %s' % (c['curso'], c.get('local_texto', '')),
            })
        return blocos, salas

    # ------------------------------------------------------------------ GeoJSON do mapa
    def mapa(self):
        """Camadas do mapa (GeoJSON), calculadas uma vez por versão dos dados."""
        if self._mapa is not None:
            return self._mapa

        def feicoes(polis, props):
            if len(polis) == 1:
                g = {'type': 'Polygon', 'coordinates': polis[0]}
            else:
                g = {'type': 'MultiPolygon', 'coordinates': polis}
            return {'type': 'Feature', 'properties': props, 'geometry': g}

        predios, estac, pontos = [], [], []
        for l in self.locais.values():
            props = {'chave': l.chave, 'nome': l.nome, 'codigo': l.codigo, 'tipo': l.tipo, 'categoria': l.categoria, 'sem_nome': l.sem_nome}
            if l.tipo == 'ponto':
                pontos.append({'type': 'Feature', 'properties': dict(props, ponto='oficial'),
                               'geometry': {'type': 'Point', 'coordinates': list(l.centro)}})
            elif l.tipo == 'estacionamento':
                estac.append(feicoes(l.aneis, props))
            else:
                predios.append(feicoes(l.aneis, props))
        osm = self.osm or {}
        for a in osm.get('areas', []):
            if a['tipo'] == 'estacionamento' and a['osm'] not in self.por_osm:
                estac.append(feicoes(a['aneis'], {'nome': '', 'tipo': 'estacionamento'}))
        for p in self.pontos:
            pontos.append({'type': 'Feature', 'properties': {'ponto': p['tipo'], 'osm': p['osm'], 'nome': p.get('nome') or TIPOS_PONTO.get(p['tipo'], '')},
                           'geometry': {'type': 'Point', 'coordinates': p['lonlat']}})

        def camada(tipo):
            return {'type': 'FeatureCollection', 'features': [feicoes(a['aneis'], {'tipo': tipo}) for a in osm.get('areas', []) if a['tipo'] == tipo]}

        vias = {'type': 'FeatureCollection', 'features': [
            {'type': 'Feature', 'properties': {'tipo': v['tipo']}, 'geometry': {'type': 'LineString', 'coordinates': geo.simplificar(v['coords'], 0.6)}}
            for v in osm.get('vias', [])]}
        contorno = None
        if osm.get('contorno'):
            contorno = {'type': 'Feature', 'properties': {}, 'geometry': {'type': 'MultiPolygon', 'coordinates': osm['contorno']}}
        todos = [c for l in self.locais.values() for poli in l.aneis for c in poli[0]] or [[geo.LON0, geo.LAT0]]
        nucleo = [c for l in self.locais.values() if re.match(r'^[AB]\d{2}$', l.codigo or '') for poli in l.aneis for c in poli[0]] or todos
        self._mapa = {
            'versao': self.versao,
            'predios': {'type': 'FeatureCollection', 'features': predios},
            'estacionamentos': {'type': 'FeatureCollection', 'features': estac},
            'pontos': {'type': 'FeatureCollection', 'features': pontos},
            'agua': camada('agua'), 'lazer': camada('lazer'), 'corredores': camada('corredor'),
            'vias': vias, 'contorno': contorno,
            'limites': geo.limites(todos), 'nucleo': geo.limites(nucleo),
            'rotulos': [{'chave': l.chave, 'codigo': l.codigo, 'lonlat': list(l.centro)} for l in self.locais.values() if l.codigo and l.tipo != 'ponto'],
            'atribuicao': (osm.get('fonte') or {}).get('atribuicao', '© colaboradores do OpenStreetMap'),
        }
        return self._mapa


class Repositorio:
    """Guarda a base atual e troca por uma nova quando a coleta termina (sem travar quem está lendo)."""

    def __init__(self, pasta):
        self.pasta = Path(pasta)
        self._trava = threading.Lock()
        self._base = Base(self.pasta)

    def atual(self):
        return self._base

    def recarregar(self):
        nova = Base(self.pasta)
        with self._trava:
            self._base = nova
        return nova
