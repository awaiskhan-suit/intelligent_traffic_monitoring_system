from datetime import datetime
from typing import Tuple


def get_local_now() -> datetime:
    """Return current local computer time with timezone information."""
    return datetime.now().astimezone()


def format_event_datetime(dt: datetime | None = None) -> Tuple[str, str, str, str]:
    """
    Return (detection_date, detection_time_12h, full_timestamp_12h, iso_timestamp).
    Example:
      detection_date: "26 November 2026"
      detection_time_12h: "09:45:32 PM"
      full_timestamp_12h: "26-11-2026 09:45:32 PM"
    """
    current = dt.astimezone() if dt is not None else get_local_now()
    detection_date = current.strftime("%d %B %Y")
    detection_time = current.strftime("%I:%M:%S %p")
    full_timestamp = current.strftime("%d-%m-%Y %I:%M:%S %p")
    iso_timestamp = current.isoformat()
    return detection_date, detection_time, full_timestamp, iso_timestamp


def format_topbar_datetime(dt: datetime | None = None) -> str:
    """Format current local date and 12-hour AM/PM time for top status bar."""
    current = dt.astimezone() if dt is not None else get_local_now()
    return current.strftime("%d %b %Y  |  %I:%M:%S %p")


def format_report_timestamp(dt: datetime | None = None) -> str:
    """Format report generation date and time in 12-hour AM/PM format."""
    current = dt.astimezone() if dt is not None else get_local_now()
    return current.strftime("%d %B %Y %I:%M:%S %p")


