from typing import Optional

import cv2
import numpy as np

from utils.helpers import normalize_plate_text, validate_pakistani_plate


class PlateRecognizer:
    """Preprocesses plate crops with OpenCV and reads characters via EasyOCR."""

    DEFAULT_PLATE_FORMATS: list[str] = [
        r"^[A-Z]{2,3}-\d{2,4}$",
        r"^[A-Z]{2,3}-\d{2}-\d{3,4}$",
        r"^\d{2,4}-[A-Z]{2,3}$",
        r"^[A-Z]{1,3}-\d{3,4}$",
    ]

    def __init__(
        self,
        confidence_threshold: float = 0.50,
        plate_formats: Optional[list[str]] = None,
    ) -> None:
        thresh = float(confidence_threshold)
        self.confidence_threshold = (
            thresh / 100.0 if thresh > 1.0 else max(0.0, min(1.0, thresh))
        )
        self.plate_formats = (
            list(plate_formats) if plate_formats else list(self.DEFAULT_PLATE_FORMATS)
        )
        self.reader: object = None
        self.is_ready: bool = False
        self.init_error: str = ""
        self._init_reader()

    def _init_reader(self) -> None:
        try:
            import easyocr

            self.reader = easyocr.Reader(["en"], gpu=False, verbose=False)
            self.is_ready = True
            self.init_error = ""
        except Exception as exc:
            self.reader = None
            self.is_ready = False
            self.init_error = f"EasyOCR initialization failed: {exc}"

    def preprocess_plate(self, plate_bgr: Optional[np.ndarray]) -> np.ndarray:
        """Resize, convert to grayscale, denoise, enhance contrast, sharpen, and threshold."""
        if plate_bgr is None or not isinstance(plate_bgr, np.ndarray) or plate_bgr.size == 0:
            return np.zeros((72, 240), dtype=np.uint8)

        if plate_bgr.ndim == 2:
            gray_src = plate_bgr
        elif plate_bgr.ndim == 3 and plate_bgr.shape[2] == 3:
            gray_src = cv2.cvtColor(plate_bgr, cv2.COLOR_BGR2GRAY)
        elif plate_bgr.ndim == 3 and plate_bgr.shape[2] == 4:
            gray_src = cv2.cvtColor(plate_bgr, cv2.COLOR_BGRA2GRAY)
        else:
            return np.zeros((72, 240), dtype=np.uint8)

        resized = cv2.resize(gray_src, (240, 72), interpolation=cv2.INTER_CUBIC)
        denoised = cv2.bilateralFilter(resized, d=7, sigmaColor=50, sigmaSpace=50)

        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(denoised)

        sharpen_kernel = np.array(
            [[0, -1, 0], [-1, 5, -1], [0, -1, 0]],
            dtype=np.float32,
        )
        sharpened = cv2.filter2D(enhanced, -1, sharpen_kernel)

        return cv2.adaptiveThreshold(
            sharpened,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11,
            2,
        )

    def recognize_plate(
        self,
        plate_bgr: Optional[np.ndarray],
    ) -> tuple[str, Optional[float], str]:
        """
        Return (plate_text, confidence_pct, status).
        Statuses: 'Recognized', 'Low Confidence', 'Unreadable'.
        """
        if (
            not self.is_ready
            or self.reader is None
            or plate_bgr is None
            or not isinstance(plate_bgr, np.ndarray)
            or plate_bgr.size == 0
        ):
            return "Unreadable Plate", None, "Unreadable"

        processed = self.preprocess_plate(plate_bgr)
        try:
            results = self.reader.readtext(processed, detail=1)  # type: ignore[attr-defined]
        except Exception:
            return "Unreadable Plate", None, "Unreadable"

        if not results:
            return "Unreadable Plate", None, "Unreadable"

        best_text = ""
        best_conf = 0.0
        combined_parts: list[str] = []
        combined_confs: list[float] = []

        for item in results:
            if not isinstance(item, (list, tuple)) or len(item) < 3:
                continue
            norm = normalize_plate_text(str(item[1]))
            conf = float(item[2])
            if norm:
                combined_parts.append(norm)
                combined_confs.append(conf)
                if conf >= best_conf:
                    best_text = norm
                    best_conf = conf

        if len(combined_parts) >= 2:
            merged_candidate = normalize_plate_text(" ".join(combined_parts))
            avg_conf = sum(combined_confs) / len(combined_confs)
            if merged_candidate and validate_pakistani_plate(merged_candidate, self.plate_formats):
                if avg_conf >= best_conf * 0.85:
                    best_text = merged_candidate
                    best_conf = avg_conf

        conf_pct = round(max(0.0, min(100.0, best_conf * 100.0)), 1)
        min_req_pct = self.confidence_threshold * 100.0

        if not best_text:
            return "Unreadable Plate", conf_pct, "Unreadable"

        if conf_pct < min_req_pct:
            return best_text, conf_pct, "Low Confidence"

        if validate_pakistani_plate(best_text, self.plate_formats):
            return best_text, conf_pct, "Recognized"

        return best_text, conf_pct, "Low Confidence"