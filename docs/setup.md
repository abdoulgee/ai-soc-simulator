# Setup

This page is about running from source. To install a release, see `install.md`. The configuration below
applies to both.

## Requirements

- Linux. Developed and tested on Fedora 43.
- Python 3.12 or newer, with `venv`.
- Node.js 22 or newer, to build the frontend.

On Fedora: `sudo dnf install python3 nodejs`.

## Install and run

```bash
scripts/setup.sh
scripts/start.sh
```

Open http://127.0.0.1:8420. Press Ctrl+C to stop. To use a specific interpreter, run
`PYTHON=python3.13 scripts/setup.sh`.

Database migrations run automatically at startup.

## Configuration

Settings are environment variables.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SOCSIM_HOST` | `127.0.0.1` | Listen address. Only `127.0.0.1` and `localhost` are accepted. |
| `SOCSIM_PORT` | `8420` | Listen port, 1024 to 65535. |
| `SOCSIM_DATA_DIR` | `$XDG_DATA_HOME/ai-soc-simulator`, or `~/.local/share/ai-soc-simulator` | Database location. |
| `SOCSIM_SECRET_STORE` | `auto` | `keyring`, `file`, or `auto` to use the desktop keyring when there is one. See `wazuh.md`. |
| `SOCSIM_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR`. |
| `SOCSIM_FRONTEND_DIST` | `frontend/dist` | Location of the built frontend. |
| `SOCSIM_ALLOWED_ORIGINS` | `[]` | JSON list of extra local browser origins. `scripts/dev.sh` sets this for Vite. |

Logs are JSON lines on standard error.

An AI provider is optional. See `ai.md`.

## Backup

Stop the application, then copy the whole data directory. It contains the database, and
`secrets.json` if there is no desktop keyring, so keep the copy private.

## Troubleshooting

**"address already in use"**: another program uses the port. Find it with `ss -ltnp | grep 8420`,
or start with `SOCSIM_PORT=8421 scripts/start.sh`.

**The browser shows a JSON "not found" error at `/`**: the frontend is not built. Run
`scripts/setup.sh`, then restart.

**"Can't locate revision" at startup**: the database was created by a newer version of the
application. Use that version, or point `SOCSIM_DATA_DIR` at a new directory.

**Status shows "Backend unreachable"**: check that `scripts/start.sh` is still running and read its
log output. The page reconnects by itself.

**An error shows a request ID**: search for that ID in the log output to find the cause.

**"The application is already running with the data directory …"**: another copy uses the same data.
Open that one in the browser, or stop it first. Only one copy may use a data directory, because a
second one would close the exercise that is running in the first. To run two copies, give one its
own `SOCSIM_DATA_DIR` and `SOCSIM_PORT`.

**`npm ci` reports "package.json and package-lock.json are not in sync"**: update to the current
version of the repository and run `scripts/setup.sh` again. Older copies had an incomplete lock file.

**"The database could not be read or changed"**: usually a full disk. Check it with
`df -h ~/.local/share`, free some space and retry. If the end of an exercise could not be saved, it
stays "Running" although nothing runs any more. Choose **Stop** to close it, or restart.

**"database disk image is malformed" in the log**: the database file is damaged. Stop the
application and move `socsim.db`, `socsim.db-wal` and `socsim.db-shm` out of the data directory
together. The next start creates an empty database. Without a backup, the history is lost.

**"The credential store could not be used"**: the desktop keyring is locked. Unlock it, for example
with the Passwords and Keys application, and retry. With `SOCSIM_SECRET_STORE=file` this message
means that `secrets.json` is damaged or not readable; delete it and enter the passwords again.

**An exercise ended with "Cleanup was not complete"**: the message names the files that are left in
`training-files` inside the data directory. They are harmless text files. Delete them yourself.

**"Your account cannot read the system journal"**: the SSH exercise needs the log entries of the SSH
server. Administrators can read them. Other accounts can after `sudo usermod -aG systemd-journal $USER`
and a new login. That group can read all system logs, so decide whether you want this.

**The SSH exercise finished, but there are no alerts**: the server must write to the journal of
systemd at the usual log level. Compare with `journalctl _SYSTEMD_UNIT=sshd.service` (`ssh.service`
on Debian and Ubuntu).

**Problems with Wazuh or an AI provider**: see `wazuh.md` and `ai.md`.

**"Invalid host header"**: open the application through `127.0.0.1` or `localhost`, not another name.
