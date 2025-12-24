"""
AutoFlow Bot - Data Cleaner
Data cleaning and normalization utilities
"""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

import pandas as pd
from loguru import logger


class DataCleaner:
    """Utility class for cleaning and normalizing data."""
    
    def __init__(self):
        self.currency_patterns = {
            "USD": [r"\$", r"USD", r"US\$"],
            "EUR": [r"€", r"EUR"],
            "GBP": [r"£", r"GBP"],
            "TRY": [r"₺", r"TRY", r"TL"],
            "JPY": [r"¥", r"JPY"],
        }
    
    def clean_price(
        self,
        price_str: str,
        default: float = 0.0,
    ) -> float:
        """Clean and parse price string to float."""
        if not price_str:
            return default
        
        # Remove currency symbols and whitespace
        cleaned = re.sub(r"[^\d.,\-]", "", str(price_str))
        
        # Handle European format (1.234,56 -> 1234.56)
        if "," in cleaned and "." in cleaned:
            if cleaned.rfind(",") > cleaned.rfind("."):
                # European format
                cleaned = cleaned.replace(".", "").replace(",", ".")
            else:
                # US format
                cleaned = cleaned.replace(",", "")
        elif "," in cleaned:
            # Could be thousands separator or decimal
            if len(cleaned.split(",")[-1]) == 2:
                # Likely decimal
                cleaned = cleaned.replace(",", ".")
            else:
                # Likely thousands separator
                cleaned = cleaned.replace(",", "")
        
        try:
            return float(cleaned)
        except (ValueError, TypeError):
            logger.warning(f"Could not parse price: {price_str}")
            return default
    
    def detect_currency(self, text: str) -> str:
        """Detect currency from text."""
        if not text:
            return "USD"
        
        for currency, patterns in self.currency_patterns.items():
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    return currency
        
        return "USD"
    
    def clean_text(
        self,
        text: str,
        max_length: Optional[int] = None,
        remove_html: bool = True,
        remove_emojis: bool = False,
    ) -> str:
        """Clean and normalize text."""
        if not text:
            return ""
        
        # Remove HTML tags
        if remove_html:
            text = re.sub(r"<[^>]+>", "", text)
        
        # Remove excessive whitespace
        text = " ".join(text.split())
        
        # Remove emojis if requested
        if remove_emojis:
            emoji_pattern = re.compile(
                "["
                "\U0001F600-\U0001F64F"  # emoticons
                "\U0001F300-\U0001F5FF"  # symbols & pictographs
                "\U0001F680-\U0001F6FF"  # transport & map symbols
                "\U0001F1E0-\U0001F1FF"  # flags
                "\U00002702-\U000027B0"
                "\U000024C2-\U0001F251"
                "]+",
                flags=re.UNICODE,
            )
            text = emoji_pattern.sub("", text)
        
        # Truncate if needed
        if max_length and len(text) > max_length:
            text = text[: max_length - 3] + "..."
        
        return text.strip()
    
    def normalize_url(self, url: str) -> str:
        """Normalize URL format."""
        if not url:
            return ""
        
        url = url.strip()
        
        # Ensure protocol
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        
        # Remove trailing slash
        url = url.rstrip("/")
        
        # Remove common tracking parameters
        tracking_params = ["utm_source", "utm_medium", "utm_campaign", "ref", "fbclid"]
        from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
        
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        
        # Remove tracking params
        cleaned_params = {k: v for k, v in params.items() if k not in tracking_params}
        
        # Reconstruct URL
        new_query = urlencode(cleaned_params, doseq=True)
        cleaned = urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            "",  # Remove fragment
        ))
        
        return cleaned
    
    def clean_dataframe(
        self,
        df: pd.DataFrame,
        numeric_columns: Optional[List[str]] = None,
        date_columns: Optional[List[str]] = None,
        text_columns: Optional[List[str]] = None,
        drop_duplicates: bool = True,
        fill_na: Optional[Dict[str, Any]] = None,
    ) -> pd.DataFrame:
        """Clean and normalize a pandas DataFrame."""
        df = df.copy()
        
        # Drop duplicates
        if drop_duplicates:
            df = df.drop_duplicates()
        
        # Clean numeric columns
        if numeric_columns:
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = df[col].apply(
                        lambda x: self.clean_price(str(x)) if pd.notna(x) else None
                    )
        
        # Parse date columns
        if date_columns:
            for col in date_columns:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors="coerce")
        
        # Clean text columns
        if text_columns:
            for col in text_columns:
                if col in df.columns:
                    df[col] = df[col].apply(
                        lambda x: self.clean_text(str(x)) if pd.notna(x) else ""
                    )
        
        # Fill NA values
        if fill_na:
            df = df.fillna(fill_na)
        
        return df
    
    def validate_data(
        self,
        data: Dict[str, Any],
        required_fields: List[str],
        field_types: Optional[Dict[str, type]] = None,
    ) -> tuple[bool, List[str]]:
        """Validate data against requirements."""
        errors = []
        
        # Check required fields
        for field in required_fields:
            if field not in data or data[field] is None:
                errors.append(f"Missing required field: {field}")
        
        # Check field types
        if field_types:
            for field, expected_type in field_types.items():
                if field in data and data[field] is not None:
                    if not isinstance(data[field], expected_type):
                        errors.append(
                            f"Invalid type for {field}: expected {expected_type.__name__}"
                        )
        
        return len(errors) == 0, errors
    
    def normalize_job_data(self, job: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize job posting data."""
        return {
            "title": self.clean_text(job.get("title", ""), max_length=200),
            "company": self.clean_text(job.get("company", ""), max_length=100),
            "location": self.clean_text(job.get("location", ""), max_length=100),
            "salary": self._normalize_salary(job.get("salary")),
            "url": self.normalize_url(job.get("url", "")),
            "description": self.clean_text(
                job.get("description", ""),
                max_length=2000,
            ),
            "remote": self._parse_remote(job),
            "job_type": self._normalize_job_type(job.get("job_type")),
        }
    
    def _normalize_salary(self, salary: Optional[str]) -> Optional[Dict[str, Any]]:
        """Normalize salary string to structured data."""
        if not salary:
            return None
        
        salary = str(salary)
        currency = self.detect_currency(salary)
        
        # Find all numbers
        numbers = re.findall(r"[\d,]+(?:\.\d+)?[kK]?", salary)
        
        if not numbers:
            return {"raw": salary, "currency": currency}
        
        parsed_numbers = []
        for num in numbers:
            clean = num.replace(",", "")
            if clean.lower().endswith("k"):
                parsed_numbers.append(float(clean[:-1]) * 1000)
            else:
                parsed_numbers.append(float(clean))
        
        if len(parsed_numbers) == 1:
            return {
                "amount": parsed_numbers[0],
                "currency": currency,
                "type": "fixed",
            }
        elif len(parsed_numbers) >= 2:
            return {
                "min": min(parsed_numbers),
                "max": max(parsed_numbers),
                "currency": currency,
                "type": "range",
            }
        
        return {"raw": salary, "currency": currency}
    
    def _parse_remote(self, job: Dict[str, Any]) -> bool:
        """Parse remote work indicator."""
        if job.get("remote") is True:
            return True
        
        searchable = f"{job.get('title', '')} {job.get('location', '')} {job.get('description', '')}".lower()
        remote_keywords = ["remote", "work from home", "wfh", "anywhere", "distributed"]
        
        return any(kw in searchable for kw in remote_keywords)
    
    def _normalize_job_type(self, job_type: Optional[str]) -> str:
        """Normalize job type to standard values."""
        if not job_type:
            return "full_time"
        
        job_type = str(job_type).lower()
        
        type_mapping = {
            "full-time": "full_time",
            "fulltime": "full_time",
            "full time": "full_time",
            "part-time": "part_time",
            "parttime": "part_time",
            "part time": "part_time",
            "contract": "contract",
            "contractor": "contract",
            "freelance": "freelance",
            "intern": "internship",
            "internship": "internship",
        }
        
        for pattern, normalized in type_mapping.items():
            if pattern in job_type:
                return normalized
        
        return "full_time"
    
    def deduplicate_items(
        self,
        items: List[Dict[str, Any]],
        key_fields: List[str],
    ) -> List[Dict[str, Any]]:
        """Remove duplicate items based on key fields."""
        seen = set()
        unique = []
        
        for item in items:
            # Create key from specified fields
            key_parts = []
            for field in key_fields:
                value = item.get(field, "")
                if isinstance(value, str):
                    value = value.lower().strip()
                key_parts.append(str(value))
            
            key = "|".join(key_parts)
            
            if key not in seen:
                seen.add(key)
                unique.append(item)
        
        return unique
    
    def export_to_csv(
        self,
        data: List[Dict[str, Any]],
        filename: str,
        columns: Optional[List[str]] = None,
    ) -> str:
        """Export data to CSV file."""
        df = pd.DataFrame(data)
        
        if columns:
            df = df[columns]
        
        df.to_csv(filename, index=False, encoding="utf-8")
        return filename
    
    def export_to_json(
        self,
        data: Union[List[Dict[str, Any]], Dict[str, Any]],
        filename: str,
        pretty: bool = True,
    ) -> str:
        """Export data to JSON file."""
        import json
        
        with open(filename, "w", encoding="utf-8") as f:
            if pretty:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            else:
                json.dump(data, f, ensure_ascii=False, default=str)
        
        return filename
