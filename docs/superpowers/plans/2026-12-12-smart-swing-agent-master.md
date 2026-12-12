# Smart Swing Trading Agent — Master Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the existing single-strategy paper-trading skeleton into a smart, multi-strategy, self-adapting swing trading agent that runs 24/7 on a hosted server, takes paper trades autonomously, learns from outcomes, and is ready for a real broker later.

**Architecture:** Keep the existing Strategy/Signal/MarketContext contract and OMS as the single order path. Add a strategy library (10 well-documented setups) plus a safe strategy factory that composes new strategies from primitives and gates them through backtest. Add a free broker adapter (Upstox primary, Angel One fallback) behind the existing broker interface. Add a pre-market planning engine that runs all strategies overnight and produces a dated plan. Add email alerts and a learning journal. Deploy on Railway/Render with a Procfile and health checks.

**Tech Stack:** Python 3.11, FastAPI, APScheduler, SQLAlchemy (SQLite now, MySQL optional), pandas-ta, yfinance, Upstox Python SDK, feedparser, google-genai, httpx, pytest. Free data only (no paid feeds).

**Spec:** AGENT_BLUEPRINT.md (master spec) + this plan.

## Global Constraints

- MegaBull base URL: `https://api.megabull.in` (not `/v1`).
- `DRY_RUN=True` and `ENABLE_SCHEDULER=True` by default; flip only after 20-day paper soak.
- All orders go through OMS only; no skill calls `place_order()` directly.
- Fail closed on stale data, missing token, or unknown order state.
- No live self-modifying code: new strategies enter only via primitive composition + backtest + paper validation + owner approval.
- Learning uses journal + backtest + paper validation only.
- One order path; no orphan positions; reconcile on every cycle.
- SQLite default; MySQL optional.
- Free APIs only (Upstox/Angel One free tiers, yfinance, NSE wrappers). No paid data feeds.
- Alerts via SMTP email.
- Deployment target: Railway or Render (Procfile-based).

## Review Focus

- Strategy factory must never execute untested code; backtest gate is mandatory before activation.
- Broker adapter swap must not change OMS or strategy code; interface contract is the seam.
- Pre-market plan must be generated even if one data source fails; partial plan is better than no plan, but must be flagged.
- Learning loop must not auto-promote a strategy to live without the N-trade + positive-expectancy gate.
- Email alerts must not block the trading cycle; send async with retry, never fail the trade.

---

## Phase A — Multi-Strategy Library

**Goal:** Implement all 10 documented swing strategies as `Strategy` classes following `strategy/base.py`.

**Files:**
- Create: `strategy/pullback_ma.py`, `strategy/momentum_breakout.py`, `strategy/rsi2_mean_reversion.py`, `strategy/cup_handle.py`, `strategy/donchian_trend.py`, `strategy/relative_strength.py`, `strategy/bollinger_squeeze.py`, `strategy/moving_momentum.py`, `strategy/vcp.py`
- Modify: `strategy/registry.py` (register all)
- Test: `tests/test_strategies.py`

**Interfaces:**
- Consumes: `strategy.base.Signal`, `strategy.base.MarketContext`
- Produces: 10 Strategy classes each with `name`, `version`, `evaluate(context) -> Optional[Signal]`

- [ ] **Task A1: Pullback-to-MA strategy.** Entry: uptrend, price pulls back to rising 20/50 EMA, bullish reversal candle, enter above reversal high. SL below pullback low. Target prior swing high or trail. Test with synthetic uptrend+pullback data.
- [ ] **Task A2: Momentum breakout strategy.** Entry: close above 20-day high on volume >= 1.5x avg + MACD hist positive. SL below consolidation low or 1.5 ATR. Target 2R partial then trail. Test.
- [ ] **Task A3: RSI(2) mean reversion.** Entry: price above 200 SMA, RSI(2) < 5, recover above 50. Exit above 5-day SMA. SL below pullback low (risk-managed variant). Test.
- [ ] **Task A4: Cup-and-handle breakout.** Entry: break above handle resistance on volume surge. Target cup depth added to breakout. SL below handle low. Test with synthetic cup data.
- [ ] **Task A5: Donchian/Turtle trend following.** Entry: close above 20-session high. Exit: close below 10-session low. SL 2 ATR. Test.
- [ ] **Task A6: Relative-strength leadership.** Rank stock vs benchmark; enter base breakout while RS line rising. SL below swing low. Test.
- [ ] **Task A7: Bollinger squeeze breakout.** Entry: squeeze (low BandWidth) then close above upper band. SL below squeeze range low. Test.
- [ ] **Task A8: Moving momentum.** Entry: 20 SMA > 150 SMA, Stochastic < 20, MACD hist turns positive. SL below pullback low. Test.
- [ ] **Task A9: VCP strategy.** Entry: successive contracting pullbacks with volume dry-up, break above final contraction pivot. SL below final contraction low. Test.
- [ ] **Task A10: Register all strategies in `strategy/registry.py`** and add a `list_strategies()` helper. Test registry returns 10.
- [ ] **Task A11: Run full test suite** — expect all pass, no regressions.

## Phase B — Strategy Factory (Safe Auto-Creation)

**Goal:** Agent composes new strategies from primitives, backtests them, and activates only if they pass a gate. No free-form code execution.

**Files:**
- Create: `strategy/primitives.py` (indicator + filter + entry/exit rule functions)
- Create: `strategy/factory.py` (combinatorial composer)
- Create: `strategy/gate.py` (backtest + paper validation gate)
- Modify: `strategy/registry.py` (factory-registered strategies)
- Test: `tests/test_strategy_factory.py`

**Interfaces:**
- `primitives.Indicator(name, params)`, `Filter(...)`, `EntryRule(...)`, `ExitRule(...)`
- `factory.compose(spec: dict) -> Strategy`
- `gate.validate(strategy, backtest_result) -> GateResult(passed, reason, metrics)`

- [ ] **Task B1: Define primitive dataclasses** (Indicator, Filter, EntryRule, ExitRule, PositionRule). Each is a pure function over OHLCV. Test each primitive in isolation.
- [ ] **Task B2: Implement factory composer** that takes a spec dict and builds a Strategy object whose `evaluate()` runs the primitives in order. Test round-trip: spec -> strategy -> signal.
- [ ] **Task B3: Implement backtest gate** using `backtest/engine.py`: run strategy over historical data, compute win rate, expectancy, max drawdown. Pass if win rate >= 45% AND expectancy > 0 AND max drawdown <= 15% over >= 50 trades. Test with known-good and known-bad strategies.
- [ ] **Task B4: Implement paper-validation gate**: strategy must run in paper mode for 20 trading days with >= 5 trades and positive P&L before promotion to "approved". Test state transitions.
- [ ] **Task B5: Persist factory strategies** to DB with version + params + gate metrics. Test CRUD.
- [ ] **Task B6: Add owner-approval step**: a factory strategy is "pending" until owner flips `approved=True` via API. Test.

## Phase C — Full Data Layer (Free APIs)

**Goal:** Swappable broker adapter for live data; keep MegaBull for paper.

**Files:**
- Create: `data/broker_adapter.py` (abstract interface)
- Create: `data/upstox_adapter.py`
- Create: `data/angelone_adapter.py`
- Modify: `data/providers/yfinance_provider.py` (already has get_index_ohlcv)
- Modify: `execution/oms.py` (accept adapter injection)
- Test: `tests/test_broker_adapters.py`

**Interfaces:**
- `BrokerAdapter.get_ltp(symbol) -> float`
- `BrokerAdapter.get_historical(symbol, interval, from, to) -> DataFrame`
- `BrokerAdapter.get_positions()`, `get_funds()`, `place_order(...)`

- [ ] **Task C1: Define `BrokerAdapter` protocol** with all methods OMS needs. Test with a fake adapter.
- [ ] **Task C2: Implement Upstox adapter** (free tier): OAuth token, LTP, historical candles, positions, funds, order placement. Handle token refresh. Test with recorded responses (mocked HTTP).
- [ ] **Task C3: Implement Angel One adapter** (free tier) as fallback. Test mocked.
- [ ] **Task C4: Implement yfinance fallback adapter** for historical only (no orders). Test.
- [ ] **Task C5: Add data freshness check**: if LTP or OHLCV older than threshold (market hours: 5 min; off-hours: 24h), fail closed. Test.
- [ ] **Task C6: Wire adapter selection via env** (`BROKER=upstox|angelone|megabull|yfinance`). Test selection logic.
- [ ] **Task C7: Add NSE corporate events fetcher** (earnings dates, board meetings) already in current_affairs; ensure it feeds pre-market plan. Test.

## Phase D — Pre-Market Plan Engine

**Goal:** Before market open, run all strategies on the universe, rank candidates, and produce a dated plan that says what to do today.

**Files:**
- Create: `orchestrator/pre_market_plan.py`
- Modify: `orchestrator/cycles.py` (call plan engine at 08:45)
- Modify: `database/models.py` (add `daily_plan` table)
- Modify: `api/server.py` (GET /api/plan/today)
- Test: `tests/test_pre_market_plan.py`

**Interfaces:**
- `PreMarketPlan.generate(date, universe) -> DailyPlan` with regime, candidates (sorted), risk budget, per-symbol entry/SL/target, notes
- `DailyPlan` persisted and served via API

- [ ] **Task D1: Define `DailyPlan` dataclass + DB model** (date PK, regime, risk_budget, candidates JSON, notes, created_at). Test migration.
- [ ] **Task D2: Implement plan generator**: load universe, fetch OHLCV for all symbols (batched, cached), run regime skill, run every registered strategy, collect signals, dedupe by symbol (keep highest confidence), apply risk governor to compute qty, sort by confidence, cap at max_trades. Test with synthetic data.
- [ ] **Task D3: Add risk budget allocation**: divide capital across top candidates by confidence, respecting heat cap. Test.
- [ ] **Task D4: Generate plan notes**: regime summary, top sectors, earnings blackouts, macro shocks. Test.
- [ ] **Task D5: Persist plan** to DB; idempotent per date (re-run replaces). Test.
- [ ] **Task D6: Serve plan via API** `GET /api/plan/today` and `GET /api/plan/{date}`. Test.
- [ ] **Task D7: Wire into pre_market cycle** at 08:45 IST. Test cycle calls plan generator.

## Phase E — Risk & Money Management (Enhance Existing)

**Goal:** Harden existing risk governor; add daily loss limit and drawdown kill switch.

**Files:**
- Modify: `risk/portfolio.py`
- Modify: `core/kill_switch.py`
- Modify: `skills/risk_governor_skill.py`
- Test: `tests/test_risk_enhanced.py`

- [ ] **Task E1: Add daily loss limit** (e.g., 2% of capital): if realized loss today exceeds limit, block new entries. Test.
- [ ] **Task E2: Add max drawdown kill switch**: if equity falls X% from peak, set kill switch file automatically. Test.
- [ ] **Task E3: Add correlation guard**: max 2 stocks per sector (already) + max 3 stocks with correlation > 0.7. Test.
- [ ] **Task E4: Add position reconciliation on every cycle**: compare DB open trades vs broker positions+holdings; flag orphans. Test.
- [ ] **Task E5: Add no-orphan-position test**: simulate broker position not in DB -> alert + log. Test.

## Phase F — Learning Loop

**Goal:** Journal trades, attribute outcomes to features/strategies, tune parameters via walk-forward backtest, gate promotion.

**Files:**
- Create: `learning/journal.py`
- Create: `learning/attribution.py`
- Create: `learning/tuner.py`
- Modify: `database/models.py` (trade journal fields already mostly present)
- Test: `tests/test_learning.py`

**Interfaces:**
- `Journal.record_trade(trade, features, strategy_version)`
- `Journal.record_outcome(trade_id, exit_price, exit_reason, pnl)`
- `Attribution.compute_strategy_stats(strategy_name) -> {win_rate, expectancy, avg_hold, n}`
- `Tuner.suggest_params(strategy, history) -> params` (grid search over small space)
- `Tuner.backtest_candidate(strategy, params) -> metrics`

- [ ] **Task F1: Implement trade journal** writing feature snapshots + strategy version at entry. Test.
- [ ] **Task F2: Implement outcome recording** at exit (realized P&L, hold days, exit reason). Test.
- [ ] **Task F3: Implement attribution** computing per-strategy win rate, expectancy, avg hold, sample size. Test with synthetic history.
- [ ] **Task F4: Implement parameter tuner** (small grid search) producing candidate params. Test.
- [ ] **Task F5: Implement walk-forward backtest** of candidate params on held-out window. Test.
- [ ] **Task F6: Implement promotion gate** requiring N>=20 paper trades, win rate >= 50%, positive expectancy, max DD <= 10%. Test state transitions.
- [ ] **Task F7: Add API endpoints** for journal, stats, tuning suggestions. Test.

## Phase G — Email Alerts

**Goal:** SMTP email alerts for entries, exits, partials, daily summary. Non-blocking.

**Files:**
- Modify: `alerts.py` (add email sender)
- Modify: `orchestrator/cycles.py` (send alerts at key points)
- Test: `tests/test_alerts_email.py`

- [ ] **Task G1: Implement SMTP email sender** with retry and timeout. Test with mocked SMTP.
- [ ] **Task G2: Add alert templates** (entry, exit, partial, daily summary, error). Test rendering.
- [ ] **Task G3: Wire alerts into cycles** (entry/exit/partial/daily). Ensure failures don't block cycle. Test.
- [ ] **Task G4: Add alert config** (SMTP host/port/user/pass/to) to settings + .env.example. Test.

## Phase H — Deployment (Railway/Render)

**Goal:** One-command deploy to Railway or Render with 24/7 uptime.

**Files:**
- Create: `Dockerfile`
- Create: `Procfile`
- Create: `railway.toml` or `render.yaml`
- Create: `.dockerignore`
- Modify: `main.py` (read PORT env, bind 0.0.0.0 only inside container — local stays 127.0.0.1)
- Test: `docker build` locally (if docker available) or `python main.py` smoke

- [ ] **Task H1: Create Dockerfile** (python 3.11 slim, install requirements, run main.py). Test build.
- [ ] **Task H2: Create Procfile** (`web: uvicorn api.server:app --host 0.0.0.0 --port $PORT` and `worker: python main.py --worker`).
- [ ] **Task H3: Create railway.toml / render.yaml** with env var placeholders.
- [ ] **Task H4: Add health check endpoint** `/health` (already exists; ensure it checks DB + broker). Test.
- [ ] **Task H5: Add heartbeat** writing last-cycle timestamp; external monitor can alert on staleness. Test.
- [ ] **Task H6: Document deploy steps** in README.

## Phase I — Testing & Go-Live Gates

**Goal:** Prove the system end-to-end before any real money.

**Files:**
- Create: `tests/test_e2e_paper_cycle.py`
- Create: `tests/test_broker_contract.py`
- Modify: `docs/go-live-checklist.md`

- [ ] **Task I1: Broker contract tests** using recorded MegaBull/Upstox responses. Test parsing of orders, positions, funds, LTP.
- [ ] **Task I2: End-to-end paper cycle test**: pre_market -> watchdog -> eod_scan -> post_market with mocked broker, assert one full trade lifecycle (entry, partial, exit) produces correct DB state and P&L.
- [ ] **Task I3: 20-day paper soak** (manual, tracked in checklist). Record daily snapshots; verify no orphans, no crashes.
- [ ] **Task I4: Go-live checklist** with sign-off gates: 20 days paper, positive expectancy, max DD within limit, kill switch tested, alerts working, reconciliation clean.
- [ ] **Task I5: Flip DRY_RUN=False** only after checklist signed off.

---

## Suggested Execution Order

A -> B -> C -> D -> E -> F -> G -> H -> I.

Each phase is independently testable. Recommended: implement Phase A first (biggest capability gain, lowest risk), then C (data), then D (plan), then the rest.

## What I Need From You Before Starting

1. Confirm strategy creation approach: safe factory (selected) — OK?
2. Free broker choice: Upstox vs Angel One. I'll default to Upstox; say if you prefer Angel One.
3. SMTP credentials for email alerts (host, port, user, pass, to-address) — can be added later in .env.
4. Railway vs Render account — both supported; I'll ship configs for both.

Reply with the phase you want me to start with, or "start with A" and I'll begin Task A1.