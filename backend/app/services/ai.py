"""The optional AI provider: settings, checks, exercise plans and coaching."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import cast

from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.ai.coach import create_coaching
from app.ai.planner import Plan, create_plan
from app.ai.provider import AiError, AiProvider, ProviderConfig, ProviderKind
from app.ai.registry import create_provider
from app.core.exceptions import AppError
from app.core.secrets import SecretStore
from app.database.database import Database
from app.database.models import AiProviderSettings, CoachingReport, utc_now
from app.database.repositories.audit import AuditRepository
from app.database.repositories.exercises import ExerciseRepository
from app.engine.action_catalog import ActionCatalogue
from app.engine.scenario_schema import Scenario, TextTask
from app.engine.scoring import ScoringResult
from app.schemas.ai import (
    AiProviderInput,
    AiProviderOutput,
    AiSettings,
    Coaching,
    is_loopback,
)
from app.schemas.system import AiProviderStatus
from app.schemas.wazuh import ConnectionCheck
from app.services.evaluations import EvaluationService

ProviderFactory = Callable[[ProviderConfig], AiProvider]


def _secret_name(kind: str) -> str:
    return f"ai.{kind}.api_key"


class AiService:
    def __init__(
        self,
        database: Database,
        secrets: SecretStore,
        evaluations: EvaluationService,
        catalogue: ActionCatalogue,
        factory: ProviderFactory = create_provider,
    ) -> None:
        self._database = database
        self._secrets = secrets
        self._evaluations = evaluations
        self._catalogue = catalogue
        self._factory = factory
        self._coaching = asyncio.Lock()  # two clicks must not cause two paid requests

    # Settings. These methods block, so call them from a worker thread.

    def settings(self) -> AiSettings:
        with self._database.session() as session:
            row = session.scalar(select(AiProviderSettings))
            return AiSettings(
                provider=self._output(row) if row else None, secret_storage=self._secrets.kind
            )

    def status(self) -> AiProviderStatus:
        """For the system overview, without touching the secret store or the network."""
        with self._database.session() as session:
            row = session.scalar(select(AiProviderSettings))
            if row is not None and not row.enabled:
                return AiProviderStatus(state="disabled")
            return AiProviderStatus(**_check(row).model_dump())

    def save(self, data: AiProviderInput) -> AiProviderOutput:
        with self._database.session() as session:
            row = session.scalar(select(AiProviderSettings))
            is_same_server = row is not None and (row.kind, row.base_url) == (
                data.kind,
                data.base_url,
            )
            if data.kind == "anthropic" and data.api_key is None and not is_same_server:
                raise AppError("api_key_required", "Enter the API key.", 422)
            previous = row.kind if row is not None else None
            enabled = row.enabled if row is not None else True
            if row is not None and row.kind != data.kind:
                session.delete(row)
                session.flush()
                row = None
            if row is None:
                row = AiProviderSettings(kind=data.kind, enabled=enabled)
                session.add(row)
            row.base_url, row.model = data.base_url, data.model
            # Earlier results say nothing about the new details.
            row.last_checked_at = row.last_success_at = None
            row.last_error_code = row.last_message = None
            session.flush()
            AuditRepository(session).record(
                "ai.provider.saved", kind=data.kind, base_url=data.base_url, model=data.model
            )
            # Last, so that a failing secret store rolls the database change back.
            if data.api_key is not None:
                self._secrets.set(_secret_name(data.kind), data.api_key.get_secret_value())
            elif not is_same_server:
                # A saved key must not be sent to a server it was not entered for.
                self._secrets.delete(_secret_name(data.kind))
            if previous is not None and previous != data.kind:
                self._secrets.delete(_secret_name(previous))
            return self._output(row)

    def set_enabled(self, enabled: bool) -> AiProviderOutput:
        with self._database.session() as session:
            row = _require(session.scalar(select(AiProviderSettings)))
            row.enabled = enabled
            AuditRepository(session).record("ai.provider.enabled", enabled=enabled)
            session.flush()
            return self._output(row)

    def delete(self) -> None:
        with self._database.session() as session:
            row = _require(session.scalar(select(AiProviderSettings)))
            session.delete(row)
            AuditRepository(session).record("ai.provider.deleted", kind=row.kind)
            session.flush()
            self._secrets.delete(_secret_name(row.kind))

    # Calls to the provider.

    async def models(self) -> list[str]:
        async with self._provider(even_if_disabled=True) as (provider, _):
            return sorted(await provider.models())

    async def check(self) -> ConnectionCheck:
        failure: AiError | None = None
        config: ProviderConfig | None = None
        try:
            async with self._provider(even_if_disabled=True) as (provider, config):
                names = await provider.models()
                # Local servers may add a tag to the name.
                if names and not {config.model, f"{config.model}:latest"} & set(names):
                    raise AiError(
                        "model_not_found", f"Connected, but there is no model {config.model}."
                    )
        except AiError as error:
            failure = error
        if config is None:  # only possible when an AiError came from opening the provider
            raise failure or AiError("internal_error", "The AI provider could not be opened.")
        return await run_in_threadpool(self._record, config, failure)

    async def require_ready(self) -> None:
        """Fail early when AI cannot be used."""
        await run_in_threadpool(self._config, False)

    async def plan(self, scenario: Scenario) -> Plan:
        async with self._provider() as (provider, _):
            return await create_plan(provider, scenario, self._catalogue)

    def coaching(self, exercise_id: str) -> Coaching | None:
        with self._database.session() as session:
            if ExerciseRepository(session).get(exercise_id) is None:
                raise AppError("not_found", "This exercise does not exist.", 404)
            row = session.get(CoachingReport, exercise_id)
            return _coaching(row) if row else None

    async def create_coaching(self, exercise_id: str) -> Coaching:
        """Explain the stored evaluation. An existing explanation is replaced on request."""
        if self._coaching.locked():
            raise AppError("ai_busy", "An explanation is already being written.", 409)
        async with self._coaching:
            # Refuses when nothing was submitted. The result itself is only read.
            evaluation = await run_in_threadpool(self._evaluations.get, exercise_id)
            scenario, reports = await run_in_threadpool(self._submitted, exercise_id)
            async with self._provider() as (provider, _):
                content, model = await create_coaching(
                    provider,
                    scenario,
                    ScoringResult.model_validate(evaluation.model_dump(exclude={"evaluated_at"})),
                    reports,
                )
            row = CoachingReport(
                exercise_id=exercise_id, model=model[:200], content=content.model_dump()
            )
            return await run_in_threadpool(self._store_coaching, row)

    # Helpers.

    @asynccontextmanager
    async def _provider(
        self, even_if_disabled: bool = False
    ) -> AsyncIterator[tuple[AiProvider, ProviderConfig]]:
        config = await run_in_threadpool(self._config, even_if_disabled)
        provider = self._factory(config)
        try:
            yield provider, config
        finally:
            await provider.aclose()

    def _config(self, even_if_disabled: bool) -> ProviderConfig:
        with self._database.session() as session:
            row = _require(session.scalar(select(AiProviderSettings)))
            if not row.enabled and not even_if_disabled:
                raise AppError("ai_disabled", "AI features are turned off.", 409)
            key = self._secrets.get(_secret_name(row.kind))
            if row.kind == "anthropic" and key is None:
                raise AppError(
                    "api_key_required", "The saved API key is missing. Enter it again.", 409
                )
            return ProviderConfig(
                kind=cast(ProviderKind, row.kind),
                model=row.model,
                base_url=row.base_url,
                api_key=key,
            )

    def _record(self, config: ProviderConfig, failure: AiError | None) -> ConnectionCheck:
        now = utc_now()
        with self._database.session() as session:
            AuditRepository(session).record(
                "ai.provider.checked", kind=config.kind, result=failure.code if failure else "ok"
            )
            row = session.scalar(select(AiProviderSettings))
            result = AiProviderSettings(last_checked_at=now)
            # The details may have changed while the check was running.
            if row is not None and (row.kind, row.base_url, row.model) == (
                config.kind,
                config.base_url,
                config.model,
            ):
                result = row
            result.last_checked_at = now
            result.last_error_code = failure.code if failure else None
            result.last_message = (
                failure.message if failure else f"The model {config.model} is available."
            )
            if failure is None:
                result.last_success_at = now
            return _check(result)

    def _submitted(self, exercise_id: str) -> tuple[Scenario, dict[str, str]]:
        with self._database.session() as session:
            exercise = ExerciseRepository(session).get(exercise_id)
            if exercise is None or exercise.investigation is None:
                raise AppError("not_found", "This investigation does not exist.", 404)
            scenario = Scenario.model_validate(exercise.scenario)
            answers = exercise.investigation.answers
            return scenario, {
                task.prompt: str(answers.get(task.id, ""))
                for task in scenario.analyst_tasks
                if isinstance(task, TextTask)
            }

    def _store_coaching(self, row: CoachingReport) -> Coaching:
        with self._database.session() as session:
            row.created_at = utc_now()
            row = session.merge(row)
            AuditRepository(session).record(
                "ai.coaching.created", exercise=row.exercise_id, model=row.model
            )
            session.flush()
            return _coaching(row)

    def _output(self, row: AiProviderSettings) -> AiProviderOutput:
        return AiProviderOutput(
            kind=cast(ProviderKind, row.kind),
            base_url=row.base_url,
            model=row.model,
            has_api_key=self._secrets.get(_secret_name(row.kind)) is not None,
            enabled=row.enabled,
            is_local=row.base_url is not None and is_loopback(row.base_url),
            check=_check(row),
        )


def _require(row: AiProviderSettings | None) -> AiProviderSettings:
    if row is None:
        raise AppError("ai_not_configured", "No AI provider is set up yet.", 409)
    return row


def _coaching(row: CoachingReport) -> Coaching:
    return Coaching(**row.content, model=row.model, created_at=row.created_at)


def _check(row: AiProviderSettings | None) -> ConnectionCheck:
    if row is None:
        return ConnectionCheck(state="not_configured")
    if row.last_checked_at is None:
        return ConnectionCheck(state="not_checked")
    return ConnectionCheck(
        state="check_failed" if row.last_error_code else "check_passed",
        checked_at=row.last_checked_at,
        last_success_at=row.last_success_at,
        error_code=row.last_error_code,
        message=row.last_message,
    )
