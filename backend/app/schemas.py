import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RunCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    model_name: str = Field(min_length=1, max_length=120)
    model_version: str = Field(min_length=1, max_length=64)
    dataset_name: str = Field(min_length=1, max_length=120)


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_name: str
    model_version: str
    dataset_name: str
    created_at: datetime


class ObservationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    scene_id: str = Field(min_length=1, max_length=120)
    # MVP: one primary condition label per scene. Later we can split this into
    # independent weather/lighting/location dimensions with a migration.
    condition: str = Field(min_length=1, max_length=40)
    true_positives: int = Field(ge=0, strict=True)
    false_positives: int = Field(ge=0, strict=True)
    false_negatives: int = Field(ge=0, strict=True)


class ObservationBatchCreate(BaseModel):
    observations: list[ObservationCreate] = Field(min_length=1, max_length=500)


class ObservationBatchRead(BaseModel):
    run_id: uuid.UUID
    inserted: int


class ObservationRead(ObservationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: uuid.UUID
