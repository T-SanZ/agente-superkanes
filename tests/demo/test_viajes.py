"""S9 demo · Altura: las herramientas de viajes validan, fallan con mensajes para humanos y son deterministas."""
import json
from datetime import timedelta

from tools.base import Registry
from tools.calendario import hoy
from tools.viajes import BUSCAR_PAQUETES, BUSCAR_VUELOS, buscar_vuelos

R = Registry().add(BUSCAR_VUELOS).add(BUSCAR_PAQUETES)
MANANA = (hoy() + timedelta(days=20)).isoformat()


def test_vuelos_deterministas_y_con_tres_tarifas():
    a = json.loads(R.execute("buscar_vuelos", json.dumps({"origen": "bog", "destino": "CTG", "fecha": MANANA, "pasajeros": 2})))
    b = json.loads(R.execute("buscar_vuelos", json.dumps({"origen": "BOG", "destino": "CTG", "fecha": MANANA, "pasajeros": 2})))
    assert a == b and a["vuelos"]
    v = a["vuelos"][0]
    assert [t["nombre"] for t in v["tarifas"]] == ["Básica", "Clásica", "Flex"]
    assert v["tarifas"][0]["total"] == v["tarifas"][0]["precio_por_persona"] * 2


def test_vuelo_sin_bogota_hace_escala():
    r = buscar_vuelos("MDE", "CTG", hoy() + timedelta(days=10))
    assert all(v["escalas"] == 1 and v["via"] == "BOG" for v in r["vuelos"])


def test_errores_para_humanos():
    assert "error" in json.loads(R.execute("buscar_vuelos", json.dumps({"origen": "XXX", "destino": "CTG", "fecha": MANANA})))
    pasado = (hoy() - timedelta(days=1)).isoformat()
    assert "ya pasó" in json.loads(R.execute("buscar_vuelos", json.dumps({"origen": "BOG", "destino": "CTG", "fecha": pasado})))["error"]


def test_paquetes_filtran_por_presupuesto_y_tipo():
    r = json.loads(R.execute("buscar_paquetes", json.dumps({"presupuesto_max": 3000000, "tipo": "playa"})))
    assert r["paquetes"] and all(p["precio_por_persona"] <= 3000000 and p["tipo"] == "playa" for p in r["paquetes"])
