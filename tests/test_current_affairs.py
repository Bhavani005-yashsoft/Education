"""
Pytest Unit Tests for Current Affairs Skill
Mocks NSE (nsepython) and Gemini (google-genai) responses.
"""

import json
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from skills.current_affairs_skill import (
    CurrentAffairsSkill,
    CurrentAffairsResult,
    fetch_nse_board_meetings,
    fetch_nse_announcements,
    fetch_nse_earnings,
    check_earnings_blackout,
    fetch_news_headlines,
    fetch_macro_news,
    analyze_with_gemini,
    detect_macro_shock,
)


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------
def _fake_corp_info(earnings_days_from_now=None, include_announcements=True):
    today = date.today()
    earnings_date = (today + timedelta(days=earnings_days_from_now)).strftime("%d-%b-%Y") if earnings_days_from_now is not None else None
    board = []
    if earnings_date:
        board.append({
            "symbol": "RELIANCE",
            "purpose": "To consider and approve the Unaudited Financial results for the quarter ended ...",
            "meetingdate": earnings_date,
        })
    board.append({
        "symbol": "RELIANCE",
        "purpose": "To consider dividend and other business matters",
        "meetingdate": (today + timedelta(days=10)).strftime("%d-%b-%Y"),
    })
    anns = []
    if include_announcements:
        anns = [{"symbol": "RELIANCE", "subject": "Press Release", "broadcastdate": "11-Dec-2026 12:09:25"}]
    return {
        "borad_meeting": {"data": board},
        "latest_announcements": {"data": anns},
    }


# ---------------------------------------------------------------------------
# NSE fetchers
# ---------------------------------------------------------------------------
class TestNSEFetchers:
    def test_fetch_board_meetings(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(5)):
            meetings = fetch_nse_board_meetings("RELIANCE")
            assert isinstance(meetings, list)
            assert len(meetings) >= 1
            assert any("purpose" in m for m in meetings)

    def test_fetch_announcements(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(5)):
            anns = fetch_nse_announcements("RELIANCE")
            assert isinstance(anns, list)
            assert len(anns) == 1
            assert anns[0]["subject"] == "Press Release"

    def test_fetch_earnings_filters_financial_results(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(5)):
            earnings = fetch_nse_earnings("RELIANCE")
            assert isinstance(earnings, list)
            assert all("result" in str(e.get("purpose", "")).lower() or "financial" in str(e.get("purpose", "")).lower() for e in earnings)


# ---------------------------------------------------------------------------
# Earnings blackout hard rule
# ---------------------------------------------------------------------------
class TestEarningsBlackout:
    def test_blackout_when_earnings_within_3_days(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(2)):
            blackout, ndate = check_earnings_blackout("RELIANCE")
            assert blackout is True
            assert ndate is not None

    def test_no_blackout_when_earnings_far(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(10)):
            blackout, ndate = check_earnings_blackout("RELIANCE")
            assert blackout is False

    def test_blackout_today(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(0)):
            blackout, _ = check_earnings_blackout("RELIANCE")
            assert blackout is True


# ---------------------------------------------------------------------------
# News
# ---------------------------------------------------------------------------
class TestNewsFetchers:
    def test_fetch_news_headlines_mocked(self):
        fake_entry = MagicMock()
        fake_entry.title = "RELIANCE announces new Jio tariff plans"
        parsed = MagicMock()
        parsed.entries = [fake_entry]
        with patch("skills.current_affairs_skill.feedparser.parse", return_value=parsed):
            headlines = fetch_news_headlines("RELIANCE", company_name="Reliance Industries")
            assert isinstance(headlines, list)
            # from google news search mock
            assert len(headlines) >= 1

    def test_fetch_macro_news_mocked(self):
        fake_entry = MagicMock()
        fake_entry.title = "RBI holds repo rate steady"
        parsed = MagicMock()
        parsed.entries = [fake_entry]
        with patch("skills.current_affairs_skill.feedparser.parse", return_value=parsed):
            macros = fetch_macro_news()
            assert isinstance(macros, list)

    def test_detect_macro_shock(self):
        assert detect_macro_shock(["India market crash amid war escalation"]) is True
        assert detect_macro_shock(["Reliance reports steady earnings"]) is False


# ---------------------------------------------------------------------------
# Gemini integration
# ---------------------------------------------------------------------------
class TestGeminiIntegration:
    def _mock_gemini(self, payload):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = json.dumps(payload)
        mock_client.models.generate_content.return_value = mock_response
        return mock_client

    def test_analyze_with_gemini_parses_structured_json(self):
        payload = {
            "catalyst_type": "ORDER_WIN",
            "sentiment_score": 7,
            "decision": "APPROVE",
            "thesis": "Order win supports breakout. Momentum remains strong.",
        }
        mock_client = self._mock_gemini(payload)
        with patch("skills.current_affairs_skill._gemini_client", return_value=mock_client):
            result = analyze_with_gemini("RELIANCE", ["Reliance wins order"], api_key="fake")
            assert result["catalyst_type"] == "ORDER_WIN"
            assert result["sentiment_score"] == 7
            assert result["decision"] == "APPROVE"
            assert "thesis" in result

    def test_analyze_with_gemini_rejects_invalid_catalyst(self):
        payload = {
            "catalyst_type": "UNKNOWN_TYPE",
            "sentiment_score": 5,
            "decision": "APPROVE",
            "thesis": "ok",
        }
        mock_client = self._mock_gemini(payload)
        with patch("skills.current_affairs_skill._gemini_client", return_value=mock_client):
            result = analyze_with_gemini("RELIANCE", [], api_key="fake")
            assert result["catalyst_type"] == "NEUTRAL"

    def test_analyze_with_gemini_calls_gemini_2_5_flash(self):
        payload = {"catalyst_type": "NEUTRAL", "sentiment_score": 0, "decision": "REJECT", "thesis": "x"}
        mock_client = self._mock_gemini(payload)
        with patch("skills.current_affairs_skill._gemini_client", return_value=mock_client):
            analyze_with_gemini("RELIANCE", [], api_key="fake")
            call = mock_client.models.generate_content.call_args
            assert call.kwargs.get("model") == "gemini-2.5-flash" or call.args and "gemini-2.5-flash" in str(call)


# ---------------------------------------------------------------------------
# Skill class integration
# ---------------------------------------------------------------------------
class TestCurrentAffairsSkill:
    def test_analyze_rejects_on_earnings_blackout(self):
        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(1)):
            with patch("skills.current_affairs_skill.feedparser.parse", return_value=MagicMock(entries=[])):
                skill = CurrentAffairsSkill(api_key="fake")
                result = skill.analyze("RELIANCE")
                assert isinstance(result, CurrentAffairsResult)
                assert result.earnings_blackout is True
                assert result.decision == "REJECT"

    def test_analyze_approves_when_gemini_approves(self):
        payload = {
            "catalyst_type": "SECTOR_TAILWIND",
            "sentiment_score": 6,
            "decision": "APPROVE",
            "thesis": "Sector tailwind supports breakout. Risk reward favorable.",
        }
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.text = json.dumps(payload)
        mock_client.models.generate_content.return_value = mock_resp

        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(10)):
            with patch("skills.current_affairs_skill.feedparser.parse", return_value=MagicMock(entries=[])):
                with patch("skills.current_affairs_skill._gemini_client", return_value=mock_client):
                    skill = CurrentAffairsSkill(api_key="fake")
                    result = skill.analyze("RELIANCE")
                    assert result.decision == "APPROVE"
                    assert result.catalyst_type == "SECTOR_TAILWIND"
                    assert result.sentiment_score == 6

    def test_macro_shock_flags_tighten_sl(self):
        payload = {"catalyst_type": "MACRO_SHOCK", "sentiment_score": -5, "decision": "REJECT", "thesis": "Macro shock."}
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.text = json.dumps(payload)
        mock_client.models.generate_content.return_value = mock_resp

        fake_entry = MagicMock()
        fake_entry.title = "War escalation triggers market circuit halt"
        parsed = MagicMock()
        parsed.entries = [fake_entry]

        with patch("skills.current_affairs_skill._nse_top_corp_info", return_value=_fake_corp_info(10)):
            with patch("skills.current_affairs_skill.feedparser.parse", return_value=parsed):
                with patch("skills.current_affairs_skill._gemini_client", return_value=mock_client):
                    skill = CurrentAffairsSkill(api_key="fake")
                    result = skill.analyze("RELIANCE")
                    assert result.macro_shock is True
                    assert result.tighten_sl_to_1x_atr is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
