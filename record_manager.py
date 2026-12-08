import copy
import csv
import json
import logging
import os
from pathlib import Path
import threading
from typing import Any, Optional
import uuid

import cv2
import numpy as np

from config import AppConfig
from utils.helpers import now_timestamps

logger = logging.getLogger(__name__)

_PLACEHOLDER_PLATES = {
    "",
    "PENDING",
    "UNREADABLE PLATE",
    "UNREADABLE",
    "N/A",
    "NONE",
    "UNKNOWN",
    "-",
}


def is_valid_plate(plate_number: Optional[str]) -> bool:
    """Single source of truth for 'is this a real plate number?'. Also used by the UI."""
    if plate_number is None:
        return False
    return str(plate_number).strip().upper() not in _PLACEHOLDER_PLATES


def _safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        out = float(value)
        return out if np.isfinite(out) else default
    except (TypeError, ValueError):
        return default


class TrafficRecordManager:
    """Thread-safe persistent manager keeping plate numbers, plate snapshots, vehicle snapshots, and exports in sync.

    Rule: plate number, plate snapshot, OCR confidence and plate status are always written
    together, so the table, the Vehicle Information panel and the snapshot can never differ.
    """

    def __init__(self, app_config: AppConfig) -> None:
        self.config = app_config
        self._lock = threading.RLock()
        self.records: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []
        self._load_existing()

    # ------------------------------------------------------------------ storage
    def _load_existing(self) -> None:
        with self._lock:
            self.records = self._read_json_list(self.config.traffic_records_json)
            self.sessions = self._read_json_list(self.config.sessions_json)

    @staticmethod
    def _read_json_list(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        try:
            raw = path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        except (OSError, json.JSONDecodeError):
            logger.exception("Could not read %s; backing it up", path)
            try:
                os.replace(path, path.with_suffix(path.suffix + ".corrupt"))
            except OSError:
                pass
        return []

    @staticmethod
    def _atomic_write_json(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        with open(tmp_path, "w", encoding="utf-8") as handle:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)

    def _save_image(self, image: Optional[np.ndarray], target_dir: Path, prefix: str) -> str:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            return ""
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{prefix}_{uuid.uuid4().hex[:10]}.jpg"
        out_path = target_dir / filename
        try:
            ok = cv2.imwrite(str(out_path), image, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            return str(out_path) if ok else ""
        except Exception:
            logger.exception("Failed to save image %s", out_path)
            return ""

    @staticmethod
    def _delete_image(path_str: Optional[str]) -> None:
        if not path_str:
            return
        try:
            Path(path_str).unlink(missing_ok=True)
        except OSError:
            logger.exception("Failed to delete image %s", path_str)

    def _sync_csv_locked(self) -> None:
        headers = [
            "record_id",
            "session_id",
            "date",
            "full_timestamp",
            "vehicle_id",
            "vehicle_category",
            "detection_confidence",
            "speed_kmh",
            "speed_display",
            "speed_limit_kmh",
            "overspeeding_status",
            "plate_number",
            "ocr_confidence",
            "plate_status",
            "vehicle_image_path",
            "plate_image_path",
        ]
        out_path = self.config.traffic_records_csv
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = out_path.with_suffix(".csv.tmp")
        with open(tmp_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers, extrasaction="ignore")
            writer.writeheader()
            for rec in self.records:
                writer.writerow(rec)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, out_path)

    # ------------------------------------------------------------------ plate helpers
    @staticmethod
    def _is_valid_plate(plate_number: Optional[str]) -> bool:
        return is_valid_plate(plate_number)

    @classmethod
    def _normalize_plate_text(cls, plate_number: Optional[str], default: str = "Pending") -> str:
        if plate_number is None:
            return default
        cleaned = str(plate_number).strip()
        return cleaned if cleaned else default

    @classmethod
    def _resolve_plate_status(cls, plate_number: str, plate_status: Optional[str]) -> str:
        if cls._is_valid_plate(plate_number):
            return "Recognized"
        cleaned_status = str(plate_status or "").strip()
        return cleaned_status if cleaned_status else "Pending"

    def _persist_all_locked(self) -> None:
        overspeed_list = [
            r for r in self.records if str(r.get("overspeeding_status", "")).lower() == "overspeeding"
        ]
        plate_list = [
            r
            for r in self.records
            if str(r.get("plate_status", "")).lower() == "recognized"
            or self._is_valid_plate(r.get("plate_number"))
        ]

        self._atomic_write_json(self.config.traffic_records_json, self.records)
        self._atomic_write_json(self.config.overspeeding_records_json, overspeed_list)
        self._atomic_write_json(self.config.plate_records_json, plate_list)
        self._atomic_write_json(self.config.sessions_json, self.sessions)
        self._sync_csv_locked()

    # ------------------------------------------------------------------ sessions
    def create_session(self, camera_index: int = 0, source_label: str = "") -> str:
        with self._lock:
            date_str, ts_str = now_timestamps()
            session_id = f"SES-{uuid.uuid4().hex[:8].upper()}"
            session_doc = {
                "session_id": session_id,
                "camera_index": int(camera_index),
                "source_label": source_label
                or (f"Camera {camera_index}" if camera_index >= 0 else "Video File"),
                "start_time": ts_str,
                "end_time": None,
                "date": date_str,
                "status": "Active",
            }
            self.sessions.append(session_doc)
            self._persist_all_locked()
            return session_id

    def end_session(self, session_id: str) -> None:
        with self._lock:
            _, ts_str = now_timestamps()
            for sess in self.sessions:
                if sess.get("session_id") == session_id:
                    sess["end_time"] = ts_str
                    sess["status"] = "Completed"
            self._persist_all_locked()

    # ------------------------------------------------------------------ speed
    @staticmethod
    def _compute_speed_fields(
        speed_kmh: Optional[float],
        speed_limit_kmh: Optional[float],
    ) -> tuple[Optional[float], str, str]:
        limit = _safe_float(speed_limit_kmh, 60.0)
        val = _safe_float(speed_kmh)
        if val is None or val < 0.0:
            return None, "N/A", "Normal"

        rounded = round(val, 1)
        status = "Overspeeding" if rounded > limit else "Normal"
        return rounded, f"{rounded:.1f} km/h", status

    # ------------------------------------------------------------------ events
    def save_vehicle_event(
        self,
        session_id: str,
        vehicle_id: str,
        vehicle_category: str,
        detection_confidence: float,
        speed_kmh: Optional[float],
        speed_limit_kmh: float,
        plate_number: str,
        ocr_confidence: Optional[float],
        plate_status: str,
        vehicle_image: Optional[np.ndarray] = None,
        plate_image: Optional[np.ndarray] = None,
    ) -> dict[str, Any]:
        with self._lock:
            date_str, ts_str = now_timestamps()
            record_id = f"REC-{uuid.uuid4().hex[:8].upper()}"

            vehicle_img_path = self._save_image(
                vehicle_image, self.config.vehicle_images_dir, f"{vehicle_id}_veh"
            )

            exact_plate = self._normalize_plate_text(plate_number, default="Pending")
            plate_valid = self._is_valid_plate(exact_plate)

            # A plate snapshot is only stored together with a valid plate number.
            plate_img_path = (
                self._save_image(plate_image, self.config.plate_images_dir, f"{vehicle_id}_plate")
                if plate_valid
                else ""
            )
            resolved_status = self._resolve_plate_status(exact_plate, plate_status)

            spd_val, spd_disp, over_status = self._compute_speed_fields(speed_kmh, speed_limit_kmh)
            limit_val = _safe_float(speed_limit_kmh, 60.0)
            ocr_val = _safe_float(ocr_confidence)

            record: dict[str, Any] = {
                "record_id": record_id,
                "session_id": session_id,
                "date": date_str,
                "full_timestamp": ts_str,
                "vehicle_id": str(vehicle_id),
                "vehicle_category": str(vehicle_category or "Vehicle"),
                "detection_confidence": round(float(_safe_float(detection_confidence, 0.0)), 1),
                "speed_kmh": spd_val,
                "speed_display": spd_disp,
                "speed_limit_kmh": round(limit_val, 1),
                "overspeeding_status": over_status,
                "plate_number": exact_plate,
                "ocr_confidence": round(ocr_val, 1) if (plate_valid and ocr_val is not None) else None,
                "plate_status": resolved_status,
                "vehicle_image_path": vehicle_img_path,
                "plate_image_path": plate_img_path,
            }

            self.records.append(record)
            self._persist_all_locked()
            return copy.deepcopy(record)

    def update_vehicle_event(
        self,
        record_id: str,
        speed_kmh: Optional[float] = None,
        speed_limit_kmh: Optional[float] = None,
        plate_number: Optional[str] = None,
        ocr_confidence: Optional[float] = None,
        plate_status: Optional[str] = None,
        plate_image: Optional[np.ndarray] = None,
        vehicle_image: Optional[np.ndarray] = None,
    ) -> Optional[dict[str, Any]]:
        with self._lock:
            target = next((r for r in self.records if r.get("record_id") == record_id), None)
            if target is None:
                return None

            # ---- speed ----
            limit_val = _safe_float(speed_limit_kmh)
            if limit_val is None:
                limit_val = _safe_float(target.get("speed_limit_kmh"), 60.0)
            effective_speed = speed_kmh if speed_kmh is not None else target.get("speed_kmh")
            spd_val, spd_disp, over_status = self._compute_speed_fields(effective_speed, limit_val)

            target["speed_kmh"] = spd_val
            target["speed_display"] = spd_disp
            target["speed_limit_kmh"] = round(limit_val, 1)
            target["overspeeding_status"] = over_status

            # ---- plate number + snapshot + confidence + status: one atomic unit ----
            if plate_number is not None:
                candidate = str(plate_number).strip()
                if self._is_valid_plate(candidate):
                    current = str(target.get("plate_number") or "").strip()
                    current_valid = self._is_valid_plate(current)
                    new_conf = _safe_float(ocr_confidence, 0.0)
                    old_conf = _safe_float(target.get("ocr_confidence"), 0.0)
                    same_text = current_valid and candidate.upper() == current.upper()

                    # Accept the first valid read, or a strictly better read.
                    if (not current_valid) or new_conf > old_conf:
                        new_path = ""
                        if plate_image is not None:
                            new_path = self._save_image(
                                plate_image,
                                self.config.plate_images_dir,
                                f"{target.get('vehicle_id', 'VEH')}_plate",
                            )

                        old_path = target.get("plate_image_path") or ""
                        if new_path:
                            # number and snapshot replaced together
                            target["plate_number"] = candidate
                            target["plate_image_path"] = new_path
                            target["ocr_confidence"] = round(new_conf, 1)
                            target["plate_status"] = "Recognized"
                            if old_path and old_path != new_path:
                                self._delete_image(old_path)
                        elif not same_text:
                            # new text without a crop: never keep a crop of a different plate
                            target["plate_number"] = candidate
                            target["plate_image_path"] = ""
                            target["ocr_confidence"] = round(new_conf, 1)
                            target["plate_status"] = "Recognized"
                            if old_path:
                                self._delete_image(old_path)

            if plate_status is not None and str(plate_status).strip():
                if not self._is_valid_plate(target.get("plate_number")):
                    target["plate_status"] = str(plate_status).strip()

            # ---- vehicle snapshot (only if none yet) ----
            if vehicle_image is not None and not target.get("vehicle_image_path"):
                new_veh_path = self._save_image(
                    vehicle_image, self.config.vehicle_images_dir, f"{target.get('vehicle_id', 'VEH')}_veh"
                )
                if new_veh_path:
                    target["vehicle_image_path"] = new_veh_path

            self._persist_all_locked()
            return copy.deepcopy(target)

    # ------------------------------------------------------------------ queries
    def get_all_records(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self.records)

    def get_today_records(self) -> list[dict[str, Any]]:
        with self._lock:
            today_str, _ = now_timestamps()
            return [copy.deepcopy(r) for r in self.records if str(r.get("date", "")) == today_str]

    def get_overspeeding_records(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                copy.deepcopy(r)
                for r in self.records
                if str(r.get("overspeeding_status", "")).lower() == "overspeeding"
            ]

    def get_plate_records(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                copy.deepcopy(r)
                for r in self.records
                if str(r.get("plate_status", "")).lower() == "recognized"
                or self._is_valid_plate(r.get("plate_number"))
            ]

    def get_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self.sessions)

    def get_dashboard_stats(self, active_track_count: int = 0) -> dict[str, Any]:
        with self._lock:
            today_str, _ = now_timestamps()
            today_list = [r for r in self.records if str(r.get("date", "")) == today_str]

            total_vehicles = len(self.records)
            today_vehicles = len(today_list)
            overspeed_count = sum(
                1 for r in self.records if str(r.get("overspeeding_status", "")).lower() == "overspeeding"
            )
            recognized_plates = sum(
                1
                for r in self.records
                if str(r.get("plate_status", "")).lower() == "recognized"
                or self._is_valid_plate(r.get("plate_number"))
            )
            speeds = [
                v
                for v in (_safe_float(r.get("speed_kmh")) for r in self.records)
                if v is not None
            ]
            avg_speed = round(sum(speeds) / len(speeds), 1) if speeds else 0.0
            max_speed = round(max(speeds), 1) if speeds else 0.0

            category_counts: dict[str, int] = {
                "Car": 0,
                "Motorcycle": 0,
                "Bus": 0,
                "Truck": 0,
                "Bicycle": 0,
                "Other": 0,
            }
            for r in self.records:
                cat = str(r.get("vehicle_category") or "Other").strip().title()
                if cat in category_counts:
                    category_counts[cat] += 1
                else:
                    category_counts["Other"] += 1

            getter = getattr(self.config, "get", None)
            thresholds = (
                getter("density_thresholds", {"low_max": 5, "medium_max": 15})
                if callable(getter)
                else {"low_max": 5, "medium_max": 15}
            )
            low_max = int(thresholds.get("low_max", 5))
            med_max = int(thresholds.get("medium_max", 15))
            if active_track_count <= low_max:
                density_level = "Low"
            elif active_track_count <= med_max:
                density_level = "Moderate"
            else:
                density_level = "High"

            return {
                "today_date": today_str,
                "total_vehicles": total_vehicles,
                "today_vehicles": today_vehicles,
                "overspeed_count": overspeed_count,
                "recognized_plates": recognized_plates,
                "avg_speed_kmh": avg_speed,
                "max_speed_kmh": max_speed,
                "active_tracks": int(active_track_count),
                "density_level": density_level,
                "category_counts": category_counts,
                "today_records": copy.deepcopy(list(reversed(today_list))),
                "recent_records": copy.deepcopy(list(reversed(self.records[-15:]))),
            }

    def clear_all_records(self) -> None:
        with self._lock:
            for rec in self.records:
                self._delete_image(rec.get("plate_image_path"))
                self._delete_image(rec.get("vehicle_image_path"))
            self.records.clear()
            self.sessions.clear()
            self._persist_all_locked()