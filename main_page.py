import streamlit as st

from api_client import API_BASE_URL, list_runs


st.title("Run Manager")

try:
    runs = list_runs()
except Exception as exc:
    st.error(f"FastAPI is not reachable at {API_BASE_URL}: {exc}")
    st.stop()

running_count = sum(1 for run in runs if run["status"] == "running")
completed_count = sum(1 for run in runs if run["status"] == "completed")
failed_count = sum(1 for run in runs if run["status"] == "failed")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Runs", len(runs))
col2.metric("Running", running_count)
col3.metric("Completed", completed_count)
col4.metric("Failed", failed_count)

if runs:
    latest = runs[0]
    st.subheader("Latest Run")
    st.write(
        {
            "id": latest["id"],
            "script": latest["script_name"],
            "status": latest["status"],
            "pid": latest["pid"],
            "started_at": latest["started_at"],
            "finished_at": latest["finished_at"],
        }
    )
else:
    st.info("No runs have been created yet.")
