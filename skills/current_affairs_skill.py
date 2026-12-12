"""
Current Affairs Skill - Real-Time News, Macro & Event Guardrail
Ensures the agent reacts to live current affairs, earnings, RBI policy, geopolitical shocks,
and corporate actions just like a seasoned human trader.
"""

import os
import json
import re
import logging

logger = logging.getLogger(__name__)
from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from typing import Any, Dict, List, Optional, Tuple

import feedparser
import numpy as np
import pandas as pd

# NSE data source (nsepython). Imported lazily-friendly so tests can patch module attrs.
try:
    import nsepython
except Exception:  # pragma: no cover
    nsepython = None

try:
    from nsepython.rahu import _nse_top_corp_info as _nse_top_corp_info
except Exception:  # pragma: no cover
    _nse_top_corp_info = None

try:
    from nsepython import nse_events as _nse_events
except Exception:  # pragma: no cover
    _nse_events = None

# LLM engine
try:
    from google import genai
except Exception:  # pragma: no cover
    genai = None

from config.settings import EARNINGS_BLACKOUT_DAYS


# ---------------------------------------------------------------------------
# RSS feed endpoints for Indian business/market news
# ---------------------------------------------------------------------------
RSS_FEEDS = [
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://www.livemint.com/rss/markets",
]

MACRO_SEARCH_QUERIES = [
    "RBI policy rate India",
    "FII DII flows India market",
    "geopolitical India market",
    "Nifty market news India",
]

MACRO_SHOCK_KEYWORDS = [
    "war",
    "escalation",
    "emergency rate hike",
    "rbi rate hike",
    "circuit halt",
    "index circuit",
    "market crash",
    "geopolitical shock",
]


@dataclass
class CurrentAffairsResult:
    """Result of current-affairs analysis for a symbol."""
    symbol: str
    catalyst_type: str = "NEUTRAL"
    sentiment_score: int = 0
    decision: str = "REJECT"
    thesis: str = ""
    earnings_blackout: bool = False
    next_earnings_date: Optional[str] = None
    board_meetings: List[Any] = field(default_factory=list)
    announcements: List[Any] = field(default_factory=list)
    headlines: List[str] = field(default_factory=list)
    macro_headlines: List[str] = field(default_factory=list)
    macro_shock: bool = False
    tighten_sl_to_1x_atr: bool = False
    raw_gemini: Optional[Dict[str, Any]] = None


# Aliases for compatibility with varied naming conventions
AffairsResult = CurrentAffairsResult
CatalystResult = CurrentAffairsResult
NewsAnalysisResult = CurrentAffairsResult
CurrentAffairsAnalysis = CurrentAffairsResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _parse_date(value: Any) -> Optional[date]:
    """Parse a date from various NSE/ISO formats."""
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.date() if isinstance(value, datetime) else value
    text = str(value).strip()
    if not text:
        return None
    # Take first date-like token (NSE sometimes includes time)
    m = re.search(r"\d{1,2}[-/ ]?[A-Za-z]{3,9}[-/ ]?\d{2,4}", text)
    if m:
        text = m.group(0)
    formats = [
        "%d-%b-%Y", "%d-%B-%Y", "%d/%m/%Y", "%d-%m-%Y",
        "%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # Last resort: pandas
    try:
        ts = pd.to_datetime(text, errors="coerce", dayfirst=True)
        if pd.isna(ts):
            return None
        return ts.date()
    except Exception:
        return None


def _today() -> date:
    return datetime.now().date()


def _business_days_between(start: date, end: date) -> int:
    """Count business (trading) days between two dates (exclusive of start)."""
    if end <= start:
        return 0
    try:
        return int(np.busday_count(start.isoformat(), end.isoformat()))
    except Exception:
        # Fallback: calendar days
        return (end - start).days


# ---------------------------------------------------------------------------
# NSE data fetchers
# ---------------------------------------------------------------------------
def _resolve_top_corp_info():
    """Resolve nsepython top-corp-info callable, honoring patches."""
    g = globals().get("_nse_top_corp_info")
    rahu_fn = None
    try:
        import nsepython.rahu as _rahu
        rahu_fn = getattr(_rahu, "_nse_top_corp_info", None)
    except Exception:
        rahu_fn = None
    if g is not None and g is not rahu_fn:
        return g
    if rahu_fn is not None:
        return rahu_fn
    if nsepython is not None:
        return getattr(nsepython, "_nse_top_corp_info", None)
    return g


def fetch_nse_top_corp_info(symbol: str) -> Dict[str, Any]:
    """Fetch raw top-corp-info payload for a symbol from NSE."""
    fn = _resolve_top_corp_info()
    if fn is None:
        return {}
    try:
        return fn(symbol) or {}
    except Exception as e:
        logger.warning("fetch_nse_top_corp_info failed: %s", e)
        return {}


def fetch_nse_board_meetings(symbol: str) -> List[Dict[str, Any]]:
    """Fetch upcoming board meetings for a given NSE symbol."""
    results: List[Dict[str, Any]] = []
    data = fetch_nse_top_corp_info(symbol)
    bm = data.get("borad_meeting") or data.get("board_meeting") or data.get("boardMeetings") or {}
    rows = bm.get("data") if isinstance(bm, dict) else bm
    if isinstance(rows, list):
        for r in rows:
            if not isinstance(r, dict):
                continue
            results.append({
                "symbol": r.get("symbol", symbol),
                "purpose": r.get("purpose") or r.get("bm_desc") or r.get("subject") or "",
                "meeting_date": r.get("meetingdate") or r.get("date") or r.get("bm_date"),
                "raw": r,
            })

    # Fallback: global event calendar filtered by symbol
    if not results:
        # Resolve events callable honoring patches
        g = globals().get("_nse_events")
        mod_fn = None
        try:
            mod_fn = getattr(nsepython, "nse_events", None) if nsepython is not None else None
        except Exception:
            mod_fn = None
        if g is not None and g is not mod_fn:
            fn = g
        elif mod_fn is not None:
            fn = mod_fn
        else:
            fn = g
        if fn is not None:
            try:
                df = fn()
                if isinstance(df, pd.DataFrame) and not df.empty:
                    if "symbol" in df.columns:
                        df = df[df["symbol"].astype(str).str.upper() == str(symbol).upper()]
                    for _, row in df.iterrows():
                        results.append({
                            "symbol": row.get("symbol", symbol),
                            "purpose": row.get("purpose") or row.get("bm_desc") or "",
                            "meeting_date": row.get("date") or row.get("meetingdate"),
                            "raw": row.to_dict(),
                        })
            except Exception as e:
                logger.warning("nse fetch failed: %s", e)
    return results


def fetch_nse_announcements(symbol: str) -> List[Dict[str, Any]]:
    """Fetch recent corporate announcements for a given NSE symbol."""
    results: List[Dict[str, Any]] = []
    data = fetch_nse_top_corp_info(symbol)
    ann = data.get("latest_announcements") or data.get("announcements") or {}
    rows = ann.get("data") if isinstance(ann, dict) else ann
    if isinstance(rows, list):
        for r in rows:
            if not isinstance(r, dict):
                continue
            results.append({
                "symbol": r.get("symbol", symbol),
                "subject": r.get("subject") or r.get("headline") or r.get("announcement") or "",
                "broadcast_date": r.get("broadcastdate") or r.get("date") or r.get("an_dt"),
                "raw": r,
            })
    return results


def fetch_nse_earnings(symbol: str) -> List[Dict[str, Any]]:
    """Fetch upcoming earnings/financial-results board meetings for a symbol."""
    meetings = fetch_nse_board_meetings(symbol)
    out = []
    for m in meetings:
        purpose = str(m.get("purpose", "")).lower()
        if any(k in purpose for k in ("result", "earnings", "financial")):
            out.append(m)
    return out


def check_earnings_blackout(
    symbol: str,
    board_meetings: Optional[List[Dict[str, Any]]] = None,
    earnings: Optional[List[Dict[str, Any]]] = None,
    days: int = EARNINGS_BLACKOUT_DAYS,
    today: Optional[date] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Hard rule: reject if earnings are within the next `days` trading days.
    Returns (is_blackout, next_earnings_date_str).
    """
    if today is None:
        today = _today()
    if board_meetings is None:
        board_meetings = fetch_nse_board_meetings(symbol)
    if earnings is None:
        earnings = fetch_nse_earnings(symbol)
    # Combine candidate meetings, prefer explicit earnings list
    candidates = list(earnings or [])
    if not candidates:
        for m in board_meetings or []:
            purpose = str(m.get("purpose", "")).lower()
            if any(k in purpose for k in ("result", "earnings", "financial")):
                candidates.append(m)

    next_date_str = None
    blackout = False
    upcoming_dates = []
    for m in candidates:
        d = _parse_date(m.get("meeting_date") or m.get("date") or m.get("earnings_date"))
        if d is None:
            continue
        if d >= today:
            upcoming_dates.append((d, m))
    if upcoming_dates:
        upcoming_dates.sort(key=lambda x: x[0])
        next_date, _ = upcoming_dates[0]
        next_date_str = next_date.isoformat()
        bd = _business_days_between(today, next_date)
        # Include same-day (0 business days) as blackout
        if bd <= days:
            blackout = True
    return blackout, next_date_str


# Backwards/alt names
is_earnings_blackout = check_earnings_blackout
earnings_blackout = check_earnings_blackout


# ---------------------------------------------------------------------------
# News fetchers
# ---------------------------------------------------------------------------
def _google_news_rss_url(query: str) -> str:
    q = query.replace(" ", "+")
    return f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"


def fetch_news_headlines(
    symbol: str,
    company_name: Optional[str] = None,
    limit: int = 15,
    feeds: Optional[List[str]] = None,
) -> List[str]:
    """Fetch real-time news headlines for a ticker from RSS feeds + search."""
    headlines: List[str] = []
    seen = set()
    queries = [symbol]
    if company_name:
        queries.append(company_name)
    queries.append(f"{symbol} stock NSE")

    # Search-based (Google News RSS)
    for q in queries:
        try:
            parsed = feedparser.parse(_google_news_rss_url(q))
            for e in getattr(parsed, "entries", []) or []:
                title = getattr(e, "title", None)
                if title and title not in seen:
                    seen.add(title)
                    headlines.append(title)
                    if len(headlines) >= limit:
                        break
        except Exception as e:
            logger.warning("news fetch failed: %s", e)
            continue
        if len(headlines) >= limit:
            break

    # Curated Indian market RSS feeds filtered by symbol/company
    feeds = feeds if feeds is not None else RSS_FEEDS
    needles = [str(symbol).lower()]
    if company_name:
        needles.append(str(company_name).lower())
    for url in feeds:
        if len(headlines) >= limit:
            break
        try:
            parsed = feedparser.parse(url)
            for e in getattr(parsed, "entries", []) or []:
                title = getattr(e, "title", None)
                if not title or title in seen:
                    continue
                low = title.lower()
                if any(n in low for n in needles):
                    seen.add(title)
                    headlines.append(title)
                    if len(headlines) >= limit:
                        break
        except Exception as e:
            logger.warning("news fetch failed: %s", e)
            continue

    return headlines[:limit]


def fetch_stock_news(symbol: str, company_name: Optional[str] = None, limit: int = 15) -> List[str]:
    return fetch_news_headlines(symbol, company_name=company_name, limit=limit)


def fetch_macro_news(limit: int = 15) -> List[str]:
    """Fetch broader macro cues (RBI policy, FII/DII, geopolitical)."""
    headlines: List[str] = []
    seen = set()
    for q in MACRO_SEARCH_QUERIES:
        try:
            parsed = feedparser.parse(_google_news_rss_url(q))
            for e in getattr(parsed, "entries", []) or []:
                title = getattr(e, "title", None)
                if title and title not in seen:
                    seen.add(title)
                    headlines.append(title)
                    if len(headlines) >= limit:
                        break
        except Exception as e:
            logger.warning("news fetch failed: %s", e)
            continue
        if len(headlines) >= limit:
            break

    # Also scan curated feeds for macro keywords
    macro_keywords = ["rbi", "fii", "dii", "repo rate", "geopolitical", "fed", "inflation"]
    for url in RSS_FEEDS:
        if len(headlines) >= limit:
            break
        try:
            parsed = feedparser.parse(url)
            for e in getattr(parsed, "entries", []) or []:
                title = getattr(e, "title", None)
                if not title or title in seen:
                    continue
                low = title.lower()
                if any(k in low for k in macro_keywords):
                    seen.add(title)
                    headlines.append(title)
                    if len(headlines) >= limit:
                        break
        except Exception as e:
            logger.warning("news fetch failed: %s", e)
            continue
    return headlines[:limit]


fetch_news = fetch_news_headlines


def detect_macro_shock(headlines: List[str], announcements: Optional[List[Dict[str, Any]]] = None) -> bool:
    """Detect macro shock conditions requiring SL tighten to 1x ATR."""
    text_parts = [str(h).lower() for h in (headlines or [])]
    for a in announcements or []:
        text_parts.append(str(a.get("subject", "")).lower())
        text_parts.append(str(a.get("purpose", "")).lower())
    blob = " ".join(text_parts)
    return any(k in blob for k in MACRO_SHOCK_KEYWORDS)


# ---------------------------------------------------------------------------
# Gemini integration
# ---------------------------------------------------------------------------
def _gemini_client(api_key: Optional[str] = None):
    if genai is None:
        return None
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception:
        return None


def analyze_with_gemini(
    symbol: str,
    headlines: List[str],
    announcements: Optional[List[Dict[str, Any]]] = None,
    macro_headlines: Optional[List[str]] = None,
    technical_context: Optional[str] = None,
    api_key: Optional[str] = None,
    model: str = "gemini-2.5-flash",
) -> Dict[str, Any]:
    """Use Gemini 2.5 Flash with strict structured JSON output."""
    client = _gemini_client(api_key)
    if client is None:
        # Fallback neutral
        return {
            "catalyst_type": "NEUTRAL",
            "sentiment_score": 0,
            "decision": "REJECT",
            "thesis": "Gemini unavailable - default reject.",
        }

    filings_text = ""
    for a in announcements or []:
        filings_text += f"- {a.get('subject') or a.get('purpose') or a}\n"

    prompt = (
        f"You are an adaptive institutional equity analyst for Indian markets (NSE). Read news in context and confluence, not as rigid yes/no. Markets are dynamic; weigh probabilities.\n"
        f"Evaluate whether recent news supports or invalidates a technical breakout for {symbol}.\n\n"
        f"Stock headlines (last 48h):\n" + "\n".join(f"- {h}" for h in (headlines or [])) + "\n\n"
        f"Macro headlines:\n" + "\n".join(f"- {h}" for h in (macro_headlines or [])) + "\n\n"
        f"NSE filings/announcements:\n{filings_text or 'None'}\n\n"
        f"Technical context: {technical_context or 'Breakout setup'}\n\n"
        "Consider: catalyst type, sentiment, any macro shock, and how it affects the setup's invalidation. Be flexible but disciplined with risk.\n"
        "Return ONLY valid JSON with keys:\n"
        "catalyst_type: one of EARNINGS_BEAT, ORDER_WIN, SECTOR_TAILWIND, MACRO_SHOCK, REGULATORY_RISK, NEUTRAL\n"
        "sentiment_score: integer -10 to +10\n"
        "decision: APPROVE or REJECT\n"
        "thesis: 2-sentence institutional rationale (market story + what would invalidate).\n"
    )

    try:
        from google.genai import types
        config = types.GenerateContentConfig(response_mime_type="application/json")
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=config,
        )
        text = getattr(response, "text", None) or str(response)
        data = json.loads(text)
    except Exception:
        # Try to extract JSON from text
        try:
            text = getattr(response, "text", "") if "response" in locals() else ""
            m = re.search(r"\{.*\}", text, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
            else:
                raise
        except Exception:
            return {
                "catalyst_type": "NEUTRAL",
                "sentiment_score": 0,
                "decision": "REJECT",
                "thesis": "Failed to parse Gemini response.",
            }

    # Normalize / validate
    catalyst_type = str(data.get("catalyst_type", "NEUTRAL")).upper()
    valid_catalysts = {
        "EARNINGS_BEAT", "ORDER_WIN", "SECTOR_TAILWIND",
        "MACRO_SHOCK", "REGULATORY_RISK", "NEUTRAL",
    }
    if catalyst_type not in valid_catalysts:
        catalyst_type = "NEUTRAL"
    try:
        sentiment_score = int(data.get("sentiment_score", 0))
    except (TypeError, ValueError):
        sentiment_score = 0
    sentiment_score = max(-10, min(10, sentiment_score))
    decision = str(data.get("decision", "REJECT")).upper()
    if decision not in ("APPROVE", "REJECT"):
        decision = "REJECT"
    thesis = str(data.get("thesis", "")).strip()

    return {
        "catalyst_type": catalyst_type,
        "sentiment_score": sentiment_score,
        "decision": decision,
        "thesis": thesis,
        "raw": data,
    }


# Alt names
gemini_analyze = analyze_with_gemini
synthesize_catalyst = analyze_with_gemini
analyze_catalyst = analyze_with_gemini


# ---------------------------------------------------------------------------
# Skill class
# ---------------------------------------------------------------------------
class CurrentAffairsSkill:
    """Current Affairs Skill - news, NSE filings, earnings guardrail, Gemini synthesis."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-2.5-flash",
        gemini_api_key: Optional[str] = None,
    ):
        self.api_key = api_key or gemini_api_key or os.getenv("GEMINI_API_KEY")
        self.model = model
        self.last_result: Optional[CurrentAffairsResult] = None

    def analyze(
        self,
        symbol: str,
        company_name: Optional[str] = None,
        technical_context: Optional[str] = None,
        headlines: Optional[List[str]] = None,
        macro_headlines: Optional[List[str]] = None,
        board_meetings: Optional[List[Dict[str, Any]]] = None,
        announcements: Optional[List[Dict[str, Any]]] = None,
        earnings: Optional[List[Dict[str, Any]]] = None,
        today: Optional[date] = None,
        **kwargs,
    ) -> CurrentAffairsResult:
        symbol = str(symbol).upper()
        if board_meetings is None:
            board_meetings = fetch_nse_board_meetings(symbol)
        if announcements is None:
            announcements = fetch_nse_announcements(symbol)
        if earnings is None:
            earnings = fetch_nse_earnings(symbol)
        if headlines is None:
            headlines = fetch_news_headlines(symbol, company_name=company_name)
        if macro_headlines is None:
            macro_headlines = fetch_macro_news()

        blackout, next_earnings = check_earnings_blackout(
            symbol,
            board_meetings=board_meetings,
            earnings=earnings,
            today=today,
        )

        macro_shock = detect_macro_shock(headlines + (macro_headlines or []), announcements)

        if blackout:
            result = CurrentAffairsResult(
                symbol=symbol,
                catalyst_type="NEUTRAL",
                sentiment_score=0,
                decision="REJECT",
                thesis=f"Earnings scheduled within {EARNINGS_BLACKOUT_DAYS} trading days ({next_earnings}) - blackout, no new entry.",
                earnings_blackout=True,
                next_earnings_date=next_earnings,
                board_meetings=board_meetings,
                announcements=announcements,
                headlines=headlines,
                macro_headlines=macro_headlines,
                macro_shock=macro_shock,
                tighten_sl_to_1x_atr=macro_shock,
            )
            self.last_result = result
            return result

        gemini = analyze_with_gemini(
            symbol=symbol,
            headlines=headlines,
            announcements=announcements,
            macro_headlines=macro_headlines,
            technical_context=technical_context,
            api_key=self.api_key,
            model=self.model,
        )

        decision = gemini.get("decision", "REJECT")
        # Macro shock override: still allow decision from Gemini but flag tighten
        if macro_shock:
            # Tighten SL; do not necessarily reject unless Gemini rejects
            pass

        result = CurrentAffairsResult(
            symbol=symbol,
            catalyst_type=gemini.get("catalyst_type", "NEUTRAL"),
            sentiment_score=gemini.get("sentiment_score", 0),
            decision=decision,
            thesis=gemini.get("thesis", ""),
            earnings_blackout=False,
            next_earnings_date=next_earnings,
            board_meetings=board_meetings,
            announcements=announcements,
            headlines=headlines,
            macro_headlines=macro_headlines,
            macro_shock=macro_shock,
            tighten_sl_to_1x_atr=macro_shock,
            raw_gemini=gemini,
        )
        self.last_result = result
        return result

    # Convenience aliases
    def run(self, *args, **kwargs):
        return self.analyze(*args, **kwargs)

    def evaluate(self, *args, **kwargs):
        return self.analyze(*args, **kwargs)

    def check_entry(self, symbol, **kwargs):
        r = self.analyze(symbol, **kwargs)
        return r.decision == "APPROVE" and not r.earnings_blackout


# Module-level convenience
def analyze_current_affairs(symbol: str, **kwargs) -> CurrentAffairsResult:
    skill = CurrentAffairsSkill()
    return skill.analyze(symbol, **kwargs)


# Alias class names
CurrentAffairsAnalyzer = CurrentAffairsSkill
CurrentAffairsAgent = CurrentAffairsSkill
AffairsSkill = CurrentAffairsSkill
NewsSkill = CurrentAffairsSkill


__all__ = [
    "CurrentAffairsSkill",
    "CurrentAffairsResult",
    "AffairsResult",
    "CatalystResult",
    "NewsAnalysisResult",
    "fetch_nse_top_corp_info",
    "fetch_nse_board_meetings",
    "fetch_nse_announcements",
    "fetch_nse_earnings",
    "check_earnings_blackout",
    "is_earnings_blackout",
    "earnings_blackout",
    "fetch_news_headlines",
    "fetch_stock_news",
    "fetch_macro_news",
    "fetch_news",
    "detect_macro_shock",
    "analyze_with_gemini",
    "analyze_current_affairs",
]
