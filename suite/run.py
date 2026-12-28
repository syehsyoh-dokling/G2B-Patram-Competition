"""Start the whole application: every module in its own process. Stop with Ctrl+C.

  python suite/run.py                                         demo: saved answers, no key, no GPU, no network
  python suite/run.py --mode hosted                           hosted Patram; pictures leave this computer
  python suite/run.py --mode hosted --phone                   the same, and phones in the same network may send pictures
  python suite/run.py --mode hosted --public https://g2b.example.org       on a server, behind a web server with https (suite/deploy/)
  python suite/run.py --mode own --server http://localhost:8000/v1     Patram on your own GPU (vLLM)

One module alone, for example the invoice check on http://127.0.0.1:8102:
  python suite/run.py --only patram invoices
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import placement  # noqa: E402

MODULES = {"ui": 8100, "trucks": 8101, "invoices": 8102, "library": 8103, "books": 8104, "transactions": 8105, "patram": 8106, "payments": 8107, "bank": 8108, "inbox": 8109, "camera": 8110, "passes": 8111, "ledger": 8112, "freight": 8113, "billing": 8114, "orders": 8115}
FILE = {"patram": "patram_gate"}


def up(port: int) -> bool:
    try:
        return urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1).status == 200
    except OSError:
        return False


def own_addresses() -> list[str]:
    """Addresses of this computer in its own network, the one that leads outside first."""
    first = ""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # nothing is sent: this only asks which way a packet would go
            first = s.getsockname()[0]
        except OSError:
            pass
    found = [first, *socket.gethostbyname_ex(socket.gethostname())[2]]
    return [x for x in dict.fromkeys(found) if x and ipaddress.ip_address(x).is_private and not x.startswith(("127.", "169.254."))]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["demo", "hosted", "own"], help="where Patram runs; without it, what was chosen under Settings, else demo")
    ap.add_argument("--server", help="address of your own Patram server (--mode own)")
    ap.add_argument("--data", help="folder for all data (default: suite/data/<mode>)")
    ap.add_argument("--only", nargs="+", choices=list(MODULES), help="start only these modules")
    ap.add_argument("--day", help="pretend it is this day, e.g. 2026-12-18 (default: demo 2026-12-18, else today)")
    ap.add_argument("--per-minute", type=int, help="calls to the hosted API per minute, all modules together")
    ap.add_argument("--bank", choices=["local", "airwallex"], default="local", help="the usual way of a payment: the sandbox bank of this application, or the sandbox of Airwallex. Never real money.")
    ap.add_argument("--no-login", action="store_true", help="open without an account, for scripts such as flow_test.py")
    ap.add_argument("--samples", action="store_true", help="add the sample mailbox and the sample supplier in every mode")
    ap.add_argument("--scenarios", action="store_true", help="the papers of suite/scenarios as samples: 61 papers, 11 emails; the day is 2026-12-18")
    ap.add_argument("--port", type=int, default=8100, help="the first of sixteen ports, e.g. 8200 if another program uses 8100 to 8115")
    ap.add_argument("--public", metavar="ADDRESS", help="for a server: the https address that people open, such as https://g2b.example.org. A web server in front of G2B, on the same computer, "
                    "passes that address on to this port. Other addresses are refused; the first account and the demo need the start code that is printed here")
    ap.add_argument("--api", metavar="ADDRESS", help="with --public: a second https address, such as https://api-g2b.example.org, that answers other programs with a key and nothing else")
    ap.add_argument("--demo-at", metavar="ADDRESS", help="with --public: the address of a second G2B in demo mode on this computer, such as http://127.0.0.1:8400 (python suite/record_scenes.py --visitors). The button \"Demo only\" opens it")
    ap.add_argument("--phone", action="store_true", help="also answer phones with the G2B app in the same network. The page then asks everybody for the login; the other modules stay closed to the network")
    ap.add_argument("--phone-open", action="store_true", help="only for a test at home, together with --phone: a phone in the same network joins without a code. Anybody in that network can then send pictures and see the newest trucks")
    a = ap.parse_args()
    if a.scenarios:
        a.samples, a.day = True, a.day or "2026-12-18"
    if a.phone_open and not a.phone:
        sys.exit("--phone-open belongs to --phone")
    MODULES.update({n: p - 8100 + a.port for n, p in MODULES.items()})
    phone = [f"http://{ip}:{MODULES['ui']}" for ip in own_addresses()] if a.phone else []
    if a.phone and a.no_login:
        sys.exit("--phone and --no-login together would open everything to the network")
    if a.public:
        at = urlparse(a.public.rstrip("/"))
        if at.scheme != "https" or not at.hostname or at.path or at.query or at.username:
            sys.exit("--public needs the address that people open, such as https://g2b.example.org")
        if a.no_login or a.phone_open or a.phone:
            sys.exit("--public does not go together with --no-login, --phone or --phone-open")
        phone = [f"https://{at.netloc}"]
    api = urlparse((a.api or "").rstrip("/"))
    if a.api and (not a.public or api.scheme != "https" or not api.hostname or api.path or api.hostname == at.hostname):
        sys.exit("--api needs --public, and an https address of its own")
    if a.demo_at and (not a.public or urlparse(a.demo_at).hostname not in ("127.0.0.1", "localhost")):
        sys.exit("--demo-at needs --public, and an address on this computer")
    names = a.only or list(MODULES)
    data = Path(a.data).resolve() if a.data else ROOT / "suite" / "data" / (a.mode or "demo")
    placement.moved(data)
    code = (os.environ.get("SUITE_START_CODE") or secrets.token_urlsafe(16)) if a.public else ""
    chosen, kept = placement.load(data), data / "placement.json"
    given = {k: v for k, v in (("mode", a.mode), ("server", a.server), ("per_minute", a.per_minute)) if v is not None}  # the command counts more than an older choice
    now = placement.Placement(**{**(chosen.model_dump() if chosen else {}), **given})
    if given and not a.only:
        placement.save(data, now)
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1", "SUITE_DATA": str(data), **placement.environment(now, a.day), "SUITE_DAY": a.day or "", "SUITE_GATE_FOLDER": str(Path(data) / "gate_camera"),
           "SUITE_LOGIN": "off" if a.no_login else os.environ.get("SUITE_LOGIN", "on"), **({"SUITE_SAMPLES": "1"} if a.samples else {}), "SUITE_SCENARIOS": "1" if a.scenarios else "", "SUITE_CAN_CHANGE": "" if a.only else "1", "SUITE_TOKEN": "" if a.only else secrets.token_hex(24),
           "SUITE_PHONE": ",".join(phone), "SUITE_PHONE_OPEN": "1" if a.phone_open else "", "SUITE_PUBLIC": phone[0] if a.public else "", "SUITE_START_CODE": code, "SUITE_API_HOST": api.hostname or "", "SUITE_HOSTS": ",".join(x for x in (at.hostname, api.hostname) if x) if a.public else ",".join([os.environ.get("SUITE_HOSTS") or "127.0.0.1,localhost", *(x.split("//")[1].split(":")[0] for x in phone)]),
           "SUITE_DEMO_AT": a.demo_at or "", "SUITE_BANK": a.bank, "BANK_URL": f"http://127.0.0.1:{MODULES['bank']}", "PATRAM_BASE_URL": f"http://127.0.0.1:{MODULES['patram']}/v1",
           "SUITE_MODULES": json.dumps({n: f"http://127.0.0.1:{p}" for n, p in MODULES.items() if n != "ui"})}
    busy = [n for n in names if n != "ui" and up(MODULES[n])]
    if busy:
        sys.exit(f"Already running: {', '.join(busy)}. Stop the other window first.")

    def start(n: str) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-m", "uvicorn", f"suite.modules.{FILE.get(n, n)}:app", "--host", "0.0.0.0" if n == "ui" and a.phone else "127.0.0.1", "--port", str(MODULES[n]), "--log-level", "warning"], cwd=ROOT, env=env)

    running = {n: start(n) for n in names}
    try:
        for n in names:
            for _ in range(120):
                if running[n].poll() is not None:
                    sys.exit(f"{n} did not start; its message is above")
                if n == "ui" or up(MODULES[n]):
                    break
                time.sleep(0.5)
            print(f"  {n:13} http://127.0.0.1:{MODULES[n]}", flush=True)
        if "ui" in names:
            print(f"Open http://127.0.0.1:{MODULES['ui']}   (mode: {now.mode}; stop with Ctrl+C)", flush=True)
            if a.public:
                print(f"For everybody: {phone[0]}   start code for the first account or the demo: {code}", flush=True)
            for x in phone if a.phone else []:
                print(f"For phones in the same network: {x}{'   (NO CODE NEEDED: anybody in this network can join)' if a.phone_open else ''}", flush=True)
        stamp = kept.stat().st_mtime_ns if kept.exists() else 0
        while True:
            if not a.only and kept.exists() and kept.stat().st_mtime_ns != stamp:  # another place for Patram was chosen under Settings
                stamp, now = kept.stat().st_mtime_ns, placement.load(data)
                env.update(placement.environment(now, a.day))
                print(f"Patram: {now.mode}. Starting the modules again", flush=True)
                for n in names:
                    if n != "ui":
                        running[n].terminate()
                        running[n].wait(20)
                        running[n] = start(n)
            for n, p in running.items():
                if p.poll() is not None:  # the other modules keep working while this one comes back
                    print(f"{n} stopped, starting it again", flush=True)
                    time.sleep(2)
                    running[n] = start(n)
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in running.values():
            p.terminate()


if __name__ == "__main__":
    main()
