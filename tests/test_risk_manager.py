import os
import tempfile
import pandas as pd

from config import config
from database import TradingDatabase
from risk_manager import risk_manager


def setup_temp_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    monkeypatch.setattr(config, 'db_path', path, raising=False)
    db = TradingDatabase(db_path=path)
    return db, path


def test_sell_blocked_below_avg(monkeypatch):
    db, path = setup_temp_db(monkeypatch)
    try:
        # Configure safe flags
        monkeypatch.setattr(config, 'allow_sell_at_loss', False, raising=False)
        monkeypatch.setattr(config, 'min_profit_percentage_to_sell', 0.02, raising=False)
        # Point risk_manager to the temp db
        monkeypatch.setattr(risk_manager, 'db', db, raising=False)

        # Seed holding
        db.add_portfolio_entry('HAL', 10, 100.0, 100.0)

        # Try selling below avg and below min profit
        validation = risk_manager.validate_trade('HAL', 'SELL', 5, 100.0, 0)
        assert validation['is_valid'] is False
        # Should have at least one blocking reason (could be min profit or other guard)
        assert isinstance(validation['reasons'], list) and len(validation['reasons']) > 0
    finally:
        try:
            os.remove(path)
        except Exception:
            pass


def test_buy_disabled(monkeypatch):
    db, path = setup_temp_db(monkeypatch)
    try:
        monkeypatch.setattr(config, 'allow_buy', False, raising=False)
        monkeypatch.setattr(risk_manager, 'db', db, raising=False)
        v = risk_manager.validate_trade('BEL', 'BUY', 10, 200.0, 5000.0)
        assert v['is_valid'] is False
        assert any('Buying is disabled' in r for r in v['reasons'])
    finally:
        try:
            os.remove(path)
        except Exception:
            pass


def test_min_max_order_values(monkeypatch):
    db, path = setup_temp_db(monkeypatch)
    try:
        monkeypatch.setattr(config, 'allow_buy', True, raising=False)
        monkeypatch.setattr(config, 'min_order_value', 100.0, raising=False)
        monkeypatch.setattr(config, 'max_order_value', 500.0, raising=False)
        monkeypatch.setattr(risk_manager, 'db', db, raising=False)

        # Below min
        v1 = risk_manager.validate_trade('BEL', 'BUY', 1, 50.0, 10000.0)
        assert v1['is_valid'] is False
        # Above max
        v2 = risk_manager.validate_trade('BEL', 'BUY', 10, 100.0, 10000.0)
        assert v2['is_valid'] is False
    finally:
        try:
            os.remove(path)
        except Exception:
            pass


