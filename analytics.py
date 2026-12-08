from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from analytics.chart_manager import TrafficChartCanvas
from analytics.traffic_analytics import TrafficAnalyticsEngine
from storage.record_manager import TrafficRecordManager


class AnalyticsScreen(QWidget):
    """Historical traffic analytics with date-range filtering."""

    def __init__(
        self,
        record_manager: TrafficRecordManager,
        analytics_engine: TrafficAnalyticsEngine,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.record_manager = record_manager
        self.analytics_engine = analytics_engine
        self._build_ui()
        self.refresh_analytics()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(QLabel("Date Range:"))
        self.range_combo = QComboBox()
        self.range_combo.addItems(["All", "Today", "Yesterday", "Last 7 Days", "Last 30 Days"])
        self.range_combo.currentTextChanged.connect(self.refresh_analytics)
        top.addWidget(self.range_combo)

        self.summary_lbl = QLabel("Summary: Not Available")
        self.summary_lbl.setStyleSheet("color: #22D3EE; font-weight: 600;")
        top.addStretch(1)
        top.addWidget(self.summary_lbl)
        lay.addLayout(top)

        row1 = QHBoxLayout()
        self.cat_chart = TrafficChartCanvas(width=5.0, height=3.0)
        self.hourly_chart = TrafficChartCanvas(width=5.0, height=3.0)
        row1.addWidget(self.cat_chart)
        row1.addWidget(self.hourly_chart)
        lay.addLayout(row1)

        row2 = QHBoxLayout()
        self.metrics_chart = TrafficChartCanvas(width=10.0, height=2.8)
        row2.addWidget(self.metrics_chart)
        lay.addLayout(row2)

    def refresh_analytics(self) -> None:
        mode = self.range_combo.currentText()
        filtered = self.analytics_engine.filter_by_range(
            self.record_manager.get_all_records(), range_mode=mode
        )
        summary = self.analytics_engine.compute_summary(filtered)

        avg_sp = summary["avg_speed_kmh"]
        max_sp = summary["max_speed_kmh"]
        self.summary_lbl.setText(
            f"Vehicles: {summary['total_vehicles']} | "
            f"Avg Speed: {f'{avg_sp:.1f} km/h' if avg_sp is not None else 'Not Available'} | "
            f"Max Speed: {f'{max_sp:.1f} km/h' if max_sp is not None else 'Not Available'} | "
            f"Overspeeding: {summary['overspeeding_violations']}"
        )

        self.cat_chart.plot_bar_chart(
            "Vehicle Categories",
            ["Car", "Motorcycle", "Bus", "Truck"],
            [
                summary["total_cars"],
                summary["total_motorcycles"],
                summary["total_buses"],
                summary["total_trucks"],
            ],
            "#3985FF",
        )
        self.hourly_chart.plot_hourly_line(summary["hourly_counts"])
        self.metrics_chart.plot_bar_chart(
            "Key Counts",
            ["Total", "Recognized Plates", "Overspeeding"],
            [
                summary["total_vehicles"],
                summary["recognized_plates"],
                summary["overspeeding_violations"],
            ],
            "#22C55E",
        )