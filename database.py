"""
Database module for M-Stock Algo Trading
Handles all database operations for storing trading data, portfolio, and transactions.
"""

import sqlite3
import json
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from loguru import logger
from config import config

class TradingDatabase:
    """Database handler for trading data"""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or config.db_path
        self.init_database()
    
    def get_connection(self):
        """Get database connection"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            raise
    
    def init_database(self):
        """Initialize database tables"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Portfolio table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS portfolio (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    avg_price REAL NOT NULL,
                    current_price REAL,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol)
                )
            ''')
            
            # Transactions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    transaction_type TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    price REAL NOT NULL,
                    amount REAL NOT NULL,
                    brokerage_fee REAL DEFAULT 0,
                    total_cost REAL NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'PENDING',
                    order_id TEXT,
                    remarks TEXT
                )
            ''')
            
            # Stock prices table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS stock_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    date DATE NOT NULL,
                    open_price REAL,
                    high_price REAL,
                    low_price REAL,
                    close_price REAL,
                    volume INTEGER,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, date)
                )
            ''')
            
            # Technical indicators table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS technical_indicators (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    date DATE NOT NULL,
                    rsi REAL,
                    sma_20 REAL,
                    sma_50 REAL,
                    ema_12 REAL,
                    ema_26 REAL,
                    macd REAL,
                    macd_signal REAL,
                    bollinger_upper REAL,
                    bollinger_lower REAL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, date)
                )
            ''')
            
            # Trading signals table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS trading_signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    signal_type TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    price REAL NOT NULL,
                    quantity INTEGER,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    executed BOOLEAN DEFAULT FALSE,
                    remarks TEXT
                )
            ''')
            
            # Daily performance table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS daily_performance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    total_value REAL NOT NULL,
                    total_pnl REAL NOT NULL,
                    total_pnl_percentage REAL NOT NULL,
                    trades_count INTEGER DEFAULT 0,
                    successful_trades INTEGER DEFAULT 0,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(date)
                )
            ''')
            
            # Risk metrics table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS risk_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    max_drawdown REAL,
                    sharpe_ratio REAL,
                    volatility REAL,
                    beta REAL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(date)
                )
            ''')
            
            conn.commit()
            conn.close()
            logger.info("Database initialized successfully")
            
        except Exception as e:
            logger.error(f"Database initialization error: {e}")
            raise
    
    def add_portfolio_entry(self, symbol: str, quantity: int, avg_price: float, current_price: float = None):
        """Add or update portfolio entry"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO portfolio (symbol, quantity, avg_price, current_price, last_updated)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (symbol, quantity, avg_price, current_price))
            
            conn.commit()
            conn.close()
            logger.info(f"Portfolio entry added/updated for {symbol}")
            
        except Exception as e:
            logger.error(f"Error adding portfolio entry: {e}")
            raise
    
    def get_portfolio(self) -> pd.DataFrame:
        """Get current portfolio"""
        try:
            conn = self.get_connection()
            query = "SELECT * FROM portfolio ORDER BY symbol"
            df = pd.read_sql_query(query, conn)
            conn.close()
            return df
        except Exception as e:
            logger.error(f"Error getting portfolio: {e}")
            return pd.DataFrame()
    
    def get_portfolio_value(self) -> float:
        """Calculate total portfolio value"""
        try:
            portfolio = self.get_portfolio()
            if portfolio.empty:
                return 0.0
            
            total_value = 0.0
            for _, row in portfolio.iterrows():
                current_price = row['current_price'] or row['avg_price']
                total_value += row['quantity'] * current_price
            
            return total_value
        except Exception as e:
            logger.error(f"Error calculating portfolio value: {e}")
            return 0.0
    
    def add_transaction(self, symbol: str, transaction_type: str, quantity: int, 
                       price: float, amount: float, brokerage_fee: float = 0,
                       order_id: str = None, remarks: str = None):
        """Add new transaction"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            total_cost = amount + brokerage_fee
            
            cursor.execute('''
                INSERT INTO transactions 
                (symbol, transaction_type, quantity, price, amount, brokerage_fee, total_cost, order_id, remarks)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (symbol, transaction_type, quantity, price, amount, brokerage_fee, total_cost, order_id, remarks))
            
            conn.commit()
            conn.close()
            logger.info(f"Transaction added: {transaction_type} {quantity} {symbol} at {price}")
            
        except Exception as e:
            logger.error(f"Error adding transaction: {e}")
            raise
    
    def get_transactions(self, symbol: str = None, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """Get transactions with optional filters"""
        try:
            conn = self.get_connection()
            
            query = "SELECT * FROM transactions WHERE 1=1"
            params = []
            
            if symbol:
                query += " AND symbol = ?"
                params.append(symbol)
            
            if start_date:
                query += " AND date(timestamp) >= ?"
                params.append(start_date)
            
            if end_date:
                query += " AND date(timestamp) <= ?"
                params.append(end_date)
            
            query += " ORDER BY timestamp DESC"
            
            df = pd.read_sql_query(query, conn, params=params)
            conn.close()
            return df
            
        except Exception as e:
            logger.error(f"Error getting transactions: {e}")
            return pd.DataFrame()
    
    def add_stock_price(self, symbol: str, date: str, open_price: float, high_price: float,
                       low_price: float, close_price: float, volume: int):
        """Add stock price data"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO stock_prices 
                (symbol, date, open_price, high_price, low_price, close_price, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (symbol, date, open_price, high_price, low_price, close_price, volume))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error adding stock price: {e}")
            raise
    
    def get_stock_prices(self, symbol: str, days: int = 30) -> pd.DataFrame:
        """Get stock prices for the last N days"""
        try:
            conn = self.get_connection()
            
            query = '''
                SELECT * FROM stock_prices 
                WHERE symbol = ? 
                ORDER BY date DESC 
                LIMIT ?
            '''
            
            df = pd.read_sql_query(query, conn, params=(symbol, days))
            conn.close()
            return df.sort_values('date')
            
        except Exception as e:
            logger.error(f"Error getting stock prices: {e}")
            return pd.DataFrame()
    
    def add_technical_indicators(self, symbol: str, date: str, indicators: Dict[str, float]):
        """Add technical indicators data"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO technical_indicators 
                (symbol, date, rsi, sma_20, sma_50, ema_12, ema_26, macd, macd_signal, bollinger_upper, bollinger_lower)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                symbol, date,
                indicators.get('rsi'),
                indicators.get('sma_20'),
                indicators.get('sma_50'),
                indicators.get('ema_12'),
                indicators.get('ema_26'),
                indicators.get('macd'),
                indicators.get('macd_signal'),
                indicators.get('bollinger_upper'),
                indicators.get('bollinger_lower')
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error adding technical indicators: {e}")
            raise
    
    def add_trading_signal(self, symbol: str, signal_type: str, confidence: float, 
                          price: float, quantity: int = None, remarks: str = None):
        """Add trading signal"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO trading_signals 
                (symbol, signal_type, confidence, price, quantity, remarks)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (symbol, signal_type, confidence, price, quantity, remarks))
            
            conn.commit()
            conn.close()
            logger.info(f"Trading signal added: {signal_type} for {symbol} with confidence {confidence}")
            
        except Exception as e:
            logger.error(f"Error adding trading signal: {e}")
            raise
    
    def get_trading_signals(self, symbol: str = None, executed: bool = None, days: int = 7) -> pd.DataFrame:
        """Get trading signals with optional filters"""
        try:
            conn = self.get_connection()
            
            query = '''
                SELECT * FROM trading_signals 
                WHERE timestamp >= date('now', '-{} days')
            '''.format(days)
            
            params = []
            
            if symbol:
                query += " AND symbol = ?"
                params.append(symbol)
            
            if executed is not None:
                query += " AND executed = ?"
                params.append(executed)
            
            query += " ORDER BY timestamp DESC"
            
            df = pd.read_sql_query(query, conn, params=params)
            conn.close()
            return df
            
        except Exception as e:
            logger.error(f"Error getting trading signals: {e}")
            return pd.DataFrame()
    
    def add_daily_performance(self, date: str, total_value: float, total_pnl: float, 
                             total_pnl_percentage: float, trades_count: int = 0, successful_trades: int = 0):
        """Add daily performance data"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO daily_performance 
                (date, total_value, total_pnl, total_pnl_percentage, trades_count, successful_trades)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (date, total_value, total_pnl, total_pnl_percentage, trades_count, successful_trades))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error adding daily performance: {e}")
            raise
    
    def get_daily_performance(self, days: int = 30) -> pd.DataFrame:
        """Get daily performance for the last N days"""
        try:
            conn = self.get_connection()
            
            query = '''
                SELECT * FROM daily_performance 
                WHERE date >= date('now', '-{} days')
                ORDER BY date DESC
            '''.format(days)
            
            df = pd.read_sql_query(query, conn)
            conn.close()
            return df
            
        except Exception as e:
            logger.error(f"Error getting daily performance: {e}")
            return pd.DataFrame()
    
    def calculate_pnl(self, symbol: str = None) -> Dict[str, float]:
        """Calculate profit and loss for portfolio or specific symbol"""
        try:
            portfolio = self.get_portfolio()
            if portfolio.empty:
                return {'total_pnl': 0.0, 'total_pnl_percentage': 0.0}
            
            if symbol:
                portfolio = portfolio[portfolio['symbol'] == symbol]
                if portfolio.empty:
                    return {'total_pnl': 0.0, 'total_pnl_percentage': 0.0}
            
            total_investment = 0.0
            total_current_value = 0.0
            
            for _, row in portfolio.iterrows():
                investment = row['quantity'] * row['avg_price']
                current_value = row['quantity'] * (row['current_price'] or row['avg_price'])
                
                total_investment += investment
                total_current_value += current_value
            
            total_pnl = total_current_value - total_investment
            total_pnl_percentage = (total_pnl / total_investment * 100) if total_investment > 0 else 0.0
            
            return {
                'total_investment': total_investment,
                'total_current_value': total_current_value,
                'total_pnl': total_pnl,
                'total_pnl_percentage': total_pnl_percentage
            }
            
        except Exception as e:
            logger.error(f"Error calculating PnL: {e}")
            return {'total_pnl': 0.0, 'total_pnl_percentage': 0.0}
    
    def backup_database(self, backup_path: str = None):
        """Create database backup"""
        try:
            if backup_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = f"backup_{timestamp}.db"
            
            import shutil
            shutil.copy2(self.db_path, backup_path)
            logger.info(f"Database backed up to {backup_path}")
            
        except Exception as e:
            logger.error(f"Error backing up database: {e}")
            raise

# Global database instance
db = TradingDatabase()

