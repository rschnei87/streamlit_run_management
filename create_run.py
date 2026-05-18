import streamlit as st

from api_client import API_BASE_URL, start_run
from run_config_definitions import SCRIPT_CONFIGS


SCRIPT_OPTIONS = list(SCRIPT_CONFIGS)


def next_step_id() -> int:
    st.session_state.next_step_id += 1
    return st.session_state.next_step_id


def render_field(field: dict):
    field_type = field["type"]
    key = field["key"]
    label = field["label"]
    default = field.get("default")

    if field_type == "text":
        return st.text_input(label, value=str(default or ""), key=key)
    if field_type == "number":
        return st.number_input(
            label,
            min_value=field.get("min"),
            max_value=field.get("max"),
            value=default,
            step=field.get("step", 1),
            key=key,
        )
    if field_type == "checkbox":
        return st.checkbox(label, value=bool(default), key=key)
    if field_type == "select":
        options = field["options"]
        default_index = options.index(default) if default in options else 0
        return st.selectbox(label, options, index=default_index, key=key)

    raise ValueError(f"Unsupported field type: {field_type}")


def ensure_steps() -> None:
    if "next_step_id" not in st.session_state:
        st.session_state.next_step_id = 0
    if "run_steps" not in st.session_state:
        st.session_state.run_steps = [
            {"id": next_step_id(), "script_name": "process_1.py"}
        ]


def add_step() -> None:
    st.session_state.run_steps.append(
        {"id": next_step_id(), "script_name": "process_1.py"}
    )


def delete_step(step_id: int) -> None:
    if len(st.session_state.run_steps) == 1:
        return
    st.session_state.run_steps = [
        step for step in st.session_state.run_steps if step["id"] != step_id
    ]


st.title("Create Runs")

ensure_steps()

submitted_steps = []
for index, step in enumerate(st.session_state.run_steps, start=1):
    st.subheader(f"Step {index}")
    select_key = f"step_{step['id']}_script"
    script_name = st.selectbox(
        "Script",
        SCRIPT_OPTIONS,
        format_func=lambda name: SCRIPT_CONFIGS[name]["label"],
        index=SCRIPT_OPTIONS.index(step["script_name"]),
        key=select_key,
    )
    step["script_name"] = script_name
    script_config = SCRIPT_CONFIGS[script_name]
    config = {
        field["key"]: render_field({**field, "key": f"step_{step['id']}_{field['key']}"})
        for field in script_config["fields"]
    }
    submitted_steps.append({"script_name": script_name, "config": config})
    st.json({"script_name": script_name, "config": config})

left, right = st.columns([1, 4])
with left:
    if st.button("Add Step"):
        add_step()
        st.rerun()
with right:
    step_ids = [step["id"] for step in st.session_state.run_steps]
    if len(step_ids) > 1:
        labels = {
            step["id"]: f"Step {index}: {SCRIPT_CONFIGS[step['script_name']]['label']}"
            for index, step in enumerate(st.session_state.run_steps, start=1)
        }
        delete_id = st.selectbox(
            "Delete Step",
            step_ids,
            format_func=lambda step_id: labels[step_id],
        )
        if st.button("Delete Selected Step"):
            delete_step(delete_id)
            st.rerun()

submitted = st.button("▶ Start Run", type="primary", width="stretch")

if submitted:
    try:
        run = start_run(submitted_steps)
    except Exception as exc:
        st.error(f"Could not start run through {API_BASE_URL}: {exc}")
    else:
        st.success(f"Started run #{run['id']} with {len(run['steps'])} steps.")
        st.write(
            {
                "id": run["id"],
                "status": run["status"],
                "command": run["command"],
                "steps": [
                    {
                        "position": step["position"],
                        "script": step["script_name"],
                        "status": step["status"],
                    }
                    for step in run["steps"]
                ],
            }
        )
