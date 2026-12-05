"""Lo común a todas las herramientas: cómo se describen al modelo y cómo se ejecutan.

Una herramienta tiene tres partes:
  1. nombre + descripción   → lo que el modelo LEE para decidir si la usa
  2. argumentos (Pydantic)  → de ahí sale el JSON Schema que el modelo debe respetar
  3. función de Python      → la ejecutas TÚ, nunca el modelo

El modelo solo PIDE ejecutar una herramienta; tu código valida los argumentos, la ejecuta
y le devuelve el resultado como texto. Los argumentos que manda el modelo son entrada NO
confiable: se validan igual que el body de un request (Sesión 3).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from langsmith import traceable
from pydantic import BaseModel, ValidationError


class ToolError(Exception):
    """Falla esperada de una herramienta (API caída, dato fuera de rango…).

    El mensaje se le devuelve al MODELO para que se lo explique al usuario: escríbelo para un humano.
    """


@dataclass
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    fn: Callable[..., Any]

    def schema(self) -> dict:
        """El formato que espera la API de chat: {"type": "function", "function": {...}}."""
        params = self.args.model_json_schema()
        params.pop("title", None)
        for prop in params.get("properties", {}).values():
            prop.pop("title", None)
        return {"type": "function",
                "function": {"name": self.name, "description": self.description, "parameters": params}}


@dataclass
class Registry:
    tools: dict[str, Tool] = field(default_factory=dict)

    def add(self, tool: Tool) -> "Registry":
        self.tools[tool.name] = tool
        return self

    def schemas(self) -> list[dict]:
        return [t.schema() for t in self.tools.values()]

    def execute(self, name: str, arguments: str) -> str:
        """Ejecuta la herramienta que pidió el modelo y SIEMPRE devuelve texto (JSON).

        Nunca lanza: si algo falla, devuelve {"error": "..."} para que el modelo lo lea y
        responda con honestidad en vez de que tu API se caiga con un 500.
        """
        tool = self.tools.get(name)
        if tool is None:
            return _error(f"herramienta desconocida: {name}")
        try:
            raw = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            return _error("los argumentos no son JSON válido")
        try:
            args = tool.args.model_validate(raw)
        except ValidationError as exc:
            problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'args'}: {e['msg']}" for e in exc.errors())
            return _error(f"argumentos inválidos para {name}: {problems}")
        try:
            # S8 EXTRA: en LangSmith cada herramienta es un paso «tool» propio (no hace nada si está apagado)
            result = traceable(name=name, run_type="tool")(tool.fn)(**args.model_dump())
        except ToolError as exc:
            return _error(str(exc))
        except Exception as exc:  # un bug de la herramienta no debe tumbar la conversación
            return _error(f"la herramienta {name} falló ({type(exc).__name__})")
        return json.dumps(result, ensure_ascii=False, default=str)


def _error(msg: str) -> str:
    return json.dumps({"error": msg}, ensure_ascii=False)
