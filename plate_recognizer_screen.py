from pathlib import Path
from typing import Any, Optional

import cv2
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vision.plate_detector import PlateDetector
from vision.plate_recognizer import PlateRecognizer


class PlateRecognizerScreen(QWidget):
    """Displays recognized license plates from tracked vehicles and supports standalone image OCR testing."""

    def __init__(
        self,
        plate_detector: Optional[PlateDetector] = None,
        plate_recognizer: Optional[PlateRecognizer] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.plate_detector = plate_detector
        self.plate_recognizer = plate_recognizer
        self._plate_records: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        top_bar = QHBoxLayout()
        title = QLabel("License Plate Recognizer (ANPR)")
        title.setObjectName("SectionTitle")

        self.test_img_btn = QPushButton("Test Plate Image")
        self.test_img_btn.setObjectName("SecondaryBtn")
        self.test_img_btn.clicked.connect(self._test_image_file)

        self.test_result_lbl = QLabel("Standalone OCR: Idle")
        self.test_result_lbl.setStyleSheet("color: #38BDF8; font-weight: 700;")

        top_bar.addWidget(title)
        top_bar.addStretch()
        top_bar.addWidget(self.test_result_lbl)
        top_bar.addWidget(self.test_img_btn)
        root.addLayout(top_bar)

        body = QHBoxLayout()
        body.setSpacing(14)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            [
                "Vehicle ID",
                "Category",
                "Plate Number",
                "OCR Conf.",
                "Status",
                "Timestamp",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.itemSelectionChanged.connect(self._on_select_plate)
        body.addWidget(self.table, stretch=3)

        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_card.setMinimumWidth(280)
        preview_card.setMaximumWidth(340)
        p_layout = QVBoxLayout(preview_card)
        p_layout.setContentsMargins(14, 14, 14, 14)
        p_layout.setSpacing(10)

        p_layout.addWidget(QLabel("Plate Crop Preview"))
        self.preview_img = QLabel("No Plate Selected")
        self.preview_img.setAlignment(Qt.AlignCenter)
        self.preview_img.setFixedHeight(120)
        self.preview_img.setStyleSheet(
            "background-color: #0F172A; border: 1px solid #1E293B; border-radius: 8px; color: #64748B;"
        )
        p_layout.addWidget(self.preview_img)

        self.selected_plate_lbl = QLabel("Plate: -")
        self.selected_plate_lbl.setStyleSheet("font-size: 16px; font-weight: 800; color: #38BDF8;")
        self.selected_meta_lbl = QLabel("Vehicle: - | Status: -")
        self.selected_meta_lbl.setStyleSheet("color: #CBD5E1;")

        p_layout.addWidget(self.selected_plate_lbl)
        p_layout.addWidget(self.selected_meta_lbl)
        p_layout.addStretch()
        body.addWidget(preview_card, stretch=2)
        root.addLayout(body, stretch=1)

    def set_plate_records(self, records: list[dict[str, Any]]) -> None:
        self._plate_records = list(reversed(records or []))
        self.table.setRowCount(len(self._plate_records))
        for r_idx, rec in enumerate(self._plate_records):
            conf_val = rec.get("ocr_confidence")
            conf_str = f"{float(conf_val):.1f}%" if conf_val is not None else "N/A"
            vals = [
                str(rec.get("vehicle_id", "")),
                str(rec.get("vehicle_category", "")),
                str(rec.get("plate_number", "")),
                conf_str,
                str(rec.get("plate_status", "")),
                str(rec.get("full_timestamp", "")),
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                if c_idx == 2:
                    item.setForeground(Qt.cyan)
                self.table.setItem(r_idx, c_idx, item)

        if self._plate_records and self.table.currentRow() < 0:
            self.table.selectRow(0)

    def _on_select_plate(self) -> None:
        row = self.table.currentRow()
        if not (0 <= row < len(self._plate_records)):
            return
        rec = self._plate_records[row]
        self.selected_plate_lbl.setText(f"Plate: {rec.get('plate_number', '-')}")
        self.selected_meta_lbl.setText(
            f"Vehicle: {rec.get('vehicle_id', '-')} ({rec.get('vehicle_category', '-')}) | "
            f"Status: {rec.get('plate_status', '-')}"
        )
        img_path = rec.get("plate_image_path") or rec.get("vehicle_image_path")
        if img_path and Path(img_path).exists():
            pix = QPixmap(str(img_path)).scaled(
                max(150, self.preview_img.width() - 12),
                max(70, self.preview_img.height() - 12),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            if not pix.isNull():
                self.preview_img.setPixmap(pix)
                return
        self.preview_img.setPixmap(QPixmap())
        self.preview_img.setText("No Image Available")

    def _test_image_file(self) -> None:
        if self.plate_recognizer is None or not self.plate_recognizer.is_ready:
            self.test_result_lbl.setText("Standalone OCR: Reader not ready")
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Vehicle or Plate Image",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp);;All Files (*)",
        )
        if not path:
            return
        img = cv2.imread(path)
        if img is None or img.size == 0:
            self.test_result_lbl.setText("Standalone OCR: Failed to read image")
            return

        crop = img
        if self.plate_detector is not None and self.plate_detector.is_loaded:
            dets = self.plate_detector.detect_plates(img)
            if dets:
                best = max(dets, key=lambda d: float(d.get("confidence", 0.0)))
                x1, y1, x2, y2 = best["bbox"]
                if x2 > x1 and y2 > y1:
                    crop = img[y1:y2, x1:x2]

        text, conf, status = self.plate_recognizer.recognize_plate(crop)
        conf_str = f"{conf:.1f}%" if conf is not None else "N/A"
        self.test_result_lbl.setText(f"OCR: {text} ({conf_str}, {status})")
        pix = QPixmap(path).scaled(
            max(150, self.preview_img.width() - 12),
            max(70, self.preview_img.height() - 12),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        if not pix.isNull():
            self.preview_img.setPixmap(pix)