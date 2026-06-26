from datetime import datetime

from bson import ObjectId

from config import Config
from database import get_db, serialize_doc, to_object_id


class Issue:
    @staticmethod
    def create(user_id, data, ai_result, duplicate_of=None):
        db = get_db()
        issue = {
            "user_id": str(user_id),
            "title": data.get("title", "").strip(),
            "description": data.get("description", "").strip(),
            "category": ai_result.get("category", "Other"),
            "severity": ai_result.get("severity", "Medium"),
            "confidence": ai_result.get("confidence", 0),
            "department": ai_result.get("department", "General Services"),
            "image_path": data.get("image_path"),
            "location": {
                "type": "Point",
                "coordinates": [float(data["longitude"]), float(data["latitude"])],
            },
            "address": data.get("address", ""),
            "status": "AI Validated" if not duplicate_of else "Reported",
            "verification_score": 0,
            "verification_count": 0,
            "upvotes": 0,
            "downvotes": 0,
            "priority_score": ai_result.get("priority_score", 50),
            "duplicate_of": str(duplicate_of) if duplicate_of else None,
            "assigned_officer": None,
            "resolution_image": None,
            "audit_trail": [
                {
                    "action": "Reported",
                    "by": str(user_id),
                    "at": datetime.utcnow().isoformat(),
                    "note": "Issue reported by citizen",
                },
                {
                    "action": "AI Validated",
                    "by": "AI Engine",
                    "at": datetime.utcnow().isoformat(),
                    "note": f"Classified as {ai_result.get('category')} with {ai_result.get('confidence')}% confidence",
                },
            ],
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        result = db.issues.insert_one(issue)
        issue["_id"] = result.inserted_id
        return serialize_doc(issue)

    @staticmethod
    def find_by_id(issue_id):
        doc = get_db().issues.find_one({"_id": to_object_id(issue_id)})
        return serialize_doc(doc)

    @staticmethod
    def find_all(filters=None, limit=100):
        query = filters or {}
        cursor = get_db().issues.find(query).sort("created_at", -1).limit(limit)
        return [serialize_doc(i) for i in cursor]

    @staticmethod
    def find_nearby(longitude, latitude, radius_meters=200):
        from database import get_db, using_sqlite

        if using_sqlite():
            from database.sqlite_adapter import find_nearby_sqlite

            docs = find_nearby_sqlite(get_db().conn, longitude, latitude, radius_meters)
            return [serialize_doc(i) for i in docs]

        db = get_db()
        cursor = db.issues.find(
            {
                "location": {
                    "$near": {
                        "$geometry": {"type": "Point", "coordinates": [longitude, latitude]},
                        "$maxDistance": radius_meters,
                    }
                },
                "status": {"$nin": ["Resolved", "Citizen Confirmed"]},
            }
        ).limit(10)
        return [serialize_doc(i) for i in cursor]

    @staticmethod
    def update_status(issue_id, status, by, note=""):
        db = get_db()
        entry = {
            "action": status,
            "by": by,
            "at": datetime.utcnow().isoformat(),
            "note": note,
        }
        db.issues.update_one(
            {"_id": to_object_id(issue_id)},
            {
                "$set": {"status": status, "updated_at": datetime.utcnow()},
                "$push": {"audit_trail": entry},
            },
        )

    @staticmethod
    def assign_officer(issue_id, officer_name):
        db = get_db()
        db.issues.update_one(
            {"_id": to_object_id(issue_id)},
            {
                "$set": {
                    "assigned_officer": officer_name,
                    "status": "Assigned",
                    "updated_at": datetime.utcnow(),
                },
                "$push": {
                    "audit_trail": {
                        "action": "Assigned",
                        "by": "System",
                        "at": datetime.utcnow().isoformat(),
                        "note": f"Assigned to {officer_name}",
                    }
                },
            },
        )

    @staticmethod
    def add_verification(issue_id, vote):
        db = get_db()
        issue = db.issues.find_one({"_id": to_object_id(issue_id)})
        if not issue:
            return None

        upvotes = issue.get("upvotes", 0)
        downvotes = issue.get("downvotes", 0)
        if vote == "up":
            upvotes += 1
        else:
            downvotes += 1

        total = upvotes + downvotes
        verification_score = round((upvotes / total) * 100) if total else 0
        verification_count = total

        updates = {
            "upvotes": upvotes,
            "downvotes": downvotes,
            "verification_score": verification_score,
            "verification_count": verification_count,
            "updated_at": datetime.utcnow(),
        }

        if verification_score >= 70 and verification_count >= 3:
            updates["status"] = "Community Verified"
            audit = {
                "action": "Community Verified",
                "by": "Community",
                "at": datetime.utcnow().isoformat(),
                "note": f"Verified by {verification_count} residents (Trust: {verification_score}%)",
            }
            db.issues.update_one(
                {"_id": to_object_id(issue_id)},
                {"$set": updates, "$push": {"audit_trail": audit}},
            )
        else:
            db.issues.update_one({"_id": to_object_id(issue_id)}, {"$set": updates})

        return Issue.find_by_id(issue_id)

    @staticmethod
    def resolve(issue_id, resolution_image=None):
        db = get_db()
        updates = {"status": "Resolved", "updated_at": datetime.utcnow()}
        if resolution_image:
            updates["resolution_image"] = resolution_image
        db.issues.update_one(
            {"_id": to_object_id(issue_id)},
            {
                "$set": updates,
                "$push": {
                    "audit_trail": {
                        "action": "Resolved",
                        "by": "Authority",
                        "at": datetime.utcnow().isoformat(),
                        "note": "Issue marked as resolved",
                    }
                },
            },
        )

    @staticmethod
    def stats():
        db = get_db()
        total = db.issues.count_documents({})
        resolved = db.issues.count_documents({"status": {"$in": ["Resolved", "Citizen Confirmed"]}})
        pending = total - resolved
        pipeline = [
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        by_category = list(db.issues.aggregate(pipeline))
        pipeline_status = [
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        ]
        by_status = list(db.issues.aggregate(pipeline_status))
        return {
            "total": total,
            "resolved": resolved,
            "pending": pending,
            "resolution_rate": round((resolved / total) * 100, 1) if total else 0,
            "by_category": by_category,
            "by_status": by_status,
        }

    @staticmethod
    def for_map(filters=None):
        query = filters or {}
        issues = Issue.find_all(query, limit=500)
        geojson = {"type": "FeatureCollection", "features": []}
        for issue in issues:
            coords = issue.get("location", {}).get("coordinates", [0, 0])
            geojson["features"].append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": coords},
                    "properties": {
                        "id": issue["_id"],
                        "title": issue.get("title", ""),
                        "category": issue.get("category", ""),
                        "severity": issue.get("severity", ""),
                        "status": issue.get("status", ""),
                        "priority_score": issue.get("priority_score", 0),
                    },
                }
            )
        return geojson
