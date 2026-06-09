import cv2
import face_recognition
import numpy as np
import pickle
from database import get_all_users, log_attendance

class VideoCamera(object):
    def __init__(self):
        self.video = cv2.VideoCapture(0)
        self.known_face_encodings = []
        self.known_face_names = []
        self.load_users()

    def __del__(self):
        self.video.release()

    def load_users(self):
        self.known_face_encodings = []
        self.known_face_names = []
        users = get_all_users()
        for name, encoding_blob in users:
            self.known_face_names.append(name)
            self.known_face_encodings.append(pickle.loads(encoding_blob))

    def get_frame(self, mode="recognize"):
        success, image = self.video.read()
        if not success:
            return None

        # Resize for faster processing
        small_frame = cv2.resize(image, (0, 0), fx=0.25, fy=0.25)
        rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

        face_locations = face_recognition.face_locations(rgb_small_frame)
        
        if mode == "register":
            # Just draw boxes
            for (top, right, bottom, left) in face_locations:
                top *= 4
                right *= 4
                bottom *= 4
                left *= 4
                cv2.rectangle(image, (left, top), (right, bottom), (255, 0, 0), 2)
            ret, jpeg = cv2.imencode('.jpg', image)
            return jpeg.tobytes()

        # Recognize mode
        if len(self.known_face_encodings) > 0:
            face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)
            for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding)
                name = "Unknown"

                face_distances = face_recognition.face_distance(self.known_face_encodings, face_encoding)
                if len(face_distances) > 0:
                    best_match_index = np.argmin(face_distances)
                    if matches[best_match_index]:
                        name = self.known_face_names[best_match_index]
                        log_attendance(name)

                top *= 4
                right *= 4
                bottom *= 4
                left *= 4

                color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
                cv2.rectangle(image, (left, top), (right, bottom), color, 2)
                cv2.rectangle(image, (left, bottom - 35), (right, bottom), color, cv2.FILLED)
                cv2.putText(image, name, (left + 6, bottom - 6), cv2.FONT_HERSHEY_DUPLEX, 1.0, (255, 255, 255), 1)

        ret, jpeg = cv2.imencode('.jpg', image)
        return jpeg.tobytes()

    def capture_and_register(self, name):
        success, image = self.video.read()
        if not success:
            return False, "Failed to capture image"
            
        rgb_frame = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        
        if not face_locations:
            return False, "No face detected in camera"
            
        face_encoding = face_recognition.face_encodings(rgb_frame, face_locations)[0]
        return True, pickle.dumps(face_encoding)
