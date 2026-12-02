from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=3, max_length=80, pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$")


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    plan: str
    created_at: datetime


class OrganizationCreated(OrganizationRead):
    api_key: str


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime
    column_mapping: dict | None


class MappingUpdate(BaseModel):
    date_column: str
    target_column: str
    series_columns: list[str] = Field(default_factory=list)
    dimension_columns: list[str] = Field(default_factory=list)
    frequency: str = Field(default="D", pattern="^(D|W|M|Q)$")
    timezone: str = "UTC"
    target_kind: str = Field(default="revenue", pattern="^(revenue|units|orders|margin|other)$")
    missing_period_policy: str = Field(default="error", pattern="^(error|zero)$")

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("timezone must be a valid IANA timezone, such as UTC or America/New_York") from exc
        return value

    @model_validator(mode="after")
    def distinct_mapping_columns(self):
        if self.date_column == self.target_column:
            raise ValueError("date_column and target_column must be different columns")
        for label, values in (("series_columns", self.series_columns), ("dimension_columns", self.dimension_columns)):
            if len(values) != len(set(values)):
                raise ValueError(f"{label} cannot contain duplicate columns")
        reserved = {self.date_column, self.target_column}
        overlap = sorted(reserved.intersection([*self.series_columns, *self.dimension_columns]))
        if overlap:
            raise ValueError("date and target columns cannot also be series or dimension columns: " + ", ".join(overlap))
        return self


class ForecastRequest(BaseModel):
    horizon: int = Field(ge=1, le=365)
    import_id: str | None = None
    model_version_id: str | None = None


class BacktestRequest(BaseModel):
    horizon: int = Field(default=7, ge=1, le=90)
    windows: int = Field(default=3, ge=1, le=10)
    import_id: str | None = None


class TrainingRequest(BaseModel):
    import_id: str | None = None
    validation_fraction: float = Field(default=0.2, gt=0.05, lt=0.5)
