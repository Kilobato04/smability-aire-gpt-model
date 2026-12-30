"""python -m unittest discover -s pruebas"""
import json, math, os, sys, unittest
RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, RAIZ)
from app.una_por_celda import una_por_celda

with open(os.path.join(RAIZ, "app/geograficos/malla_valle_mexico_final.geojson")) as f:
    MALLA = [x["geometry"]["coordinates"] for x in json.load(f)["features"]]
LAT, LON = [c[1] for c in MALLA], [c[0] for c in MALLA]


def est(id_, lat, lon, **k):
    return {"id": id_, "name": id_, "estado": "current", "lat": lat, "lon": lon, "o3_real": 20.0, "pm10_real": 30.0, "pm25_real": 10.0, **k}


BJU = est("BJU", 19.371612, -99.158969)
S009 = est("SMAA_009", 19.367014, -99.155942, o3_real=None)
S004 = est("SMAA_004", 19.409990, -99.186989)
S099 = est("SMAA_099", 19.411000, -99.186000)     # misma celda que 004


def api(series):
    """series[id] = función de la hora; responde como la API de aire"""
    class R:
        def __init__(self, d): self.d, self.status_code = d, 200 if d is not None else 404
        def json(self): return {"data": self.d}
    def get(url, timeout):
        f = series.get(url.split("/satation/")[1].split("/")[0])
        return R([{"timestamp": f"h{h:02d}", "value": f(h)} for h in range(36) if f(h) is not None] if f else None)
    return get


def sin_api(url, timeout):
    raise AssertionError("no debía consultar la API")


class Celdas(unittest.TestCase):
    def ids(self, L, get=sin_api): return [e["id"] for e in una_por_celda(L, LAT, LON, get)]

    def test_oficial_manda_en_cualquier_orden(self):
        self.assertEqual(self.ids([BJU, S009, S004]), ["BJU", "SMAA_004"])
        self.assertEqual(self.ids([S004, S009, BJU]), ["SMAA_004", "BJU"])

    def test_smaa_sola_se_queda_con_sus_valores(self):
        self.assertIs(una_por_celda([S009], LAT, LON, sin_api)[0], S009)

    def test_dos_smaa_queda_la_de_mejor_tendencia(self):
        onda = lambda h: 30 + 20 * math.sin(h / 4)
        get = api({"BJU": onda, "SMAA_004": lambda h: 5 + 2 * onda(h), "SMAA_099": lambda h: 30 + 20 * math.cos(h / 4)})
        self.assertEqual(self.ids([BJU, S004, S099], get), ["BJU", "SMAA_004"])
        self.assertEqual(self.ids([BJU, S099, S004], get), ["BJU", "SMAA_004"])

    def test_empate_gana_la_de_mas_horas(self):
        onda = lambda h: 30 + 20 * math.sin(h / 4)
        get = api({"BJU": onda, "SMAA_004": lambda h: onda(h) if h < 20 else None, "SMAA_099": onda})
        self.assertEqual(self.ids([BJU, S004, S099], get), ["BJU", "SMAA_099"])

    def test_si_la_api_falla_queda_una(self):
        def get(url, timeout): raise OSError()
        self.assertEqual(len(self.ids([S004, S099], get)), 1)

    def test_smaa_lejos_o_sin_dato_vigente_sale(self):
        self.assertEqual(self.ids([BJU, est("SMAA_017", 2.95, -76.70), {**S004, "estado": "offline"}]), ["BJU"])


if __name__ == "__main__":
    unittest.main()
