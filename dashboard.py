from typing import Any

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def _make_kpi_card(title: str, initial_value: str) -> tuple[QFrame, QLabel]:
    card = QFrame()
    card.setObjectName("Card")
    vbox = QVBoxLayout(card)
    vbox.setContentsMargins(14, 12, 14, 12)
    vbox.setSpacing(4)

    lbl_t = QLabel(title)
    lbl_t.setObjectName("KpiTitle")
    lbl_v = QLabel(initial_value)
    lbl_v.setObjectName("KpiValue")

    vbox.addWidget(lbl_t)
    vbox.addWidget(lbl_v)
    return card, lbl_v


class DashboardScreen(QWidget):
    """Real-time KPI dashboard, vehicle category breakdown, and recent activity table."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)

        header = QLabel("Traffic Operations Dashboard")
        header.setObjectName("SectionTitle")
        root.addWidget(header)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)

        self.card_total, self.val_total = _make_kpi_card("TOTAL TRACKED VEHICLES", "0")
        self.card_overspeed, self.val_overspeed = _make_kpi_card("OVERSPEEDING ALERTS", "0")
        self.card_plates, self.val_plates = _make_kpi_card("RECOGNIZED PLATES", "0")
        self.card_avg_spd, self.val_avg_spd = _make_kpi_card("AVG SPEED", "0.0 km/h")
        self.card_active, self.val_active = _make_kpi_card("ACTIVE TRACKS", "0")
        self.card_density, self.val_density = _make_kpi_card("TRAFFIC DENSITY", "Low")

        kpi_grid.addWidget(self.card_total, 0, 0)
        kpi_grid.addWidget(self.card_overspeed, 0, 1)
        kpi_grid.addWidget(self.card_plates, 0, 2)
        kpi_grid.addWidget(self.card_avg_spd, 1, 0)
        kpi_grid.addWidget(self.card_active, 1, 1)
        kpi_grid.addWidget(self.card_density, 1, 2)
        root.addLayout(kpi_grid)

        # Category breakdown strip
        cat_frame = QFrame()
        cat_frame.setObjectName("Card")
        cat_layout = QHBoxLayout(cat_frame)
        cat_layout.setContentsMargins(14, 10, 14, 10)
        cat_layout.setSpacing(18)
        self.cat_labels: dict[str, QLabel] = {}
        for cat in ("Car", "Motorcycle", "Bus", "Truck", "Bicycle", "Other"):
            lbl = QLabel(f"{cat}: 0")
            lbl.setStyleSheet("font-weight: 700; color: #38BDF8;")
            cat_layout.addWidget(lbl)
            self.cat_labels[cat] = lbl
        cat_layout.addStretch()
        root.addWidget(cat_frame)

        recent_lbl = QLabel("Recent Detected Vehicles")
        recent_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #E2E8F0;")
        root.addWidget(recent_lbl)

        self.recent_table = QTableWidget(0, 6)
        self.recent_table.setHorizontalHeaderLabels(
            ["Vehicle ID", "Category", "Speed", "Plate Number", "Status", "Timestamp"]
        )
        self.recent_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.recent_table.setAlternatingRowColors(True)
        self.recent_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.recent_table.setSelectionBehavior(QTableWidget.SelectRows)
        root.addWidget(self.recent_table, stretch=1)

    def update_stats(self, stats: dict[str, Any]) -> None:
        self.val_total.setText(str(stats.get("total_vehicles", 0)))
        self.val_overspeed.setText(str(stats.get("overspeed_count", 0)))
        self.val_plates.setText(str(stats.get("recognized_plates", 0)))
        self.val_avg_spd.setText(f"{float(stats.get('avg_speed_kmh', 0.0)):.1f} km/h")
        self.val_active.setText(str(stats.get("active_tracks", 0)))
        self.val_density.setText(str(stats.get("density_level", "Low")))

        cats = stats.get("category_counts") or {}
        for cat, lbl in self.cat_labels.items():
            lbl.setText(f"{cat}: {int(cats.get(cat, 0))}")

        recent = stats.get("recent_records") or []
        self.recent_table.setRowCount(len(recent))
        for row_idx, rec in enumerate(recent):
            vals = [
                str(rec.get("vehicle_id", "")),
                str(rec.get("vehicle_category", "")),
                str(rec.get("speed_display", "N/A")),
                str(rec.get("plate_number", "")),
                str(rec.get("overspeeding_status", "Normal")),
                str(rec.get("full_timestamp", "")),
            ]
            for col_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                if col_idx == 4 and text.lower() == "overspeeding":
                    item.setForeground(Qt.red)
                self.recent_table.setItem(row_idx, col_idx, item)