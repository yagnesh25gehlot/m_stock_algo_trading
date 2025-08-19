"""
M-Stock Algo Trading Configuration
This file contains all configurable parameters for the trading system.
"""

import os
from typing import List
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class TradingConfig(BaseModel):
    """Configuration for trading parameters"""

    # API Configuration
    api_key: str = Field(default="", description="M-Stock API Key")
    api_secret: str = Field(default="", description="M-Stock API Secret")
    access_token: str = Field(default="", description="M-Stock Access Token")

    # Trading Parameters
    max_trading_amount: float = Field(default=20000.0, description="Maximum amount to trade in INR")
    max_position_size: float = Field(default=0.2, description="Maximum position size as fraction of total amount (0.2 = 20%)")
    stop_loss_percentage: float = Field(default=0.05, description="Stop loss percentage (0.05 = 5%)")
    take_profit_percentage: float = Field(default=0.15, description="Take profit percentage (0.15 = 15%)")

    # Behavior Flags (current state: user doesn't want to buy; avoid selling at loss)
    allow_buy: bool = Field(default=False, description="Allow BUY orders. Set True when ready to buy.")
    allow_sell_at_loss: bool = Field(default=False, description="Allow SELL below average price.")
    min_profit_percentage_to_sell: float = Field(default=0.02, description="Minimum profit percentage to allow selling when not using stop-loss")

    # Risk Management
    max_daily_loss: float = Field(default=0.02, description="Maximum daily loss percentage (0.02 = 2%)")
    max_portfolio_risk: float = Field(default=0.1, description="Maximum portfolio risk percentage (0.1 = 10%)")

    # Technical Analysis Parameters
    rsi_period: int = Field(default=14, description="RSI calculation period")
    rsi_oversold: int = Field(default=30, description="RSI oversold threshold")
    rsi_overbought: int = Field(default=70, description="RSI overbought threshold")
    sma_short: int = Field(default=20, description="Short-term SMA period")
    sma_long: int = Field(default=50, description="Long-term SMA period")
    ema_short: int = Field(default=12, description="Short-term EMA period")
    ema_long: int = Field(default=26, description="Long-term EMA period")

    # Trading Schedule
    market_open_time: str = Field(default="09:15", description="Market open time (IST)")
    market_close_time: str = Field(default="15:30", description="Market close time (IST)")
    trading_start_time: str = Field(default="09:30", description="Trading start time (IST)")
    trading_end_time: str = Field(default="15:00", description="Trading end time (IST)")

    # Stocks to Trade
    stocks_to_trade: List[str] = Field(
        default=["HAL", "BEL", "GODFRYPHLP"],
        description="List of stocks to trade"
    )

    # Transaction Costs
    brokerage_fee: float = Field(default=20.0, description="Brokerage fee per transaction in INR")
    stt: float = Field(default=0.0005, description="Securities Transaction Tax (0.05%)")
    gst: float = Field(default=0.18, description="GST on brokerage (18%)")
    exchange_fee: float = Field(default=0.000053, description="Exchange transaction fee (0.0053%)")
    sebi_fee: float = Field(default=0.000001, description="SEBI charges (0.0001%)")

    # Database Configuration
    db_path: str = Field(default="trading_data.db", description="SQLite database path")

    # Logging Configuration
    log_level: str = Field(default="INFO", description="Logging level")
    log_file: str = Field(default="trading.log", description="Log file path")
    max_log_size: int = Field(default=10, description="Maximum log file size in MB")
    log_retention: int = Field(default=30, description="Log retention days")

    # Safety Checks
    enable_safety_checks: bool = Field(default=True, description="Enable safety checks")
    max_order_value: float = Field(default=5000.0, description="Maximum single order value in INR")
    min_order_value: float = Field(default=100.0, description="Minimum single order value in INR")

    # Algorithm Configuration
    algorithm_type: str = Field(default="hybrid", description="Trading algorithm type (momentum, mean_reversion, hybrid)")
    enable_backtesting: bool = Field(default=True, description="Enable backtesting before live trading")
    confidence_threshold: float = Field(default=0.7, description="Minimum confidence threshold for trades")

    # Notification Settings
    enable_notifications: bool = Field(default=True, description="Enable trade notifications")
    notification_email: str = Field(default="", description="Email for notifications")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

# Global configuration instance
config = TradingConfig()

# Load from environment variables if available
def load_config_from_env():
    """Load configuration from environment variables"""
    config.api_key = os.getenv("MSTOCK_API_KEY", config.api_key)
    config.api_secret = os.getenv("MSTOCK_API_SECRET", config.api_secret)
    config.access_token = os.getenv("MSTOCK_ACCESS_TOKEN", config.access_token)
    config.notification_email = os.getenv("NOTIFICATION_EMAIL", config.notification_email)

    # Load numeric/boolean overrides if present
    if os.getenv("MAX_TRADING_AMOUNT"):
        config.max_trading_amount = float(os.getenv("MAX_TRADING_AMOUNT"))
    if os.getenv("STOP_LOSS_PERCENTAGE"):
        config.stop_loss_percentage = float(os.getenv("STOP_LOSS_PERCENTAGE"))
    if os.getenv("TAKE_PROFIT_PERCENTAGE"):
        config.take_profit_percentage = float(os.getenv("TAKE_PROFIT_PERCENTAGE"))
    if os.getenv("ALLOW_BUY"):
        config.allow_buy = os.getenv("ALLOW_BUY").strip().lower() in ("1","true","yes","y")
    if os.getenv("ALLOW_SELL_AT_LOSS"):
        config.allow_sell_at_loss = os.getenv("ALLOW_SELL_AT_LOSS").strip().lower() in ("1","true","yes","y")
    if os.getenv("MIN_PROFIT_PCT_TO_SELL"):
        config.min_profit_percentage_to_sell = float(os.getenv("MIN_PROFIT_PCT_TO_SELL"))

# Load configuration
load_config_from_env()

# Validation functions
def validate_config():
    """Validate configuration parameters"""
    errors = []

    if config.max_trading_amount <= 0:
        errors.append("max_trading_amount must be positive")

    if config.stop_loss_percentage <= 0 or config.stop_loss_percentage >= 1:
        errors.append("stop_loss_percentage must be between 0 and 1")

    if config.take_profit_percentage <= 0:
        errors.append("take_profit_percentage must be positive")

    if config.max_position_size <= 0 or config.max_position_size > 1:
        errors.append("max_position_size must be between 0 and 1")

    if not config.stocks_to_trade:
        errors.append("stocks_to_trade list cannot be empty")

    if config.min_profit_percentage_to_sell < 0:
        errors.append("min_profit_percentage_to_sell cannot be negative")

    if errors:
        raise ValueError(f"Configuration validation failed: {', '.join(errors)}")

    return True

# Validate configuration on import
try:
    validate_config()
except ValueError as e:
    print(f"Configuration Error: {e}")
    raise
