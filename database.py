#!/usr/bin/env python3
"""
Gestion de la base de données SQLite pour l'historique des téléchargements
"""

import sqlite3
import os
from datetime import datetime
from dataclasses import dataclass
from typing import Optional
from contextlib import contextmanager


DB_PATH = os.path.join(os.path.dirname(__file__), "downloads_history.db")


@dataclass
class DownloadRecord:
    id: int
    url: str
    title: str
    output_dir: str
    downloaded_path: str
    mode: str
    status: str
    filesize: int
    started_at: datetime
    completed_at: Optional[datetime]
    error: str


class DownloadDatabase:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        """Initialise la base de données avec les tables nécessaires"""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS downloads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    title TEXT,
                    output_dir TEXT,
                    downloaded_path TEXT,
                    mode TEXT,
                    status TEXT DEFAULT 'pending',
                    filesize INTEGER DEFAULT 0,
                    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP,
                    error TEXT
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_downloads_status ON downloads(status)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_downloads_started_at ON downloads(started_at)
            """)

    def add_download(self, url: str, title: str, output_dir: str, mode: str) -> int:
        """Ajoute un nouveau téléchargement et retourne son ID"""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO downloads (url, title, output_dir, mode, status, started_at)
                VALUES (?, ?, ?, ?, 'downloading', ?)
            """, (url, title, output_dir, mode, datetime.now()))
            return cursor.lastrowid

    def update_progress(self, download_id: int, status: str, downloaded_path: str = None,
                        filesize: int = None, error: str = None):
        """Met à jour le statut d'un téléchargement"""
        with self._get_connection() as conn:
            if status == 'completed':
                conn.execute("""
                    UPDATE downloads
                    SET status = ?, downloaded_path = ?, filesize = ?, completed_at = ?
                    WHERE id = ?
                """, (status, downloaded_path, filesize or 0, datetime.now(), download_id))
            elif status == 'error':
                conn.execute("""
                    UPDATE downloads
                    SET status = ?, error = ?, completed_at = ?
                    WHERE id = ?
                """, (status, error, datetime.now(), download_id))
            else:
                conn.execute("""
                    UPDATE downloads SET status = ? WHERE id = ?
                """, (status, download_id))

    def update_title(self, download_id: int, title: str):
        """Met à jour le titre d'un téléchargement"""
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE downloads SET title = ? WHERE id = ?
            """, (title, download_id))

    def get_history(self, limit: int = 100, offset: int = 0,
                    status_filter: str = None) -> list[DownloadRecord]:
        """Récupère l'historique des téléchargements"""
        with self._get_connection() as conn:
            if status_filter:
                cursor = conn.execute("""
                    SELECT * FROM downloads
                    WHERE status = ?
                    ORDER BY started_at DESC
                    LIMIT ? OFFSET ?
                """, (status_filter, limit, offset))
            else:
                cursor = conn.execute("""
                    SELECT * FROM downloads
                    ORDER BY started_at DESC
                    LIMIT ? OFFSET ?
                """, (limit, offset))

            return [self._row_to_record(row) for row in cursor.fetchall()]

    def get_download(self, download_id: int) -> Optional[DownloadRecord]:
        """Récupère un téléchargement par son ID"""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM downloads WHERE id = ?
            """, (download_id,))
            row = cursor.fetchone()
            return self._row_to_record(row) if row else None

    def search_history(self, query: str, limit: int = 50) -> list[DownloadRecord]:
        """Recherche dans l'historique par titre ou URL"""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM downloads
                WHERE title LIKE ? OR url LIKE ?
                ORDER BY started_at DESC
                LIMIT ?
            """, (f"%{query}%", f"%{query}%", limit))
            return [self._row_to_record(row) for row in cursor.fetchall()]

    def delete_record(self, download_id: int):
        """Supprime un enregistrement de l'historique"""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM downloads WHERE id = ?", (download_id,))

    def clear_history(self, status: str = None):
        """Efface l'historique (tout ou par statut)"""
        with self._get_connection() as conn:
            if status:
                conn.execute("DELETE FROM downloads WHERE status = ?", (status,))
            else:
                conn.execute("DELETE FROM downloads")

    def get_stats(self) -> dict:
        """Retourne des statistiques sur les téléchargements"""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed,
                    SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) as errors,
                    SUM(CASE WHEN status = 'completed' THEN filesize ELSE 0 END) as total_size
                FROM downloads
            """)
            row = cursor.fetchone()
            return {
                "total": row["total"] or 0,
                "completed": row["completed"] or 0,
                "errors": row["errors"] or 0,
                "total_size": row["total_size"] or 0
            }

    def _row_to_record(self, row: sqlite3.Row) -> DownloadRecord:
        """Convertit une ligne SQLite en DownloadRecord"""
        return DownloadRecord(
            id=row["id"],
            url=row["url"],
            title=row["title"] or "",
            output_dir=row["output_dir"] or "",
            downloaded_path=row["downloaded_path"] or "",
            mode=row["mode"] or "video",
            status=row["status"] or "pending",
            filesize=row["filesize"] or 0,
            started_at=datetime.fromisoformat(row["started_at"]) if row["started_at"] else datetime.now(),
            completed_at=datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None,
            error=row["error"] or ""
        )


# Instance globale
db = DownloadDatabase()
