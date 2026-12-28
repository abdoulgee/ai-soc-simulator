"""Deterministic scoring. The same scenario and investigation always give the same result.

This module uses no clock, database, randomness or AI. See docs/scenarios.md for the rules. Raise
RULES_VERSION whenever a change here could alter a score or a level.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict

from app.engine.scenario_schema import (
    AnswerCriterion,
    AnyCriterion,
    ChoiceTask,
    Evidence,
    EvidenceCriterion,
    Scenario,
    ScoreCategory,
    TextCriterion,
    WazuhEvidence,
)

RULES_VERSION = 1

Source = Literal["wazuh", "local", "synthetic"]
Level = Literal["excellent", "good", "developing", "beginning"]
Outcome = Literal["correct", "missed", "incorrect"]

LEVELS: tuple[tuple[int, Level], ...] = ((90, "excellent"), (75, "good"), (50, "developing"))
# Without a critical finding, the level is at most "developing". The score itself is not changed.
LEVEL_LIMIT_SCORE = 74

ADVICE: dict[ScoreCategory, str] = {
    "threat_identification": "Decide what kind of activity you see, and who or what caused it, "
    "before you look at details. Test your first idea against records that could disprove it.",
    "evidence_collection": "Mark every kind of record that supports your conclusion. "
    "A conclusion without evidence cannot be checked by anybody else.",
    "event_correlation": "Put the records in order of time. Then connect them by what they share, "
    "such as an account, an address, a file or a computer.",
    "attack_technique": "Compare what the records show with the description of each MITRE ATT&CK "
    "technique. Choose only techniques that a record supports.",
    "impact_assessment": "Ask what the activity achieved, not only what it attempted. "
    "Look for a success after the failures, and for what changed afterwards.",
    "completeness": "Go through the whole period, including its beginning and its end, "
    "before you decide that nothing else happened.",
    "response": "Contain the problem and preserve the evidence first. "
    "Then remove the cause and restore normal work.",
    "report_quality": "Write what happened, in which order, how you know it and what is uncertain. "
    "Somebody who has not seen the records must be able to follow it.",
}


@dataclass(frozen=True)
class Record:
    """An alert or synthetic record that was available to the analyst."""

    source: Source
    id: str
    label: str
    time: datetime
    rule_id: str | None = None


class _Result(BaseModel):
    model_config = ConfigDict(frozen=True)


class Finding(_Result):
    id: str
    category: ScoreCategory
    importance: Literal["critical", "required", "optional"]
    outcome: Outcome
    points: int
    possible: int
    question: str
    given: list[str]
    expected: list[str]
    note: str | None
    explanation: str


class PenaltyResult(_Result):
    question: str
    answer: str
    points: int
    reason: str


class CategoryScore(_Result):
    category: ScoreCategory
    points: int
    possible: int


class ExpectedRecord(_Result):
    source: Source
    id: str
    label: str
    time: datetime
    is_marked: bool


class EvidenceCoverage(_Result):
    description: str
    records: list[ExpectedRecord]


class Recommendation(_Result):
    category: ScoreCategory
    lost_points: int
    text: str


class ScoringResult(_Result):
    rules_version: int
    score: int
    level: Level
    level_is_limited: bool
    findings_points: int  # before penalties
    summary: str
    categories: list[CategoryScore]
    findings: list[Finding]
    penalties: list[PenaltyResult]
    coverage: list[EvidenceCoverage]
    other_marked_records: int  # marked, but not among the expected evidence. No effect on points.
    recommendations: list[Recommendation]


def evaluate(
    scenario: Scenario,
    answers: Mapping[str, Sequence[str] | str],
    marked: Set[tuple[str, str]],
    records: Sequence[Record],
) -> ScoringResult:
    """``marked`` contains the source and ID of each record that the analyst chose as evidence."""
    rubric = scenario.evaluation_rubric
    coverage = {item.id: _coverage(item, marked, records) for item in scenario.expected_evidence}
    findings = [_finding(scenario, item, answers, coverage) for item in rubric.criteria]

    penalties = []
    tasks = {task.id: task for task in scenario.analyst_tasks}
    for penalty in rubric.penalties:
        task = tasks[penalty.task_id]
        if isinstance(task, ChoiceTask) and penalty.option_id in _selected(answers, task.id):
            penalties.append(
                PenaltyResult(
                    question=task.prompt,
                    answer=_labels(task, {penalty.option_id})[0],
                    points=penalty.points,
                    reason=penalty.reason,
                )
            )

    earned = sum(finding.points for finding in findings)
    score = max(0, earned - sum(penalty.points for penalty in penalties))
    level = level_for(score)
    missed_critical = any(f.importance == "critical" and f.outcome != "correct" for f in findings)
    limited = level_for(min(score, LEVEL_LIMIT_SCORE)) if missed_critical else level

    categories = _categories(findings)
    expected = {(r.source, r.id) for item in coverage.values() for r in item.records}
    return ScoringResult(
        rules_version=RULES_VERSION,
        score=score,
        level=limited,
        level_is_limited=limited != level,
        findings_points=earned,
        summary=rubric.summary,
        categories=categories,
        findings=findings,
        penalties=penalties,
        coverage=list(coverage.values()),
        other_marked_records=len(marked - expected),
        recommendations=[
            Recommendation(
                category=item.category,
                lost_points=item.possible - item.points,
                text=ADVICE[item.category],
            )
            # The sort is stable, so equal losses keep the order of the categories.
            for item in sorted(categories, key=lambda c: c.points - c.possible)
            if item.points < item.possible
        ],
    )


def level_for(score: int) -> Level:
    return next((level for minimum, level in LEVELS if score >= minimum), "beginning")


def _coverage(
    item: Evidence, marked: Set[tuple[str, str]], records: Sequence[Record]
) -> EvidenceCoverage:
    def matches(record: Record) -> bool:
        if isinstance(item, WazuhEvidence):
            rule_ids = {"wazuh": item.rule_ids, "local": item.local_rule_ids}
            return record.rule_id in rule_ids.get(record.source, [])
        return record.source == "synthetic" and record.id in item.event_ids

    return EvidenceCoverage(
        description=item.description,
        records=[
            ExpectedRecord(
                source=record.source,
                id=record.id,
                label=record.label,
                time=record.time,
                is_marked=(record.source, record.id) in marked,
            )
            for record in records
            if matches(record)
        ],
    )


def _finding(
    scenario: Scenario,
    criterion: AnyCriterion,
    answers: Mapping[str, Sequence[str] | str],
    coverage: Mapping[str, EvidenceCoverage],
) -> Finding:
    outcome: Outcome
    note = None
    if isinstance(criterion, EvidenceCriterion):
        item = coverage[criterion.evidence_id]
        available = len(item.records)
        count = sum(record.is_marked for record in item.records)
        outcome = "correct" if count >= criterion.minimum else "missed"
        question = item.description
        given = [f"{_count(count, 'matching record')} marked"] if count else []
        expected = [f"At least {_count(criterion.minimum, 'matching record')} marked"]
        if available < criterion.minimum:
            note = (
                f"This exercise contained only {_count(available, 'matching record')}, "
                "so these points could not be reached."
            )
    else:
        task = next(task for task in scenario.analyst_tasks if task.id == criterion.task_id)
        question = task.prompt
        if isinstance(criterion, TextCriterion):
            text = answers.get(task.id, "")
            words = len(text.split()) if isinstance(text, str) else 0
            outcome = "correct" if words >= criterion.minimum_words else "missed"
            given = [_count(words, "word")] if words else []
            expected = [f"At least {_count(criterion.minimum_words, 'word')}"]
        elif isinstance(task, ChoiceTask):
            outcome, given, expected = _answer(criterion, task, answers)
        else:  # the scenario schema makes this impossible
            raise TypeError(f"Criterion {criterion.id} does not fit task {task.id}")
    return Finding(
        id=criterion.id,
        category=criterion.category,
        importance=criterion.importance,
        outcome=outcome,
        points=criterion.points if outcome == "correct" else 0,
        possible=criterion.points,
        question=question,
        given=given,
        expected=expected,
        note=note,
        explanation=criterion.explanation,
    )


def _answer(
    criterion: AnswerCriterion, task: ChoiceTask, answers: Mapping[str, Sequence[str] | str]
) -> tuple[Outcome, list[str], list[str]]:
    selected, correct = _selected(answers, task.id), set(criterion.correct)
    outcome: Outcome = "incorrect"
    if selected == correct:
        outcome = "correct"
    elif selected < correct:  # incomplete, but nothing in it is wrong
        outcome = "missed"
    return outcome, _labels(task, selected), _labels(task, correct)


def _selected(answers: Mapping[str, Sequence[str] | str], task_id: str) -> set[str]:
    answer = answers.get(task_id, [])
    return set() if isinstance(answer, str) else set(answer)


def _labels(task: ChoiceTask, option_ids: Set[str]) -> list[str]:
    return [option.label for option in task.options if option.id in option_ids]


def _categories(findings: Sequence[Finding]) -> list[CategoryScore]:
    points: defaultdict[ScoreCategory, int] = defaultdict(int)
    possible: defaultdict[ScoreCategory, int] = defaultdict(int)
    for finding in findings:
        points[finding.category] += finding.points
        possible[finding.category] += finding.possible
    return [
        CategoryScore(category=category, points=points[category], possible=possible[category])
        for category in get_args(ScoreCategory)
        if possible[category]
    ]


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"
