"""Command line entry point for qnx-bootlab.

Usage::

    python -m qnx_bootlab.cli sample.build [--rootdir DIR] [--out report.html]

Exit code: 2 when errors were found, 1 when only warnings, 0 when clean.
"""

from __future__ import annotations

import argparse
import sys

from .audit import audit
from .parser import parse_buildfile
from .report import render_report, render_summary


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="qnx-bootlab",
        description="Audit a QNX mkifs buildfile and emit an HTML report.",
    )
    ap.add_argument("buildfile", help="path to the .build file to audit")
    ap.add_argument("--rootdir", default=None,
                    help="host root the buildfile's paths are relative to")
    ap.add_argument("--out", default=None,
                    help="write the HTML report to this file")
    args = ap.parse_args(argv)

    try:
        build = parse_buildfile(args.buildfile)
    except OSError as exc:
        print(f"qnx-bootlab: cannot read {args.buildfile}: {exc}",
              file=sys.stderr)
        return 2
    except Exception as exc:  # ParseError and friends
        print(f"qnx-bootlab: {exc}", file=sys.stderr)
        return 2

    findings = audit(build)
    print(render_summary(build, findings))
    for f in findings:
        print(f"  [{f.severity.upper()}] {f.rule}: {f.message}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(render_report(build, findings))
        print(f"report written to {args.out}")
    errors = any(f.severity == "error" for f in findings)
    warnings = any(f.severity == "warning" for f in findings)
    return 2 if errors else 1 if warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
