import threading
import time
import cv2
from jarvis.logger import get_logger

logger = get_logger(__name__)

class FaceMonitor:
    def __init__(self, callback):
        self.callback = callback
        self.running = False
        self.thread = None
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        
    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        logger.info("Facial recognition monitor started.")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)

    def _monitor_loop(self):
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            logger.warning("Could not open webcam for facial recognition.")
            return

        was_present = False
        absence_timer = time.time()
        
        while self.running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(1)
                continue

            # Convert to grayscale for Haar Cascade
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Detect faces
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(60, 60)
            )

            is_present = len(faces) > 0

            if is_present:
                # If they just arrived after being gone for > 10 seconds
                if not was_present and (time.time() - absence_timer > 10):
                    self.callback("user_arrived")
                
                was_present = True
                absence_timer = time.time()
            else:
                if was_present and (time.time() - absence_timer > 10):
                    was_present = False
                    self.callback("user_left")

            # Sleep to save CPU (we don't need 30fps for presence detection)
            time.sleep(1.0)
            
        cap.release()
