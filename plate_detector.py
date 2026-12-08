from pathlib import Path
from typing import Any, Optional

import numpy as np


class PlateDetector:
    """Dedicated YOLO model wrapper for detecting license/number plates."""

    def __init__(
        self,
        model_path: Path | str,
        confidence_threshold: float = 0.40,
    ) -> None:
        self.model_path = Path(model_path)
        self.confidence_threshold = max(0.01, min(0.99, float(confidence_threshold)))
        self.model: Any = None
        self.is_loaded: bool = False
        self.load_error: str = ""
        self._load_model()

    def _load_model(self) -> None:
        if not self.model_path.exists() or not self.model_path.is_file():
            self.is_loaded = False
            self.load_error = f"Plate detector model not found at: {self.model_path}"
            return

        try:
            from ultralytics import YOLO

            self.model = YOLO(str(self.model_path))
            self.is_loaded = True
            self.load_error = ""
        except Exception as exc:
            self.model = None
            self.is_loaded = False
            self.load_error = f"Failed to load plate model: {exc}"

    def detect_plates(self, vehicle_crop: Optional[np.ndarray]) -> list[dict[str, Any]]:
        """Detect license plate bounding boxes inside a cropped vehicle image."""
        if (
            not self.is_loaded
            or self.model is None
            or vehicle_crop is None
            or not isinstance(vehicle_crop, np.ndarray)
            or vehicle_crop.size == 0
            or vehicle_crop.ndim < 2
        ):
            return []

        h, w = vehicle_crop.shape[:2]
        if w < 16 or h < 16:
            return []

        try:
            results = self.model.predict(
                source=vehicle_crop,
                conf=self.confidence_threshold,
                verbose=False,
            )
        except Exception:
            return []

        plates: list[dict[str, Any]] = []
        if not results:
            return plates

        boxes = getattr(results[0], "boxes", None)
        if boxes is None or len(boxes) == 0:
            return plates

        xyxy_arr = boxes.xyxy.cpu().numpy() if boxes.xyxy is not None else np.empty((0, 4))
        conf_arr = boxes.conf.cpu().numpy() if boxes.conf is not None else np.empty((0,))

        for idx in range(len(xyxy_arr)):
            x1 = max(0, min(w, int(round(float(xyxy_arr[idx][0])))))
            y1 = max(0, min(h, int(round(float(xyxy_arr[idx][1])))))
            x2 = max(0, min(w, int(round(float(xyxy_arr[idx][2])))))
            y2 = max(0, min(h, int(round(float(xyxy_arr[idx][3])))))
            if x2 <= x1 or y2 <= y1:
                continue

            conf_pct = (
                round(max(0.0, min(100.0, float(conf_arr[idx]) * 100.0)), 1)
                if idx < len(conf_arr)
                else 0.0
            )
            plates.append(
                {
                    "bbox": (x1, y1, x2, y2),
                    "confidence": conf_pct,
                }
            )
        return plates