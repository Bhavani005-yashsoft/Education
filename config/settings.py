"""
Trading Configuration Settings
Centralized configuration for the Autonomous Indian Equity Swing Trading Agent.
"""

# Capital & Risk Management
CAPITAL = 500000  # ₹5,00,000 total capital
MAX_RISK_PER_TRADE = 0.01  # 1% max risk per trade
MAX_OPEN_POSITIONS = 5  # Maximum concurrent open positions
MAX_CAPITAL_PER_STOCK = 0.20  # 20% max capital per single stock
MAX_STOCKS_PER_SECTOR = 2  # Max 2 open stocks from same sector
MAX_PORTFOLIO_HEAT = 0.05  # 5% total portfolio heat (sum of risk across all open trades)
DAILY_LOSS_LIMIT_PCT = 0.02  # 2% daily loss stop
WEEKLY_LOSS_LIMIT_PCT = 0.05  # 5% weekly loss stop
MAX_DRAWDOWN_PCT = 0.10  # 10% max drawdown halt
CONSECUTIVE_LOSS_LIMIT = 3  # halve risk after 3 consecutive losses

# Stop Loss & Target Multipliers
ATR_SL_MULTIPLIER = 1.5  # Stop Loss = Entry - (1.5 * ATR)
TARGET_RR_MULTIPLIER = 2.0  # Target = Entry + (2.0 * Risk) for 1:2 RR

# Technical Indicator Parameters
EMA_SHORT = 20
EMA_MEDIUM = 50
EMA_LONG = 200
EMA_TRAILING = 10
ATR_PERIOD = 14
RSI_PERIOD = 14
VOLUME_LOOKBACK = 20
CONSOLIDATION_LOOKBACK = 20

# Volume & Breakout Criteria
MIN_AVG_TURNOVER_CRORE = 10  # Minimum 20-day avg daily turnover ₹10 Cr
VOLUME_SURGE_MULTIPLIER = 2.0  # Today volume >= 2.0 * 20-day avg volume
MIN_CLOSING_RANGE = 0.70  # (Close - Low) / (High - Low) >= 0.70

# RSI Momentum Guardrail
RSI_MIN = 55
RSI_MAX = 75

# Market Regime Thresholds
VIX_BULLISH_MAX = 16
VIX_CAUTIOUS_MAX = 20
VIX_BEARISH_MIN = 20

# Earnings Blackout
EARNINGS_BLACKOUT_DAYS = 3  # No new entries if earnings within 3 trading days

# Trailing Stop Parameters
TRAILING_SL_BUFFER = 0.002  # 0.2% buffer for breakeven SL
PARTIAL_BOOK_PCT = 0.50  # Book 50% at 1:2 target

# Timezone
MARKET_TIMEZONE = "Asia/Kolkata"
MARKET_OPEN = "09:15"
MARKET_CLOSE = "15:30"
PRE_MARKET_TIME = "08:45"
EOD_SCAN_TIME = "15:15"
POST_MARKET_TIME = "15:45"

# API & External
MEGABULL_BASE_URL = "https://api.megabull.in"
NSE_BASE_URL = "https://www.nseindia.com"
