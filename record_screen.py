import csv
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from storage.record_manager import TrafficRecordManager


class VehicleRecordsScreen(QWidget):
    """Vehicle Records screen with filter bar, interactive table, and click-to-inspect Vehicle Details panel."""

    COLUMNS = [
        "Record ID",
        "Vehicle ID",
        "Detection Date",
        "Detection Time",
        "Vehicle Category",
        "Registration Number",
        "Speed",
        "Speed Limit",
        "Detection Confidence",
        "Vehicle Status",
    ]

    def __init__(self, record_manager: TrafficRecordManager, parent=None) -> None:
        super().__init__(parent)
        self.record_manager = record_manager
        self._displayed_rows: List[Dict[str, Any]] = []
        self._vehicle_records_map: Dict[str, List[Dict[str, Any]]] = {}
        self._current_veh_records: List[Dict[str, Any]] = []
        self._build_ui()
        self.refresh_table()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Top Filter & Action Toolbar
        top_card = QFrame()
        top_card.setObjectName("CardFrame")
        top_lay = QHBoxLayout(top_card)
        top_lay.setContentsMargins(12, 10, 12, 10)
        top_lay.setSpacing(10)

        self.search_veh_edit = QLineEdit()
        self.search_veh_edit.setPlaceholderText("Search Vehicle ID (e.g. V001)")
        self.search_veh_edit.setMinimumWidth(200)
        self.search_veh_edit.textChanged.connect(self.refresh_table)
        top_lay.addWidget(self.search_veh_edit)

        self.search_plate_edit = QLineEdit()
        self.search_plate_edit.setPlaceholderText("Search Plate Number")
        self.search_plate_edit.setMinimumWidth(200)
        self.search_plate_edit.textChanged.connect(self.refresh_table)
        top_lay.addWidget(self.search_plate_edit)

        self.category_combo = QComboBox()
        self.category_combo.addItems(["All Categories", "Car", "Bus", "Truck", "Motorcycle", "Van"])
        self.category_combo.setMinimumWidth(140)
        self.category_combo.currentTextChanged.connect(self.refresh_table)
        top_lay.addWidget(self.category_combo)

        self.status_combo = QComboBox()
        self.status_combo.addItems(["All Statuses", "Normal", "Overspeeding"])
        self.status_combo.setMinimumWidth(130)
        self.status_combo.currentTextChanged.connect(self.refresh_table)
        top_lay.addWidget(self.status_combo)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setObjectName("SecondaryButton")
        btn_refresh.clicked.connect(self.refresh_table)
        top_lay.addWidget(btn_refresh)

        btn_export = QPushButton("Export CSV")
        btn_export.setStyleSheet(
            "background-color: #2563EB; color: #FFFFFF; font-weight: 700; "
            "border-radius: 6px; padding: 7px 14px;"
        )
        btn_export.clicked.connect(self._export_csv)
        top_lay.addWidget(btn_export)

        layout.addWidget(top_card)

        # Main Horizontal Split: Left Table + Right Vehicle Details Inspector
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # Left side: Records Table
        table_card = QFrame()
        table_card.setObjectName("CardFrame")
        t_lay = QVBoxLayout(table_card)
        t_lay.setContentsMargins(10, 10, 10, 10)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)

        # Connect both click and selection change signals so clicking any row always opens details
        self.table.cellClicked.connect(self._on_cell_clicked)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        t_lay.addWidget(self.table)

        splitter.addWidget(table_card)

        # Right side: Vehicle Details Inspector Panel
        self.detail_scroll = QScrollArea()
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setMinimumWidth(360)
        self.detail_scroll.setStyleSheet("border: none; background: transparent;")

        detail_card = QFrame()
        detail_card.setObjectName("CardFrame")
        detail_card.setStyleSheet(
            "QFrame#CardFrame { background-color: #10182B; border: 1px solid #1E293B; border-radius: 8px; }"
        )
        d_lay = QVBoxLayout(detail_card)
        d_lay.setContentsMargins(14, 14, 14, 14)
        d_lay.setSpacing(10)

        header_row = QHBoxLayout()
        self.lbl_detail_title = QLabel("Vehicle Details")
        self.lbl_detail_title.setStyleSheet("color: #F8FAFC; font-size: 13pt; font-weight: 700;")
        header_row.addWidget(self.lbl_detail_title)
        header_row.addStretch(1)

        btn_hide_panel = QPushButton("✕")
        btn_hide_panel.setFixedSize(26, 26)
        btn_hide_panel.setToolTip("Hide Details Panel")
        btn_hide_panel.setStyleSheet(
            "background-color: #1E293B; color: #94A3B8; border-radius: 4px; font-weight: 700;"
        )
        btn_hide_panel.clicked.connect(lambda: self.detail_scroll.setVisible(False))
        header_row.addWidget(btn_hide_panel)
        d_lay.addLayout(header_row)

        self.lbl_plate_banner = QLabel("Plate Number: —")
        self.lbl_plate_banner.setStyleSheet(
            "background-color: #0B1324; color: #22D3EE; border: 1px solid #22D3EE;"
            "border-radius: 6px; padding: 8px; font-size: 12pt; font-weight: 700;"
        )
        self.lbl_plate_banner.setAlignment(Qt.AlignCenter)
        d_lay.addWidget(self.lbl_plate_banner)

        lbl_veh_pic_title = QLabel("Vehicle Snapshot:")
        lbl_veh_pic_title.setStyleSheet("color: #E2E8F0; font-weight: 600;")
        d_lay.addWidget(lbl_veh_pic_title)

        self.lbl_vehicle_image = QLabel("Click a row to view vehicle snapshot")
        self.lbl_vehicle_image.setAlignment(Qt.AlignCenter)
        self.lbl_vehicle_image.setWordWrap(True)
        self.lbl_vehicle_image.setMinimumHeight(175)
        self.lbl_vehicle_image.setStyleSheet(
            "background-color: #0B1324; border: 1px solid #334155; border-radius: 6px; color: #94A3B8; padding: 6px;"
        )
        d_lay.addWidget(self.lbl_vehicle_image)

        lbl_plt_pic_title = QLabel("Plate Snapshot:")
        lbl_plt_pic_title.setStyleSheet("color: #E2E8F0; font-weight: 600;")
        d_lay.addWidget(lbl_plt_pic_title)

        self.lbl_plate_image = QLabel("Click a row to view plate snapshot")
        self.lbl_plate_image.setAlignment(Qt.AlignCenter)
        self.lbl_plate_image.setWordWrap(True)
        self.lbl_plate_image.setMinimumHeight(75)
        self.lbl_plate_image.setStyleSheet(
            "background-color: #0B1324; border: 1px solid #334155; border-radius: 6px; color: #94A3B8; padding: 6px;"
        )
        d_lay.addWidget(self.lbl_plate_image)

        self.lbl_all_veh_records = QLabel("All Records for This Vehicle (0):")
        self.lbl_all_veh_records.setStyleSheet("color: #22D3EE; font-weight: 700;")
        d_lay.addWidget(self.lbl_all_veh_records)

        self.vehicle_records_list = QListWidget()
        self.vehicle_records_list.setMaximumHeight(110)
        self.vehicle_records_list.setStyleSheet(
            "background-color: #0B1324; border: 1px solid #334155; border-radius: 6px; color: #F8FAFC;"
        )
        self.vehicle_records_list.currentRowChanged.connect(self._on_vehicle_subrecord_selected)
        d_lay.addWidget(self.vehicle_records_list)

        # Metadata fields matching the table columns
        self.form_layout = QFormLayout()
        self.form_layout.setLabelAlignment(Qt.AlignLeft)
        self.form_layout.setHorizontalSpacing(12)
        self.form_layout.setVerticalSpacing(6)

        self._field_labels: Dict[str, QLabel] = {}
        field_keys = [
            ("record_id", "Record ID"),
            ("detection_date", "Detection Date"),
            ("detection_time", "Detection Time"),
            ("vehicle_id", "Vehicle ID"),
            ("vehicle_category", "Category"),
            ("speed_display", "Speed"),
            ("speed_limit_kmh", "Speed Limit"),
            ("overspeeding_status", "Speed Status"),
            ("plate_number", "Plate Number"),
            ("ocr_confidence", "OCR Confidence"),
            ("detection_confidence", "Detection Conf."),
            ("source_video", "Video Source"),
        ]
        for key, caption in field_keys:
            val_lbl = QLabel("—")
            val_lbl.setWordWrap(True)
            val_lbl.setStyleSheet("color: #F8FAFC; font-weight: 600;")
            self._field_labels[key] = val_lbl
            cap_lbl = QLabel(f"{caption}:")
            cap_lbl.setStyleSheet("color: #94A3B8;")
            self.form_layout.addRow(cap_lbl, val_lbl)

        d_lay.addLayout(self.form_layout)
        d_lay.addStretch(1)

        self.detail_scroll.setWidget(detail_card)
        splitter.addWidget(self.detail_scroll)

        splitter.setStretchFactor(0, 7)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([780, 380])
        layout.addWidget(splitter, stretch=1)

    @staticmethod
    def _set_pixmap_or_text(
        label: QLabel,
        img_path_str: str,
        fallback_text: str,
        max_w: int,
        max_h: int,
    ) -> None:
        if img_path_str:
            p = Path(img_path_str)
            if p.exists() and p.is_file():
                pix = QPixmap(str(p))
                if not pix.isNull():
                    scaled = pix.scaled(max_w, max_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    label.setPixmap(scaled)
                    label.setText("")
                    return
        label.setPixmap(QPixmap())
        label.setText(fallback_text)

    def _resolve_image_path(
        self,
        rec: Dict[str, Any],
        keys: Tuple[str, ...],
        fallback_dirs: Tuple[Path, ...] = (),
        prefix_hint: str = "",
    ) -> Tuple[str, str]:
        checked_paths: List[str] = []
        record_id = str(rec.get("record_id") or "").strip()

        for k in keys:
            raw = str(rec.get(k) or "").strip()
            if not raw:
                continue
            p = Path(raw)
            checked_paths.append(str(p))
            if p.exists() and p.is_file():
                return str(p), ""

            rel = Path.cwd() / raw
            checked_paths.append(str(rel))
            if rel.exists() and rel.is_file():
                return str(rel), ""

            for folder in fallback_dirs:
                candidate = folder / p.name
                checked_paths.append(str(candidate))
                if candidate.exists() and candidate.is_file():
                    return str(candidate), ""

        if record_id:
            for folder in fallback_dirs:
                if folder.exists() and folder.is_dir():
                    pattern = f"{prefix_hint}*{record_id}*.jpg" if prefix_hint else f"*{record_id}*.jpg"
                    for match in folder.glob(pattern):
                        if match.is_file():
                            return str(match), ""

        reason = checked_paths[-1] if checked_paths else "No snapshot saved for this record"
        return "", reason

    def _show_single_record_fields(self, rec: Dict[str, Any]) -> None:
        self.detail_scroll.setVisible(True)
        plate_num = str(rec.get("plate_number") or rec.get("registration_number") or "PENDING")
        self.lbl_plate_banner.setText(f"Plate Number: {plate_num}")

        snap_mgr = getattr(self.record_manager, "snapshots", None)
        veh_dirs = tuple(
            d
            for d in (
                getattr(snap_mgr, "vehicle_dir", None),
                Path.cwd() / "traffic_data" / "snapshots" / "vehicles",
                Path.cwd() / "traffic_data" / "snapshots",
            )
            if isinstance(d, Path)
        )
        plt_dirs = tuple(
            d
            for d in (
                getattr(snap_mgr, "plate_dir", None),
                Path.cwd() / "traffic_data" / "snapshots" / "plates",
                Path.cwd() / "traffic_data" / "snapshots",
            )
            if isinstance(d, Path)
        )

        veh_img, veh_missing = self._resolve_image_path(
            rec,
            ("vehicle_image_path", "vehicle_snapshot", "vehicle_image", "snapshot_path"),
            veh_dirs,
            prefix_hint="veh_",
        )
        plt_img, plt_missing = self._resolve_image_path(
            rec,
            ("plate_image_path", "plate_snapshot", "plate_image"),
            plt_dirs,
            prefix_hint="plate_",
        )

        self._set_pixmap_or_text(
            self.lbl_vehicle_image,
            veh_img,
            f"No vehicle snapshot ({veh_missing})",
            330,
            165,
        )
        self._set_pixmap_or_text(
            self.lbl_plate_image,
            plt_img,
            f"No plate snapshot ({plt_missing})",
            330,
            72,
        )

        for key, lbl in self._field_labels.items():
            raw_val = rec.get(key, "—")
            if key == "speed_limit_kmh" and raw_val not in ("", None, "—"):
                lbl.setText(f"{raw_val} km/h")
            elif key in ("detection_confidence", "ocr_confidence") and isinstance(raw_val, (int, float)):
                pct = raw_val * 100.0 if raw_val <= 1.0 else raw_val
                lbl.setText(f"{pct:.1f}%")
            elif key == "plate_number":
                lbl.setText(plate_num)
            else:
                lbl.setText(str(raw_val if raw_val not in ("", None) else "—"))

    def _show_vehicle_records(self, primary_rec: Optional[Dict[str, Any]]) -> None:
        self.vehicle_records_list.blockSignals(True)
        self.vehicle_records_list.clear()
        self.vehicle_records_list.blockSignals(False)

        if not primary_rec:
            self._current_veh_records = []
            self.lbl_detail_title.setText("Vehicle Details")
            self.lbl_plate_banner.setText("Plate Number: —")
            self.lbl_all_veh_records.setText("All Records for This Vehicle (0):")
            self._set_pixmap_or_text(self.lbl_vehicle_image, "", "Click a row to view vehicle snapshot", 330, 165)
            self._set_pixmap_or_text(self.lbl_plate_image, "", "Click a row to view plate snapshot", 330, 72)
            for lbl in self._field_labels.values():
                lbl.setText("—")
            return

        self.detail_scroll.setVisible(True)
        veh_id = str(primary_rec.get("vehicle_id") or "Vehicle")
        veh_records = list(self._vehicle_records_map.get(veh_id, [primary_rec]))
        if primary_rec not in veh_records:
            veh_records.insert(0, primary_rec)

        self._current_veh_records = veh_records
        self.lbl_detail_title.setText(f"Vehicle Details — {veh_id}")
        self.lbl_all_veh_records.setText(f"All Records for This Vehicle ({len(veh_records)}):")

        selected_idx = 0
        self.vehicle_records_list.blockSignals(True)
        for idx, r in enumerate(veh_records):
            if r.get("record_id") == primary_rec.get("record_id"):
                selected_idx = idx
            plate_txt = r.get("plate_number") or r.get("registration_number") or "PENDING"
            speed_txt = r.get("speed_display") or f"{r.get('speed_kmh', 0.0)} km/h"
            summary = f"{r.get('detection_time', '')} | {speed_txt} | Plate: {plate_txt}"
            self.vehicle_records_list.addItem(QListWidgetItem(summary))
        self.vehicle_records_list.setCurrentRow(selected_idx)
        self.vehicle_records_list.blockSignals(False)

        self._show_single_record_fields(veh_records[selected_idx])

    def _on_vehicle_subrecord_selected(self, idx: int) -> None:
        if 0 <= idx < len(self._current_veh_records):
            self._show_single_record_fields(self._current_veh_records[idx])

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._displayed_rows):
            self._show_vehicle_records(self._displayed_rows[row])

    def _on_selection_changed(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self._displayed_rows):
            self._show_vehicle_records(self._displayed_rows[row])

    def _export_csv(self) -> None:
        if not self._displayed_rows:
            QMessageBox.information(self, "Export CSV", "No records available to export.")
            return
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Export Vehicle Records", "vehicle_records.csv", "CSV Files (*.csv)"
        )
        if not save_path:
            return
        fieldnames = list(self._displayed_rows[0].keys())
        with open(save_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self._displayed_rows)
        QMessageBox.information(self, "Export CSV", f"Exported {len(self._displayed_rows)} records.")

    def refresh_table(self) -> None:
        if not self.record_manager.current_session_id and not self.record_manager.current_source_video:
            rows: List[Dict[str, Any]] = []
        else:
            rows = self.record_manager.get_all_records(
                session_id=self.record_manager.current_session_id,
                source_video=self.record_manager.current_source_video,
            )

        veh_query = self.search_veh_edit.text().strip().lower()
        plate_query = self.search_plate_edit.text().strip().lower()
        cat_filter = self.category_combo.currentText().strip()
        status_filter = self.status_combo.currentText().strip()

        filtered: List[Dict[str, Any]] = []
        for r in rows:
            vid = str(r.get("vehicle_id", "")).lower()
            plate = str(r.get("plate_number") or r.get("registration_number") or "").lower()
            cat = str(r.get("vehicle_category", ""))
            status = str(r.get("overspeeding_status", "Normal"))

            if veh_query and veh_query not in vid:
                continue
            if plate_query and plate_query not in plate:
                continue
            if cat_filter != "All Categories" and cat.lower() != cat_filter.lower():
                continue
            if status_filter != "All Statuses" and status.lower() != status_filter.lower():
                continue
            filtered.append(r)

        ordered = list(reversed(filtered))

        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for rec in ordered:
            vid = str(rec.get("vehicle_id") or "VEH-0")
            grouped.setdefault(vid, []).append(rec)
        self._vehicle_records_map = grouped

        self._displayed_rows = ordered
        self.table.setRowCount(len(ordered))

        for row_idx, rec in enumerate(ordered):
            plate_str = str(rec.get("plate_number") or rec.get("registration_number") or "PENDING")
            speed_str = str(rec.get("speed_display") or f"{rec.get('speed_kmh', 0.0)} km/h")
            limit_val = rec.get("speed_limit_kmh", 60.0)
            limit_str = f"{limit_val} km/h" if limit_val not in ("", None) else "—"
            det_conf = rec.get("detection_confidence", 0.0)
            if isinstance(det_conf, (int, float)):
                pct = det_conf * 100.0 if det_conf <= 1.0 else det_conf
                conf_str = f"{pct:.1f}%"
            else:
                conf_str = str(det_conf)
            status_str = str(rec.get("overspeeding_status", "Normal"))

            values = [
                str(rec.get("record_id", "")),
                str(rec.get("vehicle_id", "")),
                str(rec.get("detection_date", "")),
                str(rec.get("detection_time", "")),
                str(rec.get("vehicle_category", "")),
                plate_str,
                speed_str,
                limit_str,
                conf_str,
                status_str,
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if col_idx == 1:
                    item.setForeground(QColor("#22D3EE"))
                if col_idx == 5 and val not in ("PENDING", "Unreadable Plate"):
                    item.setForeground(QColor("#22D3EE"))
                if col_idx == 9 and val == "Overspeeding":
                    item.setForeground(QColor("#EF4444"))
                self.table.setItem(row_idx, col_idx, item)

        if ordered:
            current_row = self.table.currentRow()
            target_row = current_row if 0 <= current_row < len(ordered) else 0
            self.table.selectRow(target_row)
            self._show_vehicle_records(ordered[target_row])
        else:
            self._show_vehicle_records(None)