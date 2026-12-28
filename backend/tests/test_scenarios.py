import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.engine.actions import create_catalogue
from app.engine.scenario_registry import BUILT_IN_DIRECTORY, ScenarioRegistry
from app.engine.scenario_schema import SyntheticEvidence, WazuhEvidence
from app.engine.scenario_validator import (
    MAX_FILE_BYTES,
    ScenarioInvalid,
    load_scenario,
    parse_scenario,
)
from app.schemas.scenarios import ScenarioSummary

URL = "/api/v1/scenarios"
NATIVE, SYNTHETIC = "ssh-login-attempts", "stolen-account"
IDS = {
    NATIVE, SYNTHETIC, "unexpected-file-changes", "unfamiliar-web-file", "quiet-connections",
}  # fmt: skip

CATALOGUE = create_catalogue(Settings(data_dir=Path("/nonexistent")))
REGISTRY = ScenarioRegistry(CATALOGUE)


def load(scenario_id: str) -> dict[str, Any]:
    data = yaml.safe_load((BUILT_IN_DIRECTORY / f"{scenario_id}.yaml").read_text())
    assert isinstance(data, dict)
    return data


def problems(data: Any) -> str:
    content = data if isinstance(data, str) else yaml.dump(data, Dumper=PlainDumper)
    with pytest.raises(ScenarioInvalid) as error:
        load_scenario(content, CATALOGUE)
    return "\n".join(f"{p.location}: {p.message}" for p in error.value.problems)


class PlainDumper(yaml.SafeDumper):
    def ignore_aliases(self, data: Any) -> bool:
        return True


def test_all_built_in_scenarios_are_valid() -> None:
    assert REGISTRY.rejected == []
    assert {scenario.id for scenario in REGISTRY.all()} == IDS


def test_wazuh_rule_ids_match_the_verified_ruleset() -> None:
    # Read from the Wazuh 4.14.12 ruleset. Check the ruleset before extending this list.
    verified = {"5710", "5712", "550", "553", "554"}
    used = {
        rule_id
        for scenario in REGISTRY.all()
        for item in scenario.expected_evidence
        if isinstance(item, WazuhEvidence)
        for rule_id in item.rule_ids
    }
    assert used == verified


def test_synthetic_records_use_documentation_addresses_only() -> None:
    import re

    for scenario in REGISTRY.all():
        for event in scenario.synthetic_events:
            for address in re.findall(r"\d+\.\d+\.\d+\.\d+", event.log):
                assert address.startswith(("192.0.2.", "198.51.100.", "203.0.113."))


Change = Callable[[dict[str, Any]], object]


@pytest.mark.parametrize(
    ("base", "change", "expected"),
    [
        (NATIVE, lambda s: s.pop("name"), "name: Field required"),
        (NATIVE, lambda s: s.update(command="rm -rf /"), "command: Extra inputs"),
        (NATIVE, lambda s: s.update(version="1"), "version: Input should be a valid integer"),
        (NATIVE, lambda s: s.update(difficulty="easy"), "difficulty:"),
        (NATIVE, lambda s: s.update(risk_level="high"), "risk_level:"),
        (NATIVE, lambda s: s.update(risk_level="none"), "cannot have risk_level none"),
        (NATIVE, lambda s: s.update(allowed_action_ids=[]), "allowed_action_ids is required"),
        (NATIVE, lambda s: s.update(allowed_action_ids=["ls; id"]), "allowed_action_ids.0:"),
        (NATIVE, lambda s: s.pop("target_requirements"), "target_requirements is required"),
        (NATIVE, lambda s: s["target_requirements"].update(target="10.0.0.1"), "target:"),
        (NATIVE, lambda s: s.update(required_wazuh_sources=[]), "required_wazuh_sources is"),
        (NATIVE, lambda s: s["execution_limits"].update(maximum_actions=0), "at least 1"),
        (NATIVE, lambda s: s["execution_limits"].update(maximum_actions=51), "maximum_actions"),
        (NATIVE, lambda s: s.update(synthetic_events=load(SYNTHETIC)["synthetic_events"]),
         "cannot contain synthetic_events"),
        (NATIVE, lambda s: s.update(telemetry_mode="mixed"), "synthetic_events is required"),
        (SYNTHETIC, lambda s: s.update(allowed_action_ids=["linux.x"]), "cannot have actions"),
        (NATIVE, lambda s: s.pop("action_plan"), "action_plan is required"),
        (NATIVE, lambda s: s["execution_limits"].update(maximum_actions=9), "more steps than"),
        (NATIVE, lambda s: s["execution_limits"].update(maximum_duration_seconds=60), "do not fit"),
        (NATIVE, lambda s: s["action_plan"][0].update(action_id="linux.other"),
         "linux.other, which is not in allowed_action_ids"),
        (NATIVE, lambda s: s.update(allowed_action_ids=["linux.ssh_invalid_user_login", "linux.x"]),
         "linux.x is not a registered action"),
        (NATIVE, lambda s: s["action_plan"][2].update(parameters={"username": "root"}),
         "action_plan.2: The parameters are not allowed"),
        (SYNTHETIC, lambda s: s.update(risk_level="low"), "needs risk_level none"),
        (SYNTHETIC, lambda s: s["synthetic_events"][0].update(id="alert-1"), "events.0.id"),
        (SYNTHETIC, lambda s: s["synthetic_events"][0].update(rule_id="5710"), "Extra inputs"),
        (SYNTHETIC, lambda s: s["synthetic_events"][0].update(id="syn-02"),
         "duplicate synthetic event syn-02"),
        (SYNTHETIC, lambda s: s["expected_evidence"][0].update(event_ids=["syn-99"]),
         "unknown event syn-99"),
        (SYNTHETIC, lambda s: s["evaluation_rubric"]["criteria"][3].update(minimum=2),
         "needs more records"),
        (NATIVE, lambda s: s["evaluation_rubric"]["criteria"][0].update(points=19), "not 99"),
        (NATIVE, lambda s: s["evaluation_rubric"]["criteria"][0].update(task_id="nope"),
         "unknown task nope"),
        (NATIVE, lambda s: s["evaluation_rubric"]["criteria"][0].update(task_id="report"),
         "does not fit the type"),
        (NATIVE, lambda s: s["evaluation_rubric"]["criteria"][0].update(correct=["nope"]),
         "unknown option nope"),
        (NATIVE, lambda s: s["evaluation_rubric"]["criteria"][0].update(
            correct=["brute-force", "user-mistake"]), "exactly one correct option"),
        (NATIVE, lambda s: s["evaluation_rubric"]["criteria"][1].update(evidence_id="nope"),
         "unknown evidence nope"),
        (NATIVE, lambda s: s["evaluation_rubric"]["penalties"][0].update(option_id="nope"),
         "unknown option response/nope"),
        (NATIVE, lambda s: s["evaluation_rubric"]["penalties"][0].update(option_id="restrict-ssh"),
         "cannot have a penalty"),
        (NATIVE, lambda s: s["analyst_tasks"][1].update(id="activity"), "duplicate task activity"),
    ],
)  # fmt: skip
def test_mistakes_are_found(base: str, change: Change, expected: str) -> None:
    data = copy.deepcopy(load(base))
    change(data)
    assert expected in problems(data)


def test_a_scenario_without_local_rules_needs_wazuh() -> None:
    data = load(NATIVE)
    for item in data["expected_evidence"]:
        del item["local_rule_ids"]
    scenario = parse_scenario(yaml.dump(data, Dumper=PlainDumper))
    assert scenario.telemetry_sources == ["wazuh"]
    assert ScenarioSummary.from_scenario(scenario).requires_wazuh


def test_mixed_scenarios_are_supported() -> None:
    data, synthetic = load(NATIVE), load(SYNTHETIC)
    data["telemetry_mode"] = "mixed"
    data["synthetic_events"] = synthetic["synthetic_events"]
    data["expected_evidence"] += synthetic["expected_evidence"]
    scenario = parse_scenario(yaml.dump(data, Dumper=PlainDumper))
    assert any(isinstance(item, SyntheticEvidence) for item in scenario.expected_evidence)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("name: [", "not valid YAML"),
        ("- a\n- b", "must contain a mapping"),
        ("", "must contain a mapping"),
        ("id: a\nid: b", "line 2, column 1: This is not valid YAML: the key 'id' appears twice"),
        ("a: &x [1]\nb: *x", "aliases are not allowed"),
        ("a: !!python/object/apply:os.system ['id']", "not valid YAML"),
        ("[" * 5000, "not valid YAML"),
        ("a: 2026-99-99", "not valid YAML"),
        ("a: \x00", "not valid YAML"),
        ("#" * (MAX_FILE_BYTES + 1), "too large"),
    ],
)
def test_hostile_or_broken_files_are_rejected(content: str, expected: str) -> None:
    assert expected in problems(content)


def test_registry_reports_broken_files_and_keeps_the_rest(tmp_path: Path) -> None:
    good = (BUILT_IN_DIRECTORY / f"{NATIVE}.yaml").read_text()
    (tmp_path / f"{NATIVE}.yaml").write_text(good)
    (tmp_path / "other-name.yaml").write_text(good)
    (tmp_path / "broken.yaml").write_text("id: broken")
    (tmp_path / "binary.yaml").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "notes.txt").write_text("ignored")
    registry = ScenarioRegistry(CATALOGUE, tmp_path)
    assert [scenario.id for scenario in registry.all()] == [NATIVE]
    assert [item.file for item in registry.rejected] == [
        "binary.yaml", "broken.yaml", "other-name.yaml",
    ]  # fmt: skip


def test_list_is_ordered_by_difficulty(client: TestClient) -> None:
    body = client.get(URL).json()
    assert {item["id"] for item in body["items"]} == IDS
    assert [item["difficulty"] for item in body["items"]] == [
        "beginner", "beginner", "intermediate", "intermediate", "intermediate",
    ]  # fmt: skip
    assert body["rejected"] == []
    assert not any(item["requires_wazuh"] for item in body["items"])


@pytest.mark.parametrize("scenario_id", sorted(IDS))
def test_api_never_reveals_the_ground_truth(client: TestClient, scenario_id: str) -> None:
    scenario = REGISTRY.get(scenario_id)
    assert scenario is not None
    responses = client.get(URL).text + client.get(f"{URL}/{scenario_id}").text
    rubric = scenario.evaluation_rubric
    secrets = [rubric.summary]
    secrets += [text for c in rubric.criteria for text in (c.explanation, f'"{c.id}"')]
    secrets += [penalty.reason for penalty in rubric.penalties]
    secrets += [event.log for event in scenario.synthetic_events]
    secrets += [
        "rubric",
        "criteria",
        "correct",
        "action_plan",
        "training-admin",
        "rule_ids",
        "event_ids",
        "points",
        "syn-",
    ]
    for item in scenario.expected_evidence:
        if isinstance(item, WazuhEvidence):
            secrets += [f'"{rule_id}"' for rule_id in item.rule_ids]
    for secret in secrets:
        assert secret not in responses


def test_detail(client: TestClient) -> None:
    body = client.get(f"{URL}/{NATIVE}").json()
    assert [a["id"] for a in body["permitted_actions"]] == ["linux.ssh_invalid_user_login"]
    assert body["maximum_actions"] == 12
    assert len(body["setup"]) == 2
    assert body["tasks"][0]["options"][1] == {
        "id": "brute-force",
        "label": "Repeated login attempts with guessed account names",
    }
    assert client.get(f"{URL}/missing").status_code == 404


def test_validate_endpoint(client: TestClient) -> None:
    content = (BUILT_IN_DIRECTORY / f"{NATIVE}.yaml").read_text()
    good = client.post(f"{URL}/validate", json={"content": content})
    assert good.json() == {"valid": True, "problems": []}
    bad = client.post(f"{URL}/validate", json={"content": "id: x"}).json()
    assert bad["valid"] is False
    assert {"location": "name", "message": "Field required"} in bad["problems"]
