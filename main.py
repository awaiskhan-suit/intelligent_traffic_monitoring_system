import faulthandler
import logging
from pathlib import Path
import sys
from typing import Optional

faulthandler.enable(file=sys.stderr, all_threads=True)

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QMessageBox

from config import AppConfig
from storage.record_manager import TrafficRecordManager
from ui.main_window import MainWindow
from ui.splash_screen import SplashScreen
from utils.logger import setup_application_logger


def load_qss(qss_path: Optional[Path | str]) -> str:
    """Load QSS stylesheet text safely if the file exists."""
    if not qss_path:
        return ""
    path = Path(qss_path)
    try:
        if path.exists() and path.is_file():
            return path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Could not load stylesheet: {error}", flush=True)
    return ""


def _flush_logger(logger: logging.Logger) -> None:
    for handler in getattr(logger, "handlers", []):
        try:
            handler.flush()
        except Exception:
            pass


def _install_excepthook(logger: logging.Logger) -> None:
    def handle_unhandled_exception(exc_type, exc_value, exc_traceback) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical(
            "Unhandled exception in application:",
            exc_info=(exc_type, exc_value, exc_traceback),
        )
        _flush_logger(logger)
        sys.__excepthook__(exc_type, exc_value, exc_traceback)

    sys.excepthook = handle_unhandled_exception


def main(argv: Optional[list[str]] = None) -> int:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication.instance()
    created_app = False
    if app is None:
        app = QApplication(argv if argv is not None else sys.argv)
        created_app = True

    app.setApplicationName("TRAFFIC AI MONITOR")

    app_config = AppConfig()
    logger = setup_application_logger(app_config.log_file_path)
    _install_excepthook(logger)
    logger.info("TRAFFIC AI MONITOR starting up.")
    _flush_logger(logger)

    main_window: Optional[MainWindow] = None
    splash: Optional[SplashScreen] = None

    try:
        qss = load_qss(app_config.qss_path)
        if qss:
            app.setStyleSheet(qss)

        logger.info("Initializing TrafficRecordManager...")
        _flush_logger(logger)
        record_manager = TrafficRecordManager(app_config)

        logger.info("Initializing MainWindow...")
        _flush_logger(logger)
        main_window = MainWindow(
            app_config=app_config,
            record_manager=record_manager,
            logger=logger,
        )

        logger.info("Initializing SplashScreen...")
        _flush_logger(logger)
        splash = SplashScreen(
            vehicle_model_path=app_config.vehicle_model_path,
            plate_model_path=app_config.plate_model_path,
        )

        def finish_splash() -> None:
            logger.info("Splash screen completed.")
            _flush_logger(logger)
            if main_window is not None:
                main_window.show()
                main_window.raise_()
                main_window.activateWindow()
            if splash is not None:
                splash.close()
                splash.deleteLater()

        def on_about_to_quit() -> None:
            if main_window is not None and hasattr(main_window, "cleanup"):
                try:
                    main_window.cleanup()
                except Exception:
                    logger.exception("Error during MainWindow cleanup.")
            _flush_logger(logger)

        app.aboutToQuit.connect(on_about_to_quit)
        splash.finished.connect(finish_splash)
        splash.show()

        if not created_app:
            return 0

        exit_code = app.exec_()
        logger.info("Application exited with code %s.", exit_code)
        _flush_logger(logger)
        return int(exit_code)

    except Exception as error:
        logger.exception("Application startup failed.")
        _flush_logger(logger)
        if app is not None:
            QMessageBox.critical(
                None,
                "Startup Error",
                f"Application could not start:\n\n{error}",
            )
        return 1


if __name__ == "__main__":
    sys.exit(main())