import os
import platform
import shutil
import subprocess
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

import cv2

from config import CAPTURE_IMAGE_COUNT, DATASET_PATH, MIN_CAPTURE_IMAGES
from db_manager import DatabaseManager
from report_generator import generate_attendance_report


class AdminApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Admin Control Panel")
        self.root.geometry("900x580")
        self.root.configure(padx=12, pady=12)

        self.db = DatabaseManager()

        self._build_layout()
        # self.refresh_employee_tree()
        self.refresh_attendance_table()
        self.refresh_report_table()

    # ---------- UI ----------
    def _build_layout(self):
        title = tk.Label(self.root, text="Attendance Administration", font=("Arial", 18, "bold"))
        title.pack(pady=(0, 10))

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True)

        self.employees_frame = ttk.Frame(notebook)
        self.records_frame = ttk.Frame(notebook)
        self.reports_frame = ttk.Frame(notebook)

        notebook.add(self.employees_frame, text="Employees")
        notebook.add(self.records_frame, text="Attendance Records")
        notebook.add(self.reports_frame, text="Reports")

        self._build_employee_tab()
        self._build_records_tab()
        self._build_reports_tab()

    def _build_employee_tab(self):
        search_frame = ttk.Frame(self.employees_frame)
        search_frame.pack(fill="x", pady=5)
        ttk.Label(search_frame, text="Search:").pack(side="left")
        self.search_var = tk.StringVar()
        ttk.Entry(search_frame, textvariable=self.search_var, width=30).pack(side="left", padx=5)
        ttk.Button(search_frame, text="Apply", command=self.apply_employee_search).pack(side="left")
        ttk.Button(search_frame, text="Reset", command=self.reset_employee_search).pack(side="left", padx=(5, 0))

        columns = ("id", "name", "job")
        self.employee_tree = ttk.Treeview(self.employees_frame, columns=columns, show="headings", height=12)
        for col, title in zip(columns, ("ID", "Name", "Job Title")):
            self.employee_tree.heading(col, text=title)
            self.employee_tree.column(col, width=120 if col != "job" else 260)
        self.employee_tree.pack(fill="both", expand=True, pady=5)

        btn_frame = ttk.Frame(self.employees_frame)
        btn_frame.pack(fill="x", pady=5)
        ttk.Button(btn_frame, text="Add Employee", command=self.add_employee_dialog).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Edit", command=self.edit_employee_dialog).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Delete", command=self.delete_employee_flow).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Show Attendance", command=self.show_employee_attendance).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Refresh", command=self.refresh_employee_tree).pack(side="right", padx=5)

    def _build_records_tab(self):
        table_frame = ttk.LabelFrame(self.records_frame, text="Latest Attendance")
        table_frame.pack(fill="both", expand=True, pady=5)

        columns = ("id", "name", "date", "in", "out")
        self.attendance_tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=12)
        headers = ("ID", "Employee", "Date", "Check-in", "Check-out")
        widths = (60, 200, 120, 120, 120)
        for col, title, width in zip(columns, headers, widths):
            self.attendance_tree.heading(col, text=title)
            self.attendance_tree.column(col, width=width)
        self.attendance_tree.pack(fill="both", expand=True, padx=5, pady=5)

        ttk.Button(table_frame, text="Refresh", command=self.refresh_attendance_table).pack(pady=(0, 5))

    def _build_reports_tab(self):
        controls = ttk.LabelFrame(self.reports_frame, text="Daily Export")
        controls.pack(fill="x", pady=10)

        ttk.Label(controls, text="Report Date (YYYY-MM-DD):").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.report_date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(controls, textvariable=self.report_date_var, width=15).grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ttk.Button(controls, text="Generate CSV", command=self.export_report).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(controls, text="Open Exports Folder", command=self.open_exports_folder).grid(
            row=0, column=3, padx=5, pady=5
        )

        history_frame = ttk.LabelFrame(self.reports_frame, text="Export History")
        history_frame.pack(fill="both", expand=True, pady=5)

        columns = ("date", "path", "count", "created")
        self.report_tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=12)
        headers = ("Report Date", "File Path", "Records", "Created At")
        widths = (120, 320, 80, 150)
        for col, title, width in zip(columns, headers, widths):
            self.report_tree.heading(col, text=title)
            self.report_tree.column(col, width=width)
        self.report_tree.pack(fill="both", expand=True, padx=5, pady=5)

        ttk.Button(history_frame, text="Refresh", command=self.refresh_report_table).pack(pady=(0, 5))

    # ---------- Employee flows ----------
    def refresh_employee_tree(self, keyword=None):
        for row in self.employee_tree.get_children():
            self.employee_tree.delete(row)

        employees = self.db.search_employees(keyword) if keyword else self.db.get_all_employees()
        for emp in employees:
            self.employee_tree.insert("", "end", values=(emp[0], emp[1], emp[2] or ""))

    def apply_employee_search(self):
        keyword = self.search_var.get().strip()
        self.refresh_employee_tree(keyword if keyword else None)

    def reset_employee_search(self):
        self.search_var.set("")
        self.refresh_employee_tree()

    def get_selected_employee_id(self):
        selection = self.employee_tree.selection()
        if not selection:
            messagebox.showwarning("Attention", "Please select an employee first.")
            return None
        values = self.employee_tree.item(selection[0], "values")
        return int(values[0])

    def add_employee_dialog(self):
        self._open_employee_form()

    def edit_employee_dialog(self):
        emp_id = self.get_selected_employee_id()
        if emp_id is None:
            return
        employee = self.db.get_employee(emp_id)
        if not employee:
            messagebox.showerror("Error", "Employee not found.")
            return
        self._open_employee_form(emp_id=emp_id, name=employee[1], job_title=employee[2])

    def _open_employee_form(self, emp_id=None, name="", job_title=""):
        win = tk.Toplevel(self.root)
        win.title("Edit Employee" if emp_id else "Add Employee")
        win.geometry("360x260")

        tk.Label(win, text="Full Name:").pack(pady=5)
        name_var = tk.StringVar(value=name)
        tk.Entry(win, textvariable=name_var, width=40).pack(pady=5)

        tk.Label(win, text="Job Title:").pack(pady=5)
        job_var = tk.StringVar(value=job_title)
        tk.Entry(win, textvariable=job_var, width=40).pack(pady=5)

        def handle_save():
            emp_name = name_var.get().strip()
            emp_job = job_var.get().strip()
            if not emp_name:
                messagebox.showerror("Error", "Name is required.")
                return
            if emp_id:
                self.db.update_employee(emp_id, emp_name, emp_job)
                messagebox.showinfo("Done", "Employee updated successfully.")
                self.refresh_employee_tree()
                win.destroy()
            else:
                self._capture_and_register(emp_name, emp_job, win)

        action_text = "Update" if emp_id else "Save & Capture Face"
        tk.Button(win, text=action_text, command=handle_save).pack(pady=15)

#  this is the important function
    def _capture_and_register(self, name, job_title, win):
        cam = cv2.VideoCapture(0)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        person_id = self.db.get_next_employee_id()
        emp_folder = os.path.join(DATASET_PATH, str(person_id))
        os.makedirs(emp_folder, exist_ok=True)

        messagebox.showinfo("Capture", f"Keep still; capturing {CAPTURE_IMAGE_COUNT} face images.")
        count = 0
        while count < CAPTURE_IMAGE_COUNT:
            ret, frame = cam.read()
            if not ret:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 4)
            for (x, y, w, h) in faces:
                count += 1
                face_img = cv2.resize(gray[y : y + h, x : x + w], (200, 200))
                cv2.imwrite(os.path.join(emp_folder, f"{count}.jpg"), face_img)
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.imshow("Capture Face - press Q to stop", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        cam.release()
        cv2.destroyAllWindows()

        if count < MIN_CAPTURE_IMAGES:
            messagebox.showerror("Error", "Not enough images captured.")
            shutil.rmtree(emp_folder, ignore_errors=True)
            return

        relative_path = os.path.join(DATASET_PATH, str(person_id)).replace("\\", "/")
        self.db.add_employee(name, job_title, relative_path)
        messagebox.showinfo("Done", f"{name} added successfully.")
        win.destroy()
        self.refresh_employee_tree()

    def delete_employee_flow(self):
        emp_id = self.get_selected_employee_id()
        if emp_id is None:
            return

        if not messagebox.askyesno("Confirm", "Delete selected employee?"):
            return

        employee = self.db.get_employee(emp_id)
        if employee and employee[3]:
            folder = os.path.normpath(employee[3])
            if not os.path.isabs(folder):
                folder = os.path.join(os.getcwd(), folder)
            shutil.rmtree(folder, ignore_errors=True)

        self.db.delete_employee(emp_id)
        messagebox.showinfo("Done", "Employee removed.")
        self.refresh_employee_tree()

    def show_employee_attendance(self):
        emp_id = self.get_selected_employee_id()
        if emp_id is None:
            return

        records = self.db.get_attendance(employee_id=emp_id, limit=50)
        if not records:
            messagebox.showinfo("Attendance", "No attendance records found.")
            return

        lines = []
        for row in records:
            _, _, name, att_date, check_in, check_out = row
            lines.append(f"{att_date} | In: {check_in or '-'} | Out: {check_out or '-'}")

        messagebox.showinfo("Attendance", "\n".join(lines))

    # ---------- Attendance tab ----------
    def refresh_attendance_table(self):
        for row in self.attendance_tree.get_children():
            self.attendance_tree.delete(row)

        records = self.db.get_recent_attendance(limit=40)
        for rec in records:
            att_id, emp_id, name, att_date, check_in, check_out = rec
            self.attendance_tree.insert("", "end", values=(att_id, name, att_date, check_in or "-", check_out or "-"))

    def refresh_report_table(self):
        if not hasattr(self, "report_tree"):
            return
        for row in self.report_tree.get_children():
            self.report_tree.delete(row)

        history = self.db.get_report_exports(limit=40)
        for entry in history:
            report_date, file_path, record_count, created_at = entry
            self.report_tree.insert("", "end", values=(report_date, file_path, record_count, created_at))

    def export_report(self):
        report_date = self.report_date_var.get().strip() or date.today().isoformat()
        try:
            path, count = generate_attendance_report(report_date)
        except ValueError as exc:
            messagebox.showwarning("No Data", str(exc))
            return
        messagebox.showinfo("Report Ready", f"Saved {count} records to:\n{path}")
        self.refresh_report_table()

    def open_exports_folder(self):
        exports_path = os.path.abspath("exports")
        os.makedirs(exports_path, exist_ok=True)
        system_name = platform.system().lower()
        if system_name.startswith("win"):
            os.startfile(exports_path)  # type: ignore[attr-defined]
        elif system_name == "darwin":
            subprocess.Popen(["open", exports_path])
        else:
            subprocess.Popen(["xdg-open", exports_path])



def main():
    root = tk.Tk()
    AdminApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
