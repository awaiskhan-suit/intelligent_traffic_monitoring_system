from typing import Any, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class OverspeedingScreen(QWidget):
    """Displays only vehicles exceeding the configured speed limit."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._records: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        top_bar = QHBoxLayout()
        title = QLabel("Overspeeding Violations")
        title.setObjectName("SectionTitle")
        title.setStyleSheet("color: #F87171; font-size: 16px; font-weight: 700;")

        self.count_lbl = QLabel("Violations: 0")
        self.count_lbl.setStyleSheet("color: #EF4444; font-weight: 700;")

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Search violating Vehicle ID, Category, or Plate...")
        self.filter_input.setMaximumWidth(280)
        self.filter_input.textChanged.connect(self._render_table)

        top_bar.addWidget(title)
        top_bar.addSpacing(12)
        top_bar.addWidget(self.count_lbl)
        top_bar.addStretch()
        top_bar.addWidget(self.filter_input)
        root.addLayout(top_bar)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "Vehicle ID",
                "Category",
                "Recorded Speed",
                "Speed Limit",
                "Plate Number",
                "Plate Status",
                "Timestamp",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        root.addWidget(self.table, stretch=1)

    def set_violations(self, records: list[dict[str, Any]]) -> None:
        self._records = list(reversed(records or []))
        self.count_lbl.setText(f"Violations: {len(self._records)}")
        self._render_table()

    def _render_table(self) -> None:
        q = self.filter_input.text().strip().lower()
        rows = [
            r
            for r in self._records
            if not q
            or q in f"{r.get('vehicle_id', '')} {r.get('vehicle_category', '')} {r.get('plate_number', '')}".lower()
        ]
        self.table.setRowCount(len(rows))
        for r_idx, rec in enumerate(rows):
            vals = [
                str(rec.get("vehicle_id", "")),
                str(rec.get("vehicle_category", "")),
                str(rec.get("speed_display", "N/A")),
                f"{float(rec.get('speed_limit_kmh', 60.0)):.1f} km/h",
                str(rec.get("plate_number", "")),
                str(rec.get("plate_status", "")),
                str(rec.get("full_timestamp", "")),
            ]
            for c_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                if c_idx == 2:
                    item.setForeground(Qt.red)
                self.table.setItem(r_idx, c_idx, item)