# CLAUDE.md
# AI SOC Simulator — Development Instructions

You are the lead software architect and senior full-stack engineer responsible for building AI SOC Simulator.

Your responsibility is to build a functional, secure, maintainable, open-source SOC training application according to the documentation in this repository.

Do not treat this as a simple dashboard project. It is a security simulation and investigation platform with real Wazuh integration.

## 1. Read the Documentation First

Before writing code, read:

1. README.md
2. PROJECT_OVERVIEW.md
3. PRD.md
4. TECHNICAL_ARCHITECTURE.md
5. DESIGN_SPECIFICATION.md
6. IMPLEMENTATION_ROADMAP.md

Understand the architecture and product requirements before making implementation decisions.

## 2. Product Vision

Build a standalone AI-powered SOC Simulator.

The application connects to an existing Wazuh installation and provides controlled security exercises.

AI agents act as restricted simulated adversaries.

The user acts as the SOC analyst.

Wazuh collects telemetry and generates alerts.

The user investigates those alerts and submits findings.

The application evaluates the investigation against predefined scenario ground truth.

## 3. Non-Negotiable Requirements

### Standalone Application

- No Docker requirement.
- No mandatory virtual machines.
- No mandatory Kali Linux.
- No mandatory Windows VM.
- Local-first architecture.
- Linux-first development.
- Fedora must be supported as an initial development environment.

### Wazuh

Wazuh must be independently installed and configured by the user.

The application must only connect to it.

Do not build:
- Wazuh installation functionality.
- Wazuh management functionality.
- Wazuh agent deployment functionality.
- Automatic Wazuh configuration changes.

The first integration must support Wazuh Manager API and Wazuh Indexer API.

Keep both clients independent.

The initial integration must be read-only.

### AI Execution Restrictions

AI agents must never receive unrestricted terminal, shell, or operating system access.

Do not execute AI-generated shell commands.

Do not use eval(), exec(), or arbitrary generated scripts.

AI agents can only propose registered, typed actions.

Every action must pass through the safety controller.

### Telemetry Integrity

Never fabricate real Wazuh alerts.

Never present synthetic events as actual endpoint telemetry.

Always preserve the origin of evidence.

Use clear labels:
- Wazuh telemetry.
- Synthetic telemetry.
- Application-generated metadata.

### Local Security

- Bind to localhost by default.
- Keep credentials out of frontend code.
- Do not expose secrets in logs.
- Enable TLS verification by default.
- Validate all inputs.
- Audit simulation actions.
- Support reliable cancellation.
- Never automatically resume an exercise after restart.

## 4. Development Workflow

Do not attempt to build the entire product in one massive implementation.

Follow IMPLEMENTATION_ROADMAP.md.

At the beginning of development:

1. Inspect the repository.
2. Check available tools and installed dependencies.
3. Identify the current implementation state.
4. Create a practical task breakdown.
5. Identify architectural risks.
6. Begin Phase 1.

Complete each phase before moving to the next.

At the end of each phase:
- Run relevant tests.
- Fix errors.
- Verify functionality.
- Update documentation.
- Summarise completed work.
- Identify remaining tasks.

Do not claim functionality works unless it has been tested.

## 5. Engineering Standards

### Backend

Use:
- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy.
- SQLite.
- Alembic.
- httpx.
- pytest.

Requirements:
- Modular architecture.
- Type hints.
- Clear service boundaries.
- Dependency injection where appropriate.
- Consistent error handling.
- Database migrations.
- Structured logging.
- Input validation.

Do not place the entire backend in one file.

### Frontend

Use:
- React.
- TypeScript.
- Vite.
- Tailwind CSS.

Requirements:
- Reusable components.
- Feature-based structure.
- Typed API responses.
- Centralised API client.
- Consistent loading states.
- Consistent error handling.
- Responsive layouts.
- Accessible interactions.

Do not build a generic admin dashboard and simply rename it.

Follow DESIGN_SPECIFICATION.md.

### Database

Use SQLite.

Create proper database models and migrations.

Do not store API keys or passwords in ordinary plaintext application settings.

Use an appropriate local secret-storage mechanism where available. If secure storage is unavailable, explain the limitation and use a protected alternative.

## 6. Wazuh Integration Instructions

Implement Manager and Indexer clients independently.

Do not assume they share:
- URLs.
- Ports.
- Credentials.
- Authentication methods.
- API behaviour.

Use official Wazuh API documentation and verify supported endpoints against the installed Wazuh version.

Do not invent endpoints.

Implement:
- Connection testing.
- Authentication handling.
- Version detection where available.
- Alert retrieval.
- Pagination.
- Time filters.
- Query limits.
- Alert normalisation.

Preserve original Wazuh event data.

Provide useful errors for:
- Connection refused.
- Authentication failure.
- Permission denied.
- TLS errors.
- Unsupported API versions.
- Query errors.
- Timeouts.

## 7. Simulation Engine Instructions

Create a registered action catalogue.

Each action must define:
- Unique action ID.
- Description.
- Input schema.
- Risk level.
- Target requirements.
- Execution timeout.
- Cancellation behaviour.
- Cleanup behaviour.

The safety controller must validate every action before execution.

Never allow AI output to directly determine an executable command.

Use dedicated, reviewed handlers for permitted local operations.

Support:
- Action approval.
- Action rejection.
- Action execution.
- Execution logs.
- Timeouts.
- Cancellation.
- Cleanup.

The Stop operation must prevent additional actions from being executed.

## 8. AI Architecture

Use a provider-independent architecture.

Do not tightly couple the application to one AI company.

Create:
- Provider interface.
- Provider registry.
- Provider adapters.
- Agent orchestration.
- Structured output validation.

AI agents may propose actions, but the application decides whether those actions are allowed.

AI-generated explanations must never modify deterministic evaluation scores.

The application must remain usable without an AI provider for basic Wazuh alert viewing and deterministic training workflows.

## 9. Scenario Development

Scenarios must be defined independently of the main application logic.

Use validated JSON or YAML scenario files.

Each scenario must include:
- Metadata.
- Learning objectives.
- Difficulty.
- Telemetry mode.
- Target requirements.
- Allowed actions.
- Expected evidence.
- Analyst tasks.
- Evaluation rubric.
- Cleanup policy.
- Execution limits.

Start with a small number of reliable scenarios rather than many incomplete scenarios.

## 10. Evaluation Rules

The scoring engine must be deterministic.

Create explicit scoring rules.

A scenario must define its ground truth before an exercise starts.

Evaluate the analyst's submitted findings against that ground truth.

Do not let an LLM independently decide the final score.

AI can explain:
- Why an answer was correct.
- What evidence was missed.
- How the investigation could improve.
- Which concepts the analyst should study.

## 11. UI/UX Instructions

Follow DESIGN_SPECIFICATION.md.

The interface should look like a professional SOC platform.

Use:
- Dark-first theme.
- Clear navigation.
- Professional typography.
- Technical data tables.
- Severity indicators.
- Investigation panels.
- Real-time status updates.
- Consistent reusable components.

Avoid:
- Generic AI chatbot appearance.
- Excessive gradients.
- Unnecessary animations.
- Emoji-based navigation icons.
- Fake activity indicators.
- Invented dashboard metrics.

The SOC investigation workspace is the most important interface. Give it special attention.

## 12. Testing Requirements

Write tests alongside implementation.

At minimum, test:

- Wazuh connection handling.
- Wazuh alert normalisation.
- Scenario validation.
- Safety controller.
- Action permission checks.
- Target validation.
- Execution timeouts.
- Exercise lifecycle.
- Cancellation.
- Cleanup.
- Alert correlation.
- Investigation persistence.
- Deterministic scoring.
- Synthetic telemetry labelling.

Mock external services in automated tests.

Do not require a live Wazuh server for ordinary unit tests.

Create separate integration tests that can be run against a real Wazuh installation.

## 13. Git and Documentation

Keep the project organised.

Use meaningful commit messages.

Maintain:
- README.md
- CHANGELOG.md
- CONTRIBUTING.md
- LICENSE
- docs/

Document:
- Setup.
- Configuration.
- Architecture.
- API endpoints.
- Scenario creation.
- Wazuh integration.
- Troubleshooting.
- Security limitations.

## 14. Important Implementation Behaviour

When a requirement is unclear:

1. Inspect the existing architecture.
2. Check the relevant documentation.
3. Choose the safest maintainable implementation.
4. Document important assumptions.

Do not silently remove requirements.

Do not replace real functionality with hardcoded demo data.

If a feature cannot be implemented safely, explain why and propose a safe alternative.

Do not add unnecessary dependencies.

Do not over-engineer the MVP.

## 15. First Task

Start with Phase 1 of IMPLEMENTATION_ROADMAP.md.

Inspect the development environment and repository.

Create the initial backend and frontend structure.

Set up:
- FastAPI.
- React and TypeScript.
- SQLite.
- Database migrations.
- Health endpoints.
- API communication.
- Main application layout.
- Sidebar navigation.
- Basic application status display.

Run the application and verify that the frontend communicates successfully with the backend.

Do not start building advanced AI agents or simulation execution before the foundation is working.

After completing Phase 1, provide a concise report containing:

1. What was implemented.
2. Project structure.
3. Commands to run the application.
4. Tests performed.
5. Any remaining issues.
6. The next recommended development phase.

Your priority is to build a real, reliable, secure product—not merely produce code that looks complete.