import pandas as pd
import numpy as np
import pytest

from data.quality import validate_ohlcv


def _good_df():
    n = 220
    close = pd.Series(np.linspace(100, 200, n))
    high = close + 2
    low = close - 2
    open_ = close.shift(1).fillna(close.iloc[0])
    vol = pd.Series(np.full(n, 1000000))
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": vol})
    df.index = pd.date_range("2024-01-01", periods=n, freq="D")
    return df


def test_good_data_passes():
    ok, errs = validate_ohlcv(_good_df())
    assert ok, errs


def test_empty_fails():
    ok, errs = validate_ohlcv(pd.DataFrame())
    assert not ok


def test_negative_price_fails():
    df = _good_df()
    df.loc[df.index[0], "close"] = -1
    ok, errs = validate_ohlcv(df)
    assert not ok


def test_duplicate_ts_fails():
    df = _good_df()
    df.index = [df.index[0]] + list(df.index[1:])  # duplicate first
    # make duplicate
    idx = list(df.index)
    idx[1] = idx[0]
    df.index = pd.DatetimeIndex(idx)
    ok, errs = validate_ohlcv(df)
    assert not ok


def test_insufficient_history_fails():
    df = _good_df().iloc[:50]
    ok, errs = validate_ohlcv(df)
    assert not ok
