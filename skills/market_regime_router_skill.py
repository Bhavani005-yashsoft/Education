"""Market Regime Router Skill - classifies market regime and recommends strategies."""

import os
import json
import re
from typing import Any, Dict, List, Optional

try:
    from google import genai
except Exception:
    genai = None


class MarketRegimeRouterSkill:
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

    def route(self, snapshot: str) -> Dict[str, Any]:
        client = self._client()
        if client is None:
            return {"primary": "UNKNOWN", "secondary": None, "top_strategies": [], "avoid": [], "raw": "gemini unavailable"}
        prompt = (
            "You are an adaptive NSE/BSE market analyst. Read price action as a living story: who is in control (buyers vs sellers), where liquidity sits, and how price reacts at key zones.\n"
            "Markets can transition mid-session (Gap-Up -> Pullback -> Trend, or Sideways -> Squeeze Breakout). Adapt strategy choice dynamically; do not force one label. Use the 50-strategy playbook as a flexible toolkit and blend concepts when needed.\n\n"
            "Classify the current market regime into one or more of: BULL_TREND, BEAR_TREND, SIDEWAYS_RANGE, GAP_UP_EVENT, GAP_DOWN_EVENT. Allow a primary and a secondary regime.\n\n"
            "Think in probabilities, context and confluence - not rigid textbook rules. Prefer setups where 3+ pillars align (trend/context, key location, volume/participation, price action, asymmetric R:R).\n\n"
            "Task:\n"
            "1. State primary regime and secondary regime (if any).\n"
            "2. List the top 5 strategy numbers from our 50-strategy playbook that fit THIS exact regime right now (confluence over strict filters).\n"
            "3. Explicitly list which strategy types to AVOID right now.\n"
            "4. Keep output concise, objective, and data-driven.\n\n"
            f"Market snapshot:\n{snapshot}\n\n"
            'Return ONLY valid JSON: {"primary":..., "secondary":..., "top_strategies":[...], "avoid":[...], "rationale":"...", "market_story":"..."}'
        )
        try:
            from google.genai import types
            cfg = types.GenerateContentConfig(response_mime_type="application/json")
            resp = client.models.generate_content(model=self.model, contents=prompt, config=cfg)
            text = getattr(resp, "text", "") or ""
            m = re.search(r"\{.*\}", text, re.DOTALL)
            data = json.loads(m.group(0)) if m else {}
        except Exception:
            data = {}
        return {
            "primary": data.get("primary", "UNKNOWN"),
            "secondary": data.get("secondary"),
            "top_strategies": data.get("top_strategies", []),
            "avoid": data.get("avoid", []),
            "rationale": data.get("rationale", ""),
            "raw": data,
        }
