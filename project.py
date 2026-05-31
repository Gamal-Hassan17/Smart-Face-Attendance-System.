import tkinter as tk
from tkinter import messagebox, simpledialog
import cv2
import numpy as np
import os
from db_manager import DatabaseManager

db = DatabaseManager()
dataset_path = "dataset"
os.makedirs(dataset_path, exist_ok=True)

# ======================
# Main Window
# ======================
root = tk.Tk()
root.title("Face Recognition Attendance System")
root.geometry("500x400")

# ----------------------
# Add Employee Window
# ----------------------
def add_employee_window():
    win = tk.Toplevel()
    win.title("Add Employee")
    win.geometry("400x250")

    tk.Label(win, text="Name:").pack(pady=5)
    entry_name = tk.Entry(win, width=40)
    entry_name.pack(pady=5)

    tk.Label(win, text="Job Title:").pack(pady=5)
    entry_job = tk.Entry(win, width=40)
    entry_job.pack(pady=5)

    def capture_face():
        name = entry_name.get().strip()
        job_title = entry_job.get().strip()
        if name == "":
            messagebox.showerror("Error", "Name is required!")
            return

        # ======================
        # جمع صور الموظف
        # ======================
        cam = cv2.VideoCapture(0)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        count = 0

        person_id = db.get_next_employee_id()  # دالة نعملها في db_manager.py
        emp_folder = os.path.join(dataset_path, str(person_id))
        os.makedirs(emp_folder, exist_ok=True)

        while count < 20:  # 20 صورة لكل موظف
            ret, frame = cam.read()
            if not ret:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 4)
            for (x, y, w, h) in faces:
                count += 1
                face_img = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
                cv2.imwrite(f"{emp_folder}/{count}.jpg", face_img)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0,255,0), 2)
            cv2.imshow("Capture Face - Press 'q' to quit", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        cam.release()
        cv2.destroyAllWindows()

        # ======================
        # تسجيل الموظف في DB
        # ======================
        db.add_employee(name, job_title, face_encoding=f"dataset/{person_id}")  # نخزن مسار الصور
        messagebox.showinfo("Success", f"Employee {name} added successfully!")
        win.destroy()

    tk.Button(win, text="Capture Face", command=capture_face).pack(pady=20)

# ----------------------
# Train LBPH Model
# ----------------------
def train_model():
    faces = []
    labels = []

    employees = db.get_all_employees()
    for emp in employees:
        emp_id = emp[0]
        emp_folder = os.path.join(dataset_path, str(emp_id))
        if not os.path.exists(emp_folder):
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

# ----------------------
# Employee Login / Check-in
# ----------------------
def login_employee():
    model = train_model()
    if model is None:
        return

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
            face_img = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
            label, conf = model.predict(face_img)
            if conf < 70:
                recognized = True
                emp = db.get_employee(label)
                messagebox.showinfo("Success", f"Welcome {emp[1]}! Check-in successful.")
                cam.release()
                cv2.destroyAllWindows()
                return
            else:
                cv2.putText(frame, "Unknown", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (255,0,0), 2)
        cv2.imshow("Login - Press 'q' to quit", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cam.release()
    cv2.destroyAllWindows()
    if not recognized:
        messagebox.showerror("Error", "Face not recognized!")

# ----------------------
# Delete Employee
# ----------------------
def delete_employee():
    emp_id = simpledialog.askinteger("Delete Employee", "Enter Employee ID to delete:")
    if emp_id:
        employees = db.get_all_employees()
        emp_ids = [e[0] for e in employees]
        if emp_id in emp_ids:
            db.delete_employee(emp_id)
            messagebox.showinfo("Deleted", f"Employee {emp_id} deleted successfully!")
        else:
            messagebox.showerror("Error", "Employee ID not found!")

# ----------------------
# Show Employees
# ----------------------
def show_employees():
    employees = db.get_all_employees()
    msg = ""
    for emp in employees:
        msg += f"ID: {emp[0]}, Name: {emp[1]}, Job: {emp[2]}\n"
    if msg == "":
        msg = "No employees found."
    messagebox.showinfo("Employees List", msg)

# ----------------------
# Search Employee
# ----------------------
def search_employee():
    name = simpledialog.askstring("Search Employee", "Enter Employee Name:")
    if name:
        employees = db.get_all_employees()
        found = [e for e in employees if name.lower() in e[1].lower()]
        msg = ""
        for emp in found:
            msg += f"ID: {emp[0]}, Name: {emp[1]}, Job: {emp[2]}\n"
        if msg == "":
            msg = "No matching employee found."
        messagebox.showinfo("Search Result", msg)

# ======================
# Main Menu Buttons
# ======================
tk.Button(root, text="Add Employee", width=30, command=add_employee_window).pack(pady=10)
# tk.Button(root, text="Employee Login / Check-in", width=30, command=login_employee).pack(pady=10)
tk.Button(root, text="Delete Employee", width=30, command=delete_employee).pack(pady=10)
tk.Button(root, text="Show Employees", width=30, command=show_employees).pack(pady=10)
tk.Button(root, text="Search Employee", width=30, command=search_employee).pack(pady=10)

# ======================
# Run App
# ======================
root.mainloop()
