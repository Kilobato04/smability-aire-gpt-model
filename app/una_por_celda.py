"""Una sola estación por celda de la malla. La oficial siempre queda; entre dos SMAA, la que mejor sigue a la oficial cercana."""
import numpy as np

BASE = "https://y4zwdmw7vf.execute-api.us-east-1.amazonaws.com/prod/api/air-quality/satation/"
VARIABLES = ("o3", "pm10", "pm25")
MINIMO = 12        # horas en común para medir la tendencia
EMPATE = 0.05      # diferencia de correlación que se toma como empate
MARGEN = 0.02      # grados fuera de la malla que todavía se aceptan


def es_smaa(e):
    return str(e.get("id") or "").startswith("SMAA")


def historial(get, id_, variable):
    """{hora: valor} de las últimas 36 h; vacío si la estación no mide esa variable."""
    try:
        r = get(f"{BASE}{id_}/historical/36h?variable={variable}", timeout=10)
        if r.status_code != 200:
            return {}
        return {d["timestamp"]: float(d["value"]) for d in r.json().get("data") or [] if d.get("value") is not None}
    except Exception:
        return {}


def tendencia(equipo, oficial):
    """(correlación media con la oficial, horas con datos). Sin horas suficientes, la correlación es -1."""
    rs = []
    for v in VARIABLES:
        a, b = equipo.get(v) or {}, oficial.get(v) or {}
        h = sorted(set(a) & set(b))
        x, y = [a[t] for t in h], [b[t] for t in h]
        if len(h) >= MINIMO and np.std(x) > 0 and np.std(y) > 0:
            rs.append(float(np.corrcoef(x, y)[0, 1]))
    return (float(np.mean(rs)) if rs else -1.0), sum(len(equipo.get(v) or {}) for v in VARIABLES)


def una_por_celda(estaciones, grid_lat, grid_lon, get):
    """Lista de estaciones sin repetir celda y sin SMAA fuera de la malla o sin dato vigente. No cambia ningún valor."""
    lat, lon = np.asarray(grid_lat, dtype=float), np.asarray(grid_lon, dtype=float)
    celdas = {}
    for e in estaciones:
        if e.get("lat") is None or e.get("lon") is None:
            continue
        if es_smaa(e):
            fuera = not (lat.min() - MARGEN <= e["lat"] <= lat.max() + MARGEN and lon.min() - MARGEN <= e["lon"] <= lon.max() + MARGEN)
            if fuera or e.get("estado") not in (None, "current"):
                print(f"   ⏭️ {e['id']}: {'fuera de la malla' if fuera else 'sin dato vigente'}")
                continue
        celdas.setdefault(int(np.argmin((lat - e["lat"]) ** 2 + (lon - e["lon"]) ** 2)), []).append(e)

    oficiales, quedan = [e for e in estaciones if not es_smaa(e) and e.get("lat") is not None and e.get("lon") is not None], []
    for grupo in celdas.values():
        ofi, smaa = [e for e in grupo if not es_smaa(e)], [e for e in grupo if es_smaa(e)]
        if ofi:                                   # dos oficiales en una celda se quedan como antes
            quedan += ofi
        elif len(smaa) == 1:
            quedan += smaa
        else:
            quedan.append(mejor(smaa, oficiales, get))
        fuera = [e["id"] for e in grupo if not any(e is q for q in quedan)]
        if fuera:
            print(f"   ⏭️ Misma celda: queda {[e['id'] for e in grupo if any(e is q for q in quedan)]}, sale {fuera}")
    orden = {id(e): i for i, e in enumerate(estaciones)}
    return sorted(quedan, key=lambda e: orden[id(e)])


def mejor(smaa, oficiales, get):
    """Entre dos SMAA, la mejor tendencia contra la oficial más cercana que mide lo mismo. Si empatan, la de más horas."""
    ref = {}
    for v in VARIABLES:
        cerca = sorted((o for o in oficiales if o.get(f"{v}_real") is not None), key=lambda o: (o["lat"] - smaa[0]["lat"]) ** 2 + (o["lon"] - smaa[0]["lon"]) ** 2)
        ref[v] = historial(get, cerca[0]["id"], v) if cerca else {}
    notas = [(e, *tendencia({v: historial(get, e["id"], v) for v in VARIABLES}, ref)) for e in smaa]
    tope = max(n[1] for n in notas)
    return max((n for n in notas if tope - n[1] <= EMPATE), key=lambda n: (n[2], n[1]))[0]
