"""Pontos do mapa oficial da UFAC (https://sistemas.ufac.br/mapa/, feito pelo NTI com Google Maps).

O robots.txt de sistemas.ufac.br tem "Disallow: /" para todos os robôs. Por isso o coletor NUNCA acessa
esse site. Há dois caminhos para ter os pontos:
1. a cópia pública mais recente da página no Internet Archive (web.archive.org), que é outro serviço;
2. a página salva por uma pessoa da equipe no navegador (Ctrl+S) e importada na área da equipe ou com
   `python coletar.py --mapa-oficial arquivo.html`.
Cada ponto do mapa oficial tem nome (title), palavras de busca (content), ícone (categoria) e posição.
"""
import json
import re
from datetime import datetime

from coleta.cliente import ErroColeta

PAGINA_OFICIAL = 'https://sistemas.ufac.br/mapa/'
DISPONIBILIDADE = 'https://archive.org/wayback/available?url=sistemas.ufac.br/mapa/'
RE_MARCADOR = re.compile(r'var\s+image\s*=\s*["\']([^"\']*)["\']\s*;\s*var\s+\w+\s*=\s*new\s+google\.maps\.Marker\s*\(\s*\{(.*?)\}\s*\)\s*;', re.S)
CATEGORIAS = {'administrativo': 'Administrativo', 'estudante': 'Ensino e estudantes', 'alimentacao': 'Alimentação'}


RE_DUPLA = re.compile('[\u00c2\u00c3][\u0080-\u00bf]')


def consertar(texto):
    """Desfaz a codificação dupla (UTF-8 lido como Latin-1) só nos trechos estragados: 'ClÃ³vis' -> 'Clóvis'.
    Funciona mesmo quando o mesmo texto mistura trechos certos e estragados."""
    if not isinstance(texto, str):
        return texto
    return RE_DUPLA.sub(lambda m: bytes([ord(m.group(0)[0]), ord(m.group(0)[1])]).decode('utf-8'), texto)


def _campo(corpo, nome):
    m = re.search(r'\b%s\s*:\s*"((?:[^"\\]|\\.)*)"' % nome, corpo) or re.search(r"\b%s\s*:\s*'((?:[^'\\]|\\.)*)'" % nome, corpo)
    return consertar(m.group(1).strip()) if m else ''


def ler_html(html):
    """Lista de pontos: titulo, conteudo, categoria, icone, lonlat."""
    pontos = []
    for n, m in enumerate(RE_MARCADOR.finditer(html), start=1):
        icone, corpo = m.group(1), m.group(2)
        lat = re.search(r'lat\s*:\s*(-?\d+(?:\.\d+)?)', corpo)
        lng = re.search(r'lng\s*:\s*(-?\d+(?:\.\d+)?)', corpo)
        if not (lat and lng):
            continue
        base = re.sub(r'\.\w+$', '', icone.split('/')[-1])
        pontos.append({
            'n': n,
            'titulo': re.sub(r'\s+', ' ', _campo(corpo, 'title')),
            'conteudo': re.sub(r'\s+', ' ', _campo(corpo, 'content')).strip(' .'),
            'icone': icone,
            'categoria': CATEGORIAS.get(base, base.replace('_', ' ').capitalize()),
            'lonlat': [round(float(lng.group(1)), 6), round(float(lat.group(1)), 6)],
        })
    return pontos


def de_arquivo(html, nome_arquivo, agora=None):
    pontos = ler_html(html)
    if not pontos:
        raise ErroColeta('O arquivo não tem os marcadores do mapa oficial (confira se é a página https://sistemas.ufac.br/mapa/ salva inteira).')
    return {
        'origem': 'arquivo_salvo', 'pagina_original': PAGINA_OFICIAL, 'arquivo': nome_arquivo,
        'capturado_em': '', 'coletado_em': agora or datetime.now().astimezone().isoformat(timespec='seconds'),
        'pontos': pontos,
    }


def da_copia_arquivada(cliente, registrar=print, agora=None):
    """Busca a cópia mais recente no Internet Archive (2 requisições a archive.org)."""
    info = json.loads(cliente.texto(DISPONIBILIDADE, usar_cache=False))
    copia = ((info.get('archived_snapshots') or {}).get('closest') or {})
    if not copia.get('available') or not copia.get('timestamp'):
        raise ErroColeta('O Internet Archive não tem cópia da página do mapa oficial.')
    ts = copia['timestamp']
    url = 'https://web.archive.org/web/%sid_/%s' % (ts, PAGINA_OFICIAL)
    html = cliente.texto(url, timeout=60)
    pontos = ler_html(html)
    if not pontos:
        raise ErroColeta('A cópia arquivada não tem os marcadores do mapa oficial.')
    capturado = '%s-%s-%sT%s:%s:%sZ' % (ts[0:4], ts[4:6], ts[6:8], ts[8:10], ts[10:12], ts[12:14])
    registrar('  Mapa oficial: %d pontos na cópia do Internet Archive de %s.' % (len(pontos), capturado[:10]))
    return {
        'origem': 'internet_archive', 'pagina_original': PAGINA_OFICIAL,
        'copia_url': 'https://web.archive.org/web/%s/%s' % (ts, PAGINA_OFICIAL),
        'capturado_em': capturado, 'coletado_em': agora or datetime.now().astimezone().isoformat(timespec='seconds'),
        'pontos': pontos,
    }
