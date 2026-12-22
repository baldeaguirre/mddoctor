"""Benchmark mddoctor on a generated docs tree and check it against the injected defects.

Usage::

    python -m benchmarks.run --files 10000
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

from benchmarks.treegen import TreeSpec, generate_tree
from mddoctor.config import Config
from mddoctor.discovery import find_markdown_files
from mddoctor.documents import DocumentCache
from mddoctor.engine import lint_files


def run(files: int, seed: int) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="mddoctor-bench-") as tmp:
        root = Path(tmp)
        started = time.perf_counter()
        stats = generate_tree(root, TreeSpec(files=files, seed=seed))
        generate_s = time.perf_counter() - started

        config = Config(root=root)
        started = time.perf_counter()
        found = find_markdown_files([root], config)
        discover_s = time.perf_counter() - started

        # Reading + parsing is timed separately from rule checking, because on some systems
        # (for example Windows with real-time antivirus) opening fresh files dominates.
        cache = DocumentCache()
        started = time.perf_counter()
        for path in found:
            cache.get(path)
        load_s = time.perf_counter() - started

        started = time.perf_counter()
        result = lint_files(found, config, cache=cache)
        lint_s = time.perf_counter() - started

    counts: dict[str, int] = {}
    for diagnostic in result.diagnostics:
        counts[diagnostic.code] = counts.get(diagnostic.code, 0) + 1
    oracle_ok = (
        counts.get("MDD001", 0) == stats.broken_files
        and counts.get("MDD002", 0) == stats.broken_anchors
        and set(counts) <= {"MDD001", "MDD002"}
    )
    return {
        "files": files,
        "links": stats.links,
        "injected_broken_files": stats.broken_files,
        "injected_broken_anchors": stats.broken_anchors,
        "reported": counts,
        "oracle_ok": oracle_ok,
        "generate_seconds": round(generate_s, 3),
        "discover_seconds": round(discover_s, 3),
        "load_and_parse_seconds": round(load_s, 3),
        "rule_check_seconds": round(lint_s, 3),
        "total_seconds": round(discover_s + load_s + lint_s, 3),
        "files_per_second": round(files / (discover_s + load_s + lint_s)),
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--files", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)
    report = run(args.files, args.seed)
    print(json.dumps(report, indent=2))
    return 0 if report["oracle_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
