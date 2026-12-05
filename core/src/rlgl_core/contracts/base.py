from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

Identifier = Annotated[str, Field(min_length=1, pattern=r"\S")]
TimestampMs = Annotated[int, Field(ge=0, strict=True)]
DurationMs = TimestampMs
PositiveDurationMs = Annotated[int, Field(gt=0, strict=True)]
Confidence = Annotated[float, Field(ge=0, le=1)]
Sequence = TimestampMs


class ContractModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        allow_inf_nan=False,
        frozen=True,
    )


class VersionedContract(ContractModel):
    schema_version: Literal[1] = 1
