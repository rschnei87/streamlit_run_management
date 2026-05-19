import streamlit as st
import time

from api_client import API_BASE_URL, list_runs, terminate_run


st.title("View Runs")

try:
    runs = list_runs()
except Exception as exc:
    st.error(f"FastAPI is not reachable at {API_BASE_URL}: {exc}")
    st.stop()

active_count = sum(1 for run in runs if run["status"] in {"queued", "running"})
auto_refresh = st.toggle("Auto-refresh while runs are active", value=active_count > 0)

if st.button("Refresh Runs"):
    st.rerun()

if not runs:
    st.info("No runs have been created yet.")
    st.stop()

summary_rows = [
    {
        "id": run["id"],
        "script": run["script_name"],
        "steps": len(run["steps"]),
        "status": run["status"],
        "pid": run["pid"],
        "created_at": run["created_at"],
        "exit_code": run["exit_code"],
        "stdout_path": run["stdout_path"],
        "stderr_path": run["stderr_path"],
        "started_at": run["started_at"],
        "finished_at": run["finished_at"],
    }
    for run in runs
]
st.dataframe(summary_rows, hide_index=True, width="stretch")

run_labels = [
    f"#{run['id']} | {len(run['steps']) or 1} step(s) | {run['status']} | PID {run['pid']}"
    for run in runs
]
selected_label = st.selectbox("Run Output", run_labels)
selected_run = runs[run_labels.index(selected_label)]

col1, col2 = st.columns([1, 4])
with col1:
    st.metric("Status", selected_run["status"])
with col2:
    if selected_run["status"] in {"queued", "running"}:
        if st.button("Cancel Run"):
            terminate_run(selected_run["id"])
            st.rerun()

st.subheader("Config")
st.json(selected_run["config"])

if selected_run["steps"]:
    st.subheader("Steps")
    for step in selected_run["steps"]:
        with st.expander(
            f"Step {step['position']}: {step['script_name']} | {step['status']}",
            expanded=step["status"] == "running",
        ):
            st.write(
                {
                    "pid": step["pid"],
                    "exit_code": step["exit_code"],
                    "command": step["command"],
                    "stdout_path": step["stdout_path"],
                    "stderr_path": step["stderr_path"],
                    "error_message": step["error_message"],
                    "started_at": step["started_at"],
                    "finished_at": step["finished_at"],
                }
            )
            st.json(step["config"])
            st.code(step["output"] or "No output captured yet.", language="text")
else:
    st.subheader("Output")
    st.code(selected_run["output"] or "No output captured yet.", language="text")

if auto_refresh and active_count > 0:
    time.sleep(2)
    st.rerun()
