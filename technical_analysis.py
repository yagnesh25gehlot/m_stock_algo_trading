"""
Technical Analysis Module for M-Stock Algo Trading
Handles calculation of technical indicators and signal generation.
"""

import pandas as pd
import numpy as np
import ta
from typing import Dict, List, Optional, Tuple, Any
from loguru import logger
from config import config
from database import db

class TechnicalAnalysis:
    """Technical analysis and signal generation"""
    
    def __init__(self):
        self.indicators = {}
    
    def calculate_rsi(self, df: pd.DataFrame, period: int = None) -> pd.Series:
        """Calculate Relative Strength Index"""
        try:
            period = period or config.rsi_period
            rsi = ta.momentum.RSIIndicator(df['close_price'], window=period)
            return rsi.rsi()
        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return pd.Series([np.nan] * len(df))
    
    def calculate_sma(self, df: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Simple Moving Average"""
        try:
            return df['close_price'].rolling(window=period).mean()
        except Exception as e:
            logger.error(f"Error calculating SMA: {e}")
            return pd.Series([np.nan] * len(df))
    
    def calculate_ema(self, df: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Exponential Moving Average"""
        try:
            return df['close_price'].ewm(span=period).mean()
        except Exception as e:
            logger.error(f"Error calculating EMA: {e}")
            return pd.Series([np.nan] * len(df))
    
    def calculate_macd(self, df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate MACD"""
        try:
            macd_indicator = ta.trend.MACD(df['close_price'], window_fast=fast, window_slow=slow, window_sign=signal)
            return macd_indicator.macd(), macd_indicator.macd_signal(), macd_indicator.macd_diff()
        except Exception as e:
            logger.error(f"Error calculating MACD: {e}")
            nan_series = pd.Series([np.nan] * len(df))
            return nan_series, nan_series, nan_series
    
    def calculate_bollinger_bands(self, df: pd.DataFrame, period: int = 20, std_dev: float = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate Bollinger Bands"""
        try:
            bb_indicator = ta.volatility.BollingerBands(df['close_price'], window=period, window_dev=std_dev)
            return bb_indicator.bollinger_hband(), bb_indicator.bollinger_lband(), bb_indicator.bollinger_mavg()
        except Exception as e:
            logger.error(f"Error calculating Bollinger Bands: {e}")
            nan_series = pd.Series([np.nan] * len(df))
            return nan_series, nan_series, nan_series
    
    def calculate_stochastic(self, df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
        """Calculate Stochastic Oscillator"""
        try:
            stoch_indicator = ta.momentum.StochasticOscillator(df['high_price'], df['low_price'], df['close_price'], 
                                                             window=k_period, smooth_window=d_period)
            return stoch_indicator.stoch(), stoch_indicator.stoch_signal()
        except Exception as e:
            logger.error(f"Error calculating Stochastic: {e}")
            nan_series = pd.Series([np.nan] * len(df))
            return nan_series, nan_series
    
    def calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range"""
        try:
            atr_indicator = ta.volatility.AverageTrueRange(df['high_price'], df['low_price'], df['close_price'], window=period)
            return atr_indicator.average_true_range()
        except Exception as e:
            logger.error(f"Error calculating ATR: {e}")
            return pd.Series([np.nan] * len(df))
    
    def calculate_all_indicators(self, df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """Calculate all technical indicators for a stock"""
        try:
            if df.empty:
                logger.warning(f"No data available for {symbol}")
                return df
            
            # Make a copy to avoid modifying original data
            df_indicators = df.copy()
            
            # Calculate basic indicators
            df_indicators['rsi'] = self.calculate_rsi(df_indicators)
            df_indicators['sma_20'] = self.calculate_sma(df_indicators, config.sma_short)
            df_indicators['sma_50'] = self.calculate_sma(df_indicators, config.sma_long)
            df_indicators['ema_12'] = self.calculate_ema(df_indicators, config.ema_short)
            df_indicators['ema_26'] = self.calculate_ema(df_indicators, config.ema_long)
            
            # Calculate MACD
            macd, macd_signal, macd_diff = self.calculate_macd(df_indicators)
            df_indicators['macd'] = macd
            df_indicators['macd_signal'] = macd_signal
            df_indicators['macd_diff'] = macd_diff
            
            # Calculate Bollinger Bands
            bb_upper, bb_lower, bb_middle = self.calculate_bollinger_bands(df_indicators)
            df_indicators['bollinger_upper'] = bb_upper
            df_indicators['bollinger_lower'] = bb_lower
            df_indicators['bollinger_middle'] = bb_middle
            
            # Calculate Stochastic
            stoch_k, stoch_d = self.calculate_stochastic(df_indicators)
            df_indicators['stoch_k'] = stoch_k
            df_indicators['stoch_d'] = stoch_d
            
            # Calculate ATR
            df_indicators['atr'] = self.calculate_atr(df_indicators)
            
            # Calculate price changes
            df_indicators['price_change'] = df_indicators['close_price'].pct_change()
            df_indicators['price_change_5d'] = df_indicators['close_price'].pct_change(periods=5)
            
            # Calculate volume indicators
            df_indicators['volume_sma'] = df_indicators['volume'].rolling(window=20).mean()
            df_indicators['volume_ratio'] = df_indicators['volume'] / df_indicators['volume_sma']
            
            # Store indicators in database
            self._store_indicators(df_indicators, symbol)
            
            logger.info(f"Calculated all indicators for {symbol}")
            return df_indicators
            
        except Exception as e:
            logger.error(f"Error calculating indicators for {symbol}: {e}")
            return df
    
    def _store_indicators(self, df: pd.DataFrame, symbol: str):
        """Store technical indicators in database"""
        try:
            for _, row in df.iterrows():
                if pd.notna(row['date']):
                    indicators = {
                        'rsi': row.get('rsi'),
                        'sma_20': row.get('sma_20'),
                        'sma_50': row.get('sma_50'),
                        'ema_12': row.get('ema_12'),
                        'ema_26': row.get('ema_26'),
                        'macd': row.get('macd'),
                        'macd_signal': row.get('macd_signal'),
                        'bollinger_upper': row.get('bollinger_upper'),
                        'bollinger_lower': row.get('bollinger_lower')
                    }
                    
                    db.add_technical_indicators(
                        symbol=symbol,
                        date=row['date'].strftime('%Y-%m-%d'),
                        indicators=indicators
                    )
        except Exception as e:
            logger.error(f"Error storing indicators for {symbol}: {e}")
    
    def generate_momentum_signals(self, df: pd.DataFrame, symbol: str) -> Dict[str, Any]:
        """Generate momentum-based trading signals"""
        try:
            if df.empty or len(df) < 50:
                return {'signal': 'HOLD', 'confidence': 0.0, 'reason': 'Insufficient data'}
            
            current_price = df['close_price'].iloc[-1]
            rsi = df['rsi'].iloc[-1]
            macd = df['macd'].iloc[-1]
            macd_signal = df['macd_signal'].iloc[-1]
            macd_diff = df['macd_diff'].iloc[-1]
            
            signals = []
            confidence_factors = []
            
            # RSI signals
            if pd.notna(rsi):
                if rsi < config.rsi_oversold:
                    signals.append('BUY')
                    confidence_factors.append(0.8)
                elif rsi > config.rsi_overbought:
                    signals.append('SELL')
                    confidence_factors.append(0.8)
                else:
                    signals.append('HOLD')
                    confidence_factors.append(0.5)
            
            # MACD signals
            if pd.notna(macd) and pd.notna(macd_signal):
                if macd > macd_signal and macd_diff > 0:
                    signals.append('BUY')
                    confidence_factors.append(0.7)
                elif macd < macd_signal and macd_diff < 0:
                    signals.append('SELL')
                    confidence_factors.append(0.7)
                else:
                    signals.append('HOLD')
                    confidence_factors.append(0.4)
            
            # Moving average signals
            sma_20 = df['sma_20'].iloc[-1]
            sma_50 = df['sma_50'].iloc[-1]
            
            if pd.notna(sma_20) and pd.notna(sma_50):
                if current_price > sma_20 > sma_50:
                    signals.append('BUY')
                    confidence_factors.append(0.6)
                elif current_price < sma_20 < sma_50:
                    signals.append('SELL')
                    confidence_factors.append(0.6)
                else:
                    signals.append('HOLD')
                    confidence_factors.append(0.3)
            
            # Determine final signal
            if not signals:
                return {'signal': 'HOLD', 'confidence': 0.0, 'reason': 'No signals generated'}
            
            # Count signal types
            buy_count = signals.count('BUY')
            sell_count = signals.count('SELL')
            hold_count = signals.count('HOLD')
            
            # Calculate average confidence
            avg_confidence = np.mean(confidence_factors) if confidence_factors else 0.0
            
            # Determine final signal based on majority
            if buy_count > sell_count and buy_count > hold_count:
                final_signal = 'BUY'
                confidence = avg_confidence * (buy_count / len(signals))
            elif sell_count > buy_count and sell_count > hold_count:
                final_signal = 'SELL'
                confidence = avg_confidence * (sell_count / len(signals))
            else:
                final_signal = 'HOLD'
                confidence = avg_confidence * (hold_count / len(signals))
            
            reason = f"Momentum signals: BUY={buy_count}, SELL={sell_count}, HOLD={hold_count}"
            
            return {
                'signal': final_signal,
                'confidence': min(confidence, 1.0),
                'reason': reason,
                'price': current_price,
                'indicators': {
                    'rsi': rsi,
                    'macd': macd,
                    'macd_signal': macd_signal,
                    'sma_20': sma_20,
                    'sma_50': sma_50
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating momentum signals for {symbol}: {e}")
            return {'signal': 'HOLD', 'confidence': 0.0, 'reason': f'Error: {str(e)}'}
    
    def generate_mean_reversion_signals(self, df: pd.DataFrame, symbol: str) -> Dict[str, Any]:
        """Generate mean reversion trading signals"""
        try:
            if df.empty or len(df) < 50:
                return {'signal': 'HOLD', 'confidence': 0.0, 'reason': 'Insufficient data'}
            
            current_price = df['close_price'].iloc[-1]
            bb_upper = df['bollinger_upper'].iloc[-1]
            bb_lower = df['bollinger_lower'].iloc[-1]
            bb_middle = df['bollinger_middle'].iloc[-1]
            rsi = df['rsi'].iloc[-1]
            stoch_k = df['stoch_k'].iloc[-1]
            
            signals = []
            confidence_factors = []
            
            # Bollinger Bands signals
            if pd.notna(bb_upper) and pd.notna(bb_lower):
                bb_position = (current_price - bb_lower) / (bb_upper - bb_lower)
                
                if bb_position < 0.2:  # Near lower band
                    signals.append('BUY')
                    confidence_factors.append(0.8)
                elif bb_position > 0.8:  # Near upper band
                    signals.append('SELL')
                    confidence_factors.append(0.8)
                else:
                    signals.append('HOLD')
                    confidence_factors.append(0.4)
            
            # RSI mean reversion
            if pd.notna(rsi):
                if rsi < 30:
                    signals.append('BUY')
                    confidence_factors.append(0.7)
                elif rsi > 70:
                    signals.append('SELL')
                    confidence_factors.append(0.7)
                else:
                    signals.append('HOLD')
                    confidence_factors.append(0.3)
            
            # Stochastic mean reversion
            if pd.notna(stoch_k):
                if stoch_k < 20:
                    signals.append('BUY')
                    confidence_factors.append(0.6)
                elif stoch_k > 80:
                    signals.append('SELL')
                    confidence_factors.append(0.6)
                else:
                    signals.append('HOLD')
                    confidence_factors.append(0.2)
            
            # Determine final signal
            if not signals:
                return {'signal': 'HOLD', 'confidence': 0.0, 'reason': 'No signals generated'}
            
            buy_count = signals.count('BUY')
            sell_count = signals.count('SELL')
            hold_count = signals.count('HOLD')
            
            avg_confidence = np.mean(confidence_factors) if confidence_factors else 0.0
            
            if buy_count > sell_count and buy_count > hold_count:
                final_signal = 'BUY'
                confidence = avg_confidence * (buy_count / len(signals))
            elif sell_count > buy_count and sell_count > hold_count:
                final_signal = 'SELL'
                confidence = avg_confidence * (sell_count / len(signals))
            else:
                final_signal = 'HOLD'
                confidence = avg_confidence * (hold_count / len(signals))
            
            reason = f"Mean reversion signals: BUY={buy_count}, SELL={sell_count}, HOLD={hold_count}"
            
            return {
                'signal': final_signal,
                'confidence': min(confidence, 1.0),
                'reason': reason,
                'price': current_price,
                'indicators': {
                    'bb_position': bb_position if 'bb_position' in locals() else None,
                    'rsi': rsi,
                    'stoch_k': stoch_k
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating mean reversion signals for {symbol}: {e}")
            return {'signal': 'HOLD', 'confidence': 0.0, 'reason': f'Error: {str(e)}'}
    
    def generate_hybrid_signals(self, df: pd.DataFrame, symbol: str) -> Dict[str, Any]:
        """Generate hybrid trading signals combining momentum and mean reversion"""
        try:
            if df.empty or len(df) < 50:
                return {'signal': 'HOLD', 'confidence': 0.0, 'reason': 'Insufficient data'}
            
            # Get signals from both strategies
            momentum_signal = self.generate_momentum_signals(df, symbol)
            mean_reversion_signal = self.generate_mean_reversion_signals(df, symbol)
            
            # Combine signals with weights
            momentum_weight = 0.6
            mean_reversion_weight = 0.4
            
            # Calculate weighted confidence
            total_confidence = (
                momentum_signal['confidence'] * momentum_weight +
                mean_reversion_signal['confidence'] * mean_reversion_weight
            )
            
            # Determine final signal based on agreement
            if (momentum_signal['signal'] == mean_reversion_signal['signal'] and 
                momentum_signal['signal'] != 'HOLD'):
                final_signal = momentum_signal['signal']
                confidence = total_confidence * 1.2  # Boost confidence for agreement
            elif momentum_signal['confidence'] > mean_reversion_signal['confidence']:
                final_signal = momentum_signal['signal']
                confidence = total_confidence
            else:
                final_signal = mean_reversion_signal['signal']
                confidence = total_confidence
            
            reason = f"Hybrid: Momentum={momentum_signal['signal']}({momentum_signal['confidence']:.2f}), " \
                    f"Mean Reversion={mean_reversion_signal['signal']}({mean_reversion_signal['confidence']:.2f})"
            
            return {
                'signal': final_signal,
                'confidence': min(confidence, 1.0),
                'reason': reason,
                'price': momentum_signal.get('price', 0),
                'momentum_signal': momentum_signal,
                'mean_reversion_signal': mean_reversion_signal
            }
            
        except Exception as e:
            logger.error(f"Error generating hybrid signals for {symbol}: {e}")
            return {'signal': 'HOLD', 'confidence': 0.0, 'reason': f'Error: {str(e)}'}
    
    def generate_signals(self, df: pd.DataFrame, symbol: str, algorithm_type: str = None) -> Dict[str, Any]:
        """Generate trading signals based on specified algorithm"""
        try:
            algorithm_type = algorithm_type or config.algorithm_type
            
            if algorithm_type == 'momentum':
                return self.generate_momentum_signals(df, symbol)
            elif algorithm_type == 'mean_reversion':
                return self.generate_mean_reversion_signals(df, symbol)
            elif algorithm_type == 'hybrid':
                return self.generate_hybrid_signals(df, symbol)
            else:
                logger.warning(f"Unknown algorithm type: {algorithm_type}, using hybrid")
                return self.generate_hybrid_signals(df, symbol)
                
        except Exception as e:
            logger.error(f"Error generating signals for {symbol}: {e}")
            return {'signal': 'HOLD', 'confidence': 0.0, 'reason': f'Error: {str(e)}'}

# Global technical analysis instance
technical_analysis = TechnicalAnalysis()

