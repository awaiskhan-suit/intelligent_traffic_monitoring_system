from datetime import datetime
import re
from typing import Iterable, Optional


def now_timestamps() -> tuple[str, str]:
    """Return (date_str, full_timestamp_str)."""
    now = datetime.now()
    return now.strftime("%Y-%m-%d"), now.strftime("%d-%m-%Y %I:%M:%S %p")


def format_vehicle_code(track_id: int) -> str:
    """Assign a consistent unique vehicle identifier such as VEH-0001."""
    clean_id = max(1, int(track_id))
    return f"VEH-{clean_id:04d}"


def normalize_plate_text(raw_text: str) -> str:
    """Clean OCR text and normalize common Pakistani license plate formatting."""
    if not raw_text:
        return ""
    cleaned = re.sub(r"[^A-Za-z0-9-]", " ", raw_text.upper())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return ""

    # Join separated letters + digits like "ABC 1234" or "LE 19 4521"
    compact = cleaned.replace(" ", "").replace("-", "")
    if len(compact) < 3 or not any(ch.isalpha() for ch in compact) or not any(ch.isdigit() for ch in compact):
        return ""

    m = re.match(r"^([A-Z]{1,4})(\d{2,4})(\d{2,4})$", compact)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    m2 = re.match(r"^([A-Z]{1,4})(\d{2,5})$", compact)
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}"

    m3 = re.match(r"^(\d{2,5})([A-Z]{1,4})$", compact)
    if m3:
        return f"{m3.group(1)}-{m3.group(2)}"

    return cleaned.replace(" ", "-")


def validate_pakistani_plate(
    plate_text: str,
    patterns: Optional[Iterable[str]] = None,
) -> bool:
    """Validate normalized plate text against regex patterns."""
    if not plate_text:
        return False
    candidate = plate_text.strip().upper()
    active_patterns = list(patterns) if patterns else [
        r"^[A-Z]{2,3}-\d{2,4}$",
        r"^[A-Z]{2,3}-\d{2}-\d{3,4}$",
        r"^\d{2,4}-[A-Z]{2,3}$",
        r"^[A-Z]{1,3}-\d{3,4}$",
    ]
    for pat in active_patterns:
        try:
            if re.match(pat, candidate):
                return True
        except re.error:
            continue
    return False