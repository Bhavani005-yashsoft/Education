# **AUTONOMOUS INDIAN EQUITY SWING TRADING AGENT (NSE/BSE) — MASTER SPECIFICATION**

# **1\. PROJECT OVERVIEW & OBJECTIVE**

Build an autonomous, institutional-grade ("Big Bull" mindset) AI Swing Trading Agent for Indian equities (NSE/BSE) that executes paper trades via the MegaBull REST API (https\://trade.megabull.in).

* **Holding Horizon:** 2 days to 6 weeks (Product Type: CNC / Delivery).  
* **Architecture Philosophy:** Hybrid Multi-Agent System combining Deterministic Quant Math (Zero hallucination), Real-Time Market & Current Affairs Intelligence (LLM \+ News/NSE Filings), and Hardcoded Risk Guardrails (Veto power).  
* **Development Harness:** Built using ECC (Everything Claude Code / OpenCode) workflows (`/ecc:plan`, modular skills, strict TDD, and automated hooks).

# **2\. RECOMMENDED OPEN-SOURCE GIT REPOSITORIES & PYTHON STACK**

Leverage proven libraries and reference architectures rather than reinventing core financial primitives:

| Layer | Library / GitHub Repo | Purpose |
| :---- | :---- | :---- |
| Indian Market Data | jugaad-data (https\://github.com/jugaad-py/jugaad-data) & nsepython (https\://github.com/aeron7/nsepython) | Fetch live NSE quotes, delivery %, FII/DII activity, corporate announcements, and index data. |
| Historical & Multi-TF OHLCV | yfinance (https\://github.com/ranaroussi/yfinance) | Reliable Daily/Weekly historical candles for .NS tickers (EMA, ATR, Volume ratios). |
| Technical Indicators | pandas-ta (https\://github.com/twopirllc/pandas-ta) | Fast vectorized calculation of EMA (20/50/200), ATR (14), RSI (14), and Bollinger/VCP squeeze. |
| Backtesting & Validation | VectorBT (https\://github.com/polakowo/vectorbt) or Backtesting.py | Walk-forward validation of swing rules before live paper deployment. |
| Real-Time News & Current Affairs | feedparser \+ GoogleNews / Tavily API / NSE Corporate Filings RSS | Real-time Indian market news, RBI policy updates, sector catalysts, and earnings calendar. |
| LLM Reasoning Engine | google-genai (Gemini 2.5 Flash / Pro) | Structured JSON sentiment scoring, corporate filing analysis, and trade thesis generation. |
| Scheduler & Backend | FastAPI \+ APScheduler \+ MySQL (SQLAlchemy) | REST API for monitoring dashboard, cron jobs for market hours, and persistent state. |

# **3\. SYSTEM ARCHITECTURE & FOLDER STRUCTURE**

Modular directory structure ensuring broker adapters can be transitioned seamlessly from MegaBull to Zerodha Kite or Dhan without mutating core trading business logic:

* `ai-swing-agent/`  
  * `AGENT_BLUEPRINT.md` — Master architectural specification  
  * `.env` — MEGABULL\_API\_KEY, GEMINI\_API\_KEY, MYSQL\_URI, TELEGRAM\_BOT\_TOKEN  
  * `requirements.txt`  
  * `config/`  
    * `settings.py` — Capital (₹5,00,000), Max Risk (1%), Max Open Positions (5)  
    * `watchlist.py` — Nifty 200 / Nifty 500 liquid stock universe  
  * `skills/` — Core Modular Agent Skills  
    * `__init__.py`  
    * `market_regime_skill.py` — Skill 1: Nifty 50, Sector Rotation & India VIX Filter  
    * `scanner_skill.py` — Skill 2: Multi-Timeframe Price Action & Volume Breakout  
    * `current_affairs_skill.py` — Skill 3: Real-Time News, NSE Filings & Earnings Guardrail  
    * `risk_governor_skill.py` — Skill 4: ATR Stop-Loss, Position Sizing & Heat Veto  
    * `execution_skill.py` — Skill 5: MegaBull API Bridge, Partial Booking & Trailing SL  
  * `database/`  
    * `models.py` — SQLAlchemy models: SwingTrade, AgentLog, DailySnapshot  
    * `db.py` — Connection pool and CRUD helpers  
  * `api/`  
    * `server.py` — FastAPI endpoints for React/Next.js live dashboard  
  * `scheduler/`  
    * `market_runner.py` — APScheduler jobs synced to IST (09:00 AM \- 03:30 PM)  
  * `tests/` — Pytest suite (TDD enforced via ECC)  
    * `test_risk_governor.py`  
    * `test_scanner.py`  
    * `test_execution_mock.py`  
  * `main.py` — Application entrypoint

# **4\. DETAILED AGENT SKILLS SPECIFICATION**

## **SKILL 1: market\_regime\_skill.py (Macro & Sector Rotation Radar)**

* **Objective:** Prevent buying breakouts during a broader market crash or high-volatility bear regime.  
* **Inputs:** Nifty 50 OHLCV, India VIX, NSE Sectoral Indices (NIFTY IT, NIFTY PHARMA, NIFTY AUTO, NIFTY PSU BANK, NIFTY DEFENCE).  
* **Logic:**  
  * **Bullish Regime:** Nifty 50 Close \> 20 EMA \> 50 EMA AND India VIX \< 16 \-\> `max_risk = 1.0%`, `max_trades = 5`.  
  * **Cautious / Sideways Regime:** Nifty 50 between 20 EMA and 50 EMA OR VIX between 16–20 \-\> `max_risk = 0.5%`, `max_trades = 3` (Only top 2 strongest sectors allowed).  
  * **Bearish / Defensive Regime:** Nifty 50 Close \< 50 EMA OR VIX \> 20 \-\> `NEW_ENTRIES = BLOCKED` (Manage existing positions only).

## **SKILL 2: scanner\_skill.py (Multi-Timeframe Technical & Price Action Engine)**

* **Objective:** Filter 500+ NSE stocks down to 3–5 high-probability institutional setups.  
* **Hard Filters (Must Pass All):**  
  * **Liquidity & Surveillance:** Average 20-day daily turnover \> ₹10 Crore; exclude ASM/GSM stage stocks and stocks hitting frequent 2%/5% circuits.  
  * **Higher Timeframe Alignment:** Weekly Close \> Weekly 20 EMA.  
  * **Daily Trend Structure:** Daily Close \> 50 EMA \> 200 EMA (Stage 2 Uptrend).  
  * **Breakout & Volume Confirmation:** Price breaking above 20-day consolidation high (Darvas Box / VCP) with Today Volume \>= 2.0 \* 20-Day Avg Volume and strong closing range `(Close - Low) / (High - Low) >= 0.70` (reject upper-wick fakeouts).  
  * **Momentum Guardrail:** 55 \<= RSI(14) \<= 75 (Strong momentum, not overextended).

## **SKILL 3: current\_affairs\_skill.py (Real-Time News, Macro & Event Guardrail)**

* **Objective:** Ensure the agent reacts to live current affairs, earnings, RBI policy, geopolitical shocks, and corporate actions just like a seasoned human trader.  
* **Data Sources:**  
  * NSE Corporate Announcements API (`nsepython`) for board meetings, earnings dates, order wins, splits, and dividends.  
  * Real-time Indian financial news feeds (Moneycontrol, Economic Times, LiveMint RSS / Search API) for stock-specific and macro news.  
* **Guardrail Rules:**  
  * **Earnings Blackout:** Reject any new entry if quarterly results (Q1-Q4) are scheduled within the next 3 trading days.  
  * **LLM Catalyst & Risk Synthesis (Gemini):** Feed last 48 hours of headlines \+ NSE filings into Gemini with structured JSON output:  
    * `catalyst_type`: `"EARNINGS_BEAT"` \| `"ORDER_WIN"` \| `"SECTOR_TAILWIND"` \| `"MACRO_SHOCK"` \| `"REGULATORY_RISK"` \| `"NEUTRAL"`  
    * `sentiment_score`: \-10 to \+10  
    * `decision`: `"APPROVE"` or `"REJECT"`  
    * `thesis`: 2-sentence institutional rationale saved to `agent_logs`.  
  * **Macro Shock Override:** If breaking news indicates war escalation, emergency RBI rate hike, or index circuit halt, immediately tighten all active trailing stop-losses to 1x ATR.

## **SKILL 4: risk\_governor\_skill.py (Deterministic Capital Protection — Veto Power)**

* **Objective:** Hardcoded mathematical rules that the LLM cannot override.  
* **Formulas:**  
  * **Initial Stop-Loss:** \$SL \= \\text{Entry Price} \- (1.5 \\times ATR\_{14})\$  
  * **Initial Target:** \$\\text{Target}\_1 \= \\text{Entry Price} \+ (2.0 \\times (\\text{Entry Price} \- SL))\$ (1:2 Risk-Reward)  
  * **Position Size:** \$\\text{Qty} \= \\lfloor \\frac{\\text{Total Capital} \\times \\text{Risk}%}{\\text{Entry Price} \- SL} \\rfloor\$  
* **Concentration Caps:**  
  * Max capital per single stock \<= 20% of total portfolio.  
  * Max 2 open stocks from the same sector (Correlation control).  
  * Total Portfolio Heat (sum of risk across all open trades) \<= 5% of total capital.

## **SKILL 5: execution\_skill.py (MegaBull API Bridge & Active Trade Lifecycle)**

* **Objective:** Execute orders on trade.megabull.in and actively manage multi-day trades.  
* **Broker Interface Methods:**  
  * `get_ltp(symbol)` \-\> Fetch live price from MegaBull quote endpoint.  
  * `place_order(symbol, qty, side, product="CNC", order_type="LIMIT", price=None)`  
  * `get_positions()` & `get_funds()`  
* **Active Trade Management (Big Bull Trailing Protocol):**  
  * **Stop-Loss Execution:** If LTP \<= `current_sl`, immediately fire MARKET SELL for 100% remaining qty.  
  * **Partial Profit Booking (at 1:2 RR):** When LTP \>= `Target_1` and `partial_booked == False`:  
    * Sell 50% quantity to lock in guaranteed profit.  
    * Move `current_sl` to Entry Price \+ 0.2% (Breakeven \+ brokerage buffer).  
    * Set `trailing_mode = True`.  
  * **Trend Riding (Remaining 50%):** Trail `current_sl` daily below the 10-Day EMA (or Close \- 1.5 \* ATR, whichever is higher) until stopped out in profit.

# **5\. END-TO-END DAILY AUTOMATION WORKFLOW (IST TIMEZONE)**

| Time Window (IST) | Operational Stage | Primary Subroutines & Action Items |
| :---- | :---- | :---- |
| **08:45 AM** | Pre-Market Macro & Current Affairs | Fetch overnight global cues (US markets, Crude, USD/INR) & breaking Indian news; run `market_regime_skill` on Nifty 50 & India VIX; reconcile database positions with MegaBull API holdings. |
| **09:15 AM – 03:15 PM** | Live Watchdog Loop (Every 3 Min) | Fetch live LTP for all OPEN trades in MySQL; trigger immediate exit if Stop-Loss breached; book 50% partial profit and move SL to breakeven if 1:2 Target hit; monitor breaking news alerts for held tickers. |
| **03:15 PM** | EOD Swing Breakout Scan & Execution | Run `scanner_skill` across liquid NSE universe (confirms daily candle close); validate top candidates with `current_affairs_skill`; compute allocation in `risk_governor_skill`; execute CNC BUY orders via MegaBull API; send Telegram summary alert. |
| **03:45 PM** | Post-Market EOD Trail & Journaling | Update trailing stop-loss values using daily closing 10 EMA for trades with `trailing_mode=True`; append equity curve snapshot into `DailySnapshot` table. |

# **6\. DATABASE SCHEMA (MYSQL)**

| Table Name | Column Name | Data Type | Attributes / Constraints | Description |
| :---- | :---- | :---- | :---- | :---- |
| `swing_trades` | `id` | INT | PRIMARY KEY, AUTO\_INCREMENT | Unique trade identifier |
|  | `symbol` | VARCHAR(32) | NOT NULL | NSE/BSE equity ticker symbol |
|  | `sector` | VARCHAR(64) | NOT NULL | Benchmark sector classification |
|  | `status` | ENUM('OPEN', 'CLOSED') | NOT NULL, DEFAULT 'OPEN' | Trade lifecycle status |
|  | `initial_qty` | INT | NOT NULL | Initial allocated position quantity |
|  | `remaining_qty` | INT | NOT NULL | Open quantity following partial booking |
|  | `entry_price` | DECIMAL(10, 2\) | NOT NULL | Executed average buy price |
|  | `current_sl` | DECIMAL(10, 2\) | NOT NULL | Active absolute stop-loss price |
|  | `target_1` | DECIMAL(10, 2\) | NOT NULL | Calculated 1:2 initial profit target |
|  | `partial_booked` | BOOLEAN | NOT NULL, DEFAULT FALSE | State flag for initial profit take |
|  | `trailing_mode` | BOOLEAN | NOT NULL, DEFAULT FALSE | State flag for active EMA trailing |
|  | `realized_pnl` | DECIMAL(12, 2\) | DEFAULT 0.00 | Realized profit or loss in INR |
|  | `entry_reason` | TEXT | NULL | Synthesis thesis and technical setup rationale |
|  | `opened_at` | DATETIME | NOT NULL | Position initiation timestamp |
|  | `closed_at` | DATETIME | NULL | Position termination timestamp |
| `agent_logs` | `id` | INT | PRIMARY KEY, AUTO\_INCREMENT | Unique log entry identifier |
|  | `timestamp` | DATETIME | NOT NULL | Operational cycle execution timestamp |
|  | `cycle` | VARCHAR(32) | NOT NULL | Lifecycle stage (PRE\_MARKET, WATCHDOG, EOD\_SCAN) |
|  | `symbol` | VARCHAR(32) | NULL | Targeted ticker symbol |
|  | `decision` | VARCHAR(32) | NOT NULL | BUY, REJECT, SL\_EXIT, PARTIAL\_BOOK, TRAIL\_UPDATE |
|  | `confidence` | INT | NULL | Score metrics (1–10) |
|  | `reasoning` | TEXT | NULL | Full decision breakdown or LLM JSON payload |
| `daily_snapshots` | `date` | DATE | PRIMARY KEY | End-of-day record date |
|  | `total_capital` | DECIMAL(14, 2\) | NOT NULL | Aggregate portfolio equity valuation |
|  | `deployed_capital` | DECIMAL(14, 2\) | NOT NULL | Total capital tied up in active open trades |
|  | `realized_pnl` | DECIMAL(12, 2\) | NOT NULL | Closed trade PnL for the current session |
|  | `unrealized_pnl` | DECIMAL(12, 2\) | NOT NULL | Open mark-to-market position balance |
|  | `market_regime` | VARCHAR(32) | NOT NULL | Bullish, Cautious, or Defensive classification |

# **7\. ECC AGENT EXECUTION INSTRUCTIONS (HOW TO BUILD THIS)**

When executing this blueprint inside OpenCode / Claude Code with ECC enabled:

* **Phase 1 (Scaffold & DB):** Run `/ecc:plan` to initialize the project structure, `requirements.txt`, MySQL models, and `.env.example`.  
* **Phase 2 (TDD Core Skills):** Build `risk_governor_skill.py` and `scanner_skill.py` first using `tdd-workflow`. Write unit tests verifying 1% risk sizing, ATR SL math, and fakeout wick rejection before wiring APIs.  
* **Phase 3 (Live Data & Gemini Integration):** Implement `current_affairs_skill.py` combining `nsepython` corporate announcements, live news RSS/search, and Gemini structured JSON analysis.  
* **Phase 4 (MegaBull Bridge & Scheduler):** Wire `execution_skill.py` using MegaBull's official REST endpoints, attach `APScheduler` in `market_runner.py`, and expose `/api/trades`, `/api/logs`, and `/api/stats` via FastAPI for the React monitoring UI.

