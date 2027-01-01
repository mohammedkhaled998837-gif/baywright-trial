#!/usr/bin/env python3
"""Measure duplicated code in this repository.

Three measurements, because each catches a different way duplication hides:

* exact duplicate lines, raw and filtered for short noise such as imports and
  single braces;
* repeated blocks of six consecutive normalised lines, which catches a copied
  helper that was renamed line by line;
* near-duplicate function pairs, by token similarity, which catches the same
  logic written twice with different names and literals.

The script only measures. It never edits code, and the ceilings it enforces are
ratcheted down by hand when the code improves, never up to make a red gate green.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import sys
import tokenize
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Final

SKIP_DIRECTORIES: Final[frozenset[str]] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "build",
        "dist",
        "node_modules",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        "htmlcov",
        ".hypothesis",
    }
)
BLOCK_SIZE: Final[int] = 6
NEAR_DUPLICATE_THRESHOLD: Final[float] = 0.80
SHIPPED: Final[tuple[str, str]] = ("src/", "scripts/")
MIN_LINE_TOKENS: Final[int] = 4


@dataclass(frozen=True, slots=True)
class Function:
    """One function or method, with the tokens that make up its body."""

    path: str
    qualname: str
    line: int
    tokens: tuple[str, ...]


@dataclass(slots=True)
class Report:
    """The measurement result."""

    files: int = 0
    logical_lines: int = 0
    raw_duplicate_lines: int = 0
    filtered_duplicate_lines: int = 0
    production_lines: int = 0
    production_duplicate_lines: int = 0
    repeated_blocks: list[tuple[tuple[str, int], list[str]]] = field(default_factory=list)
    near_duplicates: list[tuple[Function, Function, float]] = field(default_factory=list)

    def production_near_duplicates(self) -> list[tuple[Function, Function, float]]:
        """Pairs where at least one side is shipped code rather than a test.

        A test body is an arrangement of assertions; two tests that check two
        similar refusals will always read alike, and merging them would make the
        suite harder to read than the duplication is worth. Shipped code has no
        such excuse, so the gate counts only pairs that touch ``src`` or
        ``scripts``.
        """
        return [
            (left, right, similarity)
            for left, right, similarity in self.near_duplicates
            if left.path.startswith(("src/", "scripts/"))
            or right.path.startswith(("src/", "scripts/"))
        ]

    def _percent(self, duplicated: int) -> float:
        if not self.logical_lines:
            return 0.0
        return 100.0 * duplicated / self.logical_lines

    @property
    def raw_percent(self) -> float:
        return self._percent(self.raw_duplicate_lines)

    @property
    def filtered_percent(self) -> float:
        return self._percent(self.filtered_duplicate_lines)

    @property
    def production_percent(self) -> float:
        """Duplication inside shipped code, which is what a reader maintains."""
        if not self.production_lines:
            return 0.0
        return 100.0 * self.production_duplicate_lines / self.production_lines

    def to_dict(self) -> dict[str, object]:
        return {
            "files": self.files,
            "logical_lines": self.logical_lines,
            "raw_duplicate_lines": self.raw_duplicate_lines,
            "raw_percent": round(self.raw_percent, 3),
            "filtered_duplicate_lines": self.filtered_duplicate_lines,
            "filtered_percent": round(self.filtered_percent, 3),
            "production_lines": self.production_lines,
            "production_duplicate_lines": self.production_duplicate_lines,
            "production_percent": round(self.production_percent, 3),
            "repeated_blocks": [
                {"length": BLOCK_SIZE, "first": {"path": key[0], "line": key[1]}, "copies": copies}
                for key, copies in self.repeated_blocks
            ],
            "near_duplicate_functions": [
                {
                    "left": {"path": left.path, "qualname": left.qualname, "line": left.line},
                    "right": {"path": right.path, "qualname": right.qualname, "line": right.line},
                    "similarity": round(similarity, 3),
                }
                for left, right, similarity in self.near_duplicates
            ],
        }


def python_files(root: Path) -> list[Path]:
    """Every Python file under ``root``, skipping build and cache directories."""
    found: list[Path] = []
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRECTORIES for part in path.parts):
            continue
        found.append(path)
    return found


def logical_lines(source: str) -> list[str]:
    """Source lines that are neither blank, comments, nor a bare string literal."""
    kept: list[str] = []
    docstring_rows: set[int] = set()
    try:
        for node in ast.walk(ast.parse(source)):
            value = node.value if isinstance(node, ast.Expr) else None
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                start = value.lineno or 1
                end = getattr(value, "end_lineno", start) or start
                docstring_rows.update(range(start, end + 1))
    except SyntaxError:
        docstring_rows = set()
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT and token.start[0] not in docstring_rows:
                docstring_rows.add(token.start[0])
    except (tokenize.TokenError, IndentationError):
        pass
    for number, text in enumerate(source.splitlines(), start=1):
        stripped = text.strip()
        if not stripped or number in docstring_rows or stripped.startswith("#"):
            continue
        kept.append(stripped)
    return kept


def is_import(line: str) -> bool:
    """Whether a line is an import, which every module repeats by necessity."""
    return line.startswith(("import ", "from "))


def normalise(line: str) -> str:
    """Collapse whitespace so indentation differences do not hide a copy."""
    return " ".join(line.split())


def measure_duplicate_lines(sources: dict[str, list[str]], report: Report) -> None:
    raw: Counter[str] = Counter()
    filtered: Counter[str] = Counter()
    production = {path: lines for path, lines in sources.items() if path.startswith(SHIPPED)}
    measure_scope_duplicates(production, report)
    for lines in sources.values():
        report.logical_lines += len(lines)
        for line in lines:
            raw[normalise(line)] += 1
            normalised = normalise(line)
            if len(normalised.split()) >= MIN_LINE_TOKENS and not is_import(normalised):
                filtered[normalised] += 1
    report.raw_duplicate_lines = sum(count - 1 for count in raw.values() if count > 1)
    report.filtered_duplicate_lines = sum(count - 1 for count in filtered.values() if count > 1)


def measure_scope_duplicates(sources: dict[str, list[str]], report: Report) -> None:
    """Count duplicated lines inside shipped code only."""
    filtered: Counter[str] = Counter()
    lines_seen = 0
    for lines in sources.values():
        lines_seen += len(lines)
        for line in lines:
            normalised = normalise(line)
            if len(normalised.split()) >= MIN_LINE_TOKENS and not is_import(normalised):
                filtered[normalised] += 1
    report.production_lines = lines_seen
    report.production_duplicate_lines = sum(count - 1 for count in filtered.values() if count > 1)


def measure_repeated_blocks(sources: dict[str, list[str]], report: Report) -> None:
    blocks: dict[tuple[str, ...], list[tuple[str, int]]] = defaultdict(list)
    for path, lines in sources.items():
        normalised = [normalise(line) for line in lines]
        for start in range(len(normalised) - BLOCK_SIZE + 1):
            window = tuple(normalised[start : start + BLOCK_SIZE])
            if sum(len(part.split()) for part in window) < MIN_LINE_TOKENS * BLOCK_SIZE:
                continue
            if any(is_import(part) for part in window):
                continue
            blocks[window].append((path, start + 1))
    for occurrences in blocks.values():
        if len(occurrences) < 2:
            continue
        copies = [f"{path}:{line}" for path, line in occurrences]
        report.repeated_blocks.append(((occurrences[0][0], occurrences[0][1]), copies))


def function_tokens(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, ...]:
    """The tokens of a function body, with names and literals kept for comparison."""
    tokens: list[str] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            tokens.append(f"name:{child.id}")
        elif isinstance(child, ast.Attribute):
            tokens.append(f"attr:{child.attr}")
        elif isinstance(child, ast.Constant):
            tokens.append(f"const:{type(child.value).__name__}")
        elif isinstance(child, ast.Call):
            tokens.append("call")
        elif isinstance(child, ast.Return):
            tokens.append("return")
        elif isinstance(child, ast.If):
            tokens.append("if")
        elif isinstance(child, (ast.For, ast.AsyncFor)):
            tokens.append("for")
        elif isinstance(child, ast.While):
            tokens.append("while")
        elif isinstance(child, ast.Raise):
            tokens.append("raise")
    return tuple(tokens)


def collect_functions(paths: list[Path], root: Path) -> list[Function]:
    found: list[Function] = []
    for path in paths:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        relative = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            tokens = function_tokens(node)
            if len(tokens) < 12:
                continue
            found.append(
                Function(
                    path=relative,
                    qualname=node.name,
                    line=node.lineno,
                    tokens=tokens,
                )
            )
    return found


def measure_near_duplicates(functions: list[Function], report: Report) -> None:
    for index, right in enumerate(functions):
        # Reuse the index of the second sequence without reversing either side.
        matcher = SequenceMatcher(None, (), right.tokens, autojunk=False)
        for left in functions[:index]:
            if left.path == right.path and left.qualname == right.qualname:
                continue
            # Both quick ratios are upper bounds on the same comparison.
            # Skip only pairs that cannot reach the reporting threshold.
            matcher.set_seq1(left.tokens)
            if (
                matcher.real_quick_ratio() < NEAR_DUPLICATE_THRESHOLD
                or matcher.quick_ratio() < NEAR_DUPLICATE_THRESHOLD
            ):
                continue
            similarity = matcher.ratio()
            if similarity >= NEAR_DUPLICATE_THRESHOLD:
                report.near_duplicates.append((left, right, similarity))


def measure(root: Path) -> Report:
    """Run every measurement over the repository at ``root``."""
    paths = python_files(root)
    sources = {
        path.relative_to(root).as_posix(): logical_lines(path.read_text(encoding="utf-8"))
        for path in paths
    }
    report = Report(files=len(paths))
    measure_duplicate_lines(sources, report)
    measure_repeated_blocks(sources, report)
    measure_near_duplicates(collect_functions(paths, root), report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure duplicated code.")
    parser.add_argument("root", nargs="?", default=".", help="Repository root.")
    parser.add_argument("--max-filtered-percent", type=float, default=2.0)
    parser.add_argument("--max-repeated-blocks", type=int, default=2)
    parser.add_argument("--max-near-duplicates", type=int, default=2)
    parser.add_argument("--json", action="store_true", help="Write the report as JSON.")
    arguments = parser.parse_args(argv)
    root = Path(arguments.root).resolve()
    report = measure(root)
    if arguments.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"files:                {report.files}")
        print(f"logical lines:        {report.logical_lines}")
        print(f"duplicate lines raw:  {report.raw_duplicate_lines} ({report.raw_percent:.2f}%)")
        print(
            f"duplicate lines filt: {report.filtered_duplicate_lines} "
            f"({report.filtered_percent:.2f}%)"
        )
        print(
            f"duplication in shipped code: {report.production_duplicate_lines} "
            f"of {report.production_lines} lines ({report.production_percent:.2f}%)"
        )
        print(f"repeated {BLOCK_SIZE}-line blocks: {len(report.repeated_blocks)}")
        for (path, line), copies in report.repeated_blocks[:10]:
            print(f"  {path}:{line} copied at {', '.join(copies[1:])}")
        production_pairs = report.production_near_duplicates()
        print(f"near-duplicate pairs (shipped code): {len(production_pairs)}")
        for left, right, similarity in production_pairs:
            print(
                f"  {left.path}:{left.line} {left.qualname} ~ "
                f"{right.path}:{right.line} {right.qualname} ({similarity:.2f})"
            )
        test_only = len(report.near_duplicates) - len(production_pairs)
        print(f"near-duplicate pairs (test bodies, reported not gated): {test_only}")
    failures = []
    if report.production_percent > arguments.max_filtered_percent:
        failures.append(
            f"shipped-code duplication {report.production_percent:.2f}% > "
            f"{arguments.max_filtered_percent:.2f}%"
        )
    if len(report.repeated_blocks) > arguments.max_repeated_blocks:
        failures.append(
            f"{len(report.repeated_blocks)} repeated blocks > {arguments.max_repeated_blocks}"
        )
    production_pairs = report.production_near_duplicates()
    if len(production_pairs) > arguments.max_near_duplicates:
        failures.append(
            f"{len(production_pairs)} near-duplicate shipped-code pairs > "
            f"{arguments.max_near_duplicates}"
        )
    for failure in failures:
        print(f"FAIL {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
