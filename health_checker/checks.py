"""Check HTTP responses and summarize results in input order."""

import logging
from urllib.parse import urlsplit, urlunsplit

import requests

logger = logging.getLogger(__name__)


def redact_url(url):
    """Return an endpoint label with userinfo, query data, and fragments removed."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return "[invalid URL]"

    host = parts.netloc.rpartition("@")[2]
    if parts.scheme not in ("http", "https") or not host:
        return "[invalid URL]"

    query = "[REDACTED]" if parts.query else ""
    return urlunsplit((parts.scheme, host, parts.path, query, ""))


def check_url(url, timeout=2.0, expected_text="healthy"):
    """Check for HTTP 200 and an exact, case-sensitive match after trimming."""
    display_url = redact_url(url)
    try:
        response = requests.get(url, timeout=timeout, allow_redirects=False)
    except requests.exceptions.Timeout:
        return {
            "url": display_url,
            "ok": False,
            "status_code": None,
            "reason": f"Request timeout after {timeout} seconds",
        }
    except requests.exceptions.RequestException as error:
        return {
            "url": display_url,
            "ok": False,
            "status_code": None,
            "reason": f"Request failed: {type(error).__name__}",
        }

    if response.status_code != 200:
        return {
            "url": display_url,
            "ok": False,
            "status_code": response.status_code,
            "reason": f"Expected HTTP 200, got {response.status_code}",
        }

    if response.text.strip() != expected_text.strip():
        return {
            "url": display_url,
            "ok": False,
            "status_code": response.status_code,
            "reason": "Response body did not match the expected text",
        }

    return {
        "url": display_url,
        "ok": True,
        "status_code": response.status_code,
        "reason": "Status and content matched",
    }


def validate_health_payload(payload):
    """Require a JSON object with status 'ok' and boolean ready set to true."""
    if not isinstance(payload, dict):
        return {"ok": False, "reason": "Expected a JSON object"}

    if "status" not in payload:
        return {"ok": False, "reason": "Missing field: status"}

    if payload["status"] != "ok":
        return {"ok": False, "reason": "Expected status 'ok'"}

    if "ready" not in payload:
        return {"ok": False, "reason": "Missing field: ready"}

    if payload["ready"] is not True:
        return {"ok": False, "reason": "Expected ready to be true"}

    return {"ok": True, "reason": "JSON health fields matched"}


def check_json_url(url, timeout=2.0):
    """Check for HTTP 200 and validate the JSON health payload."""
    display_url = redact_url(url)
    try:
        response = requests.get(url, timeout=timeout, allow_redirects=False)
    except requests.exceptions.Timeout:
        return {
            "url": display_url,
            "ok": False,
            "status_code": None,
            "reason": f"Request timeout after {timeout} seconds",
        }
    except requests.exceptions.RequestException as error:
        return {
            "url": display_url,
            "ok": False,
            "status_code": None,
            "reason": f"Request failed: {type(error).__name__}",
        }

    if response.status_code != 200:
        return {
            "url": display_url,
            "ok": False,
            "status_code": response.status_code,
            "reason": f"Expected HTTP 200, got {response.status_code}",
        }

    try:
        payload = response.json()
    except requests.exceptions.JSONDecodeError:
        return {
            "url": display_url,
            "ok": False,
            "status_code": response.status_code,
            "reason": "Response body is not valid JSON",
        }

    validation = validate_health_payload(payload)
    return {
        "url": display_url,
        "ok": validation["ok"],
        "status_code": response.status_code,
        "reason": validation["reason"],
    }


def summarize_results(results):
    """Count check outcomes. An empty batch has all_ok set to false."""
    total = 0
    healthy = 0
    for result in results:
        total += 1
        if result["ok"]:
            healthy += 1

    return {
        "total": total,
        "healthy": healthy,
        "failed": total - healthy,
        "all_ok": total > 0 and healthy == total,
        "results": results,
    }


def check_targets(urls, timeout=2.0, check_mode="text", expected_text="healthy"):
    """Check each supplied URL, retaining failures and repeated URLs."""
    results = []
    for url in urls:
        display_url = redact_url(url)
        logger.info("Checking %s", display_url)
        if check_mode == "text":
            result = check_url(url, timeout=timeout, expected_text=expected_text)
        else:
            result = check_json_url(url, timeout=timeout)

        results.append(result)
        if result["ok"]:
            logger.info("Check passed for %s: %s", display_url, result["reason"])
        else:
            logger.warning("Check failed for %s: %s", display_url, result["reason"])

    return summarize_results(results)
