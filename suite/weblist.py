"""Pictures that lie at a web address: the cloud of a gate camera, a network disk with a web page, or any web server that lists a folder.

Two kinds of list are understood: JSON, {"pictures": [{"name": "...", "url": "...", "at": "2026-12-18T09:12:00"}]} or just a list of names, and the page
that a web server makes of a folder. A new picture needs a new name or another time in the list. Only pictures on the same server are taken, nothing is followed to another one, and nothing is ever written there.
"""
from __future__ import annotations

import html
import ipaddress
import json
import re
import socket
import time
from dataclasses import dataclass
from urllib.parse import unquote, urljoin, urlsplit

import httpx

from suite.folders import PICTURES

LIST = 1_000_000  # bytes


class WebError(RuntimeError):
    """Its text is shown to the person."""


@dataclass
class Picture:
    name: str
    address: str
    at: str | None = None

    @property
    def key(self) -> str:  # the same name with another time is another picture
        return f"{urlsplit(self.address).path}|{self.at or ''}"[:300]


def allowed(address: str) -> None:
    u = urlsplit(address)
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        raise WebError("The address must begin with https:// and hold no password")
    try:
        ips = {ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(u.hostname, u.port or 443, proto=socket.IPPROTO_TCP)}
    except (OSError, ValueError) as exc:
        raise WebError("This address is not found") from exc
    if any(i.is_link_local or i.is_multicast or i.is_unspecified for i in ips):
        raise WebError("This address is not allowed")
    if u.scheme == "http" and not all(i.is_private for i in ips):
        raise WebError("Outside your own network the address must begin with https://")


def fetch(address: str, most: int) -> bytes:
    allowed(address)
    end = time.monotonic() + 20  # also for a server that sends a few bytes now and then
    try:
        with httpx.stream("GET", address, timeout=8, follow_redirects=False) as r:
            if r.status_code != 200:
                raise WebError(f"The address answers with {r.status_code}")
            data = b""
            for part in r.iter_bytes():
                data += part
                if time.monotonic() > end:
                    raise WebError("The address answers too slowly")
                if len(data) > most:
                    raise WebError("What lies at this address is too large")
            return data
    except httpx.HTTPError as exc:
        raise WebError("The address does not answer") from exc


def pictures(address: str) -> list[Picture]:
    """The list, oldest first."""
    text = fetch(address, LIST).decode("utf-8", "replace")
    try:
        got = json.loads(text)
        got = got.get("pictures") if isinstance(got, dict) else got
        if not isinstance(got, list):
            raise WebError("There is no list of pictures at this address")
        rows = [(x, x, None) if isinstance(x, str) else (str(x.get("name") or x.get("url") or ""), str(x.get("url") or x.get("name") or ""), x.get("at")) for x in got if isinstance(x, (str, dict))]
    except json.JSONDecodeError:
        if "<" not in text:
            raise WebError("There is no list of pictures at this address") from None
        rows = [(r, r, None) for r in dict.fromkeys(html.unescape(x) for x in re.findall(r"""href=["']([^"'#?]+)["']""", text, re.I))]
    here, out = urlsplit(address), []
    for name, ref, at in rows:
        full = urljoin(address, ref)
        u = urlsplit(full)
        if (u.scheme, u.netloc) == (here.scheme, here.netloc) and "." + u.path.rsplit(".", 1)[-1].lower() in PICTURES:
            out.append(Picture(unquote(name.rsplit("/", 1)[-1])[:120], full, at if isinstance(at, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", at) else None))
    return sorted(out, key=lambda p: (p.at or "", [(int(x), "") if x.isdigit() else (0, x.lower()) for x in re.split(r"(\d+)", p.name)]))  # img_100 comes after img_99
