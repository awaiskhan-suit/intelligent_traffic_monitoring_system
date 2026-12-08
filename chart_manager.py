from typing import Dict
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


class TrafficChartCanvas(FigureCanvas):
    """Dark-themed Matplotlib canvas for traffic analytics charts."""

    def __init__(self, width: float = 5.0, height: float = 3.0, parent=None) -> None:
        self.figure = Figure(figsize=(width, height), dpi=100)
        self.figure.patch.set_facecolor("#1C2942")
        self.ax = self.figure.add_subplot(111)
        self._style_axes()
        super().__init__(self.figure)
        self.setParent(parent)

    def _style_axes(self) -> None:
        self.ax.set_facecolor("#162239")
        self.ax.tick_params(colors="#B8C7DF", labelsize=8)
        for spine in self.ax.spines.values():
            spine.set_color("#2A3D61")

    def plot_bar_chart(self, title: str, labels: list, values: list, bar_color: str = "#3985FF") -> None:
        self.ax.clear()
        self._style_axes()
        self.ax.set_title(title, color="#FFFFFF", fontsize=10, fontweight="bold")
        if labels and values:
            self.ax.bar(labels, values, color=bar_color)
        else:
            self.ax.text(
                0.5,
                0.5,
                "Not Available",
                color="#B8C7DF",
                ha="center",
                va="center",
                transform=self.ax.transAxes,
            )
        self.figure.tight_layout()
        self.draw()

    def plot_hourly_line(self, hourly_counts: Dict[int, int]) -> None:
        hours = [f"{h:02d}" for h in range(24)]
        counts = [hourly_counts.get(h, 0) for h in range(24)]
        self.ax.clear()
        self._style_axes()
        self.ax.set_title("Hourly Vehicle Activity", color="#FFFFFF", fontsize=10, fontweight="bold")
        self.ax.plot(hours, counts, color="#22D3EE", linewidth=2, marker="o", markersize=3)
        self.ax.tick_params(axis="x", labelsize=7)
        self.figure.tight_layout()
        self.draw()


