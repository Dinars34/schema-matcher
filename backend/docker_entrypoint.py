"""Container entrypoint: wait for PostgreSQL + pgvector, ensure schema exists, then launch uvicorn."""

import os
import sys
import time

import catalogue


def wait_for_database(max_attempts: int = 30, delay_seconds: float = 1.5) -> None:
    last_err: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            conn = catalogue.connect(catalogue.DB_SCHEMA)
            try:
                catalogue.init_db(conn)
            finally:
                conn.close()
            print(f"[entrypoint] PostgreSQL & schema '{catalogue.DB_SCHEMA}' ready (attempt {attempt}).")
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"[entrypoint] Waiting for PostgreSQL ({attempt}/{max_attempts}): {exc}")
            time.sleep(delay_seconds)
    raise SystemExit(f"[entrypoint] Could not connect to PostgreSQL: {last_err}")


if __name__ == "__main__":
    wait_for_database()
    os.execvp(
        sys.executable,
        [sys.executable, "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"],
    )
