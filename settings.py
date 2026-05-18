import streamlit as st

from api_client import API_BASE_URL


st.title("Settings")

st.text_input("FastAPI URL", value=API_BASE_URL, disabled=True)
st.caption("Set FASTAPI_URL before starting Streamlit to point at a different backend.")
