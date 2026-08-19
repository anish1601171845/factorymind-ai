import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _bootstrap  # noqa: F401,E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy import select  # noqa: E402

from _ui import get_db_session, inject_theme, status_badge  # noqa: E402

st.set_page_config(page_title="Machines - FactoryMind AI", page_icon="\u2699\ufe0f", layout="wide")
inject_theme()
st.title("\u2699\ufe0f Machines")

from app.models import Machine, Sensor, SensorReading  # noqa: E402

db = get_db_session()
try:
    machines = db.execute(select(Machine).order_by(Machine.machine_code)).scalars().all()
    if not machines:
        st.warning("No data loaded yet. Go to **Admin** and click **Load Demo Factory**.")
        st.stop()

    codes = [m.machine_code for m in machines]
    default_idx = codes.index(st.session_state.get("selected_machine_code", codes[0])) if st.session_state.get("selected_machine_code") in codes else 0
    selected_code = st.selectbox("Select a machine", codes, index=default_idx)
    st.session_state["selected_machine_code"] = selected_code

    machine = next(m for m in machines if m.machine_code == selected_code)

    c1, c2 = st.columns([3, 1])
    with c1:
        st.subheader(f"{machine.machine_code} \u2014 {machine.name}")
        st.caption(f"{machine.manufacturer} {machine.model} \u00b7 {machine.location}")
    with c2:
        st.markdown(status_badge(machine.status), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    sensors = db.execute(select(Sensor).where(Sensor.machine_id == machine.id)).scalars().all()
    grid_cols = st.columns(2)
    for i, sensor in enumerate(sensors):
        rows = db.execute(
            select(SensorReading.timestamp, SensorReading.value)
            .where(SensorReading.sensor_id == sensor.id)
            .order_by(SensorReading.timestamp.desc())
            .limit(200)
        ).all()
        rows = list(reversed(rows))
        if not rows:
            continue
        df = pd.DataFrame(rows, columns=["timestamp", "value"])

        fig = go.Figure()
        fig.add_hrect(y0=sensor.normal_min, y1=sensor.normal_max, fillcolor="rgba(52,211,153,0.08)", line_width=0)
        fig.add_trace(go.Scatter(x=df["timestamp"], y=df["value"], mode="lines", line=dict(color="#4fd6e0", width=1.5)))
        latest = df["value"].iloc[-1]
        out_of_range = latest < sensor.normal_min or latest > sensor.normal_max
        fig.update_layout(
            title=f"{sensor.sensor_type.replace('_', ' ')} \u2014 {latest:.2f} {sensor.unit}",
            height=260,
            margin=dict(l=10, r=10, t=40, b=10),
            paper_bgcolor="#1a1230",
            plot_bgcolor="#1a1230",
            font=dict(color="#eae6f7", family="JetBrains Mono"),
            title_font_color="#f2665a" if out_of_range else "#eae6f7",
            xaxis=dict(gridcolor="#332a55"),
            yaxis=dict(gridcolor="#332a55"),
        )
        with grid_cols[i % 2]:
            st.plotly_chart(fig, use_container_width=True)
finally:
    db.close()
