"""Command-line interface for share-check."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from share_check import __version__
from share_check.auditor import (
    audit_directory,
    init_metadata_scaffold,
    render_markdown_report,
    render_terminal_report,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="share-check",
        description=(
            "Pre-deposit scientific dataset linter and SHARE 2.0 (0-100) readiness auditor. "
            "Inspects local files and metadata sidecars without uploading any data."
        ),
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to the local dataset directory to audit (default: current directory).",
    )
    parser.add_argument("--json", dest="json_out", help="Write canonical JSON audit receipt to this path.")
    parser.add_argument("--markdown", dest="md_out", help="Write Markdown report and README badge to this path.")
    parser.add_argument(
        "--min-score",
        type=int,
        default=None,
        help="Exit with code 1 if local SHARE score is strictly below this threshold (for CI).",
    )
    parser.add_argument(
        "--init-metadata",
        action="store_true",
        help="Generate starter datapackage.json (with SHA-256 checksums) and CITATION.cff if missing, then audit.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing datapackage.json / CITATION.cff when used with --init-metadata.",
    )
    parser.add_argument("--quiet", action="store_true", help="Suppress terminal report output.")
    parser.add_argument("--version", action="version", version=f"share-check {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    target = Path(args.path)
    if args.init_metadata:
        created = init_metadata_scaffold(target, force=args.force)
        if not args.quiet:
            if created:
                print(f"Created metadata scaffold: {', '.join(created)}")
            else:
                print("Metadata files already exist (pass --force to overwrite).")

    report = audit_directory(target)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")

    if args.md_out:
        md_path = Path(args.md_out)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown_report(report), encoding="utf-8")

    if not args.quiet:
        print(render_terminal_report(report))

    if args.min_score is not None and report.share_score < args.min_score:
        print(
            f"FAIL: local SHARE score {report.share_score} is below --min-score {args.min_score}.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
