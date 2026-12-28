"""What the analyst records. The ground truth must never be added to these models."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.database.models import Exercise
from app.schemas.scenarios import TaskOutput

InvestigationStatus = Literal["none", "draft", "submitted"]

Identifier = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Choices = Annotated[list[Identifier], Field(max_length=12)]
LongText = Annotated[str, StringConstraints(max_length=10_000)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceLink(_Input):
    source: Literal["wazuh", "local", "synthetic"]
    id: Identifier
    comment: str = Field(default="", max_length=1_000)


class NoteInput(_Input):
    id: str = Field(pattern=r"^[a-zA-Z0-9-]{1,40}$")  # chosen by the client, so saving can repeat
    kind: Literal["observation", "hypothesis"]
    text: str = Field(min_length=1, max_length=4_000)


class Note(NoteInput):
    created_at: datetime


class InvestigationInput(_Input):
    # The revision these changes are based on. An outdated one is refused.
    revision: int = Field(ge=0)
    # Task ID -> selected option IDs, or the written text.
    answers: dict[Identifier, Choices | LongText] = Field(max_length=20)
    evidence: list[EvidenceLink] = Field(max_length=500)
    notes: list[NoteInput] = Field(max_length=100)
    affected_systems: str = Field(max_length=500)


class SubmitInput(_Input):
    revision: int = Field(ge=0)


class Investigation(BaseModel):
    status: InvestigationStatus
    revision: int
    answers: dict[str, list[str] | str]
    evidence: list[EvidenceLink]
    notes: list[Note]
    affected_systems: str
    updated_at: datetime | None
    submitted_at: datetime | None
    tasks: list[TaskOutput]
    can_submit: bool  # the simulation has finished and nothing was submitted yet


def investigation_status(exercise: Exercise) -> InvestigationStatus:
    row = exercise.investigation
    if row is None:
        return "none"
    return "submitted" if row.submitted_at else "draft"
