import math
from typing import Any, Optional, Sequence

import cv2
import numpy as np
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPixmap


def _to_int(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return default
    try:
        num = float(val)
        return int(round(num)) if math.isfinite(num) else default
    except (TypeError, ValueError):
        return default


def clip_bbox(
    bbox: Optional[Sequence[Any]],
    width: int,
    height: int,
) -> Optional[tuple[int, int, int, int]]:
    """Clamp bounding box to [0, width] x [0, height] and validate non-zero area."""
    if not bbox or len(bbox) < 4 or width <= 0 or height <= 0:
        return None
    x1 = max(0, min(width, _to_int(bbox[0], 0)))
    y1 = max(0, min(height, _to_int(bbox[1], 0)))
    x2 = max(0, min(width, _to_int(bbox[2], 0)))
    y2 = max(0, min(height, _to_int(bbox[3], 0)))
    if x2 <= x1 or y2 <= y1:
        return None
    return (x1, y1, x2, y2)


def crop_region(
    image: Optional[np.ndarray],
    bbox: Optional[Sequence[Any]],
    pad_ratio: float = 0.05,
) -> Optional[np.ndarray]:
    """Crop a padded region safely from an image array."""
    if image is None or not isinstance(image, np.ndarray) or image.size == 0 or image.ndim < 2:
        return None
    h, w = image.shape[:2]
    clipped = clip_bbox(bbox, w, h)
    if clipped is None:
        return None
    x1, y1, x2, y2 = clipped
    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)
    pad_x = int(round(bw * float(pad_ratio)))
    pad_y = int(round(bh * float(pad_ratio)))

    px1 = max(0, x1 - pad_x)
    py1 = max(0, y1 - pad_y)
    px2 = min(w, x2 + pad_x)
    py2 = min(h, y2 + pad_y)
    if px2 <= px1 or py2 <= py1:
        return None
    return image[py1:py2, px1:px2].copy()


def bgr_to_pixmap(
    frame: Optional[np.ndarray],
    target_size: Optional[tuple[int, int]] = None,
    keep_aspect: bool = True,
) -> Optional[QPixmap]:
    """Convert an OpenCV BGR/grayscale image into a QPixmap."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0 or frame.ndim < 2:
        return None

    if frame.ndim == 2:
        h, w = frame.shape
        qimg = QImage(frame.data, w, h, w, QImage.Format_Grayscale8).copy()
    elif frame.shape[2] == 3:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
    elif frame.shape[2] == 4:
        rgba = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA)
        h, w, _ = rgba.shape
        qimg = QImage(rgba.data, w, h, 4 * w, QImage.Format_RGBA8888).copy()
    else:
        return None

    pixmap = QPixmap.fromImage(qimg)
    if pixmap.isNull():
        return None

    if target_size is not None and target_size[0] > 0 and target_size[1] > 0:
        aspect_mode = Qt.KeepAspectRatio if keep_aspect else Qt.IgnoreAspectRatio
        pixmap = pixmap.scaled(
            target_size[0],
            target_size[1],
            aspect_mode,
            Qt.SmoothTransformation,
        )
    return pixmap