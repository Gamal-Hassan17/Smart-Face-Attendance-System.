import sqlite3
from contextlib import contextmanager
from datetime import date


class DatabaseManager:
    def __init__(self, db_name="attendance_system.db"):
        self.db_name = db_name
        self.create_tables()

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(self.db_name)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def connect(self):
        """Return a raw connection (kept for backward compatibility)."""
        return sqlite3.connect(self.db_name)

    def create_tables(self):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()

                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS employees (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        job_title TEXT,
                        face_encoding TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )

                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS attendance (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        employee_id INTEGER,
                        date DATE,
                        check_in TIME,
                        check_out TIME,
                        FOREIGN KEY (employee_id) REFERENCES employees (id)
                    )
                    """
                )

                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        person_detected TEXT,
                        status TEXT,
                        time DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )

                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS report_exports (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        report_date DATE NOT NULL,
                        file_path TEXT NOT NULL,
                        record_count INTEGER NOT NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to initialize database: {exc}") from exc

    def add_employee(self, name, job_title, face_encoding):
        if not name or not str(name).strip():
            raise ValueError("Employee name is required.")

        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO employees (name, job_title, face_encoding)
                    VALUES (?, ?, ?)
                    """,
                    (name.strip(), job_title.strip() if job_title else None, face_encoding),
                )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to add employee: {exc}") from exc

    def delete_employee(self, emp_id):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM attendance WHERE employee_id=?", (emp_id,))
                cursor.execute("DELETE FROM employees WHERE id=?", (emp_id,))
                if cursor.rowcount == 0:
                    raise ValueError(f"Employee {emp_id} not found.")
        except ValueError:
            raise
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to delete employee: {exc}") from exc

    def update_employee(self, emp_id, name, job_title):
        if not name or not str(name).strip():
            raise ValueError("Employee name is required.")

        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    UPDATE employees
                    SET name=?, job_title=?
                    WHERE id=?
                    """,
                    (name.strip(), job_title.strip() if job_title else None, emp_id),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"Employee {emp_id} not found.")
        except ValueError:
            raise
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to update employee: {exc}") from exc

    def get_all_employees(self):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id, name, job_title, face_encoding FROM employees ORDER BY id"
                )
                return cursor.fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to fetch employees: {exc}") from exc

    def search_employees(self, keyword):
        if not keyword or not str(keyword).strip():
            return self.get_all_employees()

        pattern = f"%{keyword.strip()}%"
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT id, name, job_title
                    FROM employees
                    WHERE name LIKE ?
                       OR IFNULL(job_title, '') LIKE ?
                       OR CAST(id AS TEXT) LIKE ?
                    ORDER BY id
                    """,
                    (pattern, pattern, pattern),
                )
                return cursor.fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to search employees: {exc}") from exc

    def get_employee(self, emp_id):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM employees WHERE id=?", (emp_id,))
                return cursor.fetchone()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to fetch employee: {exc}") from exc

    def employee_exists(self, emp_id):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1 FROM employees WHERE id=? LIMIT 1", (emp_id,))
                return cursor.fetchone() is not None
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to verify employee: {exc}") from exc

    def get_next_employee_id(self):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT MAX(id) FROM employees")
                max_id = cursor.fetchone()[0]
                return (max_id or 0) + 1
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to determine next employee id: {exc}") from exc

    def save_attendance(self, employee_id, check_in=None, check_out=None):
        if check_in is None and check_out is None:
            raise ValueError("Either check_in or check_out must be provided.")

        if not self.employee_exists(employee_id):
            raise ValueError(f"Employee {employee_id} not found.")

        today = date.today().isoformat()

        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT id, check_in, check_out
                    FROM attendance
                    WHERE employee_id=? AND date=?
                    """,
                    (employee_id, today),
                )
                record = cursor.fetchone()

                if check_in is not None:
                    if record and record[1]:
                        raise ValueError("Employee has already checked in today.")
                    if record:
                        cursor.execute(
                            "UPDATE attendance SET check_in=? WHERE id=?",
                            (check_in, record[0]),
                        )
                    else:
                        cursor.execute(
                            """
                            INSERT INTO attendance (employee_id, date, check_in, check_out)
                            VALUES (?, ?, ?, ?)
                            """,
                            (employee_id, today, check_in, None),
                        )
                else:
                    if not record or not record[1]:
                        raise ValueError("Employee must check in before checking out.")
                    if record[2]:
                        raise ValueError("Employee has already checked out today.")
                    cursor.execute(
                        "UPDATE attendance SET check_out=? WHERE id=?",
                        (check_out, record[0]),
                    )
        except ValueError:
            raise
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to save attendance: {exc}") from exc

    def _fetch_attendance_rows(self, where_clause="", params=(), order_clause="ORDER BY a.date DESC, a.id DESC", limit=None):
        query = f"""
            SELECT a.id, a.employee_id, e.name, a.date, a.check_in, a.check_out
            FROM attendance a
            JOIN employees e ON e.id = a.employee_id
            {where_clause}
            {order_clause}
        """
        if limit is not None:
            query += " LIMIT ?"
            params = (*params, limit)

        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                return cursor.fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to fetch attendance records: {exc}") from exc

    def get_recent_attendance(self, limit=40):
        return self._fetch_attendance_rows(limit=limit)

    def get_attendance(self, employee_id=None, limit=50):
        if employee_id is None:
            return self._fetch_attendance_rows(limit=limit)
        return self._fetch_attendance_rows(
            where_clause="WHERE a.employee_id = ?",
            params=(employee_id,),
            limit=limit,
        )

    def get_attendance_by_date(self, report_date):
        return self._fetch_attendance_rows(
            where_clause="WHERE a.date = ?",
            params=(report_date,),
            order_clause="ORDER BY e.name ASC, a.id ASC",
        )

    def get_attendance_for_date(self, report_date):
        """Alias kept for compatibility with callers expecting this name."""
        return self.get_attendance_by_date(report_date)

    def record_report_export(self, report_date, file_path, record_count):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO report_exports (report_date, file_path, record_count)
                    VALUES (?, ?, ?)
                    """,
                    (report_date, file_path, record_count),
                )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to record report export: {exc}") from exc

    def get_report_exports(self, limit=40):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT report_date, file_path, record_count, created_at
                    FROM report_exports
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
                return cursor.fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to fetch report exports: {exc}") from exc

    def add_log(self, person_detected, status):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO logs (person_detected, status)
                    VALUES (?, ?)
                    """,
                    (person_detected, status),
                )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to add log entry: {exc}") from exc

    def get_logs(self, limit=50):
        try:
            with self._connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT * FROM logs ORDER BY time DESC LIMIT ?",
                    (limit,),
                )
                return cursor.fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to fetch logs: {exc}") from exc
