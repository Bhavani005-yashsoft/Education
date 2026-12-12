"""
NSE Watchlist - Top 50 Liquid Stocks from Nifty 200/500 Universe
These are highly liquid stocks suitable for swing trading with CNC/delivery.
Format: (SYMBOL, SECTOR)
"""

WATCHLIST = [
    # Large Cap - Banking & Financial Services
    ("HDFCBANK", "BANKING"),
    ("ICICIBANK", "BANKING"),
    ("KOTAKBANK", "BANKING"),
    ("AXISBANK", "BANKING"),
    ("SBIN", "BANKING"),
    ("BAJFINANCE", "FINANCIAL_SERVICES"),
    ("BAJAJFINSV", "FINANCIAL_SERVICES"),
    ("HDFCLIFE", "INSURANCE"),
    ("SBILIFE", "INSURANCE"),
    ("ICICIPRULI", "INSURANCE"),

    # Large Cap - IT & Technology
    ("TCS", "IT"),
    ("INFY", "IT"),
    ("HCLTECH", "IT"),
    ("WIPRO", "IT"),
    ("TECHM", "IT"),
    ("LTIM", "IT"),

    # Large Cap - Consumer & FMCG
    ("HINDUNILVR", "FMCG"),
    ("ITC", "FMCG"),
    ("NESTLEIND", "FMCG"),
    ("BRITANNIA", "FMCG"),
    ("TATACONSUM", "FMCG"),
    ("DABUR", "FMCG"),
    ("GODREJCP", "FMCG"),
    ("MARICO", "FMCG"),

    # Large Cap - Auto & Auto Ancillaries
    ("MARUTI", "AUTO"),
    ("TATAMOTORS", "AUTO"),
    ("M&M", "AUTO"),
    ("BAJAJ-AUTO", "AUTO"),
    ("EICHERMOT", "AUTO"),
    ("HEROMOTOCO", "AUTO"),

    # Large Cap - Pharma & Healthcare
    ("SUNPHARMA", "PHARMA"),
    ("DRREDDY", "PHARMA"),
    ("CIPLA", "PHARMA"),
    ("DIVISLAB", "PHARMA"),
    ("BIOCON", "PHARMA"),

    # Large Cap - Energy & Metals
    ("RELIANCE", "ENERGY"),
    ("ONGC", "ENERGY"),
    ("IOC", "ENERGY"),
    ("BPCL", "ENERGY"),
    ("TATASTEEL", "METALS"),
    ("JSWSTEEL", "METALS"),
    ("HINDALCO", "METALS"),
    ("COALINDIA", "MINING"),

    # Large Cap - Infrastructure & Construction
    ("LT", "INFRASTRUCTURE"),
    ("ULTRACEMCO", "CEMENT"),
    ("GRASIM", "CEMENT"),
    ("SHREECEM", "CEMENT"),

    # Large Cap - Telecom & Others
    ("BHARTIARTL", "TELECOM"),
    ("INDUSINDBK", "BANKING"),
    ("ADANIPORTS", "LOGISTICS"),
    ("ADANIENT", "CONGLOMERATE"),
    ("ASIANPAINT", "PAINTS"),
    ("TITAN", "CONSUMER_DURABLES"),
    ("DMART", "RETAIL"),

    # Mid Cap - High Liquidity
    ("TVSMOTOR", "AUTO"),
    ("CHOLAFIN", "FINANCIAL_SERVICES"),
    ("PIDILITIND", "CHEMICALS"),
    ("BERGEPAINT", "PAINTS"),
    ("JUBLFOOD", "CONSUMER_SERVICES"),
    ("TRENT", "RETAIL"),
    ("ZOMATO", "CONSUMER_SERVICES"),
    ("PAYTM", "FINTECH"),
    ("NYKAA", "CONSUMER_SERVICES"),
]

# Sector mapping for correlation control
SECTOR_MAPPING = {symbol: sector for symbol, sector in WATCHLIST}

# For easy access to just symbols
SYMBOLS = [symbol for symbol, _ in WATCHLIST]

# Total count
WATCHLIST_COUNT = len(WATCHLIST)
