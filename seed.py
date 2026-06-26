"""Seed demo data for hackathon presentation."""

from datetime import datetime, timedelta
import random

from database import get_db
from models.user_model import User


DEMO_ISSUES = [
    {
        "title": "Large pothole on Main Street",
        "description": "Deep pothole near school crossing causing traffic slowdown",
        "category": "Pothole",
        "severity": "High",
        "lat": 28.6140,
        "lng": 77.2095,
        "status": "Community Verified",
    },
    {
        "title": "Garbage pile near park",
        "description": "Uncollected garbage attracting stray animals",
        "category": "Garbage",
        "severity": "Medium",
        "lat": 28.6125,
        "lng": 77.2080,
        "status": "Assigned",
    },
    {
        "title": "Water leakage on Central Park road",
        "description": "Water leakage causing flooding on the sidewalk",
        "category": "Water Leakage",
        "severity": "High",
        "lat": 28.6155,
        "lng": 77.2105,
        "status": "In Progress",
    },
    {
        "title": "Broken streetlight on Oak Avenue",
        "description": "Street light not working, area is very dark at night",
        "category": "Broken Streetlight",
        "severity": "Medium",
        "lat": 28.6110,
        "lng": 77.2070,
        "status": "AI Validated",
    },
    {
        "title": "Fallen tree blocking footpath",
        "description": "Large branch fallen after storm, blocking pedestrian path",
        "category": "Fallen Tree",
        "severity": "High",
        "lat": 28.6160,
        "lng": 77.2110,
        "status": "Resolved",
    },
]


def seed():
    db = get_db()

    if db.users.count_documents({}) > 0:
        print("Database already has data. Skipping seed.")
        return

    print("Seeding demo data...")

    users = []
    for name, email in [
        ("Priya Sharma", "priya@demo.com"),
        ("Rahul Verma", "rahul@demo.com"),
        ("Anita Desai", "anita@demo.com"),
    ]:
        u = User.create(name, email, "demo123")
        users.append(u)
        User.add_points(u["_id"], random.randint(20, 150))

    for i, demo in enumerate(DEMO_ISSUES):
        reporter = users[i % len(users)]
        db.issues.insert_one(
            {
                "user_id": reporter["_id"],
                "title": demo["title"],
                "description": demo["description"],
                "category": demo["category"],
                "severity": demo["severity"],
                "confidence": random.randint(75, 95),
                "department": demo["category"],
                "image_path": None,
                "location": {
                    "type": "Point",
                    "coordinates": [demo["lng"], demo["lat"]],
                },
                "address": "Demo Location, New Delhi",
                "status": demo["status"],
                "verification_score": random.randint(60, 95),
                "verification_count": random.randint(3, 20),
                "upvotes": random.randint(5, 25),
                "downvotes": random.randint(0, 3),
                "priority_score": random.randint(50, 90),
                "duplicate_of": None,
                "assigned_officer": "Officer Singh" if demo["status"] != "AI Validated" else None,
                "resolution_image": None,
                "audit_trail": [
                    {"action": "Reported", "by": reporter["name"], "at": datetime.utcnow().isoformat(), "note": "Issue reported"},
                    {"action": "AI Validated", "by": "AI Engine", "at": datetime.utcnow().isoformat(), "note": f"Classified as {demo['category']}"},
                ],
                "created_at": datetime.utcnow() - timedelta(days=random.randint(1, 30)),
                "updated_at": datetime.utcnow(),
            }
        )

    print("Done! Demo users (password: demo123):")
    for u in users:
        print(f"  - {u['email']}")


if __name__ == "__main__":
    seed()
