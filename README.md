# Streamlit Run Manager

This app stores submitted runs in `runs.db`. The Streamlit UI talks to the
FastAPI backend, and the backend enqueues runs in SQLite. A separate worker
process claims queued runs and executes their configured steps one at a time.

## Run the app

Install dependencies, then start the API and Streamlit UI:

```bash
pip install -r requirements.txt
./run_app.sh
```

## Run the worker

Start the worker in a separate terminal from this directory:

```bash
python3 worker.py
```

The worker polls `runs.db` for the oldest `queued` run. It claims one run with a
SQLite `BEGIN IMMEDIATE` transaction, marks it `running`, executes each step,
and then marks the run `succeeded` or `failed`.

## Statuses

- `queued`: submitted and waiting for a worker.
- `running`: claimed by a worker and currently executing.
- `succeeded`: all steps exited with code `0`.
- `failed`: a step exited nonzero, timed out, or could not start.
- `cancelled`: cancelled from the UI before completion.

## Logs

Run and step logs are written under `run_outputs/`.

- Step stdout: `run_outputs/run_<run_id>_step_<position>.log`
- Step stderr: `run_outputs/run_<run_id>_step_<position>.err.log`

Queue size is controlled with `MAX_QUEUE_SIZE` and defaults to `25`. Per-step
timeout is controlled with `JOB_TIMEOUT_SECONDS` and defaults to `3600`.
