from datetime import datetime
from pathlib import Path
from typing import Optional
import uuid
import cv2
import numpy as np


class SnapshotManager:
    """Saves cropped vehicle and license-plate images locally under snapshots/."""

    def __init__(self, vehicle_dir: Path, plate_dir: Path) -> None:
        self.vehicle_dir = Path(vehicle_dir)
        self.plate_dir = Path(plate_dir)
        self.vehicle_dir.mkdir(parents=True, exist_ok=True)
        self.plate_dir.mkdir(parents=True, exist_ok=True)

    def _save_image(self, image: np.ndarray | None, folder: Path, prefix: str, tag: str) -> Optional[str]:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_tag = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(tag))
        filename = f"{prefix}_{safe_tag}_{stamp}_{uuid.uuid4().hex[:6]}.jpg"
        out_path = folder / filename
        try:
            ok = cv2.imwrite(str(out_path), image, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            if ok and out_path.exists():
                return str(out_path)
        except Exception:
            return None
        return None

    def save_vehicle_snapshot(self, image: np.ndarray | None, tag: str = "VEH") -> Optional[str]:
        return self._save_image(image, self.vehicle_dir, "veh", tag)

    def save_plate_snapshot(self, image: np.ndarray | None, tag: str = "PLT") -> Optional[str]:
        return self._save_image(image, self.plate_dir, "plt", tag)