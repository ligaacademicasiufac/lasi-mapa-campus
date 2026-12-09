"""Atualiza o extrato de dados públicos do Mapa do Campus (pasta data/).

Uso:
  python coletar.py                    # tudo: OpenStreetMap, páginas da UFAC e mapa oficial
  python coletar.py osm                # só uma parte (osm, ufac, oficial)
  python coletar.py --mapa-oficial pagina.html   # importa a página do mapa oficial salva no navegador

Também roda pelo botão "Atualizar dados" da área da equipe, numa thread em segundo plano.
Se uma fonte falhar, o arquivo anterior dela continua valendo.
"""
import argparse
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from coleta import oficial, osm, ufac
from coleta import osm_extra, proppi    # pacote A (Mapa): extrato ampliado do OSM (1 consulta) e laboratórios da PROPPI
from coleta.arquivo import gravar_json, ler_json
from coleta.cliente import Cliente, ErroColeta

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / 'data'
ARQUIVOS = {'osm': 'osm_campus.json', 'ufac': 'ufac_espacos.json', 'oficial': 'mapa_oficial.json'}
NOMES = {'osm': 'OpenStreetMap', 'ufac': 'Páginas e PDF da UFAC', 'oficial': 'Mapa oficial (cópia)'}
ARQUIVOS.update({'osm_extra': osm_extra.ARQUIVO, 'proppi': proppi.ARQUIVO})                     # pacote A (Mapa)
NOMES.update({'osm_extra': 'OpenStreetMap (vista do campus)', 'proppi': 'Laboratórios da PROPPI'})  # pacote A (Mapa)
PARTES = tuple(ARQUIVOS)    # todas, na ordem: osm, ufac, oficial e as dos pacotes da expansão
FUSO_ACRE = timezone(timedelta(hours=-5), 'UTC-05:00')


def agora_iso():
    return datetime.now(FUSO_ACRE).isoformat(timespec='seconds')


def data_br(iso):
    """'2025-12-16T14:46:10Z' -> '16/12/2025'."""
    texto = str(iso or '')[:10]
    return '%s/%s/%s' % (texto[8:10], texto[5:7], texto[0:4]) if len(texto) == 10 else texto


def _status(pasta, novo, log):
    arq = Path(pasta) / 'coleta.json'
    atual = ler_json(arq, {}) or {}
    atual.update(novo)
    atual['ultimo_registro'] = log[-200:]
    gravar_json(arq, atual)


def executar(partes=PARTES, pasta=DADOS, registrar=print, cliente=None):
    """Coleta as partes pedidas. Devolve {parte: {'ok', 'quando', 'mensagem'}}."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    cliente = cliente or Cliente(pasta_cache=pasta / 'cache')
    log = []

    def reg(texto):
        log.append(texto)
        registrar(texto)

    resultado = {}
    for parte in partes:
        quando = agora_iso()
        reg('%s: começando (%s)' % (NOMES.get(parte, parte), quando))
        try:
            if parte == 'osm':
                r = osm.coletar(cliente, pasta / ARQUIVOS['osm'], reg, agora=quando)
                msg = '%d prédios no campus, %d com nome; %d vias na área.' % (r['predios'], r['predios_com_nome'], r['vias_na_caixa'])
            elif parte == 'ufac':
                dados = ufac.coletar(cliente, reg, agora=quando)
                gravar_json(pasta / ARQUIVOS['ufac'], dados)
                msg = '%d salas na distribuição do NURCA %s; %d coordenações.' % (
                    len(dados['nurca']['salas']), dados['nurca']['semestre'], len(dados['coordenacoes']))
            elif parte == 'oficial':
                dados = oficial.da_copia_arquivada(cliente, reg, agora=quando)
                atual = ler_json(pasta / ARQUIVOS['oficial'], {}) or {}
                if atual.get('origem') == 'arquivo_salvo' and atual.get('coletado_em', '') > dados['capturado_em']:
                    msg = 'Mantida a página importada pela equipe em %s (mais nova que a cópia de %s).' % (
                        data_br(atual['coletado_em']), data_br(dados['capturado_em']))
                else:
                    gravar_json(pasta / ARQUIVOS['oficial'], dados)
                    msg = '%d pontos (cópia do Internet Archive de %s).' % (len(dados['pontos']), data_br(dados['capturado_em']))
            elif parte == 'osm_extra':                                       # pacote A (Mapa)
                r = osm_extra.coletar(cliente, pasta / ARQUIVOS['osm_extra'], reg, agora=quando)
                msg = '%d prédios, %d áreas, %d vias e %d pontos no campus (1 consulta).' % (r['predios'], r['areas'], r['vias'], r['pontos'])
            elif parte == 'proppi':                                          # pacote A (Mapa)
                dados = proppi.coletar(cliente, reg, agora=quando)
                gravar_json(pasta / ARQUIVOS['proppi'], dados)
                msg = '%d laboratórios multiusuário na lista da PROPPI.' % len(dados['laboratorios'])
            else:
                raise ErroColeta('Parte desconhecida: %s' % parte)
            resultado[parte] = {'ok': True, 'quando': quando, 'mensagem': msg}
            reg('%s: ok. %s' % (NOMES.get(parte, parte), msg))
        except ErroColeta as erro:
            resultado[parte] = {'ok': False, 'quando': quando, 'mensagem': str(erro)}
            reg('%s: não deu certo: %s Os dados anteriores continuam valendo.' % (NOMES.get(parte, parte), erro))
        except Exception as erro:  # noqa: BLE001 - registra o imprevisto sem derrubar o app
            resultado[parte] = {'ok': False, 'quando': quando, 'mensagem': 'Erro inesperado: %s' % erro}
            reg('%s: erro inesperado: %s' % (NOMES.get(parte, parte), erro))
            reg(traceback.format_exc(limit=3))
    _status(pasta, resultado, log)
    return resultado


def importar_mapa_oficial(html, nome_arquivo, pasta=DADOS):
    """Importa a página do mapa oficial salva por uma pessoa. Devolve o número de pontos."""
    dados = oficial.de_arquivo(html, nome_arquivo, agora=agora_iso())
    gravar_json(Path(pasta) / ARQUIVOS['oficial'], dados)
    _status(pasta, {'oficial': {'ok': True, 'quando': dados['coletado_em'],
                                'mensagem': '%d pontos importados do arquivo %s.' % (len(dados['pontos']), nome_arquivo)}},
            ['Mapa oficial importado de %s.' % nome_arquivo])
    return len(dados['pontos'])


def main(argv=None):
    p = argparse.ArgumentParser(description='Atualiza os dados públicos do Mapa do Campus (pasta data/).')
    p.add_argument('partes', nargs='*', help='partes a coletar: %s (padrão: todas)' % ', '.join(ARQUIVOS))
    p.add_argument('--mapa-oficial', metavar='ARQUIVO', help='importa a página do mapa oficial salva no navegador')
    p.add_argument('--sem-cache', action='store_true', help='não usa as respostas guardadas em data/cache')
    a = p.parse_args(argv)
    invalidas = [x for x in a.partes if x not in ARQUIVOS]
    if invalidas:
        p.error('parte desconhecida: %s (use %s)' % (', '.join(invalidas), ', '.join(ARQUIVOS)))
    if a.mapa_oficial:
        html = Path(a.mapa_oficial).read_text(encoding='utf-8', errors='replace')
        n = importar_mapa_oficial(html, Path(a.mapa_oficial).name)
        print('Mapa oficial: %d pontos importados.' % n)
        return 0
    cliente = Cliente(pasta_cache=None if a.sem_cache else DADOS / 'cache')
    r = executar(tuple(a.partes) or PARTES, cliente=cliente)
    return 0 if all(x['ok'] for x in r.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
