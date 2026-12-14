"""Unit tests for skills/mutation-check/scripts/mutation-kill-matrix.py ($0, no model,
no Gradle: the runner is replaced where a test needs one)."""
import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "mutation-check" / "scripts"
spec = importlib.util.spec_from_file_location("mutation_kill_matrix", SCRIPTS / "mutation-kill-matrix.py")
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)


def dies_within(pid, seconds):
    """killpg returns before SIGKILL has taken effect, so a process checked at once can
    still read alive on a busy machine. A process the kill missed outlives the window."""
    deadline = time.monotonic() + seconds
    while matrix.pid_alive(pid):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.02)
    return True

USE_CASE = "com.example.bank.application.DepositMoneyTest :: a small deposit pays the fee()"
USE_CASE_SAVE = "com.example.bank.application.DepositMoneyTest :: the new balance is saved()"
SOLITARY = "com.example.bank.domain.DepositFeeTest :: charges 10 below 1000()"
CONTROLLER = "com.example.bank.api.DepositControllerIT :: returns the new balance()"


class AnalyzeTest(unittest.TestCase):
    def test_groups_tests_that_kill_exactly_the_same_mutants(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY], "fee-boundary": [USE_CASE, SOLITARY]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills)

        self.assertEqual(findings["identical"],
                         [{"mutants": ["fee-boundary", "fee-drop"], "tests": [USE_CASE, SOLITARY]}])

    def test_does_not_group_tests_whose_kill_sets_differ_by_one_mutant(self):
        kills = {"fee-drop": [USE_CASE, USE_CASE_SAVE], "save-skip": [USE_CASE_SAVE]}

        findings = matrix.analyze([USE_CASE, USE_CASE_SAVE], kills)

        self.assertEqual(findings["identical"], [])

    def test_reports_a_test_whose_kill_set_is_a_strict_subset_of_another(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY], "fee-callsite-zero": [USE_CASE]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills)

        self.assertEqual(findings["subsets"], [(SOLITARY, USE_CASE)])

    def test_does_not_report_identical_kill_sets_as_subsets(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills)

        self.assertEqual(findings["subsets"], [])

    def test_reports_a_mutant_no_test_kills_as_a_survivor(self):
        kills = {"fee-drop": [USE_CASE], "amount-guard-drop": []}

        findings = matrix.analyze([USE_CASE], kills)

        self.assertEqual(findings["survivors"], ["amount-guard-drop"])

    def test_reports_a_test_that_kills_no_mutant_as_idle(self):
        kills = {"fee-drop": [USE_CASE]}

        findings = matrix.analyze([USE_CASE, CONTROLLER], kills)

        self.assertEqual(findings["idle"], [CONTROLLER])

    def test_reports_a_test_the_other_tests_cover_together_as_removable(self):
        kills = {
            "fee-drop": [USE_CASE, SOLITARY],
            "fee-boundary": [USE_CASE_SAVE, SOLITARY],
            "fee-callsite-zero": [USE_CASE],
            "save-skip": [USE_CASE_SAVE],
        }

        findings = matrix.analyze([USE_CASE, USE_CASE_SAVE, SOLITARY], kills)

        self.assertEqual(findings["removable"], [SOLITARY])

    def test_keeps_one_of_two_tests_with_identical_kill_sets(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills)

        self.assertEqual(len(findings["removable"]), 1)

    def test_does_not_report_a_test_that_owns_a_mutant_as_removable(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY], "fee-boundary": [SOLITARY]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills)

        self.assertEqual(findings["removable"], [USE_CASE])

    def test_does_not_report_a_test_outside_the_judged_tests_as_removable(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY], "fee-callsite-zero": [USE_CASE]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills,
                                  judge=["com.example.bank.application.DepositMoneyTest :: *"])

        self.assertEqual(findings["removable"], [])

    def test_still_counts_a_test_outside_the_judged_tests_as_coverage(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY], "fee-boundary": [SOLITARY]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills,
                                  judge=["com.example.bank.application.DepositMoneyTest :: *"])

        self.assertEqual(findings["removable"], [USE_CASE])

    def test_removes_the_other_twin_before_a_keep_first_test(self):
        kills = {"fee-drop": [USE_CASE, SOLITARY]}

        findings = matrix.analyze([USE_CASE, SOLITARY], kills, keep_first=["*.domain.*"])

        self.assertEqual(findings["removable"], [USE_CASE])


class MergeTest(unittest.TestCase):
    def test_combines_the_mutants_of_both_reports(self):
        pit = {"tests": [USE_CASE, SOLITARY], "kills": {"pit:DepositFee.kt:4": [USE_CASE, SOLITARY]}}
        hand_written = {"tests": [USE_CASE, SOLITARY], "kills": {"fee-callsite-zero": [USE_CASE]}}

        merged = matrix.merge([pit, hand_written])

        self.assertEqual(merged["kills"], {"pit:DepositFee.kt:4": [USE_CASE, SOLITARY], "fee-callsite-zero": [USE_CASE]})

    def test_leaves_out_the_dropped_mutants(self):
        earlier = {"tests": [USE_CASE, SOLITARY], "kills": {"fee-drop": [USE_CASE, SOLITARY], "fee-callsite-zero": [USE_CASE]}}

        merged = matrix.merge([earlier], drop=["fee-drop"])

        self.assertEqual(merged["kills"], {"fee-callsite-zero": [USE_CASE]})

    def test_refuses_a_mutant_id_found_in_two_reports(self):
        report = {"tests": [USE_CASE], "kills": {"fee-drop": [USE_CASE]}}

        with self.assertRaises(SystemExit):
            matrix.merge([report, report])


class StoppedRunTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()
        self.mutants = os.path.join(self.work, "mutants.json")
        Path(self.mutants).write_text('[{"id": "fee-drop", "file": "Gone.kt", "old": "a", "new": "b"}]')
        self.report = os.path.join(self.work, "kills.json")

    def run_main(self, *argv):
        with mock.patch.object(sys, "argv", ["mutation-kill-matrix.py", *argv]), self.assertRaises(SystemExit):
            matrix.main()

    def test_writes_why_it_stopped_to_the_report(self):
        self.run_main("--root", self.work, "--mutants", self.mutants,
                      "--tests", "com.example.FeeTest", "--report", self.report)

        self.assertIn("mutant files not found", json.loads(Path(self.report).read_text())["error"])

    def test_refuses_to_merge_the_report_of_a_run_that_stopped(self):
        Path(self.report).write_text('{"error": "baseline is not green"}')

        with self.assertRaises(SystemExit) as stop:
            matrix.load_report(self.report)

        self.assertIn("is from a run that stopped", str(stop.exception))

    def test_leaves_a_merged_report_intact_when_it_is_also_named_as_the_output(self):
        Path(self.report).write_text('{"tests": [], "kills": {}}')

        self.run_main("--merge", self.report, "--report", self.report)

        self.assertEqual(json.loads(Path(self.report).read_text()), {"tests": [], "kills": {}})


class RunnerCommandTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def test_runs_the_group_task_with_one_filter_per_test(self):
        cmd = matrix.runner_command(self.root, ":service:integrationTest", ["com.x.ATest", "com.y.*"])

        self.assertEqual(cmd[1:6], [":service:integrationTest", "--tests", "com.x.ATest", "--tests", "com.y.*"])

    def test_runs_the_test_task_when_the_group_names_none(self):
        cmd = matrix.runner_command(self.root, None, ["com.x.ATest"])

        self.assertEqual(cmd[1], "test")

    def test_reruns_a_task_gradle_thinks_is_up_to_date(self):
        cmd = matrix.runner_command(self.root, None, ["com.x.ATest"])

        self.assertIn("--rerun", cmd)

    def test_uses_the_project_wrapper_when_there_is_one(self):
        Path(self.root, "gradlew").write_text("#!/bin/sh\n")

        cmd = matrix.runner_command(self.root, None, ["com.x.ATest"])

        self.assertEqual(cmd[0], os.path.join(self.root, "gradlew"))


class ReadEventsTest(unittest.TestCase):
    def test_names_a_test_by_class_and_method(self):
        failed, every = matrix.read_events(["test\tcom.x.FeeTest\tcharges 10 below 1000()\tSUCCESS\n"])

        self.assertEqual((failed, every), ([], ["com.x.FeeTest :: charges 10 below 1000()"]))

    def test_reports_a_failing_test(self):
        failed, _ = matrix.read_events(["test\tcom.x.FeeTest\tcharges 10 below 1000()\tFAILURE\n"])

        self.assertEqual(failed, ["com.x.FeeTest :: charges 10 below 1000()"])

    def test_leaves_out_a_skipped_test(self):
        failed, every = matrix.read_events(["test\tcom.x.FeeTest\tcharges nothing()\tSKIPPED\n"])

        self.assertEqual((failed, every), ([], []))

    def test_reports_a_class_that_failed_without_running_a_test_as_a_suite_error(self):
        failed, _ = matrix.read_events(["suite\tcom.x.BankApplicationTest\t\tFAILURE\n"])

        self.assertEqual(failed, ["SUITE-ERROR com.x.BankApplicationTest"])

    def test_does_not_add_a_suite_error_for_a_class_whose_tests_reported(self):
        failed, _ = matrix.read_events(["test\tcom.x.FeeTest\tcharges()\tFAILURE\n",
                                        "suite\tcom.x.FeeTest\t\tFAILURE\n"])

        self.assertEqual(failed, ["com.x.FeeTest :: charges()"])


class RunnerReportTest(unittest.TestCase):
    def test_reports_the_compiler_error_of_a_mutant_that_does_not_compile(self):
        output = "> Task :compileKotlin FAILED\ne: file:///Fee.kt:4:34 Return type mismatch\nBUILD FAILED in 1s\n"

        failed, every = matrix.runner_error(None, output)

        self.assertEqual((failed, every), (["RUNNER-ERROR test (no test ran; the build failed before the tests): "
                                            "e: file:///Fee.kt:4:34 Return type mismatch"], []))

    def test_reports_the_last_lines_without_gradle_boilerplate_when_no_compiler_error_is_printed(self):
        output = "Could not resolve org.example:lib:1.0\n* Try:\n> Run with --stacktrace\nBUILD FAILED in 1s\n"

        failed, _ = matrix.runner_error(":integrationTest", output)

        self.assertEqual(failed, ["RUNNER-ERROR :integrationTest (no test ran; the build failed before the tests): "
                                  "Could not resolve org.example:lib:1.0"])


class RunTimeoutTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.pid_file = os.path.join(self.root, "worker.pid")

    def test_reports_a_run_that_outlives_its_timeout(self):
        with mock.patch.object(matrix, "runner_command", return_value=["sleep", "30"]):
            failed, every = matrix.run_tests(self.root, None, ["com.x.LoopTest"], timeout=1)

        self.assertEqual((failed, every), (["TIMEOUT test (still running after 1 s; stopped)"], []))

    def test_stops_a_baseline_that_never_finishes(self):
        Path(self.root, "Billing.kt").write_text("charge()\n")
        mutants = Path(self.root, "mutants.json")
        mutants.write_text('[{"id": "charge-drop", "file": "Billing.kt", "old": "charge()", "new": ""}]')
        report = os.path.join(self.root, "kills.json")
        argv = ["mutation-kill-matrix.py", "--root", self.root, "--mutants", str(mutants),
                "--tests", "com.x.BillingTest", "--report", report]

        with mock.patch.object(sys, "argv", argv), mock.patch.object(matrix.signal, "signal"), \
                mock.patch.object(matrix, "BASELINE_TIMEOUT_S", 1), \
                mock.patch.object(matrix, "runner_command", return_value=["sleep", "30"]), self.assertRaises(SystemExit):
            matrix.main()

        self.assertIn("TIMEOUT test", json.loads(Path(report).read_text())["error"])

    def test_stops_every_process_a_run_started_when_it_times_out(self):
        matrix.run_command(["sh", "-c", f"sleep 30 > /dev/null 2>&1 & echo $! > {self.pid_file}; wait"], self.root, timeout=1)

        self.assertTrue(dies_within(int(Path(self.pid_file).read_text()), seconds=2))

    def test_stops_the_running_runs_when_the_script_is_stopped(self):
        process = subprocess.Popen(["sleep", "30"], start_new_session=True)
        matrix.running.add(process)
        self.addCleanup(matrix.running.discard, process)

        with self.assertRaises(SystemExit):
            matrix.raise_on_signal(signal.SIGTERM, None)

        self.assertEqual(process.wait(timeout=5), -signal.SIGKILL)


class ParallelRunTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.join(tempfile.mkdtemp(), "bank")
        os.makedirs(os.path.join(self.root, "src", "main", "kotlin"))
        os.makedirs(os.path.join(self.root, ".gradle"))
        os.makedirs(os.path.join(self.root, "build", "classes"))
        Path(self.root, "src", "main", "kotlin", "Billing.kt").write_text("charge()\n")
        Path(self.root, matrix.LOCK).write_text("123")
        Path(self.root, matrix.JOURNAL).write_text("{}")

    def test_runs_the_tests_that_share_a_database_one_at_a_time(self):
        groups = [(None, ["com.x.BillingTest", "com.x.ComposeInvoiceRepositoryIT"])]

        own, shared = matrix.split_shared(groups, ["*ComposeInvoiceRepositoryIT"])

        self.assertEqual((own, shared), ([(None, ["com.x.BillingTest"])],
                                         [(None, ["com.x.ComposeInvoiceRepositoryIT"])]))

    def test_shares_nothing_by_default(self):
        groups = [(None, ["com.x.BillingTest", "com.x.JpaInvoiceRepositoryIT"])]

        own, shared = matrix.split_shared(groups, matrix.SHARED_STATE_TESTS)

        self.assertEqual((own, shared), (groups, []))

    def test_copies_the_root_beside_it(self):
        copy = matrix.worker_copy(self.root)

        self.assertEqual((os.path.dirname(copy), Path(copy, "src", "main", "kotlin", "Billing.kt").read_text()),
                         (os.path.dirname(self.root), "charge()\n"))

    def test_keeps_the_build_outputs_and_leaves_out_gradle_state_the_lock_and_the_journal(self):
        copy = matrix.worker_copy(self.root)

        self.assertEqual(sorted(os.listdir(copy)), ["build", "src"])


class CopyGuardTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.source = os.path.join(self.root, "DepositMoney.kt")
        with open(self.source, "w") as f:
            f.write("accounts.save(updated)\n")

    def test_restores_the_file_a_killed_run_left_mutated(self):
        mutant = {"id": "save-skip", "old": "accounts.save(updated)", "new": ""}
        matrix.mutate(self.root, self.source, "accounts.save(updated)\n", mutant)

        matrix.recover(self.root)

        with open(self.source) as f:
            self.assertEqual(f.read(), "accounts.save(updated)\n")

    def test_recovers_nothing_after_a_run_that_restored_its_mutant(self):
        mutant = {"id": "save-skip", "old": "accounts.save(updated)", "new": ""}
        matrix.mutate(self.root, self.source, "accounts.save(updated)\n", mutant)
        matrix.restore(self.root, self.source, "accounts.save(updated)\n")

        restored = matrix.recover(self.root)

        self.assertIsNone(restored)

    def test_refuses_a_copy_another_live_run_holds(self):
        with open(os.path.join(self.root, matrix.LOCK), "w") as f:
            f.write(str(os.getppid()))

        with self.assertRaises(SystemExit):
            matrix.acquire_lock(self.root)

    def test_takes_over_a_lock_whose_run_is_gone(self):
        with open(os.path.join(self.root, matrix.LOCK), "w") as f:
            f.write("999999")

        matrix.acquire_lock(self.root)

        with open(os.path.join(self.root, matrix.LOCK)) as f:
            self.assertEqual(f.read(), str(os.getpid()))


class ApplyTest(unittest.TestCase):
    def test_replaces_the_only_occurrence_when_no_line_is_given(self):
        mutant = {"id": "save-skip", "old": "accounts.save(updated)", "new": ""}

        mutated = matrix.apply("val updated = account\naccounts.save(updated)\n", mutant)

        self.assertEqual(mutated, "val updated = account\n\n")

    def test_refuses_an_old_string_that_occurs_more_than_once_without_a_line(self):
        mutant = {"id": "save-skip", "old": "accounts.save(updated)", "new": ""}

        with self.assertRaises(SystemExit):
            matrix.apply("accounts.save(updated)\naccounts.save(updated)\n", mutant)

    def test_replaces_only_on_the_given_line(self):
        mutant = {"id": "second-save-skip", "old": "accounts.save(updated)", "new": "", "line": 2}

        mutated = matrix.apply("accounts.save(updated)\naccounts.save(updated)\n", mutant)

        self.assertEqual(mutated, "accounts.save(updated)\n\n")

    def test_refuses_a_line_that_does_not_contain_the_old_string(self):
        mutant = {"id": "save-skip", "old": "accounts.save(updated)", "new": "", "line": 1}

        with self.assertRaises(SystemExit):
            matrix.apply("val updated = account\naccounts.save(updated)\n", mutant)


if __name__ == "__main__":
    unittest.main()
