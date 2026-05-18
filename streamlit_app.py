import streamlit as st

st.set_page_config(page_title="Run Manager", page_icon="▶️", layout="wide")

# Define the pages
main_page = st.Page("main_page.py", title="Main Page", icon="🏠")
create_run = st.Page("create_run.py", title="Create Runs", icon="▶️")
view_runs = st.Page("view_runs.py", title="View Runs", icon="📋")
settings = st.Page("settings.py", title="Settings", icon="⚙️")

# Set up navigation
pg = st.navigation([main_page, create_run, view_runs, settings])

# Run the selected page
pg.run()
