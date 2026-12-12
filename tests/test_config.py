import os
import pytest

from config.validate import validate_env, is_dry_run


def test_validate_env_requires_megabull_key(monkeypatch):
    monkeypatch.delenv("MEGABULL_API_KEY", raising=False)
    monkeypatch.setenv("MEGABULL_BASE_URL", "https://api.megabull.in")
    ok, errs = validate_env()
    assert not ok
    assert any("MEGABULL_API_KEY" in e for e in errs)


def test_validate_env_rejects_wrong_base_url(monkeypatch):
    monkeypatch.setenv("MEGABULL_API_KEY", "k")
    monkeypatch.setenv("MEGABULL_BASE_URL", "https://trade.megabull.in")
    ok, errs = validate_env()
    assert not ok


def test_validate_env_ok(monkeypatch):
    monkeypatch.setenv("MEGABULL_API_KEY", "k")
    monkeypatch.setenv("MEGABULL_BASE_URL", "https://api.megabull.in")
    ok, errs = validate_env()
    assert ok
    assert errs == []


def test_is_dry_run_default(monkeypatch):
    monkeypatch.delenv("DRY_RUN", raising=False)
    assert is_dry_run() is True
