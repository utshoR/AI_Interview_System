import cv2
import numpy as np
import base64
import logging
import math
from deepface import DeepFace
import mediapipe as mp

# Setup MediaPipe FaceLandmarker
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

# Setup FaceLandmarker
base_options = mp_python.BaseOptions(model_asset_path='app/models/face_landmarker.task')
options = vision.FaceLandmarkerOptions(base_options=base_options,
                                       output_face_blendshapes=False,
                                       output_facial_transformation_matrixes=True,
                                       num_faces=1)
detector = vision.FaceLandmarker.create_from_options(options)

logger = logging.getLogger("facial_analytics")
logging.basicConfig(level=logging.INFO)

def process_base64_frame(base64_string: str, previous_confidences: list = None) -> dict:
    """
    Decodes a base64 frame from the webcam, runs DeepFace emotion analysis,
    MediaPipe non-verbal gesture tracking, and calculates a deterministic confidence heuristic.
    """
    try:
        # 1. Decode base64 to numpy array (cv2 image)
        if "," in base64_string:
            base64_string = base64_string.split(",")[1]
            
        img_data = base64.b64decode(base64_string)
        nparr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is None:
            raise ValueError("Failed to decode image from base64 string.")

        # 2a. MediaPipe Head Pose Estimation (Non-Verbal Gestures)
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_img)
        detection_result = detector.detect(mp_image)
        
        gaze_status = "Focused"
        
        if detection_result.face_landmarks:
            landmarks = detection_result.face_landmarks[0]
            
            # Nose tip (landmark 1), Left edge (234), Right edge (454), Chin (152), Forehead (10)
            nose_tip = landmarks[1]
            left_face = landmarks[234]
            right_face = landmarks[454]
            chin = landmarks[152]
            forehead = landmarks[10]

            # Calculate Yaw (Left/Right)
            face_width = right_face.x - left_face.x
            nose_to_left = nose_tip.x - left_face.x
            
            if face_width > 0:
                yaw_ratio = nose_to_left / face_width
                if yaw_ratio < 0.35:
                    gaze_status = "Looking Right"
                elif yaw_ratio > 0.65:
                    gaze_status = "Looking Left"

            # Calculate Pitch (Up/Down)
            face_height = chin.y - forehead.y
            nose_to_chin = chin.y - nose_tip.y
            
            if face_height > 0:
                pitch_ratio = nose_to_chin / face_height
                if pitch_ratio < 0.25:
                    gaze_status = "Looking Up"
                elif pitch_ratio > 0.50:
                    gaze_status = "Looking Down"

        # 2b. Run DeepFace Analysis (Emotions)
        analysis = DeepFace.analyze(
            img_path=img,
            actions=['emotion'],
            enforce_detection=False,
            silent=True
        )
        
        if isinstance(analysis, list):
            result = analysis[0]
        else:
            result = analysis

        emotions = result.get('emotion', {})
        
        happy = emotions.get('happy', 0.0) / 100.0
        sad = emotions.get('sad', 0.0) / 100.0
        angry = emotions.get('angry', 0.0) / 100.0
        fear = emotions.get('fear', 0.0) / 100.0
        surprise = emotions.get('surprise', 0.0) / 100.0
        neutral = emotions.get('neutral', 0.0) / 100.0
        
        # 3. Calculate Deterministic Confidence Heuristic
        raw_confidence = (neutral + happy) - (fear + sad)
        
        # Apply non-verbal communication penalty for breaking eye contact
        if gaze_status != "Focused":
            raw_confidence -= 0.5
            
        current_confidence = max(0.0, min(1.0, (raw_confidence + 1.0) / 2.0))
        
        # 4. Temporal Smoothing (Rolling Average)
        if previous_confidences:
            smoothing_window = previous_confidences[-4:] + [current_confidence]
            confidence_heuristic = sum(smoothing_window) / len(smoothing_window)
        else:
            confidence_heuristic = current_confidence
        
        return {
            "status": "success",
            "happy": happy,
            "sad": sad,
            "angry": angry,
            "fear": fear,
            "surprise": surprise,
            "neutral": neutral,
            "confidence_heuristic": confidence_heuristic,
            "raw_confidence": current_confidence,
            "dominant_emotion": result.get('dominant_emotion', 'neutral'),
            "gaze_status": gaze_status
        }
        
    except Exception as e:
        logger.error(f"Facial analytics processing failed: {e}")
        return {
            "status": "error",
            "message": str(e)
        }
