"""SQLite connection lifecycle and schema management."""
import sqlite3
from flask import g, current_app
from pathlib import Path

def db():
    if 'db' not in g:
        g.db = sqlite3.connect(Path(current_app.instance_path) / 'civic.sqlite3', timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db

def close(_):
    if 'db' in g:
        g.db.close()

def init():
    db().executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('citizen','admin','officer')));
    CREATE TABLE IF NOT EXISTS complaints(id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, user_id INTEGER REFERENCES users(id), category TEXT NOT NULL, description TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, district TEXT NOT NULL, photo TEXT NOT NULL, department TEXT NOT NULL, status TEXT NOT NULL, score INTEGER NOT NULL, created TEXT NOT NULL, duplicate_ref TEXT);
    CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, complaint_id INTEGER REFERENCES complaints(id), actor INTEGER REFERENCES users(id), status TEXT, note TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor INTEGER, action TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS login_attempts(ip TEXT NOT NULL, created INTEGER NOT NULL);
    CREATE INDEX IF NOT EXISTS login_attempts_ip_time ON login_attempts(ip,created);
    CREATE INDEX IF NOT EXISTS complaint_user ON complaints(user_id);
    CREATE INDEX IF NOT EXISTS complaint_category_status ON complaints(category,status,created);
    CREATE INDEX IF NOT EXISTS history_complaint ON history(complaint_id);
    ''')
    columns = {r['name'] for r in db().execute('PRAGMA table_info(users)')}
    if 'active' not in columns: db().execute('ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))')
    if 'auth_version' not in columns: db().execute('ALTER TABLE users ADD COLUMN auth_version INTEGER NOT NULL DEFAULT 0')
    conn=db(); conn.commit()
    # Rebuild legacy CHECK constraint without changing user IDs or foreign keys.
    schema=conn.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()[0]
    if "'officer'" not in schema:
        conn.execute('PRAGMA foreign_keys=OFF')
        try:
            conn.execute('BEGIN IMMEDIATE')
            conn.execute("CREATE TABLE users_new(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('citizen','admin','officer')),active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),auth_version INTEGER NOT NULL DEFAULT 0)")
            conn.execute('INSERT INTO users_new SELECT id,name,email,password,role,active,auth_version FROM users')
            conn.execute('DROP TABLE users'); conn.execute('ALTER TABLE users_new RENAME TO users')
            if conn.execute('PRAGMA foreign_key_check').fetchone(): raise sqlite3.IntegrityError('Migration foreign key violation')
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally: conn.execute('PRAGMA foreign_keys=ON')
    if 'department' not in {r['name'] for r in conn.execute('PRAGMA table_info(users)')}:
        conn.execute('ALTER TABLE users ADD COLUMN department TEXT')
    if 'address' not in {r['name'] for r in conn.execute('PRAGMA table_info(complaints)')}:
        conn.execute("ALTER TABLE complaints ADD COLUMN address TEXT NOT NULL DEFAULT ''")
    if 'synthetic' not in {r['name'] for r in conn.execute('PRAGMA table_info(complaints)')}:
        conn.execute('ALTER TABLE complaints ADD COLUMN synthetic INTEGER NOT NULL DEFAULT 0')
    conn.executescript("""CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),ref TEXT NOT NULL,message TEXT NOT NULL,created TEXT NOT NULL,seen INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS notification_user ON notifications(user_id,seen);
    CREATE INDEX IF NOT EXISTS complaint_department ON complaints(department,status);""")
    conn.commit()

