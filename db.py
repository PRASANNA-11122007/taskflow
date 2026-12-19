import os
import sqlite3

from config import Config

DB_TYPE = Config.DB_TYPE
SQLITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "taskmanager.db")

if DB_TYPE == "mysql":
    import mysql.connector


def _connect(with_db=True):
    if DB_TYPE == "sqlite":
        return sqlite3.connect(SQLITE_PATH)
    params = dict(host=Config.DB_HOST, user=Config.DB_USER, password=Config.DB_PASSWORD)
    if with_db:
        params["database"] = Config.DB_NAME
    return mysql.connector.connect(**params)


def run(sql, params=(), fetch=None, commit=False):
    """Run one parameterised query. SQL is written with %s placeholders for both databases."""
    conn = _connect()
    try:
        if DB_TYPE == "sqlite":
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute(sql.replace("%s", "?"), params)
        else:
            cur = conn.cursor(dictionary=True)
            cur.execute(sql, params)
        result = None
        if fetch == "all":
            result = [dict(r) for r in cur.fetchall()]
        elif fetch == "one":
            row = cur.fetchone()
            result = dict(row) if row else None
        if commit:
            conn.commit()
            if fetch is None:
                result = cur.lastrowid
        return result
    finally:
        conn.close()


def _init_sqlite():
    pk, ts = "INTEGER PRIMARY KEY AUTOINCREMENT", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
    conn = sqlite3.connect(SQLITE_PATH)
    conn.execute(f"""CREATE TABLE IF NOT EXISTS users (
        id {pk}, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL, created_at {ts})""")
    conn.execute(f"""CREATE TABLE IF NOT EXISTS tasks (
        id {pk}, user_id INTEGER NOT NULL, title TEXT NOT NULL, description TEXT,
        priority TEXT NOT NULL DEFAULT 'medium', status TEXT NOT NULL DEFAULT 'todo',
        due_date TEXT, created_at {ts},
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""")
    conn.commit()
    conn.close()


def _init_mysql():
    conn = _connect(with_db=False)
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4")
    cur.execute(f"USE `{Config.DB_NAME}`")
    cur.execute("""CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100) NOT NULL,
        email VARCHAR(150) NOT NULL UNIQUE, password_hash VARCHAR(255) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP) CHARACTER SET utf8mb4""")
    cur.execute("""CREATE TABLE IF NOT EXISTS tasks (
        id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, title VARCHAR(150) NOT NULL,
        description TEXT, priority VARCHAR(10) NOT NULL DEFAULT 'medium',
        status VARCHAR(15) NOT NULL DEFAULT 'todo', due_date VARCHAR(10),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE) CHARACTER SET utf8mb4""")
    conn.commit()
    cur.close()
    conn.close()


def init_db():
    """Use MySQL when it works; otherwise fall back to SQLite so the app always runs."""
    global DB_TYPE
    if DB_TYPE == "mysql":
        try:
            _init_mysql()
            print("Database: MySQL connected.")
            return
        except Exception as exc:
            print(f"MySQL not available ({exc}). Using SQLite instead.")
            print("To use MySQL, put your MySQL password in .env (DB_PASSWORD=...) and start WAMP.")
            DB_TYPE = "sqlite"
    _init_sqlite()
    print("Database: SQLite.")
