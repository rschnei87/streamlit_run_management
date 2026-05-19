import os

import requests


API_BASE_URL = os.getenv("FASTAPI_URL", "http://localhost:8000").rstrip("/")


def api_url(path: str) -> str:
    return f"{API_BASE_URL}{path}"


def start_run(steps: list[dict]) -> dict:
    response = requests.post(
        api_url("/runs"),
        json={"steps": steps},
        timeout=10,
    )
    if response.status_code == 429:
        detail = response.json().get("detail", "Queue is full.")
        raise RuntimeError(detail)
    response.raise_for_status()
    return response.json()


def list_runs() -> list[dict]:
    response = requests.get(api_url("/runs"), timeout=10)
    response.raise_for_status()
    return response.json()


def terminate_run(run_id: int) -> dict:
    response = requests.post(api_url(f"/runs/{run_id}/terminate"), timeout=10)
    response.raise_for_status()
    return response.json()
