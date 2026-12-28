# Implementation Roadmap
# AI SOC Simulator

Version: 1.0

## Development Strategy

Build the project incrementally.

Do not attempt to implement the entire product in one step.

Every phase must produce working, testable functionality before the next phase begins.

## Phase 1 — Project Foundation

Objectives:
- Establish backend and frontend.
- Configure development environment.
- Create application structure.
- Configure SQLite.
- Add database migrations.
- Create health endpoints.
- Create frontend navigation.
- Establish consistent API communication.

Deliverables:
- Running FastAPI backend.
- Running React frontend.
- SQLite database.
- Basic application layout.
- Health status screen.

Acceptance:
The application starts locally and frontend can communicate with backend.

## Phase 2 — Configuration and Wazuh Integration

Objectives:
- Build Wazuh connection configuration.
- Implement Manager API client.
- Implement Indexer API client.
- Implement independent connection tests.
- Add TLS configuration.
- Retrieve real Wazuh alerts.
- Normalise alert data.

Deliverables:
- Wazuh setup interface.
- Manager connection test.
- Indexer connection test.
- Alert retrieval.
- Alert table.
- Alert detail panel.

Acceptance:
A user can connect an existing Wazuh deployment and view actual alerts.

## Phase 3 — Scenario System

Objectives:
- Create scenario schema.
- Create scenario registry.
- Build scenario validation.
- Add built-in scenario definitions.
- Create scenario library interface.
- Create scenario detail interface.

Deliverables:
- Scenario loader.
- Scenario validator.
- Scenario library.
- Scenario detail pages.

Acceptance:
The application can load, validate, and display built-in scenarios.

## Phase 4 — Safety and Simulation Engine

Objectives:
- Create registered action catalogue.
- Implement safety controller.
- Implement target authorisation.
- Implement execution limits.
- Implement supervised execution.
- Implement cancellation.
- Implement cleanup.
- Implement exercise lifecycle.

Deliverables:
- Action catalogue.
- Safety validation.
- Simulation executor.
- Exercise state management.
- Start, pause, resume, and stop controls.
- Execution audit records.

Acceptance:
Only approved registered actions can execute, and exercises can be safely stopped.

## Phase 5 — Wazuh Alert Correlation

Objectives:
- Connect exercises to relevant Wazuh alerts.
- Identify authorised endpoint targets.
- Use exercise time windows.
- Associate relevant evidence.
- Track correlation confidence.
- Preserve original Wazuh data.

Deliverables:
- Alert correlation service.
- Exercise alert view.
- Related evidence panel.

Acceptance:
Relevant real Wazuh alerts can be associated with an exercise without inventing or modifying alert records.

## Phase 6 — Investigation Workspace

Objectives:
- Create investigation models.
- Add analyst notes.
- Add evidence links.
- Add hypotheses.
- Add attack technique identification.
- Add impact assessment.
- Add response recommendations.
- Add submission workflow.

Deliverables:
- Investigation interface.
- Evidence management.
- Notes.
- Investigation persistence.
- Submission endpoint.

Acceptance:
A user can investigate an exercise and submit findings.

## Phase 7 — Evaluation Engine

Objectives:
- Define scoring rubric.
- Implement deterministic scoring.
- Evaluate required findings.
- Evaluate evidence references.
- Calculate category scores.
- Generate feedback.
- Store evaluation results.

Deliverables:
- Scoring engine.
- Evaluation report.
- Performance breakdown.
- Improvement recommendations.

Acceptance:
The same investigation and ground truth produce the same numeric score.

## Phase 8 — AI Integration

Objectives:
- Create provider interface.
- Implement provider adapters.
- Add provider configuration.
- Add connection tests.
- Implement scenario planning.
- Implement constrained AI action proposals.
- Add AI-assisted feedback.

Deliverables:
- AI provider settings.
- Provider adapters.
- Agent orchestration.
- Validated action proposals.
- AI coaching explanations.

Acceptance:
AI can assist with scenario execution and feedback without bypassing the safety controller.

## Phase 9 — Reports and History

Objectives:
- Exercise history.
- Report listing.
- Report detail.
- Report export.
- Score history.
- Performance trends.

Deliverables:
- History page.
- Reports page.
- Report export.
- Historical performance view.

Acceptance:
Completed exercises and reports remain available after application restart.

## Phase 10 — Testing and Hardening

Objectives:
- Unit tests.
- Integration tests.
- Frontend tests.
- Safety tests.
- Wazuh compatibility tests.
- Error handling.
- Performance checks.
- Security review.

Deliverables:
- Automated test suite.
- Installation documentation.
- Troubleshooting documentation.
- Release checklist.

Acceptance:
Core workflows pass automated tests and the application handles common failures safely.

## Phase 11 — Packaging and Open-Source Release

Objectives:
- Create Linux installation process.
- Create application startup scripts.
- Document dependencies.
- Add licence.
- Add contribution guidelines.
- Add issue templates.
- Add release instructions.

Deliverables:
- Installable Linux release.
- README.
- Licence.
- Contribution guide.
- Release notes.

Acceptance:
A new user can install and launch the application by following the documentation.

## Development Rules

1. Do not skip phases.
2. Do not build placeholder functionality and claim it is complete.
3. Do not use fake data where real integration is required.
4. Synthetic training data must be clearly labelled.
5. Keep backend and frontend responsibilities separate.
6. Write tests for security-sensitive code.
7. Document important architectural decisions.
8. Keep the application usable at every completed phase.