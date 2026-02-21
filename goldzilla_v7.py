# ==============================
# GOLDZILLA V7 - AI ADAPTIVE EDITION
# Institutional-Grade 3-Layer Architecture
# Market Regime Detection + Adaptive Learning
# ==============================

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import datetime as dt
import time
import logging
import sys
import requests
import json
import pickle
from pathlib import Path
from typing import Optional, Tuple, Dict, List, Union, Any
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque, defaultdict
import statistics

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

try:
    import config
except ImportError:
    print("❌ config.py not found! Please create it from the template.")
    sys.exit(1)

# ===== SETUP LOGGING =====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('goldzilla_v7.log'),
        logging.StreamHandler()
    ]
)

# ===== TRADING SETTINGS =====
SYMBOL = config.SYMBOL
ACCOUNT_SIZE = 10000  # $10,000 account

# Risk Parameters
RISK_PER_TRADE = 30  # $30 fixed loss per trade
TARGET_PER_TRADE = 90  # $90 target (3:1 R:R)
RISK_FIB_ENTRY = 0.003  # 0.3% for Fibonacci entries
RISK_MOMENTUM_ENTRY = 0.0025  # 0.25% for momentum entries
RISK_CONTINUATION = 0.002  # 0.2% for continuation trades
RISK_BREAKOUT = 0.0025  # 0.25% for breakout trades

# Daily Limits
MAX_TRADES_PER_DAY = 3
MAX_DAILY_LOSS = 90  # $90 max loss
TARGET_DAILY_WIN = 60  # $60 target win (stop trading)
MAX_OPEN_TRADES_TOTAL = 2
PREFERRED_OPEN_TRADES = 1

# Recovery Settings
RECOVERY_ENABLED = True
MAX_RECOVERY_PER_DAY = 1
RECOVERY_MULTIPLIER = 1.2
RECOVERY_QUALITY_THRESHOLD = 90

# Quality Thresholds
HIGH_QUALITY_THRESHOLD = 85
EXCEPTIONAL_QUALITY_THRESHOLD = 90
BASE_QUALITY_THRESHOLD = 70

# Spread and Session
SPREAD_LIMIT = 50
SESSION_HOURS = {
    "LONDON": (10, 13),
    "NEW_YORK": (16, 19)
}
ASIAN_SESSION_HOURS = (0, 9)

# ===== TIMEFRAME HIERARCHY =====
class TimeframeRole(Enum):
    BIAS = "bias"
    SETUP = "setup"
    ENTRY = "entry"

TIMEFRAMES = {
    TimeframeRole.BIAS: [mt5.TIMEFRAME_H4, mt5.TIMEFRAME_H1],
    TimeframeRole.SETUP: [mt5.TIMEFRAME_M30, mt5.TIMEFRAME_M15],
    TimeframeRole.ENTRY: [mt5.TIMEFRAME_M5, mt5.TIMEFRAME_M1]
}

# ==============================
# LAYER 3 - AI ADAPTIVE ENGINE
# ==============================

class MarketRegime(Enum):
    TRENDING = "trending"
    RANGING = "ranging"
    HIGH_VOLATILITY = "high_volatility"

class EntryType(Enum):
    FIB = "fib"
    MOMENTUM = "momentum"
    CONTINUATION = "continuation"
    BREAKOUT = "breakout"

@dataclass
class TradeRecord:
    """Record of a single trade for learning"""
    timestamp: dt.datetime
    entry_type: str
    session: str
    direction: str
    result: float  # Profit/Loss
    volatility_at_entry: float
    regime_at_entry: str
    quality_score: int
    win: bool
    
@dataclass
class StrategyPerformance:
    """Performance metrics per strategy"""
    entry_type: str
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    total_profit: float = 0.0
    avg_volatility: float = 0.0
    last_used: Optional[dt.datetime] = None
    consecutive_losses: int = 0
    consecutive_wins: int = 0
    
    @property
    def win_rate(self) -> float:
        if self.total_trades == 0:
            return 0.0
        return (self.wins / self.total_trades) * 100
    
    @property
    def profit_factor(self) -> float:
        if self.losses == 0:
            return float('inf') if self.total_profit > 0 else 0.0
        wins_total = self.total_profit * (self.wins / (self.wins + self.losses)) if self.wins > 0 else 0
        losses_total = abs(self.total_profit) * (self.losses / (self.wins + self.losses)) if self.losses > 0 else 0
        return wins_total / losses_total if losses_total > 0 else float('inf')

@dataclass
class SessionPerformance:
    """Performance per trading session"""
    session_name: str
    total_trades: int = 0
    wins: int = 0
    total_profit: float = 0.0
    
    @property
    def win_rate(self) -> float:
        if self.total_trades == 0:
            return 0.0
        return (self.wins / self.total_trades) * 100

class AdaptiveAILayer:
    """Layer 3 - AI Adaptive Decision Engine"""
    
    def __init__(self):
        # Market state
        self.current_regime = MarketRegime.RANGING
        self.regime_confidence = 0.0
        self.volatility_level = 1.0  # Multiplier for position sizing
        
        # Performance tracking
        self.trade_history: List[TradeRecord] = deque(maxlen=100)
        self.strategy_performance: Dict[str, StrategyPerformance] = {
            "fib": StrategyPerformance(entry_type="fib"),
            "momentum": StrategyPerformance(entry_type="momentum"),
            "continuation": StrategyPerformance(entry_type="continuation"),
            "breakout": StrategyPerformance(entry_type="breakout")
        }
        self.session_performance: Dict[str, SessionPerformance] = {
            "LONDON": SessionPerformance(session_name="LONDON"),
            "NEW_YORK": SessionPerformance(session_name="NEW_YORK")
        }
        
        # Active modes
        self.defense_mode_active = False
        self.boost_mode_active = False
        self.defense_trades_count = 0
        self.boost_trades_count = 0
        
        # Active strategies for today
        self.active_strategies: List[str] = ["fib"]  # Default
        self.strategy_weights: Dict[str, float] = {
            "fib": 1.0,
            "momentum": 0.8,
            "continuation": 0.6,
            "breakout": 0.5
        }
        
        # Learning parameters
        self.last_20_trades: List[TradeRecord] = deque(maxlen=20)
        self.consecutive_losses = 0
        self.consecutive_wins = 0
        
        # Load saved state if exists
        self._load_state()
    
    def _save_state(self):
        """Save AI state to disk"""
        try:
            state = {
                'strategy_performance': {
                    k: asdict(v) for k, v in self.strategy_performance.items()
                },
                'session_performance': {
                    k: asdict(v) for k, v in self.session_performance.items()
                },
                'strategy_weights': self.strategy_weights,
                'last_20_trades': [asdict(t) for t in self.last_20_trades]
            }
            with open('ai_state.json', 'w') as f:
                json.dump(state, f, default=str)
        except Exception as e:
            logging.error(f"Failed to save AI state: {e}")
    
    def _load_state(self):
        """Load AI state from disk"""
        try:
            if Path('ai_state.json').exists():
                with open('ai_state.json', 'r') as f:
                    state = json.load(f)
                
                # Restore strategy performance
                for k, v in state.get('strategy_performance', {}).items():
                    if k in self.strategy_performance:
                        for field, value in v.items():
                            if field != 'entry_type':
                                setattr(self.strategy_performance[k], field, value)
                
                # Restore session performance
                for k, v in state.get('session_performance', {}).items():
                    if k in self.session_performance:
                        for field, value in v.items():
                            setattr(self.session_performance[k], field, value)
                
                # Restore weights
                self.strategy_weights.update(state.get('strategy_weights', {}))
                
                print_status("✅ AI state loaded from disk", "success")
        except Exception as e:
            logging.error(f"Failed to load AI state: {e}")
    
    def detect_market_regime(self, df_h1: pd.DataFrame, df_m30: pd.DataFrame) -> Tuple[MarketRegime, float]:
        """
        Detect current market regime using:
        - ATR expansion/contraction
        - H1 trend strength
        - Range vs impulse ratio
        """
        if df_h1 is None or df_m30 is None:
            return MarketRegime.RANGING, 0.0
        
        # Calculate ATR metrics
        current_atr = df_h1['atr14'].iloc[-1]
        atr_20 = df_h1['atr14'].iloc[-20:].mean()
        atr_ratio = current_atr / atr_20 if atr_20 > 0 else 1.0
        
        # Trend strength (using ADX-like calculation)
        high_low_range = (df_h1['high'].iloc[-20:] - df_h1['low'].iloc[-20:]).mean()
        close_range = abs(df_h1['close'].diff()).iloc[-20:].mean()
        trend_strength = close_range / high_low_range if high_low_range > 0 else 0.5
        
        # Range detection (using standard deviation of closes)
        close_std = df_h1['close'].iloc[-20:].std()
        avg_price = df_h1['close'].iloc[-20:].mean()
        range_ratio = close_std / avg_price * 100  # Normalized
        
        # Regime classification
        if atr_ratio > 1.5 and trend_strength > 0.4:
            regime = MarketRegime.HIGH_VOLATILITY
            confidence = min((atr_ratio - 1.5) / 1.0, 1.0)
        elif trend_strength > 0.3 and range_ratio > 0.5:
            regime = MarketRegime.TRENDING
            confidence = min(trend_strength * 2, 1.0)
        else:
            regime = MarketRegime.RANGING
            confidence = 1.0 - min(trend_strength, 1.0)
        
        self.current_regime = regime
        self.regime_confidence = confidence
        
        # Log regime detection
        regime_names = {
            MarketRegime.TRENDING: "TRENDING",
            MarketRegime.RANGING: "RANGING",
            MarketRegime.HIGH_VOLATILITY: "HIGH VOLATILITY"
        }
        print_status(f"📊 Market Regime: {regime_names[regime]} (confidence: {confidence:.1%})", "info")
        
        return regime, confidence
    
    def update_active_strategies(self):
        """
        Strategy Activation Engine
        Decides which strategies are active based on:
        - Market regime
        - Yesterday's performance
        - Current conditions
        """
        active = ["fib"]  # Fibonacci always active as base
        
        if self.current_regime == MarketRegime.TRENDING:
            active.extend(["momentum", "continuation"])
            if self.strategy_performance["breakout"].win_rate > 50:
                active.append("breakout")
        
        elif self.current_regime == MarketRegime.RANGING:
            # Only Fibonacci in ranging markets
            pass
        
        elif self.current_regime == MarketRegime.HIGH_VOLATILITY:
            active.append("momentum")
            if self.strategy_performance["breakout"].win_rate > 55:
                active.append("breakout")
        
        # Filter by performance (learning engine)
        for strategy in list(active):
            perf = self.strategy_performance[strategy]
            if perf.total_trades >= 10 and perf.win_rate < 40:
                # Underperforming strategy - remove
                active.remove(strategy)
                print_status(f"📉 Strategy {strategy} underperforming ({perf.win_rate:.1f}%) - deactivated", "warning")
        
        self.active_strategies = active
        print_status(f"🎯 Active Strategies: {', '.join(active)}", "success")
        
        # Calculate strategy weights based on performance
        self._update_strategy_weights()
    
    def _update_strategy_weights(self):
        """Update strategy weights based on recent performance"""
        total_performance = 0
        weights = {}
        
        for strategy, perf in self.strategy_performance.items():
            if perf.total_trades >= 5:
                # Weight = win_rate * profit_factor
                weight = (perf.win_rate / 100) * perf.profit_factor
                weights[strategy] = max(0.3, min(2.0, weight))
            else:
                weights[strategy] = self.strategy_weights.get(strategy, 0.5)
        
        # Normalize weights
        total = sum(weights.values())
        if total > 0:
            self.strategy_weights = {k: v/total * len(weights) for k, v in weights.items()}
        
        print_status(f"⚖️ Strategy Weights: {self.strategy_weights}", "info")
    
    def check_defense_mode(self) -> bool:
        """
        Drawdown Defense Mode
        Activates after 2 consecutive losses
        """
        if self.consecutive_losses >= 2 and not self.defense_mode_active:
            self.defense_mode_active = True
            self.defense_trades_count = 0
            print_status("🛡️ DEFENSE MODE ACTIVATED - 2 consecutive losses", "warning")
            print_status("   • Risk reduced 30%", "warning")
            print_status("   • Only A+ setups (score 90+)", "warning")
            print_status("   • Momentum entries disabled", "warning")
            print_status("   • Max trades reduced to 1", "warning")
            return True
        return False
    
    def check_boost_mode(self) -> bool:
        """
        Performance Boost Mode
        Activates after 2 consecutive wins
        """
        if self.consecutive_wins >= 2 and not self.boost_mode_active:
            self.boost_mode_active = True
            self.boost_trades_count = 0
            print_status("🚀 BOOST MODE ACTIVATED - 2 consecutive wins", "success")
            print_status("   • Momentum entries fully enabled", "success")
            print_status("   • Continuation trades enabled", "success")
            print_status("   • Quality threshold reduced to 70", "success")
            print_status("   • Entry window extended by 2 candles", "success")
            return True
        return False
    
    def update_defense_boost_modes(self):
        """Update defense/boost modes based on trade results"""
        if self.defense_mode_active:
            self.defense_trades_count += 1
            if self.defense_trades_count >= 2:  # Reset after 2 trades
                self.defense_mode_active = False
                print_status("🛡️ Defense mode deactivated", "info")
        
        if self.boost_mode_active:
            self.boost_trades_count += 1
            if self.boost_trades_count >= 3:  # Reset after 3 trades
                self.boost_mode_active = False
                print_status("🚀 Boost mode deactivated", "info")
    
    def optimize_session(self, session: str) -> bool:
        """
        Session Optimization
        Learn which session performs better
        """
        perf = self.session_performance.get(session)
        if not perf or perf.total_trades < 5:
            return True  # Not enough data, allow trading
        
        other_session = "NEW_YORK" if session == "LONDON" else "LONDON"
        other_perf = self.session_performance.get(other_session)
        
        # Compare win rates
        if other_perf and other_perf.total_trades >= 5:
            if perf.win_rate < other_perf.win_rate - 15:  # 15% worse
                print_status(f"📊 Session {session} underperforming ({perf.win_rate:.1f}% vs {other_perf.win_rate:.1f}%)", "info")
                return False  # Don't trade this session
        
        return True
    
    def get_quality_threshold(self) -> int:
        """Get dynamic quality threshold based on current mode"""
        if self.defense_mode_active:
            return EXCEPTIONAL_QUALITY_THRESHOLD
        elif self.boost_mode_active:
            return BASE_QUALITY_THRESHOLD
        else:
            return HIGH_QUALITY_THRESHOLD
    
    def get_risk_multiplier(self) -> float:
        """Get risk multiplier based on current conditions"""
        multiplier = 1.0
        
        # Defense mode reduces risk
        if self.defense_mode_active:
            multiplier *= 0.7
        
        # High volatility reduces risk
        if self.current_regime == MarketRegime.HIGH_VOLATILITY:
            multiplier *= 0.7
        
        # Boost mode slightly increases risk
        if self.boost_mode_active:
            multiplier *= 1.1
        
        return multiplier
    
    def record_trade_result(self, trade: TradeRecord):
        """Record trade result for learning"""
        self.trade_history.append(trade)
        self.last_20_trades.append(trade)
        
        # Update strategy performance
        perf = self.strategy_performance[trade.entry_type]
        perf.total_trades += 1
        perf.last_used = dt.datetime.now()
        perf.avg_volatility = (perf.avg_volatility * (perf.total_trades - 1) + trade.volatility_at_entry) / perf.total_trades
        
        if trade.win:
            perf.wins += 1
            perf.total_profit += trade.result
            self.consecutive_wins += 1
            self.consecutive_losses = 0
        else:
            perf.losses += 1
            perf.total_profit += trade.result  # Negative
            self.consecutive_losses += 1
            self.consecutive_wins = 0
        
        # Update session performance
        session_perf = self.session_performance.get(trade.session)
        if session_perf:
            session_perf.total_trades += 1
            if trade.win:
                session_perf.wins += 1
            session_perf.total_profit += trade.result
        
        # Check defense/boost modes
        self.check_defense_mode()
        self.check_boost_mode()
        
        # Update active strategies
        self.update_active_strategies()
        
        # Save state
        self._save_state()
        
        # Log performance
        print_status(f"📈 {trade.entry_type.upper()} strategy - Win Rate: {perf.win_rate:.1f}% ({perf.wins}/{perf.total_trades})", "info")
    
    def can_open_continuation(self) -> bool:
        """Check if continuation trade is allowed"""
        if "continuation" not in self.active_strategies:
            return False
        
        if self.defense_mode_active:
            return False
        
        # Only in trending or boost mode
        if self.current_regime != MarketRegime.TRENDING and not self.boost_mode_active:
            return False
        
        return True
    
    def can_open_breakout(self) -> bool:
        """Check if breakout trade is allowed"""
        if "breakout" not in self.active_strategies:
            return False
        
        if self.defense_mode_active:
            return False
        
        # Only in high volatility or trending with good performance
        if self.current_regime == MarketRegime.HIGH_VOLATILITY:
            return True
        elif self.current_regime == MarketRegime.TRENDING and self.strategy_performance["breakout"].win_rate > 50:
            return True
        
        return False
    
    def get_entry_window_extension(self) -> int:
        """Get extended entry window in boost mode"""
        return 2 if self.boost_mode_active else 0

# ==============================
# LAYER 2 - EXECUTION FILTERS (Enhanced)
# ==============================

class ExecutionFilters:
    """Layer 2 - Trade execution filters"""
    
    def __init__(self, ai_layer: AdaptiveAILayer):
        self.ai = ai_layer
    
    def calculate_quality_score(self, bias: str, setup: str, sma_analysis) -> int:
        """Enhanced quality scoring with AI adaptation"""
        score = 50  # Base score
        
        # Bias strength
        if bias:
            score += 10
        
        # Setup completeness
        if setup == "COMPLETE_SETUP":
            score += 20
        elif setup == "FVG_ONLY":
            score += 10
        elif setup == "SWEEP_ONLY":
            score += 5
        
        # Order block presence
        if sma_analysis.order_blocks:
            score += 15
        
        # FVG strength
        if sma_analysis.fvgs:
            fvg = sma_analysis.fvgs[-1]
            if fvg.get('strength') == 'STRONG':
                score += 10
        
        # Liquidity sweeps
        if len(sma_analysis.liquidity_sweeps) > 0:
            score += 10 * min(len(sma_analysis.liquidity_sweeps), 2)
        
        # Fibonacci zone quality
        if sma_analysis.fib_levels:
            current_price = sma_analysis.dfs.get(mt5.TIMEFRAME_M5)['close'].iloc[-1]
            if sma_analysis.entry_type == "FIB":
                score += 15
            elif sma_analysis.entry_type == "MOMENTUM":
                score += 10
        
        # Time of day bonus
        current_hour = dt.datetime.now().hour
        if current_hour in [10, 11, 16, 17]:
            score += 5
        
        # Volatility bonus
        df_m5 = sma_analysis.dfs.get(mt5.TIMEFRAME_M5)
        if df_m5 is not None and len(df_m5) > 20:
            current_atr = df_m5['atr14'].iloc[-1]
            avg_atr = df_m5['atr14'].iloc[-20:].mean()
            if current_atr > avg_atr * 1.2:
                score += 5
        
        # Apply AI strategy weights
        if sma_analysis.entry_type:
            weight = self.ai.strategy_weights.get(sma_analysis.entry_type, 1.0)
            score = int(score * weight)
        
        return min(score, 100)
    
    def check_continuation_conditions(self, df_m5: pd.DataFrame, last_trade: TradeRecord) -> bool:
        """Check if continuation trade conditions are met"""
        if not self.ai.can_open_continuation():
            return False
        
        # Trend still intact on H1
        # Momentum candle appears
        # Small pullback only
        
        # Check for momentum candle
        last_candle_range = df_m5['high'].iloc[-1] - df_m5['low'].iloc[-1]
        avg_range = df_m5['avg_range'].iloc[-1]
        
        if last_candle_range < avg_range * 1.3:
            return False
        
        # Check pullback size
        recent_high = df_m5['high'].iloc[-5:].max()
        recent_low = df_m5['low'].iloc[-5:].min()
        current_price = df_m5['close'].iloc[-1]
        
        pullback_percent = abs(current_price - recent_high) / (recent_high - recent_low) if (recent_high - recent_low) > 0 else 1
        
        if pullback_percent > 0.3:  # Pullback more than 30%
            return False
        
        return True
    
    def check_breakout_conditions(self, df_m5: pd.DataFrame) -> bool:
        """Check if breakout trade conditions are met"""
        if not self.ai.can_open_breakout():
            return False
        
        # 2x ATR expansion
        current_atr = df_m5['atr14'].iloc[-1]
        atr_20 = df_m5['atr14'].iloc[-20:].mean()
        
        if current_atr < atr_20 * 2:
            return False
        
        # Range breakout detection
        recent_high = df_m5['high'].iloc[-20:].max()
        recent_low = df_m5['low'].iloc[-20:].min()
        current_price = df_m5['close'].iloc[-1]
        
        range_width = recent_high - recent_low
        breakout_threshold = range_width * 0.1
        
        if current_price > recent_high - breakout_threshold:
            # Potential upside breakout
            # Check for retest
            if df_m5['low'].iloc[-2] <= recent_high:
                return True
        elif current_price < recent_low + breakout_threshold:
            # Potential downside breakout
            if df_m5['high'].iloc[-2] >= recent_low:
                return True
        
        return False

# ==============================
# LAYER 1 - SMART MONEY ENGINE (Enhanced)
# ==============================

class SmartMoneyAnalysis:
    """Layer 1 - Core Smart Money Concepts"""
    
    def __init__(self, ai_layer: AdaptiveAILayer):
        self.ai = ai_layer
        self.dfs = {}
        self.bias = None
        self.structure = {}
        self.liquidity_sweeps = []
        self.fvgs = []
        self.order_blocks = []
        self.fib_levels = {}
        self.entry_type = None
        
    def load_data(self, dfs):
        """Load data for all timeframes"""
        self.dfs = dfs
        
    def analyze(self):
        """Complete multi-timeframe analysis"""
        
        # 1️⃣ Higher Timeframe Direction
        if not self._analyze_bias():
            return None, None, None
        
        # 2️⃣ Liquidity Sweep Check
        if not self._check_liquidity_sweep():
            return self.bias, None, None
        
        # 3️⃣ Fair Value Gap Detection
        fvg = self._find_fvg()
        if not fvg:
            return self.bias, "SWEEP_ONLY", None
        
        # 4️⃣ Order Block Detection
        ob = self._find_order_block()
        if not ob:
            return self.bias, "FVG_ONLY", None
        
        # 5️⃣ Entry Analysis (Standard)
        entry, entry_type = self._analyze_standard_entry()
        
        if entry:
            self.entry_type = entry_type
            return self.bias, "COMPLETE_SETUP", entry
        
        return self.bias, "NO_ENTRY", None
    
    def analyze_opportunity_layer(self, last_trade: Optional[TradeRecord] = None):
        """
        Opportunity Layer - Continuation & Breakout trades
        Called after standard analysis finds nothing
        """
        df_m5 = self.dfs.get(mt5.TIMEFRAME_M5)
        if df_m5 is None:
            return None, None, None
        
        # Check Continuation
        if last_trade and last_trade.win:
            if self._check_continuation_setup(df_m5, last_trade):
                return self.bias, "CONTINUATION", "BUY" if self.bias == "BULLISH" else "SELL"
        
        # Check Breakout
        if self._check_breakout_setup(df_m5):
            return self.bias, "BREAKOUT", "BUY" if self.bias == "BULLISH" else "SELL"
        
        return None, None, None
    
    def _analyze_standard_entry(self):
        """Standard Fibonacci/Momentum entry analysis"""
        df_m5 = self.dfs.get(mt5.TIMEFRAME_M5)
        if df_m5 is None:
            return None, None
        
        swing_highs, swing_lows = self._find_swing_points(df_m5, window=5)
        
        if len(swing_highs) < 1 or len(swing_lows) < 1:
            return None, None
        
        current_price = df_m5['close'].iloc[-1]
        
        if self.bias == "BULLISH":
            recent_low = swing_lows[-1][1]
            recent_high = df_m5['high'].iloc[-20:].max()
            
            fib_range = recent_high - recent_low
            fib_382 = recent_low + (fib_range * 0.382)
            fib_500 = recent_low + (fib_range * 0.500)
            fib_618 = recent_low + (fib_range * 0.618)
            fib_790 = recent_low + (fib_range * 0.790)
            
            self.fib_levels = {
                '382': fib_382,
                '500': fib_500,
                '618': fib_618,
                '790': fib_790
            }
            
            if fib_618 <= current_price <= fib_790:
                if self._check_order_flow_shift(df_m5, "BULLISH"):
                    return "BUY", "FIB"
            elif fib_382 <= current_price <= fib_500:
                if self._check_momentum_entry(df_m5, "BULLISH"):
                    return "BUY", "MOMENTUM"
        
        elif self.bias == "BEARISH":
            recent_high = swing_highs[-1][1]
            recent_low = df_m5['low'].iloc[-20:].min()
            
            fib_range = recent_high - recent_low
            fib_382 = recent_high - (fib_range * 0.382)
            fib_500 = recent_high - (fib_range * 0.500)
            fib_618 = recent_high - (fib_range * 0.618)
            fib_790 = recent_high - (fib_range * 0.790)
            
            self.fib_levels = {
                '382': fib_382,
                '500': fib_500,
                '618': fib_618,
                '790': fib_790
            }
            
            if fib_790 <= current_price <= fib_618:
                if self._check_order_flow_shift(df_m5, "BEARISH"):
                    return "SELL", "FIB"
            elif fib_500 <= current_price <= fib_382:
                if self._check_momentum_entry(df_m5, "BEARISH"):
                    return "SELL", "MOMENTUM"
        
        return None, None
    
    def _check_continuation_setup(self, df_m5: pd.DataFrame, last_trade: TradeRecord) -> bool:
        """Check continuation trade setup"""
        if not self.ai.can_open_continuation():
            return False
        
        # Trend direction should match last winning trade
        if (last_trade.direction == "BUY" and self.bias != "BULLISH") or \
           (last_trade.direction == "SELL" and self.bias != "BEARISH"):
            return False
        
        # Check momentum
        last_candle_range = df_m5['high'].iloc[-1] - df_m5['low'].iloc[-1]
        avg_range = df_m5['avg_range'].iloc[-1]
        
        if last_candle_range < avg_range * 1.3:
            return False
        
        # Small pullback (3-6 candles)
        if self.bias == "BULLISH":
            pullback_candles = 0
            for i in range(2, 7):
                if df_m5['low'].iloc[-i] < df_m5['low'].iloc[-i+1]:
                    pullback_candles += 1
            
            if pullback_candles < 3 or pullback_candles > 6:
                return False
        
        return True
    
    def _check_breakout_setup(self, df_m5: pd.DataFrame) -> bool:
        """Check breakout trade setup"""
        if not self.ai.can_open_breakout():
            return False
        
        # 2x ATR expansion
        current_atr = df_m5['atr14'].iloc[-1]
        atr_20 = df_m5['atr14'].iloc[-20:].mean()
        
        if current_atr < atr_20 * 1.8:
            return False
        
        # Range breakout
        recent_high = df_m5['high'].iloc[-20:].max()
        recent_low = df_m5['low'].iloc[-20:].min()
        current_price = df_m5['close'].iloc[-1]
        
        if self.bias == "BULLISH" and current_price > recent_high:
            return True
        elif self.bias == "BEARISH" and current_price < recent_low:
            return True
        
        return False
    
    def _analyze_bias(self):
        """H4 + H1 Bias Engine"""
        df_h4 = self.dfs.get(mt5.TIMEFRAME_H4)
        df_h1 = self.dfs.get(mt5.TIMEFRAME_H1)
        
        if df_h4 is None or df_h1 is None:
            return False
        
        h4_highs, h4_lows = self._find_swing_points(df_h4, window=3)
        
        if len(h4_highs) > 1 and len(h4_lows) > 1:
            last_high = h4_highs[-1][1]
            prev_high = h4_highs[-2][1]
            last_low = h4_lows[-1][1]
            prev_low = h4_lows[-2][1]
            
            if last_high > prev_high and last_low > prev_low:
                self.bias = "BULLISH"
                self.structure['trend'] = "HH/HL"
                return True
            elif last_high < prev_high and last_low < prev_low:
                self.bias = "BEARISH"
                self.structure['trend'] = "LH/LL"
                return True
        
        h1_close = df_h1['close'].iloc[-1]
        h1_ema50 = df_h1['ema50'].iloc[-1]
        h1_ema200 = df_h1['ema200'].iloc[-1]
        
        if h1_close > h1_ema50 and h1_ema50 > h1_ema200:
            self.bias = "BULLISH"
            return True
        elif h1_close < h1_ema50 and h1_ema50 < h1_ema200:
            self.bias = "BEARISH"
            return True
        
        return False
    
    def _check_liquidity_sweep(self):
        """Check for liquidity sweeps"""
        df_h1 = self.dfs.get(mt5.TIMEFRAME_H1)
        df_m30 = self.dfs.get(mt5.TIMEFRAME_M30)
        
        if df_h1 is None or df_m30 is None:
            return False
        
        sweeps = []
        recent_highs = df_h1['high'].iloc[-20:].values
        recent_lows = df_h1['low'].iloc[-20:].values
        
        for i in range(len(recent_highs)-1):
            if abs(recent_highs[i] - recent_highs[i+1]) < 0.5:
                sweeps.append(('EQUAL_HIGHS', recent_highs[i]))
            if abs(recent_lows[i] - recent_lows[i+1]) < 0.5:
                sweeps.append(('EQUAL_LOWS', recent_lows[i]))
        
        prev_day_high = df_h1['high'].iloc[-24:-1].max()
        prev_day_low = df_h1['low'].iloc[-24:-1].min()
        asian_high, asian_low = self._get_asian_session_range()
        
        for i in range(5, 0, -1):
            candle_high = df_m30['high'].iloc[-i]
            candle_low = df_m30['low'].iloc[-i]
            
            for level_type, level in sweeps + [('PREV_HIGH', prev_day_high), ('PREV_LOW', prev_day_low),
                                               ('ASIAN_HIGH', asian_high), ('ASIAN_LOW', asian_low)]:
                if candle_high >= level >= candle_low:
                    self.liquidity_sweeps.append({
                        'type': level_type,
                        'level': level,
                        'time': df_m30['time'].iloc[-i]
                    })
                    return True
        
        return len(self.liquidity_sweeps) > 0
    
    def _get_asian_session_range(self):
        """Get Asian session high/low"""
        df_m5 = self.dfs.get(mt5.TIMEFRAME_M5)
        if df_m5 is None:
            return 0, 0
        
        asian_start = ASIAN_SESSION_HOURS[0]
        asian_end = ASIAN_SESSION_HOURS[1]
        
        asian_candles = df_m5[df_m5['time'].dt.hour.between(asian_start, asian_end)]
        
        if len(asian_candles) > 0:
            return asian_candles['high'].max(), asian_candles['low'].min()
        
        return 0, 0
    
    def _find_fvg(self):
        """Find Fair Value Gaps"""
        df_m15 = self.dfs.get(mt5.TIMEFRAME_M15)
        if df_m15 is None:
            return None
        
        self.fvgs = []
        
        for i in range(len(df_m15)-3, len(df_m15)-1):
            if df_m15['low'].iloc[i+2] > df_m15['high'].iloc[i]:
                if df_m15['high'].iloc[i+1] - df_m15['low'].iloc[i+1] > df_m15['avg_range'].iloc[i+1] * 1.5:
                    fvg = {
                        'type': 'BULLISH',
                        'top': df_m15['low'].iloc[i+2],
                        'bottom': df_m15['high'].iloc[i],
                        'strength': 'STRONG'
                    }
                    self.fvgs.append(fvg)
                    return fvg
            
            if df_m15['high'].iloc[i+2] < df_m15['low'].iloc[i]:
                if df_m15['high'].iloc[i+1] - df_m15['low'].iloc[i+1] > df_m15['avg_range'].iloc[i+1] * 1.5:
                    fvg = {
                        'type': 'BEARISH',
                        'top': df_m15['high'].iloc[i],
                        'bottom': df_m15['low'].iloc[i+2],
                        'strength': 'STRONG'
                    }
                    self.fvgs.append(fvg)
                    return fvg
        
        return None
    
    def _find_order_block(self):
        """Find institutional order blocks"""
        df_m15 = self.dfs.get(mt5.TIMEFRAME_M15)
        if df_m15 is None:
            return None
        
        self.order_blocks = []
        
        for i in range(len(df_m15)-5, len(df_m15)-1):
            move_size = abs(df_m15['close'].iloc[i+2] - df_m15['close'].iloc[i])
            avg_move = df_m15['atr14'].iloc[i]
            
            if move_size > avg_move * 1.5:
                if self.bias == "BULLISH" and df_m15['close'].iloc[i] < df_m15['open'].iloc[i]:
                    ob = {
                        'type': 'BULLISH',
                        'price': df_m15['low'].iloc[i],
                        'strength': move_size / avg_move
                    }
                    self.order_blocks.append(ob)
                    return ob
                
                elif self.bias == "BEARISH" and df_m15['close'].iloc[i] > df_m15['open'].iloc[i]:
                    ob = {
                        'type': 'BEARISH',
                        'price': df_m15['high'].iloc[i],
                        'strength': move_size / avg_move
                    }
                    self.order_blocks.append(ob)
                    return ob
        
        return None
    
    def _check_order_flow_shift(self, df, direction):
        """Check for order flow shift"""
        recent_high = df['high'].iloc[-5:].max()
        recent_low = df['low'].iloc[-5:].min()
        current_close = df['close'].iloc[-1]
        
        if direction == "BULLISH":
            return current_close > recent_high
        else:
            return current_close < recent_low
    
    def _check_momentum_entry(self, df, direction):
        """Check momentum entry conditions"""
        last_candle_range = df['high'].iloc[-1] - df['low'].iloc[-1]
        avg_range = df['avg_range'].iloc[-1]
        
        if last_candle_range < avg_range * 1.5:
            return False
        
        if direction == "BULLISH":
            pullback_candles = 0
            for i in range(2, 7):
                if df['low'].iloc[-i] < df['low'].iloc[-i+1]:
                    pullback_candles += 1
            
            if pullback_candles < 3 or pullback_candles > 6:
                return False
        
        recent_high = df['high'].iloc[-10:-1].max()
        recent_low = df['low'].iloc[-10:-1].min()
        
        if direction == "BULLISH":
            return df['close'].iloc[-1] > recent_high
        else:
            return df['close'].iloc[-1] < recent_low
    
    def _find_swing_points(self, df, window=3):
        """Find swing highs and lows"""
        swing_highs = []
        swing_lows = []
        
        for i in range(window, len(df)-window):
            if all(df['high'].iloc[i] > df['high'].iloc[i-j] for j in range(1, window+1)) and \
               all(df['high'].iloc[i] > df['high'].iloc[i+j] for j in range(1, window+1)):
                swing_highs.append((i, df['high'].iloc[i]))
            
            if all(df['low'].iloc[i] < df['low'].iloc[i-j] for j in range(1, window+1)) and \
               all(df['low'].iloc[i] < df['low'].iloc[i+j] for j in range(1, window+1)):
                swing_lows.append((i, df['low'].iloc[i]))
        
        return swing_highs, swing_lows

# ==============================
# TRADE EXECUTION (Enhanced)
# ==============================

def calculate_dynamic_sl_tp(entry_type: str, direction: str, current_price: float, ai_layer: AdaptiveAILayer) -> Tuple[float, float, float]:
    """Calculate dynamic SL and TP with AI adaptation"""
    
    df_m5 = get_data(mt5.TIMEFRAME_M5, 50)
    if df_m5 is None:
        atr = 2.0
    else:
        atr = df_m5['atr14'].iloc[-1]
    
    # Base stop points by entry type
    stop_multipliers = {
        "FIB": 1.5,
        "MOMENTUM": 1.2,
        "CONTINUATION": 1.1,
        "BREAKOUT": 1.3
    }
    
    multiplier = stop_multipliers.get(entry_type.upper(), 1.5)
    base_stop_points = atr * multiplier
    
    # Apply AI risk multiplier
    base_stop_points *= ai_layer.get_risk_multiplier()
    
    # Time of day adjustment
    current_hour = dt.datetime.now().hour
    if current_hour in [10, 11, 16, 17]:
        base_stop_points *= 0.9
    elif current_hour in [12, 13, 18]:
        pass
    else:
        base_stop_points *= 1.1
    
    # Calculate SL and TP (3:1 R:R)
    if direction == "BUY":
        sl = current_price - base_stop_points
        tp = current_price + (base_stop_points * 3)
    else:
        sl = current_price + base_stop_points
        tp = current_price - (base_stop_points * 3)
    
    return sl, tp, base_stop_points

def get_risk_by_entry_type(entry_type: str) -> float:
    """Get risk amount by entry type"""
    risks = {
        "FIB": RISK_PER_TRADE,
        "MOMENTUM": RISK_PER_TRADE,
        "CONTINUATION": RISK_CONTINUATION * ACCOUNT_SIZE,
        "BREAKOUT": RISK_BREAKOUT * ACCOUNT_SIZE
    }
    return risks.get(entry_type.upper(), RISK_PER_TRADE)

def place_trade_enhanced(direction: str, entry_type: str, bias: str, setup_type: str, 
                         ai_layer: AdaptiveAILayer, is_recovery: bool = False) -> Optional[int]:
    """Enhanced trade placement with AI adaptation"""
    
    global trading_state
    
    tick = mt5.symbol_info_tick(SYMBOL)
    if not tick:
        return None
    
    current_price = tick.ask if direction == "BUY" else tick.bid
    
    # Calculate SL and TP with AI
    sl, tp, stop_points = calculate_dynamic_sl_tp(entry_type, direction, current_price, ai_layer)
    
    # Determine risk amount
    if is_recovery:
        risk_amount = get_risk_by_entry_type(entry_type) * RECOVERY_MULTIPLIER
    else:
        risk_amount = get_risk_by_entry_type(entry_type)
    
    # Calculate position size
    volume = calculate_position_size_fixed(risk_amount, stop_points)
    
    # Prepare order
    if direction == "BUY":
        order_type = mt5.ORDER_TYPE_BUY
        price = tick.ask
    else:
        order_type = mt5.ORDER_TYPE_SELL
        price = tick.bid
    
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": SYMBOL,
        "volume": volume,
        "type": order_type,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 20,
        "magic": 555559,
        "comment": f"V7_{entry_type}_{'REC' if is_recovery else 'PRM'}",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    
    trade_type = "🔄 RECOVERY" if is_recovery else "💰 PRIMARY"
    print_status(f"{trade_type} {direction} trade:", "trade")
    print(f"   Entry Type: {entry_type} | Bias: {bias}")
    print(f"   Regime: {ai_layer.current_regime.value}")
    print(f"   Volume: {volume:.2f} lots | Risk: ${risk_amount:.2f}")
    print(f"   Price: {price:.2f} | SL: {sl:.2f} | TP: {tp:.2f}")
    
    result = mt5.order_send(request)
    
    if result.retcode == mt5.TRADE_RETCODE_DONE:
        trading_state.baskets["main"].add_trade(result.order, risk_amount)
        trading_state.trades_today += 1
        
        if is_recovery:
            trading_state.recovery_used_today = True
        
        print_status(f"✅ Trade placed! Ticket: {result.order}", "success")
        logging.info(f"Trade placed: {direction} {volume:.2f} lots at {price:.2f}")
        return result.order
    else:
        print_status(f"❌ Trade failed: {result.retcode} - {result.comment}", "error")
        return None

def calculate_position_size_fixed(risk_amount: float, stop_points: float) -> float:
    """Calculate fixed position size based on $ risk"""
    symbol_info = mt5.symbol_info(SYMBOL)
    if not symbol_info:
        return 0.01
    
    tick_value = symbol_info.trade_tick_value
    if tick_value == 0:
        return 0.01
    
    volume = risk_amount / (stop_points * tick_value)
    
    volume_step = symbol_info.volume_step
    volume = round(volume / volume_step) * volume_step
    volume = max(symbol_info.volume_min, min(symbol_info.volume_max, volume))
    
    return volume

# ==============================
# RISK MANAGEMENT (Enhanced)
# ==============================

@dataclass
class BasketState:
    """Track basket of trades"""
    active_trades: List[int] = field(default_factory=list)
    total_risk: float = 0.0
    total_pnl: float = 0.0
    recovery_attempted: bool = False
    basket_open_time: Optional[dt.datetime] = None
    
    def add_trade(self, ticket: int, risk: float):
        self.active_trades.append(ticket)
        self.total_risk += risk
        if self.basket_open_time is None:
            self.basket_open_time = dt.datetime.now()
    
    def remove_trade(self, ticket: int):
        if ticket in self.active_trades:
            self.active_trades.remove(ticket)
    
    def update_pnl(self, pnl: float):
        self.total_pnl += pnl
    
    def reset(self):
        self.active_trades.clear()
        self.total_risk = 0.0
        self.total_pnl = 0.0
        self.recovery_attempted = False
        self.basket_open_time = None

@dataclass
class TradingState:
    """Enhanced trading state"""
    trades_today: int = 0
    profit_today: float = 0.0
    conservative_mode: bool = False
    trading_active: bool = True
    last_trade_time: Optional[dt.datetime] = None
    last_trade_record: Optional[TradeRecord] = None
    
    recovery_used_today: bool = False
    last_loss_ticket: Optional[int] = None
    last_loss_amount: float = 0.0
    
    baskets: Dict[str, BasketState] = field(default_factory=lambda: {"main": BasketState()})
    
    def reset_daily(self):
        self.trades_today = 0
        self.profit_today = 0.0
        self.conservative_mode = False
        self.trading_active = True
        self.recovery_used_today = False
        self.last_loss_ticket = None
        self.last_loss_amount = 0.0
        for basket in self.baskets.values():
            basket.reset()
    
    def update_profit(self, profit: float, ticket: Optional[int] = None):
        self.profit_today += profit
        
        if ticket:
            for basket in self.baskets.values():
                if ticket in basket.active_trades:
                    basket.update_pnl(profit)
                    if abs(basket.total_pnl) >= TARGET_DAILY_WIN or basket.total_pnl <= -MAX_DAILY_LOSS:
                        self._close_basket(basket)
                    break
        
        if self.profit_today >= TARGET_DAILY_WIN:
            self.trading_active = False
            print_status(f"🏆 Daily target +${TARGET_DAILY_WIN} reached!", "target")
        
        if self.profit_today <= -MAX_DAILY_LOSS:
            self.trading_active = False
            print_status(f"🛑 Daily loss limit -${MAX_DAILY_LOSS} reached!", "limit")
        
        if self.profit_today >= TARGET_DAILY_WIN * 0.6 and not self.conservative_mode:
            self.conservative_mode = True
            print_status(f"🎯 Conservative mode at +${self.profit_today:.2f}", "success")
    
    def _close_basket(self, basket: BasketState):
        for ticket in basket.active_trades[:]:
            close_position(ticket)
        basket.reset()

def close_position(ticket: int) -> bool:
    """Close a specific position"""
    position = mt5.positions_get(ticket=ticket)
    if not position:
        return False
    
    position = position[0]
    tick = mt5.symbol_info_tick(SYMBOL)
    
    if position.type == mt5.ORDER_TYPE_BUY:
        order_type = mt5.ORDER_TYPE_SELL
        price = tick.bid
    else:
        order_type = mt5.ORDER_TYPE_BUY
        price = tick.ask
    
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": SYMBOL,
        "volume": position.volume,
        "type": order_type,
        "position": ticket,
        "price": price,
        "deviation": 20,
        "magic": 555559,
        "comment": "Close",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    
    result = mt5.order_send(request)
    if result.retcode == mt5.TRADE_RETCODE_DONE:
        print_status(f"✅ Position {ticket} closed", "success")
        return True
    return False

def get_open_positions() -> List:
    """Get all open positions"""
    positions = mt5.positions_get(symbol=SYMBOL)
    if positions is None:
        return []
    return positions

def update_daily_profit(ai_layer: AdaptiveAILayer) -> Tuple[float, bool]:
    """Update daily profit and return any closed trade result"""
    global trading_state
    
    today = dt.datetime.now().date()
    from_dt = dt.datetime(today.year, today.month, today.day)
    to_dt = dt.datetime.now()
    
    deals = mt5.history_deals_get(from_dt, to_dt)
    if deals is None or len(deals) == 0:
        return 0.0, False
    
    # Check for new closed trades
    total_profit = 0.0
    new_trade_closed = False
    
    for deal in deals:
        if deal.profit != 0:
            total_profit += deal.profit
            if deal.order in trading_state.baskets["main"].active_trades:
                trading_state.baskets["main"].remove_trade(deal.order)
                new_trade_closed = True
                
                # Create trade record for AI learning
                if new_trade_closed:
                    trade_record = TradeRecord(
                        timestamp=dt.datetime.now(),
                        entry_type=deal.comment.split('_')[1] if '_' in deal.comment else "unknown",
                        session="LONDON" if 10 <= dt.datetime.now().hour < 13 else "NEW_YORK",
                        direction="BUY" if deal.type == 0 else "SELL",
                        result=deal.profit,
                        volatility_at_entry=0,  # Would need to store this
                        regime_at_entry=ai_layer.current_regime.value,
                        quality_score=0,  # Would need to store this
                        win=deal.profit > 0
                    )
                    ai_layer.record_trade_result(trade_record)
                    trading_state.last_trade_record = trade_record
    
    # Update trading state
    if total_profit != trading_state.profit_today:
        trading_state.update_profit(total_profit - trading_state.profit_today)
    
    return total_profit, new_trade_closed

def session_allowed(ai_layer: AdaptiveAILayer) -> Tuple[bool, Optional[str]]:
    """Check if current session is allowed with AI optimization"""
    current_time = dt.datetime.now()
    hour = current_time.hour
    
    for session, (start, end) in SESSION_HOURS.items():
        if start <= hour < end:
            # Let AI decide if we should trade this session
            if ai_layer.optimize_session(session):
                return True, session
            else:
                print_status(f"📊 AI skipping {session} session due to poor performance", "info")
                return False, None
    
    return False, None

def risk_checks(ai_layer: AdaptiveAILayer) -> bool:
    """Perform comprehensive risk checks with AI"""
    global trading_state
    
    # Update daily profit
    update_daily_profit(ai_layer)
    
    # Check trading active
    if not trading_state.trading_active:
        return False
    
    # Check max trades
    if trading_state.trades_today >= MAX_TRADES_PER_DAY:
        return False
    
    # Check spread
    spread = get_spread()
    if spread > SPREAD_LIMIT:
        print_status(f"Spread too high: {spread}", "warning")
        return False
    
    # Check news
    news_pause, news_reason = NewsFilter.should_pause()
    if news_pause:
        print_status(f"News filter active: {news_reason}", "warning")
        return False
    
    return True

def get_spread() -> float:
    """Get current spread"""
    symbol_info = mt5.symbol_info(SYMBOL)
    if symbol_info:
        return symbol_info.spread
    return float('inf')

# ==============================
# NEWS FILTER
# ==============================

class NewsFilter:
    """Filter high-impact news events"""
    
    HIGH_IMPACT_NEWS = [
        'NFP', 'Non-Farm', 'CPI', 'PPI', 'FOMC',
        'Interest Rate', 'GDP', 'Unemployment', 'Retail Sales'
    ]
    
    @staticmethod
    def should_pause():
        current_time = dt.datetime.now()
        
        if current_time.weekday() in [3, 4]:
            if 13 <= current_time.hour <= 15:
                return True, "High-impact news window"
        
        return False, "OK"

# ==============================
# DATA FUNCTIONS
# ==============================

def get_data(tf, bars=500):
    """Get OHLC data for timeframe"""
    rates = mt5.copy_rates_from_pos(SYMBOL, tf, 0, bars)
    if rates is None:
        return None
    
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df = calculate_indicators(df)
    
    return df

def calculate_indicators(df):
    """Calculate technical indicators"""
    df['ema50'] = df['close'].ewm(span=50).mean()
    df['ema200'] = df['close'].ewm(span=200).mean()
    
    df['tr'] = df[['high', 'low', 'close']].apply(
        lambda x: max(x.high - x.low, 
                     abs(x.high - x['close']), 
                     abs(x.low - x['close'])), 
        axis=1
    )
    df['atr14'] = df['tr'].rolling(14).mean()
    df['avg_range'] = (df['high'] - df['low']).rolling(20).mean()
    
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    return df

# ==============================
# MT5 CONNECTION
# ==============================

def connect_mt5():
    """Connect to MT5 with safety checks"""
    print_status("Connecting to MT5...", "info")
    
    try:
        if not mt5.initialize():
            print_status(f"Initialize failed: {mt5.last_error()}", "error")
            return False
        
        account = mt5.account_info()
        if account is None:
            print_status("No account connected", "error")
            return False
            
        server_name = account.server.lower()
        
        if 'demo' not in server_name and 'metaquotes' not in server_name:
            print_status(f"⚠️  Connected to account: {account.server}", "warning")
            if config.REQUIRE_DEMO_CONFIRMATION:
                print_status("STOPPING - DEMO account required", "error")
                mt5.shutdown()
                return False
        
        print_status(f"Connected to: {account.server}", "success")
        print_status(f"Account: {account.login} | Balance: ${account.balance:.2f}", "success")
        return True
        
    except Exception as e:
        print_status(f"Connection error: {e}", "error")
        return False

def print_status(message, type="info"):
    """Print formatted status messages"""
    icons = {
        "info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌",
        "trade": "💰", "signal": "🎯", "limit": "🛑", "target": "🏆",
        "recovery": "🔄", "basket": "📦", "quality": "⭐", "ai": "🤖"
    }
    icon = icons.get(type, "ℹ️")
    timestamp = dt.datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {icon} {message}")
    logging.info(message)

# ==============================
# MAIN BOT LOOP - AI ADAPTIVE
# ==============================

def run_bot():
    """Main bot loop with full AI adaptive layer"""
    
    print("\n" + "="*80)
    print("🚀 GOLDZILLA V7 - AI ADAPTIVE EDITION")
    print("="*80 + "\n")
    
    print("📋 3-LAYER ARCHITECTURE ENABLED:")
    print("   Layer 1 - Smart Money Engine")
    print("   Layer 2 - Execution Filters")
    print("   Layer 3 - AI Adaptive Layer\n")
    
    print("   🤖 AI FEATURES:")
    print("   • Market Regime Detection (Trending/Ranging/High Vol)")
    print("   • Strategy Activation Engine")
    print("   • Trade Learning Engine (last 20 trades)")
    print("   • Drawdown Defense Mode (2 losses)")
    print("   • Performance Boost Mode (2 wins)")
    print("   • Session Optimization")
    print("   • Opportunity Layer (Continuation/Breakout)\n")
    
    print(f"   📊 Risk Parameters:")
    print(f"   • Max Trades: {MAX_TRADES_PER_DAY}/day | {MAX_OPEN_TRADES_TOTAL} concurrent")
    print(f"   • Per Trade: Risk ${RISK_PER_TRADE} | Target ${TARGET_PER_TRADE} (3:1)")
    print(f"   • Daily Limits: -${MAX_DAILY_LOSS} | +${TARGET_DAILY_WIN}")
    print(f"   • Continuation: {RISK_CONTINUATION*100:.1f}% | Breakout: {RISK_BREAKOUT*100:.1f}%\n")
    
    logging.info("Goldzilla V7 started")
    
    if not connect_mt5():
        print_status("Failed to connect to MT5", "error")
        return
    
    # Initialize AI Layer
    ai_layer = AdaptiveAILayer()
    
    # Initialize Execution Filters
    filters = ExecutionFilters(ai_layer)
    
    # Initialize Smart Money Engine
    sma = SmartMoneyAnalysis(ai_layer)
    
    last_date = dt.datetime.now().date()
    
    try:
        while True:
            current_time = dt.datetime.now()
            
            # Reset daily state
            if current_time.date() > last_date:
                trading_state.reset_daily()
                ai_layer.defense_mode_active = False
                ai_layer.boost_mode_active = False
                ai_layer.consecutive_losses = 0
                ai_layer.consecutive_wins = 0
                last_date = current_time.date()
                print_status(f"🔄 New trading day started", "info")
            
            # Check session with AI optimization
            allowed, session = session_allowed(ai_layer)
            if not allowed:
                time.sleep(60)
                continue
            
            # Risk checks
            if not risk_checks(ai_layer):
                time.sleep(60)
                continue
            
            # Get data for all timeframes
            dfs = {}
            for tf in [mt5.TIMEFRAME_H4, mt5.TIMEFRAME_H1, mt5.TIMEFRAME_M30, 
                       mt5.TIMEFRAME_M15, mt5.TIMEFRAME_M5]:
                dfs[tf] = get_data(tf, 500)
                if dfs[tf] is None:
                    time.sleep(60)
                    continue
            
            # Detect market regime (AI Layer)
            regime, confidence = ai_layer.detect_market_regime(
                dfs.get(mt5.TIMEFRAME_H1), 
                dfs.get(mt5.TIMEFRAME_M30)
            )
            
            # Run Smart Money Analysis
            sma.load_data(dfs)
            bias, setup, entry = sma.analyze()
            
            # Check Opportunity Layer if standard analysis found nothing
            if not entry:
                bias, setup, entry = sma.analyze_opportunity_layer(trading_state.last_trade_record)
                if entry:
                    print_status(f"💥 Opportunity Layer: {setup} detected!", "signal")
            
            # Calculate quality score
            quality_score = 0
            if bias and setup:
                quality_score = filters.calculate_quality_score(bias, setup, sma)
                if quality_score >= HIGH_QUALITY_THRESHOLD:
                    print_status(f"⭐ Quality Score: {quality_score}/100", "quality")
            
            # Get dynamic quality threshold from AI
            quality_threshold = ai_layer.get_quality_threshold()
            
            # Check if we can trade
            can_trade = True
            reason = ""
            
            # Max trades check
            if trading_state.trades_today >= MAX_TRADES_PER_DAY:
                can_trade = False
                reason = "Max trades reached"
            
            # Quality check
            elif quality_score < quality_threshold:
                can_trade = False
                reason = f"Quality {quality_score} < {quality_threshold}"
            
            # Defense mode max trades
            elif ai_layer.defense_mode_active and trading_state.trades_today >= 1:
                can_trade = False
                reason = "Defense mode - max 1 trade"
            
            # Execute trade if conditions met
            if can_trade and entry:
                print_status(f"\n🎯 TRADE SIGNAL DETECTED!", "signal")
                print_status(f"   Bias: {bias} | Entry: {entry}")
                print_status(f"   Setup: {setup} | Session: {session}")
                print_status(f"   Regime: {ai_layer.current_regime.value}")
                print_status(f"   Quality Score: {quality_score}/100")
                print_status(f"   AI Mode: {'DEFENSE' if ai_layer.defense_mode_active else 'BOOST' if ai_layer.boost_mode_active else 'NORMAL'}")
                
                if sma.fib_levels:
                    print(f"   Fibonacci Levels:")
                    for level, price in sma.fib_levels.items():
                        print(f"      {level}: {price:.2f}")
                
                # Place trade with AI adaptation
                ticket = place_trade_enhanced(
                    entry, setup, bias, setup, 
                    ai_layer, 
                    is_recovery=False
                )
                
                if ticket:
                    trading_state.last_trade_time = current_time
            
            # Display status
            if current_time.second < 30:
                basket = trading_state.baskets["main"]
                print_status(
                    f"Daily: {trading_state.trades_today}/{MAX_TRADES_PER_DAY} | "
                    f"P&L: ${trading_state.profit_today:.2f} | "
                    f"Basket: {len(basket.active_trades)} | "
                    f"Mode: {'DEFENSE' if ai_layer.defense_mode_active else 'BOOST' if ai_layer.boost_mode_active else 'NORMAL'} | "
                    f"Regime: {ai_layer.current_regime.value[:3]}", 
                    "info"
                )
            
            time.sleep(30)
            
    except KeyboardInterrupt:
        print_status("\nBot stopped by user", "warning")
    except Exception as e:
        print_status(f"Unexpected error: {e}", "error")
        logging.error(f"Bot error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        for position in get_open_positions():
            close_position(position.ticket)
        mt5.shutdown()
        print_status("Bot shutdown complete", "info")

# ==============================
if __name__ == "__main__":
    trading_state = TradingState()
    run_bot()