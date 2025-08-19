"""
Trading Engine Module for M-Stock Algo Trading
Main trading engine that orchestrates the entire trading process.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Any
from loguru import logger
from config import config
from database import db
from data_fetcher import data_fetcher
from technical_analysis import technical_analysis
from risk_manager import risk_manager

class TradingEngine:
    """Main trading engine for M-Stock algo trading"""
    
    def __init__(self):
        self.is_running = False
        self.last_execution_time = None
        self.trading_session = None
    
    def initialize_trading_session(self):
        try:
            logger.info("Initializing trading session...")
            data_fetcher.update_all_stock_prices()
            portfolio_metrics = risk_manager.calculate_portfolio_metrics()
            self.trading_session = {
                'start_time': datetime.now(),
                'portfolio_initial': portfolio_metrics
            }
            logger.info("Trading session initialized")
        except Exception as e:
            logger.error(f"Error initializing trading session: {e}")
            raise

    def analyze_stock(self, symbol: str) -> Dict[str, Any]:
        try:
            df = data_fetcher.fetch_stock_data(symbol, days=50)
            if df is None or df.empty:
                return {'symbol': symbol, 'signal': 'HOLD', 'confidence': 0.0, 'reason': 'No data available', 'price': 0.0}
            df_with_indicators = technical_analysis.calculate_all_indicators(df, symbol)
            signal_data = technical_analysis.generate_signals(df_with_indicators, symbol)
            current_price = data_fetcher.get_current_price(symbol)
            if current_price:
                signal_data['price'] = current_price
            signal_data['symbol'] = symbol
            logger.info(f"Analysis: {symbol} => {signal_data['signal']} ({signal_data['confidence']:.2f}) @ {signal_data.get('price', 0)}")
            return signal_data
        except Exception as e:
            logger.error(f"Error analyzing stock {symbol}: {e}")
            return {'symbol': symbol, 'signal': 'HOLD', 'confidence': 0.0, 'reason': f'Analysis error: {str(e)}', 'price': 0.0}

    def analyze_all_stocks(self) -> List[Dict[str, Any]]:
        try:
            results = []
            for symbol in config.stocks_to_trade:
                results.append(self.analyze_stock(symbol))
            return results
        except Exception as e:
            logger.error(f"Error analyzing all stocks: {e}")
            return []

    def execute_trade(self, signal_data: Dict[str, Any], available_balance: float) -> Dict[str, Any]:
        try:
            symbol = signal_data['symbol']
            signal_type = signal_data['signal']
            confidence = signal_data['confidence']
            price = signal_data['price']

            if signal_type == 'HOLD' or confidence < config.confidence_threshold:
                return {'executed': False, 'reason': f'Signal: {signal_type}, Confidence: {confidence:.2f}'}

            # Determine quantity
            if signal_type == 'SELL':
                portfolio = db.get_portfolio()
                holding_qty = 0
                if not portfolio.empty:
                    row = portfolio[portfolio['symbol'] == symbol]
                    if not row.empty:
                        holding_qty = int(row.iloc[0]['quantity'])
                if holding_qty <= 0:
                    return {'executed': False, 'reason': 'No holdings to sell'}
                quantity = max(1, int(holding_qty * max(min(confidence, 1.0), 0.1)))
                quantity = min(quantity, holding_qty)
                position_value = quantity * price
                # Compute costs
                brokerage_fee = config.brokerage_fee
                stt = position_value * config.stt
                gst = brokerage_fee * config.gst
                exchange_fee = position_value * config.exchange_fee
                sebi_fee = position_value * config.sebi_fee
                transaction_cost = brokerage_fee + stt + gst + exchange_fee + sebi_fee
                total_cost = position_value + transaction_cost
            else:
                # BUY sizing
                position_data = risk_manager.calculate_position_size(symbol, confidence, price, available_balance)
                quantity = position_data['quantity']
                position_value = position_data['position_value']
                transaction_cost = position_data['transaction_cost']
                total_cost = position_data['total_cost']

            # Validate
            validation = risk_manager.validate_trade(symbol, signal_type, quantity, price, available_balance)
            if not validation['is_valid']:
                return {'executed': False, 'reason': f"Validation failed: {', '.join(validation['reasons'])}"}

            # Execute (simulated)
            trade_result = self._execute_trade_order(symbol, signal_type, quantity, price, transaction_cost)
            trade_result['total_cost'] = total_cost

            if trade_result['executed']:
                self._update_portfolio_after_trade(symbol, signal_type, {'quantity': quantity}, price)
                db.add_transaction(
                    symbol=symbol,
                    transaction_type=signal_type,
                    quantity=quantity,
                    price=price,
                    amount=position_value,
                    brokerage_fee=transaction_cost,
                    order_id=trade_result.get('order_id'),
                    remarks=f"Algorithmic trade - {signal_data.get('reason', '')}"
                )

            return trade_result
        except Exception as e:
            logger.error(f"Error executing trade for {signal_data.get('symbol', 'Unknown')}: {e}")
            return {'executed': False, 'reason': f'Execution error: {str(e)}'}

    def _execute_trade_order(self, symbol: str, signal_type: str, quantity: int, price: float, transaction_cost: float) -> Dict[str, Any]:
        try:
            logger.info(f"Simulating trade: {signal_type} {quantity} {symbol} @ {price}")
            return {
                'executed': True,
                'order_id': f"SIM_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{symbol}",
                'status': 'COMPLETED',
                'execution_price': price,
                'transaction_cost': transaction_cost,
                'total_cost': quantity * price + transaction_cost
            }
        except Exception as e:
            logger.error(f"Error executing trade order: {e}")
            return {'executed': False, 'reason': f'Order execution error: {str(e)}'}

    def _update_portfolio_after_trade(self, symbol: str, signal_type: str, position_data: Dict[str, Any], price: float):
        try:
            portfolio = db.get_portfolio()
            quantity = int(position_data['quantity'])
            if portfolio.empty:
                if signal_type == 'BUY':
                    db.add_portfolio_entry(symbol=symbol, quantity=quantity, avg_price=price, current_price=price)
                return
            row = portfolio[portfolio['symbol'] == symbol]
            if row.empty:
                if signal_type == 'BUY':
                    db.add_portfolio_entry(symbol=symbol, quantity=quantity, avg_price=price, current_price=price)
                return
            current_quantity = int(row.iloc[0]['quantity'])
            current_avg_price = float(row.iloc[0]['avg_price'])
            if signal_type == 'BUY':
                new_quantity = current_quantity + quantity
                new_avg_price = ((current_quantity * current_avg_price) + (quantity * price)) / new_quantity
                db.add_portfolio_entry(symbol=symbol, quantity=new_quantity, avg_price=new_avg_price, current_price=price)
            elif signal_type == 'SELL':
                new_quantity = max(0, current_quantity - quantity)
                new_avg_price = current_avg_price if new_quantity > 0 else 0
                db.add_portfolio_entry(symbol=symbol, quantity=new_quantity, avg_price=new_avg_price, current_price=price)
        except Exception as e:
            logger.error(f"Error updating portfolio for {symbol}: {e}")

    def run_trading_cycle(self, available_balance: float = None) -> Dict[str, Any]:
        try:
            if not self.trading_session:
                self.initialize_trading_session()
            if available_balance is None:
                available_balance = config.max_trading_amount
            analysis_results = self.analyze_all_stocks()
            actionable = [r for r in analysis_results if r['signal'] != 'HOLD' and r['confidence'] >= config.confidence_threshold]
            actionable.sort(key=lambda x: x['confidence'], reverse=True)
            executed, failed = [], []
            for sig in actionable:
                res = self.execute_trade(sig, available_balance)
                if res.get('executed'):
                    executed.append({'signal': sig, 'result': res})
                    available_balance -= res.get('total_cost', 0)
                    available_balance = max(0, available_balance)
                else:
                    failed.append({'signal': sig, 'result': res})
            self._update_daily_performance()
            return {
                'timestamp': datetime.now(),
                'analysis_results': analysis_results,
                'actionable_signals': len(actionable),
                'executed_trades': len(executed),
                'failed_trades': len(failed),
                'available_balance': available_balance
            }
        except Exception as e:
            logger.error(f"Error in trading cycle: {e}")
            return {'timestamp': datetime.now(), 'error': str(e), 'analysis_results': [], 'actionable_signals': 0, 'executed_trades': 0, 'failed_trades': 0}

    def _update_daily_performance(self):
        try:
            today = datetime.now().strftime('%Y-%m-%d')
            portfolio_metrics = risk_manager.calculate_portfolio_metrics()
            today_tx = db.get_transactions(start_date=today, end_date=today)
            db.add_daily_performance(
                date=today,
                total_value=portfolio_metrics['total_value'],
                total_pnl=portfolio_metrics['total_pnl'],
                total_pnl_percentage=portfolio_metrics['total_pnl_percentage'],
                trades_count=len(today_tx),
                successful_trades=len(today_tx)
            )
        except Exception as e:
            logger.error(f"Error updating daily performance: {e}")

    def get_trading_summary(self) -> Dict[str, Any]:
        try:
            portfolio_metrics = risk_manager.calculate_portfolio_metrics()
            recent_signals = db.get_trading_signals(days=7)
            recent_tx = db.get_transactions(days=7)
            return {
                'timestamp': datetime.now(),
                'portfolio_metrics': portfolio_metrics,
                'recent_signals': len(recent_signals),
                'recent_transactions': len(recent_tx),
                'trading_session': self.trading_session
            }
        except Exception as e:
            logger.error(f"Error getting trading summary: {e}")
            return {'error': str(e)}

trading_engine = TradingEngine()
