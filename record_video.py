from typing import Any, Dict, List
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from storage.record_manager import TrafficRecordManager


class VehicleRecordsScreen(QWidget):
    """Displays vehicles detected in the current video with Date, AM/PM Time, Plate Number, and Speed."""

    COLUMNS = [
        "Record ID",
        "Detection Date",
        "Detection Time (AM/PM)",
        "Vehicle ID",
        "Category",
        "Plate Number",
        "Plate Status",
        "Speed (km/h)",
        "Speed Status",
    ]

    def __init__(self, record_manager: TrafficRecordManager, parent=None) -> None:
        super().__init__(parent)
        self.record_manager = record_manager
        self._build_ui()
        self.refresh_table()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        top_card = QFrame()
        top_card.setObjectName("CardFrame")
        top_lay = QHBoxLayout(top_card)
        top_lay.setContentsMargins(12, 10, 12, 10)

        self.lbl_video_scope = QLabel("Showing Records For: Current Video Session")
        self.lbl_video_scope.setStyleSheet("color: #22D3EE; font-weight: 700;")
        top_lay.addWidget(self.lbl_video_scope)

        top_lay.addStretch(1)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filter by Plate Number, Vehicle ID, or Category...")
        self.search_edit.setMinimumWidth(260)
        self.search_edit.textChanged.connect(self.refresh_table)
        top_lay.addWidget(self.search_edit)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setObjectName("SecondaryButton")
        btn_refresh.clicked.connect(self.refresh_table)
        top_lay.addWidget(btn_refresh)

        layout.addWidget(top_card)

        table_card = QFrame()
        table_card.setObjectName("CardFrame")
        t_lay = QVBoxLayout(table_card)
        t_lay.setContentsMargins(10, 10, 10, 10)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        t_lay.addWidget(self.table)

        layout.addWidget(table_card, stretch=1)

    def refresh_table(self) -> None:
        active_vid = self.record_manager.current_source_video or "No Active Video"
        self.lbl_video_scope.setText(f"Active Video Records: {active_vid}")

        # Only fetch records belonging to the currently active video session
        if not self.record_manager.current_session_id and not self.record_manager.current_source_video:
            rows: List[Dict[str, Any]] = []
        else:
            rows = self.record_manager.get_all_records(
                session_id=self.record_manager.current_session_id,
                source_video=self.record_manager.current_source_video,
            )

        query = self.search_edit.text().strip().lower()
        if query:
            rows = [
                r
                for r in rows
                if query in str(r.get("plate_number", "")).lower()
                or query in str(r.get("vehicle_id", "")).lower()
                or query in str(r.get("vehicle_category", "")).lower()
            ]

        self.table.setRowCount(len(rows))
        for row_idx, rec in enumerate(reversed(rows)):
            values = [
                str(rec.get("record_id", "")),
                str(rec.get("detection_date", "")),
                str(rec.get("detection_time", "")),
                str(rec.get("vehicle_id", "")),
                str(rec.get("vehicle_category", "")),
                str(rec.get("plate_number", "Unreadable Plate")),
                str(rec.get("plate_status", "")),
                str(rec.get("speed_display", f"{rec.get('speed_kmh', 0.0)} km/h")),
                str(rec.get("overspeeding_status", "Normal")),
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if col_idx == 5 and val != "Unreadable Plate":
                    item.setForeground(QColor("#22D3EE"))
                if col_idx == 8 and val == "Overspeeding":
                    item.setForeground(QColor("#EF4444"))
                self.table.setItem(row_idx, col_idx, item)