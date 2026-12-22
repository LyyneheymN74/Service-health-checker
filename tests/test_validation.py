"""Payload validation and result summaries."""

from copy import deepcopy

from health_checker.checks import summarize_results, validate_health_payload


def test_valid_health_payload():
    payload = {"status": "ok", "ready": True}

    result = validate_health_payload(payload)

    assert result["ok"] is True
    assert result["reason"] == "JSON health fields matched"


def test_extra_fields_are_allowed():
    payload = {"status": "ok", "ready": True, "time": 7}
    result = validate_health_payload(payload)

    assert result["ok"] is True
    assert result["reason"] == "JSON health fields matched"


def test_non_object_payloads_are_rejected():
    for payload in ([], None):
        result = validate_health_payload(payload)

        assert result["ok"] is False
        assert result["reason"] == "Expected a JSON object"


def test_missing_status_is_rejected():
    payload = {"ready": True}

    result = validate_health_payload(payload)

    assert result["ok"] is False
    assert result["reason"] == "Missing field: status"


def test_degraded_status_is_rejected():
    payload = {"status": "degraded", "ready": True}

    result = validate_health_payload(payload)

    assert result["ok"] is False
    assert result["reason"] == "Expected status 'ok'"


def test_missing_ready_is_rejected():
    payload = {"status": "ok"}

    result = validate_health_payload(payload)

    assert result["ok"] is False
    assert result["reason"] == "Missing field: ready"


def test_false_ready_is_rejected():
    payload = {"status": "ok", "ready": False}

    result = validate_health_payload(payload)

    assert result["ok"] is False
    assert result["reason"] == "Expected ready to be true"


def test_numeric_ready_is_rejected():
    payload = {"status": "ok", "ready": 1}

    result = validate_health_payload(payload)

    assert result["ok"] is False
    assert result["reason"] == "Expected ready to be true"


def test_string_ready_is_rejected():
    payload = {"status": "ok", "ready": "true"}

    result = validate_health_payload(payload)

    assert result["ok"] is False
    assert result["reason"] == "Expected ready to be true"


def test_all_healthy_summary():
    results = [
        {"url": "http://service-a/health", "ok": True,
         "status_code": 200, "reason": "Status and content matched"},
        {"url": "http://service-b/health", "ok": True,
         "status_code": 200, "reason": "Status and content matched"},
    ]

    summary = summarize_results(results)

    assert summary["total"] == 2
    assert summary["healthy"] == 2
    assert summary["failed"] == 0
    assert summary["all_ok"] is True


def test_mixed_summary():
    results = [
        {"url": "http://service-a/health", "ok": True,
         "status_code": 200, "reason": "Status and content matched"},
        {"url": "http://service-b/health", "ok": False,
         "status_code": 200, "reason": "Status and content matched"},
        {"url": "http://service-c/health", "ok": True,
         "status_code": 200, "reason": "Status and content matched"}
    ]

    summary = summarize_results(results)

    assert summary["total"] == 3
    assert summary["healthy"] == 2
    assert summary["failed"] == 1
    assert summary["all_ok"] is False


def test_all_failed_summary():
    results = [
        {"url": "http://service-a/health", "ok": False,
         "status_code": 200, "reason": "Status and content matched"},
        {"url": "http://service-b/health", "ok": False,
         "status_code": 200, "reason": "Status and content matched"},
    ]

    summary = summarize_results(results)

    assert summary["total"] == 2
    assert summary["healthy"] == 0
    assert summary["failed"] == 2
    assert summary["all_ok"] is False


def test_empty_summary():
    results = []

    summary = summarize_results(results)

    assert summary["total"] == 0
    assert summary["healthy"] == 0
    assert summary["failed"] == 0
    assert summary["all_ok"] is False
    assert summary["results"] == []


def test_summary_preserves_results():
    results = [
        {"url": "http://service-a/health", "ok": True,
         "status_code": 200, "reason": "Status and content matched"},
        {"url": "http://service-a/health", "ok": False,
         "status_code": 200, "reason": "Expected ready to be true"},
    ]
    before = deepcopy(results)

    summary = summarize_results(results)

    assert summary["results"] == before
    assert results == before
