"""
SQLite database layer for YTShow
"""

import sqlite3
import os
from pathlib import Path


DATA_DIR = Path(os.path.expanduser("~/.local/share/ytshow"))
DB_PATH = DATA_DIR / "ytshow.db"
DOWNLOADS_DIR = DATA_DIR / "downloads"
THUMBS_DIR = DATA_DIR / "thumbs"


class Database:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
        THUMBS_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS shows (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                playlist_id TEXT    UNIQUE NOT NULL,
                title       TEXT    NOT NULL,
                channel     TEXT,
                description TEXT,
                thumbnail   TEXT,
                episode_count INTEGER DEFAULT 0,
                added_at    TEXT    DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS episodes (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                show_id     INTEGER NOT NULL REFERENCES shows(id),
                video_id    TEXT    UNIQUE NOT NULL,
                title       TEXT    NOT NULL,
                description TEXT,
                thumbnail   TEXT,
                duration    INTEGER,
                position    INTEGER,
                local_path  TEXT,
                watched     INTEGER DEFAULT 0,
                watch_progress INTEGER DEFAULT 0,
                added_at    TEXT    DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_episodes_show ON episodes(show_id);
            CREATE INDEX IF NOT EXISTS idx_episodes_pos  ON episodes(show_id, position);
        """)
        self.conn.commit()

    # ── Shows ────────────────────────────────────────────────────────────────

    def add_show(self, playlist_id, title, channel, description, thumbnail):
        cur = self.conn.execute(
            """INSERT OR REPLACE INTO shows
               (playlist_id, title, channel, description, thumbnail)
               VALUES (?,?,?,?,?)""",
            (playlist_id, title, channel, description, thumbnail),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_shows(self):
        return self.conn.execute(
            "SELECT * FROM shows ORDER BY added_at DESC"
        ).fetchall()

    def get_show(self, show_id):
        return self.conn.execute(
            "SELECT * FROM shows WHERE id=?", (show_id,)
        ).fetchone()

    def delete_show(self, show_id):
        self.conn.execute("DELETE FROM episodes WHERE show_id=?", (show_id,))
        self.conn.execute("DELETE FROM shows WHERE id=?", (show_id,))
        self.conn.commit()

    def update_show_count(self, show_id, count):
        self.conn.execute(
            "UPDATE shows SET episode_count=? WHERE id=?", (count, show_id)
        )
        self.conn.commit()

    # ── Episodes ─────────────────────────────────────────────────────────────

    def upsert_episode(self, show_id, video_id, title, description, thumbnail, duration, position):
        self.conn.execute(
            """INSERT INTO episodes
               (show_id, video_id, title, description, thumbnail, duration, position)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(video_id) DO UPDATE SET
               title=excluded.title, thumbnail=excluded.thumbnail,
               duration=excluded.duration, position=excluded.position""",
            (show_id, video_id, title, description, thumbnail, duration, position),
        )
        self.conn.commit()

    def get_episodes(self, show_id):
        return self.conn.execute(
            "SELECT * FROM episodes WHERE show_id=? ORDER BY position",
            (show_id,),
        ).fetchall()

    def get_episode(self, episode_id):
        return self.conn.execute(
            "SELECT * FROM episodes WHERE id=?", (episode_id,)
        ).fetchone()

    def set_episode_downloaded(self, video_id, local_path):
        self.conn.execute(
            "UPDATE episodes SET local_path=? WHERE video_id=?",
            (local_path, video_id),
        )
        self.conn.commit()

    def set_watch_progress(self, video_id, progress, watched=False):
        self.conn.execute(
            "UPDATE episodes SET watch_progress=?, watched=? WHERE video_id=?",
            (int(progress), 1 if watched else 0, video_id),
        )
        self.conn.commit()

    def get_downloads_dir(self):
        return DOWNLOADS_DIR

    def get_thumbs_dir(self):
        return THUMBS_DIR
