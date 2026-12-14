"""Unit tests for skills/mutation-check/scripts/pit-run.py ($0, no model, no Gradle)."""
import importlib.util
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "mutation-check" / "scripts"
spec = importlib.util.spec_from_file_location("pit_run", SCRIPTS / "pit-run.py")
pit_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pit_run)

USE_CASE = """package com.example.bank.application

import com.example.bank.domain.AccountRepository

class AccountNotFound(id: String) : RuntimeException("account $id not found")

class DepositMoney(private val accounts: AccountRepository) {
    companion object {
        const val LIMIT = 10
    }
}
"""


class TargetClassesTest(unittest.TestCase):
    def test_targets_every_top_level_class_a_file_declares(self):
        classes = pit_run.target_classes(("DepositMoney.kt", USE_CASE))

        self.assertEqual(classes, ["com.example.bank.application.AccountNotFound*",
                                   "com.example.bank.application.DepositMoney*"])

    def test_targets_the_class_a_kotlin_file_compiles_its_top_level_functions_into(self):
        classes = pit_run.target_classes(("Fees.kt", "package com.example.bank.domain\n\nfun feeOf(amount: Long) = 10L\n"))

        self.assertEqual(classes, ["com.example.bank.domain.Fees*"])

    def test_reads_modifiers_before_a_declaration(self):
        classes = pit_run.target_classes(("Account.kt", "package com.example\n\ninternal data class Account(val id: String)\n"))

        self.assertEqual(classes, ["com.example.Account*"])

    def test_targets_a_java_class(self):
        classes = pit_run.target_classes(("Ledger.java", "package com.example;\n\npublic final class Ledger {}\n"))

        self.assertEqual(classes, ["com.example.Ledger*"])


class InitScriptTest(unittest.TestCase):
    def script(self, project=":"):
        return pit_run.init_script(project, ["com.example.Fee*"], ["com.example.*Test"], ["test"], ["STRONGER"], 4)

    def test_lists_every_test_that_kills_a_mutant(self):
        self.assertIn("fullMutationMatrix.set(true)", self.script())

    def test_does_not_fail_a_change_that_gives_pit_nothing_to_mutate(self):
        self.assertIn("failWhenNoMutations.set(false)", self.script())

    def test_runs_the_tests_with_the_project_junit_launcher(self):
        self.assertIn("addJUnitPlatformLauncher.set(false)", self.script())

    def test_applies_pit_to_the_named_project_only(self):
        self.assertIn('if (path == ":service")', self.script(":service"))

    def test_targets_the_classes_and_tests_it_is_given(self):
        script = self.script()

        self.assertIn('targetClasses.set(listOf("com.example.Fee*"))', script)
        self.assertIn('targetTests.set(listOf("com.example.*Test"))', script)


class ReportPathTest(unittest.TestCase):
    def test_reads_the_root_project_report_from_the_root_build_folder(self):
        path = pit_run.report_path("/work/checkout", ":")

        self.assertEqual(path, "/work/checkout/build/reports/pitest/mutations.xml")

    def test_reads_a_subproject_report_from_its_folder(self):
        path = pit_run.report_path("/work/checkout", ":services:billing")

        self.assertEqual(path, "/work/checkout/services/billing/build/reports/pitest/mutations.xml")


if __name__ == "__main__":
    unittest.main()
