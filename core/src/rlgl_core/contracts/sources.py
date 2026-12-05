from pydantic import Field

from .base import ContractModel, Identifier, Sequence
from .enums import SourceMode, SourceStatus


class SourceCapabilities(ContractModel):
    supports_csi: bool = Field(False, alias="rawCsi")
    supports_zone_motion: bool = Field(False, alias="zoneMotion")
    supports_person_motion: bool = Field(False, alias="personMotion")
    supports_tracking: bool = Field(False, alias="tracking")
    supports_position: bool = Field(False, alias="position")


class SourceConfig(ContractModel):
    source_id: Identifier
    mode: SourceMode
    dataset_id: Identifier | None = None
    scenario_id: Identifier | None = None


class SessionContext(ContractModel):
    session_id: Identifier
    generation: Sequence


class SourceStatusPayload(ContractModel):
    mode: SourceMode
    source_id: Identifier | None = None
    state: SourceStatus
    capabilities: SourceCapabilities = Field(default_factory=SourceCapabilities)
    message: str | None = None
