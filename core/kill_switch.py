"""Global kill switch. When active, no new entries are allowed."""

import os
from pathlib import Path
from datetime import datetime

KILL_SWITCH_FILE = os.getenv("KILL_SWITCH_FILE", "./KILL_SWITCH")


def is_killed() -> bool:
    return Path(KILL_SWITCH_FILE).exists()


def engage(reason: str = "manual") -> None:
    Path(KILL_SWITCH_FILE).write_text(f"{datetime.utcnow().isoformat()} {reason}")


def release() -> None:
    p = Path(KILL_SWITCH_FILE)
    if p.exists():
        p.unlink()
