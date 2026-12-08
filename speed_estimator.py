import math
from typing import Any, Optional

import cv2
import numpy as np


def _is_valid_homography(matrix: Optional[np.ndarray]) -> bool:
    if matrix is None or not isinstance(matrix, np.ndarray) or matrix.shape != (3, 3):
        return False
    if not np.all(np.isfinite(matrix)):
        return False
    if abs(float(matrix[2, 2])) < 1e-8:
        return False
    det = abs(float(np.linalg.det(matrix)))
    return math.isfinite(det) and det > 1e-9


class SpeedEstimator:
    """Estimates vehicle speed in km/h using homography calibration and trajectory timestamps."""

    def __init__(self, calibration_cfg: Optional[dict[str, Any]] = None) -> None:
        self.calibration_cfg: dict[str, Any] = {}
        self.is_calibrated: bool = False
        self.using_auto_fallback: bool = False
        self.road_distance_meters: float = 10.0
        self._homography: Optional[np.ndarray] = None
        self._frame_size: tuple[int, int] = (0, 0)
        self.update_calibration(calibration_cfg or {})

    def _build_auto_homography(self, width: int, height: int) -> Optional[np.ndarray]:
        if width <= 0 or height <= 0:
            return None

        dist_m = max(2.0, float(self.road_distance_meters or 10.0))
        lane_width_m = max(3.5, min(14.0, dist_m * 0.45))

        src = np.array(
            [
                [width * 0.35, height * 0.45],
                [width * 0.65, height * 0.45],
                [width * 0.92, height * 0.96],
                [width * 0.08, height * 0.96],
            ],
            dtype=np.float32,
        )
        dst = np.array(
            [
                [0.0, dist_m],
                [lane_width_m, dist_m],
                [lane_width_m, 0.0],
                [0.0, 0.0],
            ],
            dtype=np.float32,
        )
        homography, _ = cv2.findHomography(src, dst)
        return homography if _is_valid_homography(homography) else None

    def update_calibration(
        self,
        calibration_cfg: dict[str, Any],
        frame_shape: Optional[tuple[int, ...]] = None,
    ) -> None:
        self.calibration_cfg = dict(calibration_cfg or {})
        raw_dist = self.calibration_cfg.get("road_distance_meters", 10.0)
        try:
            dist_val = float(raw_dist)
            self.road_distance_meters = dist_val if math.isfinite(dist_val) and dist_val > 0 else 10.0
        except (TypeError, ValueError):
            self.road_distance_meters = 10.0

        enabled = bool(self.calibration_cfg.get("calibrated", False))
        img_pts = self.calibration_cfg.get("image_points") or []
        world_pts = self.calibration_cfg.get("world_points") or []

        self._homography = None
        self.is_calibrated = False
        self.using_auto_fallback = False

        if enabled and len(img_pts) == 4 and len(world_pts) == 4:
            try:
                src = np.array(img_pts, dtype=np.float32).reshape(4, 2)
                dst = np.array(world_pts, dtype=np.float32).reshape(4, 2)
                if np.all(np.isfinite(src)) and np.all(np.isfinite(dst)):
                    homography, _ = cv2.findHomography(src, dst)
                    if _is_valid_homography(homography):
                        self._homography = homography
                        self.is_calibrated = True
                        return
            except Exception:
                pass

        if frame_shape is not None and len(frame_shape) >= 2:
            h, w = int(frame_shape[0]), int(frame_shape[1])
            self._frame_size = (w, h)
            auto_h = self._build_auto_homography(w, h)
            if auto_h is not None:
                self._homography = auto_h
                self.is_calibrated = True
                self.using_auto_fallback = True

    def ensure_frame_calibration(self, frame: Optional[np.ndarray]) -> None:
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return
        h, w = frame.shape[:2]
        if not self.is_calibrated or (self.using_auto_fallback and (w, h) != self._frame_size):
            self.update_calibration(self.calibration_cfg, frame_shape=(h, w))

    def _to_world_xy(self, x: float, y: float) -> Optional[tuple[float, float]]:
        if not self.is_calibrated or self._homography is None:
            return None
        if not (math.isfinite(x) and math.isfinite(y)):
            return None

        pt = np.array([[[float(x), float(y)]]], dtype=np.float32)
        projected = cv2.perspectiveTransform(pt, self._homography)
        if projected is None or projected.shape[0] < 1 or projected.shape[2] < 2:
            return None

        wx = float(projected[0][0][0])
        wy = float(projected[0][0][1])
        if not (math.isfinite(wx) and math.isfinite(wy)):
            return None
        return (wx, wy)

    @staticmethod
    def _unpack_point(pt: Any) -> Optional[tuple[float, float, float]]:
        if not isinstance(pt, (list, tuple)) or len(pt) < 3:
            return None
        try:
            x, y, t = float(pt[0]), float(pt[1]), float(pt[2])
        except (TypeError, ValueError):
            return None
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(t)):
            return None
        return (x, y, t)

    def estimate_speed_kmh(
        self,
        trajectory: list[tuple[float, float, float]],
        max_plausible_kmh: float = 220.0,
    ) -> Optional[float]:
        """Estimate speed in km/h from trajectory points `(x, y, timestamp_sec)`."""
        if not self.is_calibrated or self._homography is None or not trajectory or len(trajectory) < 2:
            return None

        end_pt = self._unpack_point(trajectory[-1])
        if end_pt is None:
            return None
        end_x, end_y, end_t = end_pt
        end_world = self._to_world_xy(end_x, end_y)
        if end_world is None:
            return None

        chosen_start: Optional[tuple[float, float, float]] = None
        for idx in range(len(trajectory) - 2, -1, -1):
            candidate = self._unpack_point(trajectory[idx])
            if candidate is None:
                continue
            sx, sy, st = candidate
            dt = end_t - st
            if dt >= 0.08:
                chosen_start = (sx, sy, dt)
                break

        if chosen_start is None:
            first_pt = self._unpack_point(trajectory[0])
            if first_pt is None:
                return None
            sx, sy, st = first_pt
            dt = end_t - st
            if dt <= 0.0:
                return None
            chosen_start = (sx, sy, dt)

        sx, sy, dt = chosen_start
        start_world = self._to_world_xy(sx, sy)
        if start_world is None or dt <= 0.0:
            return None

        dist_m = math.hypot(end_world[0] - start_world[0], end_world[1] - start_world[1])
        if dist_m < 0.02:
            return 0.0

        speed_kmh = (dist_m / dt) * 3.6
        if not math.isfinite(speed_kmh) or speed_kmh < 0.0 or speed_kmh > max_plausible_kmh:
            return None

        return round(speed_kmh, 1)