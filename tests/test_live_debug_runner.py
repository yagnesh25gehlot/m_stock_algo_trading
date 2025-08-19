import os
import time
import tempfile
from datetime import datetime

from utils.logging_setup import setup_logging
from config import config
from database import TradingDatabase
from trading_engine import trading_engine
from trading_engine import data_fetcher


def test_live_debug_runner(monkeypatch):
    """Debug test: run a few live-like cycles using yfinance with robust price fetch and detailed logs.
    This doesn't rely on Indian market hours; you can set symbols to global ones like 'AAPL' or 'BTC-USD'.
    """
    fd, temp_db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    monkeypatch.setattr(config, 'db_path', temp_db_path, raising=False)
    db = TradingDatabase(db_path=temp_db_path)

    try:
        # Use a symbol likely to have 24/7-ish price data (crypto) to see live price changes when market is closed
        monkeypatch.setattr(config, 'stocks_to_trade', ['BTC-USD'], raising=False)
        monkeypatch.setattr(config, 'allow_buy', True, raising=False)
        monkeypatch.setattr(config, 'confidence_threshold', 0.3, raising=False)
        monkeypatch.setattr(config, 'max_order_value', 200.0, raising=False)
        monkeypatch.setattr(config, 'min_order_value', 5.0, raising=False)
        monkeypatch.setattr(config, 'algorithm_type', 'hybrid', raising=False)

        setup_logging()

        # Initialize session and run a few tight cycles with detailed prints
        trading_engine.initialize_trading_session()

        for i in range(3):
            ts = datetime.now().strftime('%H:%M:%S')
            print(f"[LIVE-DEBUG] Cycle {i+1} @ {ts}")
            # Ensure we update prices each loop for visibility
            try:
                data_fetcher.update_all_stock_prices()
            except Exception as e:
                print(f"[LIVE-DEBUG] Price update error: {e}")

            result = trading_engine.run_trading_cycle()
            print(f"[LIVE-DEBUG] Result: {result}")
            summary = trading_engine.get_trading_summary()
            print(f"[LIVE-DEBUG] Summary: {summary}")
            time.sleep(1.0)

        # The goal is to produce logs; assert basic keys exist
        assert 'analysis_results' in result

    finally:
        try:
            os.remove(temp_db_path)
        except Exception:
            pass



