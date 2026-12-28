# Installing AI SOC Simulator

These steps install a release for your own user account. To work on the code, see `setup.md` in the
source repository instead.

## Requirements

- Linux on a 64-bit Intel, AMD or ARM processor.
- Python 3.12 or newer. Check with `python3 --version`.
- An internet connection during installation, to download the Python dependencies.
- About 250 MB of disk space.

| System | Command |
| --- | --- |
| Fedora | `sudo dnf install python3` |
| Ubuntu 24.04 or newer, Debian 13 or newer | `sudo apt install python3 python3-venv` |

Root access, Node.js, Docker and virtual machines are not needed. Wazuh is optional: scenarios marked
"Synthetic telemetry" work without it.

## Install

Download `ai-soc-simulator-<version>-linux.tar.gz` and its `.sha256` file from the
[releases page](https://github.com/abdoulgee/ai-soc-simulator/releases). Then, in the download folder:

```bash
sha256sum --check ai-soc-simulator-*-linux.tar.gz.sha256
tar -xzf ai-soc-simulator-*-linux.tar.gz
ai-soc-simulator-*-linux/install.sh
```

You can delete the extracted folder afterwards, but keep `uninstall.sh` if you want to remove the
application later.

## Start and stop

Choose **AI SOC Simulator** in your application menu, or run:

```bash
ai-soc-simulator --open
```

This opens http://127.0.0.1:8420 in your browser. Without `--open`, open the address yourself. Press
Ctrl+C or close the terminal window to stop. A running exercise is stopped and cleaned up.

The application accepts connections from your own computer only.

## Upgrade

Stop the application, then install the new release in the same way. Your exercises and settings are
kept. The database is updated at the next start and then no longer works with older versions, so make
a copy first if you may want to go back:

```bash
cp -a ~/.local/share/ai-soc-simulator ~/ai-soc-simulator-backup
```

## Uninstall

Run `uninstall.sh` from the extracted release. It keeps your exercises and settings in
`~/.local/share/ai-soc-simulator`. Delete that folder yourself to remove them too. Passwords saved in
your desktop keyring are also kept. To remove them, delete the connections in the application before
you uninstall.

## What is installed where

| Location | Content |
| --- | --- |
| `~/.local/lib/ai-soc-simulator` | The application and its Python dependencies |
| `~/.local/bin/ai-soc-simulator` | The command |
| `~/.local/share/applications/ai-soc-simulator.desktop` | The menu entry |
| `~/.local/share/icons/hicolor/scalable/apps/ai-soc-simulator.svg` | The icon |
| `~/.local/share/ai-soc-simulator` | Your data |

If `XDG_DATA_HOME` is set, it replaces `~/.local/share`.

## Problems

**"ai-soc-simulator: command not found"**: `~/.local/bin` is not on your `PATH`. Run
`~/.local/bin/ai-soc-simulator`, or log out and in again, because some systems add the folder at login.

**"Python 3.12 or newer is required"**: install a newer Python, then run
`PYTHON=python3.13 ./install.sh` with its name.

**"No matching distribution found"**: a dependency has no ready-made package for your processor or
Python version. Try Python 3.13 or 3.14.

**The terminal window closes at once when started from the menu**: run `ai-soc-simulator --open` in a
terminal to see the error. The usual cause is another program on port 8420. Choose another port with
`SOCSIM_PORT=8421 ai-soc-simulator --open`.

Settings and more troubleshooting: `docs/setup.md` in the
[source repository](https://github.com/abdoulgee/ai-soc-simulator).
