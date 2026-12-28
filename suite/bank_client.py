"""The way from an approved payment to a sandbox bank. Sandboxes only: any address that is not on the list below is refused, so no real money can move.

  SUITE_BANK=local       the sandbox bank of this application (suite/modules/bank.py), offline; the default
  SUITE_BANK=airwallex   the sandbox of Airwallex; keys written on the page Connections & Keys, else those of this
                         installation (patram_orch/keys.py).
SUITE_BANK is only the first choice: with keys both ways are open, and a person or the rule for automatic payment picks one for each payment.

Seen in the sandbox of Airwallex (24 December 2026): it checks that the IFSC belongs to a real branch, and it keeps an INR transfer SCHEDULED for
some minutes. Only after that can its simulation move the transfer on to SENT and PAID.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlparse

import httpx

from patram_orch.keys import key

AIRWALLEX = "https://api.sandbox.airwallex.com"
SANDBOXES = (AIRWALLEX, "https://api-demo.airwallex.com")  # both are test systems of Airwallex; the live address is refused
WHICH = os.environ.get("SUITE_BANK", "local")
NAMES = {"local": "Sandbox bank", "airwallex": "Airwallex sandbox"}
PAUSE = {"local": 0.7, "airwallex": 10}  # seconds between two looks at a transfer on its way
PRIVATE = ("payer", "payer_id", "beneficiary_id")  # who owns the sandbox account does not belong in the log
INVENTED, REAL_BRANCH = "SYNB", "HDFC0000001"  # the invented bank of the samples does not exist for Airwallex, so its tests go to a real branch code
STEPS = {"SCHEDULED": "PROCESSING", "PROCESSING": "SENT", "SENT": "PAID"}


class Refused(RuntimeError):
    """The bank said no, for sure: no money moved."""


class NoEntry(Refused):
    """The keys are missing or were not accepted. An order that is with the bank already stays there."""


class Unknown(RuntimeError):
    """No clear answer. The order may have arrived, so it is asked for again under the same number and never sent as a new one."""


def saved() -> Path | None:
    """Where the keys stand that root wrote on the page "Connections & Keys"."""
    return Path(os.environ["SUITE_DATA"]) / "payments" / "bank_keys.json" if os.environ.get("SUITE_DATA") else None


def save(client_id: str, api_key: str, base: str) -> None:
    p = saved()
    p.parent.mkdir(parents=True, exist_ok=True)
    part = p.with_suffix(".part")
    part.write_text(json.dumps({"CLIENT_ID": client_id, "API_KEY": api_key, "BASE_URL": base}), encoding="utf-8", newline="\n")
    part.replace(p)


def bank_keys() -> dict[str, str]:
    """CLIENT_ID, API_KEY and BASE_URL of one account: those written on the page, else those of this installation. Never a mixture of both."""
    own = saved()
    if own and own.exists():
        return json.loads(own.read_text(encoding="utf-8"))
    return {k: key("AIRWALLEX_" + k) for k in ("CLIENT_ID", "API_KEY", "BASE_URL")}


def address() -> str:
    return (bank_keys()["BASE_URL"] or AIRWALLEX).rstrip("/")


def secret(name: str) -> str:
    v = bank_keys().get(name.replace("AIRWALLEX_", ""))
    if not v:
        raise NoEntry("the keys of the Airwallex sandbox are missing")
    return v


def ways() -> list[str]:
    """The banks that can be used now."""
    try:
        secret("AIRWALLEX_CLIENT_ID"), secret("AIRWALLEX_API_KEY")
        return list(NAMES)
    except (Refused, OSError):
        return ["local"]


def branch(ifsc: str, way: str | None = None) -> str:
    return REAL_BRANCH if (way or WHICH) == "airwallex" and ifsc.startswith(INVENTED) else ifsc


class Bank:
    def __init__(self, http: httpx.Client | None = None, way: str | None = None):
        self.way, self.record = way or WHICH, None  # record(call, HTTP status, trace number of the bank, answer): keeps what the bank said
        self.base = address() if self.way == "airwallex" else os.environ.get("BANK_URL", "http://127.0.0.1:8108")
        if self.base not in SANDBOXES and urlparse(self.base).hostname not in ("127.0.0.1", "localhost", "bank"):
            raise ValueError("only a sandbox may be used")
        self.http, self.token = http or httpx.Client(timeout=20), None

    def login(self) -> None:
        who = (secret("AIRWALLEX_CLIENT_ID"), secret("AIRWALLEX_API_KEY")) if self.way == "airwallex" else ("g2b", os.environ.get("SUITE_TOKEN") or "sandbox")
        r = self.http.post(self.base + "/api/v1/authentication/login", headers={"x-client-id": who[0], "x-api-key": who[1]})
        if r.status_code >= 500:
            raise Unknown("the bank did not answer")
        if r.status_code not in (200, 201):
            raise NoEntry("the bank did not accept the keys")
        self.token = r.json()["token"]

    def call(self, method: str, path: str, **kw) -> httpx.Response:
        try:
            for _ in range(2):
                if not self.token:
                    self.login()
                r = self.http.request(method, self.base + "/api/v1/" + path, headers={"Authorization": f"Bearer {self.token}"}, **kw)
                if r.status_code != 401:
                    break
                self.token = None  # a session ends after 30 minutes
        except httpx.HTTPError as exc:
            raise Unknown("the bank did not answer") from exc
        if self.record:
            body = r.json() if "json" in r.headers.get("content-type", "") else None
            self.record(f"{method} /api/v1/{path}", r.status_code, r.headers.get("x-awx-trace-id"), {k: v for k, v in body.items() if k not in PRIVATE} if isinstance(body, dict) else body)
        if r.status_code >= 500 or r.status_code in (401, 408, 409, 429):
            raise Unknown("the bank did not answer")
        return r

    def find(self, request_id: str) -> dict | None:
        r = self.call("GET", "transfers", params={"request_id": request_id})
        if r.status_code != 200:
            raise Unknown("the bank did not answer")
        return next((t for t in r.json().get("items", []) if t.get("request_id") == request_id), None)

    def send(self, request_id: str, order: dict) -> dict:
        """The same request_id never pays twice: an order that arrived before is only looked up."""
        ifsc = branch(order["ifsc"], self.way)
        old = self.find(request_id)
        if old:
            return old
        r = self.call("POST", "transfers/create", json={
            "request_id": request_id, "reason": "goods_purchased" if order.get("for") != "transport" else "freight",
            "reference": f"{'Freight' if order.get('for') == 'transport' else 'Invoice'} {order['invoice_number']}".strip()[:35], "transfer_method": "LOCAL",
            "transfer_currency": "INR", "transfer_amount": order["amount"], "source_currency": os.environ.get("BANK_SOURCE_CURRENCY") or ("USD" if self.way == "airwallex" else "INR"),
            "beneficiary": {"type": "BANK_ACCOUNT", "entity_type": "COMPANY", "company_name": order["pay_to"],
                            "address": {"country_code": "IN", "city": "Pune", "state": "Maharashtra", "postcode": "411001", "street_address": "Sandbox address"},
                            "bank_details": {"account_name": order["pay_to"], "account_number": order["account_number"], "account_currency": "INR", "bank_country_code": "IN",
                                             "account_routing_type1": "bank_code", "account_routing_value1": ifsc}}})
        if r.status_code in (200, 201):
            return r.json()
        code = str(r.json().get("code", "")) if "json" in r.headers.get("content-type", "") else ""
        if "duplicate" in code:
            raise Unknown("the bank knows this order; ask again")
        raise Refused({"insufficient_funds": "not enough money in the sandbox account"}.get(code, f"the bank refused the order ({code or r.status_code})"))

    def look(self, transfer_id: str) -> dict:
        r = self.call("GET", f"transfers/{transfer_id}")
        if r.status_code != 200:
            raise Unknown("the bank did not answer")
        return r.json()

    def push(self, t: dict) -> None:
        """In a sandbox nothing happens by itself: move the transfer one step on. A real bank does this alone."""
        if t["status"] in STEPS:
            self.call("POST", f"simulation/transfers/{t['id']}/transition", json={"next_status": STEPS[t["status"]]})
