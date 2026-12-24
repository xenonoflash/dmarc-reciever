"""SQLite: thread-local соединения, WAL, инициализация схемы."""
import pathlib
import sqlite3
import threading

from . import config

_local = threading.local()


def get_db() -> sqlite3.Connection:
    conn = getattr(_local, 'conn', None)
    if conn is None:
        pathlib.Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(config.DB_PATH, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA busy_timeout=30000')
        _local.conn = conn
    return conn


def init_db():
    pathlib.Path(config.RAW_DIR).mkdir(parents=True, exist_ok=True)
    schema = (pathlib.Path(__file__).parent / 'schema.sql').read_text(encoding='utf-8')
    conn = get_db()
    conn.executescript(schema)
    # миграции для существующих баз (CREATE IF NOT EXISTS не добавляет колонки)
    for table, col in (('ip_info', 'org_name'), ('whois_cache', 'net_range'),
                       ('trusted', 'cidr')):
        cols = [r['name'] for r in conn.execute('PRAGMA table_info(%s)' % table)]
        if col not in cols:
            conn.execute('ALTER TABLE %s ADD COLUMN %s TEXT' % (table, col))
    # trusted: старый CHECK-констрейнт не пускает kind='rdns' — пересоздаём таблицу
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='trusted'").fetchone()
    if sql and "kind='rdns'" not in (sql['sql'] or ''):
        rows = [dict(r) for r in conn.execute('SELECT * FROM trusted')]
        conn.execute('DROP TABLE trusted')
        conn.executescript(
            "CREATE TABLE IF NOT EXISTS trusted ("
            "  id       INTEGER PRIMARY KEY AUTOINCREMENT,"
            "  kind     TEXT NOT NULL CHECK (kind IN ('ip','cidr','domain','rdns')),"
            "  value    TEXT NOT NULL UNIQUE,"
            "  cidr     TEXT,"
            "  note     TEXT,"
            "  added_at TEXT);")
        for r in rows:
            conn.execute('INSERT INTO trusted(id, kind, value, cidr, note, added_at) '
                         'VALUES(?,?,?,?,?,?)',
                         (r.get('id'), r.get('kind'), r.get('value'), r.get('cidr'),
                          r.get('note'), r.get('added_at')))
        print('[db] trusted пересоздана с kind=rdns, перенесено строк:', len(rows))
    conn.commit()
