# Plan: Phase 1 - Project Scaffold & Database Layer

**Source PRD**: AGENT_BLUEPRINT.md
**Selected Milestone**: Phase 1 (Scaffold & DB)
**Complexity**: Medium

## Summary
Initialize the complete modular folder structure for the autonomous Indian equity swing trading agent, create all configuration files, requirements, environment templates, and implement the SQLAlchemy database models with CRUD helpers as specified in the blueprint.

## Patterns to Mirror
| Category | Source | Pattern |
|---|---|---|
| Project Structure | AGENT_BLUEPRINT.md:29-54 | Modular directory layout with config/, skills/, database/, api/, scheduler/, tests/ |
| Database Models | AGENT_BLUEPRINT.md:129-159 | SQLAlchemy models matching exact schema: swing_trades, agent_logs, daily_snapshots |
| Configuration | AGENT_BLUEPRINT.md:33-35 | Settings with capital, risk limits, max positions; watchlist with Nifty 200/500 stocks |
| Naming | AGENT_BLUEPRINT.md | Snake_case for files, PascalCase for classes, UPPER_SNAKE for constants |

## Files to Change
| File | Action | Why |
|---|---|---|
| `requirements.txt` | CREATE | All dependencies: jugaad-data, nsepython, yfinance, pandas-ta, google-genai, fastapi, uvicorn, apscheduler, sqlalchemy, pymysql, feedparser, pytest |
| `.env.example` | CREATE | Template for MEGABULL_API_KEY, GEMINI_API_KEY, MYSQL_URI, TELEGRAM_BOT_TOKEN |
| `config/settings.py` | CREATE | Capital (₹5,00,000), Max Risk (1%), Max Open Positions (5), other trading params |
| `config/watchlist.py` | CREATE | Top 50 liquid NSE stocks from Nifty 200/500 universe |
| `database/models.py` | CREATE | SQLAlchemy models: SwingTrade, AgentLog, DailySnapshot per schema |
| `database/db.py` | CREATE | Connection pool, session management, CRUD helpers |
| `database/__init__.py` | CREATE | Package init |
| `config/__init__.py` | CREATE | Package init |
| `skills/__init__.py` | CREATE | Package init |
| `api/__init__.py` | CREATE | Package init |
| `scheduler/__init__.py` | CREATE | Package init |
| `tests/__init__.py` | CREATE | Package init |
| `main.py` | CREATE | Application entrypoint stub |

## Tasks

### Task 1: Create Folder Structure & Init Files
- **Action**: Create all directories (config/, skills/, database/, api/, scheduler/, tests/) and their `__init__.py` files
- **Mirror**: AGENT_BLUEPRINT.md lines 29-54
- **Validate**: `find . -type d -name "config" -o -name "skills" -o -name "database" -o -name "api" -o -name "scheduler" -o -name "tests"`

### Task 2: Create requirements.txt
- **Action**: Write all dependencies with appropriate versions
- **Mirror**: AGENT_BLUEPRINT.md lines 15-24 (library table)
- **Validate**: `cat requirements.txt` and verify all 12+ libraries present

### Task 3: Create .env.example
- **Action**: Template with MEGABULL_API_KEY, GEMINI_API_KEY, MYSQL_URI, TELEGRAM_BOT_TOKEN
- **Mirror**: AGENT_BLUEPRINT.md line 31
- **Validate**: `cat .env.example`

### Task 4: Create config/settings.py
- **Action**: Define all trading parameters: CAPITAL=500000, MAX_RISK_PER_TRADE=0.01, MAX_OPEN_POSITIONS=5, etc.
- **Mirror**: AGENT_BLUEPRINT.md line 34
- **Validate**: `python -c "from config.settings import *; print(CAPITAL, MAX_RISK_PER_TRADE)"`

### Task 5: Create config/watchlist.py
- **Action**: Define WATCHLIST with top 50 liquid NSE stocks (Nifty 200/500)
- **Mirror**: AGENT_BLUEPRINT.md line 35
- **Validate**: `python -c "from config.watchlist import WATCHLIST; print(len(WATCHLIST), WATCHLIST[:5])"`

### Task 6: Create database/models.py
- **Action**: Implement SwingTrade, AgentLog, DailySnapshot SQLAlchemy models matching exact schema
- **Mirror**: AGENT_BLUEPRINT.md lines 129-159 (complete schema tables)
- **Validate**: `python -c "from database.models import SwingTrade, AgentLog, DailySnapshot; print('Models OK')"`

### Task 7: Create database/db.py
- **Action**: Connection pool, session factory, CRUD helpers (create, read, update, delete for all models)
- **Mirror**: AGENT_BLUEPRINT.md line 45
- **Validate**: `python -c "from database.db import get_session, init_db; print('DB helpers OK')"`

### Task 8: Create main.py entrypoint
- **Action**: Basic FastAPI app initialization stub
- **Mirror**: AGENT_BLUEPRINT.md line 54
- **Validate**: `python -c "import main; print('Main OK')"`

## Validation
```bash
# Verify structure
find . -type f -name "*.py" | head -20
# Verify imports work
python -c "
from config.settings import CAPITAL, MAX_RISK_PER_TRADE, MAX_OPEN_POSITIONS
from config.watchlist import WATCHLIST
from database.models import SwingTrade, AgentLog, DailySnapshot
from database.db import get_session, init_db
print('All imports successful')
print(f'Capital: {CAPITAL}, Max Risk: {MAX_RISK_PER_TRADE}, Max Positions: {MAX_OPEN_POSITIONS}')
print(f'Watchlist size: {len(WATCHLIST)}')
"
```

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| MySQL connection issues | Medium | Use SQLAlchemy with pymysql, provide clear connection string format in .env.example |
| Missing dependencies | Low | Pin versions in requirements.txt, test imports after install |
| Schema mismatch | Low | Follow AGENT_BLUEPRINT.md schema exactly, verify column types and constraints |

## Acceptance
- [ ] All folder structure created with __init__.py files
- [ ] requirements.txt contains all 12+ required libraries
- [ ] .env.example has all 4 required environment variables
- [ ] config/settings.py defines all trading parameters
- [ ] config/watchlist.py has 50 NSE stock symbols
- [ ] database/models.py implements 3 models matching exact schema
- [ ] database/db.py has connection pool and CRUD helpers
- [ ] All imports work without errors
- [ ] Validation commands pass