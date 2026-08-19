from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class MachineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    machine_code: str
    name: str
    machine_type: str
    manufacturer: str
    model: str
    installation_date: date
    location: str
    status: str


class SensorReadingOut(BaseModel):
    timestamp: datetime
    value: float


class SensorSeriesOut(BaseModel):
    sensor_type: str
    unit: str
    normal_min: float
    normal_max: float
    readings: list[SensorReadingOut]


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    machine_id: str
    incident_code: str
    started_at: datetime
    ended_at: datetime | None
    incident_type: str
    description: str
    status: str


class InvestigateRequest(BaseModel):
    pass  # incident_id comes from the path; reserved for future options (force_rerun, etc.)


class InvestigationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str
    status: str
    started_at: datetime
    completed_at: datetime | None
    root_cause: str | None
    confidence: float | None
    report: dict | None


class InvestigationEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    evidence_type: str
    source_id: str | None
    description: str
    relevance_score: float
    supports_hypothesis: bool


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    agent: str
    tool: str | None
    latency_ms: int | None
    error: str | None
    timestamp: datetime


class FactoryAnalyticsOut(BaseModel):
    total_machines: int
    running: int
    warning: int
    down: int
    active_incidents: int
    open_investigations: int


class RagSearchRequest(BaseModel):
    query: str
    machine_type: str | None = None


class RagSearchResultOut(BaseModel):
    document_title: str
    chunk: str
    similarity: float
    metadata: dict
