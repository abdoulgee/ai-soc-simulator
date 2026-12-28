# Security policy

## Reporting a vulnerability

Please do not open a public issue. On GitHub, open the **Security** tab of this repository and choose
**Report a vulnerability**. Include the version, the steps to reproduce, and the possible impact.
Leave out real passwords, tokens and Wazuh data.

Fixes are made for the latest release only.

## What to report

Especially important are ways to:

- make the application run a command or action that is not in the action catalogue, including through
  the output of an AI provider;
- act on a target or file that the scenario does not permit, or keep acting after Stop;
- reach the application from another computer or from a website;
- read stored passwords or keys, or find them in logs or reports;
- change anything in Wazuh, or show synthetic data as Wazuh telemetry.

## Known limits

- The application has no login. Every program and user on the same computer can reach it while it
  runs, so do not use it on a shared computer.
- Without a desktop keyring, passwords are stored in a file that only your user can read. The file is
  not encrypted.
