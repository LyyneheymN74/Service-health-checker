"""Check HTTP responses and summarize results in input order."""

import logging

import requests

logger = logging.getLogger(__name__)


def check_url(url, timeout=2.0, expected_text="healthy"):
    """Check for HTTP 200 and a case-sensitive substring in the body."""
    try:
        response = requests.get(url, timeout=timeout, allow_redirects=False)
    except requests.exceptions.Timeout:
        return {
            "url": url,
            "ok": False,
            "status_code": None,
            "reason": f"Request timeout after {timeout} seconds",
        }
    except requests.exceptions.RequestException as error:
        return {
            "url": url,
            "ok": False,
            "status_code": None,
            "reason": f"Request failed: {error}",
        }

    if response.status_code != 200:
        return {
            "url": url,
            "ok": False,
            "status_code": response.status_code,
            "reason": f"Expected HTTP 200, got {response.status_code}",
        }

    if expected_text not in response.text:
        return {
            "url": url,
            "ok": False,
            "status_code": response.status_code,
            "reason": f"Expected text '{expected_text}' was not found",
        }

    return {
        "url": url,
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
    try:
        response = requests.get(url, timeout=timeout, allow_redirects=False)
    except requests.exceptions.Timeout:
        return {
            "url": url,
            "ok": False,
            "status_code": None,
            "reason": f"Request timeout after {timeout} seconds",
        }
    except requests.exceptions.RequestException as error:
        return {
            "url": url,
            "ok": False,
            "status_code": None,
            "reason": f"Request failed: {error}",
        }

    if response.status_code != 200:
        return {
            "url": url,
            "ok": False,
            "status_code": response.status_code,
            "reason": f"Expected HTTP 200, got {response.status_code}",
        }

    try:
        payload = response.json()
    except requests.exceptions.JSONDecodeError:
        return {
            "url": url,
            "ok": False,
            "status_code": response.status_code,
            "reason": "Response body is not valid JSON",
        }

    validation = validate_health_payload(payload)
    return {
        "url": url,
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
        logger.info("Checking %s", url)
        if check_mode == "text":
            result = check_url(url, timeout=timeout, expected_text=expected_text)
        else:
            result = check_json_url(url, timeout=timeout)

        results.append(result)
        if result["ok"]:
            logger.info("Check passed for %s: %s", url, result["reason"])
        else:
            logger.warning("Check failed for %s: %s", url, result["reason"])

    return summarize_results(results)
