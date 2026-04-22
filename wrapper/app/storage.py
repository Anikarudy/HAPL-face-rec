from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import time
from typing import Optional

import psycopg


@dataclass(frozen=True)
class Enrollment:
    doctor_id: str
    image_id: str
    enrolled_at: str


class EnrollmentStore:
    def __init__(self, database_url: str):
        self._database_url = database_url
        self._init_db()

    def _init_db(self) -> None:
        last_error: Exception | None = None
        for _ in range(30):
            try:
                with psycopg.connect(self._database_url) as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            CREATE TABLE IF NOT EXISTS enrollments (
                                doctor_id TEXT PRIMARY KEY,
                                image_id TEXT NOT NULL,
                                enrolled_at TEXT NOT NULL
                            )
                            """
                        )
                    conn.commit()
                return
            except Exception as e:
                last_error = e
                time.sleep(1)
        # If we can't initialize after retries, bubble up for visibility.
        raise last_error  # type: ignore[misc]

    def upsert_enrollment(self, doctor_id: str, image_id: str) -> Enrollment:
        enrolled_at = datetime.now(timezone.utc).isoformat()
        with psycopg.connect(self._database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO enrollments (doctor_id, image_id, enrolled_at)
                    VALUES (%s, %s, %s)
                    ON CONFLICT(doctor_id)
                    DO UPDATE SET image_id=EXCLUDED.image_id, enrolled_at=EXCLUDED.enrolled_at
                    """,
                    (doctor_id, image_id, enrolled_at),
                )
            conn.commit()
        return Enrollment(doctor_id=doctor_id, image_id=image_id, enrolled_at=enrolled_at)

    def get_enrollment(self, doctor_id: str) -> Optional[Enrollment]:
        with psycopg.connect(self._database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doctor_id, image_id, enrolled_at FROM enrollments WHERE doctor_id = %s",
                    (doctor_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return Enrollment(
                    doctor_id=row[0],
                    image_id=row[1],
                    enrolled_at=row[2],
                )
