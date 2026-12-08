from pathlib import Path
import sys
import cv2

from config import AppConfig
from storage.record_manager import TrafficRecordManager
from utils.image_utils import crop_region
from vision.plate_detector import PlateDetector
from vision.plate_recognizer import PlateRecognizer
from vision.speed_estimator import SpeedEstimator
from vision.vehicle_detector import VehicleDetector
from vision.vehicle_tracker import VehicleTrackManager


def run_video_speed_and_anpr(video_path_str: str) -> None:
    app_config = AppConfig()
    record_manager = TrafficRecordManager(app_config)

    vehicle_detector = VehicleDetector(
        model_path=app_config.vehicle_model_path,
        confidence_threshold=float(app_config.get("yolo_confidence", 0.40)),
    )
    plate_detector = PlateDetector(
        model_path=app_config.plate_model_path,
        confidence_threshold=0.35,
    )
    plate_recognizer = PlateRecognizer(
        confidence_threshold=float(app_config.get("ocr_confidence", 0.45)),
        plate_formats=app_config.get("plate_formats", []),
    )
    speed_estimator = SpeedEstimator(app_config.get("calibration", {}))
    speed_limit_kmh = float(app_config.get("speed_limit_kmh", 60.0))

    if not vehicle_detector.is_loaded:
        print(f"ERROR: {vehicle_detector.load_error}")
        return
    if not speed_estimator.is_calibrated:
        print(
            "WARNING: Homography calibration is not enabled yet. "
            "Set calibration.calibrated = True with 4 image_points and 4 world_points "
            "in config.py or Settings -> Save Configuration to get km/h speeds."
        )

    video_path = Path(video_path_str)
    if not video_path.exists():
        print(f"ERROR: Video file not found: {video_path}")
        return

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"ERROR: Could not open video file: {video_path}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 1.0:
        fps = float(app_config.get("target_fps", 25))

    tracker = VehicleTrackManager()
    session_id = record_manager.create_session(camera_index=-1)
    frame_idx = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            frame_idx += 1
            timestamp_sec = frame_idx / fps

            detections = vehicle_detector.track_vehicles(frame)
            active_tracks = tracker.update(detections, timestamp_sec)

            for state in active_tracks:
                state.estimated_speed_kmh = speed_estimator.estimate_speed_kmh(state.trajectory)
                vehicle_crop = crop_region(frame, state.bbox, pad_ratio=0.05)
                plate_crop = None

                if vehicle_crop is not None and state.ocr_attempts < 4 and plate_detector.is_loaded:
                    state.ocr_attempts += 1
                    plate_dets = plate_detector.detect_plates(vehicle_crop)
                    if plate_dets:
                        best_plate = max(plate_dets, key=lambda p: p["confidence"])
                        plate_crop = crop_region(vehicle_crop, best_plate["bbox"], pad_ratio=0.08)
                        if plate_crop is not None and plate_recognizer.is_ready:
                            p_text, p_conf, p_status = plate_recognizer.recognize_plate(plate_crop)
                            if p_status == "Recognized" or state.plate_status != "Recognized":
                                state.plate_text = p_text
                                state.ocr_confidence = p_conf
                                state.plate_status = p_status

                if len(state.trajectory) >= 3 and not state.event_saved:
                    saved = record_manager.save_vehicle_event(
                        session_id=session_id,
                        vehicle_id=state.vehicle_code,
                        vehicle_category=state.category,
                        detection_confidence=state.confidence,
                        speed_kmh=state.estimated_speed_kmh,
                        speed_limit_kmh=speed_limit_kmh,
                        plate_number=state.plate_text,
                        ocr_confidence=state.ocr_confidence,
                        plate_status=state.plate_status,
                        vehicle_image=vehicle_crop,
                        plate_image=plate_crop,
                    )
                    if saved is not None:
                        state.event_saved = True
                        print(
                            f"Saved {saved['record_id']} | {saved['vehicle_id']} | "
                            f"{saved['vehicle_category']} | Speed: {saved.get('speed_display', saved.get('speed_kmh'))} | "
                            f"Status: {saved.get('overspeeding_status')} | Plate: {saved['plate_number']}"
                        )
    finally:
        cap.release()
        record_manager.end_session(session_id)


if __name__ == "__main__":
    default_video = r"C:\Users\Awais Khan\Downloads\PythonProject\assets\videos\road_traffic.mp4"
    target = sys.argv[1] if len(sys.argv) > 1 else default_video
    run_video_speed_and_anpr(target)
