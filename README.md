# AI SOC Simulator

An open-source, local-first AI-powered Security Operations Center (SOC) training simulator.

## What It Is

AI SOC Simulator is a standalone desktop application that allows cybersecurity learners and SOC analysts to practise detecting, investigating, and responding to simulated cyber threats.

AI-powered attacker agents execute controlled security scenarios against an authorised local Linux environment. The application detects the activity itself (local telemetry), or it connects to an independently installed Wazuh deployment that collects endpoint telemetry and generates alerts. Wazuh is optional. The user investigates those alerts through the simulator's SOC dashboard.

After the exercise, the system compares the analyst's investigation with the scenario's predefined ground truth and generates an objective performance report.

## Core Concept

1. The user selects a security scenario.
2. The user chooses local telemetry, or connects an existing Wazuh installation.
3. AI agents plan and execute controlled attack simulations.
4. The application or Wazuh detects the activity and generates alerts.
5. The user investigates the alerts as a SOC analyst.
6. The simulator evaluates the investigation against the scenario's ground truth.
7. The user receives a score, feedback, and recommendations.

## Key Principles

- Standalone application.
- Local-first architecture.
- No Docker requirement.
- No mandatory virtual machines.
- No automatic Wazuh installation or management.
- Wazuh is optional. An existing installation is connected by the user.
- AI agents operate through restricted, predefined actions.
- No unrestricted AI terminal or shell access.
- Local, Wazuh and synthetic telemetry are clearly labelled and separated.
- Evaluation is based on actual scenario ground truth.
- Safe, authorised, and controlled simulations only.

## Technology Stack

### Backend
- Python
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- WebSockets
- Async task execution

### Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- A consistent component system
- Recharts for data visualisation

### Integrations
- Wazuh Manager API
- Wazuh Indexer API
- AI provider APIs through provider adapters

## Project Status

Version 0.1.0, an early release. All phases of `IMPLEMENTATION_ROADMAP.md` are built, but some parts have only been tested with stand-ins, as stated below.

- **Phase 1, foundation:** complete.
- **Phase 2, Wazuh integration:** implemented for Wazuh 4.x and tested against a simulated server. It has **not been verified against a real Wazuh installation yet**.
- **Phase 3, scenarios:** complete. Five built-in scenarios. In version 0.1.0, three of them work without Wazuh.
- **Phase 4, simulation engine:** implemented. Exercises can be started, paused and stopped. The actions were tested with a private SSH server and temporary folders, **not yet with a real Wazuh agent**.
- **Phase 5, alert correlation:** implemented and tested against a simulated server, **not yet with real alerts**.
- **Phase 6, investigations:** complete. Mark evidence, write notes, answer the questions and submit.
- **Phase 7, evaluation:** complete. A submitted investigation gets a score out of 100 by fixed rules, with correct and missed findings, an explanation and advice.
- **Phase 8, optional AI:** implemented for local models and for Claude. AI can vary an exercise within fixed rules and explain a result, but never run commands or change a score. Tested with a stand-in, **not yet with a real model**. See `docs/ai.md`.
- **Phase 9, reports and history:** complete. Every submitted investigation has a report that can be printed or downloaded as Markdown or JSON, and the performance view shows how your scores develop.
- **Phase 10, testing and hardening:** complete. Failures of the disk, the database and remote servers are tested, and so is the real application process. What still needs real systems is listed in `docs/release-checklist.md`.
- **Phase 11, packaging:** complete. An installable Linux release, tested on Fedora 43 and Ubuntu 24.04. Version 0.1.0 is the first release.
- **After 0.1.0, local telemetry:** in development. The application detects file changes and SSH login attempts itself, so all five scenarios work without Wazuh. The SOC Dashboard still needs it. The SSH part was tested with a private SSH server, **not yet with the real one of a computer**.

## Getting Started

### Install a release

Requirements: Linux and Python 3.12 or newer. Download the archive from the
[releases page](https://github.com/abdoulgee/ai-soc-simulator/releases), then:

```bash
tar -xzf ai-soc-simulator-*-linux.tar.gz
ai-soc-simulator-*-linux/install.sh
ai-soc-simulator --open
```

See `docs/install.md` for details, upgrading and uninstalling.

### Run from source

Requirements: Linux, Python 3.12 or newer, and Node.js 22 or newer.

```bash
git clone https://github.com/abdoulgee/ai-soc-simulator.git
cd ai-soc-simulator
scripts/setup.sh    # install dependencies and build the frontend
scripts/start.sh    # run the application
```

Then open http://127.0.0.1:8420. For development with live reload, run `scripts/dev.sh` and open http://127.0.0.1:5173.

See `docs/wazuh.md` for which Wazuh version to install and how to connect it, and `docs/setup.md` for configuration and troubleshooting.

## Documentation

- `PROJECT_OVERVIEW.md` — Product vision and project explanation.
- `PRD.md` — Product requirements and functional specifications.
- `TECHNICAL_ARCHITECTURE.md` — System architecture and implementation details.
- `DESIGN_SPECIFICATION.md` — UI/UX and visual design requirements.
- `IMPLEMENTATION_ROADMAP.md` — Development phases and milestones.
- `CLAUDE.md` — Instructions for Claude Code.
- `docs/install.md` — Installing, upgrading and removing a release.
- `docs/setup.md` — Running from source, configuration and troubleshooting.
- `docs/wazuh.md` — Installing and connecting Wazuh.
- `docs/ai.md` — The optional AI provider, and what it receives.
- `docs/scenarios.md` — Writing scenarios.
- `docs/architecture.md` — What is built so far, and the decisions behind it.
- `docs/api.md` — Implemented API endpoints.
- `docs/release-checklist.md` — What to verify before a release.
- `CONTRIBUTING.md` — Development workflow.
- `docs/releasing.md` — Building and publishing a release.
- `SECURITY.md` — Reporting vulnerabilities, and known limits.
- `CHANGELOG.md` — Release history.

## Development Philosophy

Build a working product incrementally. Prioritise reliable telemetry, controlled simulation execution, accurate alert correlation, and meaningful analyst evaluation before adding advanced AI capabilities.

Do not build a mock dashboard that only displays invented alerts. The application must distinguish real evidence, from Wazuh or detected locally, from synthetic training data.

## Licence

Apache License 2.0. See `LICENSE`.
