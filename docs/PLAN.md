# mddoctor – Project Plan

`mddoctor` is an offline Markdown link checker and fixer written in Python with no runtime
dependencies. This plan describes where it is today, where it is going, and, for every
milestone, a bar that can be checked by running a command.

## Problem statement

Documentation rots quietly: files are renamed, headings are reworded, and relative links and
`#anchor` fragments stop resolving. Style linters do not catch this. Link checkers that do
usually need a site generator or the network. `mddoctor` validates a docs tree **offline**, the
way GitHub renders it, and is meant to be fast enough to run on every save and in CI.

## Where it is today (v0.1, shipped)

Honest status, so the roadmap below is read against the right baseline.

- A **line-based** Markdown scanner (not a spec-exact parser). It handles ATX headings, fenced
  code, code spans, HTML comments, inline links, reference links, and HTML anchors.
- 16 rules, a config system, inline suppression comments, `check` / `toc` / `rules` commands,
  text / JSON / GitHub-annotation output, and a test suite with about 99% coverage.
- A synthetic benchmark with a ground-truth oracle (see [Scale targets](#scale-targets)).
- Known gaps: no Setext headings, no indented code blocks, no multi-line constructs, no
  wrong-case path detection, no auto-fix, and the link check re-reads targets on every run.

## End goal

An **engine** that is a tool in its own right, not a thin script on top of a library:

1. a spec-exact Markdown **block and inline parser** that keeps exact line and column positions
   for every construct;
2. a project-wide **link graph** with GitHub's anchor rules, exact path casing, and orphan
   detection, which updates **incrementally** when one file changes;
3. a **safe multi-file fixer** that can repair formatting and rewrite links and anchors across
   files without ever changing the meaning of a document;
4. a local **report** that shows the graph and the broken parts in a browser.

## The hard core and how it is checked

| Hard problem | Checkable bar |
| --- | --- |
| Parse Markdown exactly as CommonMark specifies, from scratch, while keeping source positions | Pass the official CommonMark spec examples (block constructs first, then inline), reported as `passed / total` per spec section |
| Produce the same heading anchors GitHub does (Unicode, punctuation, emphasis, duplicates, HTML in headings) | A hand-written corpus of tricky headings with expected slugs, plus a property test that slugs are unique per document |
| Rewrite files safely | Randomized-edit tests: apply the fixer, then check idempotency, no change outside the intended spans, unchanged code blocks, preserved CRLF/BOM, and an identical rendered structure before and after |
| Stay fast at scale | The synthetic benchmark below, with a stated budget |

### Fixer guarantees (the contract)

The fixer must never change the meaning of a document. Concretely, for every fix it applies:

1. **Idempotent.** Running it twice changes nothing the second time.
2. **Scoped.** Only the bytes it reports are modified; everything else is byte-identical.
3. **Code is untouched.** Fenced blocks, indented blocks, and code spans are never edited.
4. **Structure-preserving.** The block and inline structure (headings, links, lists) parses to
   the same tree, apart from the targeted change, so rendered meaning does not change.
5. **Encoding-preserving.** Line endings (LF or CRLF), BOM, and final-newline state are kept.
6. **Respects suppressions.** `mddoctor-disable` comments silence fixes as well as diagnostics.
7. **All or nothing.** A multi-file change is applied only if every file in it can be written;
   otherwise nothing is changed.

## Scale targets

Measured with `python -m benchmarks.run --files N`, which generates a deterministic, made-up
tree (no real data), injects a known number of broken links and anchors, and fails if the tool
reports anything other than exactly those defects.

| Target | Budget |
| --- | --- |
| Full check of 10,000 files and 50,000 links | at most 2 s on the desktop (4 cores) |
| Re-check after editing one file (incremental) | at most 50 ms |
| Memory at 10,000 files | at most 500 MB |

**Baseline today** (v0.1, one Windows 11 laptop, Python 3.14, 3,000 files, 15,000 links, run
with `python -m benchmarks.run --files 3000`):

| Phase | Time | Note |
| --- | --- | --- |
| Discovery | 1.9 s | |
| Load and parse | 42.0 s | About 14 ms per file, dominated by the OS opening freshly written files; not representative of the engine |
| Rule checking | 5.4 s | About 1.8 ms per file, so roughly 18 s for 10,000 files |

The correctness oracle passes at every size tried (reported 292 broken links and 330 broken
anchors, exactly the number injected). Rule checking is about nine times over the 2 s budget, so
the performance work is real. CI also runs the benchmark on Linux so the Linux number is
recorded rather than assumed.

## Milestones (sessions)

Each milestone is at least a few hours of work and ends with tests passing and a number or a
pass count that can be checked.

| # | Milestone | Done when |
| --- | --- | --- |
| M1 | **Block parser from scratch**: container blocks (quotes, lists), leaf blocks, Setext and ATX headings, indented and fenced code, with a source-position map. Replaces the line scanner | Block-level CommonMark spec examples pass; every previous test still passes; known gaps in [issue #5](https://github.com/baldeaguirre/mddoctor/issues/5) and [issue #7](https://github.com/baldeaguirre/mddoctor/issues/7) are closed |
| M2 | **Inline parser from scratch**: emphasis resolution, links and images with nested brackets, reference links, code spans, escapes, autolinks, raw HTML, multi-line constructs, exact GitHub anchor slugs | Inline-level spec examples pass; the anchor corpus passes |
| M3 | **Link graph and incremental checking**: whole-project graph of files, headings, and links; exact path casing; orphan pages; content-hash cache so only changed files and their dependents are re-checked | The scale targets above are met on the desktop; incremental re-check matches a full re-check on 1,000 random edits ([issue #4](https://github.com/baldeaguirre/mddoctor/issues/4)) |
| M4 | **Safe multi-file fixer**: whitespace and fence fixes, plus rewriting links and anchors when a file or heading is renamed | The fixer guarantees hold under randomized edits on generated trees ([issue #1](https://github.com/baldeaguirre/mddoctor/issues/1)) |
| M5 | **Local report**: a self-contained HTML page showing the graph, broken links, and orphans, plus SARIF output | The report renders from a benchmark tree in Chrome; SARIF validates against the schema ([issue #2](https://github.com/baldeaguirre/mddoctor/issues/2)) |

## Why build the parser instead of using a library

- The point of the tool is **positions**: every diagnostic and every fix needs an exact line and
  column, and a safe fixer needs to know exactly which bytes belong to which construct. Most
  parsers throw that away or approximate it.
- The desktop has no internet and a package mirror that may lack packages, so zero runtime
  dependencies is a practical requirement, not just a preference.
- It is the interesting part: spec-exact parsing is the hardest problem in the project.

## Stack and constraints

- Python 3.11 or newer (the desktop has 3.12); standard library only at runtime. `pytest`,
  `pytest-cov`, and `ruff` for development.
- Runs offline on a 4-core, 16 GB Linux machine. It makes no network calls and needs no GPU,
  Docker, or services. The report is a static HTML file with no external fonts or scripts.
- **CommonMark spec tests.** The spec examples are published under CC BY-SA 4.0, which is not
  one of the permissive licenses this project limits itself to, so they are **not committed**.
  The spec-test runner, added in M1, will read the official `spec.json` from a path given in
  `COMMONMARK_SPEC_JSON` and skip when it is not set, so the spec is supplied at test time and
  never redistributed here. If that licensing position changes it will be recorded here.

## Ownership and license

Original work, solely owned by the author, public on GitHub under the MIT license. No code from
any employer, client, university, or NDA source. All test data is generated and made up; there
is no personal data, credentials, or network service involved.

## Tech choices

| Choice | Reason |
| --- | --- |
| Hand-written parser | Exact source positions, no dependency, and it is the hard core |
| `argparse` | Standard library; three sub-commands |
| `hatchling` build backend | Simple standards-based packaging |
| `pytest` + `pytest-cov` | De-facto standard; coverage gate at 85% |
| `ruff` | One tool for lint and format |

## Roadmap

| Release | Scope | Status |
| --- | --- | --- |
| v0.1 | Line scanner, 16 rules, `check` / `toc` / `rules`, config, suppression, three output formats, CI, benchmark harness | done |
| v0.2 | M1 block parser, M2 inline parser | planned |
| v0.3 | M3 link graph and incremental checking, scale targets met | planned |
| v0.4 | M4 safe fixer, M5 report and SARIF | planned |
| v1.0 | Stable rule IDs, per-rule docs ([issue #8](https://github.com/baldeaguirre/mddoctor/issues/8)), plugin entry points | planned |

See [ARCHITECTURE.md](ARCHITECTURE.md) for how the current code is organized.
