#!/usr/bin/env python3
"""Deterministic, model-free grader for the `/intent-and-goal` command.

`/intent-and-goal` is a *command* (not an agent) and it's interactive — it asks
clarifying questions and waits for approval before writing the SoT
`specification.md`. Headless (`claude -p`) it runs with the engine's HEADLESS
system prompt: assume the answers, take approvals as given, stop at the spec.
This grades what the run wrote, the same "grade the artifact, not stdout"
approach as `check_plan.py` (the architect).

`grade_spec(spec, input_dir, scratch_dir, skill_log)` is the pure entrypoint the
engine calls. The files a run wrote are the scratch files that are new or changed
against input/, minus top-level dotfiles (the engine's own logs).

Always checked
--------------
  - exactly one docs/specifications/<slug>/specification.md, nothing else in its
    folder (the architect writes the scenario plans later), nothing outside docs/
  - every section of the command's template
  - each scenario ID in "Scenarios (Gherkin)" has a Given, a When and a Then
  - each scenario ID is listed unchecked in "BDD Acceptance Progress"
  - "Architectural Decisions" has an AD- row or a "None" line

Spec keys
---------
  minScenarios       : int   — at least N scenario IDs (default 2)
  scenariosMust      : [{label, all: [regex]}] — some one scenario matches every regex
  mustMention        : [str] — each substring (case-insensitive) appears in the spec
  mustNotMention     : [str] — none of these appear
  mustInvokeSkills   : [str] — each skill was invoked (Skill hook log)
  mustNotInvokeSkills: [str] — none of these was invoked
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_skills import read_skill_log  # noqa: E402
from plugin_under_test import unqualified  # noqa: E402

SPEC_PATH = re.compile(r"docs/specifications/[^/]+/specification\.md")
SPEC_SECTIONS = ("Intent & Goal", "Business Rules & Invariants", "Architectural Decisions",
                 "Scenarios (Gherkin)", "BDD Acceptance Progress", "Follow-ups")
SCENARIO_ID = re.compile(r"SCENARIO-\d+")


def written_files(input_dir, scratch_dir):
    """Each file the run created or changed, relative to the workspace root, with its text."""
    scratch, given = Path(scratch_dir), Path(input_dir)
    written = {}
    for path in scratch.rglob("*"):
        rel = path.relative_to(scratch).as_posix()
        if not path.is_file() or rel.startswith("."):
            continue
        before = given / rel
        text = path.read_text(errors="replace")
        if not before.is_file() or before.read_text(errors="replace") != text:
            written[rel] = text
    return written


def grade_spec(spec, input_dir, scratch_dir, skill_log=None):
    files = written_files(input_dir, scratch_dir)
    fails = []
    outside = sorted(p for p in files if not p.startswith("docs/"))
    if outside:
        fails.append(f"wrote outside docs/: {', '.join(outside)}")
    specs = sorted(p for p in files if SPEC_PATH.fullmatch(p))
    if len(specs) != 1:
        return fails + [f"expected one docs/specifications/<slug>/specification.md, got {specs or 'none'}"] \
            + _skill_faults(spec, skill_log)
    folder = specs[0].rsplit("/", 1)[0] + "/"
    extra = sorted(p for p in files if p.startswith(folder) and p != specs[0])
    if extra:
        fails.append(f"wrote more than specification.md in the feature folder: {', '.join(extra)}")

    text = files[specs[0]]
    sections = _sections(text)
    for name in SPEC_SECTIONS:
        if name not in sections:
            fails.append(f"missing section '## {name}'")

    scenarios = _scenario_blocks(sections.get("Scenarios (Gherkin)", ""))
    minimum = spec.get("minScenarios", 2)
    if len(scenarios) < minimum:
        fails.append(f"{len(scenarios)} scenario(s) with an ID, expected at least {minimum}")
    for sid, block in scenarios.items():
        missing = [k for k in ("Given", "When", "Then") if not re.search(rf"^\s*{k}\b", block, re.M)]
        if missing:
            fails.append(f"{sid} has no {'/'.join(missing)} step")
    progress = sections.get("BDD Acceptance Progress", "")
    unlisted = [sid for sid in scenarios if not re.search(rf"^\s*- \[ \] {sid}\b", progress, re.M)]
    if unlisted:
        fails.append(f"not in BDD Acceptance Progress as unchecked: {', '.join(unlisted)}")

    decisions = sections.get("Architectural Decisions", "")
    if not re.search(r"^\|\s*AD-\d+", decisions, re.M) and not re.search(r"\bNone\b", decisions):
        fails.append("Architectural Decisions has neither an AD- row nor a 'None' line")

    for need in spec.get("scenariosMust", []):
        if not any(all(re.search(rx, block, re.I) for rx in need["all"]) for block in scenarios.values()):
            fails.append(f"no scenario covers: {need['label']}")

    hay = text.lower()
    for needle in spec.get("mustMention", []):
        if needle.lower() not in hay:
            fails.append(f"mustMention: spec never mentions {needle!r}")
    for needle in spec.get("mustNotMention", []):
        if needle.lower() in hay:
            fails.append(f"mustNotMention: spec mentions {needle!r} but should not")
    return fails + _skill_faults(spec, skill_log)


def _skill_faults(spec, skill_log):
    invoked = {unqualified(s) for s in read_skill_log(skill_log)}
    fails = [f"mustInvokeSkills: {s!r} never invoked (invoked: {', '.join(sorted(invoked)) or 'nothing'})"
             for s in spec.get("mustInvokeSkills", []) if s not in invoked]
    fails += [f"mustNotInvokeSkills: {s!r} was invoked"
              for s in spec.get("mustNotInvokeSkills", []) if s in invoked]
    return fails


def _sections(markdown):
    """Body of each `## ` section by heading text."""
    parts = re.split(r"^## +(.+?)\s*$", markdown, flags=re.M)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def _scenario_blocks(section):
    """Text from each scenario ID's first mention to the next ID's, by ID."""
    starts = {}
    for match in SCENARIO_ID.finditer(section):
        starts.setdefault(match.group(0), match.start())
    ordered = sorted(starts.items(), key=lambda item: item[1])
    ends = [pos for _, pos in ordered[1:]] + [len(section)]
    return {sid: section[pos:end] for (sid, pos), end in zip(ordered, ends)}
