"""Parse CLI options, run health checks, and print the batch report."""

import argparse
import logging
from math import isfinite

from .checks import check_targets
from .reports import format_batch_report, format_json_report

logger = logging.getLogger(__name__)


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
        help="Case-sensitive substring required in text mode (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help="Positive finite request timeout in seconds (default: %(default)s)",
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
    if not isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a finite number greater than 0.")
    if args.check_mode == "text" and not args.expected_text.strip():
        parser.error("--expected-text must contain at least one non-whitespace character.")

    configure_logging(args.verbose)
    logger.info("Checking endpoints: %s", ", ".join(args.urls))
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
