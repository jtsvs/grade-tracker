# src/models.py
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, validator

# --- Enums ---

class Action(str, Enum):
    ADD = "add"
    UPDATE = "update"
    REVOKE = "revoke"

# --- Core Data Models ---

class Student(BaseModel):
    """Represents a student in the roster."""
    student_id: str
    name: str
    class_name: str = Field(alias="class") # Use alias for 'class' keyword
    created_at: datetime = Field(default_factory=datetime.now)

    @validator("created_at", pre=True)
    def parse_datetime(cls, v):
        if isinstance(v, str):
            return datetime.fromisoformat(v)
        return v

    class Config:
        allow_population_by_field_name = True

class RecordEvent(BaseModel):
    """Represents an immutable event in the continuous assessment tracker."""
    record_id: UUID = Field(default_factory=uuid4)
    student_id: str
    item: str
    score: float
    timestamp: datetime = Field(default_factory=datetime.now)
    note: Optional[str] = None
    operator: str
    action: Action
    parent_id: Optional[UUID] = None # For update/revoke actions, points to the original record_id
    version: int # Starts at 1, increments with updates

    @validator("timestamp", pre=True)
    def parse_datetime(cls, v):
        if isinstance(v, str):
            return datetime.fromisoformat(v)
        return v

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v)
        }
        use_enum_values = True # Store enum values as strings
        arbitrary_types_allowed = True # Allow UUID, datetime
