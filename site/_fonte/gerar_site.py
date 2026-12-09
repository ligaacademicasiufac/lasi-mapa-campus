#!/usr/bin/env python3
"""Gera o site estático de demonstração do MVP (páginas HTML na pasta site/).

O conteúdo fica em site/_fonte/conteudo.json. O script junta sozinho:
  - o resumo de custos de custos/resumo.json (bloco "custos") e copia CUSTOS.pdf, a planilha e CUSTOS.md
    para site/arquivos/;
  - a contagem da matriz de CONFORMIDADE.md (bloco "conformidade");
  - páginas completas feitas a partir de arquivos Markdown do MVP (lista "paginas_md").

Uso:
  python site/_fonte/gerar_site.py              gera o site e confere links, arquivos e textos alternativos
  python site/_fonte/gerar_site.py --pdf        também gera custos/CUSTOS.pdf a partir de custos/CUSTOS.md
  python site/_fonte/gerar_site.py --verificar  só confere o site já gerado

Usa só a biblioteca padrão do Python; o --pdf precisa do Playwright com Edge, Chrome ou Chromium.
Os caminhos em conteudo.json são relativos à pasta site/.

Versão 2 (06/12/2026): o site ganhou assets/site.js (sem bibliotecas) e blocos mais visuais.
Tipos de bloco (campo "tipo"):
  hero            abertura com título grande (vira o h1 da página se for o primeiro bloco), "texto" (uma frase),
                  "selos" (lista curta), "botoes" [{rotulo, href}], "imagem"+"alt" ou "video"+"poster", "legenda"
  cartoes         "itens" [{icone, titulo, texto, href, acao}]: grade de cartões; com href o cartão vira link
  numeros         "itens" [{valor, rotulo, nota, icone}]: números que contam até o valor quando aparecem
  passos          "itens" [{titulo, md, imagem, alt, legenda | video, poster}]; "carrossel": true mostra um por vez
  abas            "abas" [{rotulo, md, imagem, alt, legenda}]
  detalhes        "itens" [{titulo, md}]: tópicos que abrem e fecham (para o texto longo não ocupar a tela)
  barras          "itens" [{rotulo, valor, texto}]: gráfico de barras horizontais
  linha_do_tempo  "itens" [{quando, titulo, md}]
  galeria         "itens" [{imagem, alt, legenda}]: clique amplia (setas e Esc)
  sistema_local   "porta", "caminho", "rotulo", "dica": botão para abrir o MVP rodando neste computador
  texto, aviso (tom info|atencao), botoes, video, figura, pre, tabela, downloads
  conformidade    gráfico Antes x Agora da matriz CONFORMIDADE.md, com a tabela recolhida
  custos          cenários em abas, gráfico do primeiro ano, economia, laboratório, software e arquivos
Ícones disponíveis: veja o dicionário ICONES.

Versão 3 (07/12/2026): navegação que ensina. Todo conteudo.json da v2 continua valendo sem mudança. Novidades,
todas opcionais (guia de migração e exemplo completo em LEIAME_V3.md):
  "trilha"        lista de passos [{titulo, icone, paginas: [arquivo.html, ...]}], no máximo 6. Com ela o menu do
                  topo mostra os passos numerados, as páginas de um passo ganham subabas (aria-current), toda página
                  mostra o selo "Passo N de M · <passo>", uma barra fina de progresso sob o topo e, no fim,
                  "← Anterior: <página>" / "Próximo: <página> →" na ordem achatada da trilha. Páginas de
                  "paginas_md" e "glossario.html" podem entrar num passo. Sem "trilha", o menu é o da v2.
  "resumo"        (chave da página) até 3 frases curtas, em texto ou {icone, texto}: caixa "Em 30 segundos" logo
                  abaixo do título (ou do hero). Também existe o bloco de tipo "resumo" ("itens").
  "glossario"     {termo: definição de até 30 palavras}. A primeira ocorrência de cada termo em cada página (fora
                  de títulos, links, botões, código e menu; palavra inteira, sem diferenciar maiúsculas; o texto
                  visível vem antes do que está em <details> fechado) vira um
                  botão que abre a definição (clique, toque ou Enter; Esc fecha e devolve o foco; no computador,
                  também ao parar o mouse). Gera glossario.html (ordem alfabética). "glossario_pagina" opcional:
                  {titulo, subtitulo, sobretitulo, resumo, menu}.
  CSP estrita     nenhum estilo ou script inline no HTML: larguras de gráfico por classe (larg-0 a larg-100).
  tempo de leitura selo "N min de leitura" por página (200 palavras por minuto sobre o texto visível; o que está
                  dentro de <details> fechado não conta).
  "Nesta página"  índice das seções nas páginas com 3 ou mais h2: trilho lateral fixo a partir de 1100 px, com
                  destaque da seção atual (IntersectionObserver, aria-current), e <details> fechado acima do
                  conteúdo em telas menores. Os h2 ganham id (slug único na página).
  voltar ao topo  botão que aparece depois de rolar 1,5 tela.
  "recursos"      {"tempo_leitura": true, "nesta_pagina": true, "voltar_topo": true}: desliga um recurso no site
                  todo; a página aceita "nesta_pagina": false e "tempo_leitura": false.
Blocos novos:
  resumo          "itens" (até 3): a mesma caixa "Em 30 segundos", no ponto em que o bloco estiver
  demo            chamada grande "Ver a demonstração guiada" para http://127.0.0.1:<porta><caminho>?tour=<tour>,
                  com a mesma conferência "no ar / desligado" do sistema_local, "dica" de uma linha e "personas"
                  [{nome, papel, tour, caminho}]: um botão por persona
"""
import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

FONTE = Path(__file__).resolve().parent
SITE = FONTE.parent
MVP = SITE.parent
ACRE = dt.timezone(dt.timedelta(hours=-5))
MARCA = '<!-- gerado por site/_fonte/gerar_site.py -->'

C = {}
ERROS, AVISOS = [], []
_BASE = [SITE]          # pasta de onde saem os links relativos do Markdown que está sendo convertido
_COPIAS = {}            # arquivo de origem (caminho absoluto) -> caminho dentro de site/
_PDF = [False]
PAGINAS = set()         # páginas .html que esta execução vai gerar (links para elas valem antes de existirem)


# ---------------------------------------------------------------- formatação

def esc(t):
    return html.escape('' if t is None else str(t), quote=True)


def _fmt(x, casas):
    return f'{x:,.{casas}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def brl(v):
    if v is None or v == '':
        return '—'
    try:
        return 'R$ ' + _fmt(float(v), 2)
    except (TypeError, ValueError):
        return esc(v)


def numero(v, casas=0):
    if v is None or v == '':
        return '—'
    try:
        return _fmt(float(v), casas)
    except (TypeError, ValueError):
        return esc(v)


def tamanho(n):
    if n >= 1024 * 1024:
        return _fmt(n / 1024 / 1024, 1) + ' MB'
    return _fmt(max(1, round(n / 1024)), 0) + ' KB'


def no_site(rel):
    return (SITE / rel).resolve()


def exige(rel):
    alvo = no_site(rel.split('#', 1)[0].split('?', 1)[0])
    if not alvo.is_file():
        ERROS.append(f'arquivo não encontrado: {rel}')
    return rel


# ---------------------------------------------------------------- Markdown simples

def _href(url):
    """Destino de um link: URL externa, âncora, arquivo copiado para o site, arquivo dentro do site ou None."""
    if re.match(r'^(https?:|mailto:)', url) or url.startswith('#'):
        return url
    if _PDF[0]:
        return None
    caminho, _, frag = url.partition('#')
    caminho = caminho.split('?', 1)[0]
    alvo = (_BASE[0] / caminho).resolve()
    sufixo = '#' + frag if frag else ''
    if str(alvo) in _COPIAS:
        return _COPIAS[str(alvo)] + sufixo
    try:
        rel = alvo.relative_to(SITE)
    except ValueError:
        return None
    if rel.as_posix() in PAGINAS or alvo.is_file():
        return rel.as_posix() + sufixo
    return None


def _link(texto, url):
    destino = _href(html.unescape(url))
    if destino is None:
        return f'<span class="ref">{texto}</span>'
    extra = ' rel="noopener"' if destino.startswith('http') else ''
    return f'<a href="{esc(destino)}"{extra}>{texto}</a>'


def _imagem_md(alt, url):
    destino = _href(html.unescape(url))
    if not destino or destino.startswith(('http', 'mailto')):
        return alt
    return f'<img src="{esc(destino)}" alt="{alt}" loading="lazy">'


def inline(t):
    t = esc(t)
    guardados = []

    def guarda(h):
        guardados.append(h)
        return f'\x00{len(guardados) - 1}\x00'

    t = re.sub(r'`([^`]+)`', lambda m: guarda('<code>' + m.group(1) + '</code>'), t)
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: guarda(_imagem_md(m.group(1), m.group(2))), t)
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: guarda(_link(m.group(1), m.group(2))), t)
    t = re.sub(r'&lt;(https?://\S+?)&gt;', lambda m: guarda(_link(m.group(1), m.group(1))), t)
    t = re.sub(r'(?<![\w/"=])(https?://[^\s<\x00]*[^\s<\x00.,;:!?)\]])',
               lambda m: guarda(_link(m.group(1), m.group(1))), t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])', r'<em>\1</em>', t)
    for _ in range(6):
        if '\x00' not in t:
            break
        t = re.sub(r'\x00(\d+)\x00', lambda m: guardados[int(m.group(1))], t)
    return t


_ITEM = re.compile(r'^(\s*)([-*+]|\d+[.)])\s+(.*)$')
_SEP = re.compile(r'^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$')
_NUM = re.compile(r'^(R\$|US\$|€)?\s*[-−+]?\d[\d.]*(,\d+)?\s*(%|h|x|MB|GB|KB|m²|kWh|ms|meses|mês)?$')


def _celulas(linha):
    s = linha.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|') and not s.endswith('\\|'):
        s = s[:-1]
    return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', s)]


def _classe_num(c):
    return ' class="num"' if _NUM.match(re.sub(r'[*`~]', '', str(c)).strip()) else ''


def _coluna_numerica(linhas, k):
    valores = [str(c[k]).strip() for c in linhas if len(c) > k and str(c[k]).strip() not in ('', '—', '-')]
    return bool(valores) and all(_classe_num(v) for v in valores)


def _tabela(cabecalho, linhas, rotulo='Tabela', classe=''):
    th = ''.join(f'<th scope="col"{" class=" + chr(34) + "num" + chr(34) if k and _coluna_numerica(linhas, k) else ""}>'
                 f'{inline(c)}</th>' for k, c in enumerate(cabecalho))
    trs = []
    for cel in linhas:
        tds = ''.join(f'<td{_classe_num(c)}>{inline(c)}</td>' for c in cel)
        trs.append(f'<tr>{tds}</tr>')
    cls = f' class="{classe}"' if classe else ''
    return (f'<div class="rolagem" role="region" tabindex="0" aria-label="{esc(rotulo)}"><table{cls}>'
            f'<thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>')


def _lista_html(itens):
    partes, pilha = [], []
    for recuo, ordenada, texto in itens:
        tag = 'ol' if ordenada else 'ul'
        if not pilha:
            partes.append(f'<{tag}>')
            pilha.append((recuo, tag))
        elif recuo > pilha[-1][0]:
            partes[-1] = partes[-1][:-len('</li>')]
            partes.append(f'<{tag}>')
            pilha.append((recuo, tag))
        else:
            while len(pilha) > 1 and recuo < pilha[-1][0]:
                partes.append(f'</{pilha.pop()[1]}></li>')
        partes.append(f'<li>{inline(texto)}</li>')
    while pilha:
        tag = pilha.pop()[1]
        partes.append(f'</{tag}>' + ('</li>' if pilha else ''))
    return ''.join(partes)


def md(texto, desloc=1):
    """Markdown simples (títulos, parágrafos, listas, tabelas, citações, código) para HTML."""
    linhas = str(texto or '').replace('\r\n', '\n').split('\n')
    saida, par = [], []
    i, n = 0, len(linhas)

    def fecha():
        if par:
            saida.append('<p>' + inline(' '.join(x.strip() for x in par)) + '</p>')
            par.clear()

    while i < n:
        linha = linhas[i]
        s = linha.strip()
        if s.startswith('```'):
            fecha()
            j, buf = i + 1, []
            while j < n and not linhas[j].strip().startswith('```'):
                buf.append(linhas[j])
                j += 1
            # tabindex: bloco que rola para o lado precisa receber o foco do teclado (axe scrollable-region-focusable).
            saida.append('<pre tabindex="0"><code>' + esc('\n'.join(buf)) + '</code></pre>')
            i = j + 1
            continue
        if not s:
            fecha()
            i += 1
            continue
        m = re.match(r'^(#{1,6})\s+(.*?)\s*#*$', s)
        if m:
            fecha()
            nivel = min(6, len(m.group(1)) + desloc)
            saida.append(f'<h{nivel}>{inline(m.group(2))}</h{nivel}>')
            i += 1
            continue
        if s.startswith('|') and i + 1 < n and _SEP.match(linhas[i + 1]):
            fecha()
            j, corpo = i + 2, []
            while j < n and linhas[j].strip().startswith('|'):
                corpo.append(_celulas(linhas[j]))
                j += 1
            saida.append(_tabela(_celulas(linha), corpo))
            i = j
            continue
        if s.startswith('>'):
            fecha()
            buf = []
            while i < n and linhas[i].strip().startswith('>'):
                buf.append(re.sub(r'^\s*>\s?', '', linhas[i]))
                i += 1
            saida.append('<blockquote>' + md('\n'.join(buf), desloc) + '</blockquote>')
            continue
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', s):
            fecha()
            saida.append('<hr>')
            i += 1
            continue
        if _ITEM.match(linha):
            fecha()
            itens, em_branco = [], False
            while i < n:
                atual = linhas[i]
                m2 = _ITEM.match(atual)
                if m2:
                    itens.append([len(m2.group(1).expandtabs(4)), m2.group(2)[0].isdigit(), m2.group(3)])
                    em_branco = False
                elif not atual.strip():
                    k = i + 1
                    while k < n and not linhas[k].strip():
                        k += 1
                    if k < n and (_ITEM.match(linhas[k]) or linhas[k].startswith(('  ', '\t'))) \
                            and not linhas[k].strip().startswith(('|', '#', '```')):
                        em_branco = True
                    else:
                        break
                elif atual.startswith(('  ', '\t')) or not em_branco:
                    if atual.strip().startswith(('|', '```', '#', '>')):
                        break
                    itens[-1][2] += ' ' + atual.strip()
                    em_branco = False
                else:
                    break
                i += 1
            saida.append(_lista_html(itens))
            continue
        par.append(linha)
        i += 1
    fecha()
    return '\n'.join(saida)


def pagina_md_html(caminho):
    texto = caminho.read_text(encoding='utf-8')
    titulo = caminho.stem
    m = re.search(r'^#\s+(.+?)\s*$', texto, re.M)
    if m:
        titulo = re.sub(r'[*`]', '', m.group(1))
        texto = texto[:m.start()] + texto[m.end():]
    _BASE[0] = caminho.parent
    try:
        corpo = md(texto, 0)
    finally:
        _BASE[0] = SITE
    return corpo, titulo


# ---------------------------------------------------------------- blocos

def _secao(b, corpo, classe=''):
    titulo = f'<h2>{inline(b["titulo"])}</h2>' if b.get('titulo') else ''
    ident = f' id="{esc(b["id"])}"' if b.get('id') else ''
    return f'<section class="bloco {classe}"{ident}>{titulo}{corpo}</section>'


def _intro(b, chave='md'):
    return md(b.get(chave), 2) if b.get(chave) else ''


def _figura(src, alt, legenda=None, preguicoso=True):
    exige(src)
    if not alt:
        AVISOS.append(f'imagem sem texto alternativo: {src}')
    lazy = ' loading="lazy"' if preguicoso else ''
    cap = f'<figcaption>{inline(legenda)}</figcaption>' if legenda else ''
    leg = esc(re.sub(r'[*`]', '', legenda or alt or ''))
    return (f'<figure><a class="ampliar" href="{esc(src)}" data-legenda="{leg}" aria-label="Ampliar: {esc(alt)}">'
            f'<img src="{esc(src)}" alt="{esc(alt)}"{lazy}></a>{cap}</figure>')


def _tamanho_webp(rel):
    """(largura, altura) de uma imagem WebP do site, ou None (3.2: para saber se o vídeo foi gravado em pé)."""
    try:
        d = no_site(rel.split('#', 1)[0].split('?', 1)[0]).read_bytes()[:30]
    except OSError:
        return None
    if len(d) < 30 or d[:4] != b'RIFF' or d[8:12] != b'WEBP':
        return None
    tipo = d[12:16]
    if tipo == b'VP8X':
        return 1 + int.from_bytes(d[24:27], 'little'), 1 + int.from_bytes(d[27:30], 'little')
    if tipo == b'VP8 ':
        return int.from_bytes(d[26:28], 'little') & 0x3FFF, int.from_bytes(d[28:30], 'little') & 0x3FFF
    if tipo == b'VP8L':
        b = int.from_bytes(d[21:25], 'little')
        return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
    return None


def _video(src, legenda=None, poster=None):
    exige(src)
    p = ''
    classe = 'video'
    if poster:
        exige(poster)
        p = f' poster="{esc(poster)}"'
        t = _tamanho_webp(poster) if poster.lower().endswith('.webp') else None
        if t and t[1] > t[0]:
            classe += ' video-em-pe'      # 3.2: gravado no celular; no computador fica estreito e centrado
    tipo = 'video/webm' if src.lower().endswith('.webm') else 'video/mp4'
    cap = f'<figcaption>{inline(legenda)}</figcaption>' if legenda else ''
    # Com pôster, o vídeo só é baixado quando a pessoa aperta o play (evita um pedido abortado e poupa dados).
    pre = 'none' if poster else 'metadata'
    return (f'<figure class="{classe}"><video controls preload="{pre}"{p}><source src="{esc(src)}" type="{tipo}">'
            f'<a href="{esc(src)}">Baixar o vídeo</a></video>{cap}</figure>')


# Ícones de linha (24 x 24, traço), desenhados aqui para o site não depender de nada de fora.
ICONES = {
    'check': '<path d="M20 6 9 17l-5-5"/>',
    'busca': '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    'usuario': '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
    'usuarios': '<circle cx="9" cy="8" r="4"/><path d="M2 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v1"/>'
                '<path d="M16 3.2a4 4 0 0 1 0 7.6M22 21v-1a6 6 0 0 0-4-5.6"/>',
    'mapa': '<path d="M12 22s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/>',
    'calendario': '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    'grafico': '<path d="M3 3v18h18"/><path d="M8 17v-5M13 17V8M18 17v-9"/>',
    'dinheiro': '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/>',
    'escudo': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'livro': '<path d="M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2zM22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7z"/>',
    'predio': '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M12 6h.01M16 6h.01'
              'M8 10h.01M12 10h.01M16 10h.01M8 14h.01M12 14h.01M16 14h.01"/>',
    'relogio': '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    'servidor': '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/>'
                '<path d="M6 6h.01M6 18h.01"/>',
    'arquivo': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8"/>',
    'ferramenta': '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>',
    'raio': '<path d="M13 2 3 14h9l-1 8 10-12h-9z"/>',
    'ia': '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>'
          '<path d="M19 15l.8 1.9 1.9.8-1.9.8L19 20.4l-.8-1.9-1.9-.8 1.9-.8z"/>',
    'qrcode': '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>'
              '<rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM20 14v.01M14 20h.01M17 20h4v-3"/>',
    'cubo': '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>',
    'camera': '<path d="M3 7h4l2-3h6l2 3h4v13H3z"/><circle cx="12" cy="13" r="4"/>',
    'microfone': '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4"/>',
    'olho': '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    'acessibilidade': '<circle cx="12" cy="4.5" r="1.8"/><path d="M5 8.5l7 1.5 7-1.5M12 10v4l-3 6M12 14l3 6"/>',
    'globo': '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>',
    'codigo': '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
    'cadeado': '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    'seta': '<path d="M5 12h14M13 6l6 6-6 6"/>',
    'alerta': '<path d="M12 3 2 21h20z"/><path d="M12 10v5M12 18h.01"/>',
    'mensagem': '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    'estrela': '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2-6.2 3.2L7 14.2 2 9.3l6.9-1z"/>',
    'pasta': '<path d="M3 6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    'sinal': '<path d="M2 20h.01M7 20v-4M12 20v-8M17 20V8M22 4v16"/>',
    'carro': '<path d="M5 17h14M3 17v-4l2-5h14l2 5v4"/><circle cx="7.5" cy="17.5" r="1.5"/><circle cx="16.5" cy="17.5" r="1.5"/>',
    'play': '<polygon points="7 4 20 12 7 20 7 4"/>',
    'topo': '<path d="M12 19V5M5 12l7-7 7 7"/>',
    'mao': '<path d="M9 11V5a2 2 0 0 1 4 0v5M13 10V4a2 2 0 0 1 4 0v7M17 9a2 2 0 0 1 4 0v5a8 8 0 0 1-8 8h-1a8 8 0 0 1-6.6-3.5L3 15'
           'a2 2 0 0 1 3.3-2.2L9 15V11"/>',
    'engrenagem': '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 '
                  '0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 '
                  '1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 '
                  '0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 '
                  '1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 '
                  '1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    'lampada': '<path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.3 1 2.3h6c0-1 .4-1.8 1-2.3A7 7 0 0 0 12 2z"/>',
}


def _icone(nome, classe='ic'):
    caminho = ICONES.get(nome or '')
    if not caminho:
        if nome:
            AVISOS.append(f'ícone desconhecido: {nome} (use um de: {", ".join(sorted(ICONES))})')
        return ''
    return (f'<svg class="{classe}" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{caminho}</svg>')


_NUM_VALOR = re.compile(r'^(?P<pre>[^\d−-]*?)(?P<num>[−-]?\d{1,3}(?:\.\d{3})*(?:,\d+)?|[−-]?\d+(?:,\d+)?)(?P<suf>\D.*)?$')


def _valor_animado(texto, classe='valor'):
    """Número que conta de 0 até o valor quando aparece na tela. Sem JavaScript, mostra o valor final."""
    t = str(texto)
    m = _NUM_VALOR.match(t.strip())
    if not m:
        return f'<p class="{classe}">{esc(t)}</p>'
    bruto = m.group('num').replace('−', '-')
    casas = len(bruto.split(',')[1]) if ',' in bruto else 0
    alvo = float(bruto.replace('.', '').replace(',', '.'))
    return (f'<p class="{classe}" data-alvo="{alvo}" data-casas="{casas}" data-pre="{esc(m.group("pre"))}" '
            f'data-suf="{esc(m.group("suf") or "")}">{esc(t)}</p>')


def b_texto(b):
    return _secao(b, _intro(b))


def b_aviso(b):
    tom = 'atencao' if b.get('tom') == 'atencao' else 'info'
    return f'<aside class="aviso {tom}">{md(b.get("md"), 2)}</aside>'


def b_botoes(b):
    itens = []
    for k, it in enumerate(b['itens']):
        href = it['href']
        if not re.match(r'^(https?:|mailto:|#)', href) and href.split('#', 1)[0] not in PAGINAS:
            exige(href)
        classe = 'botao' if k == 0 else 'botao-sec'
        itens.append(f'<a class="{classe}" href="{esc(href)}">{inline(it["rotulo"])}</a>')
    return f'<div class="botoes">{"".join(itens)}</div>'


def b_numeros(b):
    itens = []
    for it in b['itens']:
        nota = f'<p class="nota">{inline(it["nota"])}</p>' if it.get('nota') else ''
        ic = _icone(it.get('icone'), 'ic numero-ic') if it.get('icone') else ''
        itens.append(f'<div class="numero">{ic}{_valor_animado(it["valor"])}'
                     f'<p class="rotulo">{inline(it["rotulo"])}</p>{nota}</div>')
    return _secao(b, _intro(b) + f'<div class="numeros">{"".join(itens)}</div>')


def b_passos(b):
    """Passos com tela. Com "carrossel": true, o navegador mostra um passo por vez, com botões numerados."""
    itens = []
    for k, it in enumerate(b['itens'], 1):
        if it.get('video'):
            midia = _video(it['video'], it.get('legenda'), it.get('poster'))
        elif it.get('imagem'):
            midia = _figura(it['imagem'], it.get('alt'), it.get('legenda'), preguicoso=k > 1)
        else:
            midia = ''
        lado = f'<div class="passo-midia">{midia}</div>' if midia else ''
        itens.append(f'<li class="passo" data-titulo="{esc(re.sub(r"[*`]", "", it["titulo"]))}">'
                     f'<div class="passo-texto"><p class="passo-n">Passo {k}</p>'
                     f'<h3>{inline(it["titulo"])}</h3>{md(it.get("md"), 3)}</div>{lado}</li>')
    carrossel = ' data-carrossel' if b.get('carrossel') else ''
    return _secao(b, _intro(b) + f'<ol class="passos"{carrossel}>{"".join(itens)}</ol>')


def b_galeria(b):
    itens = ''.join(f'<li>{_figura(it["imagem"], it.get("alt"), it.get("legenda"))}</li>' for it in b['itens'])
    return _secao(b, _intro(b) + f'<ul class="galeria">{itens}</ul>')


def b_video(b):
    return _secao(b, _intro(b) + _video(b['arquivo'], b.get('legenda'), b.get('poster')) + _intro(b, 'descricao_md'))


def b_figura(b):
    return _secao(b, _figura(b['imagem'], b.get('alt'), b.get('legenda'), preguicoso=False) + _intro(b))


def b_pre(b):
    leg = f'<p class="legenda">{inline(b["legenda"])}</p>' if b.get('legenda') else ''
    rotulo = esc(b.get('alt') or b.get('titulo') or 'Diagrama')
    return _secao(b, f'<pre class="diagrama" role="img" aria-label="{rotulo}" tabindex="0">{esc(b["texto"])}</pre>{leg}'
                     + _intro(b))


def b_tabela(b):
    corpo = _tabela(b['colunas'], [[('' if c is None else str(c)) for c in linha] for linha in b['linhas']],
                    rotulo=b.get('titulo') or 'Tabela')
    return _secao(b, _intro(b) + corpo + _intro(b, 'nota_md'))


def b_downloads(b):
    itens = []
    for it in b['itens']:
        exige(it['arquivo'])
        alvo = no_site(it['arquivo'])
        tam = f' <span class="tam">({tamanho(alvo.stat().st_size)})</span>' if alvo.is_file() else ''
        desc = f'<p>{inline(it["descricao"])}</p>' if it.get('descricao') else ''
        itens.append(f'<li><a href="{esc(it["arquivo"])}">{inline(it["rotulo"])}</a>{tam}{desc}</li>')
    return _secao(b, _intro(b) + f'<ul class="downloads">{"".join(itens)}</ul>')


_STATUS = ['Atende', 'Atende (por importação)', 'Atende em parte', 'Não atende', 'Tarefa de pessoas',
           'Depende de terceiro']


def _status(c):
    t = re.sub(r'[*`_]', '', c or '').strip().lower()
    if not t or t in ('—', '-', '–', 'n/a', 'na', 'novo', '(novo)'):
        return None
    if t.startswith('atende') and 'importa' in t:
        return 'Atende (por importação)'
    if t.startswith(('atende em parte', 'em parte', 'parcial')):
        return 'Atende em parte'
    if t.startswith(('não atende', 'nao atende')):
        return 'Não atende'
    if t.startswith('atende'):
        return 'Atende'
    if t.startswith('tarefa'):
        return 'Tarefa de pessoas'
    if t.startswith('depende'):
        return 'Depende de terceiro'
    return 'Outro'


def contar_conformidade(caminho):
    """Conta as linhas das tabelas que têm colunas Antes e Agora com situações reconhecidas."""
    linhas = caminho.read_text(encoding='utf-8').splitlines()
    antes, agora, total = {}, {}, 0
    i, n = 0, len(linhas)
    while i < n:
        if linhas[i].strip().startswith('|') and i + 1 < n and _SEP.match(linhas[i + 1]):
            cab = [re.sub(r'[*`]', '', c).strip().lower() for c in _celulas(linhas[i])]
            j, corpo = i + 2, []
            while j < n and linhas[j].strip().startswith('|'):
                corpo.append(_celulas(linhas[j]))
                j += 1
            if 'antes' in cab and 'agora' in cab:
                ia, ig = cab.index('antes'), cab.index('agora')
                validas = [c for c in corpo if len(c) > max(ia, ig)]
                ok = [c for c in validas if _status(c[ig]) not in (None, 'Outro')]
                if validas and len(ok) * 2 >= len(validas):
                    for c in validas:
                        total += 1
                        for cont, valor in ((antes, c[ia]), (agora, c[ig])):
                            s = _status(valor)
                            if s:
                                cont[s] = cont.get(s, 0) + 1
            i = j
            continue
        i += 1
    return total, antes, agora


def b_conformidade(b):
    caminho = no_site(b.get('arquivo', '../CONFORMIDADE.md'))
    if not caminho.is_file():
        ERROS.append(f'matriz de conformidade não encontrada: {caminho}')
        return ''
    total, antes, agora = contar_conformidade(caminho)
    if not total:
        ERROS.append('nenhuma tabela com colunas Antes e Agora em ' + caminho.name)
    nomes = _STATUS + sorted((set(antes) | set(agora)) - set(_STATUS))
    trs = ''.join(f'<tr><th scope="row">{esc(s)}</th><td class="num">{antes.get(s, 0)}</td>'
                  f'<td class="num">{agora.get(s, 0)}</td></tr>' for s in nomes if antes.get(s) or agora.get(s))
    sem = total - sum(antes.values())
    extra = (f'<tr><th scope="row">Requisito incluído nesta revisão (sem situação antes)</th>'
             f'<td class="num">{sem}</td><td class="num">—</td></tr>') if sem else ''
    tabela = (f'<div class="rolagem" role="region" tabindex="0" aria-label="Situação dos requisitos"><table>'
              f'<thead><tr><th scope="col">Situação</th><th scope="col" class="num">Antes</th>'
              f'<th scope="col" class="num">Agora</th></tr></thead><tbody>{trs}{extra}'
              f'<tr class="total"><th scope="row">Requisitos na matriz</th><td class="num">{total}</td>'
              f'<td class="num">{total}</td></tr></tbody></table></div>')
    cores = {'Atende': 'st-atende', 'Atende (por importação)': 'st-importacao', 'Atende em parte': 'st-parte',
             'Não atende': 'st-nao', 'Tarefa de pessoas': 'st-tarefa', 'Depende de terceiro': 'st-terceiro'}
    presentes = [s for s in nomes if antes.get(s) or agora.get(s)]

    def pilha(rotulo, cont):
        com = [s for s in presentes if cont.get(s)]
        pcts = _porcentagens_inteiras([cont[s] for s in com])
        # largura por classe (larg-N), não por style="": a CSP estrita (style-src 'self') bloqueia estilo inline
        partes = ''.join(f'<span class="{cores.get(s, "st-outro")} larg-{p}" title="{esc(s)}: {cont.get(s, 0)}"></span>'
                         for s, p in zip(com, pcts))
        texto = ', '.join(f'{cont.get(s, 0)} {s.lower()}' for s in presentes if cont.get(s))
        return (f'<div class="linha-pilha"><span>{rotulo}</span><div class="pilha" role="img" '
                f'aria-label="{rotulo}: {esc(texto)}">{partes}</div></div>')

    legenda = ''.join(f'<li><i class="{cores.get(s, "st-outro")}"></i>{esc(s)}: {antes.get(s, 0)} → '
                      f'<strong>{agora.get(s, 0)}</strong></li>' for s in presentes)
    grafico = (f'<div class="pilhas">{pilha("Antes", antes)}{pilha("Agora", agora)}</div>'
               f'<ul class="legenda-pilha">{legenda}</ul>')
    corpo = (_intro(b) + grafico + f'<details class="mais"><summary><span>Ver a tabela ({total} requisitos)</span></summary>'
             f'<div class="mais-corpo">{tabela}</div></details>' + _intro(b, 'nota_md'))
    return _secao(b, corpo)


def _resumo_custos(rel='../custos/resumo.json'):
    caminho = no_site(rel)
    if not caminho.is_file():
        return None, caminho
    return json.loads(caminho.read_text(encoding='utf-8')), caminho


def _copiar_arquivos_custos():
    r, caminho = _resumo_custos()
    if r is None:
        return
    for chave in ('pdf', 'xlsx', 'md'):
        nome = (r.get('arquivos') or {}).get(chave)
        if not nome:
            continue
        origem = (caminho.parent / nome).resolve()
        if not origem.is_file():
            ERROS.append(f'arquivo de custos não encontrado: custos/{nome}')
            continue
        destino = SITE / 'arquivos' / origem.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, destino)
        _COPIAS[str(origem)] = 'arquivos/' + origem.name


def _cen_desc(texto):
    """3.4 (vinda do 3.1, rodada 6, 09/12/2026): a descrição do cenário com mais de LIMITE_PARAGRAFO palavras vai para
    um "Ver detalhes" fechado (regra dos parágrafos visíveis da 3.3); a curta continua à vista."""
    if len([w for w in str(texto).split() if any(ch.isalnum() for ch in w)]) <= LIMITE_PARAGRAFO:
        return f'<p class="cen-desc">{inline(texto)}</p>'
    return ('<details class="mais"><summary><span>O que entra neste cenário</span></summary>'
            f'<div class="mais-corpo"><p class="cen-desc">{inline(texto)}</p></div></details>')
def b_custos(b):
    r, caminho = _resumo_custos(b.get('arquivo', '../custos/resumo.json'))
    if r is None:
        ERROS.append(f'resumo de custos não encontrado: {caminho}')
        return ''
    cen = r.get('cenarios') or []
    for c in cen:
        for chave in ('id', 'nome', 'implantacao', 'mensal', 'anual', 'primeiro_ano'):
            if chave not in c:
                ERROS.append(f'resumo.json: cenário {c.get("id")} sem "{chave}"')
    cab = '<th scope="col">Item</th>' + ''.join(f'<th scope="col" class="num">{esc(c.get("nome"))}</th>' for c in cen)

    def linha(rotulo, chave, fmt=brl, classe=''):
        tds = ''.join(f'<td class="num">{fmt(c.get(chave))}</td>' for c in cen)
        return f'<tr{classe}><th scope="row">{rotulo}</th>{tds}</tr>'

    trs = [linha('Implantação (uma vez)', 'implantacao'), linha('Custo por mês', 'mensal'),
           linha('Custo por ano', 'anual'), linha('Bolsas por ano (já incluídas no custo por ano)', 'bolsas_ano'),
           linha('Número de bolsistas', 'bolsistas', numero),
           linha('Total do primeiro ano', 'primeiro_ano', classe=' class="total"')]
    for ex in r.get('linhas_extras') or []:
        tds = ''.join(f'<td class="num">{brl((ex.get("valores") or {}).get(c.get("id")))}</td>' for c in cen)
        trs.append(f'<tr><th scope="row">{inline(ex.get("rotulo"))}</th>{tds}</tr>')
    desc = ''.join(f'<li><strong>{esc(c.get("nome"))}:</strong> {inline(c.get("descricao", ""))}</li>' for c in cen)
    ref = f'<p class="nota">{inline(r["referencia_precos"])}</p>' if r.get('referencia_precos') else ''
    tabela = ('<div class="rolagem" role="region" tabindex="0" aria-label="Custos por cenário">'
              f'<table class="cenarios"><thead><tr>{cab}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
              f'<ul>{desc}</ul>')

    # Um cenário por aba (abre no Recomendado), com os números principais e um gráfico do primeiro ano.
    padrao = next((k for k, c in enumerate(cen) if c.get('id') == 'recomendado'), 0)
    tabs, paineis = [], []
    for k, c in enumerate(cen):
        cid = re.sub(r'[^a-z0-9_-]', '', str(c.get('id') or k).lower()) or str(k)
        sel = 'true' if k == padrao else 'false'
        marca = ' data-padrao="1"' if k == padrao else ''
        tabs.append(f'<button type="button" role="tab" id="aba-cen-{cid}" aria-controls="painel-cen-{cid}" '
                    f'aria-selected="{sel}"{marca}>{esc(c.get("nome"))}</button>')
        kpis = [('Primeiro ano', brl(c.get('primeiro_ano')), 'calendario'), ('Por mês', brl(c.get('mensal')), 'relogio'),
                ('Implantação', brl(c.get('implantacao')), 'ferramenta'),
                ('Bolsistas', numero(c.get('bolsistas')), 'usuarios')]
        cards = ''.join(f'<div class="numero">{_icone(ic, "ic numero-ic")}{_valor_animado(v)}'
                        f'<p class="rotulo">{rot}</p></div>' for rot, v, ic in kpis)
        extras = ''.join(f'<li>{inline(ex.get("rotulo"))}: <strong>{brl((ex.get("valores") or {}).get(c.get("id")))}'
                         f'</strong></li>' for ex in r.get('linhas_extras') or [])
        extras = f'<ul class="cen-extras">{extras}</ul>' if extras else ''
        paineis.append(f'<div role="tabpanel" class="painel" id="painel-cen-{cid}" aria-labelledby="aba-cen-{cid}">'
                       f'<h3 class="painel-titulo">{esc(c.get("nome"))}</h3>'
                       f'{_cen_desc(c.get("descricao", ""))}'
                       f'<div class="numeros">{cards}</div>{extras}</div>')
    abas = (f'<div class="abas" data-abas><div role="tablist" aria-label="Cenários de custo">{"".join(tabs)}</div>'
            f'{"".join(paineis)}</div>')
    grafico = _barras_html([(c.get('nome'), float(c.get('primeiro_ano') or 0), brl(c.get('primeiro_ano'))) for c in cen],
                           'Total do primeiro ano por cenário')
    partes = [_secao({'titulo': b.get('titulo', 'Quanto custa')},
                     _intro(b) + abas + '<h3>Primeiro ano, lado a lado</h3>' + grafico + ref
                     + f'<details class="mais"><summary><span>Ver a tabela completa</span></summary><div class="mais-corpo">{tabela}'
                     f'</div></details>')]

    # Laboratório, economia, valor do software e financiamento: um número em destaque e o detalhe recolhido.
    lab, eco, sw, fin = r.get('laboratorio'), r.get('economia'), r.get('software'), r.get('financiamento')
    destaques, dets = [], []
    if eco:
        destaques.append(('Economia por ano', brl(eco.get('total_ano')), 'dinheiro'))
        linhas = [[it.get('item', ''), brl(it.get('valor_ano')), it.get('como', '')] for it in eco.get('itens') or []]
        dets.append(('Quanto economiza', brl(eco.get('total_ano')) + ' por ano',
                     _tabela(['O que deixa de ser gasto', 'Por ano', 'Como foi calculado'], linhas, 'Economia')
                     + _intro({'md': eco.get('nota')})))
    if lab:
        destaques.append((lab.get('titulo_curto') or 'Montar o laboratório', brl(lab.get('total')), 'predio'))
        linhas = [[it.get('item', ''), brl(it.get('valor')), it.get('fonte', '')] for it in lab.get('itens') or []]
        mensal = (f' · depois de pronto: {brl(lab.get("mensal"))} por mês' if lab.get('mensal') is not None else '')
        dets.append((lab.get('titulo') or 'Se fosse preciso montar o laboratório', brl(lab.get('total')) + mensal,
                     _intro({'md': lab.get('descricao')}) + _tabela(['Item', 'Valor', 'Fonte'], linhas, 'Laboratório')
                     + _intro({'md': lab.get('nota')})))
    if sw:
        faixa = f'{_mi(sw.get("valor_min"))} a {_mi(sw.get("valor_max"))}'
        destaques.append(('Valor do software, se contratado', faixa, 'codigo'))
        texto = (f'O código do MVP tem {numero(sw.get("sloc"))} linhas (sem testes e sem bibliotecas de terceiros). '
                 f'Pelo modelo COCOMO II, com fatores nominais, fazer o mesmo do zero levaria cerca de '
                 f'{numero(sw.get("pessoas_mes"), 1)} pessoas-mês em {numero(sw.get("prazo_meses"), 1)} meses e '
                 f'custaria entre {brl(sw.get("valor_min"))} e {brl(sw.get("valor_max"))}.')
        dets.append(('Quanto valeria contratar este software', faixa,
                     f'<p>{esc(texto)}</p>' + _intro({'md': sw.get('metodo')})))
    if fin:
        linhas = [[f.get('necessidade', ''), f.get('fonte', ''), f.get('situacao', '')] for f in fin]
        dets.append(('De onde pode vir o dinheiro', f'{len(fin)} fontes',
                     _tabela(['Necessidade', 'Fonte', 'Situação'], linhas, 'Fontes de recursos')))
    if destaques or dets:
        cards = ''.join(f'<div class="numero">{_icone(ic, "ic numero-ic")}<p class="valor valor-p">{esc(v)}</p>'
                        f'<p class="rotulo">{esc(rot)}</p></div>' for rot, v, ic in destaques)
        corpo = (f'<div class="numeros">{cards}</div>' if cards else '') + ''.join(
            f'<details class="mais"><summary><span>{esc(t)}</span><span class="resumo-valor">{esc(v)}</span></summary>'
            f'<div class="mais-corpo">{c}</div></details>' for t, v, c in dets)
        partes.append(_secao({'titulo': 'Economia, laboratório e financiamento'}, corpo))

    links = []
    rotulos = {'pdf': ('Documento de custos', 'PDF para ler e imprimir', 'arquivo'),
               'xlsx': ('Planilha com fórmulas', 'Excel: mude uma premissa e tudo recalcula', 'grafico'),
               'md': ('Documento em texto', 'Markdown, o mesmo conteúdo do PDF', 'livro')}
    for chave in ('pdf', 'xlsx', 'md'):
        nome = (r.get('arquivos') or {}).get(chave)
        origem = (caminho.parent / nome).resolve() if nome else None
        if origem is not None and str(origem) in _COPIAS:
            rel = _COPIAS[str(origem)]
            tit, sub, ic = rotulos[chave]
            links.append(f'<a class="cartao" href="{esc(rel)}">{_icone(ic)}<h3>{tit}</h3>'
                         f'<p>{sub} · {tamanho((SITE / rel).stat().st_size)}</p>'
                         f'<span class="mais-link">Baixar {_icone("seta", "ic ic-p")}</span></a>')
    if links:
        partes.append(_secao({'titulo': 'Arquivos'}, f'<div class="cartoes">{"".join(links)}</div>'))
    return ''.join(partes)


def _mi(v):
    try:
        return 'R$ ' + _fmt(float(v) / 1e6, 2) + ' mi'
    except (TypeError, ValueError):
        return '—'


def _porcentagens_inteiras(valores):
    """Porcentagens inteiras que somam exatamente 100 (maiores restos), para as classes larg-0 a larg-100."""
    soma = sum(valores)
    if not valores or soma <= 0:
        return [0] * len(valores)
    brutas = [v / soma * 100 for v in valores]
    inteiras = [int(b) for b in brutas]
    for k in sorted(range(len(brutas)), key=lambda k: brutas[k] - inteiras[k], reverse=True)[:100 - sum(inteiras)]:
        inteiras[k] += 1
    return inteiras


def _barras_html(itens, rotulo='Gráfico de barras'):
    """itens: lista de (rótulo, valor numérico, texto do valor). Barras proporcionais ao maior valor."""
    vals = [v for _, v, _ in itens if isinstance(v, (int, float))]
    maximo = max(vals) if vals and max(vals) > 0 else 1
    lis = []
    for rot, v, txt in itens:
        pct = max(0.0, (v or 0) / maximo * 100) if isinstance(v, (int, float)) else 0.0
        larg = min(100, max(1, round(pct))) if pct > 0 else 0     # classe larg-N define --v (CSP estrita: sem style="")
        lis.append(f'<li><span class="rotulo-barra">{inline(rot)}</span><span class="barra" aria-hidden="true">'
                   f'<span class="larg-{larg}"></span></span><span class="valor-barra">{esc(txt)}</span></li>')
    return f'<ul class="barras" aria-label="{esc(rotulo)}">{"".join(lis)}</ul>'


def b_hero(b):
    """Abertura da página: título grande, uma frase, selos, botões e uma tela ou vídeo ao lado."""
    titulo = b.get('titulo') or b.get('_titulo_pagina') or ''
    sobre = f'<p class="sobretitulo">{inline(b["sobretitulo"])}</p>' if b.get('sobretitulo') else ''
    texto = f'<p class="hero-texto">{inline(b["texto"])}</p>' if b.get('texto') else ''
    selos = ''.join(f'<li>{inline(s)}</li>' for s in b.get('selos') or [])
    selos = f'<ul class="selos">{selos}</ul>' if selos else ''
    botoes = b_botoes({'itens': b['botoes']}) if b.get('botoes') else ''
    if b.get('video'):
        midia = _video(b['video'], b.get('legenda'), b.get('poster'))
    elif b.get('imagem'):
        midia = _figura(b['imagem'], b.get('alt'), b.get('legenda'), preguicoso=False)
    else:
        midia = ''
    lado = f'<div class="hero-midia">{midia}</div>' if midia else ''
    classe = 'hero' if midia else 'hero sem-midia'
    return (f'<section class="{classe}"><div class="hero-corpo">{sobre}<h1>{inline(titulo)}</h1>{texto}{selos}'
            f'{botoes}</div>{lado}</section>')


TONS = ('roxo', 'verde', 'azul', 'ambar', 'rosa', 'cinza')


def b_cartoes(b):
    """Grade de cartões com ícone, título curto, uma frase e, se houver, um link.
    3.3: "cor" (roxo, verde, azul, ambar, rosa, cinza) pinta o ícone e a borda de cima; "valor" mostra um número ou
    selo curto em destaque; "detalhes" (Markdown) fica num "Ver detalhes" fechado dentro do cartão."""
    itens = []
    for it in b['itens']:
        tom = it.get('cor') or ''
        if tom and tom not in TONS:
            AVISOS.append(f'cartão "{it.get("titulo", "")}": cor desconhecida "{tom}" (use {", ".join(TONS)})')
            tom = ''
        cls = 'cartao' + (f' tom-{tom}' if tom else '')
        ic = _icone(it.get('icone'))
        val = (f'<p class="cartao-valor">{esc(str(it["valor"]))}</p>'
               if it.get('valor') not in (None, '') else '')
        h = f'<h3>{esc(it["titulo"])}</h3>'
        p = f'<p>{esc(it["texto"])}</p>' if it.get('texto') else ''
        det = ''
        if it.get('detalhes'):
            det = (f'<details class="cartao-mais"><summary>{esc(it.get("rotulo_detalhes") or "Ver detalhes")}'
                   f'</summary>{md(it["detalhes"])}</details>')
        href = it.get('href')
        if href:
            if not re.match(r'^(https?:|mailto:|#)', href) and href.split('#', 1)[0] not in PAGINAS:
                exige(href)
            mais = f'{esc(it.get("acao") or "Ver")} {_icone("seta", "ic ic-p")}'
            if det:
                itens.append(f'<div class="{cls}">{ic}{val}{h}{p}{det}'
                             f'<a class="mais-link" href="{esc(href)}">{mais}</a></div>')
            else:
                itens.append(f'<a class="{cls}" href="{esc(href)}">{ic}{val}{h}{p}'
                             f'<span class="mais-link">{mais}</span></a>')
        else:
            itens.append(f'<div class="{cls}">{ic}{val}{h}{p}{det}</div>')
    return _secao(b, _intro(b) + f'<div class="cartoes">{"".join(itens)}</div>')


_RE_DET_INTERNO = re.compile(r'<details\b(?:(?!<details\b).)*?</details>', re.S)
_RE_PAR = re.compile(r'<p\b[^>]*>(.*?)</p>', re.S)
_RE_TAG = re.compile(r'<[^>]+>')
LIMITE_PARAGRAFO = 30


def _avisar_paragrafos(arq, corpo_html):
    """3.3: avisa cada parágrafo visível (fora de <details>) com mais de 30 palavras numa página de blocos."""
    sem = corpo_html
    while True:
        novo = _RE_DET_INTERNO.sub('', sem)
        if novo == sem:
            break
        sem = novo
    for m in _RE_PAR.finditer(sem):
        texto = html.unescape(_RE_TAG.sub(' ', m.group(1)))
        palavras = [w for w in texto.split() if any(c.isalnum() for c in w)]
        if len(palavras) > LIMITE_PARAGRAFO:
            AVISOS.append(f'{arq}: parágrafo visível com {len(palavras)} palavras (passe para cartões ou '
                          f'"Ver detalhes"): {" ".join(palavras[:8])}...')


_N_ABAS = [0]


def b_abas(b):
    """Abas: cada uma com texto curto e, se quiser, uma tela. Sem JavaScript, tudo aparece em sequência."""
    _N_ABAS[0] += 1
    g = _N_ABAS[0]
    tabs, paineis = [], []
    for k, a in enumerate(b['abas']):
        tid, pid = f'aba-{g}-{k}', f'painel-{g}-{k}'
        sel = 'true' if k == 0 else 'false'
        tabs.append(f'<button type="button" role="tab" id="{tid}" aria-controls="{pid}" aria-selected="{sel}">'
                    f'{esc(a["rotulo"])}</button>')
        midia = _figura(a['imagem'], a.get('alt'), a.get('legenda')) if a.get('imagem') else ''
        classe = 'painel com-midia' if midia else 'painel'
        corpo = f'<div class="painel-texto">{md(a.get("md"), 3)}</div>' + (f'<div>{midia}</div>' if midia else '')
        paineis.append(f'<div role="tabpanel" class="{classe}" id="{pid}" aria-labelledby="{tid}">'
                       f'<h3 class="painel-titulo">{esc(a["rotulo"])}</h3>{corpo}</div>')
    rotulo = esc(b.get('titulo') or 'Abas')
    return _secao(b, _intro(b) + f'<div class="abas" data-abas><div role="tablist" aria-label="{rotulo}">'
                     f'{"".join(tabs)}</div>{"".join(paineis)}</div>')


def b_detalhes(b):
    """Perguntas ou tópicos que abrem e fecham (o texto longo fica recolhido)."""
    itens = ''.join(f'<details class="mais"><summary><span>{inline(it["titulo"])}</span></summary>'
                    f'<div class="mais-corpo">{md(it.get("md"), 3)}</div></details>' for it in b['itens'])
    return _secao(b, _intro(b) + itens)


def b_barras(b):
    itens = [(it['rotulo'], float(it['valor']), it.get('texto') or numero(it['valor'])) for it in b['itens']]
    return _secao(b, _intro(b) + _barras_html(itens, b.get('titulo') or 'Gráfico') + _intro(b, 'nota_md'))


def b_linha_do_tempo(b):
    lis = ''.join(f'<li><p class="quando">{esc(it.get("quando", ""))}</p><h3>{inline(it["titulo"])}</h3>'
                  f'{md(it.get("md"), 3)}</li>' for it in b['itens'])
    return _secao(b, _intro(b) + f'<ol class="tempo">{lis}</ol>')


def b_sistema_local(b):
    """Botão para abrir o MVP que roda no próprio computador; o navegador confere se ele está no ar."""
    porta = int(b.get('porta') or 0)
    url = f'http://127.0.0.1:{porta}{b.get("caminho") or "/"}'
    dica = b.get('dica') or 'Funciona quando o sistema está rodando neste computador (iniciar.bat na pasta do projeto).'
    return _secao(b, f'<div class="sistema-local" data-sondar="http://127.0.0.1:{porta}/saude"><div>'
                     f'<p class="sl-estado">Sistema no computador, porta {porta}</p><p class="nota">{inline(dica)}</p>'
                     f'</div><a class="botao" href="{esc(url)}">{esc(b.get("rotulo") or "Abrir o sistema")}</a></div>'
                     + _intro(b))


def _resumo_html(itens, onde=''):
    """Caixa "Em 30 segundos": até 3 frases curtas, cada uma com um ícone (padrão: check)."""
    itens = list(itens or [])
    if len(itens) > 3:
        AVISOS.append(f'{onde}: o resumo tem {len(itens)} frases; use no máximo 3')
    lis = []
    for it in itens:
        if isinstance(it, dict):
            texto, icone = it.get('texto', ''), it.get('icone') or 'check'
        else:
            texto, icone = str(it), 'check'
        if len(re.findall(r'\w+', texto)) > 25:
            AVISOS.append(f'{onde}: frase do resumo com mais de 25 palavras: {texto[:40]}...')
        lis.append(f'<li>{_icone(icone)}<span>{inline(texto)}</span></li>')
    if not lis:
        return ''
    return (f'<aside class="resumo" aria-label="Em 30 segundos"><p class="resumo-titulo" aria-hidden="true">Em 30 segundos'
            f'</p><ul>{"".join(lis)}</ul></aside>')


def b_resumo(b):
    return _resumo_html(b.get('itens'), 'bloco resumo')


def b_demo(b):
    """Chamada para a demonstração guiada no MVP rodando neste computador, com um botão por persona."""
    from urllib.parse import quote
    porta = int(b.get('porta') or 0)
    if not porta:
        ERROS.append('bloco demo sem "porta"')
    base = f'http://127.0.0.1:{porta}'

    def url(caminho, tour):
        caminho = caminho or '/'
        if not caminho.startswith('/'):
            caminho = '/' + caminho
        sep = '&' if '?' in caminho else '?'
        return f'{base}{caminho}{sep}tour={quote(str(tour))}' if tour else f'{base}{caminho}'

    principal = url(b.get('caminho'), b.get('tour') or 'geral')
    dica = b.get('dica') or 'Abre o sistema rodando neste computador (demonstrar.bat na pasta do projeto) e começa o tour.'
    personas = []
    for p in b.get('personas') or []:
        if not p.get('nome') or not p.get('tour'):
            ERROS.append('bloco demo: cada persona precisa de "nome" e "tour"')
            continue
        papel = f'<span class="dp-papel">{inline(p["papel"])}</span>' if p.get('papel') else ''
        personas.append(f'<li><a class="persona-bt" href="{esc(url(p.get("caminho"), p["tour"]))}">'
                        f'{_icone(p.get("icone") or "usuario")}<span class="dp-nome">{esc(p["nome"])}</span>{papel}'
                        f'<span class="dp-acao">Começar o tour como {esc(p["nome"])} '
                        f'{_icone("seta", "ic ic-p")}</span></a></li>')
    lista = ''
    if personas:
        lista = (f'<p class="demo-quem">{esc(b.get("rotulo_personas") or "Ou escolha quem você quer ser:")}</p>'
                 f'<ul class="demo-personas">{"".join(personas)}</ul>')
    corpo = (f'<div class="demo" data-sondar="{base}/saude"><div class="demo-topo"><div>'
             f'<p class="sl-estado">Demonstração no computador, porta {porta}</p><p class="nota">{inline(dica)}</p></div>'
             f'<a class="botao botao-grande" href="{esc(principal)}">{_icone("play")}'
             f'{esc(b.get("rotulo") or "Ver a demonstração guiada")}</a></div>{lista}</div>')
    return _secao(dict(b, titulo=b.get('titulo', 'Experimente')), _intro(b) + corpo)


BLOCOS = {'texto': b_texto, 'aviso': b_aviso, 'botoes': b_botoes, 'numeros': b_numeros, 'passos': b_passos,
          'galeria': b_galeria, 'video': b_video, 'figura': b_figura, 'pre': b_pre, 'tabela': b_tabela,
          'downloads': b_downloads, 'conformidade': b_conformidade, 'custos': b_custos,
          'hero': b_hero, 'cartoes': b_cartoes, 'abas': b_abas, 'detalhes': b_detalhes, 'barras': b_barras,
          'linha_do_tempo': b_linha_do_tempo, 'sistema_local': b_sistema_local, 'resumo': b_resumo, 'demo': b_demo}


# ---------------------------------------------------------------- v3: glossário, índice, tempo de leitura, trilha

_VAZIOS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
_TOKEN = re.compile(r'(<!--.*?-->|<[^>]+>)', re.S)
_SEM_GLOSSARIO = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'a', 'button', 'code', 'pre', 'kbd', 'samp', 'nav', 'summary',
                  'script', 'style', 'svg', 'label', 'select', 'option', 'textarea', 'title', 'dt'}


def _partes(h):
    """Percorre o HTML gerado (bem formado) e devolve (é_tag, trecho, pilha de (nome, tag de abertura))."""
    pilha = []
    for parte in _TOKEN.split(h):
        if not parte:
            continue
        if parte.startswith('<'):
            m = re.match(r'<(/?)([a-zA-Z][\w-]*)', parte)
            if m:
                nome = m.group(2).lower()
                if m.group(1):
                    if any(n == nome for n, _ in pilha):
                        while pilha and pilha.pop()[0] != nome:
                            pass
                    yield True, parte, pilha
                    continue
                yield True, parte, pilha
                if nome not in _VAZIOS and not parte.endswith('/>'):
                    pilha.append((nome, parte))
                continue
            yield True, parte, pilha
        else:
            yield False, parte, pilha


def _slug(t):
    import unicodedata
    s = unicodedata.normalize('NFKD', str(t)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'secao'


def _ordem_alfabetica(t):
    import unicodedata
    return unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().casefold()


def _pula_glossario(pilha):
    # sl-estado e data-alvo: o site.js troca o texto desses elementos (estado "no ar" e números que contam), e o
    # botão do termo sumiria junto.
    for nome, tag in pilha:
        if nome in _SEM_GLOSSARIO or 'sem-glossario' in tag or 'class="termo' in tag or 'sobretitulo' in tag \
                or 'resumo-titulo' in tag or 'sl-estado' in tag or 'data-alvo=' in tag:
            return True
    return False


def _em_details_fechado(pilha):
    return any(nm == 'details' and not re.search(r'\sopen[\s>=]', tag) for nm, tag in pilha)


def aplicar_glossario(h, glossario, pagina_glossario=None):
    """Transforma a primeira ocorrência de cada termo (por página) num botão que abre a definição.

    A ocorrência visível tem prioridade: o texto dentro de <details> fechado só ganha o botão quando o termo não
    aparece fora dele (senão o leitor veria o termo sem explicação e o botão ficaria escondido no tópico fechado).
    """
    if not glossario:
        return h
    termos = sorted(glossario, key=len, reverse=True)
    mapa = {esc(t).casefold(): t for t in termos}
    padrao = re.compile(r'(?<!\w)(' + '|'.join(re.escape(esc(t)) for t in termos) + r')(?!\w)', re.I)
    usados = set()

    def troca(m):
        t = mapa.get(m.group(1).casefold())
        if t is None or t in usados:
            return m.group(0)
        usados.add(t)
        destino = f' data-pagina="{esc(pagina_glossario)}#termo-{_slug(t)}"' if pagina_glossario else ''
        return (f'<button type="button" class="termo" data-termo="{esc(t)}" data-def="{esc(glossario[t])}"'
                f'{destino}>{m.group(1)}</button>')

    for so_fechado in (False, True):        # 1ª passada: texto visível; 2ª: o que sobrou, dentro de <details> fechado
        saida = []
        for eh_tag, parte, pilha in _partes(h):
            if eh_tag or len(usados) == len(termos) or _pula_glossario(pilha) \
                    or _em_details_fechado(pilha) != so_fechado:
                saida.append(parte)
                continue
            saida.append(padrao.sub(troca, parte))
        h = ''.join(saida)
    return h


def palavras_visiveis(h):
    """Conta as palavras do texto visível (fora de script, svg e do corpo de <details> fechado)."""
    n = 0
    for eh_tag, parte, pilha in _partes(h):
        if eh_tag:
            continue
        nomes = [nm for nm, _ in pilha]
        if any(nm in ('script', 'style', 'svg', 'template') for nm in nomes):
            continue
        fechado = any(nm == 'details' and not re.search(r'\sopen[\s>=]', tag) for nm, tag in pilha)
        if fechado and 'summary' not in nomes:
            continue
        n += len(re.findall(r'\w+', html.unescape(parte)))
    return n


def ids_dos_titulos(h):
    """Dá um id (slug único na página) a cada h2 e devolve o HTML e a lista [(id, texto)]."""
    existentes = set(re.findall(r'\bid="([^"]+)"', h))
    titulos = []

    def troca(m):
        attrs, corpo = m.group(1), m.group(2)
        mid = re.search(r'\bid="([^"]+)"', attrs)
        texto = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', corpo))).strip()
        if mid:
            ident = mid.group(1)
        else:
            base = _slug(texto)
            ident, k = base, 2
            while ident in existentes:
                ident, k = f'{base}-{k}', k + 1
            existentes.add(ident)
            attrs += f' id="{ident}"'
        titulos.append((ident, texto))
        return f'<h2{attrs}>{corpo}</h2>'
    h = re.sub(r'<h2([^>]*)>(.*?)</h2>', troca, h, flags=re.S)
    return h, titulos


def _indice_html(titulos):
    lis = ''.join(f'<li><a href="#{esc(i)}">{esc(t)}</a></li>' for i, t in titulos)
    topo = (f'<nav class="indice indice-topo" aria-label="Nesta página"><details><summary>Nesta página '
            f'<span class="indice-n">({len(titulos)} seções)</span></summary><ul>{lis}</ul></details></nav>')
    lado = (f'<aside class="indice-rail"><nav class="indice indice-lateral" aria-label="Nesta página">'
            f'<p class="indice-titulo">Nesta página</p><ul>{lis}</ul></nav></aside>')
    return topo, lado


TRILHA = {}             # passos, ordem achatada das páginas, passo de cada página e rótulos
ROTULOS = {}            # arquivo -> rótulo curto (anterior/próximo e subabas)


def _recurso(nome, pagina=None):
    if pagina is not None and pagina.get(nome) is False:
        return False
    return (C.get('recursos') or {}).get(nome, True) is not False


def preparar_trilha():
    TRILHA.clear()
    passos = C.get('trilha') or []
    if not passos:
        return
    if len(passos) > 6:
        ERROS.append(f'trilha com {len(passos)} passos; use no máximo 6')
    ordem, passo_de = [], {}
    for k, s in enumerate(passos, 1):
        if not s.get('titulo') or not s.get('paginas'):
            ERROS.append(f'trilha: o passo {k} precisa de "titulo" e "paginas"')
            continue
        for arq in s['paginas']:
            if arq not in PAGINAS:
                ERROS.append(f'trilha: a página {arq} do passo "{s["titulo"]}" não está em paginas, paginas_md '
                             f'nem é o glossario.html')
            elif arq in passo_de:
                ERROS.append(f'trilha: a página {arq} aparece em mais de um passo')
            else:
                passo_de[arq] = k
                ordem.append(arq)
    for arq in sorted(PAGINAS - set(passo_de)):
        AVISOS.append(f'página fora da trilha (sem selo de passo nem anterior/próximo): {arq}')
    TRILHA.update(passos=passos, ordem=ordem, passo_de=passo_de)


def _passo_atual(arquivo, ativo=None):
    pd = TRILHA.get('passo_de') or {}
    return pd.get(arquivo) or pd.get(ativo or '')


def _menu_trilha(arquivo, ativo):
    atual = _passo_atual(arquivo, ativo)
    itens = []
    for k, s in enumerate(TRILHA['passos'], 1):
        paginas = [a for a in s.get('paginas') or [] if a in PAGINAS]
        if not paginas:
            continue
        alvo = paginas[0]
        cur = ' aria-current="page"' if alvo == arquivo else (' aria-current="true"' if k == atual else '')
        itens.append(f'<li><a href="{esc(alvo)}"{cur}><span class="tm-n" aria-hidden="true">{k}</span>'
                     f'<span class="sr">Passo {k}: </span><span>{esc(s["titulo"])}</span></a></li>')
    return f'<nav aria-label="Trilha do site"><ul class="trilha-menu">{"".join(itens)}</ul></nav>'


def _subabas(arquivo, ativo):
    k = _passo_atual(arquivo, ativo)
    if not k:
        return ''
    s = TRILHA['passos'][k - 1]
    paginas = [a for a in s.get('paginas') or [] if a in PAGINAS]
    if len(paginas) < 2:
        return ''
    lis = ''.join(f'<li><a href="{esc(a)}"{" aria-current=" + chr(34) + "page" + chr(34) if a == arquivo else ""}>'
                  f'{esc(ROTULOS.get(a, a))}</a></li>' for a in paginas)
    return (f'<div class="subabas-faixa"><nav class="subabas" aria-label="Páginas do passo {k}: {esc(s["titulo"])}">'
            f'<ul>{lis}</ul></nav></div>')


def _barra_trilha(arquivo):
    ordem = TRILHA.get('ordem') or []
    if arquivo not in ordem:
        return ''
    i = ordem.index(arquivo) + 1
    return (f'<progress class="trilha-barra" max="{len(ordem)}" value="{i}" '
            f'aria-label="Progresso na trilha: página {i} de {len(ordem)}"></progress>')


def _chip_passo(arquivo, ativo):
    k = _passo_atual(arquivo, ativo)
    if not k:
        return ''
    s = TRILHA['passos'][k - 1]
    return (f'<span class="chip chip-passo">{_icone(s.get("icone")) if s.get("icone") else ""}'
            f'Passo {k} de {len(TRILHA["passos"])} · {esc(s["titulo"])}</span>')


def _anterior_proximo(arquivo):
    ordem = TRILHA.get('ordem') or []
    if arquivo not in ordem:
        return ''
    i = ordem.index(arquivo)
    partes = []
    if i > 0:
        a = ordem[i - 1]
        partes.append(f'<a class="tn-ant" rel="prev" href="{esc(a)}"><span class="tn-dir"><span aria-hidden="true">← '
                      f'</span>Anterior:</span> <span class="tn-pagina">{esc(ROTULOS.get(a, a))}</span></a>')
    if i + 1 < len(ordem):
        a = ordem[i + 1]
        partes.append(f'<a class="tn-prox" rel="next" href="{esc(a)}"><span class="tn-dir">Próximo:</span> '
                      f'<span class="tn-pagina">{esc(ROTULOS.get(a, a))}<span aria-hidden="true"> →</span></span></a>')
    return f'<nav class="trilha-nav" aria-label="Anterior e próximo na trilha">{"".join(partes)}</nav>'


def pagina_glossario_blocos():
    """Corpo de glossario.html: todos os termos em ordem alfabética, cada um com âncora."""
    g = C.get('glossario') or {}
    itens = ''.join(f'<div class="g-item" id="termo-{_slug(t)}"><dt>{esc(t)}</dt><dd>{inline(d)}</dd></div>'
                    for t, d in sorted(g.items(), key=lambda kv: _ordem_alfabetica(kv[0])))
    return [f'<section class="bloco"><h2>Termos ({len(g)})</h2><dl class="glossario-lista">{itens}</dl></section>']


# ---------------------------------------------------------------- páginas e estilo

CSS = """
:root{--roxo:#787BF5;--roxo-esc:#4F51C4;--roxo-claro:#EEEFFE;--texto:#1E1F3B;--suave:#535670;--borda:#E2E4F0;
--fundo:#F7F8FC;--atencao:#FFF6E0;--atencao-borda:#E9C46A}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;line-height:1.6;color:var(--texto);
background:var(--fundo)}
h1,h2,h3,.marca-nome,.numero .valor{font-family:Fredoka,system-ui,sans-serif;line-height:1.2}
h1{font-size:clamp(1.6rem,3.4vw,2.3rem);letter-spacing:.04em;text-transform:uppercase;margin:.2em 0 .3em}
h2{font-size:1.25rem;letter-spacing:0;margin:0 0 .8rem}
h3{font-size:1.06rem;margin:1.1rem 0 .4rem}
a{color:var(--roxo-esc)}
a:focus-visible,[tabindex]:focus-visible,video:focus-visible{outline:3px solid var(--roxo-esc);outline-offset:2px;border-radius:4px}
.pular{position:absolute;left:-999px;top:0;background:var(--roxo-esc);color:#fff;padding:.6rem 1rem;z-index:10}
.pular:focus{left:1rem}
.topo{background:#fff;border-bottom:1px solid var(--borda)}
.topo-in,.rodape-in{max-width:1120px;margin:0 auto;padding:.8rem 1.25rem}
.topo-in{display:flex;flex-wrap:wrap;gap:.6rem 1.5rem;align-items:center;justify-content:space-between}
.marca{text-decoration:none;color:var(--texto);display:flex;flex-direction:column}
.marca-sup{font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:var(--suave)}
.marca-nome{font-size:1.1rem;letter-spacing:.06em;text-transform:uppercase;font-weight:600}
.topo nav ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:.2rem}
.topo nav a{display:block;padding:.45rem .7rem;border-radius:8px;text-decoration:none;font-size:.92rem;
letter-spacing:.01em;color:var(--suave)}
.topo nav a:hover{background:var(--roxo-claro);color:var(--roxo-esc)}
.topo nav a[aria-current="page"]{color:var(--roxo-esc);background:var(--roxo-claro);font-weight:600}
main{max-width:1120px;margin:0 auto;padding:1.4rem 1.25rem 3rem}
.cabecalho-pagina{padding:1rem 0 .4rem}
.sobretitulo{font-size:.88rem;letter-spacing:.01em;color:var(--roxo-esc);margin:0;font-weight:600}
.subtitulo{font-size:1.06rem;color:var(--suave);max-width:72ch;margin:.2rem 0 0}
.bloco{background:#fff;border:1px solid var(--borda);border-radius:12px;padding:1.4rem 1.5rem;margin:1.2rem 0}
.bloco p,.bloco li{max-width:78ch}
.bloco li.passo,.bloco .galeria li{max-width:none}
main p,main li,figcaption,.legenda,.rodape p{overflow-wrap:anywhere}
.numeros{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:1rem}
.numero{border:1px solid var(--borda);border-radius:10px;padding:1rem}
.numero .valor{font-size:2rem;color:var(--roxo-esc);margin:0}
.numero .rotulo{margin:.3rem 0 0;font-size:.92rem}
.numero .nota{margin:.3rem 0 0;font-size:.8rem;color:var(--suave)}
.passos{list-style:none;margin:0;padding:0}
.passo{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:1.5rem;align-items:start;padding:1.2rem 0;
border-top:1px solid var(--borda)}
.passo:first-child{border-top:0;padding-top:0}
.passo-n{font-size:.85rem;letter-spacing:.01em;color:var(--roxo-esc);margin:0;font-weight:600}
.passo h3{margin-top:.2rem}
figure{margin:0}
figure img,figure video{display:block;width:100%;height:auto;border:1px solid var(--borda);border-radius:8px;background:#fff}
.video-em-pe{max-width:340px;margin-left:auto;margin-right:auto}
figcaption,.legenda{font-size:.85rem;color:var(--suave);margin-top:.4rem}
.galeria{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:1.2rem}
.rolagem{overflow-x:auto;margin:.6rem 0}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{border-bottom:1px solid var(--borda);padding:.5rem .6rem;text-align:left;vertical-align:top}
thead th{background:var(--roxo-claro);font-weight:600}
tbody th{font-weight:500}
.num{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
tr.total th,tr.total td{font-weight:700;border-top:2px solid var(--roxo-esc)}
.cenarios tbody th{min-width:13rem}
code{font-family:ui-monospace,Consolas,monospace;font-size:.88em;background:var(--roxo-claro);padding:.05em .3em;border-radius:4px}
pre{background:#1E1F3B;color:#F3F4FF;padding:1rem;border-radius:8px;overflow-x:auto;font-size:.82rem;line-height:1.45}
pre code{background:none;padding:0;color:inherit}
blockquote{margin:1rem 0;padding:.6rem 1rem;border-left:4px solid var(--roxo);background:var(--roxo-claro);border-radius:0 8px 8px 0}
.aviso{border-radius:10px;padding:.9rem 1.2rem;margin:1.2rem 0;border:1px solid var(--borda);background:var(--roxo-claro)}
.aviso.atencao{background:var(--atencao);border-color:var(--atencao-borda)}
.aviso p{margin:.3rem 0}
.botoes{display:flex;flex-wrap:wrap;gap:.7rem;margin:1rem 0}
.botao,.botao-sec{display:inline-block;padding:.7rem 1.1rem;border-radius:8px;text-decoration:none;font-weight:600;
letter-spacing:.01em;font-size:.95rem}
.botao{background:var(--roxo-esc);color:#fff}
.botao-sec{border:1px solid var(--roxo-esc);color:var(--roxo-esc);background:#fff}
.downloads{list-style:none;padding:0;margin:0;display:grid;gap:.6rem}
.tam{font-size:.8rem;color:var(--suave)}
.ref{border-bottom:1px dotted var(--suave)}
.doc h2{margin-top:1.6rem}
.rodape{border-top:1px solid var(--borda);background:#fff;color:var(--suave);font-size:.85rem}
@media (max-width:760px){.passo{grid-template-columns:1fr}.bloco{padding:1.1rem}}
@media print{.topo nav,.pular,.botoes{display:none}body{background:#fff}.bloco{border:0;padding:0}}
[hidden]{display:none!important}
.ic{width:1.25rem;height:1.25rem;flex:none;vertical-align:-.2em}
.ic-p{width:1rem;height:1rem}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.menu-bt{display:none}
.menu-linhas{width:16px;height:2px;background:currentColor;position:relative;display:inline-block}
.menu-linhas::before,.menu-linhas::after{content:"";position:absolute;left:0;width:16px;height:2px;background:currentColor}
.menu-linhas::before{top:-5px}.menu-linhas::after{top:5px}
@media (max-width:900px){.js .menu-bt{display:inline-flex;align-items:center;gap:.55rem;border:1px solid var(--borda);
background:#fff;border-radius:8px;padding:.5rem .85rem;font:inherit;font-weight:600;color:var(--roxo-esc);cursor:pointer}
.js .topo nav{display:none;width:100%}.js .topo nav.aberto{display:block}.js .topo nav ul{flex-direction:column}}
.hero{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:2rem;align-items:center;color:#fff;
background:linear-gradient(135deg,#2B2C6E 0%,#4F51C4 55%,#787BF5 100%);border-radius:16px;padding:2.2rem 2rem;margin:.6rem 0 1.4rem}
.hero.sem-midia{grid-template-columns:1fr}
.hero h1{color:#fff;margin:.2rem 0 .6rem}
.hero .sobretitulo{color:#E1E2FF}
.hero-texto{font-size:1.12rem;max-width:46ch;color:#F1F2FF;margin:.2rem 0 .8rem}
.hero .selos{display:flex;flex-wrap:wrap;gap:.4rem;margin:.6rem 0 .4rem;padding:0;list-style:none}
.hero .selos li{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:.2rem .75rem;font-size:.84rem}
.hero .botao{background:#fff;color:var(--roxo-esc)}
.hero .botao-sec{background:transparent;color:#fff;border-color:rgba(255,255,255,.75)}
.hero figure img,.hero figure video{border:0;box-shadow:0 18px 40px rgba(15,15,60,.35)}
.hero figcaption{color:#E1E2FF}
@media (max-width:860px){.hero{grid-template-columns:1fr;padding:1.5rem 1.2rem}}
.cartoes{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1rem}
.cartao{display:block;border:1px solid var(--borda);border-radius:12px;padding:1.1rem;background:#fff;text-decoration:none;
color:var(--texto);transition:transform .15s,box-shadow .15s,border-color .15s}
a.cartao:hover,a.cartao:focus-visible{transform:translateY(-2px);box-shadow:0 8px 22px rgba(79,81,196,.15);border-color:var(--roxo)}
.cartao>.ic{width:1.9rem;height:1.9rem;color:var(--roxo-esc);background:var(--roxo-claro);border-radius:10px;padding:.4rem;box-sizing:content-box}
.cartao h3{margin:.7rem 0 .3rem;font-size:1rem}
.cartao p{margin:0;color:var(--suave);font-size:.92rem}
.mais-link{display:inline-flex;align-items:center;gap:.3rem;margin-top:.7rem;color:var(--roxo-esc);font-weight:600;font-size:.86rem}
.numero-ic{display:block;color:var(--roxo-esc);margin-bottom:.35rem;width:1.5rem;height:1.5rem}
.numero .valor-p{font-size:1.35rem}
.abas [role=tablist]{display:none}
.js .abas [role=tablist]{display:flex;flex-wrap:wrap;gap:.2rem;border-bottom:1px solid var(--borda);margin:.4rem 0 1rem}
.abas [role=tab]{font:inherit;border:0;background:none;padding:.6rem 1rem;border-bottom:3px solid transparent;
color:var(--suave);font-weight:600;cursor:pointer;margin-bottom:-1px}
.abas [role=tab][aria-selected=true]{color:var(--roxo-esc);border-bottom-color:var(--roxo-esc)}
.abas [role=tab]:hover{color:var(--roxo-esc)}
.js .abas .painel-titulo{display:none}
.painel.com-midia{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:1.5rem;align-items:start}
@media (max-width:760px){.painel.com-midia{grid-template-columns:1fr}}
.cen-desc{color:var(--suave);margin:.2rem 0 .9rem}
.cen-extras{list-style:none;padding:0;margin:.8rem 0 0;display:flex;flex-wrap:wrap;gap:.4rem 1.5rem;font-size:.9rem;color:var(--suave)}
details.mais{border:1px solid var(--borda);border-radius:10px;margin:.7rem 0;background:#fff}
details.mais>summary{cursor:pointer;padding:.85rem 1rem;font-weight:600;list-style:none;display:flex;align-items:center;gap:1rem}
details.mais>summary>span:first-child{flex:1}
details.mais>summary::-webkit-details-marker{display:none}
details.mais>summary::after{content:"+";font-size:1.35rem;color:var(--roxo-esc);line-height:1}
details.mais[open]>summary::after{content:"\\2212"}
details.mais>summary:hover{background:var(--roxo-claro);border-radius:10px}
.mais-corpo{padding:0 1rem 1rem}
.resumo-valor{color:var(--roxo-esc);font-variant-numeric:tabular-nums;white-space:nowrap}
@media (max-width:600px){details.mais>summary{flex-wrap:wrap;gap:.3rem 1rem}.resumo-valor{white-space:normal}}
.barras{list-style:none;margin:.6rem 0 1rem;padding:0;display:grid;gap:.75rem;max-width:none}
.barras li{display:grid;grid-template-columns:minmax(7rem,13rem) 1fr 9.5rem;gap:.8rem;align-items:center;max-width:none}
.valor-barra{text-align:right}
.barra{height:.95rem;background:var(--roxo-claro);border-radius:999px;overflow:hidden;display:block}
.barra>span{display:block;height:100%;width:var(--v);background:linear-gradient(90deg,var(--roxo),var(--roxo-esc));border-radius:999px}
.anima .barras .barra>span{width:0;transition:width 1s cubic-bezier(.2,.7,.2,1)}
.anima .barras.visivel .barra>span{width:var(--v)}
.valor-barra{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}
@media (max-width:600px){.barras li{grid-template-columns:1fr auto}.barras .barra{grid-column:1/-1;grid-row:2}}
.pilhas{display:grid;gap:.6rem;margin:.6rem 0}
.linha-pilha{display:grid;grid-template-columns:4.5rem 1fr;gap:.8rem;align-items:center;font-weight:600}
.pilha{display:flex;height:1.7rem;border-radius:8px;overflow:hidden;background:var(--borda)}
.pilha span{display:block;height:100%;width:var(--v,0)}
.legenda-pilha{display:flex;flex-wrap:wrap;gap:.45rem 1.3rem;list-style:none;padding:0;margin:.6rem 0;font-size:.9rem;max-width:none}
.legenda-pilha li{max-width:none}
.legenda-pilha i{display:inline-block;width:.8rem;height:.8rem;border-radius:3px;margin-right:.4rem;vertical-align:-1px}
.st-atende{background:#2E9E6A}.st-importacao{background:#3FA9A0}.st-parte{background:#E3A93B}.st-nao{background:#D9534F}
.st-tarefa{background:#8A90B4}.st-terceiro{background:#9B7BE0}.st-outro{background:#C9CCE0}
.tempo{list-style:none;margin:.5rem 0 0 .5rem;padding:0 0 0 1.4rem;border-left:2px solid var(--roxo-claro)}
.tempo li{position:relative;padding:0 0 1.1rem .5rem}
.tempo li::before{content:"";position:absolute;left:-1.95rem;top:.3rem;width:.8rem;height:.8rem;border-radius:50%;background:#fff;border:3px solid var(--roxo-esc)}
.tempo .quando{font-size:.86rem;letter-spacing:.01em;color:var(--roxo-esc);font-weight:600;margin:0}
.tempo h3{margin:.1rem 0 .2rem}
.carrossel-nav{display:flex;flex-wrap:wrap;gap:.4rem;align-items:center;margin:.2rem 0 1rem}
.car-n,.car-seta{font:inherit;min-width:2.5rem;height:2.5rem;border-radius:999px;border:1px solid var(--borda);background:#fff;
color:var(--texto);font-weight:600;cursor:pointer;padding:0 .7rem}
.car-n[aria-current=step]{background:var(--roxo-esc);border-color:var(--roxo-esc);color:#fff}
.car-seta{font-size:1.35rem;line-height:1}
.car-rotulo{margin-left:.4rem;color:var(--suave);font-size:.9rem}
.carrossel-ativo>.passo{border-top:0;padding-top:0}
a.ampliar{display:block;cursor:zoom-in}
.lightbox{position:fixed;inset:0;background:rgba(14,15,38,.9);display:flex;align-items:center;justify-content:center;gap:.7rem;padding:1rem;z-index:50}
.lightbox[hidden]{display:none}
.lightbox figure{max-width:min(1200px,88vw);margin:0}
.lightbox img{max-height:82vh;width:auto;max-width:100%;margin:0 auto;border:0;border-radius:8px;background:#fff}
.lightbox figcaption{color:#E8E9FF;text-align:center;margin-top:.6rem}
.lightbox button{font:inherit;background:rgba(255,255,255,.14);color:#fff;border:1px solid rgba(255,255,255,.4);border-radius:999px;
width:2.9rem;height:2.9rem;font-size:1.5rem;line-height:1;cursor:pointer;flex:none}
.lightbox .lb-fechar{position:absolute;top:1rem;right:1rem}
.sem-rolagem{overflow:hidden}
.sistema-local{display:flex;flex-wrap:wrap;gap:1rem;align-items:center;justify-content:space-between}
.sl-estado{font-weight:600;margin:0}
.sl-estado::before{content:"";display:inline-block;width:.65rem;height:.65rem;border-radius:50%;background:#C9CCE0;margin-right:.5rem}
.no-ar .sl-estado::before{background:#2E9E6A}
.fora .sl-estado::before{background:#D9534F}
.revelar{opacity:0;transform:translateY(16px);transition:opacity .55s ease,transform .55s ease}
.revelar.visivel{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important}
.revelar{opacity:1;transform:none}}
@media print{.revelar{opacity:1!important;transform:none!important}.lightbox,.menu-bt,.carrossel-nav{display:none!important}
.carrossel-ativo>.passo[hidden]{display:grid!important}.hero{color:#000;background:none;border:1px solid #ccc}.hero h1{color:#000}}
"""

# v3: trilha, subabas, selos da página, resumo, glossário, "Nesta página", voltar ao topo, bloco demo.
# 3.3: cores dos cartões (texto e ícone com contraste AA sobre o fundo claro), valor e "Ver detalhes".
CSS_V33 = """
.cartao.tom-roxo{border-top:4px solid var(--roxo-esc)}
.cartao.tom-verde{border-top:4px solid #1e7a4c}.cartao.tom-verde>.ic{color:#1e7a4c;background:#e3f4ea}
.cartao.tom-azul{border-top:4px solid #1d5fa8}.cartao.tom-azul>.ic{color:#1d5fa8;background:#e4eefa}
.cartao.tom-ambar{border-top:4px solid #8a5a00}.cartao.tom-ambar>.ic{color:#8a5a00;background:#fbf0d9}
.cartao.tom-rosa{border-top:4px solid #a3245e}.cartao.tom-rosa>.ic{color:#a3245e;background:#fae6ef}
.cartao.tom-cinza{border-top:4px solid #535670}.cartao.tom-cinza>.ic{color:#535670;background:#eceef4}
.cartao-valor{margin:.6rem 0 0;font:600 1.5rem/1.1 Fredoka,system-ui,sans-serif;color:var(--texto)}
.cartao-mais{margin-top:.7rem}
.cartao-mais>summary{cursor:pointer;color:var(--roxo-esc);font-weight:600;font-size:.92rem;min-height:24px;display:inline-flex;align-items:center}
.cartao-mais[open]>summary{margin-bottom:.4rem}
.cartao-mais p,.cartao-mais li{font-size:.92rem;color:var(--texto)}
.cartao>.mais-link{display:inline-flex;margin-top:.7rem;min-height:24px;align-items:center}
"""
CSS_V3 = """
.trilha-menu{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:.2rem}
.topo nav .trilha-menu a{display:flex;align-items:center;gap:.45rem;min-height:40px}
.tm-n{display:inline-grid;place-items:center;width:1.45rem;height:1.45rem;border-radius:50%;border:1.5px solid currentColor;
font-size:.74rem;font-weight:700;letter-spacing:0;flex:none}
.topo nav a[aria-current="true"]{color:var(--roxo-esc);background:var(--roxo-claro);font-weight:600}
.topo nav a[aria-current] .tm-n{background:var(--roxo-esc);border-color:var(--roxo-esc);color:#fff}
.subabas-faixa{background:#fff;border-bottom:1px solid var(--borda)}
.subabas{max-width:1120px;margin:0 auto;padding:0 1.25rem;position:relative}
.subabas ul{list-style:none;margin:0;padding:0;display:flex;gap:.25rem;overflow-x:auto;scrollbar-width:none;
-webkit-overflow-scrolling:touch}
.subabas ul::-webkit-scrollbar{display:none}
.subabas a{display:flex;align-items:center;white-space:nowrap;padding:.55rem .85rem;min-height:44px;text-decoration:none;
color:var(--suave);font-weight:600;font-size:.9rem;border-bottom:3px solid transparent}
.subabas a:hover{color:var(--roxo-esc)}
.subabas a[aria-current="page"]{color:var(--roxo-esc);border-bottom-color:var(--roxo-esc)}
.subabas::before,.subabas::after{content:"";position:absolute;top:0;bottom:3px;width:2.4rem;pointer-events:none;opacity:0;
transition:opacity .2s}
.subabas::before{left:1.25rem;background:linear-gradient(270deg,rgba(255,255,255,0),#fff)}
.subabas::after{right:1.25rem;background:linear-gradient(90deg,rgba(255,255,255,0),#fff)}
.subabas.rola-mais::after,.subabas.rola-menos::before{opacity:1}
.trilha-barra{display:block;width:100%;height:4px;border:0;margin:0;-webkit-appearance:none;appearance:none;
background:var(--roxo-claro);color:var(--roxo-esc)}
.trilha-barra::-webkit-progress-bar{background:var(--roxo-claro)}
.trilha-barra::-webkit-progress-value{background:var(--roxo-esc)}
.trilha-barra::-moz-progress-bar{background:var(--roxo-esc)}
.pagina-meta{display:flex;flex-wrap:wrap;gap:.4rem .5rem;margin:.1rem 0 .5rem}
.chip{display:inline-flex;align-items:center;gap:.35rem;padding:.2rem .75rem;border-radius:999px;background:#fff;
border:1px solid var(--borda);font-size:.8rem;color:var(--suave);font-weight:600;line-height:1.5}
.chip-passo{background:var(--roxo-claro);border-color:transparent;color:var(--roxo-esc)}
.chip .ic{width:1rem;height:1rem}
.resumo{background:#fff;border:1px solid var(--borda);border-left:4px solid var(--roxo-esc);border-radius:12px;
padding:1rem 1.25rem;margin:1rem 0}
.resumo-titulo{font-size:.88rem;letter-spacing:.01em;color:var(--roxo-esc);font-weight:700;margin:0 0 .45rem}
.resumo ul{list-style:none;margin:0;padding:0;display:grid;gap:.45rem}
.resumo li{display:flex;gap:.6rem;align-items:flex-start;max-width:78ch;overflow-wrap:anywhere}
.resumo li>.ic{color:var(--roxo-esc);margin-top:.2rem}
.termo{font:inherit;color:inherit;background:none;border:0;padding:0;margin:0;cursor:help;display:inline;text-align:inherit;
letter-spacing:inherit;text-transform:inherit;text-decoration:underline dotted;text-decoration-thickness:2px;
text-underline-offset:.22em;text-decoration-color:var(--roxo);border-radius:3px}
.termo:hover,.termo[aria-expanded="true"]{background:var(--roxo-claro);color:var(--roxo-esc)}
.termo:focus-visible{outline:3px solid var(--roxo-esc);outline-offset:2px}
.hero .termo{text-decoration-color:#fff}
.termo-pop{position:fixed;z-index:60;width:max-content;max-width:min(22rem,calc(100vw - 16px));background:#fff;color:var(--texto);
border:1px solid var(--borda);border-radius:12px;box-shadow:0 14px 34px rgba(20,20,60,.22);padding:.85rem 1rem;text-align:left}
.termo-pop:focus{outline:none}.termo-pop:focus-visible{outline:3px solid var(--roxo-esc)}
.termo-pop.folha{left:0;right:0;bottom:0;top:auto;width:auto;max-width:none;border-radius:16px 16px 0 0;
padding:1rem 1.25rem calc(1rem + env(safe-area-inset-bottom))}
.tp-titulo{font-weight:700;margin:0 0 .25rem;font-family:Fredoka,system-ui,sans-serif}
.tp-def{margin:0 0 .6rem;font-size:.95rem;line-height:1.5}
.tp-rodape{display:flex;justify-content:space-between;gap:1rem;align-items:center;margin:0;font-size:.88rem}
.tp-link{display:inline-block;padding:.2rem 0}
.tp-fechar{font:inherit;border:1px solid var(--borda);background:#fff;border-radius:8px;padding:.35rem .85rem;min-height:36px;
cursor:pointer;color:var(--roxo-esc);font-weight:600;margin-left:auto}
.glossario-lista{margin:0;display:grid;gap:.2rem}
.g-item{padding:.7rem 0;border-top:1px solid var(--borda)}
.g-item:first-child{border-top:0}
.g-item dt{font-weight:700}.g-item dd{margin:.15rem 0 0;max-width:78ch}
.g-item:target{background:var(--roxo-claro);border-radius:8px;padding:.7rem}
.indice ul{list-style:none;margin:0;padding:0 .5rem .6rem}
.indice a{display:block;padding:.4rem .7rem;border-left:3px solid transparent;text-decoration:none;color:var(--suave);
font-size:.9rem;line-height:1.35;border-radius:0 6px 6px 0}
.indice a:hover{color:var(--roxo-esc)}
.indice a[aria-current]{color:var(--roxo-esc);border-left-color:var(--roxo-esc);background:var(--roxo-claro);font-weight:600}
.indice-topo{margin:.4rem 0 1rem}
.indice-topo details{background:#fff;border:1px solid var(--borda);border-radius:10px}
.indice-topo summary{cursor:pointer;padding:.7rem 1rem;font-weight:600;min-height:44px;display:flex;align-items:center;gap:.4rem}
.indice-n{color:var(--suave);font-weight:400;font-size:.88rem}
.indice-rail{display:none}
.indice-titulo{font-size:.88rem;letter-spacing:.01em;color:var(--suave);font-weight:700;margin:0 0 .4rem .9rem}
@media (min-width:1100px){main.tem-indice{max-width:1400px}
.pagina-grade{display:grid;grid-template-columns:minmax(0,1fr) 15rem;gap:2rem;align-items:start}
.indice-rail{display:block;position:sticky;top:1rem;max-height:calc(100vh - 2rem);overflow-y:auto;padding-top:1.2rem}
.indice-topo{display:none}}
.voltar-topo{position:fixed;right:1rem;bottom:calc(1rem + env(safe-area-inset-bottom));z-index:40;display:inline-flex;
align-items:center;gap:.4rem;font:inherit;font-weight:600;font-size:.85rem;background:var(--roxo-esc);color:#fff;border:0;
border-radius:999px;padding:.6rem 1rem;min-height:44px;box-shadow:0 8px 20px rgba(30,31,59,.25);cursor:pointer}
.voltar-topo:focus-visible{outline:3px solid var(--texto);outline-offset:2px}
@media (max-width:640px){.voltar-topo span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.voltar-topo{padding:.6rem;min-width:44px;justify-content:center}}
.trilha-nav{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin:2rem 0 0}
.trilha-nav a{display:flex;flex-direction:column;gap:.15rem;padding:.9rem 1.1rem;background:#fff;border:1px solid var(--borda);
border-radius:12px;text-decoration:none;color:var(--texto);min-height:44px;overflow-wrap:anywhere}
.trilha-nav a:hover{border-color:var(--roxo);box-shadow:0 6px 18px rgba(79,81,196,.12)}
.tn-dir{font-size:.88rem;letter-spacing:.01em;color:var(--roxo-esc);font-weight:700}
.tn-pagina{font-weight:600}
.trilha-nav .tn-prox{grid-column:2;text-align:right;align-items:flex-end}
@media (max-width:640px){.trilha-nav{grid-template-columns:1fr}.trilha-nav .tn-prox{grid-column:auto}}
.demo{display:grid;gap:1rem}
.demo-topo{display:flex;flex-wrap:wrap;gap:1rem;align-items:center;justify-content:space-between}
.demo-topo>div{flex:1 1 16rem}
.botao-grande{display:inline-flex;align-items:center;gap:.55rem;font-size:.95rem;padding:.95rem 1.4rem;min-height:52px}
.demo-quem{margin:0;font-weight:600}
.demo-personas{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(15rem,100%),1fr));gap:.8rem}
.bloco .demo-personas li{max-width:none}
.persona-bt{display:flex;flex-direction:column;gap:.2rem;height:100%;padding:1rem;border:1px solid var(--borda);border-radius:12px;
text-decoration:none;color:var(--texto);background:#fff}
.persona-bt>.ic{color:var(--roxo-esc);width:1.6rem;height:1.6rem}
.persona-bt:hover,.persona-bt:focus-visible{border-color:var(--roxo);box-shadow:0 8px 22px rgba(79,81,196,.15)}
.dp-nome{font-weight:700}.dp-papel{color:var(--suave);font-size:.92rem}
.dp-acao{margin-top:auto;padding-top:.4rem;color:var(--roxo-esc);font-weight:600;font-size:.86rem;display:inline-flex;align-items:center;gap:.3rem}
@media (max-width:420px){.topo-in,.rodape-in,main{padding-left:1rem;padding-right:1rem}.bloco{padding:1rem .9rem}
.subabas{padding:0 1rem}.subabas::before{left:1rem}.subabas::after{right:1rem}}
@media print{.voltar-topo,.trilha-nav,.subabas-faixa,.trilha-barra,.indice,.termo-pop{display:none!important}
.termo{text-decoration:none}}
"""

# Larguras dos gráficos (barras e pilha da conformidade) por classe, em vez de style="": a CSP estrita dos MVPs
# (style-src 'self') bloqueia estilo inline. larg-N define --v: N%.
CSS_LARGURAS = '\n' + ''.join(f'.larg-{i}{{--v:{i}%}}' for i in range(101)) + '\n'


# Comportamento do site (sem bibliotecas): menu no celular, abas, carrossel de passos, imagens ampliadas, números que
# contam, barras que crescem e blocos que aparecem ao rolar. Respeita "reduzir movimento" e não anima em navegador
# automatizado (capturas de tela e testes ficam iguais ao conteúdo final).
JS = r"""(function () {
  'use strict';
  var raiz = document.documentElement;
  raiz.classList.add('js');
  var calmo = (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) ||
    navigator.webdriver === true;
  if (!calmo) raiz.classList.add('anima');
  function todos(sel, base) { return Array.prototype.slice.call((base || document).querySelectorAll(sel)); }

  // Menu no celular
  var topo = document.querySelector('.topo-in'), nav = document.querySelector('.topo nav');
  if (topo && nav) {
    var bt = document.createElement('button');
    bt.type = 'button'; bt.className = 'menu-bt';
    bt.setAttribute('aria-expanded', 'false'); bt.setAttribute('aria-controls', 'menu-site');
    bt.innerHTML = '<span class="menu-linhas" aria-hidden="true"></span><span>Menu</span>';
    nav.id = 'menu-site';
    topo.insertBefore(bt, nav);
    bt.addEventListener('click', function () {
      var aberto = bt.getAttribute('aria-expanded') === 'true';
      bt.setAttribute('aria-expanded', String(!aberto));
      nav.classList.toggle('aberto', !aberto);
    });
  }

  // Abas
  todos('[data-abas]').forEach(function (grupo) {
    var abas = todos('[role="tab"]', grupo);
    var paineis = abas.map(function (a) { return document.getElementById(a.getAttribute('aria-controls')); });
    function escolhe(i, foco) {
      abas.forEach(function (a, k) {
        var sel = k === i;
        a.setAttribute('aria-selected', String(sel));
        a.tabIndex = sel ? 0 : -1;
        if (paineis[k]) paineis[k].hidden = !sel;
      });
      if (foco) abas[i].focus();
    }
    var inicial = 0;
    abas.forEach(function (a, k) { if (a.getAttribute('data-padrao') === '1') inicial = k; });
    escolhe(inicial, false);
    abas.forEach(function (a, i) {
      a.addEventListener('click', function () { escolhe(i, false); });
      a.addEventListener('keydown', function (ev) {
        var n = abas.length, j = null;
        if (ev.key === 'ArrowRight') j = (i + 1) % n;
        else if (ev.key === 'ArrowLeft') j = (i - 1 + n) % n;
        else if (ev.key === 'Home') j = 0;
        else if (ev.key === 'End') j = n - 1;
        if (j !== null) { ev.preventDefault(); escolhe(j, true); }
      });
    });
  });

  // Carrossel de passos
  todos('ol.passos[data-carrossel]').forEach(function (lista) {
    var passos = todos(':scope > li', lista);
    if (passos.length < 2) return;
    var barra = document.createElement('div');
    barra.className = 'carrossel-nav';
    barra.setAttribute('role', 'group'); barra.setAttribute('aria-label', 'Escolha o passo');
    function botao(cls, txt, rot) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = cls; b.textContent = txt; b.setAttribute('aria-label', rot);
      barra.appendChild(b); return b;
    }
    var ant = botao('car-seta', '\u2039', 'Passo anterior');
    var nums = passos.map(function (p, i) {
      return botao('car-n', String(i + 1), 'Passo ' + (i + 1) + ': ' + (p.getAttribute('data-titulo') || ''));
    });
    var prox = botao('car-seta', '\u203a', 'Próximo passo');
    var rot = document.createElement('span'); rot.className = 'car-rotulo'; rot.setAttribute('aria-live', 'polite');
    barra.appendChild(rot);
    lista.parentNode.insertBefore(barra, lista);
    var atual = 0;
    function vai(i) {
      atual = (i + passos.length) % passos.length;
      passos.forEach(function (p, k) { p.hidden = k !== atual; });
      nums.forEach(function (b, k) { b.setAttribute('aria-current', k === atual ? 'step' : 'false'); });
      rot.textContent = (atual + 1) + ' de ' + passos.length + ': ' + (passos[atual].getAttribute('data-titulo') || '');
    }
    nums.forEach(function (b, i) { b.addEventListener('click', function () { vai(i); }); });
    ant.addEventListener('click', function () { vai(atual - 1); });
    prox.addEventListener('click', function () { vai(atual + 1); });
    lista.classList.add('carrossel-ativo');
    vai(0);
  });

  // Imagens ampliadas
  var figs = todos('a.ampliar');
  if (figs.length) {
    var caixa = document.createElement('div');
    caixa.className = 'lightbox'; caixa.hidden = true;
    caixa.setAttribute('role', 'dialog'); caixa.setAttribute('aria-modal', 'true');
    caixa.setAttribute('aria-label', 'Imagem ampliada');
    caixa.innerHTML = '<button type="button" class="lb-fechar" aria-label="Fechar">\u00d7</button>' +
      '<button type="button" class="lb-ant" aria-label="Imagem anterior">\u2039</button>' +
      '<figure><img alt=""><figcaption></figcaption></figure>' +
      '<button type="button" class="lb-prox" aria-label="Próxima imagem">\u203a</button>';
    document.body.appendChild(caixa);
    var img = caixa.querySelector('img'), cap = caixa.querySelector('figcaption'), atual = 0, origem = null;
    var botoes = todos('button', caixa);
    if (figs.length < 2) { caixa.querySelector('.lb-ant').hidden = true; caixa.querySelector('.lb-prox').hidden = true; }
    function mostra(i) {
      atual = (i + figs.length) % figs.length;
      var a = figs[atual], mini = a.querySelector('img');
      img.src = a.getAttribute('href');
      img.alt = mini ? mini.alt : '';
      cap.textContent = a.getAttribute('data-legenda') || '';
    }
    function fecha() { caixa.hidden = true; document.body.classList.remove('sem-rolagem'); if (origem) origem.focus(); }
    figs.forEach(function (a, i) {
      a.addEventListener('click', function (ev) {
        ev.preventDefault(); origem = a; mostra(i);
        caixa.hidden = false; document.body.classList.add('sem-rolagem');
        caixa.querySelector('.lb-fechar').focus();
      });
    });
    caixa.querySelector('.lb-fechar').addEventListener('click', fecha);
    caixa.querySelector('.lb-ant').addEventListener('click', function () { mostra(atual - 1); });
    caixa.querySelector('.lb-prox').addEventListener('click', function () { mostra(atual + 1); });
    caixa.addEventListener('click', function (ev) { if (ev.target === caixa) fecha(); });
    document.addEventListener('keydown', function (ev) {
      if (caixa.hidden) return;
      if (ev.key === 'Escape') fecha();
      else if (ev.key === 'ArrowLeft' && figs.length > 1) mostra(atual - 1);
      else if (ev.key === 'ArrowRight' && figs.length > 1) mostra(atual + 1);
      else if (ev.key === 'Tab') {
        var vis = botoes.filter(function (b) { return !b.hidden; });
        var p = vis[0], u = vis[vis.length - 1];
        if (ev.shiftKey && document.activeElement === p) { ev.preventDefault(); u.focus(); }
        else if (!ev.shiftKey && document.activeElement === u) { ev.preventDefault(); p.focus(); }
      }
    });
  }

  // Números que contam, barras que crescem e blocos que aparecem ao rolar
  function formata(v, casas) {
    return v.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
  }
  function conta(el) {
    var alvo = parseFloat(el.getAttribute('data-alvo')), casas = parseInt(el.getAttribute('data-casas') || '0', 10);
    var pre = el.getAttribute('data-pre') || '', suf = el.getAttribute('data-suf') || '', final = el.textContent;
    if (isNaN(alvo)) return;
    var t0 = null;
    function quadro(t) {
      if (t0 === null) t0 = t;
      var p = Math.min(1, (t - t0) / 900), e = 1 - Math.pow(1 - p, 3);
      el.textContent = p < 1 ? pre + formata(alvo * e, casas) + suf : final;
      if (p < 1) requestAnimationFrame(quadro);
    }
    requestAnimationFrame(quadro);
  }
  var vistos = todos('[data-alvo], .barras');
  if (calmo || !('IntersectionObserver' in window)) {
    vistos.forEach(function (el) { el.classList.add('visivel'); });
  } else {
    var io = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) {
        if (!en.isIntersecting) return;
        var el = en.target;
        el.classList.add('visivel');
        if (el.hasAttribute('data-alvo')) conta(el);
        io.unobserve(el);
      });
    }, { threshold: 0.2 });
    vistos.forEach(function (el) { io.observe(el); });
    window.addEventListener('scroll', function () {
      var limite = window.innerHeight;
      var io2 = new IntersectionObserver(function (entradas) {
        entradas.forEach(function (en) {
          if (en.isIntersecting) { en.target.classList.add('visivel'); io2.unobserve(en.target); }
        });
      }, { threshold: 0.08 });
      todos('main > .bloco, main .pagina-corpo > .bloco').forEach(function (s) {
        if (s.getBoundingClientRect().top > limite) { s.classList.add('revelar'); io2.observe(s); }
      });
    }, { passive: true, once: true });
  }

  // Aberto no celular pelo proxy HTTPS (rodar\celular.ps1: sites em 9131-9137, sistemas em 9031-9037)? Então os
  // endereços 127.0.0.1 do computador viram o endereço deste mesmo computador na rede (5031 -> 9031, 8031 -> 9131).
  var celular = location.protocol === 'https:' && /^91\d\d$/.test(location.port);
  if (celular) {
    var troca = function (u) {
      var m = /^http:\/\/(?:127\.0\.0\.1|localhost):(50|80)(\d\d)(\/.*)?$/.exec(u || '');
      if (!m) return u;
      return 'https://' + location.hostname + ':' + (m[1] === '50' ? '90' : '91') + m[2] + (m[3] || '/');
    };
    [['a[href]', 'href'], ['form[action]', 'action'], ['[data-sondar]', 'data-sondar']].forEach(function (par) {
      todos(par[0]).forEach(function (el) {
        var antes = el.getAttribute(par[1]), depois = troca(antes);
        if (depois !== antes) el.setAttribute(par[1], depois);
      });
    });
  }

  // Sistema rodando neste computador? (não consulta em navegador automatizado: evita erro de rede nas capturas)
  if (navigator.webdriver !== true) todos('[data-sondar]').forEach(function (el) {
    var st = el.querySelector('.sl-estado');
    var ctl = ('AbortController' in window) ? new AbortController() : null;
    var t = setTimeout(function () { if (ctl) ctl.abort(); }, 2500);
    fetch(el.getAttribute('data-sondar'), { mode: 'no-cors', cache: 'no-store', signal: ctl ? ctl.signal : undefined })
      .then(function () { el.classList.add('no-ar'); if (st) st.textContent = celular ? 'No ar' : 'No ar neste computador'; })
      .catch(function () {
        el.classList.add('fora');
        if (st) st.textContent = celular ? 'Sem resposta: abra o sistema uma vez e aceite o certificado'
                                          : 'Desligado neste computador';
      })
      .then(function () { clearTimeout(t); });
  });

  // v3. Subabas: dica de que há mais para o lado e página atual sempre à vista
  todos('.subabas').forEach(function (s) {
    var trilho = s.querySelector('ul');
    if (!trilho) return;
    function confere() {
      s.classList.toggle('rola-mais', trilho.scrollWidth - trilho.clientWidth - trilho.scrollLeft > 2);
      s.classList.toggle('rola-menos', trilho.scrollLeft > 2);
    }
    var cur = trilho.querySelector('[aria-current="page"]');
    if (cur) {
      var li = cur.parentNode;
      if (li.offsetLeft + li.offsetWidth > trilho.clientWidth) trilho.scrollLeft = li.offsetLeft - 24;
    }
    trilho.addEventListener('scroll', confere, { passive: true });
    window.addEventListener('resize', confere);
    confere();
  });

  // v3. "Nesta página": destaca a seção que está no terço de cima da tela
  var linksIndice = todos('.indice a[href^="#"]');
  if (linksIndice.length) {
    var vistosIds = {}, alvosIndice = [];
    linksIndice.forEach(function (a) {
      var id = decodeURIComponent(a.getAttribute('href').slice(1));
      var h = document.getElementById(id);
      if (h && !vistosIds[id]) { vistosIds[id] = 1; alvosIndice.push(h); }
    });
    var escolhido = null;  // seção escolhida no índice: fica marcada até a pessoa rolar por conta própria
    var marcaIndice = function () {
      if (!alvosIndice.length) return;
      var limite = window.innerHeight * 0.3, ativo = alvosIndice[0];
      alvosIndice.forEach(function (h) { if (h.getBoundingClientRect().top <= limite) ativo = h; });
      var doc = document.documentElement;
      if (window.innerHeight + window.pageYOffset >= doc.scrollHeight - 4) ativo = alvosIndice[alvosIndice.length - 1];
      if (escolhido) ativo = escolhido;
      linksIndice.forEach(function (a) {
        if (a.getAttribute('href') === '#' + ativo.id) a.setAttribute('aria-current', 'true');
        else a.removeAttribute('aria-current');
      });
    };
    if ('IntersectionObserver' in window) {
      var ioIndice = new IntersectionObserver(marcaIndice, { rootMargin: '0px 0px -70% 0px' });
      alvosIndice.forEach(function (h) { ioIndice.observe(h); });
      var fimPagina = document.querySelector('.rodape');
      if (fimPagina) new IntersectionObserver(marcaIndice).observe(fimPagina);
    } else {
      window.addEventListener('scroll', marcaIndice, { passive: true });
    }
    marcaIndice();
    linksIndice.forEach(function (a) {
      a.addEventListener('click', function () {
        escolhido = document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
        marcaIndice();
        var d = a.closest('details');
        if (d) d.open = false;
      });
    });
    ['wheel', 'touchstart', 'keydown'].forEach(function (tipo) {
      window.addEventListener(tipo, function () { if (escolhido) { escolhido = null; } }, { passive: true });
    });
  }

  // v3. Voltar ao topo: aparece depois de 1,5 tela de rolagem
  var botaoTopo = document.querySelector('.voltar-topo');
  if (botaoTopo) {
    var pendenteTopo = false;
    var confereTopo = function () {
      pendenteTopo = false;
      botaoTopo.hidden = window.pageYOffset < window.innerHeight * 1.5;
    };
    window.addEventListener('scroll', function () {
      if (!pendenteTopo) { pendenteTopo = true; requestAnimationFrame(confereTopo); }
    }, { passive: true });
    botaoTopo.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: calmo ? 'auto' : 'smooth' });
      var alvo = document.getElementById('conteudo');
      if (alvo) {
        if (!alvo.hasAttribute('tabindex')) alvo.setAttribute('tabindex', '-1');
        alvo.focus({ preventScroll: true });
      }
    });
    confereTopo();
  }

  // v3. Glossário: o termo abre a definição (clique, toque ou Enter; Esc fecha; no computador, também ao parar o mouse)
  var termos = todos('button.termo');
  if (termos.length) {
    var pop = document.createElement('div');
    pop.className = 'termo-pop'; pop.id = 'termo-pop'; pop.hidden = true; pop.tabIndex = -1;
    pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-labelledby', 'termo-pop-titulo');
    pop.innerHTML = '<p class="tp-titulo" id="termo-pop-titulo"></p><p class="tp-def"></p>' +
      '<p class="tp-rodape"><a class="tp-link" href="#">Ver no glossário</a>' +
      '<button type="button" class="tp-fechar">Fechar</button></p>';
    document.body.appendChild(pop);
    var aviso = document.createElement('div');
    aviso.className = 'sr'; aviso.setAttribute('aria-live', 'polite');
    document.body.appendChild(aviso);
    var termoAberto = null, porMouse = false, tEntra = null, tSai = null;
    var mouseFino = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    var posiciona = function () {
      if (!termoAberto) return;
      if (window.matchMedia('(max-width: 600px)').matches) {
        pop.classList.add('folha');
        pop.style.removeProperty('left'); pop.style.removeProperty('top');
        return;
      }
      pop.classList.remove('folha');
      var r = termoAberto.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
      var largura = document.documentElement.clientWidth;
      var x = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), largura - w - 8);
      var y = r.bottom + 8;
      if (y + h > window.innerHeight - 8 && r.top - h - 8 > 8) y = r.top - h - 8;
      pop.style.setProperty('left', Math.round(x) + 'px');
      pop.style.setProperty('top', Math.round(y) + 'px');
    };
    var fechaTermo = function (devolve) {
      if (!termoAberto) return;
      var bt = termoAberto;
      termoAberto = null; pop.hidden = true;
      bt.setAttribute('aria-expanded', 'false');
      if (devolve) bt.focus();
    };
    var abreTermo = function (bt, comFoco) {
      if (termoAberto && termoAberto !== bt) fechaTermo(false);
      termoAberto = bt; porMouse = !comFoco;
      pop.querySelector('.tp-titulo').textContent = bt.getAttribute('data-termo') || bt.textContent;
      pop.querySelector('.tp-def').textContent = bt.getAttribute('data-def') || '';
      var link = pop.querySelector('.tp-link'), destino = bt.getAttribute('data-pagina');
      link.hidden = !destino;
      if (destino) link.setAttribute('href', destino);
      pop.hidden = false;
      bt.setAttribute('aria-expanded', 'true');
      posiciona();
      if (comFoco) {
        pop.focus();
        aviso.textContent = (bt.getAttribute('data-termo') || '') + ': ' + (bt.getAttribute('data-def') || '');
      }
    };
    termos.forEach(function (bt) {
      bt.setAttribute('aria-expanded', 'false');
      bt.setAttribute('aria-haspopup', 'dialog');
      bt.setAttribute('aria-controls', 'termo-pop');
      bt.addEventListener('click', function (ev) {
        ev.stopPropagation();
        if (termoAberto === bt && !porMouse) fechaTermo(true); else abreTermo(bt, true);
      });
      bt.addEventListener('mouseenter', function () {
        if (!mouseFino) return;
        clearTimeout(tSai);
        tEntra = setTimeout(function () { if (!termoAberto || porMouse) abreTermo(bt, false); }, 350);
      });
      bt.addEventListener('mouseleave', function () {
        clearTimeout(tEntra);
        if (porMouse) tSai = setTimeout(function () { if (porMouse) fechaTermo(false); }, 300);
      });
    });
    pop.addEventListener('mouseenter', function () { clearTimeout(tSai); });
    pop.addEventListener('mouseleave', function () {
      if (porMouse) tSai = setTimeout(function () { if (porMouse) fechaTermo(false); }, 300);
    });
    pop.addEventListener('click', function (ev) { ev.stopPropagation(); porMouse = false; });
    pop.querySelector('.tp-fechar').addEventListener('click', function () { fechaTermo(true); });
    pop.addEventListener('focusout', function (ev) {
      var para = ev.relatedTarget;
      if (termoAberto && para && !pop.contains(para) && para !== termoAberto) fechaTermo(false);
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && termoAberto) { ev.preventDefault(); fechaTermo(!porMouse || pop.contains(document.activeElement)); }
    });
    document.addEventListener('click', function () { if (termoAberto) fechaTermo(false); });
    window.addEventListener('resize', posiciona);
    window.addEventListener('scroll', function () { if (termoAberto) posiciona(); }, { passive: true });
  }
})();
"""


def _fontes_css():
    """Copia a fonte Fredoka do próprio MVP (static/) para site/assets/fonts e devolve o @font-face."""
    regras = []
    achadas = sorted(p for p in (MVP / 'static').rglob('*') if p.is_file() and 'fredoka' in p.name.lower()
                     and p.suffix.lower() in ('.woff2', '.woff', '.ttf'))
    destino = SITE / 'assets' / 'fonts'
    for p in achadas[:4]:
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, destino / p.name)
        for lic in p.parent.glob('OFL*'):
            shutil.copy2(lic, destino / lic.name)
        fmt = {'.woff2': 'woff2', '.woff': 'woff', '.ttf': 'truetype'}[p.suffix.lower()]
        nome = p.name.lower()
        peso = '300 700' if ('var' in nome or 'wght' in nome) else (
            '700' if 'bold' in nome and 'semi' not in nome else '600' if 'semi' in nome
            else '500' if 'medium' in nome else '400')
        regras.append(f"@font-face{{font-family:Fredoka;src:url('fonts/{p.name}') format('{fmt}');"
                      f"font-weight:{peso};font-display:swap}}")
    if not achadas:
        AVISOS.append('fonte Fredoka não encontrada em static/; o site usa a fonte do sistema')
    return '\n'.join(regras)


def _pagina(arquivo, titulo, sobretitulo, subtitulo, corpo, menu, ativo=None, cabecalho=True, pagina=None,
            glossario=True):
    """Monta a página. corpo: lista de blocos HTML (o primeiro é o hero quando cabecalho=False) ou texto."""
    pagina = pagina or {}
    partes = [corpo] if isinstance(corpo, str) else list(corpo)
    atual = ativo or arquivo
    itens = []
    for alvo, rotulo in menu:
        cur = ' aria-current="page"' if alvo == atual else ''
        itens.append(f'<li><a href="{esc(alvo)}"{cur}>{esc(rotulo)}</a></li>')
    navegacao = (_menu_trilha(arquivo, ativo) if TRILHA else
                 f'<nav aria-label="Páginas do site"><ul>{"".join(itens)}</ul></nav>')
    hoje = dt.datetime.now(ACRE).strftime('%d/%m/%Y')
    sobre = f'<p class="sobretitulo">{inline(sobretitulo)}</p>' if sobretitulo else ''
    sub = f'<p class="subtitulo">{inline(subtitulo)}</p>' if subtitulo else ''
    rodape = md(C.get('rodape_md'), 2) if C.get('rodape_md') else ''

    # Cabeça (título ou hero + resumo) e resto; o glossário passa pelos dois na ordem em que aparecem.
    resumo = _resumo_html(pagina.get('resumo'), arquivo) if pagina.get('resumo') else ''
    if cabecalho:
        cabeca = f'<div class="cabecalho-pagina">{sobre}<h1>{inline(titulo)}</h1>{sub}</div>' + resumo
        resto = partes
    else:
        cabeca = (partes[0] if partes else '') + resumo
        resto = partes[1:]
    SEP = '<!--lasi-indice-->'
    miolo = cabeca + SEP + '\n'.join(resto)
    if glossario and C.get('glossario'):
        miolo = aplicar_glossario(miolo, C['glossario'], 'glossario.html' if 'glossario.html' in PAGINAS else None)
    topo_indice = lado_indice = ''
    if _recurso('nesta_pagina', pagina):
        com_ids, titulos = ids_dos_titulos(miolo)
        if len(titulos) >= 3:
            miolo = com_ids
            topo_indice, lado_indice = _indice_html(titulos)
    chips = []
    if TRILHA:
        chips.append(_chip_passo(arquivo, ativo))
    if _recurso('tempo_leitura', pagina):
        minutos = max(1, round(palavras_visiveis(miolo) / 200))
        chips.append(f'<span class="chip">{_icone("relogio")}{minutos} min de leitura</span>')
    chips = ''.join(c for c in chips if c)
    meta = f'<div class="pagina-meta">{chips}</div>' if chips else ''
    miolo = miolo.replace(SEP, topo_indice, 1)
    fim = _anterior_proximo(arquivo) if TRILHA else ''
    if lado_indice:
        conteudo = (f'<main id="conteudo" class="tem-indice">\n{meta}<div class="pagina-grade"><div class="pagina-corpo">'
                    f'\n{miolo}\n{fim}</div>{lado_indice}</div>\n</main>')
    else:
        conteudo = f'<main id="conteudo">\n{meta}{miolo}\n{fim}\n</main>'
    subabas = _subabas(arquivo, ativo) if TRILHA else ''
    barra = _barra_trilha(arquivo) if TRILHA else ''
    voltar = (f'<button type="button" class="voltar-topo" hidden>{_icone("topo")}<span>Voltar ao topo</span></button>'
              if _recurso('voltar_topo') else '')
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
{MARCA}
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titulo)} · {esc(C.get('nome_curto'))} · LASI UFAC</title>
<meta name="description" content="{esc(C.get('descricao'))}">
<link rel="stylesheet" href="assets/site.css">
<script src="assets/site.js" defer></script>
</head>
<body>
<a class="pular" href="#conteudo">Pular para o conteúdo</a>
<header class="topo"><div class="topo-in">
<a class="marca" href="index.html"><span class="marca-sup">LASI · UFAC · Projeto {esc(C.get('sigla'))}</span>
<span class="marca-nome">{esc(C.get('nome_curto'))}</span></a>
{navegacao}
</div></header>
{subabas}{barra}
{conteudo}
{voltar}
<footer class="rodape"><div class="rodape-in">{rodape}
<p>Site estático de demonstração, gerado em {hoje} a partir do MVP. {inline(C.get('nota_dados', ''))}</p>
</div></footer>
</body>
</html>
"""


def gerar(com_pdf=False):
    global C
    C = json.loads((FONTE / 'conteudo.json').read_text(encoding='utf-8'))
    for chave in ('projeto', 'nome_curto', 'sigla', 'descricao', 'paginas'):
        if chave not in C:
            ERROS.append(f'conteudo.json sem "{chave}"')
    if ERROS:
        return
    PAGINAS.update(p['arquivo'] for p in C['paginas'])
    PAGINAS.update(p['arquivo'] for p in C.get('paginas_md') or [])
    glossario = C.get('glossario') or {}
    if glossario:
        if not isinstance(glossario, dict):
            ERROS.append('"glossario" deve ser um objeto {termo: definição}')
            return
        PAGINAS.add('glossario.html')
        for t, d in glossario.items():
            if len(re.findall(r'\w+', str(d))) > 30:
                AVISOS.append(f'glossário: a definição de "{t}" passa de 30 palavras')
    ROTULOS.clear()
    for p in C['paginas']:
        ROTULOS[p['arquivo']] = p.get('rotulo') or p.get('menu') or re.sub(r'[*`]', '', p['titulo'])
    for p in C.get('paginas_md') or []:
        rot = p.get('rotulo') or p.get('titulo')
        if not rot:
            origem = no_site(p['fonte'])
            m = re.search(r'^#\s+(.+?)\s*$', origem.read_text(encoding='utf-8'), re.M) if origem.is_file() else None
            rot = re.sub(r'[*`]', '', m.group(1)) if m else p['arquivo']
        ROTULOS[p['arquivo']] = rot
    gp = C.get('glossario_pagina') or {}
    if glossario:
        ROTULOS['glossario.html'] = gp.get('rotulo') or gp.get('menu') or gp.get('titulo') or 'Glossário'
    preparar_trilha()
    (SITE / 'assets').mkdir(parents=True, exist_ok=True)
    (SITE / 'assets' / 'site.css').write_text(_fontes_css() + CSS + CSS_V3 + CSS_V33 + CSS_LARGURAS, encoding='utf-8')
    (SITE / 'assets' / 'site.js').write_text(JS, encoding='utf-8')
    if com_pdf:
        gerar_pdf()
    _copiar_arquivos_custos()
    for item in C.get('arquivos') or []:
        origem, destino = no_site(item['de']), SITE / item['para']
        if not origem.is_file():
            ERROS.append(f'arquivo para copiar não encontrado: {item["de"]}')
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, destino)
        _COPIAS[str(origem)] = item['para']
    menu = [(p['arquivo'], p['menu']) for p in C['paginas'] if p.get('menu')]
    if glossario and gp.get('menu'):
        menu.append(('glossario.html', gp['menu']))
    geradas = set()
    for p in C['paginas']:
        corpo = []
        blocos = p.get('blocos') or []
        com_hero = bool(blocos) and blocos[0].get('tipo') == 'hero'
        for b in blocos:
            f = BLOCOS.get(b.get('tipo'))
            if f is None:
                ERROS.append(f'{p["arquivo"]}: bloco de tipo desconhecido "{b.get("tipo")}"')
                continue
            if b.get('tipo') == 'hero':
                b = dict(b, _titulo_pagina=p['titulo'])
            corpo.append(f(b))
        _avisar_paragrafos(p['arquivo'], ''.join(corpo))
        texto = _pagina(p['arquivo'], p['titulo'], p.get('sobretitulo'), p.get('subtitulo'), corpo, menu,
                        cabecalho=not com_hero, pagina=p)
        (SITE / p['arquivo']).write_text(texto, encoding='utf-8')
        geradas.add(p['arquivo'])
    if glossario:
        texto = _pagina('glossario.html', gp.get('titulo') or 'Glossário', gp.get('sobretitulo'),
                        gp.get('subtitulo') or 'Os termos técnicos deste site, em poucas palavras.',
                        pagina_glossario_blocos(), menu, ativo=gp.get('ativo_menu'), pagina=gp, glossario=False)
        (SITE / 'glossario.html').write_text(texto, encoding='utf-8')
        geradas.add('glossario.html')
    for p in C.get('paginas_md') or []:
        origem = no_site(p['fonte'])
        if not origem.is_file():
            ERROS.append(f'Markdown não encontrado: {p["fonte"]}')
            continue
        corpo, titulo = pagina_md_html(origem)
        texto = _pagina(p['arquivo'], p.get('titulo') or titulo, p.get('sobretitulo'), p.get('subtitulo'),
                        [f'<section class="bloco doc">{corpo}</section>'], menu, ativo=p.get('ativo_menu'), pagina=p)
        (SITE / p['arquivo']).write_text(texto, encoding='utf-8')
        geradas.add(p['arquivo'])
    for velho in SITE.glob('*.html'):
        if velho.name not in geradas and MARCA in velho.read_text(encoding='utf-8', errors='replace'):
            velho.unlink()


def gerar_pdf():
    origem = MVP / 'custos' / 'CUSTOS.md'
    if not origem.is_file():
        ERROS.append('custos/CUSTOS.md não encontrado para gerar o PDF')
        return
    if not C:
        C.update(json.loads((FONTE / 'conteudo.json').read_text(encoding='utf-8')))
    _PDF[0] = True
    try:
        corpo, titulo = pagina_md_html(origem)
    finally:
        _PDF[0] = False
    tmp = FONTE / '_pdf_custos.html'
    estilo = ('body{background:#fff;font-size:10pt}main{max-width:none;padding:0}h1{font-size:18pt}'
              'h2{font-size:12.5pt;margin-top:1.3em}table{font-size:8pt}.rolagem{overflow:visible}'
              'th,td{padding:.3rem .4rem}a{color:#4F51C4;word-break:break-word}tr,li{break-inside:avoid}')
    tmp.write_text(f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{esc(titulo)}</title>'
                   f'<link rel="stylesheet" href="../assets/site.css"><style>{estilo}</style></head><body><main>'
                   f'<p class="sobretitulo">LASI · UFAC · Projeto {esc(C.get("sigla"))}</p><h1>{esc(titulo)}</h1>'
                   f'{corpo}</main></body></html>', encoding='utf-8')
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        ERROS.append('Playwright não instalado: não deu para gerar o PDF')
        return
    rodape = (f'<div style="font-size:7.5px;color:#535670;width:100%;text-align:center;">LASI · UFAC · '
              f'{esc(C.get("projeto"))} · página <span class="pageNumber"></span> de <span class="totalPages"></span></div>')
    try:
        with sync_playwright() as p:
            navegador = None
            for canal in ('msedge', 'chrome', None):
                try:
                    navegador = p.chromium.launch(channel=canal) if canal else p.chromium.launch()
                    break
                except Exception:
                    continue
            if navegador is None:
                ERROS.append('nenhum navegador Chromium disponível para gerar o PDF')
                return
            pg = navegador.new_page()
            pg.goto(tmp.as_uri())
            pg.wait_for_load_state('networkidle')
            pg.pdf(path=str(origem.with_suffix('.pdf')), format='A4', print_background=True,
                   margin={'top': '15mm', 'bottom': '17mm', 'left': '13mm', 'right': '13mm'},
                   display_header_footer=True, header_template='<div></div>', footer_template=rodape)
            navegador.close()
    finally:
        tmp.unlink(missing_ok=True)
    print('PDF gerado:', origem.with_suffix('.pdf'))


def verificar():
    paginas = sorted(SITE.glob('*.html'))
    if not paginas:
        ERROS.append('nenhuma página .html em site/')
    for pg in paginas:
        t = pg.read_text(encoding='utf-8')
        if '\x00' in t:
            ERROS.append(f'{pg.name}: marcador interno sobrando')
        for attr, url in re.findall(r'\b(href|src|poster)="([^"]+)"', t):
            u = html.unescape(url)
            if u.startswith(('http:', 'https:')):
                if attr in ('src', 'poster') or re.search(r'<link[^>]+href="' + re.escape(url), t):
                    ERROS.append(f'{pg.name}: recurso carregado de fora do site: {u}')
                continue
            if u.startswith(('mailto:', '#', 'data:')):
                continue
            if not (SITE / u.split('#', 1)[0].split('?', 1)[0]).exists():
                ERROS.append(f'{pg.name}: link ou arquivo quebrado: {u}')
        for tag in re.findall(r'<img\b[^>]*>', t):
            if re.search(r'\salt=""', tag) or ' alt=' not in tag:
                AVISOS.append(f'{pg.name}: imagem sem texto alternativo')
        if t.count('<h1') != 1:
            AVISOS.append(f'{pg.name}: a página deve ter um único h1')
    total = sum(p.stat().st_size for p in SITE.rglob('*') if p.is_file() and '_fonte' not in p.parts)
    for a in AVISOS:
        print('AVISO:', a)
    for e in ERROS:
        print('ERRO:', e)
    print(f'{len(paginas)} páginas, {tamanho(total)} publicados (sem _fonte), {len(ERROS)} erros, {len(AVISOS)} avisos.')
    return 1 if ERROS else 0


def main():
    ap = argparse.ArgumentParser(description='Gera o site estático de demonstração do MVP.')
    ap.add_argument('--pdf', action='store_true', help='gera também custos/CUSTOS.pdf')
    ap.add_argument('--verificar', action='store_true', help='só confere o site já gerado')
    a = ap.parse_args()
    if not a.verificar:
        gerar(com_pdf=a.pdf)
    return verificar()


if __name__ == '__main__':
    sys.exit(main())
