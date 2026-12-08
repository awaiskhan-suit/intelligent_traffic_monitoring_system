from typing import Any, Dict, List
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from storage.record_manager import TrafficRecordManager


class NumberPlatesScreen(QWidget):
    """Displays recognized, low-confidence, and unreadable number plate records."""

    def __init__(self, record_manager: TrafficRecordManager, parent=None) -> None:
        super().__init__(parent)
        self.record_manager = record_manager
        self._build_ui()
        self.refresh_records()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        flt = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search Plate or Vehicle ID")
        self.search_box.textChanged.connect(self.refresh_records)
        flt.addWidget(self.search_box)

        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "Recognized", "Low Confidence", "Unreadable"])
        self.status_filter.currentTextChanged.connect(self.refresh_records)
        flt.addWidget(self.status_filter)
        lay.addLayout(flt)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            [
                "Registration Number",
                "Vehicle ID",
                "Category",
                "Detection Date",
                "Detection Time",
                "Speed",
                "OCR Confidence",
                "Recognition Status",
            ]
        )
        lay.addWidget(self.table, stretch=1)

    def refresh_records(self) -> None:
        q = self.search_box.text().strip().lower()
        st = self.status_filter.currentText()
        rows: List[Dict[str, Any]] = []
        for r in reversed(self.record_manager.get_plate_records()):
            if st != "All" and r.get("plate_status") != st:
                continue
            hay = f"{r.get('plate_number', '')} {r.get('vehicle_id', '')}".lower()
            if q and q not in hay:
                continue
            rows.append(r)

        self.table.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            conf_str = f"{r.get('ocr_confidence')}%" if r.get("ocr_confidence") is not None else "Not Available"
            vals = [
                r.get("plate_number", "Unreadable Plate"),
                r.get("vehicle_id", ""),
                r.get("vehicle_category", ""),
                r.get("detection_date", ""),
                r.get("detection_time", ""),
                r.get("speed_display", "Speed Unavailable"),
                conf_str,
                r.get("plate_status", "Unreadable"),
            ]
            for c_idx, val in enumerate(vals):
                self.table.setItem(idx, c_idx, QTableWidgetItem(str(val)))