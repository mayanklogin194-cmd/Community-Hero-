import json
import math
import uuid
from datetime import datetime


def new_id():
    return uuid.uuid4().hex[:24]


def doc_to_row(kind, doc):
    if kind == "user":
        return {
            "id": str(doc["_id"]),
            "name": doc["name"],
            "email": doc["email"],
            "password": doc["password"],
            "points": doc.get("points", 0),
            "reports_count": doc.get("reports_count", 0),
            "verifications_count": doc.get("verifications_count", 0),
            "badge": doc.get("badge", "New Citizen"),
            "created_at": _dt(doc.get("created_at")),
        }
    if kind == "issue":
        coords = doc.get("location", {}).get("coordinates", [0, 0])
        return {
            "id": str(doc["_id"]),
            "user_id": doc.get("user_id"),
            "title": doc.get("title", ""),
            "description": doc.get("description", ""),
            "category": doc.get("category", "Other"),
            "severity": doc.get("severity", "Medium"),
            "confidence": doc.get("confidence", 0),
            "department": doc.get("department", ""),
            "image_path": doc.get("image_path"),
            "latitude": coords[1] if len(coords) > 1 else 0,
            "longitude": coords[0] if coords else 0,
            "address": doc.get("address", ""),
            "status": doc.get("status", "Reported"),
            "verification_score": doc.get("verification_score", 0),
            "verification_count": doc.get("verification_count", 0),
            "upvotes": doc.get("upvotes", 0),
            "downvotes": doc.get("downvotes", 0),
            "priority_score": doc.get("priority_score", 50),
            "duplicate_of": doc.get("duplicate_of"),
            "assigned_officer": doc.get("assigned_officer"),
            "resolution_image": doc.get("resolution_image"),
            "audit_trail": json.dumps(doc.get("audit_trail", [])),
            "created_at": _dt(doc.get("created_at")),
            "updated_at": _dt(doc.get("updated_at")),
        }
    return {
        "id": str(doc.get("_id", new_id())),
        "user_id": doc.get("user_id"),
        "issue_id": doc.get("issue_id"),
        "vote": doc.get("vote"),
        "comment": doc.get("comment", ""),
        "created_at": _dt(doc.get("created_at")),
    }


def row_to_doc(kind, row):
    if not row:
        return None
    d = dict(row)
    if kind == "user":
        return {
            "_id": d["id"],
            "name": d["name"],
            "email": d["email"],
            "password": d["password"],
            "points": d["points"],
            "reports_count": d["reports_count"],
            "verifications_count": d["verifications_count"],
            "badge": d["badge"],
            "created_at": d["created_at"],
        }
    if kind == "issue":
        return {
            "_id": d["id"],
            "user_id": d["user_id"],
            "title": d["title"],
            "description": d["description"],
            "category": d["category"],
            "severity": d["severity"],
            "confidence": d["confidence"],
            "department": d["department"],
            "image_path": d["image_path"],
            "location": {"type": "Point", "coordinates": [d["longitude"], d["latitude"]]},
            "address": d["address"],
            "status": d["status"],
            "verification_score": d["verification_score"],
            "verification_count": d["verification_count"],
            "upvotes": d["upvotes"],
            "downvotes": d["downvotes"],
            "priority_score": d["priority_score"],
            "duplicate_of": d["duplicate_of"],
            "assigned_officer": d["assigned_officer"],
            "resolution_image": d["resolution_image"],
            "audit_trail": json.loads(d["audit_trail"] or "[]"),
            "created_at": d["created_at"],
            "updated_at": d["updated_at"],
        }
    return {
        "_id": d["id"],
        "user_id": d["user_id"],
        "issue_id": d["issue_id"],
        "vote": d["vote"],
        "comment": d["comment"],
        "created_at": d["created_at"],
    }


def build_where(kind, query):
    parts, params = [], []
    for key, value in query.items():
        if key == "_id":
            parts.append("id = ?")
            params.append(str(value))
        elif key == "email":
            parts.append("email = ?")
            params.append(value)
        elif key == "user_id":
            parts.append("user_id = ?")
            params.append(str(value))
        elif key == "issue_id":
            parts.append("issue_id = ?")
            params.append(str(value))
        elif key == "category":
            parts.append("category = ?")
            params.append(value)
        elif key == "status":
            parts.append("status = ?")
            params.append(value)
        elif key == "location" and "$near" in value:
            pass  # handled separately in find_nearby
        elif key == "status" and isinstance(value, dict) and "$nin" in value:
            placeholders = ", ".join("?" for _ in value["$nin"])
            parts.append(f"status NOT IN ({placeholders})")
            params.extend(value["$nin"])
    return " AND ".join(parts), params


def apply_update(doc, update):
    if "$set" in update:
        for k, v in update["$set"].items():
            if k == "location":
                doc["location"] = v
            else:
                doc[k] = v
    if "$inc" in update:
        for k, v in update["$inc"].items():
            doc[k] = doc.get(k, 0) + v
    if "$push" in update:
        for k, v in update["$push"].items():
            doc.setdefault(k, [])
            if isinstance(v, dict) and "$each" in v:
                doc[k].extend(v["$each"])
            else:
                doc[k].append(v)


class SQLiteCursor:
    def __init__(self, conn, kind, sql, params):
        self.conn = conn
        self.kind = kind
        self.sql = sql
        self.params = params
        self._sort = None
        self._limit = None

    def sort(self, key, direction=-1):
        if isinstance(key, list):
            col = key[0][0]
            direction = key[0][1]
        else:
            col = key
        col_map = {"created_at": "created_at", "points": "points"}
        col = col_map.get(col, col)
        self._sort = f" ORDER BY {col} {'DESC' if direction == -1 else 'ASC'}"
        return self

    def limit(self, n):
        self._limit = n
        return self

    def __iter__(self):
        sql = self.sql
        if self._sort:
            sql += self._sort
        if self._limit:
            sql += f" LIMIT {self._limit}"
        for row in self.conn.execute(sql, self.params):
            yield row_to_doc(self.kind, row)


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000
    p = math.pi / 180
    a = (
        0.5
        - math.cos((lat2 - lat1) * p) / 2
        + math.cos(lat1 * p) * math.cos(lat2 * p) * (1 - math.cos((lon2 - lon1) * p)) / 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def find_nearby_sqlite(conn, longitude, latitude, radius_meters=200):
    rows = conn.execute("SELECT * FROM issues").fetchall()
    results = []
    for row in rows:
        doc = row_to_doc("issue", row)
        if doc["status"] in ("Resolved", "Citizen Confirmed"):
            continue
        coords = doc["location"]["coordinates"]
        dist = haversine_m(latitude, longitude, coords[1], coords[0])
        if dist <= radius_meters:
            results.append((dist, doc))
    results.sort(key=lambda x: x[0])
    return [d for _, d in results[:10]]


def sqlite_aggregate(conn, table, pipeline):
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table}")]
    if not pipeline:
        return rows

    stage = pipeline[0]
    if "$group" in stage:
        groups = {}
        for row in rows:
            group_id = stage["$group"]["_id"]
            if isinstance(group_id, str) and group_id.startswith("$"):
                key = row.get(group_id[1:], "unknown")
            elif isinstance(group_id, dict):
                key_parts = []
                for gk, gv in group_id.items():
                    if isinstance(gv, dict) and "$arrayElemAt" in gv:
                        field = gv["$arrayElemAt"][0].replace("$location.coordinates", "longitude")
                        if "latitude" in str(gv):
                            key_parts.append(round(row.get("latitude", 0), 2))
                        else:
                            key_parts.append(row.get("longitude", 0))
                    elif isinstance(gv, str) and gv.startswith("$"):
                        key_parts.append(row.get(gv[1:], ""))
                key = tuple(key_parts) if len(key_parts) > 1 else key_parts[0]
            else:
                key = "all"

            if key not in groups:
                groups[key] = {"_id": key, "count": 0}
            groups[key]["count"] += 1

        result = list(groups.values())
        if len(pipeline) > 1 and "$sort" in pipeline[1]:
            result.sort(key=lambda x: x["count"], reverse=True)
        if len(pipeline) > 2 and "$limit" in pipeline[2]:
            result = result[: pipeline[2]["$limit"]]
        # reshape for category+lat grouping
        formatted = []
        for g in result:
            if isinstance(g["_id"], tuple):
                formatted.append({"_id": {"category": g["_id"][0] if isinstance(g["_id"][0], str) else "", "lat": g["_id"][-1]}, "count": g["count"]})
            elif isinstance(g["_id"], str):
                formatted.append({"_id": g["_id"], "count": g["count"]})
            else:
                formatted.append(g)
        return formatted
    return rows


def _dt(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return value or datetime.utcnow().isoformat()
