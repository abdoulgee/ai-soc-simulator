# Changelog

## 0.1.0 (unreleased)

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
- Installable Linux release for a single user, with a menu entry, an upgrade path and an uninstaller.
  It needs Python but not Node.js. Dependencies are pinned and verified by hash.
- Command-line options `--open` and `--version`.

### Fixed

- Closing the terminal window now stops the application properly, including the cleanup of a running
  exercise.
