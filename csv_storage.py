import csv
import os
import threading
from pathlib import Path
from typing import Any, Dict, List


CSV_COLUMNS: List[str] = [
    "record_id",
    "session_id",
    "vehicle_id",
    "detection_date",
    "detection_time",
    "full_timestamp",
    "iso_timestamp",
    "vehicle_category",
    "plate_number",
    "speed_kmh",
    "speed_limit_kmh",
    "detection_confidence",
    "ocr_confidence",
    "plate_status",
    "overspeeding_status",
    "vehicle_snapshot_path",
    "plate_snapshot_path",
]


class CsvRecordStorage:
    """Thread-safe CSV storage synchronized with traffic records."""

    def __init__(self, csv_path: Path) -> None:
        self.csv_path = csv_path
        self._lock = threading.RLock()
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_header()

    def _ensure_header(self) -> None:
        with self._lock:
            if not self.csv_path.exists() or self.csv_path.stat().st_size == 0:
                with open(self.csv_path, "w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                    writer.writeheader()

    def append_record(self, record: Dict[str, Any]) -> bool:
        """Append a single record row if record_id is not already present."""
        with self._lock:
            self._ensure_header()
            rec_id = str(record.get("record_id", ""))
            if rec_id and self._record_exists(rec_id):
                return False

            row = {col: record.get(col, "") for col in CSV_COLUMNS}
            tmp_path = self.csv_path.with_name(f"{self.csv_path.name}.tmp")
            try:
                with open(self.csv_path, "a", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                    writer.writerow(row)
                    handle.flush()
                    os.fsync(handle.fileno())
                return True
            except OSError:
                if tmp_path.exists():
                    try:
                        tmp_path.unlink()
                    except OSError:
                        pass
                return False

    def sync_all(self, records: List[Dict[str, Any]]) -> bool:
        """Rewrite CSV atomically so it matches the authoritative JSON record list."""
        with self._lock:
            tmp_path = self.csv_path.with_name(f"{self.csv_path.name}.tmp")
            try:
                self.csv_path.parent.mkdir(parents=True, exist_ok=True)
                with open(tmp_path, "w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                    writer.writeheader()
                    for rec in records:
                        writer.writerow({col: rec.get(col, "") for col in CSV_COLUMNS})
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp_path, self.csv_path)
                return True
            except OSError:
                if tmp_path.exists():
                    try:
                        tmp_path.unlink()
                    except OSError:
                        pass
                return False

    def _record_exists(self, record_id: str) -> bool:
        try:
            with open(self.csv_path, "r", newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                for row in reader:
                    if str(row.get("record_id", "")) == record_id:
                        return True
        except Exception:
            return False
        return False