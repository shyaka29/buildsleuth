"""Command-line interface for BuildSleuth."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from buildsleuth.analyzer import Analysis, analyze_file, render_markdown, render_sarif, analyze_text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="buildsleuth",
        description="Group and explain likely failures in CI logs or JUnit XML reports.",
    )
    parser.add_argument("files", nargs="+", type=Path, help="Log files or JUnit XML reports")
    parser.add_argument("--format", choices=("markdown", "json", "sarif"), default="markdown", help="Output format (default: markdown)")
    parser.add_argument("--fail-on-empty", action="store_true", help="Return exit code 1 when no recognizable failures are found")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    analyses: list[Analysis] = []
    for path in args.files:
        try:
            if str(path) == "-":
                analyses.append(analyze_text(sys.stdin.read(), "<stdin>"))
            else:
                analyses.append(analyze_file(path))
        except ValueError as exc:
            print(f"buildsleuth: {exc}", file=sys.stderr)
            return 2
    if args.format == "json":
        result = {
            "inputs": [analysis.to_dict() for analysis in analyses],
            "failure_count": sum(len(analysis.failures) for analysis in analyses),
            "report": render_markdown(analyses),
        }
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.format == "sarif":
        print(render_sarif(analyses), end="")
    else:
        print(render_markdown(analyses), end="")
    total = sum(len(analysis.failures) for analysis in analyses)
    return 1 if args.fail_on_empty and total == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())

