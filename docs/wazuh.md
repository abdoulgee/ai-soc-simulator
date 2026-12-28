# Connecting Wazuh

Wazuh is optional. When you connect it, AI SOC Simulator reads alerts from a Wazuh installation that you set up and manage yourself. It never
installs, configures or changes Wazuh.

## Do I need the Wazuh server?

Only for exercises that use Wazuh. In that case the agent alone is not enough. The agent only collects logs. The server applies the rules and
creates the alerts, and the indexer only stores them. An agent and an indexer without a server
produce no alerts.

Without Wazuh you can use every scenario marked "Local telemetry" or "Synthetic telemetry". Only
"Suspicious SSH logins" and the SOC Dashboard still need Wazuh.

## Which version to install

**Install Wazuh 4.14 (4.14.12 at the time of writing). Do not install Wazuh 5.**

Wazuh 5.0, released in December 2026, stores its data in new indices with a different schema.
Support for it needs a separate adapter, and the application reports it as unsupported.

The Wazuh server needs, for up to 25 agents: 4 CPU cores, 8 GB of memory and 50 GB of disk space.

Its supported systems include Ubuntu 22.04 and 24.04, Red Hat Enterprise Linux 7 to 10 and Amazon
Linux 2023. **Fedora is not on the list for the server**, but Wazuh lists the agent package for
Fedora 22 and later. So the usual arrangement is:

- **Wazuh server:** a second computer, a cloud server or a virtual machine, with Ubuntu 24.04.
- **Your Fedora computer:** AI SOC Simulator and a Wazuh agent.

## Install the server

Follow the official [Wazuh 4.14 quickstart](https://documentation.wazuh.com/4.14/quickstart.html).
It installs all components on one server and prints the `admin` password at the end. Wazuh also
offers a ready-made [virtual machine](https://documentation.wazuh.com/4.14/deployment-options/virtual-machine/virtual-machine.html)
(a 5.6 GB download).

Then install the [Linux agent](https://documentation.wazuh.com/4.14/installation-guide/wazuh-agent/wazuh-agent-package-linux.html)
on the computer you want to monitor. The agent must not be newer than the server, so choose the same
4.14 version. Check in the Wazuh dashboard that the agent is active and alerts arrive.

## Create read-only users

Do not give the application an administrator account. The Manager and the Indexer have separate
users. Create both in the Wazuh dashboard:

| For | Where | Permissions |
| --- | --- | --- |
| Manager | Server management > Security > Users | Role `readonly` |
| Indexer | Indexer management > Security > Internal users, then Roles | A new role with cluster permission `cluster_composite_ops_ro`, index pattern `wazuh-alerts-*` and index permission `read`. Map the new user to it. |

## Reach the server

The all-in-one installation makes the Indexer listen only on the server itself (`127.0.0.1`).
Connecting to it from another computer fails with "connection refused". An SSH tunnel solves this
without exposing the Indexer to the network. Keep this running on your computer:

```bash
ssh -N -L 9200:127.0.0.1:9200 -L 55000:127.0.0.1:55000 user@wazuh-server
```

Then use host `127.0.0.1` for both connections, with ports 55000 and 9200.

## Copy the certificates

Wazuh generates its own certificates, which your computer does not trust. Copy these two files from
the server. Reading them requires `sudo` there; they are public certificates, not private keys.

| Connection | File on the Wazuh server |
| --- | --- |
| Manager | `/var/ossec/api/configuration/ssl/server.crt` |
| Indexer | `/etc/wazuh-indexer/certs/root-ca.pem` |

In **Integrations**, keep "Trust only a certificate I choose" and select the matching file. The
connection is then encrypted and works only with that certificate. The host name is not compared,
because Wazuh's Manager certificate is only valid for `localhost`.

The Manager certificate is valid for one year. When Wazuh renews it, copy it again.

## Check the connection

Choose **Save and check** for each connection. The Manager check logs in, reads the version and lists
one agent. The Indexer check runs an empty alert search. "Check passed" describes that moment; it is
not a live connection monitor.

| Message | What to do |
| --- | --- |
| Connection refused | Is the tunnel running? Is the port right? Is the Wazuh service running? |
| Did not respond in time | Usually a firewall or a wrong address. |
| Certificate is not trusted | Choose the certificate file for this connection, not the other one. |
| Rejected the username or password | Manager and Indexer users are separate. |
| Denied access | Check the role mapping. After many failed logins, the Manager blocks access for a few minutes. |
| No alert indices yet | Normal on a new server. Also appears with Wazuh 5. |

## Prepare this computer for exercises

Two scenarios act on this computer. With Wazuh telemetry, they need a Wazuh agent here that reports
to your server. The
application never changes your Wazuh settings, so these steps are yours.

- **Suspicious SSH logins:** the SSH server is running, and the agent reads its log.
- **Unexpected file changes:** the agent watches the training directory. Add this line inside the
  `<syscheck>` section of `/var/ossec/etc/ossec.conf`, with your own home directory, and restart the
  agent:

  ```xml
  <directories realtime="yes">/home/YOU/.local/share/ai-soc-simulator/training-files</directories>
  ```

  The directory exists after the application has started once. Wait for the agent's first scan before
  you start the exercise.

Then open Integrations and choose the agent of this computer under "This computer". An exercise only
starts while that agent is active.

"Unexpected file changes" needs none of this with local telemetry, which is its default. The other
scenarios use synthetic records.

## Passwords

Passwords are kept in your desktop keyring (GNOME Keyring or KWallet), never in the database. Without
a keyring they go to `secrets.json` in the data directory, which only your user account can read but
which is **not encrypted**. Set `SOCSIM_SECRET_STORE` to `keyring` or `file` to choose.

## Test against a real server

Ordinary tests use a fake Wazuh. These read-only tests use yours:

```bash
cd backend
export SOCSIM_LIVE_HOST=127.0.0.1
export SOCSIM_LIVE_MANAGER_USER=... SOCSIM_LIVE_MANAGER_PASSWORD=... SOCSIM_LIVE_MANAGER_CERT=server.crt
export SOCSIM_LIVE_INDEXER_USER=... SOCSIM_LIVE_INDEXER_PASSWORD=... SOCSIM_LIVE_INDEXER_CERT=root-ca.pem
.venv/bin/pytest -m live
```
