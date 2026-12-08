import json
import os
import threading
from pathlib import Path
from typing import Any, List, Dict


class AtomicJsonStorage:
    """Thread-safe atomic JSON storage with corruption recovery."""

    def __init__(self, file_path: Path, default_data: Any) -> None:
        self.file_path = file_path
        self.default_data = default_data
        self._lock = threading.RLock()
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self.write(default_data)

    def read(self) -> Any:
        """Read and return JSON content; recovers safely if file is missing or corrupted."""
        with self._lock:
            if not self.file_path.exists():
                self.write(self.default_data)
                return json.loads(json.dumps(self.default_data))

            try:
                content = self.file_path.read_text(encoding="utf-8").strip()
                if not content:
                    self.write(self.default_data)
                    return json.loads(json.dumps(self.default_data))
                return json.loads(content)
            except Exception:
                corrupt_file = self.file_path.with_name(f"{self.file_path.name}.corrupt")
                try:
                    os.replace(self.file_path, corrupt_file)
                except OSError:
                    pass
                fallback = json.loads(json.dumps(self.default_data))
                self.write(fallback)
                return fallback

    def write(self, data: Any) -> bool:
        """Write JSON atomically via temporary file + fsync + os.replace."""
        with self._lock:
            tmp_path = self.file_path.with_name(f"{self.file_path.name}.tmp")
            try:
                self.file_path.parent.mkdir(parents=True, exist_ok=True)
                serialized = json.dumps(data, indent=2, ensure_ascii=False)
                with open(tmp_path, "w", encoding="utf-8") as handle:
                    handle.write(serialized)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp_path, self.file_path)
                return True
            except OSError:
                if tmp_path.exists():
                    try:
                        tmp_path.unlink()
                    except OSError:
                        pass
                return False

    def append_unique_by_key(self, record: Dict[str, Any], id_key: str = "record_id") -> bool:
        """Append record only if id_key does not already exist in a list store."""
        with self._lock:
            items: List[Dict[str, Any]] = self.read()
            if not isinstance(items, list):
                items = []
            rec_id = record.get(id_key)
            if rec_id and any(item.get(id_key) == rec_id for item in items):
                return False
            items.append(record)
            return self.write(items)