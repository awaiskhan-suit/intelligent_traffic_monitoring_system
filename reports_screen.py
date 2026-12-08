import csv
import json
from pathlib import Path
from typing import Any, Optional

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


SERIES_COLORS = [
    QColor("#38BDF8"),
    QColor("#60A5FA"),
    QColor("#FBBF24"),
    QColor("#A78BFA"),
    QColor("#34D399"),
    QColor("#94A3B8"),
    QColor("#F87171"),
    QColor("#2DD4BF"),
]


class _ReportBarGraph(QWidget):
    """Custom PyQt5 bar graph for report metrics."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(200)
        self._series: list[tuple[str, int]] = []

    def set_series(self, series: list[tuple[str, int]]) -> None:
        self._series = series or []
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        if w < 60 or h < 60:
            return

        painter.setPen(QPen(QColor("#1E2E4A"), 1))
        top_pad = 24.0
        bottom_pad = 30.0
        left_pad = 14.0
        right_pad = 14.0
        chart_h = max(30.0, h - top_pad - bottom_pad)
        chart_w = max(40.0, w - left_pad - right_pad)

        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = top_pad + chart_h * (1.0 - frac)
            painter.drawLine(int(left_pad), int(y), int(w - right_pad), int(y))

        if not self._series:
            return

        max_val = max(max(v for _, v in self._series), 1)
        count = len(self._series)
        slot_w = chart_w / count
        bar_w = max(16.0, min(52.0, slot_w * 0.52))

        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)

        for idx, (name, val) in enumerate(self._series):
            color = SERIES_COLORS[idx % len(SERIES_COLORS)]
            slot_x = left_pad + idx * slot_w
            bar_x = slot_x + (slot_w - bar_w) / 2.0
            ratio = max(0.0, float(val) / float(max_val))
            bar_h = ratio * (chart_h - 14.0) if val > 0 else 2.0
            bar_y = top_pad + chart_h - bar_h

            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 4.0, 4.0)

            painter.setPen(QColor("#F8FAFC"))
            painter.drawText(
                QRectF(slot_x, max(2.0, bar_y - 18.0), slot_w, 16.0),
                Qt.AlignCenter,
                str(val),
            )

            painter.setPen(QColor("#CBD5E1"))
            painter.drawText(
                QRectF(slot_x, top_pad + chart_h + 4.0, slot_w, 22.0),
                Qt.AlignCenter,
                name,
            )


class _ReportPieGraph(QWidget):
    """Custom PyQt5 pie graph for report metrics."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(200)
        self._series: list[tuple[str, int]] = []

    def set_series(self, series: list[tuple[str, int]]) -> None:
        self._series = series or []
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        if w < 80 or h < 80:
            return

        legend_w = min(165.0, w * 0.42)
        avail_w = max(60.0, w - legend_w - 20.0)
        avail_h = max(60.0, h - 24.0)
        diameter = min(avail_w, avail_h)
        pie_x = 12.0 + (avail_w - diameter) / 2.0
        pie_y = 12.0 + (avail_h - diameter) / 2.0
        pie_rect = QRectF(pie_x, pie_y, diameter, diameter)

        non_zero = [(name, val, idx) for idx, (name, val) in enumerate(self._series) if val > 0]
        total = sum(val for _, val, _ in non_zero)

        if total <= 0:
            painter.setPen(QPen(QColor("#334155"), 2))
            painter.setBrush(QColor("#0F172A"))
            painter.drawEllipse(pie_rect)
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(pie_rect, Qt.AlignCenter, "0")
        else:
            start_angle = 90 * 16
            painter.setPen(QPen(QColor("#0F172A"), 1.5))
            for _, val, idx in non_zero:
                span_angle = int(round(-(float(val) / float(total)) * 360.0 * 16.0))
                painter.setBrush(SERIES_COLORS[idx % len(SERIES_COLORS)])
                painter.drawPie(pie_rect, start_angle, span_angle)
                start_angle += span_angle

        font = QFont()
        font.setPointSize(8)
        font.setBold(True)
        painter.setFont(font)

        legend_x = 16.0 + avail_w
        row_h = max(18.0, min(24.0, (h - 16.0) / max(len(self._series), 1)))
        for idx, (name, val) in enumerate(self._series):
            y = 10.0 + idx * row_h
            if y + 14.0 > h:
                break
            color = SERIES_COLORS[idx % len(SERIES_COLORS)]
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(legend_x, y + 3.0, 10.0, 10.0), 2.0, 2.0)

            painter.setPen(QColor("#E2E8F0"))
            pct = f" ({(val / total) * 100:.0f}%)" if total > 0 and val > 0 else ""
            painter.drawText(
                QRectF(legend_x + 15.0, y, legend_w - 15.0, 16.0),
                Qt.AlignVCenter | Qt.AlignLeft,
                f"{name}: {val}{pct}",
            )


class ReportsScreen(QWidget):
    """Report screen displaying data in bar graph, pie graph, and full-width table forms."""

    def __init__(
        self,
        app_config: Any = None,
        record_manager: Any = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.config = app_config
        self.record_manager = record_manager
        self._all_records: list[dict[str, Any]] = []
        self._current_rows: list[dict[str, Any]] = []
        self._latest_stats: dict[str, Any] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(12)

        top_bar = QHBoxLayout()
        header = QLabel("Traffic Reports")
        header.setObjectName("SectionTitle")

        self.scope_combo = QComboBox()
        self.scope_combo.addItems(
            ["All Records", "Today's Records", "Overspeeding", "Recognized Plates"]
        )
        self.scope_combo.currentTextChanged.connect(self._refresh_report_view)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setObjectName("SecondaryBtn")
        self.refresh_btn.clicked.connect(self.refresh_data)

        self.export_csv_btn = QPushButton("Export CSV")
        self.export_csv_btn.setObjectName("SecondaryBtn")
        self.export_csv_btn.clicked.connect(self._export_csv)

        self.export_json_btn = QPushButton("Export JSON")
        self.export_json_btn.setObjectName("SecondaryBtn")
        self.export_json_btn.clicked.connect(self._export_json)

        top_bar.addWidget(header)
        top_bar.addStretch()
        top_bar.addWidget(self.scope_combo)
        top_bar.addWidget(self.refresh_btn)
        top_bar.addWidget(self.export_csv_btn)
        top_bar.addWidget(self.export_json_btn)
        root.addLayout(top_bar)

        graphs_row = QHBoxLayout()
        graphs_row.setSpacing(12)

        bar_card = QFrame()
        bar_card.setObjectName("Card")
        bar_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bar_layout = QVBoxLayout(bar_card)
        bar_layout.setContentsMargins(14, 10, 14, 10)
        bar_layout.setSpacing(6)
        bar_title = QLabel("Bar Graph")
        bar_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #E2E8F0;")
        bar_layout.addWidget(bar_title)
        self.bar_graph = _ReportBarGraph()
        bar_layout.addWidget(self.bar_graph)
        graphs_row.addWidget(bar_card, stretch=3)

        pie_card = QFrame()
        pie_card.setObjectName("Card")
        pie_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        pie_layout = QVBoxLayout(pie_card)
        pie_layout.setContentsMargins(14, 10, 14, 10)
        pie_layout.setSpacing(6)
        pie_title = QLabel("Pie Graph")
        pie_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #E2E8F0;")
        pie_layout.addWidget(pie_title)
        self.pie_graph = _ReportPieGraph()
        pie_layout.addWidget(self.pie_graph)
        graphs_row.addWidget(pie_card, stretch=2)

        root.addLayout(graphs_row)

        table_title = QLabel("Records Table")
        table_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #E2E8F0;")
        root.addWidget(table_title)

        self.report_table = QTableWidget(0, 6)
        self.report_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.report_table.setHorizontalHeaderLabels(
            ["Vehicle ID", "Category", "Speed", "Plate Number", "Status", "Timestamp"]
        )
        self.report_table.setAlternatingRowColors(True)
        self.report_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.report_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.report_table.verticalHeader().setDefaultSectionSize(32)
        self._configure_table_header(self.report_table)
        root.addWidget(self.report_table, stretch=1)

        self.refresh_data()

    @staticmethod
    def _configure_table_header(table: QTableWidget) -> None:
        header = table.horizontalHeader()
        header.setMinimumHeight(36)
        header.setSectionResizeMode(QHeaderView.Stretch)

    def refresh_data(self) -> None:
        if self.record_manager is not None:
            records = self.record_manager.get_all_records()
            stats = self.record_manager.get_dashboard_stats()
            self.set_report_data(records, stats)
        else:
            self._refresh_report_view()

    def set_report_data(
        self, records: list[dict[str, Any]], stats: Optional[dict[str, Any]] = None
    ) -> None:
        self._all_records = list(records or [])
        if stats is not None:
            self._latest_stats = dict(stats)
        self._refresh_report_view()

    def _filtered_by_scope(self) -> list[dict[str, Any]]:
        scope = self.scope_combo.currentText()
        today_date = str(self._latest_stats.get("today_date") or "")

        if scope == "Today's Records" and today_date:
            rows = [r for r in self._all_records if str(r.get("date", "")) == today_date]
        elif scope == "Overspeeding":
            rows = [
                r
                for r in self._all_records
                if str(r.get("overspeeding_status", "")).lower() == "overspeeding"
            ]
        elif scope == "Recognized Plates":
            rows = [
                r
                for r in self._all_records
                if str(r.get("plate_status", "")).lower() == "recognized"
                or str(r.get("plate_number", "")).strip()
                not in ("", "Pending", "Unreadable Plate", "UNREADABLE PLATE", "N/A")
            ]
        else:
            rows = list(self._all_records)

        return list(reversed(rows))

    def _refresh_report_view(self) -> None:
        rows = self._filtered_by_scope()
        self._current_rows = rows

        overspeed_count = sum(
            1 for r in rows if str(r.get("overspeeding_status", "")).lower() == "overspeeding"
        )
        plates_count = sum(
            1
            for r in rows
            if str(r.get("plate_status", "")).lower() == "recognized"
            or str(r.get("plate_number", "")).strip()
            not in ("", "Pending", "Unreadable Plate", "UNREADABLE PLATE", "N/A")
        )

        category_counts: dict[str, int] = {
            "Car": 0,
            "Motorcycle": 0,
            "Bus": 0,
            "Truck": 0,
            "Bicycle": 0,
            "Other": 0,
        }
        for r in rows:
            cat = str(r.get("vehicle_category") or "Other").strip().title()
            if cat in category_counts:
                category_counts[cat] += 1
            else:
                category_counts["Other"] += 1

        series = [
            ("Car", category_counts["Car"]),
            ("Motorcycle", category_counts["Motorcycle"]),
            ("Bus", category_counts["Bus"]),
            ("Truck", category_counts["Truck"]),
            ("Bicycle", category_counts["Bicycle"]),
            ("Other", category_counts["Other"]),
            ("Overspeed", overspeed_count),
            ("Plates", plates_count),
        ]
        self.bar_graph.set_series(series)
        self.pie_graph.set_series(series)

        self.report_table.setRowCount(len(rows))
        for row_idx, rec in enumerate(rows):
            plate_val = str(rec.get("plate_number") or "").strip() or "Pending"
            vals = [
                str(rec.get("vehicle_id", "")),
                str(rec.get("vehicle_category", "")),
                str(rec.get("speed_display", "N/A")),
                plate_val,
                str(rec.get("overspeeding_status", "Normal")),
                str(rec.get("full_timestamp", "")),
            ]
            for col_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                item.setToolTip(text)
                if col_idx == 3 and text not in ("", "Pending", "Unreadable Plate"):
                    item.setForeground(Qt.cyan)
                elif col_idx == 4 and text.lower() == "overspeeding":
                    item.setForeground(Qt.red)
                self.report_table.setItem(row_idx, col_idx, item)
        self._configure_table_header(self.report_table)

    def _export_csv(self) -> None:
        if not self._current_rows:
            QMessageBox.information(
                self, "Export Report", "No records available in the selected report scope."
            )
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Traffic Report CSV", "traffic_report.csv", "CSV Files (*.csv)"
        )
        if not file_path:
            return
        headers = [
            "record_id",
            "session_id",
            "date",
            "full_timestamp",
            "vehicle_id",
            "vehicle_category",
            "speed_kmh",
            "speed_display",
            "speed_limit_kmh",
            "overspeeding_status",
            "plate_number",
            "plate_status",
        ]
        with open(Path(file_path), "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self._current_rows)
        QMessageBox.information(
            self, "Export Report", f"Saved {len(self._current_rows)} records to CSV."
        )

    def _export_json(self) -> None:
        if not self._current_rows:
            QMessageBox.information(
                self, "Export Report", "No records available in the selected report scope."
            )
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Traffic Report JSON", "traffic_report.json", "JSON Files (*.json)"
        )
        if not file_path:
            return
        Path(file_path).write_text(
            json.dumps(self._current_rows, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        QMessageBox.information(
            self, "Export Report", f"Saved {len(self._current_rows)} records to JSON."
        )