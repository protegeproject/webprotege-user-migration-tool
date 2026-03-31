import csv
import logging
import os
from datetime import datetime, timezone


def setup_logging(log_dir: str) -> tuple[logging.Logger, "CsvLogger", "CsvLogger", "CsvLogger", str]:
    """
    Set up logging infrastructure.

    Creates a timestamped subfolder under log_dir for each run.

    Returns:
        (main_logger, skipped_csv_logger, failed_csv_logger, disabled_csv_logger, run_dir)
    """
    run_dir = os.path.join(
        log_dir, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    )
    os.makedirs(run_dir, exist_ok=True)

    # Main log file
    main_logger = logging.getLogger("migration")
    main_logger.setLevel(logging.DEBUG)

    file_handler = logging.FileHandler(
        os.path.join(run_dir, "migration.log"), encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    )

    main_logger.addHandler(file_handler)
    main_logger.addHandler(console_handler)

    # CSV loggers for skipped and failed users
    skipped_csv = CsvLogger(
        os.path.join(run_dir, "skipped_users.csv"),
        ["timestamp", "username", "email", "filter_name", "reason"],
    )
    failed_csv = CsvLogger(
        os.path.join(run_dir, "failed_users.csv"),
        ["timestamp", "username", "email", "error"],
    )
    disabled_csv = CsvLogger(
        os.path.join(run_dir, "disabled_users.csv"),
        ["timestamp", "username", "email", "filter_name", "reason"],
    )

    return main_logger, skipped_csv, failed_csv, disabled_csv, run_dir


class CsvLogger:
    """Append-only CSV logger for tracking individual user outcomes."""

    def __init__(self, filepath: str, fieldnames: list[str]):
        self.filepath = filepath
        self.fieldnames = fieldnames
        file_exists = os.path.exists(filepath)
        self._file = open(filepath, "a", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=fieldnames)
        if not file_exists:
            self._writer.writeheader()

    def log(self, **kwargs):
        kwargs["timestamp"] = datetime.now(timezone.utc).isoformat()
        self._writer.writerow(kwargs)
        self._file.flush()

    def close(self):
        self._file.close()
