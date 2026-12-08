from queue import Empty, Full, Queue
import threading
import time
from typing import Any, Optional

import cv2
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal

from vision.frame_processor import FrameProcessor


def _resize_for_fast_inference(
    frame: np.ndarray,
    max_width: int = 640,
) -> np.ndarray:
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0 or frame.ndim < 2:
        return frame
    h, w = frame.shape[:2]
    target_w = max(64, int(max_width))
    if w <= target_w or w <= 0:
        return frame
    scale = target_w / float(w)
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(frame, (target_w, new_h), interpolation=cv2.INTER_LINEAR)


class DetectionWorker(QThread):
    """Processes the latest frame with minimal queue lag."""

    frame_processed = pyqtSignal(dict)
    event_saved = pyqtSignal(dict)
    overspeed_detected = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        frame_processor: FrameProcessor,
        session_id: str,
        max_inference_width: int = 640,
        parent: Optional[object] = None,
    ) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self.frame_processor = frame_processor
        self.session_id = str(session_id)
        self.max_inference_width = max(64, int(max_inference_width))
        self._queue: Queue[tuple[np.ndarray, float]] = Queue(maxsize=1)
        self._state_lock = threading.Lock()
        self._running = False

    def _is_running(self) -> bool:
        with self._state_lock:
            return self._running

    def set_session_id(self, session_id: str) -> None:
        with self._state_lock:
            self.session_id = str(session_id)

    def _get_session_id(self) -> str:
        with self._state_lock:
            return self.session_id

    def enqueue_frame(self, frame: np.ndarray, timestamp_sec: float) -> None:
        if (
            not self._is_running()
            or frame is None
            or not isinstance(frame, np.ndarray)
            or frame.size == 0
        ):
            return
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except Empty:
                pass
        try:
            self._queue.put_nowait((frame, float(timestamp_sec)))
        except Full:
            pass

    def stop(self) -> None:
        with self._state_lock:
            self._running = False

    def _drain_queue(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except Empty:
                break

    def run(self) -> None:
        with self._state_lock:
            self._running = True

        last_loop_t = time.monotonic()
        smoothed_fps = 0.0

        try:
            while self._is_running():
                try:
                    frame, ts_sec = self._queue.get(timeout=0.05)
                except Empty:
                    continue

                work_frame = _resize_for_fast_inference(frame, self.max_inference_width)
                active_session = self._get_session_id()

                try:
                    result: dict[str, Any] = self.frame_processor.process_frame(
                        frame=work_frame,
                        session_id=active_session,
                        timestamp_sec=ts_sec,
                    )
                except Exception as exc:
                    self.error_occurred.emit(f"AI inference error: {exc}")
                    break

                now_t = time.monotonic()
                dt = max(1e-4, now_t - last_loop_t)
                last_loop_t = now_t
                inst_fps = 1.0 / dt
                smoothed_fps = (
                    inst_fps if smoothed_fps <= 0.0 else (0.8 * smoothed_fps + 0.2 * inst_fps)
                )

                for ev in result.get("saved_events", []) or []:
                    self.event_saved.emit(ev)
                for alert in result.get("overspeed_alerts", []) or []:
                    self.overspeed_detected.emit(alert)

                self.frame_processed.emit(
                    {
                        "annotated_frame": result.get("annotated_frame"),
                        "fps": round(smoothed_fps, 1),
                        "active_count": len(result.get("active_tracks", []) or []),
                    }
                )
        finally:
            with self._state_lock:
                self._running = False
            self._drain_queue()