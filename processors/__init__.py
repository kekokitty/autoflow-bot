"""
AutoFlow Bot - Processors Module
"""

from processors.data_cleaner import DataCleaner
from processors.price_analyzer import PriceAlert, PriceAnalyzer
from processors.trend_detector import (
    PatternType,
    TrendAnalysis,
    TrendDetector,
    TrendDirection,
)

__all__ = [
    # Price Analyzer
    "PriceAnalyzer",
    "PriceAlert",
    # Trend Detector
    "TrendDetector",
    "TrendAnalysis",
    "TrendDirection",
    "PatternType",
    # Data Cleaner
    "DataCleaner",
]
