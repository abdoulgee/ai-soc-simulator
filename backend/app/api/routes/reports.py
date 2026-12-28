from typing import Literal

from fastapi import APIRouter, Response

from app.api.dependencies import ReportServiceDep
from app.schemas.reports import Report, ReportSummary
from app.services.report_markdown import to_markdown

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def list_reports(service: ReportServiceDep) -> list[ReportSummary]:
    """One report for each submitted investigation, newest first."""
    return service.summaries()


@router.get("/{exercise_id}")
def get_report(exercise_id: str, service: ReportServiceDep) -> Report:
    return service.get(exercise_id)


@router.get("/{exercise_id}/export")
def export_report(
    exercise_id: str, service: ReportServiceDep, format: Literal["markdown", "json"] = "markdown"
) -> Response:
    """The report as a file."""
    report = service.get(exercise_id)
    if format == "json":
        content, media_type, suffix = report.model_dump_json(indent=2), "application/json", "json"
    else:
        content, media_type, suffix = to_markdown(report), "text/markdown", "md"
    # The scenario ID contains only lower-case letters, digits and hyphens.
    name = f"report-{report.scenario_id}-{report.submitted_at:%Y-%m-%d-%H%M}.{suffix}"
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
