"""Câmera: o QR da porta, o guia com câmera e o guia 3D num lugar só (rodada 5, agente Descoberta, 08/12/2026).

Pedido do usuário: "todas aquelas coisas que pedir em AR e tals do mapa onde estão?". Antes, o guia com câmera ficava
numa aba de "Como chegar", o guia 3D só aparecia pela página de um lugar com história e não havia leitor de QR no site.
Agora:
- /camera: três opções grandes (ler o QR da porta, ir com a câmera, guia 3D). No computador, "Funciona no celular", o QR
  deste endereço para abrir no celular e uma prévia de cada opção.
- /camera/qr: leitor de QR no navegador (BarcodeDetector, onde existe) e o código da placa digitado (funciona sem
  JavaScript). O QR do mapa leva a /q/<código>, que abre a sala ou o prédio com o guia 3D e o "Você está aqui".
- /camera/guia-3d: os lugares com guia 3D publicado (a mesma regra de holograma.oferta) e como abrir pelo QR.
- Selo "Guia 3D" (templates/camera_selo.html) nas listas, nas páginas de sala e prédio e no cartão do prédio no 3D.
A câmera só é liberada (Permissions-Policy) em /camera/qr; nada é gravado nem enviado.
"""
import re

from flask import Blueprint, Response, current_app, g, redirect, render_template, request, url_for

import icones
import seguranca

# ícones Lucide (ISC) que estas telas usam; setdefault não troca os que outros módulos já registraram
for _nome, _svg in {
    'camera': "<path d='M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z'/><circle cx='12' cy='13' r='3'/>",
    'scan-line': "<path d='M3 7V5a2 2 0 0 1 2-2h2'/><path d='M17 3h2a2 2 0 0 1 2 2v2'/><path d='M21 17v2a2 2 0 0 1-2 2h-2'/><path d='M7 21H5a2 2 0 0 1-2-2v-2'/><path d='M7 12h10'/>",
    'satellite': "<path d='M13 7 9 3 5 7l4 4'/><path d='m17 11 4 4-4 4-4-4'/><path d='m8 12 4 4 6-6-4-4Z'/><path d='m16 8 3-3'/><path d='M9 21a6 6 0 0 0-6-6'/>",
    'layers': "<path d='m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z'/><path d='m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65'/><path d='m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65'/>",
    'box': "<path d='M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z'/><path d='m3.3 7 8.7 5 8.7-5'/><path d='M12 22V12'/>",
    'bath': "<path d='M10 4 8 6'/><path d='M17 19v2'/><path d='M2 12h20'/><path d='M7 19v2'/><path d='M9 5 7.621 3.621A2.121 2.121 0 0 0 4 5v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5'/>",
    'flag': "<path d='M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528'/>",
    'sparkles': "<path d='M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z'/>",
    'scroll': "<path d='M19 17V5a2 2 0 0 0-2-2H4'/><path d='M8 21h12a2 2 0 0 0 2-2v-1a1 1 0 0 0-1-1H11a1 1 0 0 0-1 1v1a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v2a1 1 0 0 0 1 1h3'/>",
}.items():
    icones.SVG.setdefault(_nome, _svg)

bp = Blueprint('camera', __name__)
CODIGO = re.compile(r'Q\d{4,6}')
# Rotas do agente Salas (as notas internas da equipe): "Ir para uma sala" e a busca "Para onde você vai?". Se ainda não
# existirem no app, o cabeçalho e a página inicial usam a rota a pé e a busca de sempre.
SALAS = {'ir': 'ir.inicio', 'busca': 'ir.inicio', 'eps': ('ir.',)}
PREVIAS = {'qr': 'camera/previa-qr.webp', 'ar': 'camera/previa-ar.webp', 'guia': 'camera/previa-guia-3d.webp'}


# =============================================================================================== guias publicados
def guias_publicos():
    """{(tipo, chave): lugar} dos lugares com guia 3D que o público vê: história publicada num lugar público e guia que
    não foi retirado do ar (a mesma regra de holograma.oferta). Uma consulta por pedido (fica em g)."""
    if 'camera_guias' in g:
        return g.camera_guias
    import historias
    import holograma
    saida = {}
    try:
        pubs = historias.publicadas()
    except Exception:  # noqa: BLE001  banco sem as tabelas das histórias (cópia antiga)
        pubs = []
    for h in pubs:
        k = (h['alvo_tipo'], h['alvo_chave'])
        if k in saida or not holograma.oferta(*k):     # a mesma regra do convite "Ver o guia"
            continue
        lugar = historias.lugar(*k)
        if not lugar or not lugar['publico']:
            continue
        predio = lugar.get('predio')
        saida[k] = {'tipo': k[0], 'chave': k[1], 'nome': lugar['nome'], 'tipo_nome': lugar.get('tipo_nome') or '',
                    'predio': getattr(predio, 'nome', '') if predio is not None and k[0] != 'local' else '',
                    'url_lugar': lugar['url'], 'url_guia': url_for('holograma.ver', tipo=k[0], chave=k[1]),
                    'historia': h['titulo']}
    g.camera_guias = saida
    return saida


def tem_guia(tipo, chave):
    return (tipo, chave) in guias_publicos()


def guia_de(tipo, chave):
    return guias_publicos().get((tipo, chave))


# =============================================================================================== rotas do agente Salas
def rota_salas(nome):
    """Endpoint do agente Salas, se o app já tem; senão None."""
    ep = SALAS.get(nome)
    return ep if ep and ep in current_app.view_functions else None


def ir_url(**args):
    """Endereço de "Ir para uma sala": a página do agente Salas ou, enquanto ela não existe, a rota a pé."""
    ep = rota_salas('ir')
    return url_for(ep, **args) if ep else url_for('publico.rota', **args)


def eh_de_salas(ep):
    return bool(ep) and any(ep.startswith(p) for p in SALAS['eps'])


def endereco_publico():
    """Endereço que vai no QR da página (o mesmo dos QR das portas: configuração, BASE_URL ou o endereço atual)."""
    import acesso
    return acesso.base_url()


# =============================================================================================== páginas
@bp.get('/camera')
def inicio():
    import qr
    endereco = endereco_publico() + url_for('camera.inicio')
    return render_template('camera.html', qr_svg=qr.svg(endereco, escala=4, borda=2, titulo='QR code desta página'),
                           endereco=endereco, so_neste_computador=endereco.startswith(('http://127.', 'http://localhost', 'http://[::1]')),
                           n_guias=len(guias_publicos()), PREVIAS=PREVIAS)


@bp.get('/camera/qr')
def leitor():
    """Leitor de QR. ?codigo=Q0001 (o código impresso embaixo do QR) leva à sala ou ao prédio, também sem JavaScript."""
    codigo = (request.args.get('codigo') or '').strip().upper().replace(' ', '')
    erro = ''
    if codigo:
        if CODIGO.fullmatch(codigo):
            return redirect(url_for('publico.qr_curto', codigo=codigo))
        erro = 'Código inválido. Ele começa com Q e tem 4 a 6 números, por exemplo Q0001.'
    return render_template('camera_qr.html', codigo=codigo, erro=erro)


@bp.get('/camera/guia-3d')
def guias():
    lista = sorted(guias_publicos().values(), key=lambda x: (x['tipo'] != 'local', x['nome']))
    return render_template('camera_guias.html', lista=lista)


@bp.after_request
def cabecalhos_da_rota(resposta):
    """Só o leitor de QR usa a câmera (o resto do site continua com camera=())."""
    if request.endpoint == 'camera.leitor' and resposta.status_code < 400:
        import ar
        padrao = seguranca.cabecalhos(Response())
        resposta.headers['Permissions-Policy'] = ar.politica_permissoes(padrao.headers['Permissions-Policy'], {'camera': '(self)'})
    return resposta


@bp.record_once
def _registrar(estado):
    import uso
    app = estado.app
    uso.PAGINAS.update({'camera.inicio', 'camera.leitor', 'camera.guias'})
    app.jinja_env.globals.update(tem_guia=tem_guia, guia_de=guia_de, ir_url=ir_url, rota_salas=rota_salas, eh_de_salas=eh_de_salas)
