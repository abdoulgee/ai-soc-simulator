"""Deterministic scoring, its storage, and what the results reveal."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import Settings
from app.database.database import Database
from app.database.models import Evaluation as Row
from app.engine.scenario_schema import (
    AnswerCriterion,
    EvidenceCriterion,
    Scenario,
    TextCriterion,
    WazuhEvidence,
)
from app.engine.scoring import Record, ScoringResult, evaluate, level_for
from tests.fake_wazuh import FakeWazuh
from tests.test_correlation import add, choose
from tests.test_correlation import client as wazuh_client
from tests.test_correlation import recorder as recorder
from tests.test_correlation import run as run_exercise
from tests.test_exercises import URL, audit, post
from tests.test_investigations import EMPTY, load, save
from tests.test_investigations import exercise as exercise
from tests.test_scenarios import IDS, REGISTRY, SYNTHETIC

wazuh = wazuh_client
NOW = datetime(2026, 1, 1, tzinfo=UTC)
Answers = dict[str, list[str] | str]
Marked = set[tuple[str, str]]


def scenario_of(scenario_id: str) -> Scenario:
    scenario = REGISTRY.get(scenario_id)
    assert scenario is not None
    return scenario


def records_for(scenario: Scenario, copies: int = 50) -> list[Record]:
    """All synthetic records, and plenty of alerts for every expected rule."""
    records = [Record("synthetic", e.id, e.title, NOW) for e in scenario.synthetic_events]
    number = 0
    for item in scenario.expected_evidence:
        if isinstance(item, WazuhEvidence):
            for copy in range(copies):
                number += 1
                rule = item.rule_ids[copy % len(item.rule_ids)]
                records.append(Record("wazuh", str(number), "Alert", NOW, rule))
    return records


def perfect(scenario: Scenario) -> tuple[Answers, Marked]:
    answers: Answers = {}
    marked: Marked = set()
    evidence = {item.id: item for item in scenario.expected_evidence}
    for criterion in scenario.evaluation_rubric.criteria:
        if isinstance(criterion, AnswerCriterion):
            answers[criterion.task_id] = list(criterion.correct)
        elif isinstance(criterion, TextCriterion):
            answers[criterion.task_id] = "word " * criterion.minimum_words
        elif isinstance(criterion, EvidenceCriterion):
            item = evidence[criterion.evidence_id]
            matching = [
                (r.source, r.id)
                for r in records_for(scenario)
                if (item.source == "wazuh" and r.rule_id in item.rule_ids)
                or (item.source == "synthetic" and r.id in item.event_ids)
            ]
            marked |= set(matching[: criterion.minimum])
    return answers, marked


def score(change: Callable[[Answers, Marked], object] = lambda a, m: None) -> ScoringResult:
    scenario = scenario_of("quiet-connections")
    answers, marked = perfect(scenario)
    change(answers, marked)
    return evaluate(scenario, answers, marked, records_for(scenario))


def outcome(result: ScoringResult, criterion: str) -> str:
    return next(f.outcome for f in result.findings if f.id == criterion)


@pytest.mark.parametrize("scenario_id", IDS)
def test_every_scenario_can_be_solved(scenario_id: str) -> None:
    scenario = scenario_of(scenario_id)
    result = evaluate(scenario, *perfect(scenario), records_for(scenario))
    assert (result.score, result.level, result.level_is_limited) == (100, "excellent", False)
    assert (result.penalties, result.recommendations) == ([], [])
    assert sum(c.possible for c in result.categories) == 100


@pytest.mark.parametrize("scenario_id", IDS)
def test_no_work_scores_zero(scenario_id: str) -> None:
    scenario = scenario_of(scenario_id)
    result = evaluate(scenario, {}, set(), records_for(scenario))
    assert (result.score, result.level) == (0, "beginning")
    assert {f.outcome for f in result.findings} == {"missed"}
    assert sum(r.lost_points for r in result.recommendations) == 100


def test_the_same_work_always_gets_the_same_result() -> None:
    def reorder(answers: Answers, marked: Marked) -> None:
        for key in reversed(list(answers)):
            value = answers.pop(key)
            answers[key] = value if isinstance(value, str) else value[::-1]

    results = {score(change).model_dump_json() for change in [reorder, lambda a, m: None] * 5}
    assert len(results) == 1


def test_wrong_and_incomplete_answers_are_told_apart() -> None:
    incomplete = score(lambda a, m: a.update(techniques=["t1046"]))
    assert outcome(incomplete, "name-techniques") == "missed"
    extra = score(lambda a, m: a.update(techniques=["t1071-001", "t1046", "t1041", "t1110"]))
    assert outcome(extra, "name-techniques") == "incorrect"
    assert incomplete.score == extra.score == 90
    finding = next(f for f in extra.findings if f.id == "name-techniques")
    assert len(finding.given) == 4
    assert len(finding.expected) == 3


def test_a_missed_critical_finding_limits_the_level_but_not_the_score() -> None:
    result = score(lambda a, m: a.update(host=["files-01"]))
    assert (result.score, result.level, result.level_is_limited) == (85, "developing", True)


def test_penalties() -> None:
    result = score(lambda a, m: a.update(response=["reinstall-first", "stop-backup"]))
    # 10 points for the wrong answer, then 10 and 5 for the harmful choices.
    assert (result.findings_points, result.score) == (90, 75)
    assert [p.points for p in result.penalties] == [10, 5]
    # Categories show what the findings earned. Penalties are listed separately.
    assert sum(c.points for c in result.categories) == 90


def test_the_score_is_never_negative() -> None:
    scenario = scenario_of("quiet-connections")
    result = evaluate(scenario, {"response": ["reinstall-first"]}, set(), records_for(scenario))
    assert (result.findings_points, result.score) == (0, 0)


def test_evidence_needs_the_minimum_number_of_matching_records() -> None:
    assert outcome(score(), "collect-contact") == "correct"
    too_few = score(lambda a, m: m.discard(("synthetic", "syn-03")))
    assert outcome(too_few, "collect-contact") == "missed"
    contact = too_few.coverage[0].records
    assert [r.id for r in contact if r.is_marked] == ["syn-04", "syn-05"]
    assert len(contact) == 5


def test_other_marked_records_are_counted_without_changing_the_score() -> None:
    result = score(lambda a, m: m.update({("synthetic", "syn-01"), ("synthetic", "syn-10")}))
    assert (result.score, result.other_marked_records) == (100, 2)


def test_missing_alerts_are_explained() -> None:
    scenario = scenario_of("ssh-login-attempts")
    answers, marked = perfect(scenario)
    result = evaluate(scenario, answers, marked, [])
    notes = [f.note for f in result.findings if f.note]
    assert result.score < 100
    assert "contained only 0 matching records" in notes[0]


@pytest.mark.parametrize(("points", "level"), [
    (100, "excellent"), (90, "excellent"), (89, "good"), (75, "good"), (74, "developing"),
    (50, "developing"), (49, "beginning"), (0, "beginning"),
])  # fmt: skip
def test_levels(points: int, level: str) -> None:
    assert level_for(points) == level


# Through the API.


def result_of(client: TestClient, exercise: str, status: int = 200) -> dict[str, Any]:
    response = client.get(f"{URL}/{exercise}/evaluation")
    assert response.status_code == status, response.text
    return dict(response.json())


def submit(client: TestClient, exercise: str, answers: Answers, marked: Marked) -> None:
    evidence = [{"source": source, "id": id_} for source, id_ in sorted(marked)]
    save(client, exercise, EMPTY | {"answers": answers, "evidence": evidence})
    post(client, f"{exercise}/investigation/submit", {"revision": 1})


def test_results_are_hidden_until_submission(client: TestClient, exercise: str) -> None:
    summary = scenario_of(SYNTHETIC).evaluation_rubric.summary[:40]
    for _ in range(2):  # without work, then with a draft
        response = client.get(f"{URL}/{exercise}/evaluation")
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "not_submitted"
        assert summary not in response.text
        revision = load(client, exercise)["revision"]
        save(client, exercise, EMPTY | {"revision": revision})
    assert client.get(f"{URL}/{exercise}").json()["score"] is None
    result_of(client, "nope", 404)


def test_a_submission_is_scored_once(client: TestClient, exercise: str, settings: Settings) -> None:
    submit(client, exercise, *perfect(scenario_of(SYNTHETIC)))
    assert client.get(URL).json()[0]["score"] == 100  # before the results are opened
    result = result_of(client, exercise)
    assert result["score"] == 100
    assert result["summary"] == scenario_of(SYNTHETIC).evaluation_rubric.summary
    assert result_of(client, exercise) == result
    assert audit(settings).count("investigation.scored") == 1


def test_older_submissions_are_scored_when_opened(
    client: TestClient, exercise: str, settings: Settings
) -> None:
    submit(client, exercise, *perfect(scenario_of(SYNTHETIC)))
    before = result_of(client, exercise)
    database = Database(settings.database_path)
    with database.session() as session:
        session.execute(delete(Row))
    database.dispose()
    assert client.get(URL).json()[0]["score"] is None
    after = result_of(client, exercise)
    assert after | {"evaluated_at": before["evaluated_at"]} == before
    assert client.get(URL).json()[0]["score"] == 100


def test_wazuh_alerts_are_matched_by_their_rule(wazuh: TestClient, fake: FakeWazuh) -> None:
    choose(wazuh)
    exercise = run_exercise(wazuh)["id"]
    add(fake, 1, "training-admin")
    add(fake, 2, "training-admin", rule="1002")
    alerts = post(wazuh, f"{exercise}/alerts/refresh")["items"]
    assert len(alerts) == 2
    submit(wazuh, exercise, {}, {("wazuh", str(item["id"])) for item in alerts})
    result = result_of(wazuh, exercise)
    marked = {r["id"]: r["label"] for c in result["coverage"] for r in c["records"]}
    assert list(marked.values()) == ["test (rule 5710)"]
    assert result["other_marked_records"] == 1
