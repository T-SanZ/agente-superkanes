from __future__ import annotations

from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
WARNING = ("Apoyo exploratorio para el veterinario, no un diagnóstico. Estas posibilidades pueden ser "
           "incorrectas y no garantizan certeza; deben contrastarse con exploración, pruebas y criterio "
           "profesional. La similitud con un caso publicado no confirma la misma enfermedad. "
           "No indica tratamientos ni dosis.")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Case(StrictModel):
    species: Literal["dog", "cat"]
    signs: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]
    history: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    duration: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    age: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""

    def query(self) -> str:
        return f"{self.species}. {self.signs}. Evolución: {self.duration}. Antecedentes: {self.history}"


class Evidence(StrictModel):
    source_id: Annotated[str, StringConstraints(pattern=r"^S[1-8]$")]
    quote: Annotated[str, StringConstraints(strip_whitespace=True, min_length=15, max_length=600)]


class Hypothesis(StrictModel):
    possibility: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    rationale: Text
    limitations: Text
    evidence: list[Evidence] = Field(min_length=1, max_length=3)


class Assessment(StrictModel):
    status: Literal["suggestions", "insufficient_evidence"]
    hypotheses: list[Hypothesis] = Field(max_length=3)
    missing_information: list[Text] = Field(max_length=6)
    limitations: list[Text] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def consistent(self):
        if (self.status == "suggestions") != bool(self.hypotheses):
            raise ValueError("El estado debe corresponder a la presencia de hipótesis")
        return self


class Source(StrictModel):
    id: str
    article_id: str
    title: str
    section: str
    page: int | None = None
    doi: str | None = None
    url: str
    license: str
    reviewed: bool
    excerpt: str


class PassageSelection(StrictModel):
    source_id: Annotated[str, StringConstraints(pattern=r"^S[1-8]$")]
    passage_id: Annotated[str, StringConstraints(pattern=r"^P[1-9][0-9]?$" )]


class SelectedHypothesis(StrictModel):
    possibility: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    rationale: Text
    limitations: Text
    evidence: list[PassageSelection] = Field(min_length=1, max_length=3)


class ModelAssessment(StrictModel):
    status: Literal["suggestions", "insufficient_evidence"]
    hypotheses: list[SelectedHypothesis] = Field(max_length=3)
    missing_information: list[Text] = Field(max_length=6)
    limitations: list[Text] = Field(min_length=1, max_length=6)


class Consultation(Assessment):
    warning: str = WARNING
    sources: list[Source]
    corpus_version: str
