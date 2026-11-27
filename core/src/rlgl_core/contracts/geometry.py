from .base import ContractModel


class Position2D(ContractModel):
    x: float
    y: float


class Position3D(Position2D):
    z: float
