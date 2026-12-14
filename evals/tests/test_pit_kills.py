"""Unit tests for skills/mutation-check/scripts/pit-kills.py ($0, no model, no PIT)."""
import importlib.util
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "mutation-check" / "scripts"
spec = importlib.util.spec_from_file_location("pit_kills", SCRIPTS / "pit-kills.py")
pit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pit)

DIFF = """diff --git a/src/main/kotlin/com/example/bank/domain/DepositFee.kt b/src/main/kotlin/com/example/bank/domain/DepositFee.kt
--- a/src/main/kotlin/com/example/bank/domain/DepositFee.kt
+++ b/src/main/kotlin/com/example/bank/domain/DepositFee.kt
@@ -3,0 +4,2 @@ object DepositFee {
+    fun of(amount: Long): Long =
+        if (amount < 1000) 10 else 0
@@ -9 +11 @@ object DepositFee {
-    const val FREE = 0
+    const val FREE = 1
"""

FEE_PATH = "src/main/kotlin/com/example/bank/domain/DepositFee.kt"
SMALL_DEPOSIT = ("com.example.bank.application.DepositMoneyTest.[engine:junit-jupiter]"
                 "/[class:com.example.bank.application.DepositMoneyTest]/[method:a small deposit pays the fee()]")
BELOW_1000 = ("com.example.bank.domain.DepositFeeTest.[engine:junit-jupiter]"
              "/[class:com.example.bank.domain.DepositFeeTest]/[method:charges 10 below 1000()]")


def mutation(line=5, status="KILLED", killing=(), succeeding=(), method="of",
             description="negated conditional", mutated_class="com.example.bank.domain.DepositFee",
             source_file="DepositFee.kt"):
    return ET.fromstring(
        f"<mutation detected='true' status='{status}'><sourceFile>{source_file}</sourceFile>"
        f"<mutatedClass>{mutated_class}</mutatedClass><mutatedMethod>{method}</mutatedMethod>"
        f"<lineNumber>{line}</lineNumber>"
        f"<mutator>org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator</mutator>"
        f"<indexes><index>6</index></indexes><killingTests>{'|'.join(killing)}</killingTests>"
        f"<succeedingTests>{'|'.join(succeeding)}</succeedingTests><description>{description}</description></mutation>")

SOURCES = {"com/example/bank/domain/DepositFee.kt": FEE_PATH}
CHANGED = {FEE_PATH: {4, 5, 11}}


class ChangedLinesTest(unittest.TestCase):
    def test_reads_the_added_lines_of_each_hunk(self):
        lines = pit.changed_lines(DIFF)

        self.assertEqual(lines, {FEE_PATH: {4, 5, 11}})


class TestNameTest(unittest.TestCase):
    def test_names_a_test_by_class_and_method(self):
        name = pit.test_name(BELOW_1000)

        self.assertEqual(name, "com.example.bank.domain.DepositFeeTest :: charges 10 below 1000()")

    def test_names_a_nested_class_as_gradle_does(self):
        name = pit.test_name("com.x.FeeTest.[engine:junit-jupiter]/[class:com.x.FeeTest]"
                             "/[nested-class:Boundaries]/[method:999 pays()]")

        self.assertEqual(name, "com.x.FeeTest$Boundaries :: 999 pays()")

    def test_names_a_parameterized_invocation_as_gradle_does(self):
        name = pit.test_name("com.x.FeeTest.[engine:junit-jupiter]/[class:com.x.FeeTest]"
                             "/[test-template:fee by amount(long, long)]/[test-template-invocation:#2]")

        self.assertEqual(name, "com.x.FeeTest :: fee by amount(long, long)[2]")

    def test_keeps_an_id_it_cannot_read_as_it_is(self):
        name = pit.test_name("com.x.LegacyTest.chargesFee(com.x.LegacyTest)")

        self.assertEqual(name, "com.x.LegacyTest.chargesFee(com.x.LegacyTest)")


class KillsFromReportTest(unittest.TestCase):
    def test_lists_every_test_that_kills_a_mutant(self):
        matrix, _, _ = pit.kills_from_report([mutation(killing=[SMALL_DEPOSIT, BELOW_1000])], CHANGED, SOURCES)

        self.assertEqual(list(matrix["kills"].values()),
                         [["com.example.bank.application.DepositMoneyTest :: a small deposit pays the fee()",
                           "com.example.bank.domain.DepositFeeTest :: charges 10 below 1000()"]])

    def test_counts_a_test_that_only_survives_a_mutant_among_the_tests(self):
        matrix, _, _ = pit.kills_from_report([mutation(killing=[BELOW_1000], succeeding=[SMALL_DEPOSIT])],
                                             CHANGED, SOURCES)

        self.assertIn("com.example.bank.application.DepositMoneyTest :: a small deposit pays the fee()",
                      matrix["tests"])

    def test_drops_a_mutant_on_an_unchanged_line(self):
        matrix, _, _ = pit.kills_from_report([mutation(line=40, killing=[BELOW_1000])], CHANGED, SOURCES)

        self.assertEqual(matrix["kills"], {})

    def test_drops_a_mutant_in_a_file_it_cannot_place(self):
        matrix, _, _ = pit.kills_from_report([mutation(source_file="Elsewhere.kt", killing=[BELOW_1000])],
                                             CHANGED, SOURCES)

        self.assertEqual(matrix["kills"], {})

    def test_keeps_a_mutant_no_test_covers_with_an_empty_kill_set(self):
        matrix, _, _ = pit.kills_from_report([mutation(status="NO_COVERAGE")], CHANGED, SOURCES)

        self.assertEqual(list(matrix["kills"].values()), [[]])

    def test_sets_aside_a_mutant_that_timed_out(self):
        matrix, unsettled, _ = pit.kills_from_report([mutation(status="TIMED_OUT")], CHANGED, SOURCES)

        self.assertEqual((matrix["kills"], len(unsettled)), ({}, 1))

    def test_leaves_out_a_kotlin_null_check(self):
        null_check = mutation(description="removed call to kotlin/jvm/internal/Intrinsics::checkNotNullParameter")

        matrix, _, generated = pit.kills_from_report([null_check], CHANGED, SOURCES)

        self.assertEqual((matrix["kills"], generated), ({}, 1))

    def test_leaves_out_the_return_value_of_a_property_getter(self):
        getter = mutation(method="getBalance", description="replaced long return with 0 for Account::getBalance")

        matrix, _, generated = pit.kills_from_report([getter], CHANGED, SOURCES)

        self.assertEqual((matrix["kills"], generated), ({}, 1))

    def test_keeps_a_condition_inside_a_custom_getter(self):
        condition = mutation(method="getFee", description="negated conditional", killing=[BELOW_1000])

        matrix, _, _ = pit.kills_from_report([condition], CHANGED, SOURCES)

        self.assertEqual(len(matrix["kills"]), 1)

    def test_keeps_compiler_generated_mutants_when_asked(self):
        equals = mutation(method="equals", description="replaced boolean return with true")

        matrix, _, _ = pit.kills_from_report([equals], CHANGED, SOURCES, keep_generated=True)

        self.assertEqual(len(matrix["kills"]), 1)

    def test_gives_two_mutants_that_read_the_same_different_ids(self):
        twins = [mutation(killing=[BELOW_1000]), mutation(killing=[SMALL_DEPOSIT])]

        matrix, _, _ = pit.kills_from_report(twins, CHANGED, SOURCES)

        self.assertEqual(len(matrix["kills"]), 2)


class SourceIndexTest(unittest.TestCase):
    def test_finds_a_kotlin_file_by_its_package_rather_than_its_folder(self):
        root = tempfile.mkdtemp()
        folder = Path(root, "src", "main", "kotlin", "bank")
        folder.mkdir(parents=True)
        Path(folder, "DepositFee.kt").write_text("package com.example.bank.domain\n\nobject DepositFee\n")

        index = pit.source_index(root)

        self.assertEqual(index, {"com/example/bank/domain/DepositFee.kt": "src/main/kotlin/bank/DepositFee.kt"})

    def test_skips_the_build_folder(self):
        root = tempfile.mkdtemp()
        generated = Path(root, "build", "generated")
        generated.mkdir(parents=True)
        Path(generated, "Stub.kt").write_text("package com.example\n")

        index = pit.source_index(root)

        self.assertEqual(index, {})


if __name__ == "__main__":
    unittest.main()
