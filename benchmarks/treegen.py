"""Deterministic synthetic documentation trees with a known number of injected defects.

All content is made up. Because the number of broken links and broken anchors is recorded while
the tree is generated, the result doubles as a ground-truth oracle for the link rules.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

SECTIONS = ("alpha", "beta", "gamma")


@dataclass(frozen=True)
class TreeSpec:
    files: int = 1000
    dirs: int = 50
    links_per_file: int = 5
    broken_file_ratio: float = 0.02
    broken_anchor_ratio: float = 0.02
    seed: int = 1


@dataclass
class TreeStats:
    files: int = 0
    links: int = 0
    broken_files: int = 0
    broken_anchors: int = 0


def _rel(index: int, dirs: int) -> str:
    return f"d{index % dirs:03d}/f{index:05d}.md"


def generate_tree(root: Path, spec: TreeSpec) -> TreeStats:
    """Write ``spec.files`` Markdown files under ``root`` and return what was injected."""
    rng = random.Random(spec.seed)
    stats = TreeStats(files=spec.files)
    for i in range(spec.files):
        source_dir = f"d{i % spec.dirs:03d}"
        lines = [f"# Document {i}", "", "## Alpha", ""]
        for k in range(spec.links_per_file):
            target = rng.randrange(spec.files)
            roll = rng.random()
            stats.links += 1
            if roll < spec.broken_file_ratio:
                dest = f"missing-{i}-{k}.md"
                stats.broken_files += 1
            elif roll < spec.broken_file_ratio + spec.broken_anchor_ratio:
                dest = f"../{_rel(target, spec.dirs)}#no-such-section"
                stats.broken_anchors += 1
            else:
                section = SECTIONS[rng.randrange(len(SECTIONS))]
                dest = f"../{_rel(target, spec.dirs)}#{section}"
            lines.append(f"See [document {target}]({dest}) for details ({k}).")
            lines.append("")
        lines += [
            "## Beta",
            "",
            "A reference link: [the reference][r1].",
            "",
            "### Gamma",
            "",
            "```text",
            "[not a link](nowhere.md)",
            "```",
            "",
            "[r1]: https://example.com/",
        ]
        path = root / source_dir / f"f{i:05d}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")
    return stats
