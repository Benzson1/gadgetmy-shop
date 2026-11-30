"""Pydantic request/response schemas."""
from pydantic import BaseModel


class HealthOut(BaseModel):
    status: str
