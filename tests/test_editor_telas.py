"""Rodada 6 (agente Editor, D5): as telas da equipe das plantas no padrão do BRIEF_R6_ABSTRATO. Lista de plantas, página
do prédio (revisão) e editor: nenhum bloco de texto visível com mais de 30 palavras (detalhes fechados não contam, como no
verificar_telas.py), no máximo 5 grupos com título curto e ícone, e a tabela dos prédios com 10 linhas e "Mostrar todas (N)"
(funciona sem JavaScript, ?todas=1)."""
import re
from html.parser import HTMLParser
import pytest
TELAS = ['/equipe/plantas/', '/equipe/plantas/A07', '/equipe/plantas/A07/0']
BLOCOS = {'p', 'li', 'dd', 'td', 'th', 'figcaption', 'blockquote', 'summary', 'label'}
VAZIOS = {'br', 'img', 'input', 'meta', 'link', 'hr', 'source', 'use', 'path', 'rect', 'circle', 'polyline', 'wbr'}


class _Blocos(HTMLParser):
    """Texto de cada bloco sem outro bloco dentro, fora de <details> fechado, de [hidden] e de <script>/<style>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pilha, self.blocos = [], []

    def handle_starttag(self, tag, attrs):
        if tag in VAZIOS:
            return
        a = dict(attrs)
        escondido = (tag == 'details' and 'open' not in a) or 'hidden' in a or tag in ('script', 'style', 'template', 'noscript')
        if tag == 'summary' and self.pilha and self.pilha[-1]['tag'] == 'details':
            escondido = False                       # o título do detalhe fechado aparece
        pai_escondido = bool(self.pilha) and self.pilha[-1]['esc']
        if pai_escondido and tag == 'summary' and self.pilha[-1]['tag'] == 'details' and len(self.pilha) > 1:
            pai_escondido = self.pilha[-2]['esc']
        if tag in BLOCOS:
            for x in self.pilha:
                if x['bloco']:
                    x['tem_bloco'] = True
        self.pilha.append({'tag': tag, 'esc': escondido or pai_escondido, 'bloco': tag in BLOCOS or 'lead' in (a.get('class') or '').split(),
                           'texto': [], 'tem_bloco': False})

    def handle_endtag(self, tag):
        if tag in VAZIOS:
            return
        while self.pilha:
            x = self.pilha.pop()
            if x['bloco'] and not x['tem_bloco'] and not x['esc']:
                self.blocos.append(' '.join(x['texto']))
            if x['tag'] == tag:
                break

    def handle_data(self, data):
        if not self.pilha or self.pilha[-1]['esc'] or self.pilha[-1]['tag'] in ('script', 'style'):
            return
        for x in self.pilha:
            if x['bloco']:
                x['texto'].append(data)


def _main(html):
    i, f = html.find('<main'), html.rfind('</main>')
    return html[i:f] if i >= 0 and f > i else html


def _longos(html):
    p = _Blocos()
    p.feed(_main(html))
    return [b.strip() for b in p.blocos if len(re.findall(r'\w+', b)) > 30]


@pytest.mark.parametrize('tela', TELAS)
def test_telas_da_equipe_sem_bloco_longo(cliente, tela):
    r = cliente.get(tela)
    assert r.status_code == 200
    assert _longos(r.get_data(as_text=True)) == []


def test_lista_de_plantas_tem_ate_5_grupos_com_icone_e_10_linhas(cliente):
    html = cliente.get('/equipe/plantas/').get_data(as_text=True)
    grupos = re.findall(r'<h2 id="(t-[a-z]+)"[^>]*>(.*?)</h2>', html, re.S)
    assert 1 <= len(grupos) <= 5 and all('<svg' in g[1] for g in grupos), grupos
    assert all(len(re.sub(r'<[^>]+>', ' ', g[1]).split()) <= 4 for g in grupos), grupos
    corpo = html[html.index('<tbody>'):html.index('</tbody>')]
    linhas = re.findall(r'<tr(?: hidden)?>', corpo)
    visiveis = [x for x in linhas if 'hidden' not in x]
    if len(linhas) > 10:
        assert len(visiveis) == 10 and 'data-limite="10"' in html
        assert 'Mostrar todas (%d)' % len(linhas) in html and 'todas=1' in html
        todas = cliente.get('/equipe/plantas/?todas=1').get_data(as_text=True)
        assert 'data-limite' not in todas and 'Mostrar todas (' not in todas
        assert len(re.findall(r'<tr>', todas[todas.index('<tbody>'):todas.index('</tbody>')])) == len(linhas)
    # os números da situação com ícone e cor (a cor nunca sozinha: ícone e palavra junto)
    assert html.count('class="kpi guia-kpi-') == 3


def test_paineis_do_editor_em_5_grupos_com_icone(cliente):
    html = cliente.get('/equipe/plantas/A07/0').get_data(as_text=True)
    painel = html[html.index('<div class="guia-painel">'):html.index('id="planta-dados"')]
    titulos = re.findall(r'<h2 id="ed-t-[a-z]+"[^>]*>(.*?)</h2>', painel, re.S)
    assert len(titulos) <= 5 and all('<svg' in t for t in titulos), titulos
    for ident in ('ed-avisos', 'ed-lista', 'ed-previa-caixa', 'ed-varias-caixa', 'ed-item-campos', 'data-acao="fechar-item"'):
        assert ident in painel


def test_pagina_do_predio_agrupa_os_andares(cliente):
    html = cliente.get('/equipe/plantas/A07').get_data(as_text=True)
    assert re.search(r'<h2 [^>]*id="t-andares"[^>]*>.*?<svg.*?Andares \(\d+\)</h2>', html, re.S)
    assert '<h3 id="t-andar-0">' in html
