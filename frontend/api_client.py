"""
frontend/api_client.py
───────────────────────
Thin httpx wrapper so all Streamlit pages share the same backend URL.
"""

import streamlit as st
import httpx

TIMEOUT = 120.0   # seconds; debate can be slow


def _base() -> str:
    return st.session_state.get("backend_url", "http://localhost:8000")


def post(path: str, **kwargs):
    try:
        r = httpx.post(f"{_base()}{path}", timeout=TIMEOUT, **kwargs)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        st.error(f"API error {e.response.status_code}: {e.response.text[:300]}")
        return None
    except Exception as e:
        st.error(f"Connection error: {e}")
        return None


def get(path: str, **kwargs):
    try:
        r = httpx.get(f"{_base()}{path}", timeout=TIMEOUT, **kwargs)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        st.error(f"API error {e.response.status_code}: {e.response.text[:300]}")
        return None
    except Exception as e:
        st.error(f"Connection error: {e}")
        return None


def delete(path: str, **kwargs):
    try:
        r = httpx.delete(f"{_base()}{path}", timeout=30, **kwargs)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Error: {e}")
        return None
