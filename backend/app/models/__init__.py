"""
Import every ORM model here so SQLAlchemy's declarative registry can resolve
string-based relationship() references regardless of which module is imported
first elsewhere in the app (e.g. `Base.metadata.create_all` in seed scripts).
"""
from app.models.machine import Machine, Sensor, SensorReading  # noqa: F401
from app.models.incident import Incident, ErrorLog  # noqa: F401
from app.models.maintenance import MaintenanceRecord, HistoricalFailure  # noqa: F401
from app.models.document import Document, DocumentChunk  # noqa: F401
from app.models.investigation import Investigation, InvestigationEvidence, AgentRun  # noqa: F401

__all__ = [
    "Machine",
    "Sensor",
    "SensorReading",
    "Incident",
    "ErrorLog",
    "MaintenanceRecord",
    "HistoricalFailure",
    "Document",
    "DocumentChunk",
    "Investigation",
    "InvestigationEvidence",
    "AgentRun",
]
