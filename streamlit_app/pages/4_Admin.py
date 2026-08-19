import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _bootstrap  # noqa: F401,E402
import streamlit as st  # noqa: E402

from _ui import get_db_session, inject_theme  # noqa: E402

st.set_page_config(page_title="Admin - FactoryMind AI", page_icon="\U0001F6E0\uFE0F", layout="wide")
inject_theme()
st.title("\U0001F6E0\uFE0F Admin")

st.markdown("### Demo Data")
st.caption(
    "Generates 10 machines, 4 weeks of synthetic sensor history, maintenance records, "
    "and randomly assigns realistic incidents. All data is fictional / synthetic."
)
if st.button("\U0001F504 Load Demo Factory", type="primary"):
    from app.database.seed import run_seed
    from app.rag.ingest import ingest_all

    with st.spinner("Seeding database..."):
        run_seed(n_machines=10, weeks=4, incident_machine_fraction=0.6)
    with st.spinner("Ingesting manuals into pgvector..."):
        ingest_all()
    st.success("Demo factory loaded. Go to Dashboard / Machines / Investigation to explore.")
    st.cache_resource.clear()

st.markdown("---")
st.markdown("### Evaluation Suite")
st.caption("Runs the held-out evaluation harness (spec section 26) and reports real, computed metrics.")
if st.button("\u25B6 Run Evaluation"):
    from evaluation.evaluators.run_eval import run_evaluation

    with st.spinner("Training classifier and evaluating 64 held-out incidents..."):
        report = run_evaluation(n_per_class=8)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Root Cause Accuracy", f"{report['root_cause_accuracy']*100:.1f}%")
    c2.metric("Anomaly Detection Recall", f"{report['anomaly_detection_recall']*100:.1f}%")
    c3.metric("Avg Confidence (correct)", f"{report['avg_confidence_when_correct']*100:.1f}%")
    c4.metric("Avg Latency", f"{report['avg_latency_ms']:.0f} ms")

    st.markdown("**Per-class accuracy**")
    st.table(
        [{"failure_type": ft, "n": s["n"], "accuracy": f"{s['accuracy']*100:.1f}%"} for ft, s in report["per_class_accuracy"].items()]
    )

st.markdown("---")
st.markdown("### Connection Info")
db = get_db_session()
try:
    from sqlalchemy import text

    version = db.execute(text("SELECT version()")).scalar_one()
    has_vector = db.execute(text("SELECT 1 FROM pg_extension WHERE extname='vector'")).scalar_one_or_none()
    st.code(version, language=None)
    st.write(f"pgvector extension installed: {'\u2705' if has_vector else '\u274c -- run CREATE EXTENSION vector;'}")
except Exception as e:
    st.error(f"Database connection failed: {e}")
finally:
    db.close()
