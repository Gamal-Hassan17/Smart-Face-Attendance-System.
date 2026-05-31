import csv
import os
import sys
from datetime import date

from config import EXPORTS_PATH
from db_manager import DatabaseManager


def generate_attendance_report(report_date=None):
    """
    Create a CSV file containing all attendance entries for the given date.
    Returns the absolute path to the generated file and number of rows exported.
    """
    report_date = report_date or date.today().isoformat()

    db = DatabaseManager()
    records = db.get_attendance_by_date(report_date)
    if not records:
        raise ValueError(f"No attendance records found for {report_date}.")

    filename = f"attendance_{report_date}.csv"
    file_path = os.path.join(EXPORTS_PATH, filename)

    with open(file_path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["Attendance ID", "Employee ID", "Employee Name", "Date", "Check-in", "Check-out"])
        for rec in records:
            writer.writerow(rec)

    db.record_report_export(report_date, file_path, len(records))
    return os.path.abspath(file_path), len(records)


def main():
    report_date = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    try:
        path, count = generate_attendance_report(report_date)
    except ValueError as exc:
        print(exc)
        return
    print(f"Report generated: {path} ({count} rows)")


if __name__ == "__main__":
    main()

