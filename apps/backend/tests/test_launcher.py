"""The flags of launcher.py and the settings they stand for (the server itself is not started)."""

import socket
from pathlib import Path

import pytest

import launcher
from config import Settings


def parse(*argv: str):
    return launcher.build_parser().parse_args(argv)


def test_defaults_use_the_mock_source_on_localhost_8000():
    env = launcher.environment_for(parse())
    assert env == {"APP_ENV": "production", "APP_HOST": "127.0.0.1", "APP_PORT": "8000"}
    assert "CSI_SOURCE" not in env  # the built-in mock, no hardware
    assert launcher.describe_source(parse()).startswith("built-in mock")


def test_serial_udp_and_simulated_map_to_the_backend_settings():
    serial = launcher.environment_for(parse("--serial", "COM7", "--baud", "460800"))
    assert serial["CSI_SOURCE"] == "serial"
    assert (serial["CSI_SERIAL_PORT"], serial["CSI_SERIAL_BAUD"]) == ("COM7", "460800")

    udp = launcher.environment_for(parse("--udp", "5005", "--udp-host", "0.0.0.0"))
    assert (udp["CSI_SOURCE"], udp["CSI_UDP_HOST"], udp["CSI_UDP_PORT"]) == (
        "udp",
        "0.0.0.0",
        "5005",
    )

    assert launcher.environment_for(parse("--simulated"))["CSI_SOURCE"] == "simulated"


def test_the_environment_is_something_the_settings_accept(monkeypatch):
    for argv in (("--serial", "COM7"), ("--udp", "5005"), ("--simulated",), ()):
        for key, value in launcher.environment_for(parse(*argv)).items():
            monkeypatch.setenv(key, value)
        settings = Settings(_env_file=None)
        assert settings.app_env == "production"
        for key in launcher.environment_for(parse(*argv)):
            monkeypatch.delenv(key)


def test_only_one_source_at_a_time():
    with pytest.raises(SystemExit):
        parse("--serial", "COM7", "--simulated")
    with pytest.raises(SystemExit):
        parse("--udp", "5005", "--serial", "COM7")


def test_the_web_folder_flag_is_made_absolute():
    env = launcher.environment_for(parse("--web-dir", "dist"))
    assert Path(env["WEB_DIR"]).is_absolute()


def test_a_busy_port_is_noticed_before_the_server_starts():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert not launcher.port_is_free("127.0.0.1", port)
        assert launcher.main(["--port", str(port), "--no-browser"]) == 2


@pytest.mark.skipif(not socket.has_ipv6, reason="no IPv6 on this machine")
def test_an_ipv6_address_is_probed_as_ipv6():
    # it used to be probed with an IPv4 socket, which fails for "::1" and was taken for "busy"
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as check:
            check.bind(("::1", 0))
    except OSError:
        pytest.skip("IPv6 loopback is not available")
    assert launcher.port_is_free("::1", 0)


def test_hosts_are_written_into_urls_correctly():
    assert launcher.url_host("127.0.0.1") == "127.0.0.1"
    assert launcher.url_host("::1") == "[::1]"
    assert launcher.url_host("fe80::1%eth0") == "[fe80::1%25eth0]"


def test_listening_beyond_this_machine_is_announced(monkeypatch, capsys):
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: None)  # do not actually serve
    monkeypatch.setattr(launcher, "port_is_free", lambda host, port: True)
    # main() writes the settings into os.environ: keep this test process's environment as it is
    monkeypatch.setattr(launcher, "environment_for", lambda args: {})
    assert launcher.main(["--host", "0.0.0.0", "--no-browser"]) == 0  # noqa: S104
    shown = capsys.readouterr().out
    assert "WARNING" in shown and "no password" in shown
    assert launcher.main(["--no-browser"]) == 0
    assert "WARNING" not in capsys.readouterr().out


def test_listing_ports_never_fails_even_without_any(capsys):
    assert launcher.main(["--list-ports"]) == 0
    assert capsys.readouterr().out.strip()  # either the ports or the "no ports" hint
