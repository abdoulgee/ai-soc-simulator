"""The result of a submitted investigation. This is the only output that reveals ground truth."""

from datetime import datetime

from app.engine.scoring import ScoringResult


class Evaluation(ScoringResult):
    evaluated_at: datetime
