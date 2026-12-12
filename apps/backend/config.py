from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


def release_version() -> str:
    """The version of this build: the VERSION file next to this one (the release tag without "v";
    tools/pack_host.py writes the tag of the release into the downloadable package)."""
    try:
        return (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip() or "dev"
    except OSError:
        return "dev"


class Settings(BaseSettings):
    app_name: str = "RED LIGHT / GREEN LIGHT"
    app_version: str = release_version()
    app_env: Literal["development", "testing", "production"] = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_debug: bool = False
    log_level: str = "INFO"
    # Server-side allowlisted scenario assets for the replay source (never user-supplied paths).
    scenarios_dir: Path = BASE_DIR.parent.parent / "simulation" / "scenarios"
    # Hardware controller: "virtual" (in-memory, shown in the UI) or "tcp" (JSON-lines bridge).
    device_kind: Literal["virtual", "tcp"] = "virtual"
    device_tcp_host: str = "127.0.0.1"
    device_tcp_port: int = 4000
    device_ttl_s: float = 15.0
    # CSI source (off by default). serial/udp -> physical mode, simulated -> simulation mode.
    # UDP listens on loopback unless you deliberately set CSI_UDP_HOST=0.0.0.0 for a LAN receiver.
    csi_source: Literal["none", "serial", "udp", "simulated"] = "none"
    csi_serial_port: str = ""
    csi_serial_baud: int = 921_600
    csi_udp_host: str = "127.0.0.1"
    csi_udp_port: int = 5005
    # The built web app, served by the backend itself when this folder holds an index.html (the
    # downloadable host package puts it next to apps/). In development it does not exist: Vite serves it.
    web_dir: Path = BASE_DIR.parent.parent / "web"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    # Host names the server answers to besides localhost and IP addresses (DNS-rebinding guard,
    # api/trusted_host.py). Add the machine's name here to open the panel by name from the LAN.
    allowed_hosts: list[str] = []

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
