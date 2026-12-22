"""CLI arguments, reports, and exit codes."""

import json
import logging
from unittest.mock import patch

import pytest
import requests

from health_checker import cli as cli_module


@pytest.fixture(autouse=True)
def block_real_http():
    with patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError("Unexpected real HTTP request in unit test"),
    ):
        yield


@pytest.fixture
def cli():
    # CLI logging uses force=True. Preserve pytest's existing log handlers.
    root = logging.getLogger()
    original_handlers = root.handlers[:]
    original_level = root.level
    root.handlers = []
    try:
        yield cli_module
    finally:
        for handler in root.handlers[:]:
            root.removeHandler(handler)
            handler.close()
        root.handlers = original_handlers
        root.setLevel(original_level)


def test_text_success_returns_zero(cli, capsys):
    url = "http://service.test/health"
    summary = {
        "total": 1, "healthy": 1, "failed": 0, "all_ok": True,
        "results": [
            {"url": url, "ok": True, "status_code": 200, "reason": "matched"},
        ],
    }

    with patch.object(cli, "check_targets", return_value=summary) as batch:
        code = cli.main([url])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == (
        f"OK | {url} | HTTP 200 | matched\n"
        "Summary: 1 total, 1 healthy, 0 failed\n"
    )
    assert captured.err == ""
    batch.assert_called_once_with(
        [url], timeout=2.0, check_mode="text", expected_text="healthy"
    )


def test_json_failed_batch_returns_one(cli, capsys):
    url1 = "http://service1.test/health"
    url2 = "http://service2.test/health"
    summary = {
        "total": 2, "healthy": 1, "failed": 1, "all_ok": False,
        "results": [
            {"url": url1, "ok": True, "status_code": 200, "reason": "matched"},
            {"url": url2, "ok": False, "status_code": None, "reason": "Expected timeout"}
        ],
    }

    with patch.object(cli, "check_targets", return_value=summary) as batch:
        code = cli.main([url1, url2, "--check-mode", "json", "--format", "json"])

    captured = capsys.readouterr()

    assert code == 1
    assert json.loads(captured.out) == summary
    assert captured.err == ""
    batch.assert_called_once_with(
        [url1, url2],
        timeout=2.0,
        check_mode="json",
        expected_text="healthy",
    )


def test_custom_settings_and_verbose_output(cli, capsys):
    url1 = "http://service1.test/health"
    summary = {
        "total": 1, "healthy": 1, "failed": 0, "all_ok": True,
        "results": [
            {"url": url1, "ok": True, "status_code": 200, "reason": "matched"},
        ],
    }

    with patch.object(cli, "check_targets", return_value=summary) as batch:
        code = cli.main(
            [url1, "--timeout", "0.7", "--expected-text", "ready",
             "--format", "json", "--verbose"]
        )

    captured = capsys.readouterr()

    assert code == 0
    assert json.loads(captured.out) == summary
    assert "INFO" in captured.err
    assert url1 in captured.err
    batch.assert_called_once_with(
        [url1],
        timeout=0.7,
        check_mode="text",
        expected_text="ready",
    )


def test_invalid_timeouts_exit_two(cli, capsys):
    url = "http://service.test/health"

    for timeout in ("0", "-1", "nan", "inf", "fast", "300.001", "1e30"):
        with patch.object(cli, "check_targets") as batch:
            with pytest.raises(SystemExit) as error:
                cli.main([url, "--timeout", timeout])

        captured = capsys.readouterr()

        assert error.value.code == 2
        assert captured.out == ""
        assert "--timeout" in captured.err
        batch.assert_not_called()


def test_maximum_timeout_is_accepted(cli):
    url = "http://service.test/health"
    with patch.object(cli, "check_targets", return_value={"all_ok": True}) as batch:
        assert cli.main([url, "--timeout", "300", "--format", "json"]) == 0

    batch.assert_called_once_with(
        [url], timeout=300.0, check_mode="text", expected_text="healthy"
    )


@pytest.mark.parametrize(
    ("mode", "output_format"), [("text", "text"), ("json", "json")]
)
def test_request_failure_redacts_url_in_reports_and_logs(cli, capsys, mode, output_format):
    raw_url = (
        "https://sample-user:sample-password@service.test:8443/health"
        "?access_token=sample-token&nonce=sample-nonce#sample-fragment"
    )
    display_url = "https://service.test:8443/health?[REDACTED]"
    error = requests.exceptions.ConnectionError(f"Request to {raw_url} failed")

    with patch("health_checker.checks.requests.get", side_effect=error) as get:
        code = cli.main(
            [raw_url, "--check-mode", mode, "--format", output_format, "--verbose"]
        )

    captured = capsys.readouterr()
    assert code == 1
    assert display_url in captured.out
    assert display_url in captured.err
    assert "WARNING" in captured.err
    assert "Request failed: ConnectionError" in captured.out
    secrets = ("sample-user", "sample-password", "sample-token", "sample-nonce", "sample-fragment")
    for secret in secrets:
        assert secret not in captured.out
        assert secret not in captured.err
    get.assert_called_once_with(raw_url, timeout=2.0, allow_redirects=False)


def test_blank_text_is_rejected_in_text_mode(cli, capsys):
    url = "http://service.test/health"

    for text in ("", " "):
        with patch.object(cli, "check_targets") as batch:
            with pytest.raises(SystemExit) as error:
                cli.main([url, "--expected-text", text])

        captured = capsys.readouterr()

        assert error.value.code == 2
        assert captured.out == ""
        assert "--expected-text" in captured.err
        batch.assert_not_called()


def test_blank_text_is_ignored_in_json_mode(cli, capsys):
    url = "http://service.test/health"
    summary = {
        "total": 1, "healthy": 1, "failed": 0, "all_ok": True,
        "results": [
            {"url": url, "ok": True, "status_code": 200, "reason": "matched"},
        ],
    }

    with patch.object(cli, "check_targets", return_value=summary) as batch:
        code = cli.main([url, "--check-mode", "json", "--expected-text", "  ", "--format", "json"])

    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out) == summary
    assert captured.err == ""
    batch.assert_called_once_with(
        [url], timeout=2.0, check_mode="json", expected_text="  "
    )


def test_missing_urls_exit_two(cli, capsys):
    with patch.object(cli, "check_targets") as batch:
        with pytest.raises(SystemExit) as error:
            cli.main([])

    captured = capsys.readouterr()

    assert error.value.code == 2
    assert captured.out == ""
    assert "usage:" in captured.err
    batch.assert_not_called()


def test_help_exits_zero_without_checks(cli, capsys):
    with patch.object(cli, "check_targets") as batch:
        with pytest.raises(SystemExit) as error:
            cli.main(["--help"])

    captured = capsys.readouterr()

    assert error.value.code == 0
    assert "--timeout" in captured.out
    assert "--check-mode" in captured.out
    assert captured.err == ""
    batch.assert_not_called()
