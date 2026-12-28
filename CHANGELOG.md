# Changelog

## Unreleased

### Added

- **Local telemetry.** The application can detect the activity of an exercise itself, without Wazuh.
  While the exercise runs, it watches its own training directory, or reads new log entries of the SSH
  server. It only reads. Its alerts are "Local telemetry" everywhere and are never presented as Wazuh alerts.
- "Unexpected file changes" and "Suspicious SSH logins" use local telemetry by default. Wazuh remains
  a choice at the start.

### Changed

- All five scenarios now work without Wazuh. Only the SOC Dashboard still needs it.
- API: scenarios list their possible `telemetry_sources`, exercises and reports name their
  `telemetry_source`, and each item in `expected_evidence` has `sources` instead of `source`.
- Database revision 0008. Earlier exercises keep their results.

## 0.1.0 (2026-12-28)

First release. Three of the five scenarios work without Wazuh, with clearly labelled synthetic records.

### Not tested with real systems yet

Automatic tests use stand-ins for these. Please report what you find.

- A real Wazuh server. The connection, the alerts and their relation to an exercise were only tested
  against a simulated Wazuh 4.x server.
- The scenarios "Suspicious SSH logins" and "Unexpected file changes" with a real Wazuh agent.
- A real AI model, local or Claude.
- ARM computers, and starting from the menu of a real desktop.

### Added

- FastAPI backend with health, system information and setup status endpoints.
- SQLite database with automatic migrations, and an audit log of application starts and stops.
- React application with sidebar navigation, a system status overview, and a settings page.
- Loopback-only listening, host and origin checks, and redaction of secrets in logs.
- Setup, start, development and check scripts.
- Independent, read-only connections to the Wazuh 4.x Manager and Indexer, with checks, certificate
  pinning and passwords in the desktop keyring.
- SOC dashboard with alert search, severity counts, paging and a detail panel with the raw event.
- Request size limit.
- Scenario file format with strict validation, three built-in scenarios, and a scenario library with
  filters and detail pages.
- Simulation engine: a catalogue of four registered actions, a safety controller, supervised
  execution with timeouts, and exercises with start, pause, resume, stop, cleanup and audit records.
- Exercise pages with optional approval of every action, and separately labelled synthetic records.
- Alert correlation: choose the Wazuh agent of this computer, and see the alerts related to an
  exercise with a confidence level, the reasons, and an unchanged copy of each alert.
- Investigation workspace: evidence with comments, notes, answers, automatic saving and a final
  submission.
- Two more scenarios that work without Wazuh: files changed on a web server, and unusual network
  connections.
- Deterministic scoring of submitted investigations: score, level, points by category, findings,
  penalties, evidence coverage, what really happened, and advice.
- Optional AI provider: local models and other servers with the Chat Completions API, or Claude. It can
  vary an exercise within the rules of a scenario and explain a submitted investigation. It cannot run
  commands, add actions or change a score.
- Reports of submitted investigations, with search, printing, and downloads as Markdown or JSON.
- Performance view with the score history, points by category and scores by scenario.
- The exercise history has no limit any more, can be filtered, and appears on each scenario's page.
- Installable Linux release for a single user, with a menu entry, an upgrade path and an uninstaller.
  It needs Python but not Node.js. Dependencies are pinned and verified by hash.
- Command-line options `--open` and `--version`.

### Fixed

- `scripts/setup.sh` failed on a new copy of the repository, because the npm lock file was incomplete.
- Starting the application twice cancelled the running exercise of the first copy and removed its
  files. A second copy with the same data directory is now refused.
- A full disk or a database error while stopping could leave an exercise "Running" with no way to close
  it, and closing the application at that moment could skip the cleanup.
- One file that could not be removed prevented the cleanup of the others.
- A Wazuh server that answered very slowly could keep a request open without limit.
- Two passwords saved at the same moment could overwrite each other when no desktop keyring was used.
- The database was readable for other users when the data directory already existed with open
  permissions.
- Database errors are explained instead of reported as unexpected errors.
- Closing the terminal window now stops the application properly, including the cleanup of a running
  exercise.
