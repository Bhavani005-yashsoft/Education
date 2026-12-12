"""Health check for the swing trading agent setup."""

import os
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

import pandas as pd
import numpy as np

from skills.market_regime_skill import MarketRegimeSkill
from skills.scanner_skill import Scanner


def check_env_keys():
    megabull = bool(os.getenv("MEGABULL_API_KEY", "").strip())
    gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
    return megabull, gemini


def check_megabull():
    results = []
    try:
        from skills.execution_skill import ExecutionSkill
        skill = ExecutionSkill()
        funds = skill.get_funds()
        results.append(("get_funds()", "PASS", str(funds)[:80]))
    except Exception as e:
        results.append(("get_funds()", "FAIL", str(e)[:80]))
    try:
        from skills.execution_skill import ExecutionSkill
        skill = ExecutionSkill()
        ltp = skill.get_ltp("RELIANCE")
        results.append(("get_ltp(RELIANCE)", "PASS", str(ltp)))
    except Exception as e:
        results.append(("get_ltp(RELIANCE)", "FAIL", str(e)[:80]))
    return results


def check_gemini():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return [("gemini ping", "SKIP", "GEMINI_API_KEY not set")]
    try:
        from google import genai
        client = genai.Client(api_key=key)
        resp = client.models.generate_content(model="gemini-2.5-flash", contents="ping")
        text = getattr(resp, "text", "") or ""
        return [("gemini ping", "PASS", text[:80] or "ok")]
    except Exception as e:
        return [("gemini ping", "FAIL", str(e)[:80])]


def make_sample_market_data():
    return {
        "nifty": {"close": 22500, "ema_20": 22300, "ema_50": 22000},
        "vix": 14.5,
        "sectors": {"IT": {"close": 100, "change_pct": 1.2}},
        "nifty_change_pct": 0.8,
    }


def make_sample_ohlcv(n=260):
    idx = pd.RangeIndex(n)
    base = np.linspace(100, 150, n)
    noise = np.sin(np.arange(n) / 5) * 2
    close = base + noise
    high = close + 1.5
    low = close - 1.5
    openp = close - 0.3
    volume = np.full(n, 2_000_000)
    # create breakout on last day
    close[-1] = close[-2] + 5
    high[-1] = close[-1] + 1
    low[-1] = close[-1] - 1
    volume[-1] = 6_000_000
    return {
        "open": pd.Series(openp, index=idx),
        "high": pd.Series(high, index=idx),
        "low": pd.Series(low, index=idx),
        "close": pd.Series(close, index=idx),
        "volume": pd.Series(volume, index=idx),
    }


def run_dry_run_test():
    rows = []
    try:
        regime_skill = MarketRegimeSkill()
        rp = regime_skill.analyze(make_sample_market_data())
        rows.append(("market_regime_skill.analyze", "PASS", str(rp.regime)))
    except Exception as e:
        rows.append(("market_regime_skill.analyze", "FAIL", str(e)[:80]))
        return rows

    try:
        scanner = Scanner()
        universe = [("RELIANCE", "ENERGY"), ("TCS", "IT"), ("INFY", "IT")]
        daily_data = {s: make_sample_ohlcv() for s, _ in universe}
        results = scanner.scan_universe(universe, daily_data)
        rows.append(("scanner_skill.scan_universe", "PASS", f"{len(results)} candidates"))
    except Exception as e:
        rows.append(("scanner_skill.scan_universe", "FAIL", str(e)[:80]))
    return rows


def print_table(title, rows):
    print(f"\n== {title} ==")
    print(f"{'Check':<32} {'Status':<8} {'Detail'}")
    print("-" * 80)
    for name, status, detail in rows:
        print(f"{name:<32} {status:<8} {detail}")


def main():
    megabull_key, gemini_key = check_env_keys()
    env_rows = [
        ("MEGABULL_API_KEY", "PASS" if megabull_key else "MISSING", "set" if megabull_key else "empty"),
        ("GEMINI_API_KEY", "PASS" if gemini_key else "MISSING", "set" if gemini_key else "empty"),
        ("DRY_RUN", "PASS", os.getenv("DRY_RUN", "True")),
    ]
    print_table("Environment", env_rows)

    if megabull_key:
        print_table("MegaBull (read-only)", check_megabull())
    else:
        print_table("MegaBull (read-only)", [("skipped", "SKIP", "MEGABULL_API_KEY not set")])

    print_table("Gemini", check_gemini())

    dry_rows = run_dry_run_test()
    print_table("DRY_RUN end-to-end", dry_rows)

    # Summary
    all_rows = env_rows + dry_rows
    failed = [r for r in all_rows if r[1] == "FAIL"]
    if failed:
        print("\nRESULT: FAIL")
        sys.exit(1)
    else:
        print("\nRESULT: PASS")
        sys.exit(0)


if __name__ == "__main__":
    main()
