"""Herramienta EXTERNA: festivos de Colombia con la API pública Nager.Date (sin llave).

    GET https://date.nager.at/api/v3/PublicHolidays/2026/CO

Una API externa falla de formas que tu código no controla: tarda, se cae, cambia.
Por eso: timeout corto, errores traducidos a un mensaje para humanos, y en las pruebas
un SIMULADOR (tests/fake_holidays.py), nunca la API real.
"""
from __future__ import annotations

import os

import httpx
from pydantic import BaseModel, Field

from tools.base import Tool, ToolError

TIMEOUT_S = 5.0


def base_url() -> str:
    return os.getenv("HOLIDAYS_API_URL", "https://date.nager.at").rstrip("/")


# ---------- RETO 1 · validar ANTES de llamar la API ----------
class FestivosArgs(BaseModel):
    anio: int = Field(ge=2020, le=2035, description="Año de cuatro dígitos, por ejemplo 2026")
    mes: int | None = Field(default=None, ge=1, le=12, description="Mes de 1 a 12. Si no se da, todo el año.")


# ---------- RETO 2 · llamar la API y traducir cada falla ----------
def festivos_colombia(anio: int, mes: int | None = None) -> list[dict]:
    url = f"{base_url()}/api/v3/PublicHolidays/{anio}/CO"
    try:
        r = httpx.get(url, timeout=TIMEOUT_S)
    except httpx.TimeoutException:
        raise ToolError(f"la API de festivos no respondió en {TIMEOUT_S:.0f} s; intenta más tarde") from None
    except httpx.HTTPError:
        raise ToolError("no hay conexión con la API de festivos") from None
    if r.status_code == 404:
        raise ToolError(f"la API no tiene festivos de Colombia para {anio}")
    if r.status_code >= 500:
        raise ToolError(f"la API de festivos está caída (HTTP {r.status_code}); intenta más tarde")
    if r.status_code != 200:
        raise ToolError(f"la API de festivos respondió HTTP {r.status_code}")
    dias = [{"fecha": d["date"], "nombre": d.get("localName") or d.get("name")} for d in r.json()]
    if mes is not None:
        dias = [d for d in dias if int(d["fecha"][5:7]) == mes]
    return dias


FESTIVOS = Tool(
    name="festivos_colombia",
    description=("Lista los días festivos oficiales de Colombia de un año (y opcionalmente de un mes). "
                 "Úsala cuando pregunten si un día es festivo, si hay clase o trabajo en una fecha, "
                 "o cuándo es el próximo puente."),
    args=FestivosArgs,
    fn=festivos_colombia,
)
