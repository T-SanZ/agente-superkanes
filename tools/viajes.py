"""Demo S9 · Altura Viajes (marca ficticia): buscar vuelos y paquetes turísticos.

INVENTARIO SIMULADO: horarios y tarifas se generan de forma determinista a partir de (origen, destino, fecha),
así la demo es repetible y no depende de una API externa en vivo. Los paquetes salen de data/viajes/paquetes.json.
Las mismas reglas de toda herramienta del curso: argumentos validados con Pydantic, errores para humanos (ToolError).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from tools.base import Tool, ToolError
from tools.calendario import hoy

CIUDADES = {
    "BOG": "Bogotá", "MDE": "Medellín", "CLO": "Cali", "CTG": "Cartagena", "SMR": "Santa Marta",
    "ADZ": "San Andrés", "PEI": "Pereira", "BAQ": "Barranquilla",
    "LIM": "Lima", "CUZ": "Cusco", "CUN": "Cancún", "PTY": "Ciudad de Panamá", "MIA": "Miami", "MAD": "Madrid",
}
# minutos de vuelo directo y tarifa base (COP por persona, tarifa Básica) desde/hacia Bogotá
RUTAS = {
    "MDE": (55, 189_000), "CLO": (60, 199_000), "CTG": (85, 249_000), "SMR": (90, 259_000),
    "ADZ": (115, 389_000), "PEI": (50, 179_000), "BAQ": (85, 239_000),
    "LIM": (200, 780_000), "CUZ": (330, 1_150_000), "CUN": (230, 1_090_000), "PTY": (115, 690_000),
    "MIA": (225, 1_250_000), "MAD": (600, 2_890_000),
}
TARIFAS = [("Básica", 1.0, "Solo artículo personal · sin cambios"),
           ("Clásica", 1.32, "Maleta de 23 kg · cambios con cargo"),
           ("Flex", 1.75, "Maleta de 23 kg · cambios sin cargo · reembolsable")]
PAQUETES = Path(__file__).resolve().parent.parent / "data" / "viajes" / "paquetes.json"


def _ruta(origen: str, destino: str) -> tuple[int, int, bool]:
    """(minutos, tarifa base, directo). Si ninguno es BOG, conecta por Bogotá."""
    if origen == "BOG" or destino == "BOG":
        m, p = RUTAS[destino if origen == "BOG" else origen]
        return m, p, True
    (m1, p1), (m2, p2) = RUTAS[origen], RUTAS[destino]
    return m1 + m2 + 75, int((p1 + p2) * 0.8), False


class VuelosArgs(BaseModel):
    origen: str = Field(description="Código IATA de origen, p. ej. BOG, MDE, CLO")
    destino: str = Field(description="Código IATA de destino, p. ej. CTG, ADZ, CUN, MAD")
    fecha: date = Field(description="Fecha de ida en formato AAAA-MM-DD")
    pasajeros: int = Field(default=1, ge=1, le=9, description="Número de pasajeros (1 a 9)")

    @field_validator("origen", "destino")
    @classmethod
    def _iata(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in CIUDADES:
            raise ValueError(f"código no disponible; usa uno de {', '.join(CIUDADES)}")
        return v


def buscar_vuelos(origen: str, destino: str, fecha: date, pasajeros: int = 1) -> dict:
    if origen == destino:
        raise ToolError("el origen y el destino son la misma ciudad")
    if fecha < hoy():
        raise ToolError(f"la fecha {fecha.isoformat()} ya pasó; elige una a partir de {hoy().isoformat()}")
    if fecha > hoy() + timedelta(days=330):
        raise ToolError("solo vendemos vuelos hasta 330 días adelante")
    minutos, base, directo = _ruta(origen, destino)
    semilla = int(hashlib.sha256(f"{origen}{destino}{fecha}".encode()).hexdigest(), 16)
    temporada = 1.35 if fecha.month in (12, 1, 6, 7) else 1.0
    finde = 1.12 if fecha.weekday() in (4, 6) else 1.0
    vuelos = []
    for i, salida_h in enumerate(sorted({5 + (semilla >> (8 * k)) % 17 for k in range(4)})):
        salida = salida_h * 60 + ((semilla >> (3 * i)) % 4) * 15
        llegada = salida + minutos
        ocupacion = 1 + ((semilla >> (5 * i)) % 30) / 100            # tarifas distintas por horario
        precio = round(base * temporada * finde * ocupacion, -3)
        vuelos.append({
            "vuelo": f"AL {100 + (semilla >> (7 * i)) % 900}",
            "sale": f"{salida // 60 % 24:02d}:{salida % 60:02d}",
            "llega": f"{llegada // 60 % 24:02d}:{llegada % 60:02d}" + (" +1" if llegada >= 1440 else ""),
            "duracion_min": minutos,
            "escalas": 0 if directo else 1,
            "via": None if directo else "BOG",
            "sillas_libres": 2 + (semilla >> (4 * i)) % 9,
            "tarifas": [{"nombre": n, "precio_por_persona": int(round(precio * f, -3)),
                         "total": int(round(precio * f, -3)) * pasajeros, "incluye": d} for n, f, d in TARIFAS],
        })
    return {"origen": origen, "origen_ciudad": CIUDADES[origen], "destino": destino, "destino_ciudad": CIUDADES[destino],
            "fecha": fecha.isoformat(), "pasajeros": pasajeros, "moneda": "COP",
            "temporada_alta": temporada > 1, "vuelos": vuelos, "aviso": "Inventario de demostración: no son vuelos reales."}


class PaquetesArgs(BaseModel):
    destino: str | None = Field(default=None, description="Ciudad o código IATA del destino; vacío = todos")
    presupuesto_max: int | None = Field(default=None, ge=0, description="Precio máximo por persona en COP")
    tipo: str | None = Field(default=None, description="playa, cultura, naturaleza o ciudad; vacío = todos")
    viajeros: int = Field(default=2, ge=1, le=9, description="Número de viajeros")


def buscar_paquetes(destino: str | None = None, presupuesto_max: int | None = None,
                    tipo: str | None = None, viajeros: int = 2) -> dict:
    try:
        catalogo = json.loads(PAQUETES.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ToolError(f"el catálogo de paquetes no está disponible ({type(exc).__name__})")
    q = (destino or "").strip().lower()
    res = [p for p in catalogo
           if (not q or q in p["destino"].lower() or q == p["iata"].lower())
           and (presupuesto_max is None or p["precio_por_persona"] <= presupuesto_max)
           and (not tipo or tipo.strip().lower() == p["tipo"])]
    res.sort(key=lambda p: p["precio_por_persona"])
    for p in res:
        p["total"] = p["precio_por_persona"] * viajeros
    return {"viajeros": viajeros, "moneda": "COP", "paquetes": res[:6],
            "aviso": "Catálogo de demostración: precios ficticios."}


BUSCAR_VUELOS = Tool(
    name="buscar_vuelos",
    description=("Busca vuelos de Altura para una fecha: horarios, duración, escalas y precio por tarifa "
                 "(Básica, Clásica, Flex). Úsala cuando pidan vuelos, horarios o precios de un trayecto. "
                 f"Ciudades: {', '.join(f'{k} {v}' for k, v in CIUDADES.items())}."),
    args=VuelosArgs,
    fn=buscar_vuelos,
)

BUSCAR_PAQUETES = Tool(
    name="buscar_paquetes",
    description=("Busca paquetes turísticos (vuelo + hotel + extras) por destino, presupuesto por persona "
                 "o tipo de viaje (playa, cultura, naturaleza, ciudad). Úsala cuando pidan paquetes, "
                 "planes, vacaciones o ideas de viaje."),
    args=PaquetesArgs,
    fn=buscar_paquetes,
)
