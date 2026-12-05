"""Lab 1 · Tu primer agente — SOLUCIÓN DE REFERENCIA (rama s1-end).

Niveles:
  BASE   ask() con system prompt y memoria de la conversación.
  RETO   contador de tokens por turno/acumulado y recorte de historial (max_turns).
  EXTRA  streaming, comandos /temp /reset /tokens y omisión automática de temperature.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import openai

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def load_system_prompt(name: str = "system.md") -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class Agent:
    client: object
    deployment: str
    system_prompt: str
    temperature: float | None = 0.3
    reasoning_effort: str | None = None   # p. ej. 'minimal' en gpt-5-mini
    max_turns: int = 6                      # RETO: turnos (usuario+asistente) que se conservan
    history: list[dict] = field(default_factory=list)
    last_usage: Usage = field(default_factory=Usage)
    total_usage: Usage = field(default_factory=Usage)

    # ---------- BASE ----------
    def messages(self) -> list[dict]:
        return [{"role": "system", "content": self.system_prompt}, *self.history]

    def ask(self, user_text: str) -> str:
        self.history.append({"role": "user", "content": user_text})
        response = self._create(stream=False)
        reply = response.choices[0].message.content or ""
        self.history.append({"role": "assistant", "content": reply})
        self._track(response.usage)
        self._trim()
        return reply

    # ---------- RETO ----------
    def _track(self, usage) -> None:
        if usage is None:
            self.last_usage = Usage()
            return
        self.last_usage = Usage(usage.prompt_tokens, usage.completion_tokens)
        self.total_usage.prompt_tokens += usage.prompt_tokens
        self.total_usage.completion_tokens += usage.completion_tokens

    def _trim(self) -> None:
        keep = self.max_turns * 2
        if len(self.history) > keep:
            self.history = self.history[-keep:]

    # ---------- EXTRA ----------
    def ask_stream(self, user_text: str) -> Iterator[str]:
        self.history.append({"role": "user", "content": user_text})
        stream = self._create(stream=True)
        parts: list[str] = []
        usage = None
        for chunk in stream:
            if getattr(chunk, "usage", None):
                usage = chunk.usage
            if chunk.choices and chunk.choices[0].delta.content:
                piece = chunk.choices[0].delta.content
                parts.append(piece)
                yield piece
        self.history.append({"role": "assistant", "content": "".join(parts)})
        self._track(usage)
        self._trim()

    def reset(self) -> None:
        self.history.clear()

    def _create(self, stream: bool):
        kwargs: dict = {"model": self.deployment, "messages": self.messages(), "max_completion_tokens": 800}
        if stream:
            kwargs.update(stream=True, stream_options={"include_usage": True})
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature
        # Hay modelos que no aceptan reasoning_effort y otros (con razonamiento) que no aceptan
        # temperature: se omite el parámetro rechazado y se reintenta, máximo una vez por parámetro.
        for _ in range(3):
            try:
                return self.client.chat.completions.create(**kwargs)
            except openai.BadRequestError as exc:
                msg = str(exc).lower()
                if "reasoning" in msg and "reasoning_effort" in kwargs:
                    self.reasoning_effort = None
                    kwargs.pop("reasoning_effort")
                elif "temperature" in msg and "temperature" in kwargs:
                    self.temperature = None
                    kwargs.pop("temperature")
                else:
                    raise
        raise RuntimeError("el modelo rechazó la petición tras omitir parámetros")
