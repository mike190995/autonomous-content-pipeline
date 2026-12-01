"""CLI runner for the Cirrus Cloud Lab Pre-Launch Hybrid Teaser Opaque-Box & White-Box E2E Suite.

Usage:
  .venv\\Scripts\\python.exe -B tests/e2e_prelaunch_teaser/run_e2e_suite.py --tier {1,2,3,4,5,all} [--self-test]
"""

from __future__ import annotations

import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

import argparse
from pathlib import Path

import pytest


class _OutcomeCollector:
    """Track exact pytest test outcomes so silent skips or collection errors fail the suite."""

    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0
        self.errors = 0
        self.skipped = 0

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "call":
            if report.passed:
                self.passed += 1
            elif report.failed:
                self.failed += 1
            elif report.skipped:
                self.skipped += 1
        elif report.when in {"setup", "teardown"}:
            if report.failed:
                self.errors += 1
            elif report.skipped:
                self.skipped += 1


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Cirrus Cloud Lab Pre-Launch Teaser Opaque-Box E2E Test Suite."
    )
    parser.add_argument(
        "--tier",
        choices=("1", "2", "3", "4", "5", "all"),
        default="all",
        help="Select test tier (1, 2, 3, 4, 5, or all).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Validate positive & negative assertions against isolated synthetic fixtures + MockPostizServer.",
    )
    parser.add_argument(
        "--output-root",
        default=None,
        help="Override target teaser output directory path.",
    )
    parser.add_argument(
        "--postiz-url",
        default=None,
        help="Override Postiz base URL (default http://localhost:4007).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args, extra_pytest_args = parser.parse_known_args(argv)

    suite_dir = Path(__file__).resolve().parent
    workspace_root = suite_dir.parents[1]
    if str(workspace_root) not in sys.path:
        sys.path.insert(0, str(workspace_root))

    marker_expr = (
        "tier1 or tier2 or tier3 or tier4 or tier5"
        if args.tier == "all"
        else f"tier{args.tier}"
    )

    pytest_args: list[str] = [
        str(suite_dir),
        "-m",
        marker_expr,
    ]
    if "no:cacheprovider" not in extra_pytest_args:
        pytest_args.extend(["-p", "no:cacheprovider"])
    if args.self_test:
        pytest_args.append("--self-test")
    if args.output_root:
        pytest_args.extend(["--output-root", str(args.output_root)])
    if args.postiz_url:
        pytest_args.extend(["--postiz-url", str(args.postiz_url)])
    pytest_args.extend(extra_pytest_args)

    collector = _OutcomeCollector()
    rc = int(pytest.main(pytest_args, plugins=[collector]))

    print(
        f"\n[E2E SUMMARY] tier={args.tier} self_test={args.self_test} | "
        f"passed={collector.passed} failed={collector.failed} "
        f"errors={collector.errors} skipped={collector.skipped} pytest_rc={rc}"
    )

    all_ok = (
        rc == 0
        and collector.failed == 0
        and collector.errors == 0
        and collector.skipped == 0
        and collector.passed > 0
    )
    return 0 if all_ok else (rc if rc != 0 else 1)


if __name__ == "__main__":
    raise SystemExit(main())
