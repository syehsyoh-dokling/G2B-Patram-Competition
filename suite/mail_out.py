"""How a go-ahead leaves the application: one encrypted login at the mail server of the company, and one mail for each person, so that nobody sees the
addresses of the others. In the demo nothing is sent at all (suite/modules/passes.py)."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

PROVIDERS = {
    "gmail": {"label": "Gmail or Google Workspace", "host": "smtp.gmail.com", "port": 465, "help": "Turn on 2-Step Verification, then make an app password in your Google Account."},
    "zoho": {"label": "Zoho Mail (India)", "host": "smtp.zoho.in", "port": 465, "help": "With two-factor login, make an application-specific password."},
    "yahoo": {"label": "Yahoo Mail", "host": "smtp.mail.yahoo.com", "port": 465, "help": "Make an app password under Account Security."},
    "cloudflare": {"label": "Cloudflare Email Sending", "host": "smtp.mx.cloudflare.net", "port": 465, "user": "api_token",
                   "help": "The password is an API token with the permission Email Sending: Edit. Without a paid plan it sends only to addresses verified in Cloudflare."},
    "ses": {"label": "Amazon SES", "host": "", "port": 587, "help": "Server: email-smtp.REGION.amazonaws.com. User name and password: SMTP settings, Create SMTP credentials. The domain of the sender must be verified there."},
    "other": {"label": "Another mail server", "host": "", "port": 587, "help": "Port 465, or 587 with STARTTLS. The connection is always encrypted."},
}
HERE = ("127.0.0.1", "localhost")  # only a server on this same computer may be used without encryption


class SendError(RuntimeError):
    """Its text is shown to the person, so it holds no secret."""


def connect(cfg: dict, secret: str) -> smtplib.SMTP:
    p = PROVIDERS[cfg["provider"]]
    host, port = p["host"] or cfg["host"], p["port"] if p["host"] else cfg["port"]
    if not host:
        raise SendError("The address of the mail server is missing")
    try:
        if port == 465:
            c = smtplib.SMTP_SSL(host, port, timeout=30, context=ssl.create_default_context())
        else:
            c = smtplib.SMTP(host, port, timeout=30)
            if host not in HERE:
                c.starttls(context=ssl.create_default_context())
    except (OSError, smtplib.SMTPException) as exc:
        raise SendError(f"{host} cannot be reached over an encrypted connection") from exc
    try:
        if secret:
            c.login(p.get("user") or cfg.get("user") or cfg["address"], secret)
    except (OSError, smtplib.SMTPException) as exc:
        close(c)
        raise SendError("The mail server did not accept the login") from exc
    return c


def close(c: smtplib.SMTP) -> None:
    try:
        c.quit()
    except (OSError, smtplib.SMTPException):
        pass


def letter(sender: str, name: str, to: str, to_name: str, subject: str, body: str, pdf: tuple[str, bytes] | None = None) -> EmailMessage:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = formataddr((name, sender)), formataddr((to_name, to)), subject
    m["Date"], m["Message-ID"] = formatdate(localtime=True), make_msgid(domain=sender.split("@")[-1])
    m["Auto-Submitted"] = "auto-generated"
    m.set_content(body)
    if pdf:
        m.add_attachment(pdf[1], maintype="application", subtype="pdf", filename=pdf[0])
    return m


def send(c: smtplib.SMTP, m: EmailMessage) -> None:
    try:
        c.send_message(m)
    except smtplib.SMTPRecipientsRefused as exc:
        raise SendError("The mail server refused this address") from exc
    except (OSError, smtplib.SMTPException) as exc:
        raise SendError("The mail server did not take the mail") from exc
