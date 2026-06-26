from datetime import datetime

from bson import ObjectId
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db, serialize_doc, to_object_id


class User:
    @staticmethod
    def create(name, email, password):
        db = get_db()
        user = {
            "name": name,
            "email": email.lower().strip(),
            "password": generate_password_hash(password),
            "points": 0,
            "reports_count": 0,
            "verifications_count": 0,
            "badge": "Local Watcher",
            "created_at": datetime.utcnow(),
        }
        result = db.users.insert_one(user)
        user["_id"] = result.inserted_id
        return serialize_doc(user)

    @staticmethod
    def find_by_email(email):
        doc = get_db().users.find_one({"email": email.lower().strip()})
        return serialize_doc(doc)

    @staticmethod
    def find_by_id(user_id):
        doc = get_db().users.find_one({"_id": to_object_id(user_id)})
        return serialize_doc(doc)

    @staticmethod
    def verify_password(stored_hash, password):
        return check_password_hash(stored_hash, password)

    @staticmethod
    def add_points(user_id, points):
        db = get_db()
        db.users.update_one({"_id": to_object_id(user_id)}, {"$inc": {"points": points}})
        user = db.users.find_one({"_id": to_object_id(user_id)})
        badge = User._badge_for_points(user["points"])
        if badge != user.get("badge"):
            db.users.update_one({"_id": to_object_id(user_id)}, {"$set": {"badge": badge}})

    @staticmethod
    def increment_stat(user_id, field):
        get_db().users.update_one({"_id": to_object_id(user_id)}, {"$inc": {field: 1}})

    @staticmethod
    def leaderboard(limit=10):
        cursor = get_db().users.find().sort("points", -1).limit(limit)
        return [serialize_doc(u) for u in cursor]

    @staticmethod
    def _badge_for_points(points):
        if points >= 500:
            return "Civic Champion"
        if points >= 200:
            return "Community Hero"
        if points >= 100:
            return "Community Guardian"
        if points >= 30:
            return "Local Watcher"
        return "New Citizen"

    @staticmethod
    def get_raw(user_id):
        return get_db().users.find_one({"_id": to_object_id(user_id)})
