import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _bootstrap  # noqa: F401,E402
import streamlit as st  # noqa: E402

from _ui import get_db_session, inject_theme  # noqa: E402

st.set_page_config(page_title="Documents - FactoryMind AI", page_icon="\U0001F4C4", layout="wide")
inject_theme()
st.title("\U0001F4C4 Documents")
st.caption("Search maintenance manuals, troubleshooting guides, and safety procedures.")

from app.rag.search import search_manual  # noqa: E402

query = st.text_input("Search query", placeholder="e.g. vibration increasing before shutdown")

if query:
    db = get_db_session()
    try:
        results = search_manual(db, query)
        if not results:
            st.write("No results.")
        for r in results:
            st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{r.document_title}**")
            c2.markdown(f'<span class="fm-mono" style="font-size:11px;color:var(--text-muted)">similarity {r.similarity:.3f}</span>', unsafe_allow_html=True)
            st.write(r.chunk)
            st.markdown("</div>", unsafe_allow_html=True)
    finally:
        db.close()
