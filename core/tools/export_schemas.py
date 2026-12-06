import json
from pathlib import Path

from rlgl_core.contracts.api import ErrorResponse, GameSnapshot, SourceSelection, StartGameRequest
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.csi import CSIFrame
from rlgl_core.contracts.ground_truth import GroundTruthFrame
from rlgl_core.contracts.hardware import DeviceAck, DeviceCommand
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.sources import SourceStatusPayload
from rlgl_core.contracts.tracking import TrackingFrame
from rlgl_core.contracts.websocket import event_adapter
from rlgl_core.csi.recording import RecordingHeader


def main():
    destination = Path(__file__).resolve().parents[2] / "docs" / "schemas"
    destination.mkdir(parents=True, exist_ok=True)
    models = (
        GameConfig,
        GameSnapshot,
        StartGameRequest,
        SourceSelection,
        SourceStatusPayload,
        ErrorResponse,
        MotionObservation,
        CSIFrame,
        RecordingHeader,
        TrackingFrame,
        GroundTruthFrame,
        DeviceCommand,
        DeviceAck,
    )
    schemas = {model.__name__: model.model_json_schema(by_alias=True) for model in models}
    schemas["GameEvent"] = event_adapter.json_schema(by_alias=True)
    for name, schema in schemas.items():
        (destination / f"{name}.schema.json").write_text(
            json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(schemas)} schemas to {destination}")


if __name__ == "__main__":
    main()
