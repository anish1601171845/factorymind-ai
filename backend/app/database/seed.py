"""
Synthetic factory data generator.

Design goals (per spec section 6-7):
  - >= 10 machines, several weeks of sensor history each
  - realistic, correlated sensor drift leading into each incident (not random noise)
  - 8 distinct failure signatures with distinguishable sensor fingerprints
  - maintenance records, error logs, and historical failures that an evidence-based
    agent can actually cross-reference

Run:
    PYTHONPATH=. python3 -m app.database.seed
"""
from __future__ import annotations

import math
import random
import uuid
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.database.session import Base, SessionLocal, engine
from app.models import (
    ErrorLog,
    HistoricalFailure,
    Incident,
    Machine,
    MaintenanceRecord,
    Sensor,
    SensorReading,
)

RNG_SEED = 42
random.seed(RNG_SEED)

# ----------------------------------------------------------------------------
# Sensor specs: (sensor_type, unit, normal_min, normal_max)
# ----------------------------------------------------------------------------
SENSOR_SPECS = {
    "temperature": ("celsius", 55.0, 75.0),
    "vibration": ("mm/s", 1.5, 3.2),
    "pressure": ("bar", 4.0, 6.0),
    "motor_current": ("amps", 10.0, 15.0),
    "rpm": ("rpm", 1350.0, 1500.0),
    "coolant_pressure": ("bar", 2.0, 3.5),
    "flow_rate": ("l/min", 40.0, 60.0),
}

MACHINE_TYPES = [
    ("CNC Mill", "Haas Automation", "VF-2SS"),
    ("Industrial Pump", "Grundfos", "CR-45"),
    ("Conveyor Motor", "Siemens", "SIMOTICS-1LE1"),
    ("Injection Molder", "Engel", "Victory-330"),
    ("Air Compressor", "Atlas Copco", "GA-90"),
]

LOCATIONS = ["Plant A - Bay 1", "Plant A - Bay 2", "Plant A - Bay 3", "Plant B - Line 1", "Plant B - Line 2"]

# Failure signatures: sensor_type -> (drift_start_fraction, end_multiplier_range)
# drift_start_fraction: how far into the pre-incident window the drift begins (0=start, 1=at incident)
# end_multiplier applied to the normal_max (or normal_min for decreasing signals) at incident time
FAILURE_SIGNATURES = {
    "bearing_degradation": {
        "sensors": {
            "vibration": {"direction": "up", "start_frac": 0.15, "end_mult": 1.9},
            "temperature": {"direction": "up", "start_frac": 0.35, "end_mult": 1.17},
            "motor_current": {"direction": "up", "start_frac": 0.55, "end_mult": 1.11},
        },
        "error_code": "E-204",
        "component": "bearing",
    },
    "motor_overheating": {
        "sensors": {
            "temperature": {"direction": "up", "start_frac": 0.1, "end_mult": 1.45},
            "motor_current": {"direction": "up", "start_frac": 0.2, "end_mult": 1.3},
            "rpm": {"direction": "down", "start_frac": 0.5, "end_mult": 0.88},
        },
        "error_code": "E-311",
        "component": "motor",
    },
    "pump_blockage": {
        "sensors": {
            "pressure": {"direction": "up", "start_frac": 0.2, "end_mult": 1.6},
            "flow_rate": {"direction": "down", "start_frac": 0.2, "end_mult": 0.4},
            "motor_current": {"direction": "up", "start_frac": 0.4, "end_mult": 1.25},
        },
        "error_code": "E-118",
        "component": "pump",
    },
    "electrical_fault": {
        "sensors": {
            "motor_current": {"direction": "spike", "start_frac": 0.85, "end_mult": 1.8},
            "rpm": {"direction": "down", "start_frac": 0.85, "end_mult": 0.6},
        },
        "error_code": "E-502",
        "component": "electrical_panel",
    },
    "sensor_malfunction": {
        "sensors": {
            "pressure": {"direction": "spike", "start_frac": 0.9, "end_mult": 3.5},
        },
        "error_code": "E-090",
        "component": "sensor",
    },
    "lubrication_failure": {
        "sensors": {
            "vibration": {"direction": "up", "start_frac": 0.25, "end_mult": 1.5},
            "temperature": {"direction": "up", "start_frac": 0.4, "end_mult": 1.25},
        },
        "error_code": "E-227",
        "component": "lubrication_system",
    },
    "excessive_vibration": {
        "sensors": {
            "vibration": {"direction": "up", "start_frac": 0.1, "end_mult": 2.3},
        },
        "error_code": "E-215",
        "component": "mounting_assembly",
    },
    "cooling_system_failure": {
        "sensors": {
            "temperature": {"direction": "up", "start_frac": 0.15, "end_mult": 1.55},
            "coolant_pressure": {"direction": "down", "start_frac": 0.15, "end_mult": 0.35},
        },
        "error_code": "E-340",
        "component": "cooling_system",
    },
}

FAILURE_TYPES = list(FAILURE_SIGNATURES.keys())


def _uid() -> str:
    return str(uuid.uuid4())


def reset_db() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def gen_machines(db: Session, n: int = 10) -> list[Machine]:
    machines: list[Machine] = []
    for i in range(1, n + 1):
        mtype, manufacturer, model = MACHINE_TYPES[i % len(MACHINE_TYPES)]
        m = Machine(
            id=_uid(),
            machine_code=f"M-{100 + i}",
            name=f"{mtype} {100 + i}",
            machine_type=mtype,
            manufacturer=manufacturer,
            model=model,
            installation_date=datetime(2019 + (i % 5), (i % 12) + 1, 10).date(),
            location=LOCATIONS[i % len(LOCATIONS)],
            status="running",
        )
        db.add(m)
        machines.append(m)
    db.flush()
    return machines


def gen_sensors(db: Session, machine: Machine) -> dict[str, Sensor]:
    """Each machine gets a plausible subset of sensors based on machine_type."""
    if machine.machine_type == "Industrial Pump":
        types = ["pressure", "motor_current", "flow_rate", "vibration"]
    elif machine.machine_type == "Air Compressor":
        types = ["pressure", "temperature", "motor_current", "vibration"]
    elif machine.machine_type == "Injection Molder":
        types = ["temperature", "coolant_pressure", "motor_current", "pressure"]
    else:
        types = ["temperature", "vibration", "motor_current", "rpm"]

    sensors = {}
    for st in types:
        unit, nmin, nmax = SENSOR_SPECS[st]
        s = Sensor(id=_uid(), machine_id=machine.id, sensor_type=st, unit=unit, normal_min=nmin, normal_max=nmax)
        db.add(s)
        sensors[st] = s
    db.flush()
    return sensors


def _baseline_value(nmin: float, nmax: float, t_index: int) -> float:
    mid = (nmin + nmax) / 2
    span = (nmax - nmin) / 2
    # small daily cyclical variation + gaussian noise, stays inside normal range
    cyclical = span * 0.25 * math.sin(t_index / 48 * math.pi)
    noise = random.gauss(0, span * 0.12)
    return max(nmin * 0.98, min(nmax * 1.02, mid + cyclical + noise))


def _drifted_value(nmin: float, nmax: float, base: float, direction: str, progress: float, end_mult: float) -> float:
    """progress in [0,1]: 0 = drift just started, 1 = at incident time."""
    if direction == "up":
        target = nmax * end_mult
        return base + (target - base) * (progress**1.4)
    if direction == "down":
        target = nmin * end_mult
        return base + (target - base) * (progress**1.4)
    if direction == "spike":
        # stays near baseline then jumps sharply right before the incident
        if progress < 0.85:
            return base
        target = nmax * end_mult
        local = (progress - 0.85) / 0.15
        return base + (target - base) * local
    return base


def gen_sensor_history_and_incident(
    db: Session,
    machine: Machine,
    sensors: dict[str, Sensor],
    history_start: datetime,
    history_end: datetime,
    interval_minutes: int = 15,
    failure_type: str | None = None,
) -> Incident | None:
    """
    Generates `interval_minutes`-spaced readings across [history_start, history_end].
    If failure_type is given, the LAST failure signature's pre-incident window is
    injected ending at history_end, and an Incident + ErrorLog are created there.
    Otherwise the machine stays healthy the whole window.
    """
    total_minutes = int((history_end - history_start).total_seconds() // 60)
    n_points = total_minutes // interval_minutes

    incident: Incident | None = None
    sig = FAILURE_SIGNATURES[failure_type] if failure_type else None
    if sig is not None:
        # sensor_malfunction's signature sensor may not exist on every machine
        # type (e.g. a CNC Mill has no pressure sensor) -- retarget to a sensor
        # this machine actually has so every failure type is representable on
        # every machine.
        missing = [st for st in sig["sensors"] if st not in sensors]
        if missing and len(missing) == len(sig["sensors"]):
            fallback_sensor = next(iter(sensors.keys()))
            sig = {**sig, "sensors": {fallback_sensor: next(iter(sig["sensors"].values()))}}
    # pre-incident drift window: last 6-14 hours before the incident
    drift_window_minutes = random.randint(6 * 60, 14 * 60) if sig else 0
    drift_start_point = n_points - (drift_window_minutes // interval_minutes) if sig else None

    readings_batch: list[SensorReading] = []

    for st, sensor in sensors.items():
        nmin, nmax = sensor.normal_min, sensor.normal_max
        sig_cfg = sig["sensors"].get(st) if sig else None

        for i in range(n_points):
            ts = history_start + timedelta(minutes=i * interval_minutes)
            base = _baseline_value(nmin, nmax, i)

            value = base
            if sig_cfg and drift_start_point is not None and i >= drift_start_point:
                local_progress = (i - drift_start_point) / max(1, (n_points - 1 - drift_start_point))
                sig_start_frac = sig_cfg["start_frac"]
                if local_progress >= sig_start_frac:
                    p = (local_progress - sig_start_frac) / max(1e-6, (1 - sig_start_frac))
                    value = _drifted_value(nmin, nmax, base, sig_cfg["direction"], min(1.0, p), sig_cfg["end_mult"])

            readings_batch.append(SensorReading(id=_uid(), sensor_id=sensor.id, timestamp=ts, value=round(value, 2)))

    db.bulk_save_objects(readings_batch)

    if sig:
        incident_time = history_end
        incident = Incident(
            id=_uid(),
            machine_id=machine.id,
            incident_code=f"INC-{random.randint(1000, 9999)}",
            started_at=incident_time,
            ended_at=incident_time + timedelta(minutes=random.randint(20, 90)),
            incident_type="unexpected_shutdown",
            description=f"{machine.machine_code} stopped unexpectedly.",
            status="open",
            actual_root_cause=failure_type,  # hidden from the agent; used only for evaluation
        )
        db.add(incident)
        db.flush()

        db.add(
            ErrorLog(
                id=_uid(),
                machine_id=machine.id,
                incident_id=incident.id,
                timestamp=incident_time,
                error_code=sig["error_code"],
                severity="critical",
                message=f"{sig['error_code']}: shutdown triggered on {machine.machine_code}",
            )
        )
        machine.status = "down"

    return incident


NOTES_BY_RESULT = {
    "ok": "Routine check completed. No abnormalities found.",
    "adjusted": "Minor adjustment made during inspection.",
    "flagged": "Component flagged for follow-up; wear beyond expected tolerance.",
    "overdue": "Scheduled inspection was not performed on time.",
}


def gen_maintenance_and_history(db: Session, machine: Machine, window_start: datetime, window_end: datetime) -> None:
    components = ["bearing", "motor", "pump", "cooling_system", "electrical_panel", "lubrication_system", "sensor"]
    n_records = random.randint(3, 7)
    for _ in range(n_records):
        performed_at = window_start + timedelta(days=random.randint(0, (window_end - window_start).days))
        component = random.choice(components)
        result = random.choices(["ok", "adjusted", "flagged", "overdue"], weights=[0.55, 0.2, 0.15, 0.1])[0]
        db.add(
            MaintenanceRecord(
                id=_uid(),
                machine_id=machine.id,
                performed_at=performed_at,
                maintenance_type=random.choice(["scheduled", "corrective", "inspection"]),
                component=component,
                technician_notes=NOTES_BY_RESULT[result],
                result=result,
            )
        )

    # historical failures: 0-3 past incidents unrelated to the current one, for RAG/similarity matching
    for _ in range(random.randint(0, 3)):
        ftype = random.choice(FAILURE_TYPES)
        sig = FAILURE_SIGNATURES[ftype]
        occurred_at = window_start + timedelta(days=random.randint(0, max(1, (window_end - window_start).days - 1)))
        symptom_sensors = ", ".join(sig["sensors"].keys())
        db.add(
            HistoricalFailure(
                id=_uid(),
                machine_id=machine.id,
                failure_type=ftype,
                symptoms=f"Elevated {symptom_sensors} in the hours preceding shutdown.",
                root_cause=ftype,
                resolution=f"Replaced/serviced {sig['component']} and verified normal operation.",
                occurred_at=occurred_at,
            )
        )


def run_seed(n_machines: int = 10, weeks: int = 4, incident_machine_fraction: float = 0.6) -> None:
    reset_db()
    db = SessionLocal()
    try:
        machines = gen_machines(db, n_machines)
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        history_start = now - timedelta(weeks=weeks)

        incident_count = 0
        for idx, machine in enumerate(machines):
            sensors = gen_sensors(db, machine)
            gen_maintenance_and_history(db, machine, history_start, now)

            has_incident = random.random() < incident_machine_fraction
            failure_type = FAILURE_TYPES[idx % len(FAILURE_TYPES)] if has_incident else None

            gen_sensor_history_and_incident(
                db,
                machine,
                sensors,
                history_start=history_start,
                history_end=now,
                interval_minutes=15,
                failure_type=failure_type,
            )
            if has_incident:
                incident_count += 1
            else:
                machine.status = random.choices(["running", "warning"], weights=[0.85, 0.15])[0]

        db.commit()
        print(f"Seeded {len(machines)} machines, {incident_count} with active incidents, {weeks} weeks of history.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
