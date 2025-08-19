"""
Scheduler Module for M-Stock Algo Trading
Handles daily trading execution and market timing.
"""

import schedule
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger
from config import config
from trading_engine import trading_engine
from database import db
from risk_manager import risk_manager

class TradingScheduler:
    """Scheduler for automated trading"""
    
    def __init__(self):
        self.is_running = False
        self.scheduled_jobs = []
        self.last_execution = None
    
    def is_market_open(self) -> bool:
        """Check if market is currently open"""
        try:
            current_time = datetime.now().time()
            market_open = datetime.strptime(config.market_open_time, "%H:%M").time()
            market_close = datetime.strptime(config.market_close_time, "%H:%M").time()
            
            return market_open <= current_time <= market_close
        except Exception as e:
            logger.error(f"Error checking market hours: {e}")
            return False
    
    def is_trading_time(self) -> bool:
        """Check if it's time to trade"""
        try:
            current_time = datetime.now().time()
            trading_start = datetime.strptime(config.trading_start_time, "%H:%M").time()
            trading_end = datetime.strptime(config.trading_end_time, "%H:%M").time()
            
            return trading_start <= current_time <= trading_end
        except Exception as e:
            logger.error(f"Error checking trading time: {e}")
            return False
    
    def is_weekday(self) -> bool:
        """Check if today is a weekday"""
        return datetime.now().weekday() < 5  # Monday = 0, Friday = 4
    
    def should_trade(self) -> bool:
        """Check if we should trade based on all conditions"""
        try:
            # Check if it's a weekday
            if not self.is_weekday():
                logger.info("Weekend - no trading")
                return False
            
            # Check if market is open
            if not self.is_market_open():
                logger.info("Market is closed")
                return False
            
            # Check if it's trading time
            if not self.is_trading_time():
                logger.info("Outside trading hours")
                return False
            
            # Check daily loss limit
            if not risk_manager.check_daily_loss_limit():
                logger.warning("Daily loss limit reached - no trading")
                return False
            
            # Check portfolio risk
            if not risk_manager.check_portfolio_risk():
                logger.warning("Portfolio risk limit exceeded - no trading")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking if should trade: {e}")
            return False
    
    def execute_trading_cycle(self):
        """Execute a trading cycle"""
        try:
            logger.info("Starting scheduled trading cycle...")
            
            if not self.should_trade():
                logger.info("Trading conditions not met - skipping cycle")
                return
            
            # Run trading cycle
            cycle_result = trading_engine.run_trading_cycle()
            
            # Log results
            logger.info(f"Trading cycle completed: {cycle_result}")
            
            # Update last execution time
            self.last_execution = datetime.now()
            
            # Log summary
            summary = trading_engine.get_trading_summary()
            logger.info(f"Trading summary: {summary}")
            
        except Exception as e:
            logger.error(f"Error in scheduled trading cycle: {e}")
    
    def update_portfolio_prices(self):
        """Update portfolio prices"""
        try:
            logger.info("Updating portfolio prices...")
            
            from data_fetcher import data_fetcher
            data_fetcher.update_all_stock_prices()
            
            # Calculate and log portfolio metrics
            portfolio_metrics = risk_manager.calculate_portfolio_metrics()
            logger.info(f"Portfolio updated - Current P&L: {portfolio_metrics['total_pnl_percentage']:.2f}%")
            
        except Exception as e:
            logger.error(f"Error updating portfolio prices: {e}")
    
    def daily_cleanup(self):
        """Perform daily cleanup tasks"""
        try:
            logger.info("Performing daily cleanup...")
            
            # Backup database
            db.backup_database()
            
            # Log daily summary
            summary = trading_engine.get_trading_summary()
            logger.info(f"Daily summary: {summary}")
            
            # Reset trading session
            trading_engine.trading_session = None
            
        except Exception as e:
            logger.error(f"Error in daily cleanup: {e}")
    
    def schedule_jobs(self):
        """Schedule all trading jobs"""
        try:
            logger.info("Scheduling trading jobs...")
            
            # Clear existing jobs
            schedule.clear()
            
            # Schedule price updates every 15 minutes during market hours
            schedule.every(15).minutes.do(self.update_portfolio_prices)
            
            # Schedule trading cycles every 30 minutes during trading hours
            schedule.every(30).minutes.do(self.execute_trading_cycle)
            
            # Schedule daily cleanup at market close
            schedule.every().day.at(config.market_close_time).do(self.daily_cleanup)
            
            # Schedule morning preparation
            schedule.every().day.at("09:00").do(self.morning_preparation)
            
            logger.info("Trading jobs scheduled successfully")
            
        except Exception as e:
            logger.error(f"Error scheduling jobs: {e}")
    
    def morning_preparation(self):
        """Morning preparation tasks"""
        try:
            logger.info("Starting morning preparation...")
            
            # Initialize trading session
            trading_engine.initialize_trading_session()
            
            # Update all stock prices
            self.update_portfolio_prices()
            
            # Get market data for all stocks
            from data_fetcher import data_fetcher
            market_data = data_fetcher.fetch_market_data()
            
            logger.info(f"Morning preparation completed - {len(market_data)} stocks updated")
            
        except Exception as e:
            logger.error(f"Error in morning preparation: {e}")
    
    def start_scheduler(self):
        """Start the trading scheduler"""
        try:
            logger.info("Starting trading scheduler...")
            
            if self.is_running:
                logger.warning("Scheduler is already running")
                return
            
            # Schedule jobs
            self.schedule_jobs()
            
            # Mark as running
            self.is_running = True
            
            logger.info("Trading scheduler started successfully")
            
            # Run the scheduler loop
            while self.is_running:
                try:
                    schedule.run_pending()
                    time.sleep(60)  # Check every minute
                except KeyboardInterrupt:
                    logger.info("Scheduler interrupted by user")
                    break
                except Exception as e:
                    logger.error(f"Error in scheduler loop: {e}")
                    time.sleep(60)  # Wait before retrying
            
        except Exception as e:
            logger.error(f"Error starting scheduler: {e}")
            self.is_running = False
    
    def stop_scheduler(self):
        """Stop the trading scheduler"""
        try:
            logger.info("Stopping trading scheduler...")
            
            self.is_running = False
            schedule.clear()
            
            logger.info("Trading scheduler stopped")
            
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}")
    
    def run_single_cycle(self):
        """Run a single trading cycle manually"""
        try:
            logger.info("Running single trading cycle...")
            
            if not self.should_trade():
                logger.warning("Trading conditions not met")
                return False
            
            # Execute trading cycle
            self.execute_trading_cycle()
            
            return True
            
        except Exception as e:
            logger.error(f"Error running single cycle: {e}")
            return False
    
    def get_scheduler_status(self) -> Dict[str, Any]:
        """Get scheduler status"""
        try:
            return {
                'is_running': self.is_running,
                'last_execution': self.last_execution,
                'is_market_open': self.is_market_open(),
                'is_trading_time': self.is_trading_time(),
                'is_weekday': self.is_weekday(),
                'should_trade': self.should_trade(),
                'scheduled_jobs': len(schedule.jobs)
            }
        except Exception as e:
            logger.error(f"Error getting scheduler status: {e}")
            return {'error': str(e)}

# Global scheduler instance
trading_scheduler = TradingScheduler()

