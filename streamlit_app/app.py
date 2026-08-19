import _bootstrap  # noqa: F401  -- must be first: wires secrets + sys.path
import streamlit as st
from sqlalchemy import func, select

from _ui import get_db_session, inject_theme, kpi_card, status_badge

st.set_page_config(page_title="FactoryMind AI", page_icon="\U0001F3ED", layout="wide")
inject_theme()

st.title("\U0001F3ED FactoryMind AI")
st.caption("AI-powered factory downtime investigation and root-cause analysis")

from app.models import Incident, Investigation, Machine  # noqa: E402

db = get_db_session()
try:
    machines = db.execute(select(Machine).order_by(Machine.machine_code)).scalars().all()
    incidents = db.execute(select(Incident).order_by(Incident.started_at.desc())).scalars().all()

    if not machines:
        st.warning("No data loaded yet. Go to **Admin** in the sidebar and click **Load Demo Factory**.")
        st.stop()

    by_status = {"running": 0, "warning": 0, "down": 0}
    for m in machines:
        by_status[m.status] = by_status.get(m.status, 0) + 1
    active_incidents = sum(1 for i in incidents if i.status != "resolved")
    open_investigations = db.execute(
        select(func.count()).select_from(Investigation).where(Investigation.status.in_(["running", "awaiting_human_review"]))
    ).scalar_one()

    cols = st.columns(6)
    with cols[0]:
        kpi_card("Total Machines", len(machines))
    with cols[1]:
        kpi_card("Running", by_status["running"], "running")
    with cols[2]:
        kpi_card("Warning", by_status["warning"], "warning")
    with cols[3]:
        kpi_card("Down", by_status["down"], "down")
    with cols[4]:
        kpi_card("Active Incidents", active_incidents, "down")
    with cols[5]:
        kpi_card("Open Investigations", open_investigations)

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("##### Machine Fleet")
        for m in machines:
            c1, c2, c3 = st.columns([2, 4, 2])
            c1.markdown(f'<span class="fm-mono">{m.machine_code}</span>', unsafe_allow_html=True)
            c2.write(m.name)
            c3.markdown(status_badge(m.status), unsafe_allow_html=True)

    with col2:
        st.markdown("##### Recent Incidents")
        if not incidents:
            st.write("No incidents recorded.")
        for inc in incidents[:8]:
            c1, c2, c3 = st.columns([2, 4, 3])
            c1.markdown(f'<span class="fm-mono" style="color:var(--status-down)">{inc.incident_code}</span>', unsafe_allow_html=True)
            c2.write(inc.description)
            c3.markdown(f'<span class="fm-mono" style="font-size:12px;color:var(--text-muted)">{inc.started_at:%Y-%m-%d %H:%M}</span>', unsafe_allow_html=True)
finally:
    db.close()
