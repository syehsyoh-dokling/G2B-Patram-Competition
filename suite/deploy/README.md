# G2B on a server

G2B needs nothing from another project: its program, its data and its keys are in one folder. It talks only to the services you connect: Patram 1.5 (needed, except in the demo), and if you want them a mailbox, Google Drive and the Airwallex sandbox.

What you need: a Linux server with 2 GB of memory or more, Python 3.13, a domain that points to it, and [Caddy](https://caddyserver.com), which gets the https certificate by itself.

```bash
sudo useradd --system --create-home --home-dir /opt/g2b g2b
sudo tar -xzf g2b_server.tar.gz -C /opt/g2b --strip-components=1        # or: git clone this repository into /opt/g2b
sudo python3.13 -m venv /opt/g2b/.venv
sudo /opt/g2b/.venv/bin/pip install -r /opt/g2b/suite/requirements.txt -r /opt/g2b/track4/requirements.txt -r /opt/g2b/track2/requirements.txt
sudo chown -R g2b:g2b /opt/g2b && sudo chmod -R go-rwx /opt/g2b/suite/data
```

1. Write your domain into `g2b.service` and `Caddyfile` (both say `g2b.example.org`).
2. `sudo cp /opt/g2b/suite/deploy/g2b.service /etc/systemd/system/ && sudo systemctl enable --now g2b`
3. `sudo cp /opt/g2b/suite/deploy/Caddyfile /etc/caddy/ && sudo systemctl reload caddy`
4. Without data of your own: `sudo journalctl -u g2b | grep "start code"`, open the page and make the first account with that code.

Keys: `suite/data/keys/`, one file for each, or environment variables of the same name ([list](../../patram_orch/keys.py)). Root can also write them on the pages **AI Model**, **Connections & Keys** and **Email Integration**.

What `--public` does: only your domain is answered, the login cookie travels over https only, and nobody can make the first account or enter the demo without the start code. The sixteen parts listen on this computer only; Caddy is the one door.

## Addresses

| Address | What answers | |
|---|---|---|
| `g2b.example.org` | the application | needed |
| `api-g2b.example.org` | only `/api/purchase-orders` and `/api/documents`, each with a program key | optional: add `--api https://api-g2b.example.org` to the command in `g2b.service` |
| `external-g2b.example.org` | [`suite/external_app.py`](../external_app.py), a small program of somebody else, to test a key: it hands over a purchase order and asks what became of it | optional |

With Cloudflare Tunnel the server needs no open port and no Caddy: [`cloudflared.yml`](cloudflared.yml).

With Docker instead: `SUITE_TOKEN=... G2B_DOMAIN=g2b.example.org SUITE_MODE=hosted SUITE_TODAY= SUITE_START_CODE=... PATRAM_API_KEY=... docker compose -f suite/compose.yml --profile online up -d`. We checked this file with `docker compose config` only and have not built the image.

Moving the data: copy the folder. G2B sees at its start that it stands in another place and changes its own paths.
