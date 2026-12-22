"""Batch dispatch, ordering, and logging."""

import logging
from unittest.mock import call, patch

import pytest

from health_checker import checks


@pytest.fixture(autouse=True)
def block_real_http():
    with patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError("Unexpected real HTTP request in unit test"),
    ):
        yield


def test_text_mode_forwards_settings():
    url = "http://service.test/health"
    result = {"url": url, "ok": True, "status_code": 200, "reason": "matched"}

    with patch("health_checker.checks.check_url", return_value=result) as text_check:
        with patch("health_checker.checks.check_json_url") as json_check:
            summary = checks.check_targets(
                [url], timeout=0.7, check_mode="text", expected_text="ready"
            )

    text_check.assert_called_once_with(url, timeout=0.7, expected_text="ready")
    json_check.assert_not_called()
    assert summary == {
        "total": 1, "healthy": 1, "failed": 0,
        "all_ok": True, "results": [result],
    }


def test_json_mode_forwards_settings():
    url1 = "http://service1.test/health"
    url2 = "http://service2.test/health"

    results = [
        {"url": url1, "ok": True, "status_code": 200, "reason": "matched"},
        {"url": url2, "ok": True, "status_code": 200, "reason": "matched"},
    ]

    with patch("health_checker.checks.check_url") as text_check:
        with patch("health_checker.checks.check_json_url", side_effect=results) as json_check:
            summary = checks.check_targets(
                [url1, url2], timeout=0.7, check_mode="json"
            )

    assert json_check.call_args_list == [
        call(url1, timeout=0.7),
        call(url2, timeout=0.7),
    ]

    text_check.assert_not_called()
    assert summary == {
        "total": 2, "healthy": 2, "failed": 0,
        "all_ok": True, "results": results,
    }


def test_batch_continues_after_failed_check():
    url1 = "http://service1.test/health"
    url2 = "http://service2.test/health"

    results = [
        {"url": url1, "ok": False, "status_code": None, "reason": "Request timeout"},
        {"url": url2, "ok": True, "status_code": 200, "reason": "matched"},
    ]

    with patch("health_checker.checks.check_url") as text_check:
        with patch("health_checker.checks.check_json_url", side_effect=results) as json_check:
            summary = checks.check_targets(
                [url1, url2], timeout=0.7, check_mode="json"
            )

    assert json_check.call_args_list == [
        call(url1, timeout=0.7),
        call(url2, timeout=0.7),
    ]

    text_check.assert_not_called()
    assert summary == {
        "total": 2, "healthy": 1, "failed": 1,
        "all_ok": False, "results": results,
    }


def test_batch_preserves_duplicate_urls():
    url1 = "http://service1.test/health"
    url2 = "http://service2.test/health"
    first = {"url": url1, "ok": True, "status_code": 200, "reason": "matched"}
    second = {"url": url2, "ok": False, "status_code": None, "reason": "Request timeout"}
    third = {"url": url1, "ok": False, "status_code": 503, "reason": "Expected HTTP 200, got 503"}

    with patch.object(checks, "check_url", side_effect=[first, second, third]) as text_check:
        with patch.object(checks, "check_json_url") as json_check:
            summary = checks.check_targets(
                [url1, url2, url1], timeout=0.7, check_mode="text", expected_text="healthy"
            )

    assert text_check.call_args_list == [
        call(url1, timeout=0.7, expected_text="healthy"),
        call(url2, timeout=0.7, expected_text="healthy"),
        call(url1, timeout=0.7, expected_text="healthy"),
    ]
    json_check.assert_not_called()
    assert summary == {
        "total": 3,
        "healthy": 1,
        "failed": 2,
        "all_ok": False,
        "results": [first, second, third],
    }


def test_empty_batch_calls_neither_checker():
    for mode in ("text", "json"):
        with patch("health_checker.checks.check_url") as text_check:
            with patch("health_checker.checks.check_json_url") as json_check:
                summary = checks.check_targets([], timeout=0.7, check_mode=mode)

        text_check.assert_not_called()
        json_check.assert_not_called()
        assert summary == {
            "total": 0,
            "healthy": 0,
            "failed": 0,
            "all_ok": False,
            "results": [],
        }


def test_batch_logs_failures_and_successes(caplog):
    caplog.set_level(logging.INFO)
    healthy_url = "http://service1.test/health"
    failed_url = "http://service2.test/health"
    first = {"url": healthy_url, "ok": True, "status_code": 200, "reason": "matched"}
    second = {"url": failed_url, "ok": False, "status_code": None, "reason": "Request timeout"}

    with patch("health_checker.checks.check_url", side_effect=[second, first]) as text_check:
        with patch("health_checker.checks.check_json_url") as json_check:
            summary = checks.check_targets(
                [failed_url, healthy_url], timeout=0.7, check_mode="text", expected_text="healthy"
            )

    for url in (failed_url, healthy_url):
        assert any(
            record.levelno == logging.INFO
            and "Checking" in record.getMessage()
            and url in record.getMessage()
            for record in caplog.records
        )

    assert any(
        record.levelno == logging.WARNING
        and failed_url in record.getMessage()
        and second["reason"] in record.getMessage()
        for record in caplog.records
    )

    assert any(
        record.levelno == logging.INFO
        and healthy_url in record.getMessage()
        and first["reason"] in record.getMessage()
        for record in caplog.records
    )

    assert text_check.call_args_list == [
        call(failed_url, timeout=0.7, expected_text="healthy"),
        call(healthy_url, timeout=0.7, expected_text="healthy"),
    ]
    json_check.assert_not_called()

    assert summary == {
        "total": 2,
        "healthy": 1,
        "failed": 1,
        "all_ok": False,
        "results": [second, first],
    }
