from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget


class SplashScreen(QWidget):
    """Startup status window verifying AI model files before launching MainWindow."""

    finished = pyqtSignal()

    def __init__(
        self,
        vehicle_model_path: Path,
        plate_model_path: Path,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint)
        self.vehicle_model_path = Path(vehicle_model_path)
        self.plate_model_path = Path(plate_model_path)
        self._progress = 0

        self.setFixedSize(520, 260)
        self.setStyleSheet(
            """
            QWidget {
                background-color: #0F172A;
                color: #F8FAFC;
                border: 1px solid #2563EB;
                border-radius: 12px;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)

        title = QLabel("TRAFFIC AI MONITOR")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #38BDF8; border: none;")

        subtitle = QLabel("YOLO11 + ByteTrack + Speed Homography + ANPR")
        subtitle.setStyleSheet("font-size: 12px; color: #94A3B8; border: none;")

        self.status_lbl = QLabel("Checking model weights...")
        self.status_lbl.setStyleSheet("font-size: 12px; color: #E2E8F0; border: none;")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet(
            """
            QProgressBar {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 6px;
                height: 18px;
                text-align: center;
                color: #F8FAFC;
            }
            QProgressBar::chunk {
                background-color: #2563EB;
                border-radius: 5px;
            }
            """
        )

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addStretch()
        layout.addWidget(self.status_lbl)
        layout.addWidget(self.progress_bar)

        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._step)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._progress = 0
        self.progress_bar.setValue(0)
        self._timer.start()

    def _step(self) -> None:
        self._progress += 10
        if self._progress == 30:
            v_ok = self.vehicle_model_path.exists()
            self.status_lbl.setText(
                f"Vehicle model: {'Ready' if v_ok else 'Missing (' + self.vehicle_model_path.name + ')'}"
            )
        elif self._progress == 60:
            p_ok = self.plate_model_path.exists()
            self.status_lbl.setText(
                f"Plate model: {'Ready' if p_ok else 'Missing (' + self.plate_model_path.name + ')'}"
            )
        elif self._progress == 90:
            self.status_lbl.setText("Launching workspace...")

        self.progress_bar.setValue(min(100, self._progress))
        if self._progress >= 100:
            self._timer.stop()
            self.finished.emit()
