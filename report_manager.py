import csv
import json
from pathlib import Path
from typing import Any, Dict, List

from config import AppConfig
from utils.datetime_utils import format_report_timestamp


class ReportManager:
    """Generates local CSV, JSON, and PDF reports with 12-hour AM/PM timestamps."""

    def __init__(self, app_config: AppConfig) -> None:
        self.config = app_config

    def _build_summary(self, records: List[Dict[str, Any]], report_type: str) -> Dict[str, Any]:
        speeds = [r["speed_kmh"] for r in records if isinstance(r.get("speed_kmh"), (int, float))]
        overspeed_count = sum(1 for r in records if r.get("overspeeding_status") == "Overspeeding")
        recognized_plates = sum(1 for r in records if r.get("plate_status") == "Recognized")

        categories: Dict[str, int] = {}
        for r in records:
            cat = r.get("vehicle_category", "Unknown")
            categories[cat] = categories.get(cat, 0) + 1

        return {
            "report_title": report_type,
            "generated_at": format_report_timestamp(),
            "total_records": len(records),
            "recognized_plates": recognized_plates,
            "overspeeding_violations": overspeed_count,
            "average_speed_kmh": round(sum(speeds) / len(speeds), 1) if speeds else None,
            "max_speed_kmh": round(max(speeds), 1) if speeds else None,
            "category_breakdown": categories,
        }

    def export_json(self, records: List[Dict[str, Any]], report_type: str, target_dir: Path) -> Path:
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = report_type.lower().replace(" ", "_")
        out_file = target_dir / f"{safe_name}_report.json"
        payload = {
            "summary": self._build_summary(records, report_type),
            "records": records,
        }
        out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return out_file

    def export_csv(self, records: List[Dict[str, Any]], report_type: str, target_dir: Path) -> Path:
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = report_type.lower().replace(" ", "_")
        out_file = target_dir / f"{safe_name}_report.csv"
        fieldnames = [
            "record_id",
            "vehicle_id",
            "detection_date",
            "detection_time",
            "vehicle_category",
            "plate_number",
            "speed_display",
            "speed_limit_kmh",
            "detection_confidence",
            "ocr_confidence",
            "plate_status",
            "overspeeding_status",
        ]
        with open(out_file, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for rec in records:
                writer.writerow({k: rec.get(k, "") for k in fieldnames})
        return out_file

    def export_pdf(self, records: List[Dict[str, Any]], report_type: str, target_dir: Path) -> Path:
        """Generate a clean multi-line PDF report using PyQt5 QPdfWriter/QPainter locally."""
        from PyQt5.QtCore import QMarginsF
        from PyQt5.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter

        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = report_type.lower().replace(" ", "_")
        out_file = target_dir / f"{safe_name}_report.pdf"

        writer = QPdfWriter(str(out_file))
        writer.setPageSize(QPageSize(QPageSize.A4))
        writer.setPageLayout(
            QPageLayout(
                QPageSize(QPageSize.A4),
                QPageLayout.Portrait,
                QMarginsF(15, 15, 15, 15),
            )
        )

        painter = QPainter(writer)
        summary = self._build_summary(records, report_type)
        y = 200
        line_step = 240

        lines = [
            f"TRAFFIC AI MONITOR - {report_type.upper()}",
            f"Generated: {summary['generated_at']}",
            f"Total Records: {summary['total_records']} | Recognized Plates: {summary['recognized_plates']} | Overspeeding: {summary['overspeeding_violations']}",
            f"Avg Speed: {summary['average_speed_kmh'] if summary['average_speed_kmh'] is not None else 'Not Available'} | Max Speed: {summary['max_speed_kmh'] if summary['max_speed_kmh'] is not None else 'Not Available'}",
            "-" * 90,
        ]
        for line in lines:
            painter.drawText(100, y, line)
            y += line_step

        for rec in records[:60]:
            if y > writer.height() - 300:
                writer.newPage()
                y = 200
            row_txt = (
                f"{rec.get('full_timestamp', '')} | {rec.get('vehicle_id', '')} | "
                f"{rec.get('vehicle_category', '')} | Plate: {rec.get('plate_number', '')} | "
                f"Speed: {rec.get('speed_display', '')} | {rec.get('overspeeding_status', '')}"
            )
            painter.drawText(100, y, row_txt)
            y += line_step

        painter.end()
        return out_file


