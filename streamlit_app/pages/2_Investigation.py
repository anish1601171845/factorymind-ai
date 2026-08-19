import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _bootstrap  # noqa: F401,E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy import select  # noqa: E402

from _ui import get_db_session, inject_theme  # noqa: E402

st.set_page_config(page_title="Investigation - FactoryMind AI", page_icon="\U0001F50D", layout="wide")
inject_theme()
st.title("\U0001F50D Incident Investigation")

from app.models import AgentRun, Incident, Investigation, InvestigationEvidence, Machine, SensorReading, Sensor  # noqa: E402

db = get_db_session()
try:
    incidents = db.execute(select(Incident).order_by(Incident.started_at.desc())).scalars().all()
    if not incidents:
        st.warning("No incidents yet. Go to **Admin** and click **Load Demo Factory**.")
        st.stop()

    labels = [f"{i.incident_code} \u2014 {i.description}" for i in incidents]
    idx = st.selectbox("Select an incident", range(len(incidents)), format_func=lambda i: labels[i])
    incident = incidents[idx]
    machine = db.get(Machine, incident.machine_id)

    left, center, right = st.columns([1, 2, 2])

    with left:
        st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
        st.markdown(f"**Incident**")
        st.markdown(f'<span class="fm-mono" style="color:var(--status-down);font-size:20px">{incident.incident_code}</span>', unsafe_allow_html=True)
        st.write(incident.description)
        st.write(f"**Machine:** {machine.machine_code}")
        st.write(f"**Started:** {incident.started_at:%Y-%m-%d %H:%M}")
        if incident.ended_at:
            duration = int((incident.ended_at - incident.started_at).total_seconds() / 60)
            st.write(f"**Duration:** {duration} min")
        st.write(f"**Type:** {incident.incident_type.replace('_', ' ')}")
        st.markdown("</div>", unsafe_allow_html=True)

        existing_inv = db.execute(
            select(Investigation).where(Investigation.incident_id == incident.id).order_by(Investigation.started_at.desc())
        ).scalars().first()

        run_clicked = st.button("\u25B6 RUN INVESTIGATION", type="primary", use_container_width=True)

    with center:
        st.markdown("##### Sensor Readings (recent)")
        sensors = db.execute(select(Sensor).where(Sensor.machine_id == machine.id)).scalars().all()
        for sensor in sensors:
            rows = db.execute(
                select(SensorReading.timestamp, SensorReading.value)
                .where(SensorReading.sensor_id == sensor.id)
                .order_by(SensorReading.timestamp.desc())
                .limit(120)
            ).all()
            rows = list(reversed(rows))
            if not rows:
                continue
            df = pd.DataFrame(rows, columns=["timestamp", "value"])
            fig = go.Figure()
            fig.add_hrect(y0=sensor.normal_min, y1=sensor.normal_max, fillcolor="rgba(52,211,153,0.08)", line_width=0)
            fig.add_trace(go.Scatter(x=df["timestamp"], y=df["value"], mode="lines", line=dict(color="#4fd6e0", width=1.5)))
            fig.update_layout(
                title=sensor.sensor_type.replace("_", " "),
                height=200, margin=dict(l=10, r=10, t=30, b=10),
                paper_bgcolor="#1a1230", plot_bgcolor="#1a1230",
                font=dict(color="#eae6f7", size=10),
                xaxis=dict(gridcolor="#332a55"), yaxis=dict(gridcolor="#332a55"),
            )
            st.plotly_chart(fig, use_container_width=True)

    with right:
        st.markdown("##### AI Investigation")

        investigation = None
        if run_clicked:
            from app.services.investigation_service import run_investigation

            with st.spinner("Gathering evidence and reasoning..."):
                try:
                    investigation = run_investigation(db, incident_id=incident.id, machine_id=machine.id)
                except RuntimeError as e:
                    st.error(str(e))
        elif existing_inv:
            investigation = existing_inv

        if investigation:
            report = investigation.report or {}
            if investigation.status == "awaiting_human_review" or not report.get("root_cause"):
                st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
                st.markdown("### \u26A0\uFE0F HUMAN INSPECTION REQUIRED")
                st.write(report.get("message", "Insufficient evidence \u2014 escalate to qualified maintenance personnel."))
                for f in report.get("verification_failures", []) or []:
                    st.caption(f"\u00b7 {f}")
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
                st.caption("AI Hypothesis \u2014 not a confirmed fact")
                st.markdown(f"### {report['root_cause'].replace('_', ' ')}")
                conf = report.get("confidence", 0)
                st.progress(min(1.0, conf), text=f"{report.get('confidence_label', 'System confidence')}: {conf*100:.0f}%")
                if report.get("rationale"):
                    st.write(report["rationale"])
                st.markdown("</div>", unsafe_allow_html=True)

                st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
                st.markdown("**\u2713 Supporting Evidence**")
                for e in report.get("supporting_evidence", []):
                    st.markdown(f'<div class="fm-evidence-support">\u2713 {e}</div>', unsafe_allow_html=True)
                st.markdown("</div>", unsafe_allow_html=True)

                st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
                st.markdown("**\u2717 Contradictory Evidence**")
                contra = report.get("contradictory_evidence", [])
                if not contra:
                    st.caption("None detected.")
                for e in contra:
                    st.markdown(f'<div class="fm-evidence-contra">\u2717 {e}</div>', unsafe_allow_html=True)
                st.markdown("</div>", unsafe_allow_html=True)

                actions = report.get("recommended_actions", [])
                if actions:
                    st.markdown('<div class="fm-panel">', unsafe_allow_html=True)
                    st.markdown("**Recommended Actions**")
                    for cat in ["IMMEDIATE", "DIAGNOSTIC", "PREVENTIVE", "FOLLOW-UP"]:
                        cat_actions = [a for a in actions if a.get("category") == cat]
                        for a in cat_actions:
                            st.markdown(f'<span class="fm-mono" style="font-size:11px;color:var(--text-muted)">{cat}</span>', unsafe_allow_html=True)
                            st.write(a.get("action", ""))
                    st.markdown("</div>", unsafe_allow_html=True)

            with st.expander("Agent Trace"):
                runs = db.execute(select(AgentRun).where(AgentRun.investigation_id == investigation.id).order_by(AgentRun.timestamp)).scalars().all()
                for r in runs:
                    st.markdown(
                        f'<span class="fm-mono" style="font-size:12px">{r.timestamp:%H:%M:%S} &nbsp; {r.agent} '
                        f'{"(" + r.tool + ")" if r.tool else ""} &nbsp; {r.latency_ms or 0}ms</span>',
                        unsafe_allow_html=True,
                    )
        else:
            st.info("No investigation run yet. Click **Run Investigation** to gather evidence and generate a root-cause hypothesis.")
finally:
    db.close()
