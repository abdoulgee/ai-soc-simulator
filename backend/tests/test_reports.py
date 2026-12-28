"""Reports: when they exist, what they contain, and what the exported files can do."""

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import Settings
from app.database.database import Database
from app.database.models import Evaluation as Row
from app.main import create_app
from app.services.report_markdown import inline, quote
from tests.conftest import BASE_URL
from tests.fake_ai import fake_ai
from tests.fake_wazuh import FakeWazuh
from tests.test_ai import COACHING, connect
from tests.test_correlation import add, choose
from tests.test_correlation import client as wazuh_client
from tests.test_correlation import recorder as recorder
from tests.test_correlation import run as run_exercise
from tests.test_evaluation import perfect, result_of, scenario_of, submit
from tests.test_exercises import URL, create, finish, post
from tests.test_investigations import EMPTY, save
from tests.test_investigations import exercise as exercise
from tests.test_scenarios import SYNTHETIC

wazuh = wazuh_client
REPORTS = "/api/v1/reports"
HOSTILE = "![x](http://evil.example/a.png) <img src=x> [link](javascript:alert(1))\n# Heading\n1. x"


def reports(client: TestClient) -> list[dict[str, Any]]:
    response = client.get(REPORTS)
    assert response.status_code == 200, response.text
    return list(response.json())


def report(client: TestClient, exercise: str) -> dict[str, Any]:
    response = client.get(f"{REPORTS}/{exercise}")
    assert response.status_code == 200, response.text
    return dict(response.json())


def markdown(client: TestClient, exercise: str) -> str:
    return client.get(f"{REPORTS}/{exercise}/export").text


def solve(client: TestClient, exercise: str) -> None:
    submit(client, exercise, *perfect(scenario_of(SYNTHETIC)))


def test_no_report_reveals_answers_before_the_submission(client: TestClient, exercise: str) -> None:
    save(client, exercise, EMPTY | {"answers": {"report": "Draft"}})
    assert reports(client) == []
    for path in ("", "/export", "/export?format=json"):
        response = client.get(f"{REPORTS}/{exercise}{path}")
        assert (response.status_code, response.json()["error"]["code"]) == (409, "not_submitted")
    assert client.get(f"{REPORTS}/unknown").status_code == 404


def test_report_contains_the_work_and_the_unchanged_result(
    client: TestClient, exercise: str
) -> None:
    answers, _ = perfect(scenario_of(SYNTHETIC))
    data = EMPTY | {
        "answers": answers | {"account": [], "report": "First line\nSecond line"},
        "evidence": [
            {"source": "synthetic", "id": "syn-06", "comment": "First success"},
            {"source": "synthetic", "id": "syn-03", "comment": ""},
        ],
        "notes": [{"id": "n-1", "kind": "hypothesis", "text": "Guessed."}],
        "affected_systems": "web-01",
    }
    save(client, exercise, data)
    post(client, f"{exercise}/investigation/submit", {"revision": 1})

    full = report(client, exercise)
    evaluation = result_of(client, exercise)
    assert full["evaluation"] == evaluation
    assert [item["id"] for item in full["evidence"]] == ["syn-03", "syn-06"]  # by time
    assert {item["source"] for item in full["evidence"]} == {"synthetic"}
    assert full["evidence"][1]["comment"] == "First success"
    assert full["answers"][0]["answer"] == []
    assert full["answers"][-1]["answer"] == ["First line\nSecond line"]
    assert (full["notes"][0]["text"], full["affected_systems"]) == ("Guessed.", "web-01")
    assert (full["actions"], full["ai_explanation"]) == ([], None)

    [summary] = reports(client)
    assert summary == {name: full[name] for name in summary}
    assert summary["score"] == evaluation["score"]


def test_exports(client: TestClient, exercise: str) -> None:
    solve(client, exercise)
    response = client.get(f"{REPORTS}/{exercise}/export")
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    assert response.headers["content-disposition"].startswith(
        f'attachment; filename="report-{SYNTHETIC}-'
    )
    text = response.text
    for part in ("**100 of 100**", "What really happened", "Synthetic telemetry", "Your answers"):
        assert part in text
    data = client.get(f"{REPORTS}/{exercise}/export?format=json")
    assert data.headers["content-type"] == "application/json"
    assert data.json() == report(client, exercise)
    assert client.get(f"{REPORTS}/{exercise}/export?format=exe").status_code == 422


def test_untrusted_text_stays_text_in_markdown(client: TestClient, exercise: str) -> None:
    save(
        client,
        exercise,
        EMPTY
        | {
            "answers": {"report": HOSTILE},
            "evidence": [{"source": "synthetic", "id": "syn-06", "comment": HOSTILE}],
            "notes": [{"id": "n", "kind": "observation", "text": HOSTILE}],
            "affected_systems": HOSTILE,
        },
    )
    post(client, f"{exercise}/investigation/submit", {"revision": 1})
    text = markdown(client, exercise)
    assert text.count("evil.example") == 4
    # Nothing that would be a link, an image, HTML or a heading, unless it is escaped.
    unescaped = re.sub(r"\\.", "", text)
    for active in ("<img", "[", "\n> #", "\n# Heading"):
        assert active not in unescaped


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a\nb\tc", "a b c"),
        ("- item", "\\- item"),
        ("| a", "\\| a"),
        ("2. x", "2\\. x"),
        ("203.0.113.45", "203.0.113.45"),
        ("2 users", "2 users"),
        ("\x1b[31mred\u202e", "\\[31mred"),
    ],
)
def test_inline_escaping(text: str, expected: str) -> None:
    assert inline(text) == expected


def test_quote_keeps_lines() -> None:
    assert quote("a\n\n<b>").splitlines() == ["> a  ", ">  ", "> \\<b\\>  "]


def test_reports_survive_a_restart(settings: Settings) -> None:
    with TestClient(create_app(settings), base_url=BASE_URL) as client:
        exercise = create(client, SYNTHETIC)
        post(client, f"{exercise}/start", {})
        finish(client, exercise)
        solve(client, exercise)
        before = report(client, exercise)
    with TestClient(create_app(settings), base_url=BASE_URL) as restarted:
        assert report(restarted, exercise) == before
        assert len(reports(restarted)) == 1
        assert restarted.get(URL).json()[0]["score"] == 100


def test_investigations_from_before_scoring_get_a_report(
    settings: Settings, client: TestClient, exercise: str
) -> None:
    solve(client, exercise)
    database = Database(settings.database_path)
    with database.session() as session:
        session.execute(delete(Row))
    database.dispose()
    assert [item["score"] for item in reports(client)] == [100]


def test_history_has_no_limit_and_newest_come_first(client: TestClient) -> None:
    ids = [create(client, SYNTHETIC) for _ in range(120)]
    assert [item["id"] for item in client.get(URL).json()] == ids[::-1]
    first, second = ids[:2]
    for item in (second, first):
        post(client, f"{item}/start", {})
        finish(client, item)
        solve(client, item)
    assert [item["exercise_id"] for item in reports(client)] == [first, second]


def test_ai_text_is_labelled_in_the_report(client: TestClient, exercise: str) -> None:
    solve(client, exercise)
    with fake_ai() as ai:
        connect(client, ai)
        ai.answers = [COACHING | {"overview": "<b>Well done</b>"}]
        post(client, f"{exercise}/coaching")
    full = report(client, exercise)
    assert full["ai_explanation"]["origin"] == "ai"
    text = markdown(client, exercise)
    assert "Written by the AI model test-model" in text
    assert "<b>" not in text


def test_wazuh_evidence_and_actions(wazuh: TestClient, fake: FakeWazuh) -> None:
    choose(wazuh)
    exercise = run_exercise(wazuh)["id"]
    add(fake, 1, "training-admin")
    fake.documents[-1]["_source"]["rule"]["description"] = "<img src=x>"
    [alert] = post(wazuh, f"{exercise}/alerts/refresh")["items"]
    submit(wazuh, exercise, {}, {("wazuh", str(alert["id"]))})
    full = report(wazuh, exercise)
    assert [item["source"] for item in full["evidence"]] == ["wazuh"]
    assert (full["agent_name"], full["telemetry_mode"]) == ("test-host-1", "native")
    assert {action["status"] for action in full["actions"]} == {"completed"}
    text = markdown(wazuh, exercise)
    assert "\\<img src=x\\> (rule 5710) (Wazuh telemetry)" in text
    assert "What the simulation did" in text
    assert "username: training-" in text
