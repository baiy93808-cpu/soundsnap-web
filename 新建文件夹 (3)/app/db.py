"""SQLite 连接与初始化：建表 + 写入演示账号"""

import sqlite3
from datetime import datetime

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user',
    is_active     INTEGER NOT NULL DEFAULT 1,
    api_token     TEXT UNIQUE,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recognitions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    filename        TEXT NOT NULL,
    predicted_label TEXT NOT NULL,
    confidence      REAL NOT NULL,
    top_json        TEXT NOT NULL,
    urgent          INTEGER NOT NULL DEFAULT 0,
    feedback        INTEGER,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
"""

SEED_USERS = [
    ("admin", "admin123", "张老师", "admin"),
    ("demo", "123456", "体验用户", "user"),
]


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    # 只在首次启动时写入演示账号
    if db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 0:
        for username, pwd, name, role in SEED_USERS:
            db.execute(
                "INSERT INTO users (username, password_hash, display_name, role, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (username, generate_password_hash(pwd), name, role, now_str()),
            )
    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
