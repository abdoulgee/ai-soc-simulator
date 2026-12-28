# Release checklist

What must be verified before a release. How to build and publish one is a separate topic.

## 1. Automatic checks

- [ ] `scripts/check.sh` passes on a new clone, after `scripts/setup.sh`.
- [ ] `npm audit` in `frontend` reports nothing that affects users.
- [ ] `pip-audit` reports nothing for the installed Python packages. Install it outside the project.

## 2. By hand, without Wazuh

Use a separate `SOCSIM_DATA_DIR`.

- [ ] A synthetic exercise works from the start to the results.
- [ ] The report opens, prints and downloads.
- [ ] Manual approval, pause, resume and stop work.
- [ ] After Ctrl+C and a new start, the history and the results are still there.
- [ ] A data directory from the previous release opens, and its results are unchanged.
- [ ] All pages work with the keyboard and in a narrow window.

## 3. With real systems

The automatic tests use stand-ins for all of these. A release may go ahead with open items, but its
notes and the README must then say so.

| Item | Last verified |
| --- | --- |
| `pytest -m live` against Wazuh 4.14 (see `wazuh.md`) | never |
| "Suspicious SSH logins" with the real SSH server and local telemetry | 2026-12-28, Fedora 43, OpenSSH 10.0 |
| "Suspicious SSH logins" with the real SSH server and a Wazuh agent | never |
| "Unexpected file changes" with a real Wazuh agent | never |
| Related alerts have the right confidence with real alerts | never |
| AI plan and explanation with a local model | never |
| AI plan and explanation with Claude | never |
| Passwords in a real desktop keyring, GNOME or KDE | not recorded |

## 4. Security review

Repeat this for every change to the named parts.

- [ ] New actions have a strict parameter schema, a timeout, a cleanup and tests for refused input.
- [ ] `ssh_login.py` and `ssh_monitor.py` are still the only places that start a program.
- [ ] The Wazuh clients still send only read requests.
- [ ] No response before the submission reveals the ground truth.
- [ ] Synthetic records are labelled everywhere, including in reports.
- [ ] No credential appears in the database, the log or a response.
- [ ] The application still refuses every listen address except this computer.

### Known limits

- There is no login. Every program that runs under any account on this computer can reach the
  application while it runs. Do not use it on a computer you share with people you do not trust.
- Without a desktop keyring, passwords are stored in a private file that is not encrypted.
- With the "insecure" TLS mode, which the user must select, a Wazuh server is not authenticated.
- With a remote AI provider, the texts listed in `ai.md` leave this computer.

## 5. Documentation

- [ ] The version is the same in `backend/app/__init__.py`, `backend/pyproject.toml`,
      `frontend/package.json` and `CHANGELOG.md`.
- [ ] `README.md` states what has and has not been verified.
