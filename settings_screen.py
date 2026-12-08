import json
from typing import Any, Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config import AppConfig


class SettingsScreen(QWidget):
    """Edits and persists application thresholds, camera/video settings, and homography calibration."""

    settings_saved = pyqtSignal(dict)

    def __init__(self, app_config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.config = app_config

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Application Settings & Calibration")
        title.setObjectName("SectionTitle")
        self.saved_lbl = QLabel("")
        self.saved_lbl.setStyleSheet("color: #4ADE80; font-weight: 700;")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.saved_lbl)
        root.addLayout(header)

        # Detection & Speed Group
        ai_group = QGroupBox("Detection, Speed Limit & OCR Thresholds")
        ai_form = QFormLayout(ai_group)

        self.speed_limit_spin = QDoubleSpinBox()
        self.speed_limit_spin.setRange(10.0, 250.0)
        self.speed_limit_spin.setSingleStep(5.0)
        self.speed_limit_spin.setSuffix(" km/h")

        self.yolo_conf_spin = QDoubleSpinBox()
        self.yolo_conf_spin.setRange(0.05, 0.99)
        self.yolo_conf_spin.setSingleStep(0.05)

        self.plate_conf_spin = QDoubleSpinBox()
        self.plate_conf_spin.setRange(0.05, 0.99)
        self.plate_conf_spin.setSingleStep(0.05)

        self.ocr_conf_spin = QDoubleSpinBox()
        self.ocr_conf_spin.setRange(0.05, 0.99)
        self.ocr_conf_spin.setSingleStep(0.05)

        self.max_w_spin = QSpinBox()
        self.max_w_spin.setRange(320, 1920)
        self.max_w_spin.setSingleStep(80)

        ai_form.addRow("Speed Limit:", self.speed_limit_spin)
        ai_form.addRow("Vehicle YOLO Confidence:", self.yolo_conf_spin)
        ai_form.addRow("Plate YOLO Confidence:", self.plate_conf_spin)
        ai_form.addRow("OCR Confidence Threshold:", self.ocr_conf_spin)
        ai_form.addRow("Max Inference Width (px):", self.max_w_spin)
        root.addWidget(ai_group)

        # Calibration Group
        cal_group = QGroupBox("Speed Homography Calibration")
        cal_form = QFormLayout(cal_group)

        self.cal_enabled_chk = QCheckBox("Enable Custom 4-Point Homography Calibration")
        self.road_dist_spin = QDoubleSpinBox()
        self.road_dist_spin.setRange(2.0, 100.0)
        self.road_dist_spin.setSingleStep(1.0)
        self.road_dist_spin.setSuffix(" m")

        self.img_pts_edit = QLineEdit()
        self.img_pts_edit.setPlaceholderText("[[x1,y1],[x2,y2],[x3,y3],[x4,y4]]")

        self.world_pts_edit = QLineEdit()
        self.world_pts_edit.setPlaceholderText("[[0,10],[4,10],[4,0],[0,0]]")

        cal_form.addRow(self.cal_enabled_chk)
        cal_form.addRow("Road Segment Length:", self.road_dist_spin)
        cal_form.addRow("Image Points (px):", self.img_pts_edit)
        cal_form.addRow("World Points (m):", self.world_pts_edit)
        root.addWidget(cal_group)

        # Source & Loop Group
        src_group = QGroupBox("Input Source")
        src_form = QFormLayout(src_group)
        self.source_combo = QComboBox()
        self.source_combo.addItems(["video", "webcam"])
        self.loop_chk = QCheckBox("Loop video file when reaching end")
        src_form.addRow("Default Input Source:", self.source_combo)
        src_form.addRow(self.loop_chk)
        root.addWidget(src_group)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.save_btn = QPushButton("Save Configuration")
        self.save_btn.clicked.connect(self._save)
        save_row.addWidget(self.save_btn)
        root.addLayout(save_row)
        root.addStretch()

        self.load_from_config()

    def load_from_config(self) -> None:
        self.speed_limit_spin.setValue(float(self.config.get("speed_limit_kmh", 60.0)))
        self.yolo_conf_spin.setValue(float(self.config.get("yolo_confidence", 0.45)))
        self.plate_conf_spin.setValue(float(self.config.get("plate_confidence", 0.35)))
        self.ocr_conf_spin.setValue(float(self.config.get("ocr_confidence", 0.50)))
        self.max_w_spin.setValue(int(self.config.get("max_inference_width", 640)))
        self.source_combo.setCurrentText(str(self.config.get("input_source", "video")))
        self.loop_chk.setChecked(bool(self.config.get("loop_video", True)))

        cal: dict[str, Any] = self.config.get("calibration", {}) or {}
        self.cal_enabled_chk.setChecked(bool(cal.get("calibrated", False)))
        self.road_dist_spin.setValue(float(cal.get("road_distance_meters", 10.0)))
        self.img_pts_edit.setText(json.dumps(cal.get("image_points") or []))
        self.world_pts_edit.setText(json.dumps(cal.get("world_points") or []))

    def _parse_pts(self, text: str) -> list[list[float]]:
        raw = text.strip()
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
        return []

    def _save(self) -> None:
        cal_cfg = {
            "calibrated": self.cal_enabled_chk.isChecked(),
            "road_distance_meters": float(self.road_dist_spin.value()),
            "image_points": self._parse_pts(self.img_pts_edit.text()),
            "world_points": self._parse_pts(self.world_pts_edit.text()),
        }
        updated = {
            "speed_limit_kmh": float(self.speed_limit_spin.value()),
            "yolo_confidence": float(self.yolo_conf_spin.value()),
            "plate_confidence": float(self.plate_conf_spin.value()),
            "ocr_confidence": float(self.ocr_conf_spin.value()),
            "max_inference_width": int(self.max_w_spin.value()),
            "input_source": self.source_combo.currentText(),
            "loop_video": self.loop_chk.isChecked(),
            "calibration": cal_cfg,
        }
        self.config.save_config(updated)
        self.saved_lbl.setText("Saved")
        self.settings_saved.emit(updated)