"""Geometria simples para o campus (alguns quilômetros): distâncias, polígonos e projeções.

Coordenadas sempre em (longitude, latitude), na ordem do GeoJSON. Para medir em metros usamos uma
projeção local (equirretangular) em torno do campus Rio Branco, com erro bem menor que 1% nessa escala.
"""
import math

# centro aproximado do campus Rio Branco (relação 9579465 do OSM)
LON0, LAT0 = -67.8657, -9.9549
KX = 111320.0 * math.cos(math.radians(LAT0))  # metros por grau de longitude
KY = 110540.0                                  # metros por grau de latitude
RAIO_TERRA = 6371008.8


def xy(p):
    """(lon, lat) -> (x, y) em metros em relação ao centro do campus."""
    return ((p[0] - LON0) * KX, (p[1] - LAT0) * KY)


def lonlat(q):
    """(x, y) em metros -> (lon, lat)."""
    return (q[0] / KX + LON0, q[1] / KY + LAT0)


def distancia(a, b):
    """Distância em metros entre dois pontos (lon, lat), pela fórmula de haversine."""
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * RAIO_TERRA * math.asin(min(1.0, math.sqrt(h)))


def rumo(a, b):
    """Direção de a para b em graus (0 = norte, 90 = leste), na projeção local."""
    (x1, y1), (x2, y2) = xy(a), xy(b)
    return math.degrees(math.atan2(x2 - x1, y2 - y1)) % 360


def ponto_no_anel(p, anel):
    """Teste do raio (par ou ímpar). anel: lista de (lon, lat), fechada ou não."""
    x, y = p
    dentro = False
    n = len(anel)
    for i in range(n):
        x1, y1 = anel[i]
        x2, y2 = anel[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < xc:
                dentro = not dentro
    return dentro


def ponto_no_poligono(p, poligono):
    """poligono: [anel_externo, buraco1, ...]. Dentro do externo e fora dos buracos."""
    if not poligono or not ponto_no_anel(p, poligono[0]):
        return False
    return not any(ponto_no_anel(p, buraco) for buraco in poligono[1:])


def area_centroide(anel):
    """Área (m²) e centroide (lon, lat) de um anel."""
    pts = [xy(p) for p in anel]
    if pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        c = x1 * y2 - x2 * y1
        a += c
        cx += (x1 + x2) * c
        cy += (y1 + y2) * c
    a /= 2.0
    if abs(a) < 1e-9:
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        return 0.0, lonlat((mx, my))
    return abs(a), lonlat((cx / (6 * a), cy / (6 * a)))


def projetar_no_segmento(p, a, b):
    """Ponto de a-b mais perto de p. Devolve (distância em m, t entre 0 e 1, ponto (lon, lat))."""
    (px, py), (ax, ay), (bx, by) = xy(p), xy(a), xy(b)
    dx, dy = bx - ax, by - ay
    comp2 = dx * dx + dy * dy
    t = 0.0 if comp2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / comp2))
    qx, qy = ax + t * dx, ay + t * dy
    return math.hypot(px - qx, py - qy), t, lonlat((qx, qy))


def distancia_ao_poligono(p, poligono):
    """0 se p está dentro; senão, a distância em metros até a borda mais próxima."""
    if ponto_no_poligono(p, poligono):
        return 0.0
    melhor = float('inf')
    for anel in poligono:
        for a, b in zip(anel, anel[1:] + anel[:1]):
            d, _, _ = projetar_no_segmento(p, a, b)
            melhor = min(melhor, d)
    return melhor


def comprimento(coords):
    return sum(distancia(a, b) for a, b in zip(coords, coords[1:]))


def limites(coords):
    """[[lat_min, lon_min], [lat_max, lon_max]] (ordem do Leaflet)."""
    lons = [c[0] for c in coords]
    lats = [c[1] for c in coords]
    return [[min(lats), min(lons)], [max(lats), max(lons)]]


def simplificar(coords, tolerancia_m=0.8):
    """Douglas-Peucker com tolerância em metros. Mantém o primeiro e o último ponto."""
    if len(coords) <= 2:
        return list(coords)
    manter = [False] * len(coords)
    manter[0] = manter[-1] = True
    pilha = [(0, len(coords) - 1)]
    while pilha:
        i, j = pilha.pop()
        maior, idx = 0.0, None
        for k in range(i + 1, j):
            d, _, _ = projetar_no_segmento(coords[k], coords[i], coords[j])
            if d > maior:
                maior, idx = d, k
        if idx is not None and maior > tolerancia_m:
            manter[idx] = True
            pilha += [(i, idx), (idx, j)]
    return [c for c, m in zip(coords, manter) if m]
