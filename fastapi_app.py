import os
import json
import signal
import sqlite3
import subprocess
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from run_config_definitions import ALLOWED_SCRIPTS


APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "runs.db"
OUTPUT_DIR = APP_DIR / "run_outputs"
CONFIG_DIR = APP_DIR / "run_configs"

app = FastAPI(title="Run Manager API")


class RunStepRequest(BaseModel):
    script_name: str
    config: dict = Field(default_factory=dict)


class CreateRunRequest(BaseModel):
    script_name: str = "process_1.py"
    config: dict = Field(default_factory=dict)
    steps: list[RunStepRequest] | None = None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    CONFIG_DIR.mkdir(exist_ok=True)
    with db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                script_name TEXT NOT NULL,
                command TEXT NOT NULL,
                pid INTEGER,
                status TEXT NOT NULL,
                return_code INTEGER,
                output_path TEXT NOT NULL,
                config_path TEXT,
                config_json TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(runs)").fetchall()
        }
        if "config_path" not in columns:
            conn.execute("ALTER TABLE runs ADD COLUMN config_path TEXT")
        if "config_json" not in columns:
            conn.execute("ALTER TABLE runs ADD COLUMN config_json TEXT")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS run_steps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                script_name TEXT NOT NULL,
                command TEXT NOT NULL,
                pid INTEGER,
                status TEXT NOT NULL,
                return_code INTEGER,
                output_path TEXT NOT NULL,
                config_path TEXT NOT NULL,
                config_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES runs (id)
            )
            """
        )


def rows_to_steps(rows: list[sqlite3.Row]) -> list[dict]:
    steps = []
    for row in rows:
        output_path = Path(row["output_path"])
        output = ""
        if output_path.exists():
            output = output_path.read_text(errors="replace")
        steps.append(
            {
                "id": row["id"],
                "run_id": row["run_id"],
                "position": row["position"],
                "script_name": row["script_name"],
                "command": row["command"],
                "pid": row["pid"],
                "status": row["status"],
                "return_code": row["return_code"],
                "output": output,
                "config": json.loads(row["config_json"] or "{}"),
                "config_path": row["config_path"],
                "created_at": row["created_at"],
                "started_at": row["started_at"],
                "finished_at": row["finished_at"],
                "updated_at": row["updated_at"],
            }
        )
    return steps


def row_to_run(row: sqlite3.Row) -> dict:
    output_path = Path(row["output_path"])
    output = ""
    if output_path.exists():
        output = output_path.read_text(errors="replace")

    with db_connection() as conn:
        step_rows = conn.execute(
            "SELECT * FROM run_steps WHERE run_id = ? ORDER BY position",
            (row["id"],),
        ).fetchall()
    steps = rows_to_steps(step_rows)
    if not output and steps:
        output = "\n".join(
            f"--- Step {step['position']}: {step['script_name']} ---\n{step['output']}"
            for step in steps
            if step["output"]
        )

    return {
        "id": row["id"],
        "script_name": row["script_name"],
        "command": row["command"],
        "pid": row["pid"],
        "status": row["status"],
        "return_code": row["return_code"],
        "output": output,
        "config": json.loads(row["config_json"] or "{}"),
        "config_path": row["config_path"],
        "steps": steps,
        "created_at": row["created_at"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "updated_at": row["updated_at"],
    }


def update_run_complete(run_id: int, return_code: int) -> None:
    status = "completed" if return_code == 0 else "failed"
    now = utc_now()
    with db_connection() as conn:
        conn.execute(
            """
            UPDATE runs
            SET status = ?, return_code = ?, finished_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, return_code, now, now, run_id),
        )


def update_step(
    step_id: int,
    status: str,
    pid: int | None = None,
    return_code: int | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
) -> None:
    with db_connection() as conn:
        current = conn.execute(
            "SELECT * FROM run_steps WHERE id = ?",
            (step_id,),
        ).fetchone()
        conn.execute(
            """
            UPDATE run_steps
            SET status = ?, pid = ?, return_code = ?, started_at = ?, finished_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                status,
                pid if pid is not None else current["pid"],
                return_code if return_code is not None else current["return_code"],
                started_at if started_at is not None else current["started_at"],
                finished_at if finished_at is not None else current["finished_at"],
                utc_now(),
                step_id,
            ),
        )


def execute_run_steps(run_id: int) -> None:
    with db_connection() as conn:
        steps = conn.execute(
            "SELECT * FROM run_steps WHERE run_id = ? ORDER BY position",
            (run_id,),
        ).fetchall()

    final_return_code = 0
    for step in steps:
        started_at = utc_now()
        output_file = Path(step["output_path"]).open("w")
        try:
            process = subprocess.Popen(
                [sys.executable, step["script_name"], "--config", step["config_path"]],
                cwd=APP_DIR,
                stdout=output_file,
                stderr=subprocess.STDOUT,
                text=True,
                start_new_session=True,
            )
            update_step(step["id"], "running", pid=process.pid, started_at=started_at)
            with db_connection() as conn:
                conn.execute(
                    "UPDATE runs SET pid = ?, updated_at = ? WHERE id = ?",
                    (process.pid, started_at, run_id),
                )
            return_code = process.wait()
        except OSError:
            return_code = 1
        finally:
            output_file.close()

        finished_at = utc_now()
        step_status = "completed" if return_code == 0 else "failed"
        update_step(
            step["id"],
            step_status,
            return_code=return_code,
            finished_at=finished_at,
        )
        if return_code != 0:
            final_return_code = return_code
            break

    update_run_complete(run_id, final_return_code)


def is_process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def refresh_running_runs() -> None:
    now = utc_now()
    with db_connection() as conn:
        running = conn.execute(
            "SELECT id, pid FROM runs WHERE status = 'running' AND pid IS NOT NULL"
        ).fetchall()
        for row in running:
            step_count = conn.execute(
                "SELECT COUNT(*) AS count FROM run_steps WHERE run_id = ?",
                (row["id"],),
            ).fetchone()["count"]
            active_step_count = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM run_steps
                WHERE run_id = ? AND status IN ('pending', 'running')
                """,
                (row["id"],),
            ).fetchone()["count"]
            if step_count and active_step_count:
                continue
            if not is_process_alive(row["pid"]):
                conn.execute(
                    """
                    UPDATE runs
                    SET status = 'completed', finished_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (now, now, row["id"]),
                )


@app.on_event("startup")
def startup() -> None:
    init_db()
    refresh_running_runs()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/runs")
def create_run(request: CreateRunRequest) -> dict:
    init_db()
    requested_steps = request.steps or [
        RunStepRequest(script_name=request.script_name, config=request.config)
    ]
    if not requested_steps:
        raise HTTPException(status_code=400, detail="At least one step is required")

    for step in requested_steps:
        if step.script_name not in ALLOWED_SCRIPTS:
            raise HTTPException(status_code=400, detail="Unsupported script_name")
        script_path = APP_DIR / step.script_name
        if not script_path.exists():
            raise HTTPException(status_code=404, detail=f"Script not found: {step.script_name}")

    now = utc_now()
    run_config = [
        {"script_name": step.script_name, "config": step.config}
        for step in requested_steps
    ]
    config_json = json.dumps(run_config, indent=2, sort_keys=True)
    command = " && ".join(
        f"{sys.executable} {step.script_name} --config <step_config>"
        for step in requested_steps
    )
    with db_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO runs (
                script_name, command, status, output_path, config_json, created_at, updated_at
            )
            VALUES (?, ?, 'running', ?, ?, ?, ?)
            """,
            ("pipeline", command, "", config_json, now, now),
        )
        run_id = cursor.lastrowid
        output_path = OUTPUT_DIR / f"run_{run_id}.log"
        config_path = CONFIG_DIR / f"run_{run_id}.json"
        conn.execute(
            """
            UPDATE runs
            SET output_path = ?, config_path = ?, started_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (str(output_path), str(config_path), now, now, run_id),
        )
        for position, step in enumerate(requested_steps, start=1):
            step_config_json = json.dumps(step.config, indent=2, sort_keys=True)
            step_output_path = OUTPUT_DIR / f"run_{run_id}_step_{position}.log"
            step_config_path = CONFIG_DIR / f"run_{run_id}_step_{position}.json"
            step_command = f"{sys.executable} {step.script_name} --config {step_config_path}"
            conn.execute(
                """
                INSERT INTO run_steps (
                    run_id, position, script_name, command, status, output_path,
                    config_path, config_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    position,
                    step.script_name,
                    step_command,
                    str(step_output_path),
                    str(step_config_path),
                    step_config_json,
                    now,
                    now,
                ),
            )
            step_config_path.write_text(step_config_json)

    config_path.write_text(config_json)

    thread = threading.Thread(
        target=execute_run_steps,
        args=(run_id,),
        daemon=True,
    )
    thread.start()

    with db_connection() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()

    return row_to_run(row)


@app.get("/runs")
def list_runs() -> list[dict]:
    init_db()
    refresh_running_runs()
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
    return [row_to_run(row) for row in rows]


@app.get("/runs/{run_id}")
def get_run(run_id: int) -> dict:
    init_db()
    refresh_running_runs()
    with db_connection() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return row_to_run(row)


@app.post("/runs/{run_id}/refresh")
def refresh_run(run_id: int) -> dict:
    init_db()
    refresh_running_runs()
    return get_run(run_id)


@app.post("/runs/{run_id}/terminate")
def terminate_run(run_id: int) -> dict:
    init_db()
    with db_connection() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if row["status"] != "running" or row["pid"] is None:
        return row_to_run(row)

    try:
        os.killpg(row["pid"], signal.SIGTERM)
    except ProcessLookupError:
        pass

    now = utc_now()
    with db_connection() as conn:
        conn.execute(
            """
            UPDATE runs
            SET status = 'terminated', finished_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (now, now, run_id),
        )
        conn.execute(
            """
            UPDATE run_steps
            SET status = 'terminated', finished_at = ?, updated_at = ?
            WHERE run_id = ? AND status IN ('pending', 'running')
            """,
            (now, now, run_id),
        )
        updated = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return row_to_run(updated)
