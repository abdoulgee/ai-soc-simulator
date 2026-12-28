# Technical Architecture
# AI SOC Simulator

Version: 1.0

## 1. Architecture Overview

AI SOC Simulator uses a modular local-first architecture.

The frontend communicates with a local FastAPI backend. The backend manages scenarios, simulation execution, AI provider integrations, Wazuh connections, investigation data, and evaluation.

The application detects the activity of its exercises itself. It can also connect to an existing Wazuh deployment, which remains an independent service.

## 2. Technology Stack

### Backend
- Python 3.12+
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- Alembic
- httpx
- WebSockets
- pytest

### Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- Recharts
- React Router
- TanStack Query
- A reusable component library

### Desktop Packaging
For the initial release, prioritise a reliable local application with a bundled frontend and locally running backend.

Keep the application architecture compatible with a future desktop shell such as Tauri.

Do not introduce Docker as a runtime dependency.

## 3. High-Level Architecture

User
 |
 v
React Frontend
 |
 | HTTP / WebSocket
 v
FastAPI Backend
 |
 +-- API Layer
 |
 +-- Authentication / Local Security
 |
 +-- Configuration Service
 |
 +-- Wazuh Integration
 |    +-- Manager API Client
 |    +-- Indexer API Client
 |    +-- Alert Retrieval
 |    +-- Alert Normalisation
 |
 +-- AI Integration
 |    +-- Provider Interface
 |    +-- Provider Adapters
 |    +-- Agent Orchestrator
 |
 +-- Scenario Engine
 |    +-- Scenario Registry
 |    +-- Scenario Validator
 |    +-- Execution Planner
 |    +-- Safety Controller
 |    +-- Simulation Executor
 |    +-- Cleanup Manager
 |
 +-- Investigation Service
 |
 +-- Evaluation Engine
 |
 +-- Report Service
 |
 +-- SQLite Database

## 4. Backend Structure

Recommended structure:

backend/
  app/
    main.py

    api/
      routes/
        health.py
        system.py
        setup.py
        wazuh.py
        ai.py
        scenarios.py
        exercises.py
        alerts.py
        investigations.py
        reports.py
      websocket.py

    core/
      config.py
      security.py
      logging.py
      exceptions.py

    database/
      database.py
      models.py
      repositories/

    integrations/
      wazuh/
        manager_client.py
        indexer_client.py
        alert_service.py
        normalizer.py
        version.py

      ai/
        base.py
        registry.py
        providers/
        prompts/

    engine/
      scenario_registry.py
      scenario_validator.py
      orchestrator.py
      safety_controller.py
      executor.py
      action_catalog.py
      cleanup.py
      lifecycle.py

    investigation/
      service.py
      evidence.py
      correlation.py

    evaluation/
      engine.py
      rubric.py
      scoring.py
      feedback.py

    reports/
      service.py
      exporter.py

    schemas/
    services/
    workers/

  tests/
  alembic/
  pyproject.toml

## 5. Frontend Structure

frontend/
  src/
    app/
      App.tsx
      router.tsx

    components/
      layout/
      navigation/
      dashboard/
      alerts/
      forms/
      charts/
      common/

    features/
      setup/
      wazuh/
      ai-providers/
      scenarios/
      exercises/
      investigations/
      reports/
      settings/

    hooks/
    services/
    types/
    utils/
    styles/

    main.tsx

## 6. Wazuh Integration

Implement two independent API clients.

### Manager API Client

Responsible for supported Manager API operations.

Responsibilities:
- Authentication.
- Connection testing.
- Version information where available.
- Agent information where permitted.
- Health information where supported.

### Indexer API Client

Responsible for querying indexed security events.

Responsibilities:
- Authentication.
- Connection testing.
- Alert searches.
- Pagination.
- Time-range filtering.
- Bounded result sizes.
- Query validation.

Do not assume Manager API and Indexer API share credentials, ports, or authentication behaviour.

Use configurable connection settings.

TLS certificate verification must remain enabled by default.

The integration must be read-only in the MVP.

### Alert Normalisation

Convert retrieved alerts into a consistent internal alert model.

Preserve:
- Original Wazuh alert ID.
- Original timestamp.
- Original rule information.
- Original agent information.
- Original raw JSON.

Never discard the original source data.

### Alert Correlation

The correlation service should use:
- Exercise time window.
- Known target agent IDs.
- Scenario identifiers.
- Expected event types.
- Available event metadata.

Do not associate an alert with an exercise merely because it arrived during the exercise.

Correlation confidence should be recorded.

## 7. AI Provider Architecture

Create a common provider interface.

Example conceptual interface:

- generate()
- test_connection()
- get_models()

Each provider adapter implements this interface.

Keep provider-specific logic isolated.

AI API keys must:
- Be stored outside frontend code.
- Never be written into ordinary logs.
- Be masked in the UI.
- Be excluded from normal API responses.

The application should support disabling AI functionality and using deterministic scenarios.

## 8. AI Agent Architecture

AI agents are planners, not unrestricted executors.

Recommended logical agents:

### Scenario Planner
Understands scenario objectives and proposes a permitted sequence of actions.

### Simulation Agent
Proposes registered actions within the scenario's permitted action list.

### Analyst Coach
Provides feedback after the investigation is submitted.

### Evaluation Explainer
Explains deterministic scoring results.

All agent outputs must be validated.

AI output must never be passed directly into a shell.

## 9. Safety Controller

The safety controller is a mandatory boundary between AI proposals and execution.

Every action must pass:

1. Schema validation.
2. Action catalogue validation.
3. Scenario permission validation.
4. Target authorisation validation.
5. Parameter validation.
6. Execution limit validation.
7. Risk policy validation.

If any check fails, reject the action and record the reason.

Actions must use typed parameters rather than arbitrary command strings.

Example conceptual action:

{
  "action_id": "linux.auth_failure_simulation",
  "target_id": "authorised-local-endpoint",
  "parameters": {
    "attempt_count": 3
  }
}

This is an illustrative schema, not permission to implement arbitrary command execution.

## 10. Simulation Executor

The executor runs only registered action handlers.

Each handler must define:
- Action ID.
- Input schema.
- Target requirements.
- Risk classification.
- Maximum duration.
- Execution method.
- Cancellation behaviour.
- Cleanup behaviour.

Use supervised processes where local OS operations are required.

Do not use eval(), exec(), arbitrary shell strings, or AI-generated scripts.

The executor must:
- Enforce timeouts.
- Record execution results.
- Support cancellation.
- Prevent duplicate execution.
- Enforce concurrency limits.
- Stop queued actions when an exercise is stopped.

## 11. Telemetry Modes

Support three modes.

### Native
The scenario performs approved local actions intended to produce endpoint activity. Each exercise uses one source: local telemetry, where the application detects the activity with fixed read-only rules, or an installed Wazuh agent.

Local alerts must not be represented as Wazuh alerts.

### Synthetic
The scenario uses clearly labelled synthetic training records.

Synthetic records must not be inserted into Wazuh and represented as real Wazuh alerts.

### Mixed
The scenario combines native activity with separately labelled synthetic context.

The UI and database must preserve telemetry provenance.

## 12. Scenario Schema

Each scenario should contain:

- id
- version
- name
- description
- difficulty
- objectives
- telemetry_mode
- target_requirements
- allowed_action_ids
- expected_evidence
- required_wazuh_sources
- analyst_tasks
- evaluation_rubric
- cleanup_policy
- risk_level
- maximum_duration
- maximum_actions

Use JSON or YAML for built-in scenario definitions.

Validate scenario files before loading them.

## 13. Exercise Lifecycle

Recommended states:

- draft
- ready
- running
- paused
- stopping
- completed
- failed
- cancelled

Allowed transitions must be explicitly defined.

Stopping an exercise must:
- Reject new actions.
- Cancel queued actions.
- Signal running supervised tasks to stop.
- Run permitted cleanup handlers.
- Persist the final exercise state.

Do not automatically resume exercises after an application restart.

## 14. Database Design

Use SQLite for local persistence.

Recommended tables:

### settings
Application configuration metadata.

### wazuh_connections
Connection details and references to protected credentials.

### ai_providers
Provider configuration and protected API key references.

### scenarios
Scenario metadata and version information.

### exercises
Exercise lifecycle and execution details.

### simulation_actions
Proposed, approved, rejected, and executed actions.

### alerts
Retrieved alert metadata and source information.

### investigations
Analyst investigation records.

### investigation_notes
Notes and observations.

### evidence_links
Connections between alerts and investigation findings.

### evaluations
Final scoring results.

### reports
Report metadata and content.

### audit_logs
Security-sensitive application actions.

Store secrets separately from ordinary application data wherever possible.

Use database migrations.

## 15. API Design

Base path: /api/v1

### System
GET /health
GET /system/info
GET /setup/status

### Wazuh
GET /wazuh/connections
POST /wazuh/connections
POST /wazuh/connections/{id}/test
GET /wazuh/agents
GET /wazuh/alerts

### AI
GET /ai/providers
POST /ai/providers
POST /ai/providers/{id}/test

### Scenarios
GET /scenarios
GET /scenarios/{id}
POST /scenarios/validate

### Exercises
GET /exercises
POST /exercises
POST /exercises/{id}/start
POST /exercises/{id}/pause
POST /exercises/{id}/resume
POST /exercises/{id}/stop
GET /exercises/{id}

### Investigation
GET /exercises/{id}/investigation
PUT /exercises/{id}/investigation
POST /exercises/{id}/investigation/submit

### Evaluation
GET /exercises/{id}/evaluation

### Reports
GET /reports
GET /reports/{id}

Use WebSockets for real-time exercise and alert updates.

All endpoints must validate input and enforce local application permissions.

## 16. Local Security

- Bind backend to 127.0.0.1 by default.
- Do not expose the API to the public network by default.
- Use secure credential storage.
- Avoid secrets in logs.
- Validate all incoming data.
- Restrict CORS to the local frontend origin.
- Protect state-changing operations.
- Maintain audit logs.
- Apply request timeouts.
- Limit payload sizes.
- Do not allow arbitrary file paths from AI output.

## 17. Testing Strategy

### Unit Tests
- Scenario validation.
- Safety controller.
- Action catalogue.
- Lifecycle transitions.
- Scoring.
- Alert normalisation.

### Integration Tests
- Wazuh API clients.
- AI provider adapters.
- Database persistence.
- Exercise execution.
- Alert correlation.

### Frontend Tests
- Setup flow.
- Connection status.
- Scenario selection.
- Exercise controls.
- Investigation submission.
- Report rendering.

### Safety Tests
- Reject unknown action IDs.
- Reject unauthorised targets.
- Reject malformed parameters.
- Reject out-of-policy actions.
- Verify cancellation.
- Verify timeout enforcement.
- Verify synthetic data labelling.

## 18. Development Priorities

Build in this order:

1. Project foundation.
2. Database and configuration.
3. Wazuh connection.
4. Real alert retrieval.
5. Scenario registry.
6. Safety controller.
7. Simulation executor.
8. Exercise lifecycle.
9. Investigation workspace.
10. Evaluation engine.
11. Reports.
12. AI orchestration.
13. Packaging and release.