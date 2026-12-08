import math
from typing import Any, Optional

import cv2
import numpy as np


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return default
    try:
        num = float(val)
        return int(round(num)) if math.isfinite(num) else default
    except (TypeError, ValueError):
        return default


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
        return num if math.isfinite(num) else None
    except (TypeError, ValueError):
        return None


def _get_attr_or_key(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(obj, dict) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def _valid_bbox(
    bbox: Any,
    width: int,
    height: int,
) -> Optional[tuple[int, int, int, int]]:
    if not bbox or not isinstance(bbox, (list, tuple)) or len(bbox) < 4:
        return None
    x1 = max(0, min(width - 1, _safe_int(bbox[0], 0)))
    y1 = max(0, min(height - 1, _safe_int(bbox[1], 0)))
    x2 = max(0, min(width - 1, _safe_int(bbox[2], 0)))
    y2 = max(0, min(height - 1, _safe_int(bbox[3], 0)))
    if x2 <= x1 or y2 <= y1:
        return None
    return (x1, y1, x2, y2)


def _draw_label_with_badge(
    canvas: np.ndarray,
    text: str,
    x: int,
    y: int,
    fg_color: tuple[int, int, int],
    bg_color: tuple[int, int, int] = (15, 23, 42),
) -> None:
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.52
    thickness = 2
    (tw, th), baseline = cv2.getTextSize(text, font, scale, thickness)

    h, w = canvas.shape[:2]
    box_x1 = max(0, min(x, max(0, w - tw - 8)))
    box_y2 = max(th + 8, min(y, h - 2))
    box_y1 = max(0, box_y2 - th - baseline - 6)
    box_x2 = min(w - 1, box_x1 + tw + 8)

    cv2.rectangle(canvas, (box_x1, box_y1), (box_x2, box_y2), bg_color, -1)
    cv2.putText(
        canvas,
        text,
        (box_x1 + 4, box_y2 - baseline - 2),
        font,
        scale,
        fg_color,
        thickness,
        cv2.LINE_AA,
    )


def draw_annotations(
    frame: np.ndarray,
    tracks: list[Any],
    speed_limit_kmh: float = 60.0,
    is_calibrated: bool = False,
) -> np.ndarray:
    """Draw vehicle bounding boxes, unique IDs, categories, speed (km/h), and plate text."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return frame

    canvas = frame.copy()
    h, w = canvas.shape[:2]
    parsed_limit = _safe_float(speed_limit_kmh)
    limit_val = parsed_limit if parsed_limit is not None else 60.0

    for state in tracks or []:
        raw_box = _get_attr_or_key(state, "bbox", "box", default=None)
        box = _valid_bbox(raw_box, w, h)
        if box is None:
            continue
        x1, y1, x2, y2 = box

        speed_val = _safe_float(
            _get_attr_or_key(state, "estimated_speed_kmh", "speed_kmh", default=None)
        )
        is_overspeed = bool(speed_val is not None and speed_val > limit_val)

        # BGR: Red for overspeeding, Cyan for normal
        box_color = (68, 68, 239) if is_overspeed else (238, 211, 34)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), box_color, 2)

        track_id = _get_attr_or_key(state, "track_id", default=0)
        veh_code = str(
            _get_attr_or_key(state, "vehicle_code", "vehicle_id", default=f"VEH-{track_id}")
        )
        category = str(
            _get_attr_or_key(state, "category", "vehicle_category", default="Vehicle")
        )
        plate_text = str(
            _get_attr_or_key(state, "plate_text", "plate_number", default="") or ""
        ).strip()

        parts = [f"{veh_code} | {category}"]
        if speed_val is not None:
            parts.append(f"{speed_val:.1f} km/h")
        elif not is_calibrated:
            parts.append("Uncalibrated")

        if plate_text and plate_text.upper() not in ("UNREADABLE PLATE", "PENDING", "READING..."):
            parts.append(plate_text.upper())

        label = " | ".join(parts)
        _draw_label_with_badge(canvas, label, x1, max(22, y1 - 6), box_color)

        trajectory = _get_attr_or_key(state, "trajectory", default=None) or []
        pts: list[tuple[int, int]] = []
        for item in trajectory[-15:]:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                px = _safe_int(item[0], -1)
                py = _safe_int(item[1], -1)
                if 0 <= px < w and 0 <= py < h:
                    pts.append((px, py))

        for i in range(1, len(pts)):
            cv2.line(canvas, pts[i - 1], pts[i], box_color, 2, cv2.LINE_AA)

    return canvas