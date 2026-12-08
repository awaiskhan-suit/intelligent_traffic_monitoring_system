from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Optional

from utils.helpers import format_vehicle_code


@dataclass
class TrackState:
    track_id: int
    vehicle_code: str
    category: str
    confidence: float
    bbox: tuple[int, int, int, int]
    trajectory: list[tuple[float, float, float]] = field(default_factory=list)
    estimated_speed_kmh: Optional[float] = None
    plate_text: str = "Pending"
    ocr_confidence: Optional[float] = None
    plate_status: str = "Pending"
    ocr_attempts: int = 0
    event_saved: bool = False
    overspeed_recorded: bool = False
    last_seen_sec: float = 0.0


class VehicleTrackManager:
    """Maintains ByteTrack vehicle histories, reference trajectories, and deduplication flags."""

    def __init__(
        self,
        max_trajectory_len: int = 60,
        max_inactive_sec: float = 30.0,
    ) -> None:
        self.tracks: dict[int, TrackState] = {}
        self.max_trajectory_len = max(5, int(max_trajectory_len))
        self.max_inactive_sec = max(1.0, float(max_inactive_sec))

    def reset(self) -> None:
        self.tracks.clear()

    def _prune_stale_tracks(self, current_sec: float) -> None:
        stale_ids = [
            tid
            for tid, st in self.tracks.items()
            if (current_sec - st.last_seen_sec) > self.max_inactive_sec
        ]
        for tid in stale_ids:
            del self.tracks[tid]

    @staticmethod
    def _extract_bottom_center(
        det: dict[str, Any],
        bbox: tuple[int, int, int, int],
    ) -> tuple[float, float]:
        bc = det.get("bottom_center")
        if isinstance(bc, (list, tuple)) and len(bc) >= 2:
            return float(bc[0]), float(bc[1])
        x1, _, x2, y2 = bbox
        return ((float(x1) + float(x2)) / 2.0, float(y2))

    def update(
        self,
        detections: Iterable[dict[str, Any]],
        timestamp_sec: float,
    ) -> list[TrackState]:
        ts = float(timestamp_sec)
        best_by_tid: dict[int, dict[str, Any]] = {}

        for det in detections or []:
            if not isinstance(det, dict) or "track_id" not in det:
                continue
            try:
                tid = int(det["track_id"])
            except (TypeError, ValueError):
                continue

            raw_bbox = det.get("bbox")
            if not isinstance(raw_bbox, (list, tuple)) or len(raw_bbox) < 4:
                continue

            bbox = (
                int(round(float(raw_bbox[0]))),
                int(round(float(raw_bbox[1]))),
                int(round(float(raw_bbox[2]))),
                int(round(float(raw_bbox[3]))),
            )
            conf = float(det.get("confidence", 0.0) or 0.0)

            existing = best_by_tid.get(tid)
            if existing is None or conf >= float(existing.get("confidence", 0.0) or 0.0):
                best_by_tid[tid] = {
                    **det,
                    "track_id": tid,
                    "bbox": bbox,
                    "confidence": conf,
                }

        active_states: list[TrackState] = []
        for tid, det in best_by_tid.items():
            bbox = det["bbox"]
            bc_x, bc_y = self._extract_bottom_center(det, bbox)
            category = str(det.get("category") or "Vehicle")
            confidence = float(det["confidence"])

            if tid not in self.tracks:
                self.tracks[tid] = TrackState(
                    track_id=tid,
                    vehicle_code=format_vehicle_code(tid),
                    category=category,
                    confidence=confidence,
                    bbox=bbox,
                    last_seen_sec=ts,
                )

            state = self.tracks[tid]
            state.category = category
            state.confidence = max(state.confidence, confidence)
            state.bbox = bbox
            state.last_seen_sec = ts

            if not state.trajectory or state.trajectory[-1][2] != ts:
                state.trajectory.append((bc_x, bc_y, ts))
            else:
                state.trajectory[-1] = (bc_x, bc_y, ts)

            if len(state.trajectory) > self.max_trajectory_len:
                state.trajectory = state.trajectory[-self.max_trajectory_len :]

            active_states.append(state)

        self._prune_stale_tracks(ts)
        return active_states