# src/utils.py
from datetime import datetime

def format_datetime(dt: datetime) -> str:
    """Formats a datetime object to ISO 8601 string."""
    return dt.isoformat()

def parse_datetime(dt_str: str) -> datetime:
    """Parses an ISO 8601 string to a datetime object."""
    return datetime.fromisoformat(dt_str)
