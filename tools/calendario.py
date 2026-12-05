"""Herramienta INTERNA: el calendario del bootcamp (datos que tú controlas, sin red).

¿Por qué no basta con el RAG? Porque «la próxima sesión» depende de la fecha de HOY,
y la fecha de hoy no está en ningún documento. Una herramienta sí puede calcularla.
"""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from tools.base import Tool, ToolError

BOGOTA = ZoneInfo("America/Bogota")

SESIONES = [
    ("S1", "2026-11-13", "18:30", "Tu primer agente"),
    ("S2", "2026-11-14", "09:00", "RAG de punta a punta"),
    ("S3", "2026-11-14", "14:00", "Tu RAG como API"),
    ("S4", "2026-11-20", "18:30", "Herramientas (tool calling) y deploy por equipo"),
    ("S5", "2026-11-21", "09:00", "Memoria y LangGraph"),
    ("S6", "2026-11-21", "14:00", "Evaluación y seguridad"),
    ("S7", "2026-11-27", "18:30", "Servicios gestionados de Azure"),
    ("S8", "2026-11-28", "09:00", "Imagen, observabilidad y costo"),
    ("S9", "2026-11-28", "14:00", "Demos finales"),
]


def hoy() -> date:
    return datetime.now(BOGOTA).date()


# ---------- BASE 1 · el contrato de la herramienta ----------
class ProximaSesionArgs(BaseModel):
    fecha: str | None = Field(
        default=None,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Fecha desde la que se busca, en formato AAAA-MM-DD. Si no se da, se usa hoy.",
    )


def proxima_sesion(fecha: str | None = None) -> dict:
    try:
        desde = date.fromisoformat(fecha) if fecha else hoy()
    except ValueError:
        raise ToolError(f"la fecha {fecha} no existe en el calendario") from None
    for codigo, dia, hora, tema in SESIONES:
        if date.fromisoformat(dia) >= desde:
            return {"sesion": codigo, "fecha": dia, "hora": hora, "tema": tema}
    return {"sesion": None, "mensaje": "El bootcamp ya terminó."}


PROXIMA_SESION = Tool(
    name="proxima_sesion",
    description=("Devuelve la próxima sesión del bootcamp (código, fecha, hora y tema) a partir de una fecha. "
                 "Úsala cuando pregunten cuándo es la próxima clase o qué se ve en la siguiente sesión."),
    args=ProximaSesionArgs,
    fn=proxima_sesion,
)
