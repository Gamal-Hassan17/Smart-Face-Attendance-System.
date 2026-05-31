import tkinter as tk
from tkinter import messagebox
import cv2
import numpy as np
import os
from db_manager import DatabaseManager
from datetime import datetime

db = DatabaseManager()
dataset_path = "dataset"

# ======================
# Train LBPH Model
# ======================
def train_model():
    faces = []
    labels = []

    employees = db.get_all_employees()
    for emp in employees:
        emp_id = emp[0]
        dataset_path_str = emp[3]  # face_encoding path (ex: "dataset/9")

        # Validate path
        if not dataset_path_str or "/" not in dataset_path_str:
            print("Invalid dataset path in DB:", dataset_path_str)
            continue

        # Use the path directly — DON'T add the folder again!
        emp_folder = dataset_path_str

        if not os.path.exists(emp_folder):
            print("Folder not found:", emp_folder)
            continue

        for img_name in os.listdir(emp_folder):
            img_path = os.path.join(emp_folder, img_name)
            img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            faces.append(img)
            labels.append(emp_id)

    if len(faces) == 0:
        messagebox.showerror("Error", "No faces found to train!")
        return None

    model = cv2.face.LBPHFaceRecognizer_create()
    model.train(faces, np.array(labels))
    return model

# ======================
# Recognize Employee
# ======================
def recognize_employee(model, action):
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    cam = cv2.VideoCapture(0)

    info_label.config(text="Scanning Face...")

    while True:
        ret, frame = cam.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)

        for (x, y, w, h) in faces:
            face_img = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
            label, conf = model.predict(face_img)

            if conf < 70:
                emp_id = label
                emp = db.get_employee(emp_id)

                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                if action == "in":
                    db.save_attendance(emp_id, check_in=now)
                else:
                    db.save_attendance(emp_id, check_out=now)

                cam.release()
                cv2.destroyAllWindows()

                info_label.config(
                    text=f"""
Employee Found ✔
Name: {emp[1]}
ID: {emp[0]}
Time: {now}
Action: {'Check-In' if action=='in' else 'Check-Out'}
""", fg="green")
                return

        cv2.imshow("Scanning...", frame)
        if cv2.waitKey(1) == 27:
            break

    cam.release()
    cv2.destroyAllWindows()
    messagebox.showerror("Error", "Face not recognized!")
    info_label.config(text="", fg="red")


# ======================
# UI Button Functions
# ======================
def check_in():
    model = train_model()
    if model:
        recognize_employee(model, "in")

def check_out():
    model = train_model()
    if model:
        recognize_employee(model, "out")


# ======================
# GUI
# ======================
root = tk.Tk()
root.title("Face Attendance System")
root.geometry("450x350")

tk.Label(root, text="Attendance System", font=("Arial", 16, "bold")).pack(pady=10)

tk.Button(root, text="Check-In", width=25, height=2, command=check_in).pack(pady=10)
tk.Button(root, text="Check-Out", width=25, height=2, command=check_out).pack(pady=10)

info_label = tk.Label(root, text="", font=("Arial", 12), justify="left")
info_label.pack(pady=20)

root.mainloop()
