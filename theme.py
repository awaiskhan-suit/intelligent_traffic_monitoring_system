from pathlib import Path
from typing import Optional

DARK_THEME_QSS = """
QMainWindow, QWidget {
    background-color: #0B1120;
    color: #E2E8F0;
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    font-size: 13px;
}

QFrame#Sidebar {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
}

QLabel#BrandTitle {
    color: #F8FAFC;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.5px;
}

QLabel#BrandSub {
    color: #94A3B8;
    font-size: 11px;
}

QPushButton#NavBtn {
    text-align: left;
    padding: 11px 14px;
    border: none;
    border-radius: 8px;
    color: #94A3B8;
    background-color: transparent;
    font-weight: 600;
}

QPushButton#NavBtn:hover {
    background-color: #1E293B;
    color: #F8FAFC;
}

QPushButton#NavBtn:checked {
    background-color: #1D4ED8;
    color: #FFFFFF;
}

QFrame#Card, QGroupBox {
    background-color: #111827;
    border: 1px solid #1F2937;
    border-radius: 10px;
}

QGroupBox {
    margin-top: 10px;
    padding-top: 14px;
    font-weight: 600;
    color: #E2E8F0;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}

QLabel#KpiTitle {
    color: #94A3B8;
    font-size: 11px;
    font-weight: 600;
}

QLabel#KpiValue {
    color: #F8FAFC;
    font-size: 22px;
    font-weight: 700;
}

QLabel#SectionTitle {
    color: #F8FAFC;
    font-size: 16px;
    font-weight: 700;
}

QPushButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 7px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #3B82F6;
}

QPushButton:pressed {
    background-color: #1D4ED8;
}

QPushButton:disabled {
    background-color: #334155;
    color: #64748B;
}

QPushButton#DangerBtn {
    background-color: #DC2626;
}

QPushButton#DangerBtn:hover {
    background-color: #EF4444;
}

QPushButton#SecondaryBtn {
    background-color: #1E293B;
    border: 1px solid #334155;
    color: #E2E8F0;
}

QPushButton#SecondaryBtn:hover {
    background-color: #334155;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #0F172A;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #38BDF8;
}

QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #131C31;
    color: #E2E8F0;
    gridline-color: #1E293B;
    border: 1px solid #1F2937;
    border-radius: 8px;
    selection-background-color: #1D4ED8;
    selection-color: #FFFFFF;
}

QHeaderView::section {
    background-color: #1E293B;
    color: #F8FAFC;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #334155;
    font-weight: 700;
}

QTextEdit, QPlainTextEdit {
    background-color: #0F172A;
    color: #E2E8F0;
    border: 1px solid #1F2937;
    border-radius: 8px;
}
"""


def get_theme_qss(qss_path: Optional[Path] = None) -> str:
    if qss_path and qss_path.exists():
        try:
            text = qss_path.read_text(encoding="utf-8").strip()
            if text:
                return text
        except OSError:
            pass
    if qss_path is not None:
        try:
            qss_path.parent.mkdir(parents=True, exist_ok=True)
            qss_path.write_text(DARK_THEME_QSS.strip(), encoding="utf-8")
        except OSError:
            pass
    return DARK_THEME_QSS.strip()