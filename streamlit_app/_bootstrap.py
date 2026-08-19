"""
Makes the existing backend/app/* package importable from Streamlit, and
bridges st.secrets -> os.environ so app.core.config.Settings (pydantic-
settings, reads from env vars) picks up the same values whether you're
running locally with a .env file or deployed on Streamlit Community Cloud
with secrets configured in the dashboard.

Import this FIRST, before importing anything from `app.*`, in every
Streamlit page -- env vars have to be set before Settings() is constructed
(and get_settings() is lru_cached, so the first import anywhere in the
process wins).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
for p in (_BACKEND_DIR, _REPO_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# st.secrets is only populated when a secrets.toml exists (locally) or
# secrets are configured in the Streamlit Cloud dashboard. Locally, if
# you're running via `streamlit run` with backend/.env already set up,
# this is a no-op -- os.environ already has what it needs, and
# setdefault() won't override it.
try:
    for key, value in st.secrets.items():
        os.environ.setdefault(key, str(value))
except Exception:
    # No secrets.toml present (e.g. plain local run against backend/.env) -- fine.
    pass

# FACTORYMIND_DATA_DIR: same env var the Docker image uses (see
# backend/app/rag/ingest.py) to find data/manuals regardless of cwd.
if "FACTORYMIND_DATA_DIR" not in os.environ:
    os.environ["FACTORYMIND_DATA_DIR"] = str(Path(__file__).resolve().parent.parent / "data")
