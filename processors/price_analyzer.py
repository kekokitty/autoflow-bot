"""
AutoFlow Bot - Price Analyzer
Analyze price data and detect significant changes
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from loguru import logger


@dataclass
class PriceAlert:
    """Container for price alert data."""
    monitor_id: int
    product_name: str
    current_price: float
    previous_price: float
    change_percentage: float
    change_direction: str  # "up", "down", "unchanged"
    threshold_triggered: bool
    alert_type: str  # "price_drop", "price_spike", "below_target", "all_time_low"
    url: str
    currency: str = "USD"
    metadata: Dict[str, Any] = None
    
    @property
    def savings(self) -> float:
        """Calculate savings if price dropped."""
        if self.change_direction == "down":
            return round(self.previous_price - self.current_price, 2)
        return 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "monitor_id": self.monitor_id,
            "product_name": self.product_name,
            "current_price": self.current_price,
            "previous_price": self.previous_price,
            "change_percentage": self.change_percentage,
            "change_direction": self.change_direction,
            "threshold_triggered": self.threshold_triggered,
            "alert_type": self.alert_type,
            "url": self.url,
            "currency": self.currency,
            "savings": self.savings,
            "metadata": self.metadata or {},
        }


class PriceAnalyzer:
    """Analyzer for price data and alerts."""
    
    def __init__(self):
        self.currency_symbols = {
            "USD": "$",
            "EUR": "€",
            "GBP": "£",
            "TRY": "₺",
            "JPY": "¥",
        }
    
    def calculate_change(
        self,
        current_price: float,
        previous_price: float,
    ) -> Tuple[float, str]:
        """Calculate price change percentage and direction."""
        if previous_price == 0:
            return 0.0, "unchanged"
        
        change = ((current_price - previous_price) / previous_price) * 100
        
        if change > 0.01:
            direction = "up"
        elif change < -0.01:
            direction = "down"
        else:
            direction = "unchanged"
        
        return round(change, 2), direction
    
    def check_threshold(
        self,
        current_price: float,
        previous_price: float,
        threshold_percentage: float,
    ) -> bool:
        """Check if price change exceeds threshold."""
        change, _ = self.calculate_change(current_price, previous_price)
        return abs(change) >= threshold_percentage
    
    def analyze_price_history(
        self,
        prices: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Analyze historical price data."""
        if not prices:
            return {
                "has_data": False,
                "message": "No price history available",
            }
        
        # Convert to DataFrame
        df = pd.DataFrame(prices)
        df["timestamp"] = pd.to_datetime(df.get("timestamp", df.get("created_at")))
        df["price"] = pd.to_numeric(df.get("price", df.get("numeric_value")), errors="coerce")
        df = df.dropna(subset=["price"])
        df = df.sort_values("timestamp")
        
        if df.empty:
            return {"has_data": False, "message": "No valid price data"}
        
        current_price = df["price"].iloc[-1]
        
        # Calculate statistics
        stats = {
            "has_data": True,
            "current_price": float(current_price),
            "min_price": float(df["price"].min()),
            "max_price": float(df["price"].max()),
            "avg_price": float(df["price"].mean()),
            "median_price": float(df["price"].median()),
            "std_dev": float(df["price"].std()),
            "data_points": len(df),
            "first_recorded": df["timestamp"].iloc[0].isoformat(),
            "last_recorded": df["timestamp"].iloc[-1].isoformat(),
        }
        
        # Calculate price range
        stats["price_range"] = stats["max_price"] - stats["min_price"]
        
        # Check if current is all-time low
        stats["is_all_time_low"] = current_price <= stats["min_price"]
        stats["is_all_time_high"] = current_price >= stats["max_price"]
        
        # Calculate how far from min/max
        if stats["price_range"] > 0:
            stats["position_in_range"] = (current_price - stats["min_price"]) / stats["price_range"]
        else:
            stats["position_in_range"] = 0.5
        
        # Calculate recent trend (last 7 days)
        week_ago = datetime.now() - timedelta(days=7)
        recent_df = df[df["timestamp"] >= week_ago]
        
        if len(recent_df) >= 2:
            first_price = recent_df["price"].iloc[0]
            last_price = recent_df["price"].iloc[-1]
            stats["weekly_change"], stats["weekly_trend"] = self.calculate_change(
                last_price, first_price
            )
        else:
            stats["weekly_change"] = 0
            stats["weekly_trend"] = "insufficient_data"
        
        return stats
    
    def detect_anomalies(
        self,
        prices: List[float],
        threshold_std: float = 2.0,
    ) -> List[Dict[str, Any]]:
        """Detect price anomalies using standard deviation."""
        if len(prices) < 3:
            return []
        
        arr = np.array(prices)
        mean = np.mean(arr)
        std = np.std(arr)
        
        if std == 0:
            return []
        
        anomalies = []
        for i, price in enumerate(prices):
            z_score = (price - mean) / std
            if abs(z_score) >= threshold_std:
                anomalies.append({
                    "index": i,
                    "price": price,
                    "z_score": round(z_score, 2),
                    "type": "spike" if z_score > 0 else "drop",
                })
        
        return anomalies
    
    def create_price_alert(
        self,
        monitor_id: int,
        product_name: str,
        current_price: float,
        previous_price: float,
        url: str,
        threshold: float = 0,
        target_price: Optional[float] = None,
        price_history: Optional[List[float]] = None,
        currency: str = "USD",
    ) -> Optional[PriceAlert]:
        """Create price alert if conditions are met."""
        change, direction = self.calculate_change(current_price, previous_price)
        threshold_triggered = abs(change) >= threshold
        
        # Determine alert type
        alert_type = None
        
        if direction == "down":
            if target_price and current_price <= target_price:
                alert_type = "below_target"
            elif price_history and current_price <= min(price_history):
                alert_type = "all_time_low"
            elif threshold_triggered:
                alert_type = "price_drop"
        elif direction == "up" and threshold_triggered:
            alert_type = "price_spike"
        
        # Only create alert if there's a reason
        if not alert_type and not threshold_triggered:
            return None
        
        return PriceAlert(
            monitor_id=monitor_id,
            product_name=product_name,
            current_price=current_price,
            previous_price=previous_price,
            change_percentage=change,
            change_direction=direction,
            threshold_triggered=threshold_triggered,
            alert_type=alert_type or "threshold",
            url=url,
            currency=currency,
        )
    
    def format_price(self, price: float, currency: str = "USD") -> str:
        """Format price with currency symbol."""
        symbol = self.currency_symbols.get(currency, currency)
        return f"{symbol}{price:,.2f}"
    
    def format_change(self, change: float) -> str:
        """Format percentage change with emoji."""
        if change > 0:
            return f"📈 +{change:.1f}%"
        elif change < 0:
            return f"📉 {change:.1f}%"
        return "➡️ 0%"
    
    def generate_price_report(
        self,
        product_name: str,
        current_price: float,
        stats: Dict[str, Any],
        currency: str = "USD",
    ) -> str:
        """Generate human-readable price report."""
        lines = [
            f"📊 **Price Report: {product_name}**",
            "",
            f"💰 Current: {self.format_price(current_price, currency)}",
        ]
        
        if stats.get("has_data"):
            lines.extend([
                f"📉 Min: {self.format_price(stats['min_price'], currency)}",
                f"📈 Max: {self.format_price(stats['max_price'], currency)}",
                f"📏 Avg: {self.format_price(stats['avg_price'], currency)}",
                "",
            ])
            
            if stats.get("weekly_change") is not None:
                lines.append(f"📅 7-day change: {self.format_change(stats['weekly_change'])}")
            
            if stats.get("is_all_time_low"):
                lines.append("🎉 **ALL-TIME LOW PRICE!**")
            elif stats.get("is_all_time_high"):
                lines.append("⚠️ All-time high price")
            
            lines.append(f"\n📊 Based on {stats['data_points']} data points")
        
        return "\n".join(lines)
    
    def calculate_price_prediction(
        self,
        prices: List[Dict[str, Any]],
        days_ahead: int = 7,
    ) -> Dict[str, Any]:
        """Simple price prediction using moving average."""
        if len(prices) < 7:
            return {
                "predicted": False,
                "reason": "Insufficient data for prediction",
            }
        
        df = pd.DataFrame(prices)
        df["price"] = pd.to_numeric(df.get("price", df.get("numeric_value")), errors="coerce")
        df = df.dropna(subset=["price"])
        
        # Calculate moving averages
        df["ma_7"] = df["price"].rolling(window=7).mean()
        df["ma_14"] = df["price"].rolling(window=14).mean()
        
        current = df["price"].iloc[-1]
        ma_7 = df["ma_7"].iloc[-1]
        ma_14 = df["ma_14"].iloc[-1] if len(df) >= 14 else ma_7
        
        # Simple trend-based prediction
        if ma_7 > ma_14:
            trend = "upward"
            predicted_change = ((ma_7 - ma_14) / ma_14) * 100 * (days_ahead / 7)
        else:
            trend = "downward"
            predicted_change = ((ma_7 - ma_14) / ma_14) * 100 * (days_ahead / 7)
        
        predicted_price = current * (1 + predicted_change / 100)
        
        return {
            "predicted": True,
            "current_price": float(current),
            "predicted_price": round(float(predicted_price), 2),
            "predicted_change": round(predicted_change, 2),
            "trend": trend,
            "confidence": "low",  # Simple model has low confidence
            "days_ahead": days_ahead,
        }
    
    def compare_products(
        self,
        products: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Compare prices across multiple products/sources."""
        if not products:
            return {"error": "No products to compare"}
        
        valid_products = [p for p in products if p.get("price") is not None]
        
        if not valid_products:
            return {"error": "No valid price data"}
        
        prices = [p["price"] for p in valid_products]
        
        # Find best deal
        min_price = min(prices)
        max_price = max(prices)
        best_deal = next(p for p in valid_products if p["price"] == min_price)
        
        return {
            "products": valid_products,
            "count": len(valid_products),
            "best_price": min_price,
            "worst_price": max_price,
            "best_deal": best_deal,
            "price_difference": max_price - min_price,
            "savings_potential": round((1 - min_price / max_price) * 100, 1) if max_price > 0 else 0,
        }
