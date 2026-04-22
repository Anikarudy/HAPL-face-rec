from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Enrollment:
    doctor_id: str
    image_id: str
    enrolled_at: str


class EnrollmentStore:
    def __init__(self, db_path: str):
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS enrollments (
                    doctor_id TEXT PRIMARY KEY,
                    image_id TEXT NOT NULL,
                    enrolled_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def upsert_enrollment(self, doctor_id: str, image_id: str) -> Enrollment:
        enrolled_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO enrollments (doctor_id, image_id, enrolled_at)
                VALUES (?, ?, ?)
                ON CONFLICT(doctor_id)
                DO UPDATE SET image_id=excluded.image_id, enrolled_at=excluded.enrolled_at
                """,
                (doctor_id, image_id, enrolled_at),
            )
            conn.commit()
        return Enrollment(doctor_id=doctor_id, image_id=image_id, enrolled_at=enrolled_at)

    def get_enrollment(self, doctor_id: str) -> Optional[Enrollment]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT doctor_id, image_id, enrolled_at FROM enrollments WHERE doctor_id = ?",
                (doctor_id,),
            ).fetchone()
            if not row:
                return None
            return Enrollment(
                doctor_id=row["doctor_id"],
                image_id=row["image_id"],
                enrolled_at=row["enrolled_at"],
            )
