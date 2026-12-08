from pathlib import Path
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class LogsScreen(QWidget):
    """Displays local application logs from traffic_data/logs/application.log."""

    def __init__(self, log_file_path: Path, parent=None) -> None:
        super().__init__(parent)
        self.log_file_path = log_file_path
        self._build_ui()
        self.refresh_logs()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        btn_refresh = QPushButton("Refresh Logs")
        btn_refresh.setObjectName("PrimaryButton")
        btn_refresh.clicked.connect(self.refresh_logs)
        bar.addWidget(btn_refresh)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.viewer = QTextEdit()
        self.viewer.setReadOnly(True)
        lay.addWidget(self.viewer, stretch=1)

    def refresh_logs(self) -> None:
        if not self.log_file_path.exists():
            self.viewer.setPlainText("No log entries recorded yet.")
            return
        try:
            content = self.log_file_path.read_text(encoding="utf-8")
            self.viewer.setPlainText(content)
        except OSError as exc:
            self.viewer.setPlainText(f"Unable to read log file: {exc}")