"""
Postgres raises a hard DataError (and aborts the transaction) when a UUID
column is queried with a string that isn't a valid UUID -- e.g. a bad path
param. db.get() doesn't validate that client-side, so a malformed ID would
otherwise surface as an unhandled 500 (and poison the session for any
further query in the same request) instead of a clean 404. This wraps that
lookup so route handlers can just check for None.
"""
from __future__ import annotations

from typing import TypeVar

from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


def safe_get(db: Session, model: type[ModelT], id_: str) -> ModelT | None:
    try:
        return db.get(model, id_)
    except DataError:
        db.rollback()
        return None
