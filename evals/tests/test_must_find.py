"""Harness self-test: `mustFind` / `mustNotFind` grade one issue against one
criterion — its severity, file, line range and wording together ($0, no model).

`mustMention` reads every message and the summary as one string, so a fixture with
two defects cannot say *which* finding must carry *which* severity, and a clean
fixture cannot forbid one kind of finding while tolerating others. A criterion is
matched by a single issue: every key it names must hold for that issue.
"""
import unittest

from . import _bootstrap  # noqa: F401  (puts evals/ on sys.path)
from eval_grade import grade_agent


def verdict(*issues):
    return {"status": "FAIL" if issues else "PASS", "summary": "", "issues": list(issues)}


def issue(severity="VIOLATION", file="OrdersControllerIT.kt", line=12,
          message="What may be doubled: the use case is mocked with no blocker"):
    return {"severity": severity, "file": file, "line": line, "message": message}


class MustFindTest(unittest.TestCase):
    def test_passes_when_one_issue_matches_every_key(self):
        spec = {"mustFind": [{"severity": ["VIOLATION"], "files": ["OrdersControllerIT"],
                              "lines": [10, 14], "mentionsAny": ["blocker"]}]}

        self.assertEqual([], grade_agent(spec, verdict(issue())))

    def test_fails_when_the_matching_issue_has_another_severity(self):
        spec = {"mustFind": [{"severity": ["VIOLATION"], "mentionsAny": ["blocker"]}]}

        fails = grade_agent(spec, verdict(issue(severity="SUGGESTION")))

        self.assertEqual(["mustFind"], [f.split(":")[0] for f in fails])

    def test_fails_when_the_issue_sits_outside_the_line_range(self):
        spec = {"mustFind": [{"lines": [40, 50]}]}

        fails = grade_agent(spec, verdict(issue(line=12)))

        self.assertEqual(["mustFind"], [f.split(":")[0] for f in fails])

    def test_reads_the_leading_number_of_a_line_range_string(self):
        spec = {"mustFind": [{"lines": [10, 14]}]}

        self.assertEqual([], grade_agent(spec, verdict(issue(line="12-15"))))

    def test_fails_when_the_issue_is_on_another_file(self):
        spec = {"mustFind": [{"files": ["CreateOrder.kt"]}]}

        fails = grade_agent(spec, verdict(issue(file="OrdersControllerIT.kt")))

        self.assertEqual(["mustFind"], [f.split(":")[0] for f in fails])

    def test_words_spread_over_two_issues_do_not_satisfy_one_criterion(self):
        spec = {"mustFind": [{"severity": ["VIOLATION"], "mentionsAny": ["spy"]}]}

        fails = grade_agent(spec, verdict(issue(message="no blocker named"),
                                          issue(severity="SUGGESTION", message="spy on our own class")))

        self.assertEqual(["mustFind"], [f.split(":")[0] for f in fails])

    def test_wording_is_matched_case_insensitively(self):
        spec = {"mustFind": [{"mentionsAny": ["BLOCKER"]}]}

        self.assertEqual([], grade_agent(spec, verdict(issue())))


class MustNotFindTest(unittest.TestCase):
    def test_fails_when_an_issue_matches_the_criterion(self):
        spec = {"mustNotFind": [{"mentionsAny": ["redundant"], "files": ["ContractTest"]}]}

        fails = grade_agent(spec, verdict(issue(file="AccountRepositoryContractTest.kt",
                                                message="redundant with the use case suite")))

        self.assertEqual(["mustNotFind"], [f.split(":")[0] for f in fails])

    def test_passes_when_only_other_issues_are_raised(self):
        spec = {"mustNotFind": [{"mentionsAny": ["redundant"], "files": ["ContractTest"]}]}

        self.assertEqual([], grade_agent(spec, verdict(issue(file="DepositMoneyTest.kt",
                                                             message="redundant with row 3"))))


if __name__ == "__main__":
    unittest.main()
