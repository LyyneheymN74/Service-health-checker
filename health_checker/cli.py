"""Parse CLI options, run health checks, and print the batch report."""

import argparse
import logging

from .checks import check_targets, redact_url
from .reports import format_batch_report, format_json_report

logger = logging.getLogger(__name__)
MAX_TIMEOUT = 300


def configure_logging(verbose=False):
    level = logging.INFO if verbose else logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s", force=True)


def build_parser():
    parser = argparse.ArgumentParser(description="Check the health of HTTP services.")
    parser.add_argument("urls", nargs="+", help="One or more HTTP endpoints to check")
    parser.add_argument(
        "--check-mode",
        choices=["text", "json"],
        default="text",
        help="Validate response text or JSON health fields (default: %(default)s)",
    )
    parser.add_argument(
        "--expected-text",
        default="healthy",
        help="Exact body text after trimming whitespace (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help=f"Request timeout in seconds, greater than 0 and at most {MAX_TIMEOUT} "
        "(default: %(default)s)",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Report format (default: %(default)s)",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="Show check progress and successes"
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= MAX_TIMEOUT:
        parser.error(f"--timeout must be greater than 0 and at most {MAX_TIMEOUT} seconds.")
    if args.check_mode == "text" and not args.expected_text.strip():
        parser.error("--expected-text must contain at least one non-whitespace character.")

    configure_logging(args.verbose)
    logger.info("Checking endpoints: %s", ", ".join(redact_url(url) for url in args.urls))
    summary = check_targets(
        args.urls,
        timeout=args.timeout,
        check_mode=args.check_mode,
        expected_text=args.expected_text,
    )

    report = format_batch_report if args.format == "text" else format_json_report
    print(report(summary))
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
