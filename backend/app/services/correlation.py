"""The alerts of an exercise. Those from Wazuh are searched here and kept as unchanged copies.

Local alerts were stored while the exercise ran, so there is nothing to search for.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta

from starlette.concurrency import run_in_threadpool

from app.core.exceptions import AppError
from app.database.models import Exercise, ExerciseAlert, utc_now
from app.engine.action_catalog import ActionCatalogue
from app.engine.correlation import CLOCK_TOLERANCE, Expectation, correlate, executed_activities
from app.engine.exercise_store import ExerciseStore, FoundAlert
from app.engine.local_telemetry import alert_detail
from app.engine.scenario_schema import Scenario
from app.integrations.wazuh.indexer_client import AlertQuery
from app.integrations.wazuh.normalizer import normalise, normalise_detail
from app.schemas.alerts import AlertDetail
from app.schemas.exercises import ExerciseAlerts, RelatedAlert
from app.services.wazuh import WazuhService

# Agents, the Manager and the Indexer each add some delay.
GRACE_PERIOD = timedelta(minutes=10)
PAGE_SIZE = 200
MAX_ALERTS = 2_000


@dataclass(frozen=True)
class _WazuhExercise:
    row: Exercise
    agent_id: str
    start: datetime
    end: datetime


class CorrelationService:
    def __init__(
        self, store: ExerciseStore, catalogue: ActionCatalogue, wazuh: WazuhService
    ) -> None:
        self._store = store
        self._catalogue = catalogue
        self._wazuh = wazuh
        self._lock = asyncio.Lock()  # two searches at once would store the same alert twice

    async def get(self, exercise_id: str) -> ExerciseAlerts:
        return await run_in_threadpool(self._stored, exercise_id)

    async def refresh(self, exercise_id: str) -> ExerciseAlerts:
        if (await run_in_threadpool(self._store.get, exercise_id)).telemetry_source == "local":
            return await self.get(exercise_id)
        async with self._lock:
            exercise = await run_in_threadpool(self._load, exercise_id)
            expected = await run_in_threadpool(self._expectation, exercise)
            found: list[FoundAlert] = []
            offset, is_complete = 0, False
            while not is_complete and offset < MAX_ALERTS:
                hits = await self._wazuh.alert_documents(
                    AlertQuery(
                        start=expected.start - CLOCK_TOLERANCE, end=expected.end,
                        agent_id=expected.agent_id, order="asc", offset=offset, limit=PAGE_SIZE,
                        full_documents=True,
                    )
                )  # fmt: skip
                for hit in hits:
                    alert = normalise(hit)
                    source = hit.get("_source")
                    if alert is None or alert.timestamp is None or not isinstance(source, dict):
                        continue
                    match = correlate(alert, source, expected)
                    if match:
                        found.append(
                            FoundAlert(
                                alert.index, alert.document_id, alert.timestamp, match, source
                            )
                        )
                is_complete = len(hits) < PAGE_SIZE
                offset += PAGE_SIZE
            await run_in_threadpool(self._store.save_alerts, exercise_id, found, is_complete)
            return await self.get(exercise_id)

    def _stored(self, exercise_id: str) -> ExerciseAlerts:
        row = self._store.get(exercise_id)
        if row.telemetry_source == "local" and row.started_at is not None:
            return ExerciseAlerts(
                origin="local",
                agent_id=None,
                agent_name=None,
                window_start=row.started_at,
                window_end=row.ended_at or utc_now(),
                is_open=row.ended_at is None,
                checked_at=row.alerts_checked_at,
                is_complete=row.alerts_complete,
                items=[
                    _related(alert, alert_detail(alert.document_id, alert.alert_time, alert.source))
                    for alert in self._store.alerts(row.id)
                ],
            )
        return self._output(self._load(exercise_id))

    def _load(self, exercise_id: str) -> _WazuhExercise:
        row = self._store.get(exercise_id)
        if row.agent_id is None or row.started_at is None:
            raise AppError("no_wazuh_telemetry", "This exercise has no Wazuh telemetry.", 409)
        end = (row.ended_at or utc_now()) + GRACE_PERIOD
        # The next exercise may use the same names, so its alerts must not count here.
        following = self._store.next_wazuh_start(row.started_at)
        return _WazuhExercise(
            row, row.agent_id, row.started_at, min(end, following) if following else end
        )

    def _expectation(self, exercise: _WazuhExercise) -> Expectation:
        scenario = Scenario.model_validate(exercise.row.scenario)
        rule_ids = {
            rule
            for evidence in scenario.expected_evidence
            if evidence.source == "wazuh"
            for rule in evidence.rule_ids
        }
        return Expectation(
            agent_id=exercise.agent_id,
            start=exercise.start,
            end=exercise.end,
            rule_ids=frozenset(rule_ids),
            activities=executed_activities(exercise.row.actions, self._catalogue),
        )

    def _output(self, exercise: _WazuhExercise) -> ExerciseAlerts:
        row = exercise.row
        items = []
        for stored in self._store.alerts(row.id):
            detail = normalise_detail(_hit(stored))
            if detail:
                items.append(_related(stored, detail))
        return ExerciseAlerts(
            origin="wazuh",
            agent_id=exercise.agent_id,
            agent_name=row.agent_name,
            window_start=exercise.start,
            window_end=exercise.end,
            is_open=row.ended_at is None or utc_now() < exercise.end,
            checked_at=row.alerts_checked_at,
            is_complete=row.alerts_complete,
            items=items,
        )


def _related(row: ExerciseAlert, alert: AlertDetail) -> RelatedAlert:
    return RelatedAlert.model_validate(
        {"id": row.id, "alert": alert, "confidence": row.confidence, "reasons": row.reasons}
    )


def _hit(row: ExerciseAlert) -> dict[str, object]:
    return {"_index": row.index_name, "_id": row.document_id, "_source": row.source}
