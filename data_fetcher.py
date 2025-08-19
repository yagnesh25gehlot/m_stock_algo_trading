"""
Data Fetcher Module for M-Stock Algo Trading
Handles fetching stock data from M-Stock API and fallback sources.
"""

import requests
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from loguru import logger
from config import config
from database import db

class DataFetcher:
    """Data fetcher for stock market data"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        # M-Stock API endpoints (placeholder - replace with actual endpoints)
        self.mstock_base_url = "https://api.mstock.com"  # Replace with actual URL
        self.api_key = config.api_key
        self.api_secret = config.api_secret
        self.access_token = config.access_token
    
    def get_mstock_headers(self) -> Dict[str, str]:
        """Get headers for M-Stock API requests"""
        return {
            'Authorization': f'Bearer {self.access_token}',
            'X-API-Key': self.api_key,
            'Content-Type': 'application/json'
        }
    
    def fetch_stock_data_mstock(self, symbol: str, days: int = 30) -> Optional[pd.DataFrame]:
        """Fetch stock data from M-Stock API"""
        try:
            if not self.api_key or not self.access_token:
                logger.warning("M-Stock API credentials not configured, using fallback")
                return None
            
            # M-Stock API endpoint for historical data
            endpoint = f"{self.mstock_base_url}/api/v1/historical-data"
            params = {
                'symbol': symbol,
                'period': f'{days}d',
                'interval': '1d'
            }
            
            response = self.session.get(
                endpoint,
                headers=self.get_mstock_headers(),
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                df = pd.DataFrame(data['data'])
                df['date'] = pd.to_datetime(df['date'])
                df = df.sort_values('date')
                
                # Store in database
                for _, row in df.iterrows():
                    db.add_stock_price(
                        symbol=symbol,
                        date=row['date'].strftime('%Y-%m-%d'),
                        open_price=row.get('open', 0),
                        high_price=row.get('high', 0),
                        low_price=row.get('low', 0),
                        close_price=row.get('close', 0),
                        volume=row.get('volume', 0)
                    )
                
                logger.info(f"Successfully fetched {len(df)} records for {symbol} from M-Stock")
                return df
            else:
                logger.warning(f"M-Stock API returned status {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching data from M-Stock API: {e}")
            return None
    
    def _normalize_symbol_for_yfinance(self, symbol: str) -> str:
        """Return a yfinance-compatible symbol. Append .NS only for plain Indian tickers.
        If the symbol already contains a suffix or dash (e.g., AAPL, BTC-USD, TCS.NS), keep as-is."""
        try:
            sym = symbol.strip()
            if sym.endswith('.NS') or '.' in sym or '-' in sym:
                return sym
            return f"{sym}.NS"
        except Exception:
            return symbol

    def fetch_stock_data_yfinance(self, symbol: str, days: int = 30) -> Optional[pd.DataFrame]:
        """Fetch stock data from Yahoo Finance as fallback"""
        try:
            # Normalize symbol for Yahoo Finance
            ticker_symbol = self._normalize_symbol_for_yfinance(symbol)
            ticker = yf.Ticker(ticker_symbol)
            
            # Get historical data
            df = ticker.history(period=f"{days}d")
            
            if df.empty:
                logger.warning(f"No data found for {symbol} on Yahoo Finance")
                return None
            
            # Reset index to make date a column
            df = df.reset_index()
            df['Date'] = pd.to_datetime(df['Date'])
            
            # Rename columns to match our database schema
            df = df.rename(columns={
                'Date': 'date',
                'Open': 'open_price',
                'High': 'high_price',
                'Low': 'low_price',
                'Close': 'close_price',
                'Volume': 'volume'
            })
            
            # Store in database
            for _, row in df.iterrows():
                db.add_stock_price(
                    symbol=symbol,
                    date=row['date'].strftime('%Y-%m-%d'),
                    open_price=row['open_price'],
                    high_price=row['high_price'],
                    low_price=row['low_price'],
                    close_price=row['close_price'],
                    volume=row['volume']
                )
            
            logger.info(f"Successfully fetched {len(df)} records for {symbol} from Yahoo Finance")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching data from Yahoo Finance: {e}")
            return None
    
    def fetch_stock_data(self, symbol: str, days: int = 30) -> Optional[pd.DataFrame]:
        """Fetch stock data with fallback mechanism"""
        try:
            # Try M-Stock API first
            df = self.fetch_stock_data_mstock(symbol, days)
            
            if df is None or df.empty:
                # Fallback to Yahoo Finance
                logger.info(f"Falling back to Yahoo Finance for {symbol}")
                df = self.fetch_stock_data_yfinance(symbol, days)
            
            if df is None or df.empty:
                # Try to get from database
                logger.info(f"Trying to get data from database for {symbol}")
                df = db.get_stock_prices(symbol, days)
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching stock data for {symbol}: {e}")
            return None
    
    def get_current_price_mstock(self, symbol: str) -> Optional[float]:
        """Get current stock price from M-Stock API"""
        try:
            if not self.api_key or not self.access_token:
                return None
            
            endpoint = f"{self.mstock_base_url}/api/v1/quote"
            params = {'symbol': symbol}
            
            response = self.session.get(
                endpoint,
                headers=self.get_mstock_headers(),
                params=params,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('lastPrice', 0)
            else:
                return None
                
        except Exception as e:
            logger.error(f"Error getting current price from M-Stock: {e}")
            return None
    
    def get_current_price_yfinance(self, symbol: str) -> Optional[float]:
        """Get current stock price from Yahoo Finance"""
        try:
            ticker_symbol = self._normalize_symbol_for_yfinance(symbol)
            ticker = yf.Ticker(ticker_symbol)
            
            # Try fast_info first
            current_price = None
            try:
                fast = getattr(ticker, 'fast_info', None)
                if fast is not None:
                    current_price = getattr(fast, 'last_price', None) or getattr(fast, 'lastPrice', None)
            except Exception:
                current_price = None

            # Fallback to info
            if not current_price or current_price <= 0:
                try:
                    info = ticker.info
                    current_price = info.get('regularMarketPrice', 0)
                except Exception:
                    current_price = None

            # Fallback to minute history last close
            if not current_price or current_price <= 0:
                try:
                    hist = ticker.history(period='1d', interval='1m')
                    if hist is not None and not hist.empty:
                        current_price = float(hist['Close'].iloc[-1])
                except Exception:
                    current_price = None
            
            if current_price and current_price > 0:
                return float(current_price)
            return None
                
        except Exception as e:
            logger.error(f"Error getting current price from Yahoo Finance: {e}")
            return None
    
    def get_current_price(self, symbol: str) -> Optional[float]:
        """Get current stock price with fallback"""
        try:
            # Try M-Stock API first
            price = self.get_current_price_mstock(symbol)
            
            if price is None or price <= 0:
                # Fallback to Yahoo Finance
                price = self.get_current_price_yfinance(symbol)
            
            if price and price > 0:
                # Update portfolio with current price
                portfolio = db.get_portfolio()
                if not portfolio.empty:
                    symbol_portfolio = portfolio[portfolio['symbol'] == symbol]
                    if not symbol_portfolio.empty:
                        db.add_portfolio_entry(
                            symbol=symbol,
                            quantity=symbol_portfolio.iloc[0]['quantity'],
                            avg_price=symbol_portfolio.iloc[0]['avg_price'],
                            current_price=price
                        )
                
                logger.info(f"Current price for {symbol}: {price}")
                return price
            else:
                logger.warning(f"Could not get current price for {symbol}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting current price for {symbol}: {e}")
            return None
    
    def get_portfolio_from_mstock(self) -> Optional[pd.DataFrame]:
        """Get portfolio data from M-Stock API"""
        try:
            if not self.api_key or not self.access_token:
                logger.warning("M-Stock API credentials not configured")
                return None
            
            endpoint = f"{self.mstock_base_url}/api/v1/portfolio"
            
            response = self.session.get(
                endpoint,
                headers=self.get_mstock_headers(),
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                portfolio_data = []
                
                for holding in data.get('holdings', []):
                    portfolio_data.append({
                        'symbol': holding.get('symbol'),
                        'quantity': holding.get('quantity', 0),
                        'avg_price': holding.get('averagePrice', 0),
                        'current_price': holding.get('lastPrice', 0)
                    })
                
                df = pd.DataFrame(portfolio_data)
                
                # Store in database
                for _, row in df.iterrows():
                    db.add_portfolio_entry(
                        symbol=row['symbol'],
                        quantity=row['quantity'],
                        avg_price=row['avg_price'],
                        current_price=row['current_price']
                    )
                
                logger.info(f"Successfully fetched portfolio with {len(df)} holdings from M-Stock")
                return df
            else:
                logger.warning(f"M-Stock API returned status {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching portfolio from M-Stock: {e}")
            return None
    
    def get_account_balance_mstock(self) -> Optional[Dict[str, float]]:
        """Get account balance from M-Stock API"""
        try:
            if not self.api_key or not self.access_token:
                return None
            
            endpoint = f"{self.mstock_base_url}/api/v1/account"
            
            response = self.session.get(
                endpoint,
                headers=self.get_mstock_headers(),
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    'available_balance': data.get('availableBalance', 0),
                    'used_margin': data.get('usedMargin', 0),
                    'total_balance': data.get('totalBalance', 0)
                }
            else:
                return None
                
        except Exception as e:
            logger.error(f"Error fetching account balance from M-Stock: {e}")
            return None
    
    def update_all_stock_prices(self):
        """Update current prices for all stocks in portfolio"""
        try:
            portfolio = db.get_portfolio()
            
            if portfolio.empty:
                logger.info("No stocks in portfolio to update")
                return
            
            for _, row in portfolio.iterrows():
                symbol = row['symbol']
                current_price = self.get_current_price(symbol)
                
                if current_price:
                    # Update portfolio entry with new current price
                    db.add_portfolio_entry(
                        symbol=symbol,
                        quantity=row['quantity'],
                        avg_price=row['avg_price'],
                        current_price=current_price
                    )
            
            logger.info("Updated current prices for all stocks in portfolio")
            
        except Exception as e:
            logger.error(f"Error updating stock prices: {e}")
    
    def fetch_market_data(self, symbols: List[str] = None) -> Dict[str, pd.DataFrame]:
        """Fetch market data for multiple symbols"""
        try:
            if symbols is None:
                symbols = config.stocks_to_trade
            
            market_data = {}
            
            for symbol in symbols:
                df = self.fetch_stock_data(symbol, days=50)  # Get 50 days for technical analysis
                if df is not None and not df.empty:
                    market_data[symbol] = df
                    logger.info(f"Fetched data for {symbol}: {len(df)} records")
                else:
                    logger.warning(f"Could not fetch data for {symbol}")
            
            return market_data
            
        except Exception as e:
            logger.error(f"Error fetching market data: {e}")
            return {}
    
    def validate_data_quality(self, df: pd.DataFrame, symbol: str) -> bool:
        """Validate the quality of fetched data"""
        try:
            if df is None or df.empty:
                logger.warning(f"No data available for {symbol}")
                return False
            
            # Check for missing values
            missing_values = df.isnull().sum()
            if missing_values.sum() > 0:
                logger.warning(f"Missing values in {symbol} data: {missing_values.to_dict()}")
            
            # Check for zero or negative prices
            price_columns = ['open_price', 'high_price', 'low_price', 'close_price']
            for col in price_columns:
                if col in df.columns:
                    zero_prices = (df[col] <= 0).sum()
                    if zero_prices > 0:
                        logger.warning(f"{zero_prices} zero/negative prices found in {col} for {symbol}")
            
            # Check for reasonable price ranges
            if 'close_price' in df.columns:
                min_price = df['close_price'].min()
                max_price = df['close_price'].max()
                if min_price <= 0 or max_price > 100000:  # Reasonable range for Indian stocks
                    logger.warning(f"Unusual price range for {symbol}: {min_price} to {max_price}")
            
            # Check for sufficient data points
            if len(df) < 10:
                logger.warning(f"Insufficient data points for {symbol}: {len(df)}")
                return False
            
            logger.info(f"Data quality check passed for {symbol}")
            return True
            
        except Exception as e:
            logger.error(f"Error validating data quality for {symbol}: {e}")
            return False

# Global data fetcher instance
data_fetcher = DataFetcher()

