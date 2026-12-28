# Product Requirements Document (PRD)
# AI SOC Simulator

Version: 1.0
Status: Initial Product Specification

## 1. Product Summary

AI SOC Simulator is a standalone, local-first SOC training application. It detects the activity of its exercises itself, and can connect to an independently installed Wazuh environment.

It enables controlled adversarial simulations, real security telemetry collection, alert investigation, and objective SOC analyst evaluation.

## 2. Product Objectives

The product must:

- Provide a practical SOC analyst training environment.
- Detect exercise activity locally, without extra servers.
- Connect to existing Wazuh deployments, optionally.
- Support controlled AI-assisted attack simulations.
- Present real alerts for investigation, from local telemetry or Wazuh.
- Support synthetic scenarios where native telemetry is unnecessary.
- Evaluate analyst performance using scenario ground truth.
- Work as a standalone Linux desktop application.
- Avoid mandatory Docker or virtual machine dependencies.

## 3. Target Users

### Primary Users
- Cybersecurity learners.
- SOC Analyst Tier 1 candidates.
- Junior security analysts.
- Independent security practitioners.

### Secondary Users
- Cybersecurity instructors.
- Training organisations.
- Security teams building internal training exercises.

## 4. Core User Journey

1. User launches the application.
2. User completes initial setup.
3. Optionally, user enters Wazuh connection details.
4. Application then tests Manager and Indexer connectivity.
5. User selects a scenario.
6. User reviews the scenario objectives and safety information.
7. User starts the exercise.
8. Simulation engine executes approved actions.
9. The application or Wazuh detects the activity and generates alerts where native telemetry is used.
10. User investigates the alerts.
11. User submits their findings.
12. Evaluation engine calculates the score.
13. User views the final report.

## 5. Functional Requirements

### 5.1 Application Setup

The application must:
- Start locally without requiring cloud infrastructure.
- Provide an initial setup screen.
- Display backend and integration health.
- Store configuration securely where possible.
- Allow the user to change settings.
- Display useful setup and connection errors.

### 5.2 Wazuh Integration

The application must support separate connections to:

1. Wazuh Manager API.
2. Wazuh Indexer API.

Requirements:
- Configurable URLs and ports.
- Configurable credentials.
- TLS certificate verification enabled by default.
- Explicit configuration for trusted certificates.
- Separate connection tests.
- Wazuh version detection where available.
- Clear authentication and permission errors.
- Bounded alert queries.
- Pagination.
- Connection timeout handling.
- Read-only integration in the MVP.

The application must not:
- Install Wazuh.
- Change Wazuh configuration.
- Create or delete Wazuh agents.
- Modify detection rules.
- Modify Wazuh indices.
- Disable TLS verification automatically.

### 5.3 AI Provider Configuration

Users must be able to configure supported AI providers.

Requirements:
- Provider selection.
- API key configuration.
- Model selection where supported.
- Connection testing.
- Provider status.
- Clear error reporting.
- Ability to disable AI features.

AI provider credentials must not be exposed in frontend logs or returned through ordinary API responses.

### 5.4 Scenario Management

Users must be able to:
- View available scenarios.
- Read scenario descriptions.
- View difficulty levels.
- View learning objectives.
- View required telemetry.
- View execution risk.
- Start supported scenarios.
- View scenario history.

Each scenario must include:
- Unique ID.
- Name.
- Description.
- Version.
- Difficulty.
- Learning objectives.
- Telemetry mode.
- Target requirements.
- Permitted action IDs.
- Expected evidence.
- Required Wazuh sources or event types.
- Analyst tasks.
- Evaluation rubric.
- Cleanup instructions.
- Execution limits.

### 5.5 Simulation Control

The application must support:
- Start.
- Pause.
- Resume.
- Stop.
- Execution status.
- Action history.
- Error reporting.
- Automatic cancellation on application shutdown.

The stop operation must cancel pending actions and terminate supervised tasks.

The application must not automatically resume an exercise after restarting.

### 5.6 AI Agent System

AI agents may:
- Interpret scenario objectives.
- Propose approved actions.
- Explain simulation decisions.
- Adapt scenario sequencing within permitted boundaries.
- Help generate analyst feedback.

AI agents must not:
- Execute arbitrary shell commands.
- Access unrestricted terminal sessions.
- Run arbitrary downloaded code.
- Attack public IP addresses or external systems.
- Perform destructive operations.
- Steal credentials.
- Install persistence.
- Disable security monitoring.
- Modify the Wazuh deployment.

Every proposed action must be validated by the safety controller.

### 5.7 Simulation Execution

The execution engine must:
- Accept only registered action types.
- Validate action parameters.
- Verify target authorisation.
- Enforce timeouts.
- Enforce action limits.
- Record execution results.
- Support cancellation.
- Support scenario cleanup.

Native simulation actions must execute only against explicitly authorised local targets.

Synthetic telemetry must be stored and displayed separately from real evidence.

Local telemetry must:
- Only read, and only while an exercise runs.
- Watch only what the exercise needs.
- Report only what it observed, never what the simulation claims to have done.
- Be labelled as local telemetry, never as Wazuh telemetry.

### 5.8 Alert Management

The application must retrieve and display Wazuh alerts.

Alert fields should include:
- Alert ID.
- Timestamp.
- Rule ID.
- Rule description.
- Severity or level.
- Agent name.
- Agent ID.
- Source information where available.
- Event location.
- Relevant rule groups.
- Raw event JSON.

The application must:
- Support filtering.
- Support sorting.
- Support pagination.
- Display alert details.
- Identify the source of each record.
- Correlate relevant alerts with active exercises.

The application must never fabricate Wazuh alert IDs or claim synthetic records came from Wazuh.

### 5.9 Investigation Workspace

The analyst must be able to:
- Open an alert.
- Add investigation notes.
- Record observations.
- Identify suspicious evidence.
- Connect related events.
- Identify possible attack techniques.
- Record affected systems.
- Assess impact.
- Recommend response actions.
- Submit a final investigation.

The workspace should save progress automatically.

### 5.10 Evaluation Engine

Evaluation must be based on scenario-defined ground truth.

The scoring engine must be deterministic.

AI may provide explanations and coaching, but it must not independently change the numeric score.

Evaluation categories:
- Threat identification.
- Evidence collection.
- Event correlation.
- Attack technique identification.
- Impact assessment.
- Investigation completeness.
- Response recommendations.
- Report quality.

Each scenario defines:
- Required findings.
- Optional findings.
- Critical findings.
- Evidence references.
- Scoring weights.
- Penalties.
- Completion conditions.

### 5.11 Reports

Each completed exercise must produce a report containing:
- Exercise details.
- Scenario name.
- Duration.
- Analyst score.
- Category scores.
- Correct findings.
- Missed findings.
- Incorrect conclusions.
- Evidence reviewed.
- Recommended improvements.
- Ground-truth explanation.

Reports should be stored locally.

### 5.12 History

Users must be able to view:
- Previous exercises.
- Exercise dates.
- Scenario names.
- Completion status.
- Scores.
- Reports.

### 5.13 Real-Time Updates

The frontend should receive real-time updates for:
- Exercise status.
- Simulation activity.
- New alerts.
- Execution errors.
- Exercise completion.

Use WebSockets where appropriate.

## 6. Non-Functional Requirements

### Performance
- Application should remain responsive during simulations.
- Alert queries must be bounded.
- Long-running work must not block API request handling.
- Large event payloads must be handled safely.

### Security
- Localhost binding by default.
- Secure credential storage.
- No unrestricted AI execution.
- No public target execution.
- Strict input validation.
- Audit logging.
- TLS verification.
- Safe error messages.

### Reliability
- Graceful handling of unavailable Wazuh services.
- Recovery from AI provider failures.
- Clear execution states.
- No automatic exercise restart.
- Consistent database transactions.

### Maintainability
- Modular backend.
- Typed API contracts.
- Reusable frontend components.
- Automated tests.
- Documented integration interfaces.

### Portability
- Linux-first.
- Avoid Fedora-only assumptions in application code.
- Keep OS-specific functionality behind adapters.

## 7. MVP Scope

### Must Have
- Standalone application.
- Initial setup.
- Wazuh Manager connection.
- Wazuh Indexer connection.
- Connection tests.
- Alert retrieval.
- AI provider configuration.
- Scenario library.
- Safety controller.
- Controlled local simulation executor.
- Exercise lifecycle controls.
- Investigation workspace.
- Deterministic scoring.
- Reports.
- Exercise history.

### Should Have
- Real-time alert updates.
- Multiple AI providers.
- More built-in scenarios.
- Exportable reports.
- Improved scenario editor.

### Later
- Community scenario marketplace.
- Advanced multi-agent orchestration.
- Additional SIEM integrations.
- Team training.
- Instructor dashboards.
- Additional operating systems.

## 8. Acceptance Criteria

The MVP is acceptable when:

1. The application launches locally.
2. A user can configure an existing Wazuh deployment.
3. Manager and Indexer connections can be tested independently.
4. Actual Wazuh alerts can be retrieved and displayed.
5. A built-in scenario can be selected.
6. An exercise can be started and stopped.
7. Only registered, approved actions can execute.
8. Relevant alerts can be associated with an exercise.
9. The user can investigate and submit findings.
10. The system produces a deterministic evaluation report.
11. Local, Wazuh and synthetic telemetry are clearly distinguished.
12. Application shutdown safely cancels active simulation work.

## 9. Out of Scope

- Installing Wazuh.
- Managing Wazuh agents.
- Replacing a SIEM.
- Public internet attack simulations.
- Malware development or execution.
- Unrestricted penetration testing.
- Autonomous exploitation.
- Production incident response.
- Mandatory Docker or virtual machines.

## 10. Product Success Metrics

- Successful Wazuh connection rate.
- Successful exercise completion rate.
- Simulation execution reliability.
- Alert correlation accuracy.
- Evaluation consistency.
- Application crash rate.
- Time required to complete initial setup.
- User ability to complete investigation objectives.