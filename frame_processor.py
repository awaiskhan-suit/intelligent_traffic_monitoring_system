import time
from typing import Any, Optional

import numpy as np

from storage.record_manager import TrafficRecordManager
from utils.image_utils import crop_region
from vision.annotation import draw_annotations
from vision.plate_detector import PlateDetector
from vision.plate_recognizer import PlateRecognizer
from vision.speed_estimator import SpeedEstimator
from vision.vehicle_detector import VehicleDetector
from vision.vehicle_tracker import VehicleTrackManager

INVALID_PLATE_LABELS = {"", "PENDING", "UNREADABLE", "UNREADABLE PLATE", "READING..."}


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        val = float(value)
        return val if np.isfinite(val) else default
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        val = float(value)
        return int(round(val)) if np.isfinite(val) else default
    except (TypeError, ValueError):
        return default


class FrameProcessor:
    """Orchestrates vehicle detection, tracking, speed estimation, ANPR, and persistence."""

    def __init__(
        self,
        vehicle_detector: VehicleDetector,
        plate_detector: PlateDetector,
        plate_recognizer: PlateRecognizer,
        speed_estimator: SpeedEstimator,
        record_manager: TrafficRecordManager,
        speed_limit_kmh: float = 60.0,
    ) -> None:
        self.vehicle_detector = vehicle_detector
        self.plate_detector = plate_detector
        self.plate_recognizer = plate_recognizer
        self.speed_estimator = speed_estimator
        self.record_manager = record_manager
        self.speed_limit_kmh = _safe_float(speed_limit_kmh, 60.0)
        self.tracker = VehicleTrackManager()
        self._saved_record_ids: dict[Any, str] = {}
        self._last_saved_speed: dict[Any, float] = {}
        self._alerted_record_ids: set[str] = set()
        self._frame_counter: int = 0

    def reset_session_tracks(self) -> None:
        self.tracker.reset()
        if hasattr(self.vehicle_detector, "reset_tracker"):
            self.vehicle_detector.reset_tracker()
        self._saved_record_ids.clear()
        self._last_saved_speed.clear()
        self._alerted_record_ids.clear()
        self._frame_counter = 0

    def process_frame(
        self,
        frame: Optional[np.ndarray],
        session_id: str,
        timestamp_sec: Optional[float] = None,
    ) -> dict[str, Any]:
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return {
                "annotated_frame": frame,
                "active_tracks": [],
                "saved_events": [],
                "overspeed_alerts": [],
            }

        self._frame_counter += 1
        now_sec = (
            _safe_float(timestamp_sec, time.monotonic())
            if timestamp_sec is not None
            else time.monotonic()
        )
        self.speed_estimator.ensure_frame_calibration(frame)

        detections = self.vehicle_detector.track_vehicles(frame) or []
        clean_detections: list[dict[str, Any]] = []
        for det in detections:
            if not isinstance(det, dict):
                continue
            bbox = det.get("bbox")
            if not bbox or len(bbox) < 4:
                continue
            x1, y1, x2, y2 = (
                _safe_float(bbox[0], 0.0),
                _safe_float(bbox[1], 0.0),
                _safe_float(bbox[2], 0.0),
                _safe_float(bbox[3], 0.0),
            )
            cleaned = dict(det)
            cleaned["bbox"] = [x1, y1, x2, y2]
            cleaned["confidence"] = _safe_float(det.get("confidence"), 0.0)
            clean_detections.append(cleaned)

        active_tracks = self.tracker.update(clean_detections, now_sec) or []

        saved_events: list[dict[str, Any]] = []
        overspeed_alerts: list[dict[str, Any]] = []

        for state in active_tracks:
            track_key = getattr(state, "track_id", id(state))
            state.confidence = _safe_float(getattr(state, "confidence", 0.0), 0.0)

            speed_kmh = self.speed_estimator.estimate_speed_kmh(state.trajectory)
            if speed_kmh is not None:
                state.estimated_speed_kmh = _safe_float(speed_kmh, 0.0)

            current_speed = _safe_float(getattr(state, "estimated_speed_kmh", 0.0), 0.0)
            vehicle_crop: Optional[np.ndarray] = None
            plate_crop_for_save: Optional[np.ndarray] = None
            got_better_plate = False

            ocr_attempts = _safe_int(getattr(state, "ocr_attempts", 0), 0)
            already_recognized = getattr(state, "plate_status", "") == "Recognized"
            run_ocr_this_frame = (
                not already_recognized
                and ocr_attempts < 4
                and (self._frame_counter % 3 == 0 or ocr_attempts == 0)
                and getattr(self.plate_detector, "is_loaded", False)
            )

            if run_ocr_this_frame:
                vehicle_crop = crop_region(frame, state.bbox, pad_ratio=0.05)
                if vehicle_crop is not None:
                    state.ocr_attempts = ocr_attempts + 1
                    plate_detections = self.plate_detector.detect_plates(vehicle_crop) or []
                    valid_plates = [
                        p for p in plate_detections if isinstance(p, dict) and p.get("bbox")
                    ]
                    if valid_plates:
                        best_plate = max(
                            valid_plates, key=lambda p: _safe_float(p.get("confidence"), 0.0)
                        )
                        plate_crop = crop_region(
                            vehicle_crop, best_plate["bbox"], pad_ratio=0.08
                        )
                        if plate_crop is not None and getattr(self.plate_recognizer, "is_ready", False):
                            p_text, p_conf, p_status = self.plate_recognizer.recognize_plate(
                                plate_crop
                            )
                            p_text_clean = str(p_text or "").strip()
                            p_conf_val = _safe_float(p_conf, 0.0)
                            p_status_val = str(p_status or "Unreadable")
                            prev_conf = _safe_float(getattr(state, "ocr_confidence", None), -1.0)
                            is_valid_text = p_text_clean.upper() not in INVALID_PLATE_LABELS

                            is_better = is_valid_text and (
                                (p_status_val == "Recognized" and not already_recognized)
                                or (not already_recognized and p_conf_val >= prev_conf)
                            )
                            if is_better or (
                                is_valid_text
                                and str(getattr(state, "plate_text", "")).upper() in INVALID_PLATE_LABELS
                            ):
                                state.plate_text = p_text_clean
                                state.ocr_confidence = p_conf_val
                                state.plate_status = p_status_val
                                plate_crop_for_save = plate_crop
                                got_better_plate = True

            trajectory = getattr(state, "trajectory", []) or []
            if len(trajectory) >= 2 and not getattr(state, "event_saved", False):
                if vehicle_crop is None:
                    vehicle_crop = crop_region(frame, state.bbox, pad_ratio=0.05)
                saved = self.record_manager.save_vehicle_event(
                    session_id=session_id,
                    vehicle_id=str(getattr(state, "vehicle_code", f"VEH-{track_key}")),
                    vehicle_category=str(getattr(state, "category", "Vehicle")),
                    detection_confidence=state.confidence,
                    speed_kmh=state.estimated_speed_kmh,
                    speed_limit_kmh=self.speed_limit_kmh,
                    plate_number=str(getattr(state, "plate_text", "Pending")),
                    ocr_confidence=getattr(state, "ocr_confidence", None),
                    plate_status=str(getattr(state, "plate_status", "Pending")),
                    vehicle_image=vehicle_crop,
                    plate_image=plate_crop_for_save,
                )
                if isinstance(saved, dict):
                    state.event_saved = True
                    rec_id = str(saved.get("record_id") or "")
                    if rec_id:
                        self._saved_record_ids[track_key] = rec_id
                    self._last_saved_speed[track_key] = current_speed
                    saved_events.append(saved)
                    if (
                        str(saved.get("overspeeding_status") or "").strip().lower() == "overspeeding"
                        and rec_id
                        and rec_id not in self._alerted_record_ids
                    ):
                        self._alerted_record_ids.add(rec_id)
                        overspeed_alerts.append(saved)

            elif getattr(state, "event_saved", False):
                prev_speed = self._last_saved_speed.get(track_key, 0.0)
                speed_changed_enough = (
                    state.estimated_speed_kmh is not None
                    and abs(current_speed - prev_speed) >= 2.5
                    and current_speed > 0.0
                )
                if got_better_plate or speed_changed_enough:
                    rec_id = self._saved_record_ids.get(track_key, "")
                    if rec_id:
                        updated = self.record_manager.update_vehicle_event(
                            record_id=rec_id,
                            speed_kmh=state.estimated_speed_kmh if speed_changed_enough else None,
                            speed_limit_kmh=self.speed_limit_kmh,
                            plate_number=state.plate_text if got_better_plate else None,
                            ocr_confidence=state.ocr_confidence if got_better_plate else None,
                            plate_status=state.plate_status if got_better_plate else None,
                            plate_image=plate_crop_for_save if got_better_plate else None,
                        )
                        if isinstance(updated, dict):
                            if speed_changed_enough:
                                self._last_saved_speed[track_key] = current_speed
                            saved_events.append(updated)
                            if (
                                str(updated.get("overspeeding_status") or "").strip().lower()
                                == "overspeeding"
                                and rec_id not in self._alerted_record_ids
                            ):
                                self._alerted_record_ids.add(rec_id)
                                overspeed_alerts.append(updated)

        annotated_frame = draw_annotations(
            frame=frame,
            tracks=active_tracks,
            speed_limit_kmh=self.speed_limit_kmh,
            is_calibrated=self.speed_estimator.is_calibrated,
        )

        return {
            "annotated_frame": annotated_frame,
            "active_tracks": active_tracks,
            "saved_events": saved_events,
            "overspeed_alerts": overspeed_alerts,
        }