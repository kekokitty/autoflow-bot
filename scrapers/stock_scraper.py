"""
AutoFlow Bot - Stock/Crypto Scraper
Fetches stock and cryptocurrency prices from various APIs
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

import httpx
from loguru import logger

from config.settings import settings
from scrapers.base_scraper import ScrapedData


@dataclass
class StockData:
    """Container for stock/crypto price data."""
    symbol: str
    name: str
    price: float
    currency: str = "USD"
    change_24h: Optional[float] = None
    change_percent_24h: Optional[float] = None
    volume: Optional[float] = None
    market_cap: Optional[float] = None
    high_24h: Optional[float] = None
    low_24h: Optional[float] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "symbol": self.symbol,
            "name": self.name,
            "price": self.price,
            "currency": self.currency,
            "change_24h": self.change_24h,
            "change_percent_24h": self.change_percent_24h,
            "volume": self.volume,
            "market_cap": self.market_cap,
            "high_24h": self.high_24h,
            "low_24h": self.low_24h,
            "timestamp": self.timestamp.isoformat(),
        }
    
    def format_price(self) -> str:
        """Format price for display."""
        if self.price >= 1:
            return f"${self.price:,.2f}" if self.currency == "USD" else f"{self.price:,.2f} {self.currency}"
        else:
            return f"${self.price:.6f}" if self.currency == "USD" else f"{self.price:.6f} {self.currency}"


class StockScraper:
    """Scraper for stock and cryptocurrency prices."""
    
    # Common crypto symbols mapping
    CRYPTO_SYMBOLS = {
        "BTC": "bitcoin",
        "ETH": "ethereum",
        "BNB": "binancecoin",
        "SOL": "solana",
        "ADA": "cardano",
        "XRP": "ripple",
        "DOT": "polkadot",
        "DOGE": "dogecoin",
        "MATIC": "matic-network",
        "LTC": "litecoin",
        "AVAX": "avalanche-2",
        "UNI": "uniswap",
        "LINK": "chainlink",
        "ATOM": "cosmos",
        "ETC": "ethereum-classic",
        "XLM": "stellar",
        "ALGO": "algorand",
        "VET": "vechain",
        "ICP": "internet-computer",
        "FIL": "filecoin",
        "TRX": "tron",
        "EOS": "eos",
        "AAVE": "aave",
        "THETA": "theta-token",
        "XTZ": "tezos",
        "NEO": "neo",
        "MKR": "maker",
        "COMP": "compound-governance-token",
        "DASH": "dash",
        "ZEC": "zcash",
    }
    
    def __init__(self):
        self.coingecko_base_url = "https://api.coingecko.com/api/v3"
        self.yahoo_finance_base_url = "https://query1.finance.yahoo.com/v8/finance/chart"
        self.timeout = 30
    
    def _is_crypto(self, symbol: str) -> bool:
        """Check if symbol is a cryptocurrency."""
        symbol_upper = symbol.upper()
        return symbol_upper in self.CRYPTO_SYMBOLS
    
    async def fetch_crypto_price(self, symbol: str) -> Optional[StockData]:
        """Fetch cryptocurrency price from CoinGecko API."""
        symbol_upper = symbol.upper()
        
        # Get CoinGecko ID
        coin_id = self.CRYPTO_SYMBOLS.get(symbol_upper)
        if not coin_id:
            # Try direct lookup (for symbols not in our mapping)
            coin_id = symbol_upper.lower()
        
        try:
            url = f"{self.coingecko_base_url}/simple/price"
            params = {
                "ids": coin_id,
                "vs_currencies": "usd",
                "include_24hr_change": "true",
                "include_24hr_vol": "true",
                "include_market_cap": "true",
                "include_24hr_high": "true",
                "include_24hr_low": "true",
            }
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                
                if coin_id not in data:
                    # Try to find by symbol
                    logger.warning(f"Coin {coin_id} not found, trying symbol search")
                    search_url = f"{self.coingecko_base_url}/search"
                    search_params = {"query": symbol_upper}
                    search_response = await client.get(search_url, params=search_params)
                    search_response.raise_for_status()
                    search_data = search_response.json()
                    
                    if search_data.get("coins"):
                        coin_id = search_data["coins"][0]["id"]
                        # Retry with correct ID
                        params["ids"] = coin_id
                        response = await client.get(url, params=params)
                        response.raise_for_status()
                        data = response.json()
                    else:
                        return None
                
                coin_data = data[coin_id]
                price = coin_data.get("usd", 0)
                
                return StockData(
                    symbol=symbol_upper,
                    name=coin_id.replace("-", " ").title(),
                    price=price,
                    currency="USD",
                    change_24h=coin_data.get("usd_24h_change"),
                    change_percent_24h=coin_data.get("usd_24h_change"),
                    volume=coin_data.get("usd_24h_vol"),
                    market_cap=coin_data.get("usd_market_cap"),
                    high_24h=coin_data.get("usd_24h_high"),
                    low_24h=coin_data.get("usd_24h_low"),
                )
                
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching crypto {symbol}: {e.response.status_code}")
            return None
        except Exception as e:
            logger.error(f"Error fetching crypto {symbol}: {e}")
            return None
    
    async def fetch_stock_price(self, symbol: str) -> Optional[StockData]:
        """Fetch stock price from Yahoo Finance API."""
        symbol_upper = symbol.upper()
        
        try:
            url = f"{self.yahoo_finance_base_url}/{symbol_upper}"
            params = {
                "interval": "1d",
                "range": "1d",
            }
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                
                result = data.get("chart", {}).get("result", [])
                if not result:
                    return None
                
                quote = result[0].get("meta", {})
                indicators = result[0].get("indicators", {}).get("quote", [{}])[0]
                
                price = quote.get("regularMarketPrice") or quote.get("previousClose", 0)
                previous_close = quote.get("previousClose", price)
                change = price - previous_close
                change_percent = (change / previous_close * 100) if previous_close else 0
                
                # Get high/low from indicators
                highs = indicators.get("high", [])
                lows = indicators.get("low", [])
                high_24h = max(highs) if highs else None
                low_24h = min([v for v in lows if v > 0]) if lows else None
                
                return StockData(
                    symbol=symbol_upper,
                    name=quote.get("longName") or quote.get("shortName") or symbol_upper,
                    price=price,
                    currency=quote.get("currency", "USD"),
                    change_24h=change,
                    change_percent_24h=change_percent,
                    volume=quote.get("regularMarketVolume"),
                    market_cap=quote.get("marketCap"),
                    high_24h=high_24h,
                    low_24h=low_24h,
                )
                
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching stock {symbol}: {e.response.status_code}")
            return None
        except Exception as e:
            logger.error(f"Error fetching stock {symbol}: {e}")
            return None
    
    async def scrape(self, symbol: str, monitor_type: str = "stock") -> ScrapedData:
        """
        Scrape stock or crypto price.
        
        Args:
            symbol: Stock ticker or crypto symbol (e.g., "AAPL", "BTC")
            monitor_type: "stock" or "crypto"
        """
        symbol = symbol.strip().upper()
        
        # Determine if it's crypto or stock
        is_crypto = monitor_type.lower() == "crypto" or self._is_crypto(symbol)
        
        try:
            if is_crypto:
                stock_data = await self.fetch_crypto_price(symbol)
            else:
                stock_data = await self.fetch_stock_price(symbol)
            
            if not stock_data:
                return ScrapedData(
                    url=f"symbol:{symbol}",
                    success=False,
                    error=f"Could not fetch price for {symbol}",
                )
            
            # Format display value
            change_str = ""
            if stock_data.change_percent_24h is not None:
                change_emoji = "📈" if stock_data.change_percent_24h >= 0 else "📉"
                change_str = f" {change_emoji} {stock_data.change_percent_24h:+.2f}%"
            
            display_value = f"{stock_data.format_price()}{change_str}"
            
            return ScrapedData(
                url=f"symbol:{symbol}",
                success=True,
                data={
                    "symbol": stock_data.symbol,
                    "name": stock_data.name,
                    "price": stock_data.price,
                    "currency": stock_data.currency,
                    "change_24h": stock_data.change_24h,
                    "change_percent_24h": stock_data.change_percent_24h,
                    "volume": stock_data.volume,
                    "market_cap": stock_data.market_cap,
                    "high_24h": stock_data.high_24h,
                    "low_24h": stock_data.low_24h,
                    "display_value": display_value,
                    "timestamp": stock_data.timestamp.isoformat(),
                },
            )
            
        except Exception as e:
            logger.error(f"Error scraping {symbol}: {e}")
            return ScrapedData(
                url=f"symbol:{symbol}",
                success=False,
                error=str(e),
            )

