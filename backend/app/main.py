from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, incidents, investigations, machines
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title="FactoryMind AI", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(machines.router)
app.include_router(incidents.router)
app.include_router(investigations.router)
app.include_router(analytics.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
