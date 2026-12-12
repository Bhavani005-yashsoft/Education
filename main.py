"""Application entrypoint for the autonomous swing trading agent.

Runs the FastAPI app plus the in-process scheduler (when ENABLE_SCHEDULER=true).
Designed to work both locally and on Render: binds to 0.0.0.0 and uses $PORT.
"""

import argparse
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from api.server import app
from database.db import init_db


def bootstrap():
    from config.validate import fail_if_invalid
    fail_if_invalid()
    init_db()
    # Runner is created lazily by the API server on startup (see api/server.py).
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true", help="Run scheduler only (no web server)")
    args = parser.parse_args()

    bootstrap()

    runner = None
    if args.worker and os.getenv("ENABLE_SCHEDULER", "false").lower() == "true":
        from scheduler.market_runner import build_default_runner
        runner = build_default_runner()
        runner.start()

    if args.worker:
        # Keep process alive for scheduler
        import time
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            if runner is not None:
                runner.stop()
        return

    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()