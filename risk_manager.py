"""
Risk Management Module for M-Stock Algo Trading
Handles position sizing, stop losses, and risk controls.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from loguru import logger
from config import config
from database import db

class RiskManager:
    """Risk management and position sizing"""
    
    def __init__(self):
        self.daily_loss_limit = config.max_daily_loss
        self.portfolio_risk_limit = config.max_portfolio_risk
        self.max_position_size = config.max_position_size
        self.stop_loss_percentage = config.stop_loss_percentage
        self.take_profit_percentage = config.take_profit_percentage
    
    def calculate_position_size(self, symbol: str, signal_confidence: float, 
                              current_price: float, available_balance: float) -> Dict[str, Any]:
        """Calculate optimal position size based on risk parameters"""
        try:
            total_portfolio_value = db.get_portfolio_value()

            # Cap by global budget and per-order limit
            max_position_value = min(
                available_balance * self.max_position_size,
                total_portfolio_value * self.max_position_size if total_portfolio_value > 0 else available_balance * self.max_position_size,
                config.max_order_value
            )

            # Adjust by confidence
            confidence_multiplier = min(max(signal_confidence, 0.0), 1.0)
            adjusted_position_value = max_position_value * confidence_multiplier

            # Enforce minimum order value
            if adjusted_position_value < config.min_order_value:
                adjusted_position_value = 0

            quantity = int(adjusted_position_value / current_price) if current_price > 0 else 0
            actual_position_value = quantity * current_price

            brokerage_fee = config.brokerage_fee
            stt = actual_position_value * config.stt
            gst = brokerage_fee * config.gst
            exchange_fee = actual_position_value * config.exchange_fee
            sebi_fee = actual_position_value * config.sebi_fee
            total_transaction_cost = brokerage_fee + stt + gst + exchange_fee + sebi_fee

            total_required = actual_position_value + total_transaction_cost
            if total_required > available_balance:
                adjusted_position_value = max(available_balance - total_transaction_cost, 0)
                quantity = int(adjusted_position_value / current_price) if current_price > 0 else 0
                actual_position_value = quantity * current_price

            return {
                'quantity': quantity,
                'position_value': actual_position_value,
                'transaction_cost': total_transaction_cost,
                'total_cost': actual_position_value + total_transaction_cost,
                'confidence_multiplier': confidence_multiplier,
                'max_position_value': max_position_value
            }
        except Exception as e:
            logger.error(f"Error calculating position size for {symbol}: {e}")
            return {
                'quantity': 0,
                'position_value': 0,
                'transaction_cost': 0,
                'total_cost': 0,
                'confidence_multiplier': 0,
                'max_position_value': 0
            }
    
    def calculate_stop_loss_price(self, entry_price: float, signal_type: str) -> float:
        try:
            if signal_type == 'BUY':
                stop_loss_price = entry_price * (1 - self.stop_loss_percentage)
            elif signal_type == 'SELL':
                stop_loss_price = entry_price * (1 + self.stop_loss_percentage)
            else:
                stop_loss_price = entry_price
            return round(stop_loss_price, 2)
        except Exception as e:
            logger.error(f"Error calculating stop loss price: {e}")
            return entry_price
    
    def calculate_take_profit_price(self, entry_price: float, signal_type: str) -> float:
        try:
            if signal_type == 'BUY':
                take_profit_price = entry_price * (1 + self.take_profit_percentage)
            elif signal_type == 'SELL':
                take_profit_price = entry_price * (1 - self.take_profit_percentage)
            else:
                take_profit_price = entry_price
            return round(take_profit_price, 2)
        except Exception as e:
            logger.error(f"Error calculating take profit price: {e}")
            return entry_price
    
    def check_daily_loss_limit(self) -> bool:
        try:
            today = datetime.now().strftime('%Y-%m-%d')
            daily_performance = db.get_daily_performance(days=1)
            if not daily_performance.empty:
                today_performance = daily_performance[daily_performance['date'] == today]
                if not today_performance.empty:
                    daily_pnl_percentage = today_performance.iloc[0]['total_pnl_percentage']
                    if daily_pnl_percentage < -self.daily_loss_limit * 100:
                        logger.warning(f"Daily loss limit reached: {daily_pnl_percentage:.2f}%")
                        return False
            return True
        except Exception as e:
            logger.error(f"Error checking daily loss limit: {e}")
            return True
    
    def check_portfolio_risk(self) -> bool:
        try:
            portfolio = db.get_portfolio()
            if portfolio.empty:
                return True
            total_portfolio_value = db.get_portfolio_value()
            total_investment = float((portfolio['quantity'] * portfolio['avg_price']).sum())
            if total_investment > 0:
                portfolio_risk = (total_portfolio_value - total_investment) / total_investment
                if abs(portfolio_risk) > self.portfolio_risk_limit:
                    logger.warning(f"Portfolio risk limit exceeded: {portfolio_risk:.2f}")
                    return False
            return True
        except Exception as e:
            logger.error(f"Error checking portfolio risk: {e}")
            return True
    
    def validate_trade(self, symbol: str, signal_type: str, quantity: int, 
                      price: float, available_balance: float) -> Dict[str, Any]:
        """Validate if a trade meets all risk management criteria"""
        try:
            validation_result = {
                'is_valid': True,
                'reasons': [],
                'warnings': []
            }

            # Behavior flags
            if signal_type == 'BUY' and not config.allow_buy:
                validation_result['is_valid'] = False
                validation_result['reasons'].append("Buying is disabled by configuration")

            # Holdings info for SELL checks
            portfolio = db.get_portfolio()
            holding_row = None
            if not portfolio.empty:
                holding = portfolio[portfolio['symbol'] == symbol]
                if not holding.empty:
                    holding_row = holding.iloc[0]

            # Amount-based checks
            total_cost = quantity * price
            if signal_type == 'BUY' and total_cost > available_balance:
                validation_result['is_valid'] = False
                validation_result['reasons'].append(f"Insufficient balance: Required {total_cost:.2f}, Available {available_balance:.2f}")

            if total_cost < config.min_order_value:
                validation_result['is_valid'] = False
                validation_result['reasons'].append(f"Order value {total_cost:.2f} below minimum {config.min_order_value:.2f}")

            if total_cost > config.max_order_value:
                validation_result['is_valid'] = False
                validation_result['reasons'].append(f"Order value {total_cost:.2f} exceeds maximum {config.max_order_value:.2f}")

            # SELL safeguards: avoid selling at loss unless allowed or profit threshold met
            if signal_type == 'SELL':
                if holding_row is None or holding_row['quantity'] <= 0:
                    validation_result['is_valid'] = False
                    validation_result['reasons'].append(f"No shares to sell for {symbol}")
                else:
                    avg_price = float(holding_row['avg_price'])
                    if not config.allow_sell_at_loss:
                        min_ok_price = avg_price * (1 + config.min_profit_percentage_to_sell)
                        if price < min_ok_price:
                            validation_result['is_valid'] = False
                            validation_result['reasons'].append(
                                f"Selling below target profit disabled (avg {avg_price:.2f}, target {min_ok_price:.2f}, price {price:.2f})"
                            )

            # Market hours warning
            current_time = datetime.now().time()
            market_open = datetime.strptime(config.market_open_time, "%H:%M").time()
            market_close = datetime.strptime(config.market_close_time, "%H:%M").time()
            if current_time < market_open or current_time > market_close:
                validation_result['warnings'].append("Outside market hours")

            # Global risk gates
            if not self.check_daily_loss_limit():
                validation_result['is_valid'] = False
                validation_result['reasons'].append("Daily loss limit reached")

            if not self.check_portfolio_risk():
                validation_result['warnings'].append("Portfolio risk limit exceeded")

            return validation_result
        except Exception as e:
            logger.error(f"Error validating trade: {e}")
            return {
                'is_valid': False,
                'reasons': [f"Validation error: {str(e)}"],
                'warnings': []
            }
    
    def calculate_portfolio_metrics(self) -> Dict[str, float]:
        try:
            portfolio = db.get_portfolio()
            if portfolio.empty:
                return {
                    'total_value': 0.0,
                    'total_investment': 0.0,
                    'total_pnl': 0.0,
                    'total_pnl_percentage': 0.0,
                    'max_drawdown': 0.0,
                    'volatility': 0.0,
                    'sharpe_ratio': 0.0
                }
            current_values = portfolio['quantity'] * portfolio['current_price'].fillna(portfolio['avg_price'])
            investments = portfolio['quantity'] * portfolio['avg_price']
            total_value = float(current_values.sum())
            total_investment = float(investments.sum())
            pnls = (current_values - investments).values
            total_pnl = float(total_value - total_investment)
            total_pnl_percentage = (total_pnl / total_investment * 100) if total_investment > 0 else 0.0
            volatility = float(np.std(pnls)) if len(pnls) > 1 else 0.0
            sharpe_ratio = (total_pnl / volatility) if volatility > 0 else 0.0
            max_drawdown = (min(pnls) / total_investment * 100) if total_investment > 0 and len(pnls) > 0 else 0.0
            return {
                'total_value': total_value,
                'total_investment': total_investment,
                'total_pnl': total_pnl,
                'total_pnl_percentage': total_pnl_percentage,
                'max_drawdown': max_drawdown,
                'volatility': volatility,
                'sharpe_ratio': sharpe_ratio
            }
        except Exception as e:
            logger.error(f"Error calculating portfolio metrics: {e}")
            return {
                'total_value': 0.0,
                'total_investment': 0.0,
                'total_pnl': 0.0,
                'total_pnl_percentage': 0.0,
                'max_drawdown': 0.0,
                'volatility': 0.0,
                'sharpe_ratio': 0.0
            }

# Global risk manager instance
risk_manager = RiskManager()
