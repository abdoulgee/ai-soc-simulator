"""Database models. Later phases add their tables with their own migrations."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Dialect,
    ForeignKey,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


def utc_now() -> datetime:
    return datetime.now(UTC)


class UtcDateTime(TypeDecorator[datetime]):
    """SQLite drops time zones, so store UTC and always return aware datetimes."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetimes are not allowed")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Setting(Base):
    """Non-secret application settings. Credentials must never be stored here."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, onupdate=utc_now)


class AuditLog(Base):
    """Append-only record of security-relevant application events."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, index=True)
    event: Mapped[str] = mapped_column(String(100))
    details: Mapped[dict[str, Any]] = mapped_column(JSON)


class WazuhConnection(Base):
    """Connection details for one Wazuh API. The password lives in the secret store."""

    __tablename__ = "wazuh_connections"

    kind: Mapped[str] = mapped_column(String(20), primary_key=True)  # "manager" or "indexer"
    host: Mapped[str] = mapped_column(String(253))
    port: Mapped[int]
    username: Mapped[str] = mapped_column(String(128))
    tls_mode: Mapped[str] = mapped_column(String(20))
    certificate_pem: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, onupdate=utc_now)

    # Outcome of the most recent check. All are null until the current details are checked.
    last_checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_success_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_error_code: Mapped[str | None] = mapped_column(String(50))
    last_message: Mapped[str | None] = mapped_column(String(500))
    detected_version: Mapped[str | None] = mapped_column(String(50))


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(String(64), index=True)
    scenario_name: Mapped[str] = mapped_column(String(200))
    scenario_version: Mapped[int]
    # The complete scenario at the time of creation, including its ground truth.
    scenario: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), index=True)
    approval_mode: Mapped[str] = mapped_column(String(20))  # "automatic" or "manual"
    # "ai" when an AI model varied the plan. The scenario copy then contains the varied plan.
    planned_by: Mapped[str] = mapped_column(
        String(20), default="scenario", server_default="scenario"
    )
    plan_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, index=True)
    # Who detects the activity: "local" or "wazuh". Null for synthetic scenarios.
    telemetry_source: Mapped[str | None] = mapped_column(String(20))
    # The Wazuh agent on the local computer when the exercise started. Null without Wazuh.
    agent_id: Mapped[str | None] = mapped_column(String(20))
    agent_name: Mapped[str | None] = mapped_column(String(128))
    alerts_checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # False when the last search stopped at the limit before it had seen every alert.
    alerts_complete: Mapped[bool] = mapped_column(default=True, server_default=true())
    # When the user confirmed activity on the local computer. Null for synthetic scenarios.
    authorised_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    end_code: Mapped[str | None] = mapped_column(String(50))
    end_message: Mapped[str | None] = mapped_column(String(500))

    actions: Mapped[list["SimulationAction"]] = relationship(
        order_by="SimulationAction.sequence", cascade="all, delete-orphan"
    )
    investigation: Mapped["Investigation | None"] = relationship(cascade="all, delete-orphan")
    evaluation: Mapped["Evaluation | None"] = relationship(cascade="all, delete-orphan")


class SimulationAction(Base):
    __tablename__ = "simulation_actions"
    __table_args__ = (UniqueConstraint("exercise_id", "sequence", name="uq_actions_sequence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    exercise_id: Mapped[str] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    proposed_by: Mapped[str] = mapped_column(String(20))  # "scenario" or "ai"
    action_id: Mapped[str] = mapped_column(String(100))
    target_id: Mapped[str] = mapped_column(String(64))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20))
    code: Mapped[str | None] = mapped_column(String(50))
    message: Mapped[str | None] = mapped_column(String(500))
    proposed_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class ExerciseAlert(Base):
    """An alert that belongs to an exercise. ``source`` is the unchanged original."""

    __tablename__ = "exercise_alerts"
    __table_args__ = (
        UniqueConstraint("exercise_id", "index_name", "document_id", name="uq_exercise_alert"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exercise_id: Mapped[str] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    origin: Mapped[str] = mapped_column(String(20), default="wazuh", server_default="wazuh")
    index_name: Mapped[str] = mapped_column(String(128))
    document_id: Mapped[str] = mapped_column(String(512))
    alert_time: Mapped[datetime] = mapped_column(UtcDateTime)
    confidence: Mapped[str] = mapped_column(String(10))
    reasons: Mapped[list[str]] = mapped_column(JSON)
    source: Mapped[dict[str, Any]] = mapped_column(JSON)
    found_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class Investigation(Base):
    """The analyst's draft or submitted work. It is saved as a whole, so its parts are JSON."""

    __tablename__ = "investigations"

    exercise_id: Mapped[str] = mapped_column(
        ForeignKey("exercises.id", ondelete="CASCADE"), primary_key=True
    )
    revision: Mapped[int]
    answers: Mapped[dict[str, Any]] = mapped_column(JSON)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    notes: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    affected_systems: Mapped[str] = mapped_column(String(500))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Evaluation(Base):
    """The score of a submitted investigation. Written once and never changed."""

    __tablename__ = "evaluations"

    exercise_id: Mapped[str] = mapped_column(
        ForeignKey("exercises.id", ondelete="CASCADE"), primary_key=True
    )
    score: Mapped[int]
    rules_version: Mapped[int]
    result: Mapped[dict[str, Any]] = mapped_column(JSON)
    evaluated_at: Mapped[datetime] = mapped_column(UtcDateTime)


class AiProviderSettings(Base):
    """The AI provider in use, at most one. The API key lives in the secret store."""

    __tablename__ = "ai_providers"

    kind: Mapped[str] = mapped_column(String(30), primary_key=True)
    base_url: Mapped[str | None] = mapped_column(String(300))
    model: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool]
    last_checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_success_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_error_code: Mapped[str | None] = mapped_column(String(50))
    last_message: Mapped[str | None] = mapped_column(String(500))


class CoachingReport(Base):
    """An AI-written explanation, kept apart from the evaluation it explains."""

    __tablename__ = "coaching_reports"

    exercise_id: Mapped[str] = mapped_column(
        ForeignKey("exercises.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[str] = mapped_column(String(200))
    content: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
