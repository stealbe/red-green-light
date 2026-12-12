"""The version the panel reports comes from the VERSION file (the release tag, stamped on packing)."""

import re

import config


def test_the_version_file_holds_a_release_version():
    assert re.fullmatch(r"\d+\.\d+\.\d+", config.release_version())


def test_the_settings_report_it(monkeypatch):
    monkeypatch.delenv("APP_VERSION", raising=False)
    # without a developer's local .env (it may pin an old APP_VERSION)
    assert config.Settings(_env_file=None).app_version == config.release_version()


def test_without_the_file_the_build_says_dev(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    assert config.release_version() == "dev"
