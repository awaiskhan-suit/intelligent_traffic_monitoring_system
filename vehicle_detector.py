from pathlib import Path
from typing import Any, Optional

import numpy as np

VEHICLE_COCO_CLASSES: dict[int, str] = {
    1: "Bicycle",
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    7: "Truck",
}


class VehicleDetector:
    """Loads local YOLO11 weights and performs vehicle detection with ByteTrack."""

    def __init__(
        self,
        model_path: Path | str,
        confidence_threshold: float = 0.45,
    ) -> None:
        self.model_path = Path(model_path)
        self.confidence_threshold = 0.45
        self.set_confidence(confidence_threshold)
        self.model: Any = None
        self.is_loaded: bool = False
        self.load_error: str = ""
        self._load_model()

    def _load_model(self) -> None:
        if not self.model_path.exists() or not self.model_path.is_file():
            self.is_loaded = False
            self.load_error = f"Vehicle detector model not found at: {self.model_path}"
            return

        try:
            from ultralytics import YOLO

            self.model = YOLO(str(self.model_path))
            self.is_loaded = True
            self.load_error = ""
        except Exception as exc:
            self.model = None
            self.is_loaded = False
            self.load_error = f"Failed to load vehicle model: {exc}"

    def set_confidence(self, confidence_threshold: float) -> None:
        try:
            val = float(confidence_threshold)
        except (TypeError, ValueError):
            return
        if np.isfinite(val):
            self.confidence_threshold = max(0.01, min(0.99, val))

    def reset_tracker(self) -> None:
        predictor = getattr(self.model, "predictor", None)
        trackers = getattr(predictor, "trackers", None)
        if isinstance(trackers, list):
            trackers.clear()

    def track_vehicles(self, frame: Optional[np.ndarray]) -> list[dict[str, Any]]:
        """Run YOLO11 + ByteTrack on a BGR frame and return tracked vehicle detections."""
        if (
            not self.is_loaded
            or self.model is None
            or frame is None
            or not isinstance(frame, np.ndarray)
            or frame.size == 0
            or frame.ndim < 2
        ):
            return []

        h, w = frame.shape[:2]
        if w <= 0 or h <= 0:
            return []

        try:
            results = self.model.track(
                source=frame,
                persist=True,
                tracker="bytetrack.yaml",
                conf=self.confidence_threshold,
                classes=list(VEHICLE_COCO_CLASSES.keys()),
                verbose=False,
            )
        except Exception:
            return []

        detections: list[dict[str, Any]] = []
        if not results:
            return detections

        boxes = getattr(results[0], "boxes", None)
        if boxes is None or len(boxes) == 0:
            return detections

        xyxy_arr = boxes.xyxy.cpu().numpy() if boxes.xyxy is not None else np.empty((0, 4))
        conf_arr = boxes.conf.cpu().numpy() if boxes.conf is not None else np.empty((0,))
        cls_arr = boxes.cls.cpu().numpy() if boxes.cls is not None else np.empty((0,))
        ids_arr = (
            boxes.id.int().cpu().numpy()
            if getattr(boxes, "id", None) is not None
            else np.array([-1] * len(xyxy_arr))
        )

        for idx in range(len(xyxy_arr)):
            cls_id = int(cls_arr[idx]) if idx < len(cls_arr) else -1
            category = VEHICLE_COCO_CLASSES.get(cls_id)
            if not category:
                continue

            track_id = int(ids_arr[idx]) if idx < len(ids_arr) else -1
            if track_id < 0:
                continue

            raw_x1, raw_y1, raw_x2, raw_y2 = [float(v) for v in xyxy_arr[idx]]
            if not all(np.isfinite(v) for v in (raw_x1, raw_y1, raw_x2, raw_y2)):
                continue

            x1 = max(0, min(w, int(round(raw_x1))))
            y1 = max(0, min(h, int(round(raw_y1))))
            x2 = max(0, min(w, int(round(raw_x2))))
            y2 = max(0, min(h, int(round(raw_y2))))
            if x2 <= x1 or y2 <= y1:
                continue

            conf_pct = (
                round(max(0.0, min(100.0, float(conf_arr[idx]) * 100.0)), 1)
                if idx < len(conf_arr)
                else 0.0
            )
            bottom_center = ((raw_x1 + raw_x2) / 2.0, raw_y2)

            detections.append(
                {
                    "track_id": track_id,
                    "category": category,
                    "confidence": conf_pct,
                    "bbox": (x1, y1, x2, y2),
                    "bottom_center": bottom_center,
                }
            )

        return detections