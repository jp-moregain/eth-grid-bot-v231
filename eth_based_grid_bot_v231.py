#!/usr/bin/env python3
"""
ETH-Based Compounding Grid Bot v2.3.1
Strategy: ETH-based sizing with pure profit compounding
Buy at -1% | Sell at +1.5% | 80% profit reinvestment | 20% buffer
Codename: PureProfit-v2.3.1

FIXES in v2.3.1:
- Base trade size = 10% of USDT (not total portfolio)
- Buy budget resets after each use
- Initial ETH profit calculation fixed
- Proper compounding without USDT depletion
"""

import os
import time
import math
import threading
import requests
from datetime import datetime
from typing import Optional
from dataclasses import dataclass
from binance.client import Client
from binance.exceptions import BinanceAPIException
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box
import questionary
from questionary import Style

# === Constants ===
BOT_NAME = "ETH-Based Grid Bot"
BOT_VERSION = "2.3.1"
LOG_DIR = "logs"

# Rich console
console = Console()

# Questionary style
custom_style = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#f44336 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#cc5454'),
    ('separator', 'fg:#cc5454'),
    ('instruction', ''),
    ('text', ''),
])

# === Banner ===
def display_banner():
    """Display ASCII art banner"""
    banner = """
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║    ███████╗████████╗██╗  ██╗      ██████╗ ██████╗ ██╗██████╗        ║
║    ██╔════╝╚══██╔══╝██║  ██║      ██╔════╝ ██╔══██╗██║██╔══██╗       ║
║    █████╗     ██║   ███████║█████╗██║  ███╗██████╔╝██║██║  ██║       ║
║    ██╔══╝     ██║   ██╔══██║╚════╝██║   ██║██╔══██╗██║██║  ██║       ║
║    ███████╗   ██║   ██║  ██║      ╚██████╔╝██║  ██║██║██████╔╝       ║
║    ╚══════╝   ╚═╝   ╚═╝  ╚═╝       ╚═════╝ ╚═╝  ╚═╝╚═╝╚═════╝        ║
║                                                                       ║
║              ETH-BASED COMPOUNDING GRID BOT v2.3.1                   ║
║                     Codename: PureProfit-v2.3.1                      ║
║                                                                       ║
║   • ETH-Based Sizing  • Pure Profit Compounding  • 80/20 Split       ║
║   • Auto Balance Detection  • Telegram Alerts  • Daily Summaries     ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝
"""
    console.print(f"[bold cyan]{banner}[/bold cyan]")

# === Telegram Notifier ===
class TelegramNotifier:
    """Handles Telegram notifications"""
    
    def __init__(self, token: Optional[str], chat_id: Optional[str]):
        self.token = token
        self.chat_id = chat_id
        self.enabled = bool(token and chat_id)
        
        if self.enabled:
            # Test connection
            try:
                self.send_message("🤖 <b>Bot Connected!</b>\n\nTelegram notifications enabled.")
                console.print("[green]✓ Telegram connected successfully![/green]")
            except Exception as e:
                console.print(f"[yellow]⚠ Telegram connection failed: {e}[/yellow]")
                self.enabled = False
    
    def send_message(self, message: str):
        """Send a message to Telegram"""
        if not self.enabled:
            return
        
        try:
            url = f"https://api.telegram.org/bot{self.token}/sendMessage"
            data = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": "HTML"
            }
            response = requests.post(url, data=data, timeout=5)
            if response.status_code != 200:
                console.print(f"[yellow]Telegram error: {response.status_code}[/yellow]")
        except Exception as e:
            # Don't crash bot if Telegram fails
            console.print(f"[dim]Telegram notification failed: {e}[/dim]")
    
    def send_trade_alert(self, trade_type: str, amount: float, price: float, 
                        value: float, profit: float = None):
        """Send formatted trade notification"""
        if trade_type == "SELL":
            emoji = "📤"
            msg = (
                f"{emoji} <b>SELL EXECUTED</b>\n\n"
                f"Amount: {amount:.6f} ETH\n"
                f"Price: ${price:,.2f}\n"
                f"Value: ${value:,.2f}\n"
            )
            if profit is not None and profit > 0:
                msg += f"\n<b>Profit: ${profit:,.2f} 🎉</b>"
        else:  # BUY
            emoji = "📥"
            msg = (
                f"{emoji} <b>BUY EXECUTED</b>\n\n"
                f"Spent: ${value:,.2f}\n"
                f"Received: {amount:.6f} ETH\n"
                f"Price: ${price:,.2f}\n"
                f"Next sell: {amount:.6f} ETH"
            )
        
        self.send_message(msg)
    
    def send_halt_alert(self, asset: str, needed: str, have: str):
        """Send bot halt notification"""
        msg = (
            f"🛑 <b>BOT HALTED</b>\n\n"
            f"Insufficient {asset}\n\n"
            f"Needed: {needed}\n"
            f"Available: {have}\n\n"
            f"Please fund account and restart bot."
        )
        self.send_message(msg)
    
    def send_error_alert(self, error: str):
        """Send error notification"""
        msg = (
            f"❌ <b>ERROR OCCURRED</b>\n\n"
            f"{error}\n\n"
            f"Bot may have stopped. Please check logs."
        )
        self.send_message(msg)
    
    def send_startup_message(self, mode: str, symbol: str, eth: float, usdt: float, 
                            portfolio: float, base_size: float, entry: float):
        """Send bot startup notification"""
        msg = (
            f"🚀 <b>Bot Started</b>\n\n"
            f"Mode: {mode}\n"
            f"Pair: {symbol}\n\n"
            f"<b>Balances:</b>\n"
            f"• ETH: {eth:.6f}\n"
            f"• USDT: ${usdt:,.2f}\n"
            f"• Total: ${portfolio:,.2f}\n\n"
            f"Base Trade: ${base_size:.2f}\n"
            f"Entry Price: ${entry:,.2f}\n\n"
            f"Ready to trade! 🎯"
        )
        self.send_message(msg)

# === Daily Summary Scheduler ===
class DailySummaryScheduler:
    """Sends daily summary at 8:00 AM"""
    
    def __init__(self, notifier, bot, summary_hour: int = 8):
        self.notifier = notifier
        self.bot = bot
        self.summary_hour = summary_hour
        self.running = True
        
        # Daily stats
        self.daily_trades = 0
        self.daily_profit = 0.0
        self.day_start_portfolio = 0.0
        self.day_start_buy_budget = 0.0
        
        # Start scheduler thread
        self.thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.thread.start()
    
    def _scheduler_loop(self):
        """Check every minute if it's summary time"""
        while self.running:
            try:
                now = datetime.now()
                
                # Check if it's summary hour
                if now.hour == self.summary_hour and now.minute == 0:
                    self._send_daily_summary()
                    # Sleep for 61 seconds to avoid double-sending
                    time.sleep(61)
                else:
                    # Check again in 30 seconds
                    time.sleep(30)
            except Exception as e:
                console.print(f"[dim]Daily summary error: {e}[/dim]")
                time.sleep(60)
    
    def _send_daily_summary(self):
        """Generate and send daily summary"""
        if not self.notifier.enabled:
            return
        
        try:
            # Calculate stats
            current_portfolio = self.bot.calculate_portfolio_value()
            
            if self.day_start_portfolio > 0:
                portfolio_growth = current_portfolio - self.day_start_portfolio
                portfolio_growth_pct = (portfolio_growth / self.day_start_portfolio) * 100
            else:
                portfolio_growth = 0
                portfolio_growth_pct = 0
            
            if self.day_start_buy_budget > 0:
                buy_budget_growth = self.bot.buy_budget - self.day_start_buy_budget
                buy_budget_growth_pct = (buy_budget_growth / self.day_start_buy_budget) * 100
            else:
                buy_budget_growth = 0
                buy_budget_growth_pct = 0
            
            # Format message
            msg = (
                f"📊 <b>Daily Summary - {datetime.now().strftime('%b %d, %Y')}</b>\n\n"
                f"<b>Trading Activity:</b>\n"
                f"• Trades: {self.daily_trades}\n"
                f"• Profit: ${self.daily_profit:,.2f}\n\n"
                f"<b>Portfolio:</b>\n"
                f"• Value: ${current_portfolio:,.2f}\n"
                f"• Change: ${portfolio_growth:+,.2f} ({portfolio_growth_pct:+.2f}%)\n\n"
                f"<b>Compounding:</b>\n"
                f"• Buy Budget: ${self.bot.buy_budget:,.2f}\n"
                f"• Growth: ${buy_budget_growth:+,.2f} ({buy_budget_growth_pct:+.2f}%)\n\n"
                f"<b>Balances:</b>\n"
                f"• ETH: {self.bot.eth_balance:.6f}\n"
                f"• USDT: ${self.bot.usdt_balance:,.2f}\n\n"
                f"Status: {'🟢 Active' if self.running else '🔴 Halted'}"
            )
            
            self.notifier.send_message(msg)
            
            # Reset daily counters
            self.daily_trades = 0
            self.daily_profit = 0.0
            self.day_start_portfolio = current_portfolio
            self.day_start_buy_budget = self.bot.buy_budget
            
        except Exception as e:
            console.print(f"[dim]Summary generation error: {e}[/dim]")
    
    def record_trade(self, profit: float = 0):
        """Call this after each trade"""
        self.daily_trades += 1
        if profit > 0:
            self.daily_profit += profit
    
    def initialize_day(self, portfolio: float, buy_budget: float):
        """Set starting values for the day"""
        self.day_start_portfolio = portfolio
        self.day_start_buy_budget = buy_budget
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False

# === Logger ===
class TradeLogger:
    """Handles logging to file"""
    def __init__(self, symbol: str, paper_trading: bool):
        os.makedirs(LOG_DIR, exist_ok=True)
        mode = "paper" if paper_trading else "live"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = os.path.join(LOG_DIR, f"{symbol}_{mode}_ethgrid_{timestamp}.log")
        self.log_info(f"=== {BOT_NAME} v{BOT_VERSION} ===")
        self.log_info(f"Mode: {'Paper Trading' if paper_trading else 'Live Trading'}")
    
    def _write(self, level: str, message: str):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {level}: {message}\n"
        with open(self.log_file, 'a') as f:
            f.write(log_line)
    
    def log_info(self, message: str):
        self._write("INFO", message)
    
    def log_warning(self, message: str):
        self._write("WARNING", message)
    
    def log_error(self, message: str):
        self._write("ERROR", message)
    
    def log_trade(self, trade_type: str, price: float, amount: float, total: float, profit: float = None):
        if profit is not None:
            msg = f"{trade_type} | Price: ${price:.2f} | Amount: {amount:.6f} | Total: ${total:.2f} | Profit: ${profit:.2f}"
        else:
            msg = f"{trade_type} | Price: ${price:.2f} | Amount: {amount:.6f} | Total: ${total:.2f}"
        self._write("TRADE", msg)

# === Configuration ===
@dataclass
class BotConfig:
    """Bot configuration"""
    api_key: str
    api_secret: str
    symbol: str
    base_asset: str
    quote_asset: str
    paper_trading: bool
    telegram_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    summary_hour: int = 8

# === Setup Wizard ===
class SetupWizard:
    """Interactive setup wizard"""
    
    def run(self) -> BotConfig:
        display_banner()
        console.print("\n[dim]ETH-based sizing | Pure profit compounding | 80/20 split[/dim]\n")
        
        console.print("[bold yellow]⚠️  IMPORTANT:[/bold yellow]")
        console.print("[yellow]Fund your Binance account BEFORE starting the bot![/yellow]")
        console.print("[dim]Recommended: ~50% ETH + ~50% USDT (in value)[/dim]")
        console.print("[dim]Example: 1.0 ETH + $2,000 USDT @ $2,000/ETH[/dim]\n")
        
        # Trading mode
        mode = questionary.select(
            "Select trading mode:",
            choices=["🧪 Paper Trading (Test)", "🔴 Live Trading"],
            style=custom_style
        ).ask()
        paper_trading = "Paper" in mode
        
        # Symbol selection
        symbol_choice = questionary.select(
            "Select trading pair:",
            choices=["ETH/USDT", "BTC/USDT", "SOL/USDT"],
            style=custom_style
        ).ask()
        
        if "BTC" in symbol_choice:
            symbol = "BTCUSDT"
            base_asset = "BTC"
        elif "ETH" in symbol_choice:
            symbol = "ETHUSDT"
            base_asset = "ETH"
        else:  # SOL
            symbol = "SOLUSDT"
            base_asset = "SOL"
        
        # API credentials
        if not paper_trading:
            console.print("\n[yellow]🔐 API credentials required for live trading[/yellow]")
            console.print("[dim]Your keys are never stored, only kept in memory[/dim]\n")
            api_key = questionary.password(
                "Binance API Key:",
                style=custom_style
            ).ask()
            api_secret = questionary.password(
                "Binance API Secret:",
                style=custom_style
            ).ask()
        else:
            api_key = "PAPER_KEY"
            api_secret = "PAPER_SECRET"
        
        # Telegram setup
        console.print("\n[cyan]━━━ Telegram Notifications (Optional) ━━━[/cyan]\n")
        console.print("[dim]Get alerts for trades, halts, and daily summaries[/dim]\n")
        
        enable_telegram = questionary.confirm(
            "Enable Telegram notifications?",
            default=False,
            style=custom_style
        ).ask()
        
        telegram_token = None
        telegram_chat_id = None
        summary_hour = 8
        
        if enable_telegram:
            console.print("\n[yellow]📱 Quick Telegram Setup:[/yellow]")
            console.print("1. Message @BotFather → Send /newbot → Get your token")
            console.print("2. Message @userinfobot → Get your Chat ID\n")
            
            telegram_token = questionary.password(
                "Bot Token (from @BotFather):",
                style=custom_style
            ).ask()
            
            telegram_chat_id = questionary.text(
                "Chat ID (numbers only):",
                style=custom_style
            ).ask()
            
            console.print("\n[cyan]Daily summary will be sent at 8:00 AM[/cyan]")
            custom_time = questionary.confirm(
                "Customize summary time?",
                default=False,
                style=custom_style
            ).ask()
            
            if custom_time:
                summary_hour = int(questionary.text(
                    "Hour (0-23):",
                    default="8",
                    style=custom_style
                ).ask())
        
        return BotConfig(
            api_key=api_key,
            api_secret=api_secret,
            symbol=symbol,
            base_asset=base_asset,
            quote_asset="USDT",
            paper_trading=paper_trading,
            telegram_token=telegram_token,
            telegram_chat_id=telegram_chat_id,
            summary_hour=summary_hour
        )

# === Main Bot ===
class ETHBasedGridBot:
    """ETH-based grid trading bot with profit compounding"""
    
    def __init__(self, config: BotConfig):
        self.config = config
        self.logger = TradeLogger(config.symbol, config.paper_trading)
        
        # Initialize Binance client
        self.client = None
        if not config.paper_trading:
            self.client = Client(config.api_key, config.api_secret)
        else:
            self.client = Client("", "")  # Public endpoints
        
        # Get exchange filters
        self.step_size = 0.0
        self.min_qty = 0.0
        self.max_qty = 0.0
        self._get_lot_size_filters()
        
        # Get current balances
        self._detect_balances()
        
        # Calculate base trade size (10% of USDT side)
        current_price = self.get_current_price()
        eth_value = self.eth_balance * current_price
        total_portfolio = eth_value + self.usdt_balance
        
        self.base_trade_size = self.usdt_balance * 0.10  # 10% of USDT only!
        self.initial_portfolio = total_portfolio
        self.entry_price = current_price
        
        # Initial sell size = 10% of ETH holdings
        self.next_sell_amount_eth = self.eth_balance * 0.10
        
        # Buy budget tracking
        self.buy_budget = self.base_trade_size
        self.accumulated_profit = 0.0
        
        # Track last buy for profit calculation
        self.last_buy_amount = None
        self.last_buy_price = self.entry_price
        
        # Trigger state
        self.reference_price = current_price
        self.buy_trigger = current_price * 0.99   # -1.0%
        self.sell_trigger = current_price * 1.015  # +1.5%
        
        # Statistics
        self.trade_count = 0
        self.cumulative_profit = 0.0
        
        # Telegram notifications
        self.notifier = TelegramNotifier(config.telegram_token, config.telegram_chat_id)
        
        # Daily summary scheduler
        self.daily_summary = None
        if self.notifier.enabled:
            self.daily_summary = DailySummaryScheduler(
                self.notifier, 
                self, 
                config.summary_hour
            )
            self.daily_summary.initialize_day(total_portfolio, self.buy_budget)
        
        # Validate balance
        self._validate_balance(eth_value, self.usdt_balance, total_portfolio)
        
        # Log initialization
        self.logger.log_info(f"Balance detected | ETH: {self.eth_balance:.6f} | USDT: ${self.usdt_balance:.2f}")
        self.logger.log_info(f"Portfolio value: ${total_portfolio:.2f}")
        self.logger.log_info(f"Base trade size: ${self.base_trade_size:.2f} (10% of ${self.usdt_balance:.2f} USDT)")
        self.logger.log_info(f"Initial sell size: {self.next_sell_amount_eth:.6f} ETH (~${self.next_sell_amount_eth * self.entry_price:.2f})")
        self.logger.log_info(f"Entry price: ${self.entry_price:.2f}")
        
        # Send startup notification
        if self.notifier.enabled:
            mode = "🔴 LIVE" if not config.paper_trading else "🧪 PAPER"
            self.notifier.send_startup_message(
                mode=mode,
                symbol=config.symbol,
                eth=self.eth_balance,
                usdt=self.usdt_balance,
                portfolio=total_portfolio,
                base_size=self.base_trade_size,
                entry=self.entry_price
            )
    
    def _get_lot_size_filters(self):
        """Get LOT_SIZE filter from exchange"""
        try:
            exchange_info = self.client.get_exchange_info()
            for symbol_info in exchange_info['symbols']:
                if symbol_info['symbol'] == self.config.symbol:
                    for filter_item in symbol_info['filters']:
                        if filter_item['filterType'] == 'LOT_SIZE':
                            self.step_size = float(filter_item['stepSize'])
                            self.min_qty = float(filter_item['minQty'])
                            self.max_qty = float(filter_item['maxQty'])
                            return
        except Exception as e:
            # Defaults
            if 'BTC' in self.config.symbol:
                self.step_size = 0.00001
                self.min_qty = 0.00001
            elif 'SOL' in self.config.symbol:
                self.step_size = 0.01
                self.min_qty = 0.01
            else:
                self.step_size = 0.0001
                self.min_qty = 0.0001
            self.max_qty = 9000.0
    
    def _round_quantity(self, quantity: float) -> float:
        """Round quantity to match exchange step size"""
        precision = int(round(-math.log(self.step_size, 10), 0))
        return round(quantity, precision)
    
    def _detect_balances(self):
        """Detect current ETH and USDT balances"""
        if self.config.paper_trading:
            # Paper trading: default balances
            self.eth_balance = 1.0
            self.usdt_balance = 2000.0
            console.print("[yellow]Paper mode: Using default balances (1.0 ETH + $2,000 USDT)[/yellow]")
        else:
            # Live trading: fetch from Binance
            try:
                account = self.client.get_account()
                for balance in account['balances']:
                    if balance['asset'] == self.config.base_asset:
                        self.eth_balance = float(balance['free'])
                    elif balance['asset'] == 'USDT':
                        self.usdt_balance = float(balance['free'])
                
                console.print(f"[green]✓ Balance detected:[/green]")
                console.print(f"  {self.config.base_asset}: {self.eth_balance:.6f}")
                console.print(f"  USDT: ${self.usdt_balance:,.2f}")
                
            except Exception as e:
                console.print(f"[red]Error detecting balance: {e}[/red]")
                console.print("[yellow]Using default paper trading balances[/yellow]")
                self.eth_balance = 1.0
                self.usdt_balance = 2000.0
    
    def _validate_balance(self, eth_value: float, usdt_value: float, total: float):
        """Warn if portfolio is imbalanced"""
        eth_pct = (eth_value / total) * 100
        usdt_pct = (usdt_value / total) * 100
        
        console.print(f"\n[cyan]Portfolio Split:[/cyan]")
        console.print(f"  {self.config.base_asset}: {eth_pct:.1f}% (${eth_value:,.2f})")
        console.print(f"  USDT: {usdt_pct:.1f}% (${usdt_value:,.2f})")
        
        if eth_pct < 40 or eth_pct > 60:
            console.print(f"\n[yellow]⚠️  Warning: Imbalanced portfolio[/yellow]")
            console.print(f"[dim]Recommended: ~50/50 split for optimal grid trading[/dim]")
            
            proceed = questionary.confirm(
                "Continue anyway?",
                default=True,
                style=custom_style
            ).ask()
            
            if not proceed:
                console.print("[yellow]Please rebalance your account and restart[/yellow]")
                exit(0)
    
    def get_current_price(self) -> float:
        """Get current market price"""
        try:
            ticker = self.client.get_symbol_ticker(symbol=self.config.symbol)
            return float(ticker['price'])
        except Exception as e:
            self.logger.log_error(f"Price fetch error: {e}")
            return 0.0
    
    def calculate_portfolio_value(self) -> float:
        """Calculate total portfolio value"""
        current_price = self.get_current_price()
        if current_price > 0:
            return self.usdt_balance + (self.eth_balance * current_price)
        return 0.0
    
    def set_triggers(self, reference_price: float):
        """Set asymmetric triggers"""
        self.reference_price = reference_price
        self.buy_trigger = reference_price * 0.99   # -1.0%
        self.sell_trigger = reference_price * 1.015  # +1.5%
        self.logger.log_info(
            f"Triggers set | Ref: ${reference_price:.2f} | "
            f"Buy: ${self.buy_trigger:.2f} (-1%) | "
            f"Sell: ${self.sell_trigger:.2f} (+1.5%)"
        )
    
    def check_can_sell(self) -> bool:
        """Check if we have enough ETH to sell"""
        if self.eth_balance < self.next_sell_amount_eth:
            self.logger.log_warning(
                f"Insufficient ETH | Need: {self.next_sell_amount_eth:.6f} | "
                f"Have: {self.eth_balance:.6f}"
            )
            console.print(f"\n[bold red]🛑 BOT HALTED - Insufficient ETH[/bold red]")
            console.print(f"Need: {self.next_sell_amount_eth:.6f} {self.config.base_asset}")
            console.print(f"Have: {self.eth_balance:.6f} {self.config.base_asset}\n")
            
            self.notifier.send_halt_alert(
                self.config.base_asset,
                f"{self.next_sell_amount_eth:.6f} ETH",
                f"{self.eth_balance:.6f} ETH"
            )
            return False
        return True
    
    def check_can_buy(self) -> bool:
        """Check if we have enough USDT to buy"""
        if self.usdt_balance < self.buy_budget:
            self.logger.log_warning(
                f"Insufficient USDT | Need: ${self.buy_budget:.2f} | "
                f"Have: ${self.usdt_balance:.2f}"
            )
            console.print(f"\n[bold red]🛑 BOT HALTED - Insufficient USDT[/bold red]")
            console.print(f"Need: ${self.buy_budget:.2f}")
            console.print(f"Have: ${self.usdt_balance:.2f}\n")
            
            self.notifier.send_halt_alert(
                "USDT",
                f"${self.buy_budget:.2f}",
                f"${self.usdt_balance:.2f}"
            )
            return False
        return True
    
    def execute_sell(self, current_price: float):
        """Execute a sell order"""
        if not self.check_can_sell():
            return
        
        sell_amount = self.next_sell_amount_eth
        sell_amount = self._round_quantity(sell_amount)
        
        if sell_amount < self.min_qty:
            self.logger.log_warning(f"Sell amount {sell_amount} below minimum {self.min_qty}")
            return
        
        if self.config.paper_trading:
            # Paper trading
            revenue = sell_amount * current_price
            
            # Calculate profit if we have a buy record
            profit = 0.0
            if self.last_buy_amount is not None:
                # We bought this ETH, use tracked price
                cost = sell_amount * self.last_buy_price
                profit = revenue - cost
            else:
                # Initial ETH from starting balance, use entry price
                cost = sell_amount * self.entry_price
                profit = revenue - cost
                
            # Split profit: 80% reinvest, 20% keep
            if profit > 0:
                reinvest = profit * 0.80
                self.accumulated_profit += reinvest
                self.buy_budget = self.base_trade_size + self.accumulated_profit
            
            # Update balances
            self.eth_balance -= sell_amount
            self.usdt_balance += revenue
            self.cumulative_profit += profit
            self.trade_count += 1
            
            self.logger.log_trade("SELL", current_price, sell_amount, revenue, profit)
            self.set_triggers(current_price)
            
            # Reset buy tracking
            self.last_buy_amount = None
            
            # Notifications
            profit_color = "green" if profit > 0 else "yellow"
            console.print(
                f"[cyan]✓ SELL[/cyan] {sell_amount:.6f} {self.config.base_asset} "
                f"@ ${current_price:,.2f} | "
                f"Profit: [{profit_color}]${profit:+.2f}[/{profit_color}]"
            )
            
            self.notifier.send_trade_alert("SELL", sell_amount, current_price, revenue, profit)
            
            if self.daily_summary:
                self.daily_summary.record_trade(profit)
            
        else:
            # Live trading
            try:
                order = self.client.order_market_sell(
                    symbol=self.config.symbol,
                    quantity=f"{sell_amount:.8f}"
                )
                actual_qty = float(order['executedQty'])
                actual_total = sum(float(fill['price']) * float(fill['qty']) for fill in order['fills'])
                
                # Calculate profit
                profit = 0.0
                if self.last_buy_amount is not None:
                    # We bought this ETH, use tracked price
                    cost = actual_qty * self.last_buy_price
                    profit = actual_total - cost
                else:
                    # Initial ETH from starting balance, use entry price
                    cost = actual_qty * self.entry_price
                    profit = actual_total - cost
                
                # Split profit
                if profit > 0:
                    reinvest = profit * 0.80
                    self.accumulated_profit += reinvest
                    self.buy_budget = self.base_trade_size + self.accumulated_profit
                
                # Update balances
                self.eth_balance -= actual_qty
                self.usdt_balance += actual_total
                self.cumulative_profit += profit
                self.trade_count += 1
                
                self.logger.log_trade("SELL", current_price, actual_qty, actual_total, profit)
                self.set_triggers(current_price)
                
                # Reset buy tracking
                self.last_buy_amount = None
                
                profit_color = "green" if profit > 0 else "yellow"
                console.print(
                    f"[cyan]✓ SELL[/cyan] {actual_qty:.6f} {self.config.base_asset} "
                    f"@ ${current_price:,.2f} | "
                    f"Profit: [{profit_color}]${profit:+.2f}[/{profit_color}]"
                )
                
                self.notifier.send_trade_alert("SELL", actual_qty, current_price, actual_total, profit)
                
                if self.daily_summary:
                    self.daily_summary.record_trade(profit)
                
            except BinanceAPIException as e:
                self.logger.log_error(f"Sell order failed: {e}")
                console.print(f"[red]Sell failed: {e}[/red]")
    
    def execute_buy(self, current_price: float):
        """Execute a buy order"""
        if not self.check_can_buy():
            return
        
        # Calculate ETH amount to buy
        eth_to_buy = self.buy_budget / current_price
        eth_to_buy = self._round_quantity(eth_to_buy)
        
        if eth_to_buy < self.min_qty:
            self.logger.log_warning(f"Buy amount {eth_to_buy} below minimum {self.min_qty}")
            return
        
        if self.config.paper_trading:
            # Paper trading
            cost = eth_to_buy * current_price
            
            # Update balances
            self.eth_balance += eth_to_buy
            self.usdt_balance -= cost
            self.trade_count += 1
            
            # Track for next sell
            self.next_sell_amount_eth = eth_to_buy
            self.last_buy_amount = eth_to_buy
            self.last_buy_price = current_price
            
            # Reset buy budget to base (profit will be added on next sell)
            self.buy_budget = self.base_trade_size
            
            self.logger.log_trade("BUY", current_price, eth_to_buy, cost)
            self.set_triggers(current_price)
            
            console.print(
                f"[green]✓ BUY[/green] {eth_to_buy:.6f} {self.config.base_asset} "
                f"@ ${current_price:,.2f} | "
                f"Budget: ${self.buy_budget:.2f}"
            )
            
            self.notifier.send_trade_alert("BUY", eth_to_buy, current_price, cost)
            
            if self.daily_summary:
                self.daily_summary.record_trade()
            
        else:
            # Live trading
            try:
                order = self.client.order_market_buy(
                    symbol=self.config.symbol,
                    quantity=f"{eth_to_buy:.8f}"
                )
                actual_qty = float(order['executedQty'])
                actual_total = sum(float(fill['price']) * float(fill['qty']) for fill in order['fills'])
                
                # Update balances
                self.eth_balance += actual_qty
                self.usdt_balance -= actual_total
                self.trade_count += 1
                
                # Track for next sell
                self.next_sell_amount_eth = actual_qty
                self.last_buy_amount = actual_qty
                self.last_buy_price = current_price
                
                # Reset buy budget to base (profit will be added on next sell)
                self.buy_budget = self.base_trade_size
                
                self.logger.log_trade("BUY", current_price, actual_qty, actual_total)
                self.set_triggers(current_price)
                
                console.print(
                    f"[green]✓ BUY[/green] {actual_qty:.6f} {self.config.base_asset} "
                    f"@ ${current_price:,.2f} | "
                    f"Budget: ${self.buy_budget:.2f}"
                )
                
                self.notifier.send_trade_alert("BUY", actual_qty, current_price, actual_total)
                
                if self.daily_summary:
                    self.daily_summary.record_trade()
                
            except BinanceAPIException as e:
                self.logger.log_error(f"Buy order failed: {e}")
                console.print(f"[red]Buy failed: {e}[/red]")
    
    def check_triggers(self, current_price: float):
        """Check if any triggers are hit"""
        # Check sell trigger
        if current_price >= self.sell_trigger:
            self.execute_sell(current_price)
        
        # Check buy trigger
        elif current_price <= self.buy_trigger:
            self.execute_buy(current_price)
    
    def display_status(self, current_price: float):
        """Display current bot status"""
        console.clear()
        
        portfolio_value = self.calculate_portfolio_value()
        
        table = Table(
            title=f"📊 {BOT_NAME} v{BOT_VERSION} - Status",
            box=box.ROUNDED,
            border_style="cyan"
        )
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        mode = "🧪 PAPER" if self.config.paper_trading else "🔴 LIVE"
        
        table.add_row("Symbol", self.config.symbol)
        table.add_row("Mode", mode)
        table.add_row("Current Price", f"${current_price:,.2f}")
        table.add_row("", "")
        
        # Triggers
        buy_dist = ((current_price - self.buy_trigger) / self.buy_trigger) * 100
        sell_dist = ((self.sell_trigger - current_price) / current_price) * 100
        
        table.add_row("Reference Price", f"${self.reference_price:,.2f}")
        table.add_row("🟢 BUY Trigger (-1%)", f"${self.buy_trigger:,.2f} ({buy_dist:+.2f}% away)")
        table.add_row("🔴 SELL Trigger (+1.5%)", f"${self.sell_trigger:,.2f} ({sell_dist:+.2f}% away)")
        table.add_row("", "")
        
        # Balances
        table.add_row(f"{self.config.base_asset} Balance", f"{self.eth_balance:.6f}")
        table.add_row("USDT Balance", f"${self.usdt_balance:,.2f}")
        table.add_row("Portfolio Value", f"${portfolio_value:,.2f}")
        table.add_row("", "")
        
        # P&L
        total_pnl = portfolio_value - self.initial_portfolio
        pnl_pct = (total_pnl / self.initial_portfolio) * 100
        pnl_color = "green" if total_pnl >= 0 else "red"
        
        table.add_row("Initial Investment", f"${self.initial_portfolio:,.2f}")
        table.add_row("Total P&L", f"[{pnl_color}]${total_pnl:+,.2f} ({pnl_pct:+.2f}%)[/{pnl_color}]")
        table.add_row("Realized Profit", f"[green]${self.cumulative_profit:+,.2f}[/green]")
        table.add_row("", "")
        
        # Compounding info
        base_growth = ((self.buy_budget / self.base_trade_size) - 1) * 100
        growth_color = "green" if base_growth >= 0 else "yellow"
        
        table.add_row("Base Trade Size", f"${self.base_trade_size:.2f}")
        table.add_row("Current Buy Budget", f"${self.buy_budget:.2f}")
        table.add_row("Budget Growth", f"[{growth_color}]+{base_growth:.2f}%[/{growth_color}]")
        table.add_row("Next Sell Amount", f"{self.next_sell_amount_eth:.6f} {self.config.base_asset}")
        table.add_row("", "")
        
        table.add_row("Total Trades", str(self.trade_count))
        
        console.print(table)
        console.print(f"\n[dim]Strategy: ETH-based | Asymmetric (-1% / +1.5%) | 80/20 profit split[/dim]")
        if self.notifier.enabled:
            console.print(f"[dim]Telegram: Enabled | Daily summary at {self.config.summary_hour}:00 AM[/dim]")
        console.print("[dim]Press Ctrl+C to stop[/dim]")
    
    def run(self):
        """Main bot loop"""
        self.logger.log_info("Starting ETH-based grid bot...")
        
        # Set initial triggers
        current_price = self.get_current_price()
        self.set_triggers(current_price)
        
        console.print("\n[green]✓ Bot is now running![/green]")
        console.print("[dim]Waiting for price triggers...[/dim]\n")
        time.sleep(3)
        
        try:
            consecutive_failures = 0
            
            while True:
                try:
                    current_price = self.get_current_price()
                    
                    if current_price > 0:
                        self.check_triggers(current_price)
                        self.display_status(current_price)
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                        self.logger.log_warning(f"Price fetch failed ({consecutive_failures}/10)")
                        if consecutive_failures >= 10:
                            self.logger.log_error("Too many failures, pausing for 60s")
                            time.sleep(60)
                            consecutive_failures = 0
                    
                    time.sleep(5)
                    
                except Exception as e:
                    consecutive_failures += 1
                    self.logger.log_error(f"Loop error: {e}")
                    self.notifier.send_error_alert(str(e))
                    time.sleep(10)
                    
        except KeyboardInterrupt:
            console.print("\n[yellow]Bot stopped by user[/yellow]")
            self.logger.log_info("Bot stopped by user")
            
            if self.daily_summary:
                self.daily_summary.stop()
            
            final_price = self.get_current_price()
            if final_price > 0:
                self.display_status(final_price)

# === Main Entry Point ===
def main():
    try:
        wizard = SetupWizard()
        config = wizard.run()
        
        # Confirmation for live trading
        if not config.paper_trading:
            console.print("\n[bold yellow]⚠️  FINAL CONFIRMATION[/bold yellow]")
            confirm = questionary.confirm(
                "You selected LIVE trading with REAL money. Continue?",
                default=False,
                style=custom_style
            ).ask()
            
            if not confirm:
                console.print("[yellow]Cancelled. Please restart for paper trading.[/yellow]")
                return
        
        bot = ETHBasedGridBot(config)
        bot.run()
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Setup cancelled by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
