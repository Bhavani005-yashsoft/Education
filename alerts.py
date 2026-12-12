"""Alerting helpers (Telegram + SMTP email, best-effort, non-blocking)."""

import os
import smtplib
import httpx
from email.message import EmailMessage
from typing import Optional


def send_telegram(msg: str) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat = os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return False
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        httpx.post(url, json={"chat_id": chat, "text": msg}, timeout=10)
        return True
    except Exception:
        return False


def send_email(subject: str, body: str, to: Optional[str] = None) -> bool:
    host = os.getenv("SMTP_HOST", "")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "")
    pwd = os.getenv("SMTP_PASS", "")
    to = to or os.getenv("SMTP_TO", "")
    if not host or not to:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = user or "swing-agent@localhost"
        msg["To"] = to
        msg.set_content(body)
        with smtplib.SMTP(host, port, timeout=10) as s:
            s.starttls()
            if user and pwd:
                s.login(user, pwd)
            s.send_message(msg)
        return True
    except Exception:
        return False


TEMPLATES = {
    "entry": "ENTRY {symbol}: qty={qty} price={price} SL={sl} target={target}",
    "exit": "EXIT {symbol}: price={price} reason={reason} pnl={pnl}",
    "partial": "PARTIAL {symbol}: qty={qty} price={price}",
    "daily": "DAILY SUMMARY: equity={equity} trades={trades} pnl={pnl}",
    "error": "ERROR: {msg}",
}


def render(template: str, **kwargs) -> str:
    t = TEMPLATES.get(template, template)
    try:
        return t.format(**kwargs)
    except Exception:
        return str(kwargs)


def alert(msg: str) -> None:
    send_telegram(msg)
    send_email("Swing Agent Alert", msg)


def alert_entry(**kwargs) -> None:
    m = render("entry", **kwargs)
    alert(m)


def alert_exit(**kwargs) -> None:
    m = render("exit", **kwargs)
    alert(m)


def alert_partial(**kwargs) -> None:
    m = render("partial", **kwargs)
    alert(m)


def alert_daily(**kwargs) -> None:
    m = render("daily", **kwargs)
    alert(m)


def alert_error(msg: str) -> None:
    alert(render("error", msg=msg))
