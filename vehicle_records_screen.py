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
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

# Shared plate check. Adjust the first import path to wherever the manager file lives in your project.
try:
    from traffic_record_manager import is_valid_plate
except ImportError:  # fallback so the screen still works standalone
    _PLACEHOLDERS = {"", "PENDING", "UNREADABLE PLATE", "UNREADABLE", "N/A", "NONE", "UNKNOWN", "-"}

    def is_valid_plate(plate_number: Optional[str]) -> bool:
        return plate_number is not None and str(plate_number).strip().upper() not in _PLACEHOLDERS


def _fmt_limit(value: Any) -> str:
    try:
        return f"{float(value):.1f} km/h"
    except (TypeError, ValueError):
        return "60.0 km/h"


class VehicleRecordsScreen(QWidget):
    """Vehicle records screen keeping plate snapshot, table plate number, and Vehicle Information synchronized.

    The plate text shown in the table, the Vehicle Information panel, the snapshot header and the
    snapshot caption all come from one value: the record's `plate_number`.
    """

    COL_VEHICLE_ID = 0
    COL_CATEGORY = 1
    COL_SPEED = 2
    COL_SPEED_LIMIT = 3
    COL_PLATE_NUMBER = 4
    COL_PLATE_STATUS = 5
    COL_VIOLATION_STATUS = 6
    COL_TIMESTAMP = 7

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._all_records: list[dict[str, Any]] = []
        self._filtered_records: list[dict[str, Any]] = []
        self._selected_record_id: str = ""
        self._project_root = Path(__file__).resolve().parent.parent

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        top_bar = QHBoxLayout()
        title = QLabel("Vehicle Records")
        title.setObjectName("SectionTitle")
        top_bar.addWidget(title)
        top_bar.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter by Vehicle ID, Category, Plate, Status, or Record ID...")
        self.search_input.setMinimumWidth(260)
        self.search_input.textChanged.connect(self._on_filter_changed)

        self.category_filter = QComboBox()
        self.category_filter.addItems(["All", "Car", "Motorcycle", "Bus", "Truck", "Bicycle", "Other"])
        self.category_filter.currentTextChanged.connect(self._on_filter_changed)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setObjectName("SecondaryBtn")
        self.refresh_btn.clicked.connect(lambda: self._apply_filter(keep_open_if_matching=True))

        top_bar.addWidget(self.search_input)
        top_bar.addWidget(self.category_filter)
        top_bar.addWidget(self.refresh_btn)
        root.addLayout(top_bar)

        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(10)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            [
                "Vehicle ID",
                "Category",
                "Speed",
                "Speed Limit",
                "Plate Number",
                "Plate Status",
                "Violation Status",
                "Timestamp",
            ]
        )
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setWordWrap(False)

        v_header = self.table.verticalHeader()
        v_header.setVisible(True)
        v_header.setMinimumWidth(42)
        v_header.setSectionResizeMode(QHeaderView.Fixed)
        v_header.setDefaultSectionSize(34)
        v_header.sectionClicked.connect(self._on_row_number_clicked)

        h_header = self.table.horizontalHeader()
        h_header.setMinimumHeight(36)
        h_header.setSectionResizeMode(QHeaderView.Stretch)

        # Double-clicking any cell also opens the detail panel.
        self.table.cellDoubleClicked.connect(lambda row, _col: self._on_row_number_clicked(row))

        body_layout.addWidget(self.table, stretch=3)

        # Detail card (hidden until a row is opened)
        self.detail_panel = QFrame()
        self.detail_panel.setObjectName("Card")
        self.detail_panel.setMinimumWidth(360)
        self.detail_panel.setMaximumWidth(440)
        self.detail_panel.setVisible(False)

        panel_layout = QVBoxLayout(self.detail_panel)
        panel_layout.setContentsMargins(14, 14, 14, 14)
        panel_layout.setSpacing(8)

        panel_top = QHBoxLayout()
        panel_title = QLabel("Vehicle Information")
        panel_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #38BDF8;")
        self.close_panel_btn = QPushButton("Close")
        self.close_panel_btn.setObjectName("SecondaryBtn")
        self.close_panel_btn.clicked.connect(self.hide_detail_panel)
        panel_top.addWidget(panel_title)
        panel_top.addStretch()
        panel_top.addWidget(self.close_panel_btn)
        panel_layout.addLayout(panel_top)

        veh_lbl_title = QLabel("Vehicle Snapshot")
        veh_lbl_title.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 700;")
        panel_layout.addWidget(veh_lbl_title)

        self.veh_snapshot_lbl = QLabel("No Vehicle Snapshot")
        self.veh_snapshot_lbl.setAlignment(Qt.AlignCenter)
        self.veh_snapshot_lbl.setFixedHeight(165)
        self.veh_snapshot_lbl.setStyleSheet(
            "background-color: #0F172A; border: 1px solid #1E293B; border-radius: 8px; color: #94A3B8;"
        )
        panel_layout.addWidget(self.veh_snapshot_lbl)

        self.plate_snapshot_header_lbl = QLabel("Plate Number Snapshot")
        self.plate_snapshot_header_lbl.setStyleSheet("color: #22D3EE; font-size: 11px; font-weight: 700;")
        panel_layout.addWidget(self.plate_snapshot_header_lbl)

        self.plate_snapshot_lbl = QLabel("No Plate Number Snapshot")
        self.plate_snapshot_lbl.setAlignment(Qt.AlignCenter)
        self.plate_snapshot_lbl.setFixedHeight(100)
        self.plate_snapshot_lbl.setStyleSheet(
            "background-color: #0F172A; border: 1px solid #1E293B; border-radius: 8px; color: #94A3B8;"
        )
        panel_layout.addWidget(self.plate_snapshot_lbl)

        # Caption under the snapshot: always the same text as the table's Plate Number column.
        self.plate_caption_lbl = QLabel("-")
        self.plate_caption_lbl.setAlignment(Qt.AlignCenter)
        self.plate_caption_lbl.setStyleSheet("color: #22D3EE; font-size: 13px; font-weight: 700;")
        panel_layout.addWidget(self.plate_caption_lbl)

        self.info_labels: dict[str, QLabel] = {}
        for key in (
            "Row Number",
            "Vehicle ID",
            "Category",
            "Speed",
            "Speed Limit",
            "Plate Number",
            "Plate Status",
            "Plate Number Snapshot",
            "Violation Status",
            "Timestamp",
            "Record ID",
        ):
            row_box = QHBoxLayout()
            k_lbl = QLabel(f"{key}:")
            k_lbl.setStyleSheet("color: #94A3B8; font-weight: 600;")
            v_lbl = QLabel("-")
            v_lbl.setStyleSheet("color: #F8FAFC; font-weight: 700;")
            v_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            row_box.addWidget(k_lbl)
            row_box.addStretch()
            row_box.addWidget(v_lbl)
            panel_layout.addLayout(row_box)
            self.info_labels[key] = v_lbl

        panel_layout.addStretch()
        body_layout.addWidget(self.detail_panel, stretch=2)
        root.addLayout(body_layout, stretch=1)

    # ------------------------------------------------------------------ public API
    def set_records(self, records: list[dict[str, Any]]) -> None:
        self._all_records = list(reversed(records or []))
        self._apply_filter(keep_open_if_matching=True)

    def hide_detail_panel(self) -> None:
        self._selected_record_id = ""
        self.detail_panel.setVisible(False)
        self.table.clearSelection()

    # ------------------------------------------------------------------ filtering
    def _on_filter_changed(self, _arg: Any = None) -> None:
        self.hide_detail_panel()
        self._apply_filter(keep_open_if_matching=False)

    @staticmethod
    def _extract_exact_plate(rec: dict[str, Any], fallback: str = "-") -> str:
        raw = str(rec.get("plate_number") or "").strip()
        return raw if raw else fallback

    def _apply_filter(self, keep_open_if_matching: bool = False) -> None:
        query = self.search_input.text().strip().lower()
        cat_filter = self.category_filter.currentText()
        known_cats = {"car", "motorcycle", "bus", "truck", "bicycle"}

        matched: list[dict[str, Any]] = []
        for rec in self._all_records:
            cat_val = str(rec.get("vehicle_category", ""))
            cat_lower = cat_val.strip().lower()
            if cat_filter == "Other":
                if cat_lower in known_cats:
                    continue
            elif cat_filter != "All" and cat_lower != cat_filter.lower():
                continue
            if query:
                haystack = " ".join(
                    [
                        str(rec.get("record_id", "")),
                        str(rec.get("vehicle_id", "")),
                        cat_val,
                        str(rec.get("plate_number", "")),
                        str(rec.get("plate_status", "")),
                        str(rec.get("overspeeding_status", "")),
                    ]
                ).lower()
                if query not in haystack:
                    continue
            matched.append(rec)

        self._filtered_records = matched

        scroll_value = self.table.verticalScrollBar().value()
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(matched))

            selected_idx = -1
            for r_idx, rec in enumerate(matched):
                rec_id = str(rec.get("record_id", ""))
                if keep_open_if_matching and self._selected_record_id and rec_id == self._selected_record_id:
                    selected_idx = r_idx

                self.table.setVerticalHeaderItem(r_idx, QTableWidgetItem(str(r_idx + 1)))

                plate_text = self._extract_exact_plate(rec, fallback="Pending")

                cells = [
                    str(rec.get("vehicle_id", "")),
                    str(rec.get("vehicle_category", "")),
                    str(rec.get("speed_display", "N/A")),
                    _fmt_limit(rec.get("speed_limit_kmh", 60.0)),
                    plate_text,
                    str(rec.get("plate_status", "")),
                    str(rec.get("overspeeding_status", "Normal")),
                    str(rec.get("full_timestamp", "")),
                ]
                for c_idx, val in enumerate(cells):
                    item = QTableWidgetItem(val)
                    item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                    item.setToolTip(val)
                    if c_idx == self.COL_VIOLATION_STATUS and val.lower() == "overspeeding":
                        item.setForeground(Qt.red)
                    elif c_idx == self.COL_PLATE_NUMBER and is_valid_plate(val):
                        item.setForeground(Qt.cyan)
                    self.table.setItem(r_idx, c_idx, item)
        finally:
            self.table.setUpdatesEnabled(True)
        self.table.verticalScrollBar().setValue(scroll_value)

        if keep_open_if_matching and self.detail_panel.isVisible():
            if selected_idx >= 0:
                self.table.selectRow(selected_idx)
                self._populate_panel(self._filtered_records[selected_idx], row_number=selected_idx + 1)
            else:
                self.hide_detail_panel()

    def _on_row_number_clicked(self, logical_row: int) -> None:
        if 0 <= logical_row < len(self._filtered_records):
            self.table.selectRow(logical_row)
            self.detail_panel.setVisible(True)
            self._populate_panel(self._filtered_records[logical_row], row_number=logical_row + 1)

    # ------------------------------------------------------------------ images
    def _resolve_image_path(self, path_str: Optional[str], fallback_subdir: str) -> Optional[Path]:
        if not path_str:
            return None
        cleaned = str(path_str).strip().strip('"').strip("'")
        if not cleaned:
            return None

        candidates = [
            Path(cleaned),
            self._project_root / cleaned,
            self._project_root / "data" / "snapshots" / fallback_subdir / Path(cleaned).name,
        ]
        for cand in candidates:
            try:
                if cand.exists() and cand.is_file():
                    return cand.resolve()
            except OSError:
                continue
        return None

    def _load_pixmap(
        self, path_str: Optional[str], fallback_subdir: str, w: int, h: int
    ) -> tuple[Optional[QPixmap], Optional[Path]]:
        resolved = self._resolve_image_path(path_str, fallback_subdir)
        if resolved is None:
            return None, None
        pix = QPixmap(str(resolved))
        if pix.isNull():
            return None, resolved
        ratio = self.devicePixelRatioF()
        scaled = pix.scaled(int(w * ratio), int(h * ratio), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        scaled.setDevicePixelRatio(ratio)
        return scaled, resolved

    # ------------------------------------------------------------------ detail panel
    def _populate_panel(self, rec: dict[str, Any], row_number: int) -> None:
        self._selected_record_id = str(rec.get("record_id", ""))

        # One value drives the table, info row, snapshot header and snapshot caption.
        plate_text = self._extract_exact_plate(rec, fallback="-")
        plate_ok = is_valid_plate(plate_text)

        self.plate_snapshot_header_lbl.setText(
            f"Plate Number Snapshot ({plate_text})" if plate_text != "-" else "Plate Number Snapshot"
        )
        self.plate_caption_lbl.setText(plate_text)

        self.info_labels["Row Number"].setText(str(row_number))
        self.info_labels["Vehicle ID"].setText(str(rec.get("vehicle_id", "-")))
        self.info_labels["Category"].setText(str(rec.get("vehicle_category", "-")))
        self.info_labels["Speed"].setText(str(rec.get("speed_display", "N/A")))
        self.info_labels["Speed Limit"].setText(_fmt_limit(rec.get("speed_limit_kmh", 60.0)))
        self.info_labels["Plate Number"].setText(plate_text)
        self.info_labels["Plate Status"].setText(str(rec.get("plate_status", "-")))
        self.info_labels["Violation Status"].setText(str(rec.get("overspeeding_status", "Normal")))
        self.info_labels["Timestamp"].setText(str(rec.get("full_timestamp", "-")))
        self.info_labels["Record ID"].setText(str(rec.get("record_id", "-")))

        v_pix, v_path = self._load_pixmap(
            rec.get("vehicle_image_path"),
            fallback_subdir="vehicles",
            w=300,
            h=150,
        )
        if v_pix is not None:
            self.veh_snapshot_lbl.setPixmap(v_pix)
            self.veh_snapshot_lbl.setText("")
            self.veh_snapshot_lbl.setToolTip(str(v_path))
        else:
            self.veh_snapshot_lbl.setPixmap(QPixmap())
            self.veh_snapshot_lbl.setText("No Vehicle Snapshot")
            self.veh_snapshot_lbl.setToolTip("")

        # Only show a plate snapshot when the record has a valid plate number,
        # so a crop can never be displayed next to a different/placeholder number.
        p_pix, p_path = (None, None)
        if plate_ok:
            p_pix, p_path = self._load_pixmap(
                rec.get("plate_image_path"),
                fallback_subdir="plates",
                w=300,
                h=85,
            )

        if p_pix is not None:
            self.plate_snapshot_lbl.setPixmap(p_pix)
            self.plate_snapshot_lbl.setText("")
            self.plate_snapshot_lbl.setToolTip(f"{plate_text} | {p_path}")
            self.info_labels["Plate Number Snapshot"].setText(p_path.name if p_path else "Available")
            self.info_labels["Plate Number Snapshot"].setToolTip(str(p_path) if p_path else "")
        elif p_path is not None:
            self.plate_snapshot_lbl.setPixmap(QPixmap())
            self.plate_snapshot_lbl.setText(f"Unreadable Image: {p_path.name}")
            self.plate_snapshot_lbl.setToolTip("")
            self.info_labels["Plate Number Snapshot"].setText(p_path.name)
        else:
            raw_plate_path = str(rec.get("plate_image_path") or "").strip() if plate_ok else ""
            self.plate_snapshot_lbl.setPixmap(QPixmap())
            self.plate_snapshot_lbl.setText("No Plate Number Snapshot")
            self.plate_snapshot_lbl.setToolTip(raw_plate_path)
            self.info_labels["Plate Number Snapshot"].setText(
                Path(raw_plate_path).name if raw_plate_path else "Not Captured"
            )