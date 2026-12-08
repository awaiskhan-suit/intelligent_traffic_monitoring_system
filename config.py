import copy
import json
import os
from pathlib import Path
import threading
from typing import Any, Optional

DEFAULT_CONFIG: dict[str, Any] = {
    "app_name": "TRAFFIC AI MONITOR",
    "subtitle": "Intelligent Traffic Monitoring & ANPR System",
    "input_source": "video",
    "video_path": (
        r"C:\Users\Awais Khan\Downloads\PythonProject\assets\videos\road_traffic.mp4"
    ),
    "camera_index": 0,
    "speed_limit_kmh": 60.0,
    "yolo_confidence": 0.45,
    "plate_confidence": 0.35,
    "ocr_confidence": 0.50,
    "max_inference_width": 640,
    "frame_width": 1280,
    "frame_height": 720,
    "target_fps": 25,
    "loop_video": True,
    "theme": "dark",
    "auto_reports": False,
    "plate_formats": [
        r"^[A-Z]{2,3}-\d{2,4}$",
        r"^[A-Z]{2,3}-\d{2}-\d{3,4}$",
        r"^\d{2,4}-[A-Z]{2,3}$",
        r"^[A-Z]{1,3}-\d{3,4}$",
    ],
    "calibration": {
        "calibrated": False,
        "road_distance_meters": 10.0,
        "image_points": [],
        "world_points": [],
    },
    "density_thresholds": {
        "low_max": 5,
        "medium_max": 15,
    },
}


class AppConfig:
    """Manages application directories and thread-safe persistent JSON configuration."""

    def __init__(self, base_dir: Optional[Path | str] = None) -> None:
        self._lock = threading.RLock()
        self.base_dir: Path = (
            Path(base_dir).resolve() if base_dir is not None else Path(__file__).resolve().parent
        )

        # AI Models
        self.models_dir: Path = self.base_dir / "models"
        self.vehicle_model_path: Path = self.models_dir / "vehicle" / "vehicle_detector.pt"
        self.plate_model_path: Path = self.models_dir / "license_plate" / "plate_detector.pt"

        # Assets
        self.assets_dir: Path = self.base_dir / "assets"
        self.icons_dir: Path = self.assets_dir / "icons"
        self.images_dir: Path = self.assets_dir / "images"
        self.videos_dir: Path = self.assets_dir / "videos"
        self.styles_dir: Path = self.assets_dir / "styles"
        self.qss_path: Path = self.styles_dir / "dark_theme.qss"

        # Persistent application data & snapshots
        self.data_dir: Path = self.base_dir / "traffic_data"
        self.records_dir: Path = self.data_dir / "records"
        self.snapshots_dir: Path = self.data_dir / "snapshots"
        self.vehicle_images_dir: Path = self.data_dir / "vehicle_images"
        self.plate_images_dir: Path = self.data_dir / "number_plate_images"

        # Reports
        self.reports_dir: Path = self.data_dir / "reports"
        self.daily_reports_dir: Path = self.reports_dir / "daily"
        self.weekly_reports_dir: Path = self.reports_dir / "weekly"
        self.monthly_reports_dir: Path = self.reports_dir / "monthly"
        self.exported_reports_dir: Path = self.reports_dir / "exported"

        # Logs and settings
        self.logs_dir: Path = self.data_dir / "logs"
        self.log_file_path: Path = self.logs_dir / "application.log"
        self.config_file_path: Path = self.data_dir / "config.json"

        # Traffic records
        self.traffic_records_json: Path = self.records_dir / "traffic_records.json"
        self.traffic_records_csv: Path = self.records_dir / "traffic_records.csv"
        self.overspeeding_records_json: Path = self.records_dir / "overspeeding_records.json"
        self.plate_records_json: Path = self.records_dir / "plate_records.json"
        self.sessions_json: Path = self.records_dir / "sessions.json"

        self.ensure_directories()
        with self._lock:
            self.settings: dict[str, Any] = self._load_or_create_config()

    def ensure_directories(self) -> None:
        """Create all required application directories."""
        directories = [
            self.models_dir / "vehicle",
            self.models_dir / "license_plate",
            self.icons_dir,
            self.images_dir,
            self.videos_dir,
            self.styles_dir,
            self.records_dir,
            self.snapshots_dir,
            self.vehicle_images_dir,
            self.plate_images_dir,
            self.daily_reports_dir,
            self.weekly_reports_dir,
            self.monthly_reports_dir,
            self.exported_reports_dir,
            self.logs_dir,
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _merge_defaults(loaded: dict[str, Any]) -> dict[str, Any]:
        merged = copy.deepcopy(DEFAULT_CONFIG)
        for key, value in loaded.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key].update(copy.deepcopy(value))
            else:
                merged[key] = copy.deepcopy(value)
        return merged

    def _write_atomic(self, payload: dict[str, Any]) -> bool:
        tmp_path = self.config_file_path.with_suffix(".json.tmp")
        try:
            serialized = json.dumps(payload, indent=2, ensure_ascii=False)
            with open(tmp_path, "w", encoding="utf-8") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.config_file_path)
            return True
        except OSError:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            return False

    def _load_or_create_config(self) -> dict[str, Any]:
        if not self.config_file_path.exists():
            data = copy.deepcopy(DEFAULT_CONFIG)
            self._write_atomic(data)
            return data

        try:
            raw_text = self.config_file_path.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
            if not isinstance(parsed, dict):
                raise ValueError("Invalid config.json structure")
            merged = self._merge_defaults(parsed)
            if merged != parsed:
                self._write_atomic(merged)
            return merged
        except (OSError, ValueError, json.JSONDecodeError):
            corrupt_path = self.config_file_path.with_suffix(".json.corrupt")
            try:
                os.replace(self.config_file_path, corrupt_path)
            except OSError:
                pass
            fallback = copy.deepcopy(DEFAULT_CONFIG)
            self._write_atomic(fallback)
            return fallback

    def save_config(self, new_settings: Optional[dict[str, Any]] = None) -> bool:
        with self._lock:
            if new_settings is not None:
                self.settings = self._merge_defaults(new_settings)
            return self._write_atomic(self.settings)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            val = self.settings.get(key, default)
            return copy.deepcopy(val) if isinstance(val, (dict, list)) else val

    def set(self, key: str, value: Any, persist: bool = True) -> bool:
        with self._lock:
            if isinstance(value, dict) and isinstance(self.settings.get(key), dict):
                updated = copy.deepcopy(self.settings[key])
                updated.update(copy.deepcopy(value))
                self.settings[key] = updated
            else:
                self.settings[key] = copy.deepcopy(value)
            return self._write_atomic(self.settings) if persist else True