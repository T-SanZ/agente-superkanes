"""Lab 4 · El loop de tool calling, escrito a mano (~40 líneas) — SOLUCIÓN (rama s4-end).

    pregunta ─► modelo ─┬─ ¿pidió herramientas? NO ─► respuesta final
                        └─ SÍ ─► TU código ejecuta cada una ─► resultado al historial ─► modelo (otra vuelta)

El modelo NUNCA ejecuta nada: devuelve `tool_calls` (nombre + argumentos en JSON) y espera.
Tú ejecutas, agregas un mensaje `role="tool"` con el MISMO `tool_call_id` y vuelves a llamar.
En la Sesión 5 este mismo ciclo se dibuja como un grafo de LangGraph.

Niveles:
  BASE   run_tools(): enviar `tools`, detectar `tool_calls`, ejecutar, devolver el resultado, repetir.
  EXTRA  tope de vueltas (max_steps) y varias herramientas en una sola respuesta (llamadas en paralelo).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from tools.base import Registry
from tools.calendario import hoy

TOOLS_SYSTEM = """Eres el asistente del bootcamp «AI Agents & Cloud» de Lumen Innovations.
Hoy es {hoy}. Reglas:
1. Usa una herramienta SOLO si la pregunta la necesita; si puedes responder sin ella, responde directo.
2. Si una herramienta devuelve "error", explícale al usuario qué falló, sin inventar el dato.
3. Si usas buscar_documentos, cita los fragmentos con [n].
4. Responde en español, en máximo 5 líneas."""

STEP_LIMIT = "Me detuve: necesitaba demasiados pasos para responder. Reformula la pregunta, por favor."


@dataclass
class ToolCall:
    name: str
    arguments: str
    output: str


@dataclass
class ToolRun:
    text: str
    calls: list[ToolCall] = field(default_factory=list)
    steps: int = 0
    prompt_tokens: int = 0          # suma de todas las vueltas: así se ve el costo de la herramienta
    completion_tokens: int = 0

    @property
    def tools_used(self) -> list[str]:
        return [c.name for c in self.calls]


VIAJES_SYSTEM = """Eres el asesor de viajes de Altura (aerolínea y agencia de viajes; marca de demostración).
Hoy es {hoy}. Ayudas a encontrar vuelos y paquetes turísticos y respondes dudas de equipaje, cambios, check-in y destinos.
Reglas:
1. Para vuelos usa buscar_vuelos; para paquetes, buscar_paquetes; para políticas y destinos, buscar_documentos y cita con [n].
2. Si te falta un dato para buscar (origen, destino o fecha), pregúntalo en una sola línea. Si dicen «desde aquí» o no dan origen, asume Bogotá (BOG) y dilo.
3. Las fechas relativas («el próximo viernes», «en diciembre») conviértelas a AAAA-MM-DD a partir de hoy.
4. Los resultados ya se muestran como tarjetas en la pantalla: NO repitas la lista completa. Resume en máximo 3 líneas cortas: la opción más barata, la más conveniente y un consejo (temporada alta, equipaje, festivos).
5. Precios en pesos colombianos con separador de miles (COP 1.290.000). Nunca inventes vuelos, precios ni políticas: si una herramienta devuelve "error", explícalo y propone otra opción.
6. No haces reservas ni cobros: si quieren comprar, resume lo elegido y di que un asesor confirma la reserva.
7. Responde en español, cálido y profesional, en máximo 4 líneas. Escribe las fechas como «19 de diciembre», no AAAA-MM-DD."""


def system_prompt() -> str:
    """S9 demo: DOMINIO=viajes convierte al agente en el asesor de Altura; sin la variable, es el del bootcamp."""
    import os
    plantilla = VIAJES_SYSTEM if os.getenv("DOMINIO", "").strip().lower() == "viajes" else TOOLS_SYSTEM
    return plantilla.format(hoy=hoy().isoformat())


# ---------- BASE 2 · el loop ----------
def run_tools(client, deployment: str, question: str, registry: Registry, *,
              system: str | None = None, max_steps: int = 4, reasoning_effort: str | None = None) -> ToolRun:
    messages: list[dict] = [{"role": "system", "content": system or system_prompt()},
                            {"role": "user", "content": question}]
    run = ToolRun(text="")
    extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
    for step in range(1, max_steps + 1):                                   # EXTRA: tope de vueltas
        response = client.chat.completions.create(
            model=deployment, messages=messages, tools=registry.schemas(), max_completion_tokens=800, **extra)
        msg = response.choices[0].message
        run.steps = step
        if response.usage:
            run.prompt_tokens += response.usage.prompt_tokens
            run.completion_tokens += response.usage.completion_tokens
        if not msg.tool_calls:                                             # 1. ¿respuesta final?
            run.text = msg.content or ""
            return run
        messages.append({"role": "assistant", "content": msg.content or "",  # 2. lo que pidió el modelo
                         "tool_calls": [{"id": c.id, "type": "function",
                                         "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                        for c in msg.tool_calls]})
        for call in msg.tool_calls:                                        # 3. TÚ ejecutas (EXTRA: todas)
            output = registry.execute(call.function.name, call.function.arguments)
            run.calls.append(ToolCall(call.function.name, call.function.arguments, output))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})  # 4. mismo id
    run.text = STEP_LIMIT
    return run
