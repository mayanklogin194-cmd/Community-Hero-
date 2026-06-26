from datetime import datetime

from database import get_db, serialize_doc, to_object_id


class Verification:
    @staticmethod
    def create(user_id, issue_id, vote, comment=""):
        db = get_db()
        doc = {
            "user_id": str(user_id),
            "issue_id": str(issue_id),
            "vote": vote,
            "comment": comment.strip(),
            "created_at": datetime.utcnow(),
        }
        try:
            db.verifications.insert_one(doc)
            return True
        except Exception:
            return False

    @staticmethod
    def has_verified(user_id, issue_id):
        doc = get_db().verifications.find_one(
            {"user_id": str(user_id), "issue_id": str(issue_id)}
        )
        return doc is not None

    @staticmethod
    def for_issue(issue_id):
        cursor = get_db().verifications.find({"issue_id": str(issue_id)}).sort("created_at", -1)
        return [serialize_doc(v) for v in cursor]
