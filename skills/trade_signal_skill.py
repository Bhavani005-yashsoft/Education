"""Trade Signal Skill - evaluates a stock using the 50-strategy playbook."""

import os
import json
import re
from typing import Any, Dict, Optional

try:
    from google import genai
except Exception:
    genai = None


class TradeSignalSkill:
    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model

    def _client(self):
        if genai is None or not self.api_key:
            return None
        try:
            return genai.Client(api_key=self.api_key)
        except Exception:
            return None

    def evaluate(self, symbol: str, timeframe: str, capital: float, risk_pct: float, data: str) -> Dict[str, Any]:
        client = self._client()
        if client is None:
            return {"decision": "NO TRADE", "reason": "gemini unavailable"}
        qty_formula = "Qty = floor((Capital * Risk%) / abs(Entry - StopLoss))"
        prompt = (
            f"You are an adaptive NSE/BSE swing & momentum analyst. Markets are dynamic and non-linear: think in probabilities, context and confluence, not rigid textbook rules. Never reject a strong setup just because one minor indicator misses an exact number.\n\n"
            f"Evaluate {symbol} on {timeframe} using the 50-strategy playbook as a flexible toolkit (blend concepts when needed, e.g. VCP + EMA pullback + sector strength).\n"
            f"Inputs:\n- Capital: INR {capital}\n- Max risk per trade: {risk_pct}%\n- Recent OHLCV & indicator data: {data}\n\n"
            "Evaluate across 5 flexible pillars (soft scoring, not hard cutoffs):\n"
            "1. Trend & Context: is the broader structure supportive or a clear reversal forming?\n"
            "2. Key Location: near meaningful support/resistance/MA zone/gap/breakout pivot, not chasing in no-man's-land?\n"
            "3. Volume & Participation: expansion on moves in our favor, quieter on pullbacks?\n"
            "4. Price Action Behavior: rejection wicks, tight consolidation, strong momentum?\n"
            "5. Asymmetric Risk-to-Reward: logical invalidation (stop-loss) small vs realistic upside (target ~1:1.5 or better).\n"
            "If 3+ pillars align strongly and R:R is attractive, it is actionable - even if secondary indicators are not textbook perfect.\n\n"
            "Task:\n"
            "1. Identify the highest-probability setup (strategy number & name), blending when useful.\n"
            "2. Say whether volume, trend filter and S/R confirm or contradict.\n"
            "3. Provide exact:\n"
            "   - Market Story & Current Vibe (what price is doing now)\n"
            "   - Entry Price / Trigger Condition\n"
            "   - Stop-Loss Price & % distance from entry (beyond logical structure)\n"
            "   - Target 1 & Target 2 + Risk-to-Reward ratio\n"
            f"   - Exact quantity using risk formula: {qty_formula}\n"
            "4. Confidence & Conviction Level: High / Medium / Exploratory, plus what would invalidate the idea.\n"
            "5. If no clean setup (low R:R < 1.5, messy price action, low volume), output \"NO TRADE\" and explain why.\n\n"
            'Return ONLY valid JSON: {"strategy":"...", "entry":..., "stop_loss":..., "target1":..., "target2":..., "rr":..., "quantity":..., "decision":"TRADE|NO TRADE", "reason":"...", "market_story":"...", "confidence_level":"High|Medium|Exploratory", "invalidation":"..."}'
        )
        try:
            from google.genai import types
            cfg = types.GenerateContentConfig(response_mime_type="application/json")
            resp = client.models.generate_content(model=self.model, contents=prompt, config=cfg)
            text = getattr(resp, "text", "") or ""
            m = re.search(r"\{.*\}", text, re.DOTALL)
            data_out = json.loads(m.group(0)) if m else {}
        except Exception:
            data_out = {}
        return data_out if data_out else {"decision": "NO TRADE", "reason": "parse failure"}
