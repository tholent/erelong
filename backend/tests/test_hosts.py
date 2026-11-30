"""The host names the server answers to default from ERELONG_DOMAIN (closes the rebinding gap)."""

import logging
from collections.abc import Callable

import pytest
from pydantic import ValidationError

from erelong.config import Settings
from tests.conftest import Server

NAME = "erelong.home.example"


def status(server: Server, host: str) -> int:
    return int(server.client.get("/healthz", headers={"Host": host}).status_code)


def test_with_a_domain_the_server_answers_to_it_and_to_its_own_health_check_only(
    make_server: Callable[..., Server], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="erelong"):
        server = make_server(domain=NAME)
    assert status(server, NAME) == 200
    assert status(server, "127.0.0.1") == 200  # the container's own health check
    assert status(server, "localhost:8000") == 200
    assert status(server, "rebind.attacker.example") == 400
    lines = [r for r in caplog.records if "answers only to these host names" in r.getMessage()]
    assert len(lines) == 1
    assert NAME in lines[0].getMessage()
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_spelled_out_hosts_win_and_the_domain_is_not_added(
    make_server: Callable[..., Server],
) -> None:
    server = make_server(domain=NAME, allowed_hosts="other.home.example")
    assert Settings(domain=NAME, allowed_hosts="other.home.example").host_names == [
        "other.home.example"
    ]
    assert status(server, "other.home.example") == 200
    assert status(server, NAME) == 400
    assert status(server, "127.0.0.1") == 400  # exactly what was written, nothing more


def test_with_no_domain_and_no_hosts_any_host_is_accepted_and_the_server_says_so(
    make_server: Callable[..., Server], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="erelong"):
        server = make_server()
    assert Settings().host_names == []
    assert status(server, "anything.example") == 200
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "ERELONG_DOMAIN" in warnings[0].getMessage()
    assert not [r for r in caplog.records if "answers only to" in r.getMessage()]


def test_the_host_list_a_domain_gives() -> None:
    assert Settings(domain=NAME).host_names == [NAME, "localhost", "127.0.0.1"]


def test_a_domain_is_lower_cased_and_trimmed_and_blank_means_none() -> None:
    assert Settings(domain="  Erelong.Home.Example ").domain == NAME
    assert Settings(domain="").domain == ""
    assert Settings(domain="   ").host_names == []


def test_the_domain_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ERELONG_DOMAIN", NAME)
    monkeypatch.delenv("ERELONG_ALLOWED_HOSTS", raising=False)
    assert Settings().domain == NAME


@pytest.mark.parametrize(
    ("value", "named"),
    [
        (f"https://{NAME}", "scheme"),
        (f"http://{NAME}/", "scheme"),
        (f"{NAME}/", "slash"),
        (f"{NAME}/app", "slash"),
        (f"{NAME}:8000", "port"),
        ("erelong home.example", "spaces"),
        (f"someone@{NAME}", "user name"),
        ("erelong..example", "host name cannot have"),
        ("-erelong.example", "host name cannot have"),
    ],
)
def test_a_domain_that_is_not_a_bare_host_name_stops_the_server_with_a_plain_line(
    value: str, named: str
) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings(domain=value)
    message = str(caught.value)
    assert "ERELONG_DOMAIN" in message
    assert named in message
    assert "for example erelong.home.example" in message
