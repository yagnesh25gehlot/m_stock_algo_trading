## M-Stock Algo Trading (Equity)

A secure, configurable algo-trading framework tailored for Indian equity markets and M-Stock. It is designed to be safe-by-default for your current state: no buying enabled and no selling at a loss unless explicitly allowed.

### Key Features
- Config-driven (API keys optional, can run in simulation)
- Equity-only trading with robust risk management
- Daily scheduler aligned to Indian market hours
- Portfolio/P&L awareness with SQLite persistence
- Technical indicators (RSI, SMA/EMA, MACD, Bollinger, Stochastic, ATR)
- Safety guards: allow_buy flag, do-not-sell-at-loss policy, min profit to sell
- Budget control via `max_trading_amount` and per-order limits
- Detailed logging with rotation and secret redaction

### Quick Start
1) Create and activate a virtual environment
```
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

2) Create a `.env` file (see `.env.example`)

3) Seed your current holdings (example):
```
python main.py portfolio-add HAL 10 3000
python main.py portfolio-add BEL 20 200
python main.py portfolio-add GODFRYPHLP 5 1200
```

4) Run a single cycle in simulation:
```
python main.py run-once --budget 20000
```

5) Start the scheduler (runs continuously):
```
python main.py start
```

6) Show status:
```
python main.py status
```

### Configuration
Edit `config.py` or set environment variables in `.env`.

- `ALLOW_BUY` (default False): set to True to enable buys when you have funds
- `ALLOW_SELL_AT_LOSS` (default False): set to True to allow selling below avg price
- `MIN_PROFIT_PCT_TO_SELL` (default 0.02): minimum profit to permit a SELL when not allowing losses
- `MAX_TRADING_AMOUNT` (default 20000)
- Market times are IST: `09:15` open, `15:30` close.

API keys are optional. Without them, data and trading run in simulated/fallback mode.

### Notes
- Only equity is supported. No F&O logic is implemented.
- Transaction costs are parameterized (brokerage, STT, GST, exchange, SEBI).
- Ensure Windows clock/timezone is correct for scheduling.

### Testing
Run tests with:
```
pytest -q
```




