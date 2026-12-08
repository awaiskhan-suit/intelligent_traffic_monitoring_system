from pathlib import Path
from typing import Any, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import numpy as np


class LiveMonitoringScreen(QWidget):
    """Modern live monitoring screen for video files and camera streams with real-time AI overlays."""

    start_requested = pyqtSignal(dict)
    pause_toggled = pyqtSignal()
    stop_requested = pyqtSignal()

    def __init__(
        self,
        default_source: str = "video",
        default_video_path: str = "",
        default_camera_index: int = 0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._is_running: bool = False
        self._is_paused: bool = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet(
            """
            QScrollArea {
                background-color: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #0B1220;
                width: 10px;
                margin: 4px 2px 4px 2px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background-color: #253A5E;
                min-height: 28px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #38BDF8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            """
        )

        content = QWidget()
        content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        content.setStyleSheet("background-color: transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(16, 14, 16, 18)
        root.setSpacing(12)

        # Top Header & Live Telemetry Strip
        header_card = QFrame()
        header_card.setObjectName("LiveHeaderCard")
        header_card.setStyleSheet(
            """
            QFrame#LiveHeaderCard {
                background-color: #10182B;
                border: 1px solid #223556;
                border-left: 5px solid #4ADE80;
                border-radius: 12px;
            }
            """
        )
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(10)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel("LIVE MONITORING")
        title_lbl.setStyleSheet(
            "color: #4ADE80; font-size: 18px; font-weight: 900; letter-spacing: 1px;"
        )
        sub_lbl = QLabel("REAL-TIME VEHICLE DETECTION, SPEED ESTIMATION & PLATE OCR")
        sub_lbl.setStyleSheet(
            "color: #22D3EE; font-size: 11px; font-weight: 700; letter-spacing: 0.7px;"
        )
        title_box.addWidget(title_lbl)
        title_box.addWidget(sub_lbl)

        self.fps_badge = QLabel("FPS: 0.0")
        self.fps_badge.setStyleSheet(
            "color: #38BDF8; background-color: #0B1220; border: 1px solid #243656; "
            "border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 800;"
        )

        self.tracks_badge = QLabel("ACTIVE TRACKS: 0")
        self.tracks_badge.setStyleSheet(
            "color: #FBBF24; background-color: #0B1220; border: 1px solid #243656; "
            "border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 800;"
        )

        self.status_badge = QLabel("● READY")
        self.status_badge.setStyleSheet(
            "color: #94A3B8; background-color: rgba(148, 163, 184, 0.12); "
            "border: 1px solid rgba(148, 163, 184, 0.3); border-radius: 8px; "
            "padding: 6px 12px; font-size: 12px; font-weight: 800;"
        )

        header_layout.addLayout(title_box, stretch=1)
        header_layout.addWidget(self.fps_badge)
        header_layout.addWidget(self.tracks_badge)
        header_layout.addWidget(self.status_badge)
        root.addWidget(header_card)

        # Source & Playback Control Card
        controls_card = QFrame()
        controls_card.setObjectName("LiveControlsCard")
        controls_card.setStyleSheet(
            """
            QFrame#LiveControlsCard {
                background-color: #10182B;
                border: 1px solid #1E2E4A;
                border-radius: 12px;
            }
            QLineEdit, QComboBox, QSpinBox {
                background-color: #0B1220;
                color: #F8FAFC;
                border: 1px solid #243656;
                border-radius: 8px;
                padding: 6px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
                border-color: #38BDF8;
            }
            """
        )
        ctrl_layout = QHBoxLayout(controls_card)
        ctrl_layout.setContentsMargins(14, 10, 14, 10)
        ctrl_layout.setSpacing(8)

        src_lbl = QLabel("Source:")
        src_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 800;")

        self.source_combo = QComboBox()
        self.source_combo.addItems(["video", "camera"])
        norm_src = str(default_source or "video").strip().lower()
        self.source_combo.setCurrentText("camera" if norm_src == "camera" else "video")
        self.source_combo.currentTextChanged.connect(self._on_source_changed)

        self.video_path_input = QLineEdit(str(default_video_path or ""))
        self.video_path_input.setPlaceholderText("Select traffic video file (.mp4, .avi, .mkv)...")
        self.video_path_input.setMinimumWidth(260)

        self.browse_btn = QPushButton("Browse")
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.clicked.connect(self._browse_video)
        self.browse_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #162542;
                color: #38BDF8;
                border: 1px solid #2B4C7E;
                border-radius: 8px;
                padding: 7px 14px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #1E335C;
                color: #F8FAFC;
            }
            """
        )

        cam_lbl = QLabel("Cam Index:")
        cam_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 800;")

        self.camera_spin = QSpinBox()
        self.camera_spin.setRange(0, 15)
        self.camera_spin.setValue(max(0, int(default_camera_index)))

        self.start_btn = QPushButton("▶ Start")
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self._emit_start)
        self.start_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(74, 222, 128, 0.16);
                color: #4ADE80;
                border: 1px solid #4ADE80;
                border-radius: 8px;
                padding: 7px 16px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #4ADE80;
                color: #080E1A;
            }
            QPushButton:disabled {
                opacity: 0.45;
            }
            """
        )

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setCursor(Qt.PointingHandCursor)
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._on_pause_clicked)
        self.pause_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(251, 191, 36, 0.14);
                color: #FBBF24;
                border: 1px solid #FBBF24;
                border-radius: 8px;
                padding: 7px 14px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover:enabled {
                background-color: #FBBF24;
                color: #080E1A;
            }
            QPushButton:disabled {
                color: #64748B;
                border-color: #1E2E4A;
                background-color: #0B1220;
            }
            """
        )

        self.stop_btn = QPushButton("■ Stop")
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        self.stop_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(248, 113, 113, 0.14);
                color: #F87171;
                border: 1px solid #F87171;
                border-radius: 8px;
                padding: 7px 14px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover:enabled {
                background-color: #F87171;
                color: #080E1A;
            }
            QPushButton:disabled {
                color: #64748B;
                border-color: #1E2E4A;
                background-color: #0B1220;
            }
            """
        )

        ctrl_layout.addWidget(src_lbl)
        ctrl_layout.addWidget(self.source_combo)
        ctrl_layout.addWidget(self.video_path_input, stretch=1)
        ctrl_layout.addWidget(self.browse_btn)
        ctrl_layout.addWidget(cam_lbl)
        ctrl_layout.addWidget(self.camera_spin)
        ctrl_layout.addWidget(self.start_btn)
        ctrl_layout.addWidget(self.pause_btn)
        ctrl_layout.addWidget(self.stop_btn)
        root.addWidget(controls_card)

        # Live Frame Viewport Card
        viewport_card = QFrame()
        viewport_card.setObjectName("LiveViewportCard")
        viewport_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        viewport_card.setStyleSheet(
            """
            QFrame#LiveViewportCard {
                background-color: #10182B;
                border: 1px solid #1E2E4A;
                border-radius: 14px;
            }
            """
        )
        vp_layout = QVBoxLayout(viewport_card)
        vp_layout.setContentsMargins(12, 12, 12, 12)
        vp_layout.setSpacing(0)

        self.video_canvas = QLabel("NO ACTIVE VIDEO FEED\nSelect a video file or camera source and click Start")
        self.video_canvas.setAlignment(Qt.AlignCenter)
        self.video_canvas.setMinimumHeight(460)
        self.video_canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video_canvas.setStyleSheet(
            """
            QLabel {
                background-color: #070C17;
                color: #94A3B8;
                border: 1px solid #1E2E4A;
                border-radius: 10px;
                font-size: 14px;
                font-weight: 700;
            }
            """
        )
        vp_layout.addWidget(self.video_canvas)
        root.addWidget(viewport_card, stretch=1)

        self.scroll_area.setWidget(content)
        outer.addWidget(self.scroll_area)

        self._on_source_changed(self.source_combo.currentText())

    def _on_source_changed(self, source_text: str) -> None:
        is_video = str(source_text).strip().lower() == "video"
        self.video_path_input.setEnabled(is_video)
        self.browse_btn.setEnabled(is_video)
        self.camera_spin.setEnabled(not is_video)

    def _browse_video(self) -> None:
        start_dir = ""
        current_path = self.video_path_input.text().strip()
        if current_path:
            p = Path(current_path)
            start_dir = str(p.parent if p.parent.exists() else "")
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Traffic Video",
            start_dir,
            "Video Files (*.mp4 *.avi *.mov *.mkv *.wmv);;All Files (*)",
        )
        if file_path:
            self.video_path_input.setText(file_path)

    def _emit_start(self) -> None:
        payload = {
            "input_source": self.source_combo.currentText().strip().lower(),
            "video_path": self.video_path_input.text().strip(),
            "camera_index": int(self.camera_spin.value()),
        }
        self.start_requested.emit(payload)

    def _on_pause_clicked(self) -> None:
        if not self._is_running:
            return
        self._is_paused = not self._is_paused
        self.pause_btn.setText("Resume" if self._is_paused else "Pause")
        self.pause_toggled.emit()

    def set_running_state(self, running: bool) -> None:
        self._is_running = bool(running)
        self._is_paused = False
        self.start_btn.setEnabled(not self._is_running)
        self.pause_btn.setEnabled(self._is_running)
        self.pause_btn.setText("Pause")
        self.stop_btn.setEnabled(self._is_running)

        if not self._is_running:
            self.fps_badge.setText("FPS: 0.0")
            self.tracks_badge.setText("ACTIVE TRACKS: 0")
            self.update_status("Stopped")

    def update_status(self, message: str) -> None:
        text = str(message or "").strip() or "Ready"
        lower = text.lower()
        if "running" in lower or "playing" in lower or "active" in lower or "stream" in lower:
            color, bg, border = "#4ADE80", "rgba(74, 222, 128, 0.14)", "rgba(74, 222, 128, 0.4)"
        elif "pause" in lower:
            color, bg, border = "#FBBF24", "rgba(251, 191, 36, 0.14)", "rgba(251, 191, 36, 0.4)"
        elif "error" in lower or "fail" in lower:
            color, bg, border = "#F87171", "rgba(248, 113, 113, 0.14)", "rgba(248, 113, 113, 0.4)"
        else:
            color, bg, border = "#38BDF8", "rgba(56, 189, 248, 0.12)", "rgba(56, 189, 248, 0.35)"

        self.status_badge.setText(f"● {text.upper()}")
        self.status_badge.setStyleSheet(
            f"color: {color}; background-color: {bg}; border: 1px solid {border}; "
            "border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 800;"
        )

    def display_frame(
        self,
        frame: Optional[np.ndarray],
        fps: float = 0.0,
        active_count: int = 0,
    ) -> None:
        self.fps_badge.setText(f"FPS: {float(fps):.1f}")
        self.tracks_badge.setText(f"ACTIVE TRACKS: {int(active_count)}")

        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return

        h, w = frame.shape[:2]
        if w <= 0 or h <= 0:
            return

        if frame.ndim == 2:
            qimg = QImage(frame.data, w, h, w, QImage.Format_Grayscale8)
        else:
            rgb = frame[:, :, ::-1].copy()
            qimg = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888)

        pix = QPixmap.fromImage(qimg)
        target_w = max(320, self.video_canvas.width() - 8)
        target_h = max(240, self.video_canvas.height() - 8)
        scaled = pix.scaled(target_w, target_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.video_canvas.setPixmap(scaled)