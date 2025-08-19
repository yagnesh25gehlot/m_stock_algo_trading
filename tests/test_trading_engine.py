import os
import tempfile
from unittest import mock

from config import config
from database import TradingDatabase
from trading_engine import trading_engine


def setup_temp_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    monkeypatch.setattr(config, 'db_path', path, raising=False)
    db = TradingDatabase(db_path=path)
    return db, path


def test_cycle_runs_without_buy(monkeypatch):
    db, path = setup_temp_db(monkeypatch)
    try:
        # No buying
        monkeypatch.setattr(config, 'allow_buy', False, raising=False)
        monkeypatch.setattr(config, 'confidence_threshold', 0.0, raising=False)

        # Seed holding
        db.add_portfolio_entry('HAL', 5, 100.0, 100.0)

        # Mock data fetcher/analysis to return HOLD to prevent trades
        with mock.patch('trading_engine.data_fetcher.get_current_price', return_value=100.0), \
             mock.patch('trading_engine.data_fetcher.fetch_stock_data', return_value=None):
            result = trading_engine.run_trading_cycle(available_balance=0)

        assert 'executed_trades' in result
        assert result['executed_trades'] >= 0
    finally:
        try:
            os.remove(path)
        except Exception:
            pass




