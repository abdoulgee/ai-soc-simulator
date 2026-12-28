# Making a release

A release is one archive with the application as a Python package, pinned dependencies and the install
scripts. It is built from the last commit, never from uncommitted files.

## Before the release

1. Choose the version and set it in `backend/pyproject.toml`, `backend/app/__init__.py` and
   `frontend/package.json`. Run `npm install --package-lock-only` in `frontend`. A test fails if the
   versions differ.
2. In `CHANGELOG.md`, replace "unreleased" with the date. This section becomes the release notes.
   State honestly what has not been tested, for example against a real Wazuh server.
3. If Python dependencies changed, run `scripts/lock-dependencies.sh`. Add `--upgrade` to renew all
   pins, for example after a security advisory.
4. Work through `release-checklist.md`, then commit and merge to `main`.

## Build and test

```bash
scripts/build-release.sh
scripts/test-release.sh dist/ai-soc-simulator-<version>-linux.tar.gz
```

The test installs the archive into a temporary home directory, starts it on port 18420, checks the
API and the frontend, upgrades it, and uninstalls it. Run it with every supported Python version, for
example `PYTHON=python3.12 scripts/test-release.sh ...`.

## Publish

1. Tag the commit you built from and push the tag:

   ```bash
   git tag -a v<version> -m "Version <version>"
   git push origin v<version>
   ```

2. On GitHub, open Releases > Draft a new release and select the tag.
3. Paste the section from `CHANGELOG.md`, and link to `docs/install.md`.
4. Attach the `.tar.gz` and the `.sha256` file from `dist/`, then publish.
5. Download the published archive and follow `docs/install.md` once as a new user would.

Never replace the files of a published release. Publish a new version instead.
