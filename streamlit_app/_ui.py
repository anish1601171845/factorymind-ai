from __future__ import annotations

import streamlit as st

THEME_CSS = """
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Space+Grotesk:wght@500;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
:root {
    --bg-deep: #0f0a1e;
    --bg-panel: #1a1230;
    --bg-panel-raised: #221a3d;
    --border: #332a55;
    --text-primary: #eae6f7;
    --text-muted: #9d92c2;
    --accent-purple: #8b5cf6;
    --accent-cyan: #4fd6e0;
    --status-running: #34d399;
    --status-warning: #f2b84b;
    --status-down: #f2665a;
}
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background-color: var(--bg-deep); }
h1, h2, h3 { font-family: 'Space Grotesk', sans-serif !important; color: var(--text-primary) !important; }
.fm-mono { font-family: 'JetBrains Mono', monospace; }

.fm-kpi {
    background: var(--bg-panel);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 16px 18px;
}
.fm-kpi-label { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-muted); }
.fm-kpi-value { font-family: 'JetBrains Mono', monospace; font-size: 30px; font-weight: 700; margin-top: 4px; }
.fm-kpi-running { color: var(--status-running); }
.fm-kpi-warning { color: var(--status-warning); }
.fm-kpi-down { color: var(--status-down); }
.fm-kpi-default { color: var(--text-primary); }

.fm-badge {
    display: inline-flex; align-items: center; gap: 6px;
    font-family: 'JetBrains Mono', monospace; font-size: 12px; letter-spacing: 0.05em;
    padding: 3px 10px; border-radius: 4px;
}
.fm-badge-running { background: rgba(52,211,153,0.12); color: var(--status-running); }
.fm-badge-warning { background: rgba(242,184,75,0.12); color: var(--status-warning); }
.fm-badge-down { background: rgba(242,102,90,0.12); color: var(--status-down); }
.fm-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.fm-dot-running { background: var(--status-running); }
.fm-dot-warning { background: var(--status-warning); }
.fm-dot-down { background: var(--status-down); }

.fm-panel {
    background: var(--bg-panel);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 18px;
    margin-bottom: 12px;
}
.fm-evidence-support { color: var(--status-running); }
.fm-evidence-contra { color: var(--status-down); }
</style>
"""


def inject_theme():
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def kpi_card(label: str, value, tone: str = "default"):
    st.markdown(
        f'<div class="fm-kpi"><div class="fm-kpi-label">{label}</div>'
        f'<div class="fm-kpi-value fm-kpi-{tone}">{value}</div></div>',
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    label = status.upper()
    return f'<span class="fm-badge fm-badge-{status}"><span class="fm-dot fm-dot-{status}"></span>{label}</span>'


@st.cache_resource(show_spinner=False)
def get_engine():
    from app.database.session import engine

    return engine


@st.cache_resource(show_spinner=False)
def get_trained_classifier():
    """Train once per Streamlit server process (not per script rerun) -- this
    is the same classifier the backend's agent tools use, just cached at the
    Streamlit layer since there's no long-lived FastAPI process here to hold
    the module-level cache in app.tools.agent_tools."""
    from app.ml.root_cause_classifier import RootCauseClassifier, generate_training_examples

    X, y = generate_training_examples(n_per_class=30)
    clf = RootCauseClassifier()
    clf.fit(X, y)
    return clf


def get_db_session():
    """Fresh session per call -- Streamlit reruns the whole script on every
    interaction, so there's no request-scoped lifecycle to hook into like
    FastAPI's Depends(get_db). Caller is responsible for closing it."""
    from app.database.session import SessionLocal

    return SessionLocal()
