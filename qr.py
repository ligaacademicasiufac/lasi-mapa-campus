"""QR codes em SVG com a biblioteca segno (gerados no servidor, sem serviço externo)."""
import io

import segno
from markupsafe import Markup


def svg(texto, escala=4, borda=2, titulo=''):
    """SVG pronto para colocar no HTML (sem declaração XML). Correção de erro nível M (15%)."""
    codigo = segno.make(texto, error='m', boost_error=False)
    saida = codigo.svg_inline(scale=escala, border=borda, dark='#1c1c1f', light='#ffffff', title=titulo or None)
    return Markup(saida)


def svg_arquivo(texto, escala=10, borda=4):
    """Arquivo SVG completo (para baixar e mandar para a gráfica)."""
    codigo = segno.make(texto, error='m', boost_error=False)
    buf = io.BytesIO()
    codigo.save(buf, kind='svg', scale=escala, border=borda, dark='#000000', light='#ffffff', xmldecl=True)
    return buf.getvalue()
