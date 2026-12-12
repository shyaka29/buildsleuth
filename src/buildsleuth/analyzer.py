"""Core log parsing and failure classification."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable


class Category(StrEnum):
    TEST = "test"
    DEPENDENCY = "dependency"
    NETWORK = "network"
    LINT = "lint"
    BUILD = "build"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Failure:
    category: Category
    summary: str
    source: str
    line: int | None = None
    details: str = ""

    @property
    def fingerprint(self) -> str:
        """Stable identifier for grouping equivalent failures across runs."""
        normalized = self.summary.casefold()
        if " - " in normalized and "::" in normalized.split(" - ", 1)[0]:
            normalized = normalized.split(" - ", 1)[1]
        normalized = re.sub(r"\b\d+\b", "#", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        raw = f"{self.category.value}:{normalized}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True, slots=True)
class FailureGroup:
    fingerprint: str
    category: Category
    summary: str
    occurrences: tuple[Failure, ...]


@dataclass(frozen=True, slots=True)
class Analysis:
    source: str
    failures: tuple[Failure, ...]

    @property
    def groups(self) -> tuple[FailureGroup, ...]:
        grouped: dict[str, list[Failure]] = {}
        for failure in self.failures:
            grouped.setdefault(failure.fingerprint, []).append(failure)
        result = [
            FailureGroup(key, rows[0].category, rows[0].summary, tuple(rows))
            for key, rows in grouped.items()
        ]
        return tuple(sorted(result, key=lambda item: (-len(item.occurrences), item.category, item.summary)))

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "failure_count": len(self.failures),
            "group_count": len(self.groups),
            "groups": [
                {
                    "fingerprint": group.fingerprint,
                    "category": group.category.value,
                    "summary": group.summary,
                    "count": len(group.occurrences),
                    "occurrences": [asdict(item) for item in group.occurrences],
                }
                for group in self.groups
            ],
        }


_RULES: tuple[tuple[Category, re.Pattern[str], str], ...] = (
    (Category.NETWORK, re.compile(r"timed? out|connection reset|name or service not known|temporary failure in name resolution|HTTP Error 5\d\d", re.I), "The runner could not reach a remote service. Check service availability, DNS, and retry policy."),
    (Category.DEPENDENCY, re.compile(r"modulenotfounderror|module not found|no matching distribution|could not find a version|cannot find module|package .* not found|dependency resolution failed", re.I), "A required package may be missing, unavailable, or pinned incompatibly. Check the lockfile and package index."),
    (Category.LINT, re.compile(r"lint|ruff|flake8|eslint|mypy|type error|formatting check|prettier", re.I), "A static analysis or formatting check reported a violation. Open the referenced file and line."),
    (Category.TEST, re.compile(r"assertionerror|assertion failed|assert .* failed|test failed|tests? failed|expected .* (?:got|received)|failed: .*::", re.I), "A test assertion failed. Compare the expected behavior with the actual value and inspect the test context."),
    (Category.BUILD, re.compile(r"compilation failed|build failed|syntaxerror|fatal error:|error: .* not found|cannot compile", re.I), "The project did not compile or package successfully. Start with the earliest compiler error."),
)


def _classify(summary: str) -> tuple[Category, str]:
    for category, pattern, explanation in _RULES:
        if pattern.search(summary):
            return category, explanation
    return Category.UNKNOWN, "No rule matched this failure yet. Inspect the surrounding log lines and add a project-specific rule if useful."


def _clean(line: str) -> str:
    return re.sub(r"^\s*(?:E\s+|FAILED\s+|ERROR\s+|FAIL\s+|✗\s*)", "", line).strip()


def analyze_text(text: str, source: str = "<stdin>") -> Analysis:
    """Find likely failure lines in common test/build logs."""
    failures: list[Failure] = []
    lines = text.splitlines()
    markers = (
        re.compile(r"\b(?:FAILED|ERROR|FAIL)\b", re.I),
        re.compile(r"\b(?:AssertionError|SyntaxError|ModuleNotFoundError|ImportError|TypeError|ReferenceError)\b"),
        re.compile(r"\b(?:error|fatal error):", re.I),
        re.compile(r"\b(?:timed out|connection reset|temporary failure in name resolution)\b", re.I),
        re.compile(r"\b(?:no matching distribution|could not find a version|module not found|cannot find module|dependency resolution failed)\b", re.I),
    )
    seen: set[tuple[int, str]] = set()
    for number, line in enumerate(lines, 1):
        if not any(marker.search(line) for marker in markers):
            continue
        summary = _clean(line)
        if not summary or (number, summary) in seen:
            continue
        seen.add((number, summary))
        category, explanation = _classify(summary)
        start, end = max(0, number - 3), min(len(lines), number + 2)
        details = "\n".join(lines[start:end]).strip()
        failures.append(Failure(category, summary[:300], source, number, explanation + (f"\n\nContext:\n{details}" if details else "")))
    return Analysis(source, tuple(failures))


def analyze_junit(path: Path) -> Analysis:
    """Read failure/error nodes from a JUnit XML report."""
    failures: list[Failure] = []
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise ValueError(f"Could not read JUnit XML: {exc}") from exc
    for case in (element for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "testcase"):
        test_name = "::".join(part for part in (case.get("classname"), case.get("name")) if part)
        for node in (element for element in case if element.tag.rsplit("}", 1)[-1] in {"failure", "error"}):
            message = node.get("message") or (node.text or "").strip().splitlines()[0:1]
            summary = str(message[0] if isinstance(message, list) else message).strip() or "Test reported a failure"
            category, explanation = _classify(summary)
            body = (node.text or "").strip()
            details = explanation + (f"\n\n{body[:1200]}" if body else "")
            failures.append(Failure(category, f"{test_name}: {summary}"[:300], str(path), None, details))
    return Analysis(str(path), tuple(failures))


def analyze_file(path: Path) -> Analysis:
    if path.suffix.casefold() == ".xml":
        return analyze_junit(path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ValueError(f"Could not read {path}: {exc}") from exc
    return analyze_text(text, str(path))


def render_markdown(analyses: Iterable[Analysis]) -> str:
    reports = tuple(analyses)
    groups: dict[str, list[Failure]] = {}
    for analysis in reports:
        for failure in analysis.failures:
            groups.setdefault(failure.fingerprint, []).append(failure)
    ordered = sorted(groups.items(), key=lambda row: (-len(row[1]), row[1][0].category, row[1][0].summary))
    lines = ["# BuildSleuth report", "", f"Analyzed {len(reports)} input(s); found {sum(map(len, groups.values()))} failure occurrence(s) in {len(groups)} group(s).", ""]
    if not ordered:
        lines.append("No recognizable failures found.")
    for fingerprint, occurrences in ordered:
        first = occurrences[0]
        explanation, _, context = first.details.partition("\n\nContext:\n")
        lines.extend([
            f"## {first.category.value.title()}: {first.summary}",
            "",
            f"**Occurrences:** {len(occurrences)}  ",
            f"**Fingerprint:** `{fingerprint}`",
            "",
            explanation,
            "",
        ])
        if context:
            fence = "```"
            while fence in context:
                fence += "`"
            lines.extend([f"{fence}text", context, fence, ""])
        for item in occurrences:
            location = f":{item.line}" if item.line else ""
            lines.append(f"- `{item.source}{location}`")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_sarif(analyses: Iterable[Analysis]) -> str:
    """Render findings as SARIF 2.1.0 for code-scanning consumers."""
    all_failures = [failure for analysis in analyses for failure in analysis.failures]
    categories = sorted({failure.category for failure in all_failures})
    rules = [
        {
            "id": category.value,
            "shortDescription": {"text": f"{category.value.title()} failure"},
        }
        for category in categories
    ]
    results: list[dict[str, object]] = []
    for failure in all_failures:
        result: dict[str, object] = {
            "ruleId": failure.category.value,
            "level": "error",
            "message": {"text": failure.summary},
            "partialFingerprints": {"buildsleuth/v1": failure.fingerprint},
            "properties": {"explanation": failure.details.split("\n\nContext:\n", 1)[0]},
        }
        if failure.line is not None and not failure.source.startswith("<"):
            try:
                resolved = Path(failure.source).resolve()
                try:
                    uri = resolved.relative_to(Path.cwd().resolve()).as_posix()
                except ValueError:
                    uri = resolved.as_uri()
            except (OSError, ValueError):
                uri = failure.source
            result["locations"] = [{"physicalLocation": {
                "artifactLocation": {"uri": uri},
                "region": {"startLine": failure.line},
            }}]
        results.append(result)
    document = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "BuildSleuth", "version": "0.1.0", "rules": rules}},
            "results": results,
        }],
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"

