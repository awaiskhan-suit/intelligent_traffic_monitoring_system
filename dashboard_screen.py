from typing import Any, Optional

from PyQt5.QtCore import QDateTime, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def _make_kpi_card(
    title: str,
    initial_value: str,
    accent_hex: str = "#38BDF8",
    sub_text: str = "",
) -> tuple[QFrame, QLabel]:
    card = QFrame()
    card.setObjectName("DashKpiCard")
    card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    card.setStyleSheet(
        f"""
        QFrame#DashKpiCard {{
            background-color: #10182B;
            border: 1px solid #1E2E4A;
            border-top: 3px solid {accent_hex};
            border-radius: 12px;
        }}
        QFrame#DashKpiCard:hover {{
            border-color: {accent_hex};
            background-color: #142038;
        }}
        """
    )

    vbox = QVBoxLayout(card)
    vbox.setContentsMargins(16, 14, 16, 14)
    vbox.setSpacing(6)

    lbl_t = QLabel(title.upper())
    lbl_t.setStyleSheet(
        f"color: {accent_hex}; font-size: 11px; font-weight: 800; letter-spacing: 0.8px;"
    )

    lbl_v = QLabel(initial_value)
    lbl_v.setStyleSheet("color: #F8FAFC; font-size: 24px; font-weight: 800;")

    vbox.addWidget(lbl_t)
    vbox.addWidget(lbl_v)

    if sub_text:
        lbl_s = QLabel(sub_text)
        lbl_s.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 600;")
        vbox.addWidget(lbl_s)

    return card, lbl_v


class _TrafficBarGraph(QWidget):
    """Custom PyQt5 bar graph rendering vehicle categories and traffic summary counts."""

    BAR_COLORS = [
        QColor("#38BDF8"),
        QColor("#60A5FA"),
        QColor("#FBBF24"),
        QColor("#A78BFA"),
        QColor("#34D399"),
        QColor("#94A3B8"),
        QColor("#F87171"),
        QColor("#2DD4BF"),
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(200)
        self._series: list[tuple[str, int]] = [
            ("Car", 0),
            ("Motorcycle", 0),
            ("Bus", 0),
            ("Truck", 0),
            ("Bicycle", 0),
            ("Other", 0),
            ("Overspeed", 0),
            ("Plates", 0),
        ]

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
        bar_w = max(16.0, min(56.0, slot_w * 0.52))

        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)

        for idx, (name, val) in enumerate(self._series):
            color = self.BAR_COLORS[idx % len(self.BAR_COLORS)]
            slot_x = left_pad + idx * slot_w
            bar_x = slot_x + (slot_w - bar_w) / 2.0
            ratio = max(0.0, float(val) / float(max_val))
            bar_h = ratio * (chart_h - 14.0) if val > 0 else 2.0
            bar_y = top_pad + chart_h - bar_h

            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 5.0, 5.0)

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


class DashboardScreen(QWidget):
    """Scrollable real-time dashboard with styled system banner, live date & time, KPIs, bar graph, and full-width table."""

    CATEGORY_COLORS = {
        "Car": "#38BDF8",
        "Motorcycle": "#60A5FA",
        "Bus": "#FBBF24",
        "Truck": "#A78BFA",
        "Bicycle": "#34D399",
        "Other": "#94A3B8",
    }

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._server_date_str: str = ""

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet(
            """
            QScrollArea {
                background-color: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #0B1220;
                width: 10px;
                margin: 4px 2px 4px 2px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background-color: #253A5E;
                min-height: 28px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #38BDF8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            """
        )

        content_widget = QWidget()
        content_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        content_widget.setStyleSheet("background-color: transparent;")
        root = QVBoxLayout(content_widget)
        root.setContentsMargins(16, 14, 16, 18)
        root.setSpacing(12)

        # Styled System Banner
        banner = QFrame()
        banner.setObjectName("DashBanner")
        banner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        banner.setStyleSheet(
            """
            QFrame#DashBanner {
                background-color: #10182B;
                border: 1px solid #223556;
                border-left: 5px solid #38BDF8;
                border-radius: 14px;
            }
            """
        )
        banner_layout = QHBoxLayout(banner)
        banner_layout.setContentsMargins(18, 14, 18, 14)
        banner_layout.setSpacing(14)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(5)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)

        self.brand_title_lbl = QLabel("TRAFFIC AI MONITOR")
        self.brand_title_lbl.setStyleSheet(
            "color: #38BDF8; font-size: 22px; font-weight: 900; letter-spacing: 1.2px;"
        )

        self.live_pill_lbl = QLabel("● ACTIVE")
        self.live_pill_lbl.setStyleSheet(
            "color: #4ADE80; background-color: rgba(74, 222, 128, 0.14); "
            "border: 1px solid rgba(74, 222, 128, 0.4); border-radius: 7px; "
            "padding: 3px 9px; font-size: 11px; font-weight: 800;"
        )

        title_row.addWidget(self.brand_title_lbl)
        title_row.addWidget(self.live_pill_lbl)
        title_row.addStretch()

        self.subtitle_lbl = QLabel("INTELLIGENT TRAFFIC MONITORING SYSTEM")
        self.subtitle_lbl.setStyleSheet(
            "color: #22D3EE; background-color: rgba(34, 211, 238, 0.08); "
            "border: 1px solid rgba(34, 211, 238, 0.25); border-radius: 6px; "
            "padding: 4px 10px; font-size: 12px; font-weight: 800; letter-spacing: 1px;"
        )

        brand_box.addLayout(title_row)
        brand_box.addWidget(self.subtitle_lbl, alignment=Qt.AlignLeft)

        dt_card = QFrame()
        dt_card.setStyleSheet(
            """
            QFrame {
                background-color: #0B1220;
                border: 1px solid #243656;
                border-radius: 10px;
            }
            """
        )
        dt_layout = QVBoxLayout(dt_card)
        dt_layout.setContentsMargins(14, 10, 14, 10)
        dt_layout.setSpacing(3)

        self.date_lbl = QLabel("")
        self.date_lbl.setAlignment(Qt.AlignRight)
        self.date_lbl.setStyleSheet("color: #FBBF24; font-size: 12px; font-weight: 800;")

        self.time_lbl = QLabel("")
        self.time_lbl.setAlignment(Qt.AlignRight)
        self.time_lbl.setStyleSheet("color: #34D399; font-size: 16px; font-weight: 900;")

        dt_layout.addWidget(self.date_lbl)
        dt_layout.addWidget(self.time_lbl)

        banner_layout.addLayout(brand_box, stretch=1)
        banner_layout.addWidget(dt_card)
        root.addWidget(banner)

        # KPI Cards Grid
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)

        self.card_today, self.val_today = _make_kpi_card(
            "Today's Records", "0", accent_hex="#38BDF8", sub_text="Logged today"
        )
        self.card_total, self.val_total = _make_kpi_card(
            "Total Tracked Vehicles", "0", accent_hex="#60A5FA", sub_text="Cumulative detections"
        )
        self.card_overspeed, self.val_overspeed = _make_kpi_card(
            "Overspeeding Alerts", "0", accent_hex="#F87171", sub_text="Speed limit violations"
        )
        self.card_plates, self.val_plates = _make_kpi_card(
            "Recognized Plates", "0", accent_hex="#2DD4BF", sub_text="OCR plate matches"
        )
        self.card_avg_spd, self.val_avg_spd = _make_kpi_card(
            "Avg Speed", "0.0 km/h", accent_hex="#FBBF24", sub_text="Mean vehicle velocity"
        )
        self.card_active, self.val_active = _make_kpi_card(
            "Active Tracks", "0", accent_hex="#4ADE80", sub_text="Live tracked targets"
        )

        kpi_grid.addWidget(self.card_today, 0, 0)
        kpi_grid.addWidget(self.card_total, 0, 1)
        kpi_grid.addWidget(self.card_overspeed, 0, 2)
        kpi_grid.addWidget(self.card_plates, 1, 0)
        kpi_grid.addWidget(self.card_avg_spd, 1, 1)
        kpi_grid.addWidget(self.card_active, 1, 2)
        root.addLayout(kpi_grid)

        # Category & Traffic Bar Graph Card
        graph_card = QFrame()
        graph_card.setObjectName("DashGraphCard")
        graph_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        graph_card.setStyleSheet(
            """
            QFrame#DashGraphCard {
                background-color: #10182B;
                border: 1px solid #1E2E4A;
                border-radius: 12px;
            }
            """
        )
        graph_layout = QVBoxLayout(graph_card)
        graph_layout.setContentsMargins(16, 12, 16, 12)
        graph_layout.setSpacing(8)

        graph_header = QHBoxLayout()
        graph_title = QLabel("VEHICLE CATEGORY & TRAFFIC OVERVIEW")
        graph_title.setStyleSheet(
            "font-size: 13px; font-weight: 800; color: #38BDF8; letter-spacing: 0.6px;"
        )
        self.density_lbl = QLabel("Density: Low")
        self.density_lbl.setStyleSheet(
            "font-weight: 800; color: #4ADE80; background-color: rgba(74, 222, 128, 0.12); "
            "padding: 3px 10px; border-radius: 6px;"
        )
        graph_header.addWidget(graph_title)
        graph_header.addStretch()
        graph_header.addWidget(self.density_lbl)
        graph_layout.addLayout(graph_header)

        self.bar_graph = _TrafficBarGraph()
        graph_layout.addWidget(self.bar_graph)

        cat_layout = QHBoxLayout()
        cat_layout.setSpacing(10)
        self.cat_labels: dict[str, QLabel] = {}
        for cat, hex_col in self.CATEGORY_COLORS.items():
            lbl = QLabel(f"{cat}: 0")
            lbl.setStyleSheet(
                f"font-weight: 700; font-size: 12px; color: {hex_col}; "
                f"background-color: #0B1220; border: 1px solid #1E2E4A; "
                f"border-radius: 6px; padding: 4px 10px;"
            )
            cat_layout.addWidget(lbl)
            self.cat_labels[cat] = lbl
        cat_layout.addStretch()
        graph_layout.addLayout(cat_layout)
        root.addWidget(graph_card)

        # Today's Vehicle Records Table (Full Width)
        today_header = QHBoxLayout()
        today_lbl = QLabel("TODAY'S VEHICLE RECORDS")
        today_lbl.setStyleSheet(
            "font-size: 13px; font-weight: 800; color: #22D3EE; letter-spacing: 0.6px;"
        )
        self.today_count_lbl = QLabel("0 records today")
        self.today_count_lbl.setStyleSheet("color: #94A3B8; font-weight: 700;")
        today_header.addWidget(today_lbl)
        today_header.addStretch()
        today_header.addWidget(self.today_count_lbl)
        root.addLayout(today_header)

        self.today_table = QTableWidget(0, 6)
        self.today_table.setMinimumHeight(340)
        self.today_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.today_table.setHorizontalHeaderLabels(
            ["Vehicle ID", "Category", "Speed", "Plate Number", "Status", "Timestamp"]
        )
        self.today_table.setAlternatingRowColors(True)
        self.today_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.today_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.today_table.verticalHeader().setDefaultSectionSize(32)
        self.today_table.setStyleSheet(
            """
            QTableWidget {
                background-color: #10182B;
                alternate-background-color: #152038;
                color: #F8FAFC;
                gridline-color: #1E2E4A;
                border: 1px solid #1E2E4A;
                border-radius: 10px;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #0B1220;
                color: #38BDF8;
                font-weight: 800;
                border: none;
                border-bottom: 2px solid #1E2E4A;
                padding: 6px;
            }
            """
        )
        self._configure_table_headers(self.today_table)
        root.addWidget(self.today_table, stretch=1)

        self.scroll_area.setWidget(content_widget)
        outer_layout.addWidget(self.scroll_area)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

    def _update_clock(self) -> None:
        now = QDateTime.currentDateTime()
        display_date = self._server_date_str or now.toString("ddd, MMM dd, yyyy")
        self.date_lbl.setText(f"DATE: {display_date}")
        self.time_lbl.setText(f"TIME: {now.toString('hh:mm:ss AP')}")

    @staticmethod
    def _configure_table_headers(table: QTableWidget) -> None:
        header = table.horizontalHeader()
        header.setMinimumHeight(36)
        header.setSectionResizeMode(QHeaderView.Stretch)

    @classmethod
    def _populate_table(cls, table: QTableWidget, records: list[dict[str, Any]]) -> None:
        table.setRowCount(len(records))
        for row_idx, rec in enumerate(records):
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
                if col_idx == 0:
                    item.setForeground(QColor("#38BDF8"))
                elif col_idx == 1:
                    item.setForeground(QColor("#E2E8F0"))
                elif col_idx == 2:
                    item.setForeground(QColor("#FBBF24"))
                elif col_idx == 3 and text not in ("", "Pending", "Unreadable Plate"):
                    item.setForeground(QColor("#22D3EE"))
                elif col_idx == 4 and text.lower() == "overspeeding":
                    item.setForeground(QColor("#F87171"))
                elif col_idx == 4:
                    item.setForeground(QColor("#4ADE80"))
                table.setItem(row_idx, col_idx, item)
        cls._configure_table_headers(table)

    def update_stats(self, stats: dict[str, Any]) -> None:
        today_date = str(stats.get("today_date", "")).strip()
        if today_date:
            self._server_date_str = today_date
        self._update_clock()

        today_rows = stats.get("today_records") or []
        today_count = max(int(stats.get("today_vehicles", 0)), len(today_rows))
        overspeed_count = int(stats.get("overspeed_count", 0))
        plates_count = int(stats.get("recognized_plates", 0))
        density_level = str(stats.get("density_level", "Low"))

        self.val_today.setText(str(today_count))
        self.today_count_lbl.setText(f"{today_count} records today")

        self.val_total.setText(str(stats.get("total_vehicles", 0)))
        self.val_overspeed.setText(str(overspeed_count))
        self.val_plates.setText(str(plates_count))
        self.val_avg_spd.setText(f"{float(stats.get('avg_speed_kmh', 0.0)):.1f} km/h")
        self.val_active.setText(str(stats.get("active_tracks", 0)))

        density_color = (
            "#4ADE80"
            if density_level.lower() == "low"
            else "#FBBF24"
            if density_level.lower() == "moderate"
            else "#F87171"
        )
        density_bg = (
            "rgba(74, 222, 128, 0.12)"
            if density_level.lower() == "low"
            else "rgba(251, 191, 36, 0.12)"
            if density_level.lower() == "moderate"
            else "rgba(248, 113, 113, 0.12)"
        )
        self.density_lbl.setText(f"Density: {density_level}")
        self.density_lbl.setStyleSheet(
            f"font-weight: 800; color: {density_color}; background-color: {density_bg}; "
            f"padding: 3px 10px; border-radius: 6px;"
        )

        cats = stats.get("category_counts") or {}
        for cat, lbl in self.cat_labels.items():
            lbl.setText(f"{cat}: {int(cats.get(cat, 0))}")

        self.bar_graph.set_series(
            [
                ("Car", int(cats.get("Car", 0))),
                ("Motorcycle", int(cats.get("Motorcycle", 0))),
                ("Bus", int(cats.get("Bus", 0))),
                ("Truck", int(cats.get("Truck", 0))),
                ("Bicycle", int(cats.get("Bicycle", 0))),
                ("Other", int(cats.get("Other", 0))),
                ("Overspeed", overspeed_count),
                ("Plates", plates_count),
            ]
        )

        self._populate_table(self.today_table, today_rows)