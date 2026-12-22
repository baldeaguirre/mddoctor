"""The generated benchmark tree is a ground-truth oracle for the link rules."""

from __future__ import annotations

from pathlib import Path

from benchmarks.treegen import TreeSpec, generate_tree

from mddoctor.config import Config
from mddoctor.discovery import find_markdown_files
from mddoctor.engine import lint_files


def lint_tree(root: Path, spec: TreeSpec):
    stats = generate_tree(root, spec)
    config = Config(root=root)
    result = lint_files(find_markdown_files([root], config), config)
    codes: dict[str, int] = {}
    for diagnostic in result.diagnostics:
        codes[diagnostic.code] = codes.get(diagnostic.code, 0) + 1
    return stats, codes


def test_reported_defects_match_injected_defects(tmp_path: Path) -> None:
    spec = TreeSpec(files=300, dirs=12, broken_file_ratio=0.05, broken_anchor_ratio=0.05, seed=7)
    stats, codes = lint_tree(tmp_path, spec)
    assert stats.broken_files > 0
    assert stats.broken_anchors > 0
    assert codes == {"MDD001": stats.broken_files, "MDD002": stats.broken_anchors}


def test_clean_tree_has_no_findings(tmp_path: Path) -> None:
    spec = TreeSpec(files=100, dirs=7, broken_file_ratio=0.0, broken_anchor_ratio=0.0, seed=3)
    stats, codes = lint_tree(tmp_path, spec)
    assert stats.links == 500
    assert codes == {}


def test_generation_is_deterministic(tmp_path: Path) -> None:
    first = tmp_path / "a"
    second = tmp_path / "b"
    spec = TreeSpec(files=40, dirs=4, seed=11)
    generate_tree(first, spec)
    generate_tree(second, spec)
    a = {p.relative_to(first): p.read_bytes() for p in first.rglob("*.md")}
    b = {p.relative_to(second): p.read_bytes() for p in second.rglob("*.md")}
    assert a == b
