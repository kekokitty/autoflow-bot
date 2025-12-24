"""
AutoFlow Bot - Processor Tests
Test data processing and analysis
"""

import pytest
from datetime import datetime, timedelta

from processors.price_analyzer import PriceAnalyzer, PriceAlert
from processors.trend_detector import TrendDetector, TrendAnalysis
from processors.data_cleaner import DataCleaner


class TestPriceAnalyzer:
    """Tests for price analysis."""
    
    @pytest.fixture
    def analyzer(self):
        """Create analyzer instance."""
        return PriceAnalyzer()
    
    def test_detect_price_drop(self, analyzer):
        """Test price drop detection."""
        current_price = 80.00
        history = [
            {"value": 100.00, "timestamp": datetime.utcnow() - timedelta(days=1)},
            {"value": 95.00, "timestamp": datetime.utcnow() - timedelta(hours=12)},
            {"value": 90.00, "timestamp": datetime.utcnow() - timedelta(hours=6)},
        ]
        
        alert = analyzer.analyze_price_change(current_price, history)
        
        assert alert is not None
        assert alert.change_percentage < 0  # Negative = price drop
    
    def test_no_alert_for_small_change(self, analyzer):
        """Test that small price changes don't trigger alerts."""
        current_price = 99.00
        history = [
            {"value": 100.00, "timestamp": datetime.utcnow() - timedelta(days=1)},
        ]
        
        # Set high threshold
        analyzer.threshold_percentage = 10.0
        alert = analyzer.analyze_price_change(current_price, history)
        
        assert alert is None
    
    def test_calculate_statistics(self, analyzer):
        """Test price statistics calculation."""
        prices = [100, 95, 90, 85, 80, 85, 90, 95, 100]
        
        stats = analyzer.calculate_statistics(prices)
        
        assert stats["min"] == 80
        assert stats["max"] == 100
        assert stats["avg"] == pytest.approx(91.11, rel=0.01)
    
    def test_is_all_time_low(self, analyzer):
        """Test all-time low detection."""
        current_price = 50.00
        history = [
            {"value": 100.00, "timestamp": datetime.utcnow() - timedelta(days=30)},
            {"value": 80.00, "timestamp": datetime.utcnow() - timedelta(days=15)},
            {"value": 60.00, "timestamp": datetime.utcnow() - timedelta(days=7)},
        ]
        
        is_atl = analyzer.is_all_time_low(current_price, history)
        
        assert is_atl is True


class TestTrendDetector:
    """Tests for trend detection."""
    
    @pytest.fixture
    def detector(self):
        """Create detector instance."""
        return TrendDetector()
    
    def test_detect_uptrend(self, detector):
        """Test upward trend detection."""
        data = [
            {"value": 100, "timestamp": datetime.utcnow() - timedelta(days=5)},
            {"value": 110, "timestamp": datetime.utcnow() - timedelta(days=4)},
            {"value": 120, "timestamp": datetime.utcnow() - timedelta(days=3)},
            {"value": 130, "timestamp": datetime.utcnow() - timedelta(days=2)},
            {"value": 140, "timestamp": datetime.utcnow() - timedelta(days=1)},
        ]
        
        trend = detector.detect_trend(data)
        
        assert trend.direction == "up"
        assert trend.strength > 0.5
    
    def test_detect_downtrend(self, detector):
        """Test downward trend detection."""
        data = [
            {"value": 140, "timestamp": datetime.utcnow() - timedelta(days=5)},
            {"value": 130, "timestamp": datetime.utcnow() - timedelta(days=4)},
            {"value": 120, "timestamp": datetime.utcnow() - timedelta(days=3)},
            {"value": 110, "timestamp": datetime.utcnow() - timedelta(days=2)},
            {"value": 100, "timestamp": datetime.utcnow() - timedelta(days=1)},
        ]
        
        trend = detector.detect_trend(data)
        
        assert trend.direction == "down"
        assert trend.strength > 0.5
    
    def test_detect_sideways(self, detector):
        """Test sideways/neutral trend detection."""
        data = [
            {"value": 100, "timestamp": datetime.utcnow() - timedelta(days=5)},
            {"value": 102, "timestamp": datetime.utcnow() - timedelta(days=4)},
            {"value": 99, "timestamp": datetime.utcnow() - timedelta(days=3)},
            {"value": 101, "timestamp": datetime.utcnow() - timedelta(days=2)},
            {"value": 100, "timestamp": datetime.utcnow() - timedelta(days=1)},
        ]
        
        trend = detector.detect_trend(data)
        
        assert trend.direction == "sideways"
    
    def test_calculate_moving_average(self, detector):
        """Test moving average calculation."""
        values = [10, 20, 30, 40, 50]
        
        ma = detector.moving_average(values, window=3)
        
        assert len(ma) == 3
        assert ma[0] == pytest.approx(20.0)  # (10+20+30)/3
        assert ma[-1] == pytest.approx(40.0)  # (30+40+50)/3


class TestDataCleaner:
    """Tests for data cleaning utilities."""
    
    @pytest.fixture
    def cleaner(self):
        """Create cleaner instance."""
        return DataCleaner()
    
    def test_remove_outliers(self, cleaner):
        """Test outlier removal."""
        data = [10, 11, 12, 100, 11, 10, 12, 11]  # 100 is outlier
        
        cleaned = cleaner.remove_outliers(data, z_threshold=2.0)
        
        assert 100 not in cleaned
        assert len(cleaned) == 7
    
    def test_normalize_text(self, cleaner):
        """Test text normalization."""
        text = "  HELLO   World  "
        
        normalized = cleaner.normalize_text(text)
        
        assert normalized == "hello world"
    
    def test_extract_numbers(self, cleaner):
        """Test number extraction from text."""
        text = "Price: $99.99, Quantity: 5, Discount: 10%"
        
        numbers = cleaner.extract_numbers(text)
        
        assert 99.99 in numbers
        assert 5 in numbers
        assert 10 in numbers
    
    def test_deduplicate(self, cleaner):
        """Test deduplication."""
        items = [
            {"id": 1, "name": "Item A"},
            {"id": 2, "name": "Item B"},
            {"id": 1, "name": "Item A"},  # Duplicate
        ]
        
        unique = cleaner.deduplicate(items, key="id")
        
        assert len(unique) == 2
