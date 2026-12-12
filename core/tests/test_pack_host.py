"""The host package contains what it must and nothing it must not (tools/pack_host.py)."""

import importlib.util
import stat
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_packer():
    spec = importlib.util.spec_from_file_location("pack_host", ROOT / "tools" / "pack_host.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def archive(tmp_path_factory) -> zipfile.ZipFile:
    web = tmp_path_factory.mktemp("web")
    (web / "index.html").write_text("<title>panel</title>", encoding="utf-8")
    (web / "assets").mkdir()
    (web / "assets" / "app.js").write_text("1", encoding="utf-8")
    out = tmp_path_factory.mktemp("out")
    assert load_packer().main(["v9.9.9", "--web", str(web), "--out", str(out)]) == 0
    return zipfile.ZipFile(out / "rlgl-host-v9.9.9.zip")


def names(archive: zipfile.ZipFile) -> set[str]:
    return {n.removeprefix("rlgl-host-v9.9.9/") for n in archive.namelist()}


def test_everything_needed_to_run_is_inside(archive):
    inside = names(archive)
    for needed in (
        "start.cmd",
        "start.ps1",
        "start.sh",
        "README.md",
        "SHA256SUMS",
        "web/index.html",
        "web/assets/app.js",
        "apps/backend/main.py",
        "apps/backend/launcher.py",
        "apps/backend/config.py",
        "apps/backend/pyproject.toml",
        "apps/backend/uv.lock",
        "apps/backend/.python-version",
        "core/pyproject.toml",
        "core/README.md",
        "core/src/rlgl_core/__init__.py",
    ):
        assert needed in inside, needed
    assert any(n.startswith("simulation/scenarios/") for n in inside)
    assert any(n.startswith("apps/backend/services/") for n in inside)


def test_tests_caches_and_local_settings_stay_out(archive):
    for name in names(archive):
        parts = Path(name).parts
        assert "tests" not in parts and "__pycache__" not in parts, name
        assert ".venv" not in parts and ".ruff_cache" not in parts, name
        assert Path(name).name != ".env" and not name.endswith(".pyc"), name
    assert "apps/backend/.env.example" in names(archive)


def test_the_start_script_is_executable_and_the_version_is_in_the_readme(archive):
    info = archive.getinfo("rlgl-host-v9.9.9/start.sh")
    assert stat.S_IMODE(info.external_attr >> 16) == 0o755
    assert "v9.9.9" in archive.read("rlgl-host-v9.9.9/README.md").decode()
    assert "@VERSION@" not in archive.read("rlgl-host-v9.9.9/README.md").decode()


def test_the_checksums_list_every_file_and_match(archive):
    import hashlib

    lines = archive.read("rlgl-host-v9.9.9/SHA256SUMS").decode().splitlines()
    listed = {line.split("  ./")[1]: line.split("  ")[0] for line in lines}
    assert set(listed) == names(archive) - {"SHA256SUMS"}
    for name, digest in listed.items():
        assert hashlib.sha256(archive.read(f"rlgl-host-v9.9.9/{name}")).hexdigest() == digest


def test_a_missing_web_build_is_refused(tmp_path):
    with pytest.raises(SystemExit):
        load_packer().stage("v0", tmp_path, tmp_path / "stage")
