"""Harness self-test: the prompt a verdict reviewer is dispatched with, and the
corpus check on `given.review` ($0, no model).

`given.review` names the files under review. The rest of input/ is unchanged
context, such as the code that reads an env list a change only appended to.
"""
import json
import tempfile
import unittest
from pathlib import Path

from . import _bootstrap  # noqa: F401  (puts evals/ on sys.path)
from eval_grade import check_corpus, review_prompt


def fixture(given, files=("vars.env", "RenderRegion.kt")):
    root = Path(tempfile.mkdtemp())
    fx = root / "fixtures" / "extended-env-list"
    (fx / "input").mkdir(parents=True)
    for name in files:
        (fx / "input" / name).write_text("x\n")
    manifest = {"given": given, "when": {"do": "agent", "agent": "config-reviewer"},
                "then": {"grader": "verdict"}}
    (fx / "test.json").write_text(json.dumps(manifest))
    return root, fx


class ReviewPromptTest(unittest.TestCase):
    def test_reviews_every_file_in_input_when_no_review_list_is_given(self):
        _, fx = fixture({"files": "input/"})

        prompt = review_prompt(fx)

        self.assertIn(f"Review the file(s) under {fx / 'input'}/.", prompt)

    def test_names_only_the_files_under_review(self):
        _, fx = fixture({"files": "input/", "review": ["vars.env"]})

        prompt = review_prompt(fx)

        self.assertIn(f"Review these file(s) under {fx / 'input'}/: vars.env.", prompt)

    def test_tells_the_reviewer_the_other_files_are_context(self):
        _, fx = fixture({"files": "input/", "review": ["vars.env"]})

        prompt = review_prompt(fx)

        self.assertIn("report only on the files under review", prompt)


class ReviewListCorpusTest(unittest.TestCase):
    def test_flags_a_review_entry_missing_from_input(self):
        root, _ = fixture({"files": "input/", "review": ["application.yml"]})

        faults = check_corpus(root, Path("agents"))

        self.assertIn("extended-env-list: given.review names 'application.yml', which is not in input/", faults)

    def test_accepts_review_entries_present_in_input(self):
        root, _ = fixture({"files": "input/", "review": ["vars.env"]})

        faults = check_corpus(root, Path("agents"))

        self.assertNotIn("extended-env-list: given.review names 'vars.env', which is not in input/", faults)


if __name__ == "__main__":
    unittest.main()
