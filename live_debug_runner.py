import argparse
import sys
import time
from datetime import datetime

from utils.logging_setup import setup_logging
from config import config
from trading_engine import trading_engine
from data_fetcher import data_fetcher
from database import db


def run_live_debug(symbols, iterations, sleep_sec, budget):
    setup_logging()

    # Configure runtime parameters
    config.stocks_to_trade = symbols
    config.allow_buy = True
    config.confidence_threshold = 0.3
    config.max_order_value = max(50.0, budget)
    config.min_order_value = 5.0

    print(f"[LIVE-DEBUG] Symbols: {symbols}")
    print(f"[LIVE-DEBUG] Iterations: {iterations}, Sleep: {sleep_sec}s, Budget: {budget}")

    # Initialize session
    trading_engine.initialize_trading_session()

    available_balance = budget
    for i in range(iterations):
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"[LIVE-DEBUG] === Cycle {i+1}/{iterations} @ {ts} ===")
        try:
            # Update all stock prices based on current market data
            data_fetcher.update_all_stock_prices()
        except Exception as e:
            print(f"[LIVE-DEBUG] Price update error: {e}")

        try:
            # Run trading cycle
            result = trading_engine.run_trading_cycle(available_balance=available_balance)
            print(f"[LIVE-DEBUG] Result: {result}")
            available_balance = result.get('available_balance', available_balance)
        except Exception as e:
            print(f"[LIVE-DEBUG] Cycle error: {e}")

        try:
            # Summary snapshot
            summary = trading_engine.get_trading_summary()
            print(f"[LIVE-DEBUG] Summary: {summary}")
        except Exception as e:
            print(f"[LIVE-DEBUG] Summary error: {e}")

        time.sleep(sleep_sec)

    # Final transactions and portfolio
    try:
        tx = db.get_transactions()
        print(f"[LIVE-DEBUG] Transactions count: {len(tx)}")
        pf = db.get_portfolio()
        print(f"[LIVE-DEBUG] Portfolio:\n{pf}")
    except Exception as e:
        print(f"[LIVE-DEBUG] Final report error: {e}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Live Debug Runner for Algo Trading")
    parser.add_argument("--symbols", type=str, default="BTC-USD", help="Comma-separated symbols (e.g., BTC-USD,AAPL,TCS.NS)")
    parser.add_argument("--iterations", type=int, default=3, help="Number of cycles to run")
    parser.add_argument("--sleep", dest="sleep_sec", type=float, default=1.0, help="Sleep seconds between cycles")
    parser.add_argument("--budget", type=float, default=200.0, help="Starting available balance for simulation")
    args = parser.parse_args(argv)

    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    run_live_debug(symbols, args.iterations, args.sleep_sec, args.budget)


if __name__ == "__main__":
    main()



