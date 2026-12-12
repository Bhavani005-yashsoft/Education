"""Proposal workflow (offline only)."""

def propose_change(current, proposed, evidence):
    # Hard limits: risk limits cannot be changed by agent
    protected = {"MAX_RISK_PER_TRADE", "MAX_PORTFOLIO_HEAT", "MAX_DRAWDOWN"}
    if any(k in proposed and k in protected for k in proposed):
        return {"allowed": False, "reason": "protected risk limit"}
    return {"allowed": True, "requires": ["backtest", "paper_soak", "owner_approval"]}
