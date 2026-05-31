import os
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

import cv2
import numpy as np

from config import (
    CHECK_IN_WINDOW,
    CHECK_OUT_WINDOW,
    DATASET_PATH,
    FACE_CONFIDENCE_THRESHOLD,
)
from db_manager import DatabaseManager


class AttendanceKiosk:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Attendance Kiosk")
        self.root.geometry("420x260")
        self.root.configure(padx=12, pady=12)

        self.db = DatabaseManager()
        self.model = None

        self._build_ui()

    def _build_ui(self):
        title = tk.Label(self.root, text="Face Recognition Terminal", font=("Arial", 18, "bold"))
        title.pack(pady=(0, 10))

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", pady=5)

        ttk.Button(btn_frame, text="Check-in", command=lambda: self.handle_action("in")).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Check-out", command=lambda: self.handle_action("out")).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Retrain Model", command=self.train_model).pack(side="right", padx=5)

        self.status_label = ttk.Label(self.root, text="Ready", foreground="green")
        self.status_label.pack(fill="x", pady=20)

    def handle_action(self, action):
        if not self._within_window(action):
            window = CHECK_IN_WINDOW if action == "in" else CHECK_OUT_WINDOW
            messagebox.showerror("Error", f"Action allowed only between {window[0]} and {window[1]}.")
            return

        model = self.model or self.train_model()
        if model is None:
            return

        self.status_label.config(text="Scanning for faces ...", foreground="blue")
        self.root.update_idletasks()

        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        cam = cv2.VideoCapture(0)

        recognized = False
        while True:
            ret, frame = cam.read()
            if not ret:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 4)
            for (x, y, w, h) in faces:
                face_img = cv2.resize(gray[y : y + h, x : x + w], (200, 200))
                label, conf = model.predict(face_img)
                if conf < FACE_CONFIDENCE_THRESHOLD and self.db.employee_exists(label):
                    recognized = True
                    emp = self.db.get_employee(label)
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    try:
                        if action == "in":
                            self.db.save_attendance(emp[0], check_in=now)
                        else:
                            self.db.save_attendance(emp[0], check_out=now)
                    except ValueError as exc:
                        messagebox.showerror("Error", str(exc))
                        cam.release()
                        cv2.destroyAllWindows()
                        self.status_label.config(text="Failed", foreground="red")
                        return

                    self.status_label.config(
                        text=f"{emp[1]} { 'checked in' if action == 'in' else 'checked out'} at {now}",
                        foreground="green",
                    )
                    cam.release()
                    cv2.destroyAllWindows()
                    return
                else:
                    cv2.putText(frame, "Unknown", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
            cv2.imshow("Face Scan - ESC to stop", frame)
            if cv2.waitKey(1) == 27:
                break

        cam.release()
        cv2.destroyAllWindows()
        if not recognized:
            self.status_label.config(text="No face recognized.", foreground="red")
            messagebox.showerror("Error", "Face not recognized.")

    def train_model(self):
        faces = []
        labels = []
        employees = self.db.get_all_employees()
        for emp in employees:
            emp_id = emp[0]
            path_hint = emp[3] or os.path.join(DATASET_PATH, str(emp_id))
            folder = os.path.normpath(path_hint)
            if not os.path.isabs(folder):
                folder = os.path.join(os.getcwd(), folder)
            if not os.path.isdir(folder):
                continue
            for img_name in os.listdir(folder):
                img_path = os.path.join(folder, img_name)
                img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
                if img is None:
                    continue
                faces.append(img)
                labels.append(emp_id)

        if not faces:
            messagebox.showerror("Error", "No face data available. Please add employees first.")
            return None

        model = cv2.face.LBPHFaceRecognizer_create()
        model.train(faces, np.array(labels))
        self.model = model
        messagebox.showinfo("Success", "Model trained successfully.")
        return model

    @staticmethod
    def _within_window(action):
        window = CHECK_IN_WINDOW if action == "in" else CHECK_OUT_WINDOW
        current = datetime.now().time()
        start = datetime.strptime(window[0], "%H:%M").time()
        end = datetime.strptime(window[1], "%H:%M").time()
        return start <= current <= end


def main():
    root = tk.Tk()
    AttendanceKiosk(root)
    root.mainloop()


if __name__ == "__main__":
    main()

