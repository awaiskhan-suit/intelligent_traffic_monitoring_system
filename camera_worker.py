import threading
import time
from typing import Optional

import cv2
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal


def enumerate_webcams(max_index: int = 3) -> list[int]:
    """Return available camera indices up to max_index."""
    found: list[int] = []
    for idx in range(max(1, int(max_index))):
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if cap is None or not cap.isOpened():
            if cap is not None:
                cap.release()
            cap = cv2.VideoCapture(idx)

        if cap is not None and cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None and isinstance(frame, np.ndarray) and frame.size > 0:
                found.append(idx)

        if cap is not None:
            cap.release()
    return found


class CameraWorker(QThread):
    """Captures frames from a video file or webcam."""

    frame_captured = pyqtSignal(np.ndarray, float)
    status_changed = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        input_source: str = "video",
        video_path: str = "",
        camera_index: int = 0,
        frame_width: int = 1280,
        frame_height: int = 720,
        target_fps: int = 25,
        loop_video: bool = True,
        parent: Optional[object] = None,
    ) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self.input_source = (input_source or "video").strip().lower()
        self.video_path = (video_path or "").strip()
        self.camera_index = int(camera_index)
        self.frame_width = max(160, int(frame_width))
        self.frame_height = max(120, int(frame_height))
        self.target_fps = max(1, min(120, int(target_fps)))
        self.loop_video = bool(loop_video)

        self._state_lock = threading.Lock()
        self._running = False
        self._paused = False

    def _is_running(self) -> bool:
        with self._state_lock:
            return self._running

    def _is_paused(self) -> bool:
        with self._state_lock:
            return self._paused

    def pause(self) -> None:
        with self._state_lock:
            if not self._running:
                return
            self._paused = True
        self.status_changed.emit("Paused")

    def resume(self) -> None:
        with self._state_lock:
            if not self._running:
                return
            self._paused = False
        self.status_changed.emit("Connected")

    def stop(self) -> None:
        with self._state_lock:
            self._running = False
            self._paused = False

    def _open_capture(self) -> Optional[cv2.VideoCapture]:
        if self.input_source == "video":
            if not self.video_path:
                self.error_occurred.emit("No video file path provided.")
                return None
            cap = cv2.VideoCapture(self.video_path)
            if cap is None or not cap.isOpened():
                if cap is not None:
                    cap.release()
                self.error_occurred.emit(f"Unable to open video source: {self.video_path}")
                return None
            return cap

        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if cap is None or not cap.isOpened():
            if cap is not None:
                cap.release()
            cap = cv2.VideoCapture(self.camera_index)

        if cap is None or not cap.isOpened():
            if cap is not None:
                cap.release()
            self.error_occurred.emit(f"Unable to open camera index {self.camera_index}")
            return None

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
        cap.set(cv2.CAP_PROP_FPS, self.target_fps)
        return cap

    def run(self) -> None:
        with self._state_lock:
            self._running = True
            self._paused = False

        cap = self._open_capture()
        if cap is None:
            with self._state_lock:
                self._running = False
            self.status_changed.emit("Disconnected")
            return

        self.status_changed.emit("Connected")
        video_fps = cap.get(cv2.CAP_PROP_FPS)
        if not video_fps or not np.isfinite(video_fps) or video_fps <= 1.0 or video_fps > 120.0:
            video_fps = float(self.target_fps)

        frame_interval = 1.0 / video_fps
        frame_idx = 0
        consecutive_read_failures = 0
        wall_start = time.monotonic()

        try:
            while self._is_running():
                if self._is_paused():
                    time.sleep(0.03)
                    wall_start = time.monotonic() - (frame_idx * frame_interval)
                    continue

                if self.input_source == "video":
                    expected_elapsed = frame_idx * frame_interval
                    actual_elapsed = time.monotonic() - wall_start
                    sleep_needed = expected_elapsed - actual_elapsed
                    if sleep_needed > 0.002:
                        time.sleep(min(sleep_needed, 0.05))

                ok, frame = cap.read()
                if not ok or frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
                    if self.input_source == "video":
                        if self.loop_video and frame_idx > 0:
                            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            frame_idx = 0
                            consecutive_read_failures = 0
                            wall_start = time.monotonic()
                            continue
                        break

                    consecutive_read_failures += 1
                    if consecutive_read_failures < 10:
                        time.sleep(0.02)
                        continue
                    self.error_occurred.emit(f"Lost frames from camera index {self.camera_index}")
                    break

                consecutive_read_failures = 0
                frame_idx += 1
                ts_sec = (
                    (frame_idx / video_fps)
                    if self.input_source == "video"
                    else (time.monotonic() - wall_start)
                )
                self.frame_captured.emit(frame, float(ts_sec))
        finally:
            with self._state_lock:
                self._running = False
                self._paused = False
            cap.release()
            self.status_changed.emit("Disconnected")