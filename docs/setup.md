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

## Troubleshooting

**"address already in use"**: another program uses the port. Find it with `ss -ltnp | grep 8420`,
or start with `SOCSIM_PORT=8421 scripts/start.sh`.

**The browser shows a JSON "not found" error at `/`**: the frontend is not built. Run
`scripts/setup.sh`, then restart.

**"Can't locate revision" at startup**: the database was created by a newer version of the
application. Use that version, or point `SOCSIM_DATA_DIR` at a new directory.

**Status shows "Backend unreachable"**: check that `scripts/start.sh` is still running and read its
log output. The page reconnects by itself.

**"Invalid host header"**: open the application through `127.0.0.1` or `localhost`, not another name.
