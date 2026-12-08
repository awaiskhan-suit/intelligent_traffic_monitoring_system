from pathlib import Path
import cv2
import numpy as np


class SnapshotStorage:
    """Saves vehicle and license plate snapshot images locally."""

    def __init__(self, vehicle_dir: Path, plate_dir: Path) -> None:
        self.vehicle_dir = vehicle_dir
        self.plate_dir = plate_dir
        self.vehicle_dir.mkdir(parents=True, exist_ok=True)
        self.plate_dir.mkdir(parents=True, exist_ok=True)

    def save_vehicle_snapshot(self, image: np.ndarray | None, record_id: str) -> str:
        if image is None or image.size == 0:
            return ""
        filename = f"{record_id}_vehicle.jpg"
        out_path = self.vehicle_dir / filename
        try:
            ok = cv2.imwrite(str(out_path), image, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            return str(out_path) if ok else ""
        except Exception:
            return ""

    def save_plate_snapshot(self, image: np.ndarray | None, record_id: str) -> str:
        if image is None or image.size == 0:
            return ""
        filename = f"{record_id}_plate.jpg"
        out_path = self.plate_dir / filename
        try:
            ok = cv2.imwrite(str(out_path), image, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            return str(out_path) if ok else ""
        except Exception:
            return ""