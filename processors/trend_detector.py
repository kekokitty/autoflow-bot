"""
AutoFlow Bot - Trend Detector
Detect trends and patterns in data
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from loguru import logger


class TrendDirection(str, Enum):
    """Trend direction enumeration."""
    STRONG_UP = "strong_up"
    UP = "up"
    NEUTRAL = "neutral"
    DOWN = "down"
    STRONG_DOWN = "strong_down"


class PatternType(str, Enum):
    """Pattern type enumeration."""
    SUPPORT = "support"
    RESISTANCE = "resistance"
    BREAKOUT = "breakout"
    BREAKDOWN = "breakdown"
    CONSOLIDATION = "consolidation"
    VOLATILE = "volatile"


@dataclass
class TrendAnalysis:
    """Container for trend analysis results."""
    direction: TrendDirection
    strength: float  # 0-1
    slope: float
    confidence: float  # 0-1
    start_value: float
    end_value: float
    change_percentage: float
    pattern: Optional[PatternType] = None
    support_level: Optional[float] = None
    resistance_level: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "direction": self.direction.value,
            "strength": round(self.strength, 2),
            "slope": round(self.slope, 4),
            "confidence": round(self.confidence, 2),
            "start_value": self.start_value,
            "end_value": self.end_value,
            "change_percentage": round(self.change_percentage, 2),
            "pattern": self.pattern.value if self.pattern else None,
            "support_level": self.support_level,
            "resistance_level": self.resistance_level,
        }


class TrendDetector:
    """Detector for trends and patterns in time series data."""
    
    def __init__(self):
        self.min_data_points = 5
    
    def detect_trend(
        self,
        values: List[float],
        timestamps: Optional[List[datetime]] = None,
    ) -> TrendAnalysis:
        """Detect trend in a series of values."""
        if len(values) < self.min_data_points:
            return TrendAnalysis(
                direction=TrendDirection.NEUTRAL,
                strength=0,
                slope=0,
                confidence=0,
                start_value=values[0] if values else 0,
                end_value=values[-1] if values else 0,
                change_percentage=0,
            )
        
        arr = np.array(values)
        x = np.arange(len(arr))
        
        # Calculate linear regression
        slope, intercept = np.polyfit(x, arr, 1)
        
        # Calculate R-squared (confidence)
        y_pred = slope * x + intercept
        ss_res = np.sum((arr - y_pred) ** 2)
        ss_tot = np.sum((arr - np.mean(arr)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        
        # Calculate percentage change
        start_value = float(arr[0])
        end_value = float(arr[-1])
        change_pct = ((end_value - start_value) / start_value * 100) if start_value != 0 else 0
        
        # Normalize slope for strength calculation
        avg_value = np.mean(arr)
        normalized_slope = (slope / avg_value * 100) if avg_value != 0 else 0
        strength = min(abs(normalized_slope) / 10, 1)  # Cap at 1
        
        # Determine direction
        if normalized_slope > 2:
            direction = TrendDirection.STRONG_UP
        elif normalized_slope > 0.5:
            direction = TrendDirection.UP
        elif normalized_slope < -2:
            direction = TrendDirection.STRONG_DOWN
        elif normalized_slope < -0.5:
            direction = TrendDirection.DOWN
        else:
            direction = TrendDirection.NEUTRAL
        
        # Detect pattern
        pattern = self._detect_pattern(arr)
        
        # Calculate support and resistance
        support, resistance = self._calculate_levels(arr)
        
        return TrendAnalysis(
            direction=direction,
            strength=strength,
            slope=float(slope),
            confidence=max(0, r_squared),
            start_value=start_value,
            end_value=end_value,
            change_percentage=change_pct,
            pattern=pattern,
            support_level=support,
            resistance_level=resistance,
        )
    
    def _detect_pattern(self, arr: np.ndarray) -> Optional[PatternType]:
        """Detect chart pattern in data."""
        if len(arr) < 10:
            return None
        
        # Calculate volatility
        std = np.std(arr)
        mean = np.mean(arr)
        cv = std / mean if mean != 0 else 0
        
        # High volatility
        if cv > 0.1:
            return PatternType.VOLATILE
        
        # Recent price vs historical levels
        recent = arr[-5:]
        historical = arr[:-5]
        
        recent_avg = np.mean(recent)
        historical_max = np.max(historical)
        historical_min = np.min(historical)
        
        # Breakout/breakdown detection
        if recent_avg > historical_max * 1.02:
            return PatternType.BREAKOUT
        elif recent_avg < historical_min * 0.98:
            return PatternType.BREAKDOWN
        
        # Consolidation (low volatility, range-bound)
        if cv < 0.03:
            return PatternType.CONSOLIDATION
        
        # Support/resistance
        if np.allclose(recent, historical_min, rtol=0.02):
            return PatternType.SUPPORT
        elif np.allclose(recent, historical_max, rtol=0.02):
            return PatternType.RESISTANCE
        
        return None
    
    def _calculate_levels(
        self,
        arr: np.ndarray,
    ) -> Tuple[Optional[float], Optional[float]]:
        """Calculate support and resistance levels."""
        if len(arr) < 10:
            return None, None
        
        # Simple approach: use percentiles
        support = float(np.percentile(arr, 10))
        resistance = float(np.percentile(arr, 90))
        
        return round(support, 2), round(resistance, 2)
    
    def calculate_moving_averages(
        self,
        values: List[float],
        periods: List[int] = [7, 14, 30],
    ) -> Dict[str, Optional[float]]:
        """Calculate multiple moving averages."""
        arr = np.array(values)
        result = {}
        
        for period in periods:
            if len(arr) >= period:
                ma = np.mean(arr[-period:])
                result[f"ma_{period}"] = round(float(ma), 2)
            else:
                result[f"ma_{period}"] = None
        
        return result
    
    def calculate_momentum(
        self,
        values: List[float],
        period: int = 14,
    ) -> Dict[str, Any]:
        """Calculate momentum indicators."""
        if len(values) < period:
            return {"error": "Insufficient data"}
        
        arr = np.array(values)
        
        # Rate of Change (ROC)
        roc = ((arr[-1] - arr[-period]) / arr[-period] * 100) if arr[-period] != 0 else 0
        
        # Simple momentum
        momentum = arr[-1] - arr[-period]
        
        # Relative Strength Index (RSI) - simplified
        gains = []
        losses = []
        for i in range(1, min(period + 1, len(arr))):
            change = arr[i] - arr[i - 1]
            if change > 0:
                gains.append(change)
                losses.append(0)
            else:
                gains.append(0)
                losses.append(abs(change))
        
        avg_gain = np.mean(gains) if gains else 0
        avg_loss = np.mean(losses) if losses else 0
        
        if avg_loss == 0:
            rsi = 100
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
        
        return {
            "roc": round(roc, 2),
            "momentum": round(float(momentum), 2),
            "rsi": round(rsi, 2),
            "rsi_signal": "overbought" if rsi > 70 else "oversold" if rsi < 30 else "neutral",
        }
    
    def detect_seasonality(
        self,
        values: List[float],
        timestamps: List[datetime],
    ) -> Dict[str, Any]:
        """Detect seasonal patterns in data."""
        if len(values) < 30:
            return {"detected": False, "reason": "Insufficient data"}
        
        df = pd.DataFrame({"value": values, "timestamp": timestamps})
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp")
        
        # Check day of week pattern
        df["dow"] = df.index.dayofweek
        dow_means = df.groupby("dow")["value"].mean()
        dow_std = dow_means.std()
        dow_mean = dow_means.mean()
        dow_cv = dow_std / dow_mean if dow_mean != 0 else 0
        
        # Check hour of day pattern (if applicable)
        df["hour"] = df.index.hour
        hour_means = df.groupby("hour")["value"].mean()
        hour_cv = hour_means.std() / hour_means.mean() if hour_means.mean() != 0 else 0
        
        result = {
            "detected": False,
            "patterns": [],
        }
        
        if dow_cv > 0.05:
            result["detected"] = True
            best_day = dow_means.idxmax()
            worst_day = dow_means.idxmin()
            days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            result["patterns"].append({
                "type": "day_of_week",
                "best_day": days[best_day],
                "worst_day": days[worst_day],
                "variation": round(dow_cv * 100, 1),
            })
        
        if hour_cv > 0.05:
            result["detected"] = True
            best_hour = hour_means.idxmax()
            worst_hour = hour_means.idxmin()
            result["patterns"].append({
                "type": "hour_of_day",
                "best_hour": int(best_hour),
                "worst_hour": int(worst_hour),
                "variation": round(hour_cv * 100, 1),
            })
        
        return result
    
    def compare_periods(
        self,
        values: List[float],
        timestamps: List[datetime],
        period_days: int = 7,
    ) -> Dict[str, Any]:
        """Compare current period with previous period."""
        df = pd.DataFrame({"value": values, "timestamp": timestamps})
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp")
        
        now = datetime.now()
        current_start = now - timedelta(days=period_days)
        previous_start = current_start - timedelta(days=period_days)
        
        current_period = df[df["timestamp"] >= current_start]["value"]
        previous_period = df[
            (df["timestamp"] >= previous_start) & (df["timestamp"] < current_start)
        ]["value"]
        
        if len(current_period) == 0 or len(previous_period) == 0:
            return {"error": "Insufficient data for comparison"}
        
        current_avg = float(current_period.mean())
        previous_avg = float(previous_period.mean())
        
        change_pct = ((current_avg - previous_avg) / previous_avg * 100) if previous_avg != 0 else 0
        
        return {
            "current_period": {
                "avg": round(current_avg, 2),
                "min": round(float(current_period.min()), 2),
                "max": round(float(current_period.max()), 2),
                "count": len(current_period),
            },
            "previous_period": {
                "avg": round(previous_avg, 2),
                "min": round(float(previous_period.min()), 2),
                "max": round(float(previous_period.max()), 2),
                "count": len(previous_period),
            },
            "change_percentage": round(change_pct, 2),
            "change_direction": "up" if change_pct > 0 else "down" if change_pct < 0 else "unchanged",
            "period_days": period_days,
        }
    
    def generate_trend_summary(
        self,
        analysis: TrendAnalysis,
        context: str = "data",
    ) -> str:
        """Generate human-readable trend summary."""
        direction_emoji = {
            TrendDirection.STRONG_UP: "🚀",
            TrendDirection.UP: "📈",
            TrendDirection.NEUTRAL: "➡️",
            TrendDirection.DOWN: "📉",
            TrendDirection.STRONG_DOWN: "💥",
        }
        
        emoji = direction_emoji.get(analysis.direction, "📊")
        
        lines = [
            f"{emoji} **{context.title()} Trend Analysis**",
            "",
            f"Direction: {analysis.direction.value.replace('_', ' ').title()}",
            f"Strength: {analysis.strength * 100:.0f}%",
            f"Confidence: {analysis.confidence * 100:.0f}%",
            f"Change: {analysis.change_percentage:+.1f}%",
        ]
        
        if analysis.pattern:
            lines.append(f"Pattern: {analysis.pattern.value.replace('_', ' ').title()}")
        
        if analysis.support_level and analysis.resistance_level:
            lines.extend([
                "",
                f"Support: {analysis.support_level}",
                f"Resistance: {analysis.resistance_level}",
            ])
        
        return "\n".join(lines)
