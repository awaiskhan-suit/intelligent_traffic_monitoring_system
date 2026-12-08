from typing import Optional

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, Qt, pyqtProperty
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget


class ColoredNavButton(QPushButton):
    """Animated navigation button with a dedicated color accent and smooth active bar."""

    def __init__(
        self,
        text: str,
        accent_hex: str = "#38BDF8",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(text, parent)
        self.accent_hex = accent_hex
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(44)

        self._accent_progress: float = 0.0
        self._anim = QPropertyAnimation(self, b"accentProgress", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        self.toggled.connect(self._on_toggled)
        self._apply_style(checked=False)

    def getAccentProgress(self) -> float:
        return self._accent_progress

    def setAccentProgress(self, value: float) -> None:
        self._accent_progress = float(value)
        self.update()

    accentProgress = pyqtProperty(float, getAccentProgress, setAccentProgress)

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._accent_progress)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()
        self._apply_style(checked=checked)

    def _apply_style(self, checked: bool) -> None:
        if checked:
            self.setStyleSheet(
                f"""
                QPushButton {{
                    text-align: left;
                    padding: 10px 14px 10px 18px;
                    border-radius: 10px;
                    background-color: #162542;
                    color: {self.accent_hex};
                    border: 1px solid {self.accent_hex};
                    font-size: 13px;
                    font-weight: 800;
                }}
                """
            )
        else:
            self.setStyleSheet(
                f"""
                QPushButton {{
                    text-align: left;
                    padding: 10px 14px 10px 18px;
                    border-radius: 10px;
                    background-color: #0F172A;
                    color: {self.accent_hex};
                    border: 1px solid #1E2E4A;
                    font-size: 13px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: #16233B;
                    color: #F8FAFC;
                    border: 1px solid {self.accent_hex};
                }}
                """
            )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._accent_progress > 0.01:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            bar_h = (self.height() - 14) * self._accent_progress
            y_top = (self.height() - bar_h) / 2.0
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.accent_hex))
            painter.drawRoundedRect(4.0, y_top, 4.0, bar_h, 2.0, 2.0)


class LeftMenuBar(QFrame):
    """Styled left navigation sidebar with colored menu buttons and brand header."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("LeftMenuBar")
        self.setFixedWidth(235)
        self.setStyleSheet(
            """
            QFrame#LeftMenuBar {
                background-color: #0B1220;
                border-right: 1px solid #1E2E4A;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(8)

        brand_title = QLabel("TRAFFIC AI MONITOR")
        brand_title.setStyleSheet(
            "color: #38BDF8; font-size: 15px; font-weight: 900; letter-spacing: 0.8px;"
        )
        brand_sub = QLabel("INTELLIGENT TRAFFIC\nMONITORING SYSTEM")
        brand_sub.setStyleSheet(
            "color: #22D3EE; font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )

        layout.addWidget(brand_title)
        layout.addWidget(brand_sub)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #1E2E4A; margin: 6px 0;")
        layout.addWidget(divider)

        self.buttons: dict[str, ColoredNavButton] = {}
        menu_items = [
            ("dashboard", "Dashboard", "#38BDF8"),
            ("live_monitor", "Live Monitor", "#4ADE80"),
            ("vehicle_records", "Vehicle Records", "#FBBF24"),
            ("reports", "Reports", "#A78BFA"),
            ("settings", "Settings", "#F472B6"),
        ]

        for key, label, color in menu_items:
            btn = ColoredNavButton(label, accent_hex=color, parent=self)
            self.buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch()

        footer_lbl = QLabel("● SYSTEM ONLINE")
        footer_lbl.setStyleSheet(
            "color: #4ADE80; background-color: rgba(74, 222, 128, 0.1); "
            "border: 1px solid rgba(74, 222, 128, 0.3); border-radius: 8px; "
            "padding: 6px 10px; font-size: 11px; font-weight: 800;"
        )
        layout.addWidget(footer_lbl)

    def set_active_key(self, active_key: str) -> None:
        for key, btn in self.buttons.items():
            btn.setChecked(key == active_key)