"""Tiny database layer: Postgres (Neon) when DATABASE_URL is set, else a local SQLite file.

q(sql, args)  -> list of dict rows      one(sql, args) -> dict or None      x(sql, args) -> rows changed
Write SQL with ? placeholders; they become %s for Postgres.
"""
import os
import sqlite3
import threading
import time

URL = (os.environ.get("DATABASE_URL") or "").strip()
PG = URL.startswith(("postgres://", "postgresql://"))
KIND = "postgres" if PG else "sqlite"

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY, username TEXT NOT NULL, uname_lc TEXT NOT NULL UNIQUE, pw TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user', rating INTEGER NOT NULL DEFAULT 1200,
        disabled INTEGER NOT NULL DEFAULT 0, created BIGINT NOT NULL, last_seen BIGINT)""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY, user_id TEXT NOT NULL, created BIGINT NOT NULL, expires BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS games (
        id TEXT PRIMARY KEY, mode TEXT NOT NULL, creator_id TEXT, white_id TEXT, black_id TEXT,
        engine_level INTEGER, learn INTEGER NOT NULL DEFAULT 0, timed INTEGER NOT NULL DEFAULT 0,
        w_ms BIGINT, b_ms BIGINT, w_inc BIGINT, b_inc BIGINT, w_left BIGINT, b_left BIGINT, turn_at BIGINT,
        moves TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, result TEXT, reason TEXT, creator_color TEXT,
        w_rating INTEGER, b_rating INTEGER, w_delta INTEGER, b_delta INTEGER, takebacks INTEGER NOT NULL DEFAULT 0,
        created BIGINT NOT NULL, started BIGINT, ended BIGINT)""",
    "CREATE INDEX IF NOT EXISTS games_white ON games (white_id)",
    "CREATE INDEX IF NOT EXISTS games_black ON games (black_id)",
    "CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user_id)",
    """CREATE TABLE IF NOT EXISTS media (
        id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, kind TEXT NOT NULL, game_id TEXT, mime TEXT NOT NULL,
        size INTEGER NOT NULL, data BYTEA NOT NULL, created BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS chat (
        id TEXT PRIMARY KEY, game_id TEXT NOT NULL, user_id TEXT NOT NULL, kind TEXT NOT NULL,
        text TEXT, media_id TEXT, created BIGINT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS chat_game ON chat (game_id, created)",
    # people: who follows whom, who blocked whom, and how far each person has read each direct chat
    """CREATE TABLE IF NOT EXISTS follows (
        follower_id TEXT NOT NULL, followee_id TEXT NOT NULL, created BIGINT NOT NULL,
        PRIMARY KEY (follower_id, followee_id))""",
    "CREATE INDEX IF NOT EXISTS follows_followee ON follows (followee_id)",
    """CREATE TABLE IF NOT EXISTS blocks (
        blocker_id TEXT NOT NULL, blocked_id TEXT NOT NULL, created BIGINT NOT NULL,
        PRIMARY KEY (blocker_id, blocked_id))""",
    # Jackaroo games: seats is a JSON list (user id, "bot" or null); state is the whole game as JSON
    """CREATE TABLE IF NOT EXISTS jk_games (
        id TEXT PRIMARY KEY, layout TEXT NOT NULL, mode TEXT NOT NULL, quick INTEGER NOT NULL DEFAULT 0,
        learn INTEGER NOT NULL DEFAULT 0, creator_id TEXT NOT NULL, seats TEXT NOT NULL, status TEXT NOT NULL,
        winner INTEGER, reason TEXT, state TEXT, created BIGINT NOT NULL, started BIGINT, ended BIGINT, updated BIGINT)""",
    "CREATE INDEX IF NOT EXISTS jk_status ON jk_games (status)",
    """CREATE TABLE IF NOT EXISTS jk_players (
        game_id TEXT NOT NULL, user_id TEXT NOT NULL, PRIMARY KEY (game_id, user_id))""",
    "CREATE INDEX IF NOT EXISTS jk_players_user ON jk_players (user_id)",
    """CREATE TABLE IF NOT EXISTS dm_reads (
        user_id TEXT NOT NULL, room TEXT NOT NULL, last_read BIGINT NOT NULL, PRIMARY KEY (user_id, room))""",
]

# columns added after the first version: added to existing databases at start-up
COLUMNS = [
    ("users", "display_name", "TEXT"), ("users", "bio", "TEXT"), ("users", "country", "TEXT"),
    ("users", "fav_opening", "TEXT"), ("users", "fav_player", "TEXT"), ("users", "avatar_id", "TEXT"),
    ("games", "coach", "TEXT"),
    ("games", "start_fen", "TEXT"), ("games", "edited", "INTEGER"),
]

if PG:
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    # min_size=0 + short max_idle: no connection stays open while nobody plays, so Neon's compute can
    # sleep (it suspends after 5 idle minutes) and the free plan's monthly compute hours last.
    # Connections are checked before use because Neon closes idle ones.
    pool = ConnectionPool(URL, min_size=0, max_size=4, max_idle=60, open=False,
                          kwargs={"row_factory": dict_row, "autocommit": True},
                          check=ConnectionPool.check_connection)
else:
    PATH = os.environ.get("SQLITE_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "local.db")
    conn = sqlite3.connect(PATH, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    lock = threading.Lock()


def _pg(sql):
    return sql.replace("?", "%s")


def q(sql, args=()):
    if PG:
        with pool.connection() as c:
            cur = c.execute(_pg(sql), args)
            return cur.fetchall() if cur.description else []
    with lock:
        cur = conn.execute(sql, args)
        return [dict(r) for r in cur.fetchall()] if cur.description else []


def one(sql, args=()):
    rows = q(sql, args)
    return rows[0] if rows else None


def x(sql, args=()):
    if PG:
        with pool.connection() as c:
            return c.execute(_pg(sql), args).rowcount
    with lock:
        return conn.execute(sql, args).rowcount


def init():
    if PG:
        pool.open(wait=True, timeout=60)
    for s in SCHEMA:
        x(s)
    for table, col, kind in COLUMNS:
        if PG:
            x(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {kind}")
        elif col not in [r["name"] for r in q(f"PRAGMA table_info({table})")]:
            x(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")


def close():
    if PG:
        pool.close()


def now_ms():
    return int(time.time() * 1000)
