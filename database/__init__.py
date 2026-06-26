import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from bson import ObjectId

from config import Config

BASE_DIR = Path(__file__).resolve().parent.parent
SQLITE_PATH = BASE_DIR / "database" / "community.db"

_use_sqlite = os.getenv("USE_SQLITE", "auto")
_db = None
_sqlite_conn = None


def _should_use_sqlite():
    global _use_sqlite
    if _use_sqlite == "true":
        return True
    if _use_sqlite == "false":
        return False
    # auto: try MongoDB, fall back to SQLite
    try:
        from pymongo import MongoClient

        client = MongoClient(Config.MONGODB_URI, serverSelectionTimeoutMS=1500)
        client.server_info()
        client.close()
        return False
    except Exception:
        return True


def using_sqlite():
    return _should_use_sqlite()


def get_db():
    global _db, _sqlite_conn
    if _should_use_sqlite():
        if _sqlite_conn is None:
            _sqlite_conn = sqlite3.connect(str(SQLITE_PATH), check_same_thread=False)
            _sqlite_conn.row_factory = sqlite3.Row
            _init_sqlite(_sqlite_conn)
        return SQLiteDB(_sqlite_conn)

    if _db is None:
        from pymongo import MongoClient

        _client = MongoClient(Config.MONGODB_URI)
        _db = _client.get_default_database()
        _ensure_mongo_indexes(_db)
    return _db


def _ensure_mongo_indexes(db):
    db.users.create_index("email", unique=True)
    db.issues.create_index([("location", "2dsphere")])
    db.issues.create_index([("status", 1), ("created_at", -1)])
    db.issues.create_index([("category", 1)])
    db.verifications.create_index([("issue_id", 1), ("user_id", 1)], unique=True)


def _init_sqlite(conn):
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            points INTEGER DEFAULT 0,
            reports_count INTEGER DEFAULT 0,
            verifications_count INTEGER DEFAULT 0,
            badge TEXT DEFAULT 'New Citizen',
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS issues (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            title TEXT,
            description TEXT,
            category TEXT,
            severity TEXT,
            confidence INTEGER,
            department TEXT,
            image_path TEXT,
            latitude REAL,
            longitude REAL,
            address TEXT,
            status TEXT,
            verification_score INTEGER DEFAULT 0,
            verification_count INTEGER DEFAULT 0,
            upvotes INTEGER DEFAULT 0,
            downvotes INTEGER DEFAULT 0,
            priority_score INTEGER DEFAULT 50,
            duplicate_of TEXT,
            assigned_officer TEXT,
            resolution_image TEXT,
            audit_trail TEXT,
            created_at TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS verifications (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            issue_id TEXT,
            vote TEXT,
            comment TEXT,
            created_at TEXT,
            UNIQUE(user_id, issue_id)
        );
        """
    )
    conn.commit()


class SQLiteDB:
    """Minimal MongoDB-like wrapper for SQLite."""

    def __init__(self, conn):
        self.conn = conn
        self.users = SQLiteCollection(conn, "users", "user")
        self.issues = SQLiteCollection(conn, "issues", "issue")
        self.verifications = SQLiteCollection(conn, "verifications", "verification")


class SQLiteCollection:
    def __init__(self, conn, table, kind):
        self.conn = conn
        self.table = table
        self.kind = kind

    def insert_one(self, doc):
        from database.sqlite_adapter import doc_to_row, new_id

        row_id = doc.get("_id") or new_id()
        doc["_id"] = row_id
        row = doc_to_row(self.kind, doc)
        cols = ", ".join(row.keys())
        placeholders = ", ".join("?" for _ in row)
        self.conn.execute(
            f"INSERT INTO {self.table} ({cols}) VALUES ({placeholders})", tuple(row.values())
        )
        self.conn.commit()

        class Result:
            inserted_id = row_id

        return Result()

    def find_one(self, query):
        from database.sqlite_adapter import row_to_doc, build_where

        where, params = build_where(self.kind, query)
        sql = f"SELECT * FROM {self.table}"
        if where:
            sql += f" WHERE {where}"
        sql += " LIMIT 1"
        row = self.conn.execute(sql, params).fetchone()
        return row_to_doc(self.kind, row) if row else None

    def find(self, query=None):
        from database.sqlite_adapter import SQLiteCursor, build_where

        where, params = build_where(self.kind, query or {})
        sql = f"SELECT * FROM {self.table}"
        if where:
            sql += f" WHERE {where}"
        return SQLiteCursor(self.conn, self.kind, sql, params)

    def update_one(self, query, update):
        from database.sqlite_adapter import apply_update, build_where

        doc = self.find_one(query)
        if not doc:
            return
        apply_update(doc, update)
        from database.sqlite_adapter import doc_to_row

        row = doc_to_row(self.kind, doc)
        row_id = row.pop("id", None)
        sets = ", ".join(f"{k}=?" for k in row)
        self.conn.execute(
            f"UPDATE {self.table} SET {sets} WHERE id=?", (*row.values(), row_id)
        )
        self.conn.commit()

    def count_documents(self, query=None):
        from database.sqlite_adapter import build_where

        where, params = build_where(self.kind, query or {})
        sql = f"SELECT COUNT(*) FROM {self.table}"
        if where:
            sql += f" WHERE {where}"
        return self.conn.execute(sql, params).fetchone()[0]

    def create_index(self, *args, **kwargs):
        pass

    def aggregate(self, pipeline):
        from database.sqlite_adapter import sqlite_aggregate

        return sqlite_aggregate(self.conn, self.table, pipeline)


def serialize_doc(doc):
    if doc is None:
        return None
    result = {}
    for key, value in doc.items():
        if isinstance(value, ObjectId):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()
        else:
            result[key] = value
    return result


def to_object_id(value):
    if isinstance(value, ObjectId):
        return value
    return ObjectId(value) if len(str(value)) == 24 else value
