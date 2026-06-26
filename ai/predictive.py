"""Simple predictive maintenance insights from historical issue data."""

from collections import defaultdict
from datetime import datetime

from database import get_db


def get_hotspots(limit=5):
    """Areas/categories with highest issue frequency."""
    db = get_db()
    pipeline = [
        {
            "$group": {
                "_id": {"category": "$category", "lat": {"$arrayElemAt": ["$location.coordinates", 1]}},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"count": -1}},
        {"$limit": limit * 3},
    ]
    results = list(db.issues.aggregate(pipeline))

    hotspots = []
    for r in results:
        cat = r["_id"]["category"]
        lat = round(r["_id"]["lat"], 2) if r["_id"]["lat"] else 0
        count = r["count"]
        risk = "High" if count >= 5 else "Medium" if count >= 3 else "Low"
        hotspots.append(
            {
                "area": f"Lat ~{lat}",
                "category": cat,
                "incident_count": count,
                "risk_level": risk,
                "prediction": _predict_message(cat, count),
            }
        )

    return hotspots[:limit]


def _predict_message(category, count):
    messages = {
        "Pothole": "Road likely to develop more potholes — schedule preventive resurfacing",
        "Water Leakage": "Repeated pipe failures expected — inspect water main",
        "Garbage": "Waste accumulation hotspot — increase collection frequency",
        "Fallen Tree": "Tree maintenance recommended before monsoon season",
    }
    base = messages.get(category, "Monitor area for recurring infrastructure issues")
    if count >= 5:
        return f"⚠️ {base}"
    return base


def monthly_trends():
    db = get_db()
    pipeline = [
        {
            "$group": {
                "_id": {
                    "month": {"$month": "$created_at"},
                    "year": {"$year": "$created_at"},
                },
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id.year": 1, "_id.month": 1}},
    ]
    return list(db.issues.aggregate(pipeline))
