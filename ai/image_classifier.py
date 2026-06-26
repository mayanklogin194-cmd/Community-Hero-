import json
import os
import re

from config import Config

# Category keywords for NLP fallback
CATEGORY_KEYWORDS = {
    "Pothole": ["pothole", "hole", "road damage", "crack", "broken road", "asphalt"],
    "Garbage": ["garbage", "trash", "waste", "dump", "litter", "rubbish", "filth"],
    "Water Leakage": ["water", "leak", "leakage", "flood", "flooding", "pipe", "sewage"],
    "Broken Streetlight": ["streetlight", "street light", "lamp", "light pole", "dark"],
    "Damaged Road": ["damaged road", "road damage", "cracked road", "uneven"],
    "Fallen Tree": ["tree", "fallen", "branch", "uprooted"],
}


def classify_from_text(description):
    text = description.lower()
    scores = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score:
            scores[category] = score
    if scores:
        best = max(scores, key=scores.get)
        confidence = min(95, 60 + scores[best] * 10)
        return best, confidence
    return "Other", 50


def classify_from_image(image_path):
    """Heuristic CV analysis when YOLO/Gemini unavailable."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return "Other", 40

    img = cv2.imread(image_path)
    if img is None:
        return "Other", 40

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    # Dark regions (potholes)
    dark_ratio = np.mean(gray < 60)

    # Brown/gray (road/dirt)
    brown_mask = cv2.inRange(hsv, np.array([10, 30, 30]), np.array([30, 200, 200]))
    brown_ratio = np.sum(brown_mask > 0) / (h * w)

    # Blue (water)
    blue_mask = cv2.inRange(hsv, np.array([90, 50, 50]), np.array([130, 255, 255]))
    blue_ratio = np.sum(blue_mask > 0) / (h * w)

    # Green (vegetation/trees)
    green_mask = cv2.inRange(hsv, np.array([35, 40, 40]), np.array([85, 255, 255]))
    green_ratio = np.sum(green_mask > 0) / (h * w)

    # Bright spots (lights/reflection)
    bright_ratio = np.mean(gray > 220)

    scores = {
        "Pothole": dark_ratio * 3 + brown_ratio * 2,
        "Water Leakage": blue_ratio * 4,
        "Garbage": brown_ratio * 1.5 + dark_ratio,
        "Fallen Tree": green_ratio * 3,
        "Broken Streetlight": bright_ratio * 4,
        "Damaged Road": brown_ratio * 2 + dark_ratio,
    }

    best = max(scores, key=scores.get)
    raw_score = scores[best]
    if raw_score < 0.05:
        return "Other", 45

    confidence = min(92, int(50 + raw_score * 200))
    return best, confidence


def classify_with_yolo(image_path):
    """Try YOLOv8 if model weights are available."""
    try:
        from ultralytics import YOLO

        model_path = os.path.join(os.path.dirname(__file__), "weights", "civic_yolo.pt")
        if not os.path.exists(model_path):
            return None

        model = YOLO(model_path)
        results = model(image_path, verbose=False)
        if results and results[0].boxes is not None and len(results[0].boxes):
            cls_id = int(results[0].boxes.cls[0])
            conf = float(results[0].boxes.conf[0]) * 100
            names = results[0].names
            category = names.get(cls_id, "Other")
            return category, int(conf)
    except Exception:
        pass
    return None


def classify_with_gemini(image_path, description):
    """Optional Gemini Vision API."""
    api_key = Config.GEMINI_API_KEY
    if not api_key:
        return None

    try:
        import base64
        import urllib.request

        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        prompt = (
            "Analyze this civic issue image. Return ONLY valid JSON with keys: "
            'category (one of: Pothole, Garbage, Water Leakage, Broken Streetlight, '
            'Damaged Road, Fallen Tree, Other), severity (Low/Medium/High), confidence (0-100). '
            f"Description context: {description}"
        )

        payload = json.dumps(
            {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {
                                "inline_data": {
                                    "mime_type": "image/jpeg",
                                    "data": image_data,
                                }
                            },
                        ]
                    }
                ]
            }
        ).encode("utf-8")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-1.5-flash:generateContent?key={api_key}"
        )
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())

        text = data["candidates"][0]["content"]["parts"][0]["text"]
        match = re.search(r"\{[^}]+\}", text)
        if match:
            result = json.loads(match.group())
            return result
    except Exception:
        pass
    return None


def classify_issue(image_path=None, description=""):
    """Main entry: combine NLP, CV, optional YOLO/Gemini."""
    text_cat, text_conf = classify_from_text(description)

    img_cat, img_conf = "Other", 0
    gemini_result = None

    if image_path and os.path.exists(image_path):
        gemini_result = classify_with_gemini(image_path, description)
        if gemini_result:
            category = gemini_result.get("category", text_cat)
            severity = gemini_result.get("severity", "Medium")
            confidence = gemini_result.get("confidence", 80)
        else:
            yolo = classify_with_yolo(image_path)
            if yolo:
                img_cat, img_conf = yolo
            else:
                img_cat, img_conf = classify_from_image(image_path)

            if img_conf > text_conf:
                category = img_cat
                confidence = img_conf
            else:
                category = text_cat
                confidence = text_conf
            severity = _severity_from_signals(category, description, img_conf)
    else:
        category = text_cat
        confidence = text_conf
        severity = _severity_from_signals(category, description, text_conf)

    if gemini_result:
        severity = gemini_result.get("severity", severity)

    department = Config.DEPARTMENT_MAP.get(category, "General Services")
    priority_score = _compute_priority(severity, confidence, description)

    return {
        "category": category,
        "severity": severity,
        "confidence": confidence,
        "department": department,
        "priority_score": priority_score,
    }


def _severity_from_signals(category, description, confidence):
    text = description.lower()
    high_words = ["urgent", "danger", "flooding", "accident", "school", "hospital", "blocking"]
    if any(w in text for w in high_words):
        return "High"
    if category in ("Water Leakage", "Fallen Tree") and confidence > 70:
        return "High"
    if confidence > 80:
        return "Medium"
    return "Low" if confidence < 60 else "Medium"


def _compute_priority(severity, confidence, description):
    severity_map = {"Low": 1, "Medium": 2, "High": 3}
    base = severity_map.get(severity, 2) * 30
    conf_bonus = confidence * 0.3
    text_bonus = 10 if any(w in description.lower() for w in ["school", "hospital", "main road"]) else 0
    return min(100, int(base + conf_bonus + text_bonus))
