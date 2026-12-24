"""Harness self-test for the /intent-and-goal spec grader (pure, model-free, $0)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from . import _bootstrap  # noqa: F401
from check_spec import grade_spec

SPEC_PATH = "docs/specifications/transfer-money/specification.md"

SPEC = """# Specification: Transfer money

## Intent & Goal
**Primary Goal**: move money between two accounts.

## Business Rules & Invariants
- Rule 1: a transfer never overdraws the source account.

## Architectural Decisions
None — one use case over one repository.

## Scenarios (Gherkin)
### SCENARIO-01: Transfer within the balance
Scenario: Transfer within the balance
  Given the source account holds 100
  When 40 is transferred
  Then the source account holds 60

### SCENARIO-02: Transfer above the balance is rejected
Scenario: Transfer above the balance is rejected
  Given the source account holds 100
  When 140 is transferred
  Then the transfer is rejected

## BDD Acceptance Progress
- [ ] SCENARIO-01: Transfer within the balance
- [ ] SCENARIO-02: Transfer above the balance is rejected

## Follow-ups
"""


class SpecGraderTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.input = self.root / "input"
        self.scratch = self.root / "scratch"
        self.input.mkdir()
        self.scratch.mkdir()

    def tearDown(self):
        shutil.rmtree(self.root)

    def _write(self, rel, text, base=None):
        path = (base or self.scratch) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def _log(self, *skills):
        self._write(".skill-invocations.log", "".join(f"{s}\n" for s in skills))
        return str(self.scratch / ".skill-invocations.log")

    def _grade(self, then, skill_log=None):
        return grade_spec(then, self.input, self.scratch, skill_log)

    def test_passes_a_spec_that_follows_the_template(self):
        self._write(SPEC_PATH, SPEC)

        fails = self._grade({})

        self.assertEqual(fails, [])

    def test_fails_when_no_spec_was_written(self):
        fails = self._grade({})

        self.assertEqual(fails, ["expected one docs/specifications/<slug>/specification.md, got none"])

    def test_ignores_the_engines_own_top_level_dotfiles(self):
        self._write(SPEC_PATH, SPEC)
        self._write(".output.log", "run output")

        fails = self._grade({})

        self.assertEqual(fails, [])

    def test_fails_when_the_run_writes_outside_docs(self):
        self._write(SPEC_PATH, SPEC)
        self._write("src/main/kotlin/TransferMoney.kt", "class TransferMoney")

        fails = self._grade({})

        self.assertEqual(fails, ["wrote outside docs/: src/main/kotlin/TransferMoney.kt"])

    def test_fails_when_the_run_changes_a_given_file(self):
        self._write("AGENTS.md", "# service", base=self.input)
        self._write("AGENTS.md", "# service, now with notes")
        self._write(SPEC_PATH, SPEC)

        fails = self._grade({})

        self.assertEqual(fails, ["wrote outside docs/: AGENTS.md"])

    def test_fails_when_the_run_writes_a_scenario_plan_next_to_the_spec(self):
        self._write(SPEC_PATH, SPEC)
        self._write("docs/specifications/transfer-money/SCENARIO-01.md", "# plan")

        fails = self._grade({})

        self.assertEqual(fails, ["wrote more than specification.md in the feature folder: "
                                 "docs/specifications/transfer-money/SCENARIO-01.md"])

    def test_fails_when_a_template_section_is_missing(self):
        self._write(SPEC_PATH, SPEC.replace("## Follow-ups\n", ""))

        fails = self._grade({})

        self.assertEqual(fails, ["missing section '## Follow-ups'"])

    def test_fails_when_a_scenario_has_no_then_step(self):
        self._write(SPEC_PATH, SPEC.replace("  Then the transfer is rejected\n", ""))

        fails = self._grade({})

        self.assertEqual(fails, ["SCENARIO-02 has no Then step"])

    def test_fails_when_a_scenario_is_not_tracked_unchecked(self):
        self._write(SPEC_PATH, SPEC.replace("- [ ] SCENARIO-02", "- [x] SCENARIO-02"))

        fails = self._grade({})

        self.assertEqual(fails, ["not in BDD Acceptance Progress as unchecked: SCENARIO-02"])

    def test_fails_when_there_are_fewer_scenarios_than_required(self):
        self._write(SPEC_PATH, SPEC)

        fails = self._grade({"minScenarios": 3})

        self.assertEqual(fails, ["2 scenario(s) with an ID, expected at least 3"])

    def test_fails_when_architectural_decisions_has_no_row_and_no_none(self):
        self._write(SPEC_PATH, SPEC.replace("None — one use case over one repository.", "To be decided."))

        fails = self._grade({})

        self.assertEqual(fails, ["Architectural Decisions has neither an AD- row nor a 'None' line"])

    def test_passes_when_architectural_decisions_has_an_ad_row(self):
        self._write(SPEC_PATH, SPEC.replace("None — one use case over one repository.",
                                            "| AD-01 | Locking | (a) · (b) | (a) | ... | ... | high | 01 |"))

        fails = self._grade({})

        self.assertEqual(fails, [])

    def test_passes_when_one_scenario_matches_every_regex_of_a_need(self):
        self._write(SPEC_PATH, SPEC)

        fails = self._grade({"scenariosMust": [{"label": "overdraft", "all": ["140", "reject"]}]})

        self.assertEqual(fails, [])

    def test_fails_when_the_regexes_of_a_need_match_only_across_scenarios(self):
        self._write(SPEC_PATH, SPEC)

        fails = self._grade({"scenariosMust": [{"label": "overdraft", "all": ["holds 60", "reject"]}]})

        self.assertEqual(fails, ["no scenario covers: overdraft"])

    def test_reads_plugin_qualified_skills_from_the_hook_log(self):
        self._write(SPEC_PATH, SPEC)
        log = self._log("claude-flow:clean-architecture")

        fails = self._grade({"mustInvokeSkills": ["clean-architecture"]}, log)

        self.assertEqual(fails, [])

    def test_fails_when_a_forbidden_skill_was_invoked(self):
        self._write(SPEC_PATH, SPEC)
        log = self._log("claude-flow:run-pipeline")

        fails = self._grade({"mustNotInvokeSkills": ["run-pipeline"]}, log)

        self.assertEqual(fails, ["mustNotInvokeSkills: 'run-pipeline' was invoked"])


if __name__ == "__main__":
    unittest.main()
