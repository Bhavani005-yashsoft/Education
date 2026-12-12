# Autonomous Swing Trading Agent — Working Plan

**Date:** 2026-12-12  
**Status:** Draft for owner review. No live order is allowed until the go-live gates pass.  
**Goal:** Build a controlled NSE/BSE swing-trading agent that analyses the market, selects trades, sizes risk, places paper orders on MegaBull, tracks every position, and improves from its own trade history.  
**Non-goal:** A guarantee of profit. No strategy can guarantee returns. The agent can improve its process and reduce avoidable losses. It cannot remove market risk.

---

## 1. Owner Requirements

| Requirement | Plan response |
|---|---|
| Full control of the app | One orchestrator, one order state machine, one kill switch, one audit log. |
| Agent takes entry and exit by itself | Scheduled cycles plus a 3-minute watchdog. All orders go through the OMS. |
| Learns from losses and profits | Trade journal, MAE/MFE, expectancy by setup, offline parameter review, paper validation. |
| Builds the best strategy | Start with one proven breakout strategy. Add a second strategy only after 100+ paper trades. |
| Analyses the market | Regime filter, sector strength, breadth, VIX, price action, volume, news. |
| Uses internet data | Allowlisted news and NSE sources, timestamps, dedupe, cache, fail-closed on stale data. |
| Controls MegaBull properly | Broker adapter, pre-trade checks, idempotency, order polling, position reconciliation. |
| Proper money management | Equity-based sizing, 1% risk, 5% heat, daily loss stop, drawdown halt. |
| No orphan entries | Every entry has a stop, a target, an exit owner, and a reconciliation check. |
| No bugs | TDD, contract tests, chaos tests, paper soak, independent review gates. |
| Proper tracking | Orders, fills, decisions, risk events, data quality, daily snapshots, alerts. |
| Flexible algorithms | Strategy plugin interface with versioned config. No live self-modifying code. |

---

## 2. Current State Audit

### 2.1 What works now

- `.env` loading and SQLite database creation.
- Five skill modules exist: regime, scanner, current affairs, risk governor, execution.
- FastAPI read endpoints: `/api/status`, `/api/trades`, `/api/logs`, `/api/snapshots`.
- APScheduler skeleton with IST timezone and weekday jobs.
- MegaBull read calls work: funds, LTP, positions.
- `DRY_RUN=True` guard exists in `place_order()`.
- Current test suite: **101 passed**.

### 2.2 What is missing or unsafe

| Gap | Impact | Severity |
|---|---|---|
| Scheduler jobs are stubs | No automatic scan, entry, exit, or journal. | Critical |
| No data provider for OHLCV, Nifty, VIX | Scanner has no real market input. | Critical |
| No OMS or order state machine | Duplicate orders and orphan positions are possible. | Critical |
| No broker reconciliation | DB and MegaBull can disagree silently. | Critical |
| No daily loss stop or drawdown halt | Losses can continue past the owner's limit. | Critical |
| No market holiday calendar | Jobs can run on a closed market. | High |
| No order status polling | A timeout can leave an unknown order. | Critical |
| No DB write path for trades and logs | Decisions are not persisted. | Critical |
| No execution, scheduler, or API tests | The riskiest code is untested. | High |
| `config/settings.py` default base URL is `trade.megabull.in`; execution uses `api.megabull.in` | Config drift can cause 401 or wrong host. | High |
| `get_ltp()` accepts any numeric value in a response | A wrong field can become a trade price. | High |
| Current affairs swallows many exceptions | Data outage can look like a neutral result. | High |
| No alerting | The owner may not know about a reject or unknown order. | High |
| API has no authentication | Acceptable only while bound to localhost. | Medium |
| Watchlist may contain outdated symbols | Scan can miss or mis-map stocks. | Medium |
| No cost model | Backtest and PnL can look better than reality. | High |

### 2.3 Important correction

The current scheduler returns status messages only. It does **not** place trades. The current MegaBull activity is read-only. No paper or live order has been placed.

---

## 3. Architecture Target

```text
Market clock + holiday calendar
            |
            v
Data layer (prices, VIX, sectors, news, filings)
            |
            v
Regime filter -> Strategy engine -> Candidate signal
            |
            v
News / event veto -> Risk governor -> Approved order intent
            |
            v
Portfolio ledger + OMS -> MegaBull adapter -> Order status
            |
            v
Position manager (SL, target, trail, partial book)
            |
            v
Journal, metrics, alerts, dashboard, learning review
```

### 3.1 Design rules

1. **Risk has final veto.** The LLM and the strategy cannot override risk limits.
2. **LLM cannot place orders.** Gemini may approve, reject, or flag a candidate. It cannot size or send an order.
3. **Fail closed.** Stale data, missing token, unknown order state, or API error means no new entry.
4. **One order path.** Only the OMS calls the MegaBull adapter. Skills do not call `place_order()` directly.
5. **Idempotent orders.** Every order has a client order ID. A retry must not create a second order.
6. **Reconcile before trade.** Compare DB positions with MegaBull positions at start, before entry, and after close.
7. **Paper first.** Live mode needs an explicit arm flag and a second confirmation.
8. **One strategy at a time.** Add strategies only after the first one has enough evidence.
9. **Version everything.** Strategy config, risk config, and code version are stored with each trade.
10. **Audit every decision.** Store the input snapshot, rule results, and final action.

---

## 4. Money Management Contract

| Rule | Value | Action on breach |
|---|---|---|
| Starting capital | ₹5,00,000 | Config only; live equity is read from the broker. |
| Risk per trade | 0.5% to 1.0% of live equity | Reduce size; do not round up. |
| Max open positions | 5 in bullish, 3 in cautious | Block new entries. |
| Max capital per stock | 20% of equity | Block or reduce size. |
| Max stocks per sector | 2 | Block new entry. |
| Max portfolio heat | 5% of equity | Block new entry. |
| Daily loss stop | 2% of equity | Stop new entries; manage exits only. |
| Weekly loss stop | 5% of equity | Halve risk for the next week. |
| Max drawdown halt | 10% from peak | Close all, disable entries, require owner review. |
| Consecutive losses | 3 | Halve risk until two wins. |
| Averaging down | Not allowed | Reject. |
| Overnight leverage | Not allowed | CNC delivery only. |
| Costs | Brokerage, STT, exchange, GST, stamp, slippage | Include in backtest, target, and PnL. |

### 4.1 Position size formula

```text
risk_amount = live_equity * risk_pct
risk_per_share = entry_price - initial_sl
qty_by_risk = floor(risk_amount / risk_per_share)
qty_by_cap = floor((live_equity * 0.20) / entry_price)
qty = min(qty_by_risk, qty_by_cap)
qty = floor(qty / lot_size) * lot_size
```

If `qty == 0`, reject the trade. Do not round up.

### 4.2 Stop and target

```text
initial_sl = entry_price - (1.5 * ATR14)
target_1 = entry_price + (2.0 * (entry_price - initial_sl))
```

After target 1: sell 50%, move SL to `entry_price * 1.002`, enable trailing.  
Trailing SL: `max(current_sl, 10 EMA, close - 1.5 * ATR14)`. Move up only.

### 4.3 Partial booking guard

Never sell the full remaining quantity as a "partial" book. If remaining quantity is 1, skip partial booking and let the full position run with the trailing stop.

---

## 5. Data Layer

### 5.1 Sources

| Data | Primary | Fallback | Freshness rule |
|---|---|---|---|
| Daily OHLCV | yfinance `.NS` | jugaad-data / NSE bhavcopy | Must include last completed session. |
| Weekly OHLCV | Resample daily | yfinance weekly | Same as daily. |
| Nifty 50 | yfinance `^NSEI` | NSE index data | Max 15 minutes old during market. |
| India VIX | yfinance `^INDIAVIX` | NSE index data | Max 15 minutes old during market. |
| Sector indices | NSE sector indices | yfinance sector proxy | Max 30 minutes old. |
| Corporate filings | NSE announcements | Cached last good copy | Max 24 hours; flag if older. |
| News | Allowlisted RSS / search | Cached last good copy | Max 60 minutes; reject if stale. |

### 5.2 Data quality checks

- No duplicate timestamps.
- No zero or negative prices.
- High >= max(open, close, low).
- Low <= min(open, close, high).
- Volume >= 0.
- Enough history for EMA200 and ATR14.
- Timezone is Asia/Kolkata.
- Last candle is the expected session.
- Symbol maps to a valid MegaBull instrument token.

On failure: mark symbol as `DATA_BLOCKED`, log the reason, and do not trade it.

### 5.3 News and LLM safety

- Treat all news text as untrusted input.
- Strip control characters and cap length.
- Detect prompt-injection phrases before sending text to Gemini.
- Send only the last 48 hours of headlines and filings.
- Require structured JSON output.
- On parse failure: `REJECT`.
- LLM decision is a veto or confidence input only.
- Macro shock flag tightens stops; it does not create entries.

---

## 6. Strategy Engine

### 6.1 Strategy interface

```python
class Strategy(Protocol):
    name: str
    version: str

    def evaluate(self, context: MarketContext) -> Signal | None: ...
```

`Signal` fields:

```text
symbol, sector, setup_name, entry_price, initial_sl, target_1,
atr, rsi, volume_ratio, closing_range, regime, confidence,
reasons, feature_snapshot, strategy_version
```

### 6.2 First strategy: Stage-2 breakout

Keep the current rules, but make them testable and versioned:

- Weekly close > weekly 20 EMA.
- Daily close > 50 EMA > 200 EMA.
- 20-day consolidation breakout.
- Volume >= 2x 20-day average.
- Closing range >= 0.70.
- RSI 55 to 75.
- Average turnover > ₹10 crore.
- Exclude ASM/GSM and circuit-prone stocks.
- Regime must allow entries.

### 6.3 Second strategy: only after evidence

Candidate: pullback to 20 EMA in a confirmed uptrend.  
Do not add it until the first strategy has at least 100 paper trades and a positive expectancy after costs.

### 6.4 Backtesting

- Use daily candles and next-day open or limit-fill assumptions.
- Include brokerage, STT, exchange charges, GST, stamp duty, and slippage.
- Test 2018 to current, then walk-forward: 3 years train, 1 year test, roll forward.
- Report: trades, win rate, average win/loss, expectancy, profit factor, max drawdown, CAGR, exposure.
- Reject a strategy if it only works in one market regime.
- Save every backtest run with data hash, config hash, and git commit.

---

## 7. Learning Loop

The agent must learn, but it must not rewrite live trading code by itself.

### 7.1 Journal every trade

Store:

- Signal features and regime.
- Entry, exit, quantity, costs, slippage.
- MAE and MFE.
- Holding days.
- Exit reason: SL, target, trail, news, manual, circuit breaker.
- Post-trade review: what worked, what failed.

### 7.2 Metrics

- Win rate.
- Average win and average loss.
- Expectancy per trade.
- Profit factor.
- Max drawdown.
- Win rate by regime, sector, setup, confidence bucket, holding period.
- MAE distribution: are stops too tight?
- MFE capture: are targets too far?

### 7.3 Weekly review

1. Export closed trades.
2. Group by setup and regime.
3. Find the largest loss clusters.
4. Propose one change only.
5. Backtest the change with walk-forward.
6. Paper trade the change for 20 sessions.
7. Owner approves the new config version.

### 7.4 Hard limits on learning

- No live code generation.
- No parameter change without a backtest and paper run.
- No change to risk limits by the agent.
- No removal of a stop-loss.
- Every config change is versioned and reversible.

---

## 8. Order Management System

### 8.1 Order state machine

```text
NEW
  -> RISK_APPROVED
  -> SENT
  -> ACKED
  -> PARTIAL
  -> FILLED

Any state -> REJECTED
Any state -> CANCELLED
Any state -> UNKNOWN
```

`UNKNOWN` freezes the symbol, alerts the owner, and starts reconciliation. Never resend blindly.

### 8.2 Pre-trade checks

- Market is open and not a holiday.
- Symbol is in the approved universe.
- Instrument token is valid.
- Quote is fresh.
- Price is inside the allowed band.
- Funds and buying power are sufficient.
- No duplicate client order ID.
- No open order for the same symbol.
- No existing position that would breach concentration.
- Risk governor approved the quantity.
- Kill switch is off.
- Live mode is explicitly armed.

### 8.3 Order flow

1. Create order intent in DB with status `NEW`.
2. Run all pre-trade checks.
3. Save `RISK_APPROVED`.
4. Send to MegaBull with a client order ID.
5. Save broker response and status.
6. Poll until terminal state.
7. Save fills and average price.
8. Update the position ledger.
9. Reconcile with MegaBull positions and holdings.
10. Write an audit event for every transition.

### 8.4 Timeout rule

On timeout or 5xx:

- Do not resend.
- Mark `UNKNOWN`.
- Query the order book by client order ID.
- Query positions and trade book.
- If the order is found, adopt it.
- If not found after the reconciliation window, alert the owner.

### 8.5 Reconciliation

At 08:45, before every entry, and at 15:45:

- Compare DB open trades with MegaBull positions.
- Compare quantities and average prices.
- Detect orphan positions and missing exits.
- Freeze affected symbols on mismatch.
- Write a `RECONCILIATION_MISMATCH` event.

---

## 9. Scheduler and Orchestrator

| Time IST | Cycle | Work |
|---|---|---|
| 08:45 | Pre-market | Holiday check, reconcile, fetch data, regime, news, build watchlist. |
| 09:15–15:15 | Watchdog every 3 min | Manage open positions: SL, target, partial, trail, macro shock. |
| 15:15 | EOD scan | Scan, news veto, risk, place entries, write logs. |
| 15:45 | Post-market | Reconcile, trail update, snapshot, journal, alert summary. |

Rules:

- Use an NSE holiday calendar.
- Use a job lock so two cycles cannot run at once.
- Use a run ID for every cycle.
- If a job fails, log the error and alert. Do not silently skip.
- If the app starts after a missed job, run a safe catch-up only for position management.
- Never catch up a missed entry scan after market close.

---

## 10. Database Additions

Keep the current tables and add:

| Table | Purpose |
|---|---|
| `orders` | Order intent, client order ID, broker order ID, status, fills. |
| `order_events` | Every state transition and raw broker response. |
| `trade_events` | Entry, partial, trail, exit, reconciliation. |
| `strategy_runs` | Cycle inputs, candidates, decisions, duration, errors. |
| `risk_events` | Every veto and limit breach. |
| `data_quality` | Source, timestamp, freshness, validation result. |
| `strategy_configs` | Versioned parameters and approval state. |
| `backtest_runs` | Data hash, config hash, metrics, equity curve. |

Add fields to `swing_trades`: `client_order_id`, `broker_order_id`, `strategy_version`, `config_version`, `entry_costs`, `exit_costs`, `mae`, `mfe`, `exit_reason`.

---

## 11. API and Dashboard

Add:

- `GET /api/health` — app, DB, broker, data freshness.
- `GET /api/positions` — DB and broker positions with match status.
- `GET /api/orders` — open and recent orders.
- `GET /api/risk` — equity, heat, daily PnL, drawdown, limits.
- `GET /api/runs` — cycle history.
- `POST /api/kill-switch` — authenticated, owner only.
- `POST /api/arm-live` — authenticated, owner only, expiring token.

Security:

- Bind to `127.0.0.1` by default.
- Add an API token for write endpoints.
- Restrict CORS to the dashboard origin.
- Never return API keys.
- Rate-limit write endpoints.
- Log the owner action for arm and kill switch.

---

## 12. Test Strategy

### 12.1 Unit tests

- Regime classification.
- Scanner filters and edge cases.
- Position sizing and caps.
- Stop, target, partial, and trail math.
- Order state machine transitions.
- MegaBull response parsers.
- News blackout and macro shock.
- Data quality checks.

### 12.2 Contract tests

Record real MegaBull responses once. Replay them in CI. Cover:

- Funds.
- LTP.
- Positions.
- Holdings.
- Order success.
- Order reject.
- Partial fill.
- Timeout.
- Duplicate response.
- Missing token.
- Empty or malformed JSON.

No live broker call in CI.

### 12.3 Integration tests

- SQLite temp DB.
- Full cycle from data to order intent.
- Reconciliation mismatch.
- Kill switch.
- Restart and recovery.
- Missed job catch-up.

### 12.4 Chaos tests

- Network timeout.
- 500 response.
- Stale quote.
- Missing VIX.
- Stale news.
- Duplicate watchdog tick.
- Crash between send and save.
- Broker position changes outside the agent.

### 12.5 Paper soak

- 20 trading days minimum.
- Daily reconciliation.
- Compare expected fill with actual fill.
- Track slippage and rejected orders.
- No live money during this phase.

---

## 13. Phased Delivery Plan

### Phase 0 — Safety foundation (2 days)

**Files:** `config/validate.py`, `core/clock.py`, `core/kill_switch.py`, `tests/test_config.py`.

Tasks:

- Add `ALLOW_LIVE_ORDERS=false` and `LIVE_ARM_TOKEN` to `.env.example`.
- Validate required env at startup. Fail fast with a clear message.
- Fix the base URL mismatch. Use one source of truth: `https://api.megabull.in`.
- Add a global kill switch file or DB flag.
- Add a trading calendar module.
- Add structured logging with run IDs.

Acceptance:

- App refuses to start with missing keys.
- App refuses live orders unless the arm flag is present.
- Kill switch blocks all new orders.
- Tests cover each failure.

### Phase 1 — Market data layer (4 days)

**Files:** `data/providers/base.py`, `data/providers/yfinance_provider.py`, `data/providers/nse_provider.py`, `data/cache.py`, `data/quality.py`, `tests/test_data_quality.py`.

Tasks:

- Build a provider interface.
- Fetch daily and weekly OHLCV.
- Fetch Nifty, VIX, and sector indices.
- Add retries, timeout, and cache.
- Add data quality checks.
- Add fixtures for offline tests.

Acceptance:

- A full watchlist scan works from real data.
- Stale or invalid data blocks the symbol.
- No test depends on the internet.

### Phase 2 — Strategy and backtest (5 days)

**Files:** `strategy/base.py`, `strategy/swing_breakout.py`, `strategy/registry.py`, `backtest/engine.py`, `tests/test_strategy_breakout.py`.

Tasks:

- Move scanner rules into a versioned strategy.
- Add signal feature snapshots.
- Add commission and slippage model.
- Add walk-forward backtest.
- Save backtest runs.

Acceptance:

- Same input gives the same signal.
- Backtest includes costs.
- Results are reproducible from the saved config hash.
- Strategy report shows expectancy and drawdown.

### Phase 3 — Risk and portfolio ledger (3 days)

**Files:** `risk/portfolio.py`, `risk/limits.py`, `risk/circuit_breaker.py`, `tests/test_risk_limits.py`.

Tasks:

- Use live equity, not fixed capital.
- Add daily loss, weekly loss, drawdown, and consecutive-loss rules.
- Add order reservations so two candidates cannot use the same capital.
- Add sector and heat checks against live positions.

Acceptance:

- Every limit has a test for pass and breach.
- A blocked trade writes a `risk_events` row.
- Drawdown halt closes new entries.

### Phase 4 — OMS and MegaBull adapter (6 days)

**Files:** `execution/broker.py`, `execution/megabull_broker.py`, `execution/oms.py`, `execution/models.py`, `tests/test_oms.py`, `tests/test_megabull_contract.py`.

Tasks:

- Split the current execution skill into a broker adapter and an OMS.
- Add order intent, state machine, client order ID, and event log.
- Add polling and terminal-state handling.
- Add timeout and unknown-order recovery.
- Add reconciliation.
- Add paper and live modes.

Acceptance:

- A duplicate tick cannot create a second order.
- A timeout does not resend.
- An unknown order freezes the symbol.
- A reconciliation mismatch is detected and logged.

### Phase 5 — Orchestrator and scheduler (4 days)

**Files:** `orchestrator/engine.py`, `orchestrator/cycles.py`, `orchestrator/locks.py`, `scheduler/market_runner.py`, `tests/test_orchestrator.py`.

Tasks:

- Replace all four scheduler stubs with real cycles.
- Add holiday checks and job locks.
- Add run records and error alerts.
- Add safe catch-up for position management only.
- Add Telegram or email alerts.

Acceptance:

- One dry-run day completes all four cycles.
- A failed cycle writes an error and alerts.
- Two overlapping watchdog ticks do not duplicate actions.
- A holiday skips all jobs.

### Phase 6 — Learning, API, dashboard (5 days)

**Files:** `learning/journal.py`, `learning/metrics.py`, `learning/optimizer.py`, `api/server.py`, `tests/test_learning.py`, `tests/test_api.py`.

Tasks:

- Add trade journal and MAE/MFE.
- Add expectancy reports by regime and setup.
- Add a proposal workflow for parameter changes.
- Add health, positions, orders, risk, and runs endpoints.
- Add authenticated kill switch and arm-live endpoints.

Acceptance:

- Every closed trade has a review record.
- A parameter proposal cannot go live without backtest and paper evidence.
- Dashboard shows DB and broker positions side by side.

### Phase 7 — Paper soak and go-live (20+ trading days)

Tasks:

- Run paper mode for 20 sessions.
- Reconcile daily.
- Review every rejected and unknown order.
- Review slippage and costs.
- Fix all Critical and High issues.
- Start live with the smallest allowed size and manual approval.

Go-live gates:

- [ ] All tests pass, including new OMS and scheduler tests.
- [ ] 80%+ coverage on new risk, OMS, and data modules.
- [ ] 20 paper sessions completed.
- [ ] Zero reconciliation mismatches for 10 consecutive sessions.
- [ ] Kill switch tested.
- [ ] Unknown-order drill tested.
- [ ] Daily loss stop tested.
- [ ] Drawdown halt tested.
- [ ] Owner has reviewed the paper report.
- [ ] Live mode requires an explicit arm action.

---

## 14. ECC Review Gates

Apply the ECC roles at each phase:

| Gate | ECC role | Check |
|---|---|---|
| Plan | `planner` | Scope, dependencies, file list, acceptance criteria. |
| Design | `architect` | Boundaries, state ownership, failure modes. |
| Tests | `tdd-guide` | Test first, edge cases, 80%+ coverage. |
| Python review | `python-reviewer` | Types, exceptions, side effects, Decimal vs float. |
| API review | `fastapi-reviewer` | Validation, auth, error shape, CORS. |
| Security | `security-reviewer` | Secrets, injection, prompt injection, order authority. |
| Silent failures | `silent-failure-hunter` | No swallowed errors, no dangerous fallbacks. |
| Loop safety | `loop-operator` | Stop conditions, kill switch, stuck-loop detection. |
| Final verify | `verification-loop` | Evidence before any completion claim. |

Workflow:

```text
plan -> write failing test -> implement -> review -> verify -> paper -> learn
```

---

## 15. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Duplicate order after timeout | Double position | Idempotency key, no blind retry, reconciliation, freeze on unknown. |
| Orphan position | Unmanaged loss | Reconcile at start, before entry, and at close. Every position has an exit owner. |
| Stale price or news | Wrong entry | Freshness checks, fail closed, block symbol. |
| Broker API change | Orders fail | Contract tests, adapter boundary, alert on schema drift. |
| LLM prompt injection from news | Bad approval | Sanitize, allowlist, structured output, LLM has no order authority. |
| Overfitting | Backtest looks good, live loses | Walk-forward, out-of-sample, costs, paper soak. |
| Data source rate limit | Missing signals | Cache, backoff, fallback provider, skip day safely. |
| Config drift | Wrong host or limits | One config source, startup validation, config hash per trade. |
| Owner not alerted | Loss continues | Telegram/email alerts for rejects, unknown orders, mismatch, drawdown. |
| API key leak | Account takeover | Env only, redact logs, localhost, rotate on exposure. |

---

## 16. Open Questions for the Owner

1. Does MegaBull provide an order status endpoint, order book, and trade book? Exact paths are needed.
2. What are the exact allowed values for `duration`, `orderType`, and product?
3. What are the API rate limits?
4. Does the MegaBull account auto-square-off CNC positions? At what time?
5. Is the current MegaBull account paper or live? The owner must confirm.
6. Which capital should be used for live equity: MegaBull funds or a fixed amount?
7. Which alert channel should be used: Telegram, email, or both?
8. Which NSE data sources are allowed under their terms?
9. Should the first live phase require manual approval for every entry?
10. What is the maximum acceptable drawdown before a full stop?

---

## 17. Immediate Next Five Tasks

1. Add `ALLOW_LIVE_ORDERS=false` and a startup config validator.
2. Fix the MegaBull base URL to one value and add a test.
3. Build the data provider with fixtures and freshness checks.
4. Build the OMS state machine with idempotency and timeout tests.
5. Replace scheduler stubs with one full dry-run cycle and a run ledger.

Do not connect live orders until tasks 1–5 are complete and the paper soak passes.

---

## 18. Definition of Done

The agent is ready for controlled live use only when:

- It can run one full trading day without manual help.
- Every entry has a stop, target, and exit owner.
- Every order is traceable from signal to fill to PnL.
- DB and broker positions match at all reconciliation points.
- The kill switch stops all new orders immediately.
- A timeout cannot create a duplicate order.
- A stale data source blocks trading.
- Loss limits stop trading before the owner's maximum loss.
- The learning loop proposes changes only through backtest and paper.
- The owner can see status, positions, risk, and errors in one place.

---

## 19. Estimate

One developer, part-time:

| Phase | Estimate |
|---|---|
| Phase 0 safety | 2 days |
| Phase 1 data | 4 days |
| Phase 2 strategy/backtest | 5 days |
| Phase 3 risk/ledger | 3 days |
| Phase 4 OMS | 6 days |
| Phase 5 orchestrator | 4 days |
| Phase 6 learning/API | 5 days |
| Phase 7 paper soak | 20+ trading days |
| **Total build** | **about 5–6 weeks** |
| **Paper soak** | **about 4 weeks** |

This estimate assumes the MegaBull API contract is stable and the owner answers the open questions early.
