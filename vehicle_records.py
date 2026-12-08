from pathlib import Path
from typing import Any, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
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


class VehicleRecordsScreen(QWidget):
    """Displays all tracked vehicle records in a table and inspects the selected row."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._all_records: list[dict[str, Any]] = []
        self._filtered_records: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        top_bar = QHBoxLayout()
        title = QLabel("Vehicle Records & Row Inspector")
        title.setObjectName("SectionTitle")
        top_bar.addWidget(title)
        top_bar.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter by Vehicle ID, Category, Plate, or Record ID...")
        self.search_input.setMaximumWidth(300)
        self.search_input.textChanged.connect(self._apply_filter)

        self.category_filter = QComboBox()
        self.category_filter.addItems(["All", "Car", "Motorcycle", "Bus", "Truck", "Bicycle"])
        self.category_filter.currentTextChanged.connect(self._apply_filter)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setObjectName("SecondaryBtn")
        self.refresh_btn.clicked.connect(self._apply_filter)

        top_bar.addWidget(self.search_input)
        top_bar.addWidget(self.category_filter)
        top_bar.addWidget(self.refresh_btn)
        root.addLayout(top_bar)

        split = QHBoxLayout()
        split.setSpacing(14)

        # Left: Vehicle Records Table
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "Record ID",
                "Vehicle ID",
                "Category",
                "Speed",
                "Plate Number",
                "Violation Status",
                "Timestamp",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        self.table.cellClicked.connect(self._on_cell_clicked)
        split.addWidget(self.table, stretch=3)

        # Right: Selected Row Inspector Panel
        inspector = QFrame()
        inspector.setObjectName("Card")
        inspector.setMinimumWidth(340)
        inspector.setMaximumWidth(420)
        insp_layout = QVBoxLayout(inspector)
        insp_layout.setContentsMargins(14, 14, 14, 14)
        insp_layout.setSpacing(8)

        insp_title = QLabel("Selected Vehicle Details")
        insp_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #38BDF8;")
        insp_layout.addWidget(insp_title)

        self.veh_img_lbl = QLabel("Vehicle Snapshot")
        self.veh_img_lbl.setAlignment(Qt.AlignCenter)
        self.veh_img_lbl.setFixedHeight(170)
        self.veh_img_lbl.setStyleSheet(
            "background-color: #0F172A; border: 1px solid #1E293B; border-radius: 8px; color: #64748B;"
        )
        insp_layout.addWidget(self.veh_img_lbl)

        self.plate_img_lbl = QLabel("License Plate Snapshot")
        self.plate_img_lbl.setAlignment(Qt.AlignCenter)
        self.plate_img_lbl.setFixedHeight(85)
        self.plate_img_lbl.setStyleSheet(
            "background-color: #0F172A; border: 1px solid #1E293B; border-radius: 8px; color: #64748B;"
        )
        insp_layout.addWidget(self.plate_img_lbl)

        self.detail_fields: dict[str, QLabel] = {}
        for field_name in (
            "Vehicle ID",
            "Category",
            "Speed",
            "Plate Number",
            "Plate Status",
            "OCR Confidence",
            "Detection Conf.",
            "Status",
            "Timestamp",
            "Record ID",
        ):
            row = QHBoxLayout()
            k = QLabel(f"{field_name}:")
            k.setStyleSheet("color: #94A3B8; font-weight: 600;")
            v = QLabel("-")
            v.setStyleSheet("color: #F8FAFC; font-weight: 700;")
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            row.addWidget(k)
            row.addStretch()
            row.addWidget(v)
            insp_layout.addLayout(row)
            self.detail_fields[field_name] = v

        insp_layout.addStretch()
        split.addWidget(inspector, stretch=2)
        root.addLayout(split, stretch=1)

    def set_records(self, records: list[dict[str, Any]]) -> None:
        selected_rec_id = ""
        cur_row = self.table.currentRow()
        if 0 <= cur_row < len(self._filtered_records):
            selected_rec_id = str(self._filtered_records[cur_row].get("record_id", ""))

        self._all_records = list(reversed(records or []))
        self._apply_filter(preferred_record_id=selected_rec_id)

    def _apply_filter(self, _arg: Any = None, preferred_record_id: str = "") -> None:
        query = self.search_input.text().strip().lower()
        cat_filter = self.category_filter.currentText()

        matched: list[dict[str, Any]] = []
        for rec in self._all_records:
            cat_val = str(rec.get("vehicle_category", ""))
            if cat_filter != "All" and cat_val.lower() != cat_filter.lower():
                continue
            if query:
                haystack = " ".join(
                    [
                        str(rec.get("record_id", "")),
                        str(rec.get("vehicle_id", "")),
                        cat_val,
                        str(rec.get("plate_number", "")),
                        str(rec.get("overspeeding_status", "")),
                    ]
                ).lower()
                if query not in haystack:
                    continue
            matched.append(rec)

        self._filtered_records = matched
        self.table.setRowCount(len(matched))

        restore_row = 0 if matched else -1
        for r_idx, rec in enumerate(matched):
            if preferred_record_id and str(rec.get("record_id", "")) == preferred_record_id:
                restore_row = r_idx

            cells = [
                str(rec.get("record_id", "")),
                str(rec.get("vehicle_id", "")),
                str(rec.get("vehicle_category", "")),
                str(rec.get("speed_display", "N/A")),
                str(rec.get("plate_number", "")),
                str(rec.get("overspeeding_status", "Normal")),
                str(rec.get("full_timestamp", "")),
            ]
            for c_idx, val in enumerate(cells):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                if c_idx == 5 and val.lower() == "overspeeding":
                    item.setForeground(Qt.red)
                self.table.setItem(r_idx, c_idx, item)

        if restore_row >= 0:
            self.table.selectRow(restore_row)
            self._show_record_in_inspector(self._filtered_records[restore_row])
        else:
            self._clear_inspector()

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._filtered_records):
            self._show_record_in_inspector(self._filtered_records[row])

    def _on_row_selected(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self._filtered_records):
            self._show_record_in_inspector(self._filtered_records[row])

    @staticmethod
    def _load_pixmap(path_str: Optional[str], w: int, h: int) -> Optional[QPixmap]:
        if not path_str:
            return None
        p = Path(path_str)
        if not p.exists() or not p.is_file():
            return None
        pix = QPixmap(str(p))
        if pix.isNull():
            return None
        return pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def _show_record_in_inspector(self, rec: dict[str, Any]) -> None:
        self.detail_fields["Vehicle ID"].setText(str(rec.get("vehicle_id", "-")))
        self.detail_fields["Category"].setText(str(rec.get("vehicle_category", "-")))
        self.detail_fields["Speed"].setText(str(rec.get("speed_display", "N/A")))
        self.detail_fields["Plate Number"].setText(str(rec.get("plate_number", "-")))
        self.detail_fields["Plate Status"].setText(str(rec.get("plate_status", "-")))
        ocr_c = rec.get("ocr_confidence")
        self.detail_fields["OCR Confidence"].setText(f"{float(ocr_c):.1f}%" if ocr_c is not None else "N/A")
        det_c = rec.get("detection_confidence")
        self.detail_fields["Detection Conf."].setText(f"{float(det_c):.1f}%" if det_c is not None else "N/A")
        status_str = str(rec.get("overspeeding_status", "Normal"))
        self.detail_fields["Status"].setText(status_str)
        self.detail_fields["Timestamp"].setText(str(rec.get("full_timestamp", "-")))
        self.detail_fields["Record ID"].setText(str(rec.get("record_id", "-")))

        v_pix = self._load_pixmap(
            rec.get("vehicle_image_path"),
            max(160, self.veh_img_lbl.width() - 12),
            max(100, self.veh_img_lbl.height() - 12),
        )
        if v_pix is not None:
            self.veh_img_lbl.setPixmap(v_pix)
        else:
            self.veh_img_lbl.setPixmap(QPixmap())
            self.veh_img_lbl.setText("No Vehicle Snapshot")

        p_pix = self._load_pixmap(
            rec.get("plate_image_path"),
            max(160, self.plate_img_lbl.width() - 12),
            max(60, self.plate_img_lbl.height() - 12),
        )
        if p_pix is not None:
            self.plate_img_lbl.setPixmap(p_pix)
        else:
            self.plate_img_lbl.setPixmap(QPixmap())
            self.plate_img_lbl.setText("No Plate Snapshot")

    def _clear_inspector(self) -> None:
        for lbl in self.detail_fields.values():
            lbl.setText("-")
        self.veh_img_lbl.setPixmap(QPixmap())
        self.veh_img_lbl.setText("Vehicle Snapshot")
        self.plate_img_lbl.setPixmap(QPixmap())
        self.plate_img_lbl.setText("License Plate Snapshot")