from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional


def _parse_record_date(rec: Dict[str, Any]) -> Optional[date]:
    """Extract and parse a record's date from detection_date/date or timestamp/created_at."""
    raw_date = str(rec.get("detection_date") or rec.get("date") or "").strip()
    if raw_date:
        try:
            return date.fromisoformat(raw_date[:10])
        except ValueError:
            pass

        for fmt in (
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%m-%d-%Y",
            "%d/%m/%Y",
            "%m/%d/%Y",
            "%Y/%m/%d",
            "%d %b %Y",
            "%d %B %Y",
            "%b %d, %Y",
        ):
            try:
                return datetime.strptime(raw_date[:20], fmt).date()
            except ValueError:
                continue

    raw_ts = str(rec.get("timestamp") or rec.get("created_at") or "").strip()
    if raw_ts:
        try:
            return date.fromisoformat(raw_ts[:10])
        except ValueError:
            pass
        try:
            return datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).date()
        except ValueError:
            pass

    return None


def _parse_record_hour(rec: Dict[str, Any]) -> Optional[int]:
    """Extract hour (0-23) from detection_time, time, timestamp, or created_at."""
    raw_time = str(rec.get("detection_time") or rec.get("time") or "").strip()
    if raw_time:
        for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"):
            try:
                return datetime.strptime(raw_time.upper(), fmt).hour
            except ValueError:
                continue

    raw_ts = str(rec.get("timestamp") or rec.get("created_at") or "").strip()
    if raw_ts:
        try:
            dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            return dt.hour
        except ValueError:
            pass

    return None


def is_today_record(rec: Dict[str, Any], target_date: Optional[date] = None) -> bool:
    """Return True if a record's detection_date (or timestamp) matches today's date."""
    today = target_date or datetime.now().date()
    parsed = _parse_record_date(rec)
    return parsed == today


class _SummaryDict(dict):
    """Dictionary that falls back cleanly to 0, 0.0, or {} depending on the key name."""

    def __missing__(self, key: str) -> Any:
        if key.endswith("_counts") or key.endswith("_map") or key.endswith("_dict"):
            return {}
        if key.startswith("avg_") or key.startswith("max_"):
            return 0.0
        return 0


class TrafficAnalyticsEngine:
    """Computes live telemetry, date-filtered counts, overspeeding counts, and density status."""

    def __init__(self, density_thresholds: Optional[Dict[str, Any]] = None) -> None:
        thresholds = density_thresholds or {}
        self.low_max: int = int(thresholds.get("low_max", 5))
        self.medium_max: int = int(thresholds.get("medium_max", 15))

    def classify_density(self, active_count: int) -> str:
        if active_count <= self.low_max:
            return "Low"
        if active_count <= self.medium_max:
            return "Medium"
        return "High"

    def filter_by_range(
        self,
        records: List[Dict[str, Any]],
        range_label: Optional[str] = None,
        range_mode: Optional[str] = None,
        reference_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """Filter records by a time range label or mode such as Today, Last 7 Days, Last 30 Days, or All Time."""
        items = list(records or [])
        today = reference_date or datetime.now().date()
        chosen = range_mode if range_mode is not None else (range_label or "All Time")
        label = str(chosen).strip().lower()

        if label in ("all", "all time", "all_time", "everything", ""):
            return items

        if label in ("today", "current day", "1 day", "1d", "24h", "last 24 hours"):
            return [r for r in items if _parse_record_date(r) == today]

        days_map = {
            "last 7 days": 7,
            "last_7_days": 7,
            "7 days": 7,
            "7d": 7,
            "week": 7,
            "this week": 7,
            "last 14 days": 14,
            "last_14_days": 14,
            "14 days": 14,
            "14d": 14,
            "last 30 days": 30,
            "last_30_days": 30,
            "30 days": 30,
            "30d": 30,
            "month": 30,
            "this month": 30,
        }
        if label in days_map:
            cutoff = today - timedelta(days=days_map[label] - 1)
            return [
                r
                for r in items
                if (parsed := _parse_record_date(r)) is not None and cutoff <= parsed <= today
            ]

        return items

    def compute_summary(
        self,
        records: List[Dict[str, Any]],
        target_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        all_records = list(records or [])
        today = target_date or datetime.now().date()
        today_records = [r for r in all_records if is_today_record(r, target_date=today)]

        # Total vehicle records (all logged rows) and unique tracked vehicles
        total_vehicle_records = len(all_records)
        today_vehicle_records = len(today_records)

        today_vehicle_ids = {
            str(r.get("vehicle_id")).strip()
            for r in today_records
            if str(r.get("vehicle_id") or "").strip()
        }
        today_vehicles_count = (
            len(today_vehicle_ids) if today_vehicle_ids else today_vehicle_records
        )

        all_vehicle_ids = {
            str(r.get("vehicle_id")).strip()
            for r in all_records
            if str(r.get("vehicle_id") or "").strip()
        }
        total_vehicles_count = (
            len(all_vehicle_ids) if all_vehicle_ids else total_vehicle_records
        )

        today_overspeeding = sum(
            1
            for r in today_records
            if str(r.get("overspeeding_status", "")).strip().lower() == "overspeeding"
        )
        total_overspeeding = sum(
            1
            for r in all_records
            if str(r.get("overspeeding_status", "")).strip().lower() == "overspeeding"
        )

        def _has_valid_plate(rec: Dict[str, Any]) -> bool:
            plate_val = str(
                rec.get("plate_number") or rec.get("registration_number") or ""
            ).strip().upper()
            return plate_val not in ("", "PENDING", "UNREADABLE", "UNREADABLE PLATE", "—")

        today_plates = sum(1 for r in today_records if _has_valid_plate(r))
        total_plates = sum(1 for r in all_records if _has_valid_plate(r))

        today_speeds: List[float] = []
        for r in today_records:
            try:
                today_speeds.append(float(r.get("speed_kmh", 0.0)))
            except (TypeError, ValueError):
                continue

        all_speeds: List[float] = []
        for r in all_records:
            try:
                all_speeds.append(float(r.get("speed_kmh", 0.0)))
            except (TypeError, ValueError):
                continue

        avg_speed_today = (sum(today_speeds) / len(today_speeds)) if today_speeds else 0.0
        avg_speed_all = (sum(all_speeds) / len(all_speeds)) if all_speeds else 0.0
        max_speed_today = max(today_speeds) if today_speeds else 0.0
        max_speed_all = max(all_speeds) if all_speeds else 0.0

        today_category_counts: Dict[str, int] = {}
        for r in today_records:
            cat = str(r.get("vehicle_category") or "Unknown").strip() or "Unknown"
            today_category_counts[cat] = today_category_counts.get(cat, 0) + 1

        all_category_counts: Dict[str, int] = {}
        for r in all_records:
            cat = str(r.get("vehicle_category") or "Unknown").strip() or "Unknown"
            all_category_counts[cat] = all_category_counts.get(cat, 0) + 1

        hourly_counts: Dict[int, int] = {h: 0 for h in range(24)}
        for r in all_records:
            hr = _parse_record_hour(r)
            if hr is not None and 0 <= hr <= 23:
                hourly_counts[hr] += 1

        today_hourly_counts: Dict[int, int] = {h: 0 for h in range(24)}
        for r in today_records:
            hr = _parse_record_hour(r)
            if hr is not None and 0 <= hr <= 23:
                today_hourly_counts[hr] += 1

        def _cat_total(name: str) -> int:
            return sum(
                1
                for r in all_records
                if str(r.get("vehicle_category") or "").strip().lower() == name.lower()
            )

        def _cat_today(name: str) -> int:
            return sum(
                1
                for r in today_records
                if str(r.get("vehicle_category") or "").strip().lower() == name.lower()
            )

        return _SummaryDict(
            today_date=today.isoformat(),
            today_records_count=today_vehicle_records,
            today_vehicle_records=today_vehicle_records,
            today_vehicles_count=today_vehicles_count,
            total_records_count=total_vehicle_records,
            total_vehicle_records=total_vehicle_records,
            total_records=total_vehicle_records,
            total_vehicles_count=total_vehicles_count,
            total_vehicles=total_vehicles_count,
            today_overspeeding_count=today_overspeeding,
            total_overspeeding_count=total_overspeeding,
            overspeeding_count=total_overspeeding,
            overspeeding_violations=total_overspeeding,
            today_plates_count=today_plates,
            total_plates_count=total_plates,
            plates_count=total_plates,
            total_plates=total_plates,
            avg_speed_today_kmh=round(avg_speed_today, 1),
            avg_speed_kmh=round(avg_speed_all, 1),
            avg_speed=round(avg_speed_all, 1),
            max_speed_today_kmh=round(max_speed_today, 1),
            max_speed_kmh=round(max_speed_all, 1),
            max_speed=round(max_speed_all, 1),
            total_cars=_cat_total("Car"),
            total_buses=_cat_total("Bus"),
            total_trucks=_cat_total("Truck"),
            total_motorcycles=_cat_total("Motorcycle"),
            total_vans=_cat_total("Van"),
            today_cars=_cat_today("Car"),
            today_buses=_cat_today("Bus"),
            today_trucks=_cat_today("Truck"),
            today_motorcycles=_cat_today("Motorcycle"),
            today_vans=_cat_today("Van"),
            category_counts_today=today_category_counts,
            category_counts=all_category_counts,
            hourly_counts=hourly_counts,
            today_hourly_counts=today_hourly_counts,
        )


