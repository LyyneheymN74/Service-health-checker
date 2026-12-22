"""Render the CLI's human-readable and machine-readable reports."""

import json


def format_result(result):
    """Render one check result on a single line."""
    outcome = "OK" if result["ok"] else "FAIL"
    status_code = result["status_code"]
    status = "no response" if status_code is None else f"HTTP {status_code}"
    return f"{outcome} | {result['url']} | {status} | {result['reason']}"


def format_batch_report(summary):
    """Render one line per check followed by the batch totals."""
    lines = [format_result(result) for result in summary["results"]]
    lines.append(
        f"Summary: {summary['total']} total, {summary['healthy']} healthy, "
        f"{summary['failed']} failed"
    )
    return "\n".join(lines)


def format_json_report(summary):
    """Serialize the complete batch, including each check result."""
    return json.dumps(summary, indent=2)
