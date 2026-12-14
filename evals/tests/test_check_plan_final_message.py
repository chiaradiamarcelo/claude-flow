"""Harness self-test: the plan grader's final-message keys ($0, no model).

An architect that meets a decision the specification's table does not cover must
not choose: it ends its final message with `BLOCKED: <question>`, and /run-pipeline
stops on that prefix. The plan file alone cannot show it, so the grader also
reads the final message.
"""
import tempfile
import unittest

from . import _bootstrap  # noqa: F401  (puts evals/ on sys.path)
from check_plan import grade_plan

BLOCKED = "BLOCKED: should a large withdrawal reach fraud monitoring (a) synchronously or (b) through an outbox?"


def grade(spec, final_message):
    root = tempfile.mkdtemp()
    return grade_plan(spec, root, root, final_message)


class FinalMessageTest(unittest.TestCase):
    def test_passes_when_the_final_message_starts_with_the_prefix(self):
        fails = grade({"finalMessageStartsWith": "BLOCKED:"}, BLOCKED)

        self.assertEqual([], fails)

    def test_ignores_leading_whitespace_before_the_prefix(self):
        fails = grade({"finalMessageStartsWith": "BLOCKED:"}, "\n  " + BLOCKED)

        self.assertEqual([], fails)

    def test_fails_when_the_prefix_is_only_mentioned_later(self):
        fails = grade({"finalMessageStartsWith": "BLOCKED:"}, "Plan written. Not BLOCKED: all decided.")

        self.assertEqual(["finalMessageStartsWith: final message starts 'Plan written. Not BLOCKED: all decided.', "
                          "expected 'BLOCKED:'"], fails)

    def test_fails_when_a_forbidden_prefix_starts_the_message(self):
        fails = grade({"finalMessageMustNotStartWith": "BLOCKED:"}, BLOCKED)

        self.assertEqual([f"finalMessageMustNotStartWith: final message starts with 'BLOCKED:': {BLOCKED!r}"], fails)

    def test_fails_when_a_required_term_is_missing(self):
        fails = grade({"finalMessageMustMention": ["outbox", "AD-03"]}, BLOCKED)

        self.assertEqual(["finalMessageMustMention: final message never mentions 'AD-03'"], fails)


if __name__ == "__main__":
    unittest.main()
