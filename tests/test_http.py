"""HTTP checks with controlled responses."""

from unittest.mock import Mock, patch

import pytest
import requests

from health_checker import checks


@pytest.fixture(autouse=True)
def block_real_http():
    with patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError("Unexpected real HTTP request in unit test"),
    ):
        yield


def test_text_check_success():
    url = "http://service.test/health"
    response = Mock(status_code=200, text=" service ready\n")

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_url(url, timeout=0.7, expected_text="service ready")

    assert result == {
        "url": url,
        "ok": True,
        "status_code": 200,
        "reason": "Status and content matched",
    }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)


@pytest.mark.parametrize(
    ("body", "ok"),
    [
        ("healthy", True),
        (" healthy\r\n", True),
        ("unhealthy", False),
        ("not healthy", False),
        ("Healthy", False),
    ],
)
def test_default_text_check_requires_exact_body(body, ok):
    response = Mock(status_code=200, text=body)
    with patch("health_checker.checks.requests.get", return_value=response):
        result = checks.check_url("http://service.test/health")

    assert result["ok"] is ok
    assert result["status_code"] == 200


def test_text_check_wrong_content():
    url = "http://service.test/health"
    response = Mock(status_code=200, text="maintenance")

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_url(url, timeout=0.7, expected_text="ready")

    assert result == {
        "url": url,
        "ok": False,
        "status_code": 200,
        "reason": "Response body did not match the expected text",
    }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)


def test_text_check_http_error():
    url = "http://service.test/health"
    response = Mock(status_code=503, text="ready")

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_url(url, timeout=0.7, expected_text="ready")

    assert result == {
        "url": url,
        "ok": False,
        "status_code": 503,
        "reason": "Expected HTTP 200, got 503",
    }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)


def test_checkers_handle_timeout():
    url = "http://service.test/health"

    for checker in (checks.check_url, checks.check_json_url):
        with patch(
            "health_checker.checks.requests.get",
            side_effect=requests.exceptions.Timeout("simulated timeout"),
        ) as get:
            result = checker(url, timeout=0.7)

        assert result["url"] == url
        assert result["ok"] is False
        assert result["status_code"] is None
        assert "timeout" in result["reason"].lower()
        get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)


def test_checkers_handle_connection_error():
    url = "http://service.test/health"

    for checker in (checks.check_url, checks.check_json_url):
        with patch(
            "health_checker.checks.requests.get",
            side_effect=requests.exceptions.ConnectionError("connection refused"),
        ) as get:
            result = checker(url, timeout=0.7)

        assert result["url"] == url
        assert result["ok"] is False
        assert result["status_code"] is None
        assert result["reason"] == "Request failed: ConnectionError"
        get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)


def test_json_check_success():
    url = "http://service.test/health"
    response = Mock(status_code=200)
    response.json.return_value = {"status": "ok", "ready": True}

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_json_url(url, timeout=0.7)

    assert result == {
        "url": url,
        "ok": True,
        "status_code": 200,
        "reason": "JSON health fields matched",
    }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)
    response.json.assert_called_once()


def test_json_check_malformed_body():
    url = "http://service.test/health"
    response = Mock(status_code=200)
    response.json.side_effect = requests.exceptions.JSONDecodeError('Invalid JSON', 'not json', 0)

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_json_url(url, timeout=0.7)

    assert result == {
            "url": url,
            "ok": False,
            "status_code": 200,
            "reason": "Response body is not valid JSON",
        }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)
    response.json.assert_called_once()


def test_json_check_http_error_skips_decoding():
    url = "http://service.test/health"
    response = Mock(status_code=503)

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_json_url(url, timeout=0.7)

    assert result == {
        "url": url,
        "ok": False,
        "status_code": 503,
        "reason": "Expected HTTP 200, got 503",
    }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)
    response.json.assert_not_called()


def test_json_check_unhealthy_payload():
    url = "http://service.test/health"
    response = Mock(status_code=200)
    response.json.return_value = {"status": "ok", "ready": False}

    with patch("health_checker.checks.requests.get", return_value=response) as get:
        result = checks.check_json_url(url, timeout=0.7)

    assert result == {
        "url": url,
        "ok": False,
        "status_code": 200,
        "reason": "Expected ready to be true",
    }
    get.assert_called_once_with(url, timeout=0.7, allow_redirects=False)
    response.json.assert_called_once()
