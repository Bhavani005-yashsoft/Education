"""Heartbeat: writes last-cycle timestamp for external monitoring."""

import os
from datetime import datetime

HEARTBEAT_FILE = os.getenv("HEARTBEAT_FILE", "./heartbeat.txt")


def beat(note: str = "") -> None:
    try:
        with open(HEARTBEAT_FILE, "w") as f:
            f.write(f"{datetime.utcnow().isoformat()} {note}")
    except Exception:
        pass


def last_beat() -> str:
    try:
        return open(HEARTBEAT_FILE).read().strip()
    except Exception:
        return ""
