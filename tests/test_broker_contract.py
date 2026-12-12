import pandas as pd
from data.yfinance_broker_adapter import YFinanceBrokerAdapter
from data.freshness import check_ohlcv_freshness, is_stale


def test_yfinance_adapter_historical_shape():
    a = YFinanceBrokerAdapter()
    # may be empty offline; just ensure no crash
    df = a.get_historical("RELIANCE.NS")
    assert isinstance(df, pd.DataFrame)


def test_freshness_empty():
    assert check_ohlcv_freshness(pd.DataFrame()) is False
