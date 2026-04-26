import cv2
import numpy as np
import os

def analyse_construction(construction, upload_folder):
    """
    Compares surveillance images against each other and uses
    basic computer vision to detect structural anomalies.
    Returns a dict with flag_status, details, confidence.
    """
    images = construction.surveillance_images
    if not images:
        return {
            'flag_status': 'No Images',
            'details': 'No surveillance images uploaded yet.',
            'confidence': 0.0
        }

    loaded = []
    for img in images:
        path = os.path.join(upload_folder, img.filename)
        frame = cv2.imread(path)
        if frame is not None:
            loaded.append(frame)

    if not loaded:
        return {
            'flag_status': 'Error',
            'details': 'Could not read uploaded images.',
            'confidence': 0.0
        }

    # --- Feature 1: Edge density (detects new structural elements) ---
    edge_densities = []
    for img in loaded:
        gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        density = np.sum(edges > 0) / edges.size
        edge_densities.append(density)

    avg_density = np.mean(edge_densities)

    # --- Feature 2: Inter-frame difference (detects new construction) ---
    diffs = []
    if len(loaded) > 1:
        for i in range(1, len(loaded)):
            a = cv2.resize(loaded[i-1], (300, 300))
            b = cv2.resize(loaded[i],   (300, 300))
            diff = cv2.absdiff(
                cv2.cvtColor(a, cv2.COLOR_BGR2GRAY),
                cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
            )
            diffs.append(np.mean(diff))
        avg_diff = np.mean(diffs)
    else:
        avg_diff = 0.0

    # --- Feature 3: Colour distribution (detects new materials/paint) ---
    colour_scores = []
    for img in loaded:
        hsv  = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0], None, [18], [0, 180])
        cv2.normalize(hist, hist)
        colour_scores.append(float(np.std(hist)))
    avg_colour = np.mean(colour_scores)

    # --- Scoring ---
    score = 0.0
    details_parts = []

    if avg_density > 0.15:
        score += 0.35
        details_parts.append(f"High structural edge density ({avg_density:.2f}) — possible new construction elements.")
    if avg_diff > 30:
        score += 0.40
        details_parts.append(f"Significant change between frames ({avg_diff:.1f}) — construction activity detected.")
    if avg_colour > 0.04:
        score += 0.25
        details_parts.append(f"Unusual colour variance ({avg_colour:.3f}) — new materials or extensions detected.")

    score = min(score, 1.0)

    if score >= 0.65:
        flag_status = 'Likely Unauthorized'
    elif score >= 0.35:
        flag_status = 'Potential Deviation'
    else:
        flag_status = 'No Issues Found'

    details = ' '.join(details_parts) if details_parts else 'Analysis complete. No anomalies detected.'

    return {
        'flag_status': flag_status,
        'details':     details,
        'confidence':  round(score, 2)
    }
import os
from ultralytics import YOLO

# Load a pre-trained YOLOv8 Nano model (small and fast for minor projects)
model = YOLO('yolov8n.pt')

def analyze_construction_site(image_path):
    """
    Analyzes an image to detect construction indicators.
    Returns: A dictionary with 'is_unauthorized', 'confidence', and 'detected_objects'.
    """
    # Run inference
    results = model(image_path)
    
    # Define classes relevant to construction (based on COCO dataset)
    # 7: truck, 2: car (for workers), 0: person
    # Note: For advanced projects, you'd use a custom model for 'scaffolding'
    construction_classes = [7] 
    
    detected_items = []
    max_confidence = 0.0
    is_construction = False

    for result in results:
        for box in result.boxes:
            class_id = int(box.cls[0])
            conf = float(box.conf[0])
            
            # If we find a truck or many people/machinery
            if class_id in construction_classes and conf > 0.4:
                is_construction = True
                label = result.names[class_id]
                detected_items.append(label)
                if conf > max_confidence:
                    max_confidence = conf

    return {
        "is_unauthorized": is_construction,
        "confidence": round(max_confidence * 100, 2),
        "detected_objects": list(set(detected_items))
    }