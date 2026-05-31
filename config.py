import os

# Global paths
DATASET_PATH = "dataset"
EXPORTS_PATH = "exports"
os.makedirs(DATASET_PATH, exist_ok=True)
os.makedirs(EXPORTS_PATH, exist_ok=True)

# Camera capture settings
CAPTURE_IMAGE_COUNT = 20
MIN_CAPTURE_IMAGES = 5
FACE_CONFIDENCE_THRESHOLD = 70

# Attendance windows (HH:MM 24-hour format)
CHECK_IN_WINDOW = ("09:00", "10:30")
CHECK_OUT_WINDOW = ("20:00", "20:30")

