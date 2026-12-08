import logging
from typing import Any, Optional

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, Qt, pyqtProperty
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from config import AppConfig
from storage.record_manager import TrafficRecordManager
from ui.dashboard_screen import DashboardScreen
from ui.live_monitoring_screen import LiveMonitoringScreen
from ui.overspeeding_screen import OverspeedingScreen
from ui.plate_recognizer_screen import PlateRecognizerScreen
from ui.reports_screen import ReportsScreen
from ui.settings_screen import SettingsScreen
from ui.theme import get_theme_qss
from ui.vehicle_records_screen import VehicleRecordsScreen
from vision.frame_processor import FrameProcessor
from vision.plate_detector import PlateDetector
from vision.plate_recognizer import PlateRecognizer
from vision.speed_estimator import SpeedEstimator
from vision.vehicle_detector import VehicleDetector
from workers.camera_worker import CameraWorker
from workers.detection_worker import DetectionWorker


class _AnimatedMenuButton(QPushButton):
    """Animated left-menu button with a dedicated color accent and smooth active bar."""

    def __init__(
        self,
        text: str,
        accent_hex: str = "#38BDF8",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(text, parent)
        self.accent_hex = accent_hex
        self.setObjectName("NavBtn")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(42)

        self._accent_progress: float = 0.0
        self._anim = QPropertyAnimation(self, b"accentProgress", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        self.toggled.connect(self._on_toggled)
        self._apply_style(checked=False)

    def getAccentProgress(self) -> float:
        return self._accent_progress

    def setAccentProgress(self, value: float) -> None:
        self._accent_progress = float(value)
        self.update()

    accentProgress = pyqtProperty(float, getAccentProgress, setAccentProgress)

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._accent_progress)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()
        self._apply_style(checked=checked)

    def _apply_style(self, checked: bool) -> None:
        if checked:
            self.setStyleSheet(
                f"""
                QPushButton#NavBtn {{
                    text-align: left;
                    padding: 10px 14px 10px 18px;
                    border-radius: 10px;
                    background-color: #162542;
                    color: {self.accent_hex};
                    border: 1px solid {self.accent_hex};
                    font-size: 13px;
                    font-weight: 800;
                }}
                """
            )
        else:
            self.setStyleSheet(
                f"""
                QPushButton#NavBtn {{
                    text-align: left;
                    padding: 10px 14px 10px 18px;
                    border-radius: 10px;
                    background-color: #0F172A;
                    color: {self.accent_hex};
                    border: 1px solid #1E2E4A;
                    font-size: 13px;
                    font-weight: 700;
                }}
                QPushButton#NavBtn:hover {{
                    background-color: #16233B;
                    color: #F8FAFC;
                    border: 1px solid {self.accent_hex};
                }}
                """
            )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._accent_progress > 0.01:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            bar_h = (self.height() - 14) * self._accent_progress
            y_top = (self.height() - bar_h) / 2.0
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.accent_hex))
            painter.drawRoundedRect(4.0, y_top, 4.0, bar_h, 2.0, 2.0)


class MainWindow(QMainWindow):
    """Main desktop shell connecting live capture, AI pipeline, persistence, and all UI screens."""

    NAV_ITEMS: list[tuple[str, str]] = [
        ("Dashboard", "#38BDF8"),
        ("Live Monitoring", "#4ADE80"),
        ("Vehicle Records", "#FBBF24"),
        ("Overspeeding", "#F87171"),
        ("Plate Recognizer", "#22D3EE"),
        ("Reports", "#A78BFA"),
        ("Settings", "#F472B6"),
    ]

    def __init__(
        self,
        app_config: AppConfig,
        record_manager: TrafficRecordManager,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        super().__init__()
        self.config = app_config
        self.record_manager = record_manager
        self.logger = logger or logging.getLogger("TrafficAIMonitor")

        self.setWindowTitle(str(self.config.get("app_name", "TRAFFIC AI MONITOR")))
        self.resize(1360, 820)
        self.setStyleSheet(get_theme_qss(self.config.qss_path))

        # Initialize AI components once
        self.vehicle_detector = VehicleDetector(
            model_path=self.config.vehicle_model_path,
            confidence_threshold=float(self.config.get("yolo_confidence", 0.45)),
        )
        self.plate_detector = PlateDetector(
            model_path=self.config.plate_model_path,
            confidence_threshold=float(self.config.get("plate_confidence", 0.35)),
        )
        self.plate_recognizer = PlateRecognizer(
            confidence_threshold=float(self.config.get("ocr_confidence", 0.50)),
            plate_formats=self.config.get("plate_formats", []),
        )
        self.speed_estimator = SpeedEstimator(self.config.get("calibration", {}))
        self.frame_processor = FrameProcessor(
            vehicle_detector=self.vehicle_detector,
            plate_detector=self.plate_detector,
            plate_recognizer=self.plate_recognizer,
            speed_estimator=self.speed_estimator,
            record_manager=self.record_manager,
            speed_limit_kmh=float(self.config.get("speed_limit_kmh", 60.0)),
        )

        self._camera_worker: Optional[CameraWorker] = None
        self._detection_worker: Optional[DetectionWorker] = None
        self._current_session_id: Optional[str] = None
        self._latest_active_tracks: int = 0

        self._build_ui()
        self._refresh_all_views()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Left Navigation Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)
        sidebar.setStyleSheet(
            """
            QFrame#Sidebar {
                background-color: #0B1220;
                border-right: 1px solid #1E2E4A;
            }
            """
        )
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(12, 18, 12, 18)
        side_layout.setSpacing(8)

        brand_title = QLabel("TRAFFIC AI MONITOR")
        brand_title.setObjectName("BrandTitle")
        brand_title.setStyleSheet(
            "color: #38BDF8; font-size: 15px; font-weight: 900; letter-spacing: 0.8px;"
        )

        raw_sub = str(self.config.get("subtitle") or "INTELLIGENT TRAFFIC MONITORING SYSTEM")
        brand_sub = QLabel(raw_sub.upper())
        brand_sub.setObjectName("BrandSub")
        brand_sub.setWordWrap(True)
        brand_sub.setStyleSheet(
            "color: #22D3EE; font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )

        side_layout.addWidget(brand_title)
        side_layout.addWidget(brand_sub)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #1E2E4A; margin: 6px 0;")
        side_layout.addWidget(divider)

        self.stack = QStackedWidget()
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.dashboard_screen = DashboardScreen()
        self.live_screen = LiveMonitoringScreen(
            default_source=str(self.config.get("input_source", "video")),
            default_video_path=str(self.config.get("video_path", "")),
            default_camera_index=int(self.config.get("camera_index", 0)),
        )
        self.records_screen = VehicleRecordsScreen()
        self.overspeed_screen = OverspeedingScreen()
        self.plates_screen = PlateRecognizerScreen(
            plate_detector=self.plate_detector,
            plate_recognizer=self.plate_recognizer,
        )
        self.reports_screen = ReportsScreen(self.config, self.record_manager)
        self.settings_screen = SettingsScreen(self.config)

        screens = [
            self.dashboard_screen,
            self.live_screen,
            self.records_screen,
            self.overspeed_screen,
            self.plates_screen,
            self.reports_screen,
            self.settings_screen,
        ]

        for idx, ((label, color), widget) in enumerate(zip(self.NAV_ITEMS, screens)):
            btn = _AnimatedMenuButton(label, accent_hex=color, parent=sidebar)
            if idx == 0:
                btn.setChecked(True)
                btn.setAccentProgress(1.0)
            btn.clicked.connect(lambda _checked, i=idx: self._switch_page(i))
            self.nav_group.addButton(btn, idx)
            side_layout.addWidget(btn)
            self.stack.addWidget(widget)

        side_layout.addStretch()

        model_note = QLabel(
            f"Vehicle YOLO: {'OK' if self.vehicle_detector.is_loaded else 'Missing'}\n"
            f"Plate YOLO: {'OK' if self.plate_detector.is_loaded else 'Missing'}\n"
            f"EasyOCR: {'OK' if self.plate_recognizer.is_ready else 'Unavailable'}"
        )
        model_note.setStyleSheet(
            "color: #94A3B8; background-color: #0F172A; border: 1px solid #1E2E4A; "
            "border-radius: 8px; padding: 8px; font-size: 11px; font-weight: 600;"
        )
        side_layout.addWidget(model_note)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack, stretch=1)

        # Wire signals
        self.live_screen.start_requested.connect(self._start_monitoring)
        self.live_screen.pause_toggled.connect(self._toggle_pause)
        self.live_screen.stop_requested.connect(self._stop_monitoring)
        self.settings_screen.settings_saved.connect(self._on_settings_saved)

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        btn = self.nav_group.button(index)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        self._refresh_all_views()

    def _refresh_all_views(self) -> None:
        all_records = self.record_manager.get_all_records()
        violations = self.record_manager.get_overspeeding_records()
        plates = self.record_manager.get_plate_records()
        stats = self.record_manager.get_dashboard_stats(active_track_count=self._latest_active_tracks)

        self.dashboard_screen.update_stats(stats)
        self.records_screen.set_records(all_records)
        self.overspeed_screen.set_violations(violations)
        self.plates_screen.set_plate_records(plates)
        self.reports_screen.set_report_data(all_records, stats)

    def _start_monitoring(self, params: dict[str, Any]) -> None:
        self._stop_monitoring()

        if not self.vehicle_detector.is_loaded:
            QMessageBox.warning(
                self,
                "Vehicle Model Not Loaded",
                self.vehicle_detector.load_error
                or f"Place vehicle weights at: {self.config.vehicle_model_path}",
            )
            return

        input_source = str(params.get("input_source") or self.config.get("input_source", "video"))
        video_path = str(params.get("video_path") or self.config.get("video_path", ""))
        camera_index = int(params.get("camera_index", self.config.get("camera_index", 0)))

        self.config.set("input_source", input_source, persist=False)
        if input_source == "video":
            self.config.set("video_path", video_path, persist=True)
        else:
            self.config.set("camera_index", camera_index, persist=True)

        self.frame_processor.speed_limit_kmh = float(self.config.get("speed_limit_kmh", 60.0))
        self.frame_processor.reset_session_tracks()
        self._latest_active_tracks = 0

        session_id = self.record_manager.create_session(
            camera_index=-1 if input_source == "video" else camera_index,
            source_label=video_path if input_source == "video" else f"Camera {camera_index}",
        )
        self._current_session_id = session_id

        cam_worker = CameraWorker(
            input_source=input_source,
            video_path=video_path,
            camera_index=camera_index,
            frame_width=int(self.config.get("frame_width", 1280)),
            frame_height=int(self.config.get("frame_height", 720)),
            target_fps=int(self.config.get("target_fps", 25)),
            loop_video=bool(self.config.get("loop_video", True)),
            parent=self,
        )
        det_worker = DetectionWorker(
            frame_processor=self.frame_processor,
            session_id=session_id,
            max_inference_width=int(self.config.get("max_inference_width", 640)),
            parent=self,
        )

        cam_worker.frame_captured.connect(det_worker.enqueue_frame, Qt.QueuedConnection)
        cam_worker.status_changed.connect(self.live_screen.update_status)
        cam_worker.error_occurred.connect(self._on_worker_error)

        det_worker.frame_processed.connect(self._on_frame_processed)
        det_worker.event_saved.connect(self._on_event_saved)
        det_worker.overspeed_detected.connect(self._on_overspeed_detected)
        det_worker.error_occurred.connect(self._on_worker_error)

        self._camera_worker = cam_worker
        self._detection_worker = det_worker

        self.live_screen.set_running_state(True)
        det_worker.start()
        cam_worker.start()
        self.logger.info("Started monitoring session %s (%s).", session_id, input_source)

    def _toggle_pause(self) -> None:
        if self._camera_worker is None:
            return
        if self.live_screen.pause_btn.text().lower() == "pause":
            self._camera_worker.pause()
        else:
            self._camera_worker.resume()

    def _stop_monitoring(self) -> None:
        if self._camera_worker is not None:
            self._camera_worker.stop()
            self._camera_worker.wait(2000)
            self._camera_worker = None

        if self._detection_worker is not None:
            self._detection_worker.stop()
            self._detection_worker.wait(2000)
            self._detection_worker = None

        if self._current_session_id:
            self.record_manager.end_session(self._current_session_id)
            self._current_session_id = None

        self._latest_active_tracks = 0
        self.live_screen.set_running_state(False)
        self._refresh_all_views()

    def _on_frame_processed(self, payload: dict[str, Any]) -> None:
        annotated = payload.get("annotated_frame")
        fps = float(payload.get("fps", 0.0))
        active_count = int(payload.get("active_count", 0))
        self._latest_active_tracks = active_count

        self.live_screen.display_frame(annotated, fps=fps, active_count=active_count)
        stats = self.record_manager.get_dashboard_stats(active_track_count=active_count)
        self.dashboard_screen.update_stats(stats)

    def _on_event_saved(self, _event: dict[str, Any]) -> None:
        self._refresh_all_views()

    def _on_overspeed_detected(self, alert: dict[str, Any]) -> None:
        self.logger.warning(
            "Overspeed alert: %s (%s) at %s km/h | Plate: %s",
            alert.get("vehicle_id"),
            alert.get("vehicle_category"),
            alert.get("speed_kmh"),
            alert.get("plate_number"),
        )
        self._refresh_all_views()

    def _on_worker_error(self, message: str) -> None:
        self.logger.error(message)
        self._stop_monitoring()
        QMessageBox.warning(self, "Monitoring Error", message)

    def _on_settings_saved(self, updated: dict[str, Any]) -> None:
        self.frame_processor.speed_limit_kmh = float(updated.get("speed_limit_kmh", 60.0))
        self.vehicle_detector.set_confidence(float(updated.get("yolo_confidence", 0.45)))
        self.plate_detector.confidence_threshold = float(updated.get("plate_confidence", 0.35))
        thresh = float(updated.get("ocr_confidence", 0.50))
        self.plate_recognizer.confidence_threshold = (
            thresh / 100.0 if thresh > 1.0 else max(0.0, min(1.0, thresh))
        )
        if self._detection_worker is not None:
            self._detection_worker.max_inference_width = int(
                updated.get("max_inference_width", 640)
            )
        self.speed_estimator.update_calibration(updated.get("calibration", {}))
        if bool(self.config.get("auto_reports", False)):
            self.reports_screen.refresh_data()
        self._refresh_all_views()

    def cleanup(self) -> None:
        self._stop_monitoring()

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)