import os
import time
import tempfile
import pandas as pd
import numpy as np

from utils.logging_setup import setup_logging
from config import config
from database import TradingDatabase
from trading_engine import trading_engine


def _generate_synthetic_df(days: int = 60, start_price: float = 100.0, trend: float = 0.003) -> pd.DataFrame:
    """Generate synthetic OHLCV data with a slight upward trend to trigger BUY signals."""
    dates = pd.date_range(end=pd.Timestamp.today().normalize(), periods=days, freq='B')
    prices = [start_price]
    rng = np.random.default_rng(42)
    for _ in range(days - 1):
        drift = trend + rng.normal(0, 0.01)
        prices.append(max(1.0, prices[-1] * (1 + drift)))
    prices = np.array(prices)
    df = pd.DataFrame({
        'date': dates,
        'open_price': prices * (1 + rng.normal(0, 0.002, size=days)),
        'high_price': prices * (1 + 0.01 + np.abs(rng.normal(0, 0.002, size=days))),
        'low_price': prices * (1 - 0.01 - np.abs(rng.normal(0, 0.002, size=days))),
        'close_price': prices,
        'volume': rng.integers(100000, 200000, size=days)
    })
    return df


def test_realtime_integration_logs(monkeypatch, capsys):
    # Route to a temp DB so we don't affect real data
    fd, temp_db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    monkeypatch.setattr(config, 'db_path', temp_db_path, raising=False)
    db = TradingDatabase(db_path=temp_db_path)

    try:
        # Configure for visible trades in simulation
        monkeypatch.setattr(config, 'allow_buy', True, raising=False)
        monkeypatch.setattr(config, 'allow_sell_at_loss', False, raising=False)
        monkeypatch.setattr(config, 'confidence_threshold', 0.3, raising=False)
        monkeypatch.setattr(config, 'max_order_value', 20000.0, raising=False)
        monkeypatch.setattr(config, 'min_order_value', 100.0, raising=False)
        monkeypatch.setattr(config, 'algorithm_type', 'momentum', raising=False)
        monkeypatch.setattr(config, 'stocks_to_trade', ['HAL'], raising=False)

        # Synthetic market data and current price
        synthetic_df = _generate_synthetic_df(days=60, start_price=100.0, trend=0.004)

        # Patch data fetching to avoid external calls and use synthetic data
        from trading_engine import data_fetcher as engine_data_fetcher

        monkeypatch.setattr(engine_data_fetcher, 'fetch_stock_data', lambda symbol, days=50: synthetic_df, raising=False)
        monkeypatch.setattr(engine_data_fetcher, 'get_current_price', lambda symbol: float(synthetic_df['close_price'].iloc[-1]), raising=False)

        def _update_prices():
            portfolio = db.get_portfolio()
            if portfolio.empty:
                return
            for _, row in portfolio.iterrows():
                db.add_portfolio_entry(symbol=row['symbol'], quantity=int(row['quantity']), avg_price=float(row['avg_price']), current_price=float(synthetic_df['close_price'].iloc[-1]))

        monkeypatch.setattr(engine_data_fetcher, 'update_all_stock_prices', _update_prices, raising=False)

        # Setup logging to stdout
        setup_logging()

        # Seed a small holding to also allow SELL paths later if signals flip
        db.add_portfolio_entry('HAL', 2, 100.0, 100.0)

        # Initialize and run several short cycles to simulate real-time
        trading_engine.initialize_trading_session()
        for i in range(3):
            result = trading_engine.run_trading_cycle()
            print(f"INTEGRATION CYCLE {i+1}: {result}")
            time.sleep(0.1)

        # Print final summary and recent transactions
        summary = trading_engine.get_trading_summary()
        print(f"INTEGRATION SUMMARY: {summary}")
        tx = db.get_transactions()
        print(f"INTEGRATION TX COUNT: {len(tx)}")

        # Ensure at least analysis ran; trades may or may not execute depending on indicators
        assert 'portfolio_metrics' in summary

        # Emit captured output so user can see step-by-step logs when running with -s
        captured = capsys.readouterr()
        print(captured.out)

    finally:
        try:
            os.remove(temp_db_path)
        except Exception:
            pass



