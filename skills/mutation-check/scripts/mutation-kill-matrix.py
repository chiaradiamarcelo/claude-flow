#!/usr/bin/env python3
"""Kill matrix for hand-written source mutants: which tests fail under each one.

Run it on a copy of the checkout (`cp -cR` on APFS is instant): it rewrites
source files in place and restores each one after its run.

    mutation-kill-matrix.py --root <copy> --mutants mutants.json \
        --tests <test class> [<test class> ...] [--report out.json]

--root is the Gradle build root (where `gradlew` is). Tests are Gradle `--tests`
filters: a test class's fully qualified name, or a pattern
(`com.example.bank.application.*`). Tests that run under another Gradle test task
go in a group, one `--group` per task (`-` for `test`); groups merge into one kill
matrix:

        --group - <unit test class> ... --group :service:integrationTest <test class> ...

A test is named `<test class> :: <method>`, as pit-kills.py names it, so the two
reports merge: `com.example.bank.application.DepositMoneyTest :: a small deposit pays
the fee()`. A nested class is `Outer$Inner`, a parameterized invocation
`<method>(<params>)[<n>]`.

`--workers N` (default a quarter of the CPU cores, at least 1, at most 4) runs N
mutants at once, each in a copy of the root beside it, each with its own Gradle
daemon. Test classes matching a `--shared-state` pattern share a database or other
outside state that the build does not start per run (a docker compose database),
and run one at a time. None do by default: a Testcontainers test starts its own.

mutants.json is a list of {"id", "file", "old", "new"} with an optional "line"
(1-based). Without "line", "old" must occur exactly once in the file; with it,
"old" is replaced on that line only.

Prints surviving mutants, tests that kill nothing, tests with identical kill
sets, tests whose kill set is a strict subset of another's, and tests the
other tests cover together.

Only tests matching a `--judge` pattern (fnmatch on "<test class> :: <method>") can
be called removable; the others still count as coverage. Without `--judge`, every
test is judged. Tests whose class matches a `--keep-first` pattern are removed last,
so a sociable test outlives its solitary twin. `--only <id> ...` runs a subset of
the mutants, to split a long run into batches.

`--merge <kills.json> ...` adds saved reports (a PIT run turned into this shape by
pit-kills.py, an earlier batch) to the matrix before it is analysed; with
`--merge` alone, nothing runs. `--drop <id> ...` leaves mutants out of the merged
matrix, such as a predecessor rewritten under a new id.

A run that stops early (a red baseline, a bad mutant) still writes --report, as
{"error": <why>}, and --merge refuses such a report.

A mutant's run that takes five times as long as the whole baseline (at least two
minutes) is stopped, with every process it started, and counts as a kill by no test
in particular (TIMEOUT). A baseline group still running after 20 minutes is stopped
too, and the run stops with it.

A lock file refuses a second run on the same copy. The file under mutation is
journalled before it is rewritten, so a run killed mid-mutant (a shell timeout)
is restored on the next start. See the mutation-check skill for how to choose
mutants and read the output.
"""
import argparse
import collections
import concurrent.futures
import fnmatch
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

LOCK = '.mutation-lock'
JOURNAL = '.mutation-journal.json'
EVENTS = '.mutation-test-events.tsv'
LISTENER = '.mutation-listener.init.gradle.kts'
SHARED_STATE_TESTS = []
RUN_TIMEOUT_FACTOR = 5
MIN_RUN_TIMEOUT_S = 120
BASELINE_TIMEOUT_S = 20 * 60

# Gradle's XML report names a test by its display name, which loses the method of a
# @DisplayName or parameterized test. The listener writes the legacy reporting name
# instead (`method(params)`, `method(params)[n]`), the one PIT's test ids carry.
LISTENER_SOURCE = """
val mutationEvents = File(System.getenv("MUTATION_TEST_EVENTS") ?: error("MUTATION_TEST_EVENTS is not set"))
allprojects {
    tasks.withType<Test>().configureEach {
        addTestListener(object : TestListener {
            override fun beforeSuite(suite: TestDescriptor) {}
            override fun beforeTest(testDescriptor: TestDescriptor) {}
            override fun afterSuite(suite: TestDescriptor, result: TestResult) {
                if (suite.className != null && result.resultType == TestResult.ResultType.FAILURE) {
                    synchronized(mutationEvents) { mutationEvents.appendText("suite\\t${suite.className}\\t\\tFAILURE\\n") }
                }
            }
            override fun afterTest(test: TestDescriptor, result: TestResult) {
                synchronized(mutationEvents) {
                    mutationEvents.appendText("test\\t${test.className}\\t${test.name}\\t${result.resultType}\\n")
                }
            }
        })
    }
}
"""


def apply(text, mutant):
    old, new, line = mutant['old'], mutant['new'], mutant.get('line')
    if line is None:
        if text.count(old) != 1:
            sys.exit(f"{mutant['id']}: expected exactly one occurrence of {old!r}")
        return text.replace(old, new)
    lines = text.split('\n')
    if old not in lines[line - 1]:
        sys.exit(f"{mutant['id']}: line {line} does not contain {old!r}")
    lines[line - 1] = lines[line - 1].replace(old, new)
    return '\n'.join(lines)


def acquire_lock(root):
    path = os.path.join(root, LOCK)
    if os.path.exists(path):
        with open(path) as f:
            pid = int(f.read().strip() or 0)
        if pid and pid_alive(pid):
            sys.exit(f'another run (pid {pid}) is mutating {root}; use a copy of your own')
    with open(path, 'w') as f:
        f.write(str(os.getpid()))

def release_lock(root):
    os.remove(os.path.join(root, LOCK))

def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return not is_zombie(pid)

def is_zombie(pid):
    """A killed process whose parent died too stays a zombie until init reaps it, and
    kill(pid, 0) still succeeds on it. Linux only: elsewhere there is no /proc to ask."""
    try:
        with open(f'/proc/{pid}/stat') as f:
            return f.read().rsplit(')', 1)[1].split()[0] == 'Z'
    except (OSError, IndexError):
        return False

def recover(root):
    """Restore the file a killed run left mutated. Returns its path, or None."""
    journal = os.path.join(root, JOURNAL)
    if not os.path.exists(journal):
        return None
    with open(journal) as f:
        path, original = next(iter(json.load(f).items()))
    restore(root, path, original)
    return path

def mutate(root, path, original, mutant):
    with open(os.path.join(root, JOURNAL), 'w') as f:
        json.dump({path: original}, f)
    with open(path, 'w') as f:
        f.write(apply(original, mutant))

def restore(root, path, original):
    with open(path, 'w') as f:
        f.write(original)
    os.remove(os.path.join(root, JOURNAL))

running = set()

def raise_on_signal(signum, _frame):
    for process in list(running):
        stop(process)
    raise SystemExit(f'stopped by signal {signum}; the mutated file was restored')

def stop(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

def run_command(command, cwd, timeout, env=None):
    """What the command printed, or None when it outlived `timeout` seconds. A runner
    left behind keeps a CPU busy for good (a mutant that loops forever), so on a timeout
    or a stop every process the command started is killed."""
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, start_new_session=True, env=env)
    running.add(process)
    try:
        return process.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired:
        stop(process)
        process.communicate()
        return None
    finally:
        running.discard(process)

def gradle(root):
    wrapper = os.path.join(root, 'gradlew')
    return [wrapper] if os.path.exists(wrapper) else ['gradle']

def runner_command(root, task, tests):
    """Runs the task even when Gradle thinks it is up to date: the restored source of
    one mutant can match the inputs of an earlier run."""
    filters = [arg for test in tests for arg in ('--tests', test)]
    return [*gradle(root), task or 'test', *filters, '--rerun', '--continue', '--console=plain', '-q',
            '--init-script', os.path.join(root, LISTENER)]

def run_groups(root, groups, timeout=None):
    failed, every = [], []
    for task, tests in groups:
        group_failed, group_every = run_tests(root, task, tests, timeout)
        failed += group_failed
        every += group_every
    return failed, every

def split_shared(groups, shared_state):
    """The groups any worker may run at once, and those whose tests share outside state
    (a database) and so run one at a time."""
    own, shared = [], []
    for task, tests in groups:
        alone = [test for test in tests if matches(test, shared_state)]
        free = [test for test in tests if test not in alone]
        if free:
            own.append((task, free))
        if alone:
            shared.append((task, alone))
    return own, shared

def worker_copy(root):
    """A copy of `root` beside it, build outputs included so the first compile is
    incremental. Gradle's own project cache is left out: it holds locks."""
    copy = tempfile.mkdtemp(prefix=f'.{os.path.basename(root)}.mutation-', dir=os.path.dirname(root))
    skipped = ['.git', '.gradle', LOCK, JOURNAL, EVENTS, LISTENER]
    shutil.copytree(root, copy, symlinks=True, dirs_exist_ok=True,
                    ignore=lambda directory, names: [n for n in names if n in skipped] if directory == root else [])
    return copy

def run_mutants(root, mutants, groups, workers, shared_state, timeout):
    """Each mutant's kills, its groups run in one of `workers` copies of root."""
    own, shared = split_shared(groups, shared_state)
    shared_lock = threading.Lock()
    copies = queue.Queue()
    made = []

    def run_one(mutant):
        copy = copies.get()
        path = os.path.join(copy, mutant['file'])
        try:
            with open(path) as f:
                original = f.read()
            mutate(copy, path, original, mutant)
            try:
                failed, _ = run_groups(copy, own, timeout)
                with shared_lock:
                    shared_failed, _ = run_groups(copy, shared, timeout)
            finally:
                restore(copy, path, original)
        finally:
            copies.put(copy)
        kills = failed + shared_failed
        print(f"{mutant['id']}: {len(kills)} failing", file=sys.stderr, flush=True)
        return kills

    try:
        if workers == 1:
            copies.put(root)
        for _ in range(workers if workers > 1 else 0):
            made.append(worker_copy(root))
            copies.put(made[-1])
        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            return dict(zip([mutant['id'] for mutant in mutants], pool.map(run_one, mutants)))
    finally:
        for copy in made:
            shutil.rmtree(copy, ignore_errors=True)

GRADLE_NOISE = ('> Run with', '> Get more help', '* Try:', '* What went wrong', 'BUILD FAILED',
                'FAILURE: Build failed', '[Incubating]', 'Deprecated Gradle features', 'You can use',
                'For more on this')

def runner_error(task, output):
    """What the build printed about why it failed: the compiler's errors when there are
    any, else its last lines without Gradle's boilerplate."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    errors = [line for line in lines if line.startswith('e: ') or ': error:' in line]
    last_lines = errors[:3] or [line for line in lines if not line.startswith(GRADLE_NOISE)][-3:]
    reason = ': ' + ' | '.join(line[:200] for line in last_lines) if last_lines else ''
    return [f'RUNNER-ERROR {task or "test"} (no test ran; the build failed before the tests){reason}'], []

def test_name(test_class, method):
    return f'{test_class} :: {method}'

def read_events(lines):
    """(failed, every) from the listener's lines. A test class that failed without
    reporting a test (a Spring context that would not load) is a SUITE-ERROR."""
    failed, every, reported, broken = [], [], set(), []
    for line in lines:
        parts = line.rstrip('\n').split('\t')
        if len(parts) != 4:
            continue
        kind, test_class, method, result = parts
        if kind == 'suite':
            broken.append(test_class)
            continue
        name = test_name(test_class, method)
        reported.add(test_class)
        if result == 'SKIPPED':
            continue
        every.append(name)
        if result == 'FAILURE':
            failed.append(name)
    failed += [f'SUITE-ERROR {test_class}' for test_class in broken if test_class not in reported]
    return failed, every

def run_tests(root, task, tests, timeout=None):
    events = os.path.join(root, EVENTS)
    if os.path.exists(events):
        os.remove(events)
    with open(os.path.join(root, LISTENER), 'w') as f:
        f.write(LISTENER_SOURCE)
    env = {**os.environ, 'MUTATION_TEST_EVENTS': events}
    output = run_command(runner_command(root, task, tests), root, timeout, env)
    if output is None:
        return [f'TIMEOUT {task or "test"} (still running after {timeout:.0f} s; stopped)'], []
    if not os.path.exists(events):
        return runner_error(task, output)
    with open(events) as f:
        return read_events(f)


def matches(test, patterns):
    return any(fnmatch.fnmatchcase(test, pattern) for pattern in patterns)

def class_of(test):
    return test.split(' :: ', 1)[0]

def removable(kill_set, judge=('*',), keep_first=()):
    """Judged tests whose every kill the remaining tests still make, removed narrowest
    first, `keep_first` classes last, so that of two identical tests one stays."""
    kept = {test: mutant_ids for test, mutant_ids in kill_set.items() if mutant_ids}
    candidates = [test for test in kept if matches(test, judge)]
    removed = []
    for test in sorted(candidates, key=lambda t: (matches(class_of(t), keep_first), len(kept[t]), t)):
        rest = set().union(*(ids for other, ids in kept.items() if other != test))
        if kept[test] <= rest:
            removed.append(test)
            del kept[test]
    return removed

def merge(reports, drop=()):
    """One {tests, kills} from several, without the `drop` mutants; a mutant id may
    appear in only one of them."""
    tests, kills = set(), {}
    for report in reports:
        tests.update(report['tests'])
        clash = kills.keys() & report['kills'].keys()
        if clash:
            sys.exit(f'mutant ids appear in more than one report: {sorted(clash)[:5]}')
        kills.update(report['kills'])
    return {'tests': sorted(tests), 'kills': {m: failed for m, failed in kills.items() if m not in drop}}

def analyze(every, kills, judge=('*',), keep_first=()):
    """Group tests by the mutants they kill. `every` lists every test name; `kills` maps
    each mutant id to the tests that failed under it."""
    kill_set = {test: frozenset(m for m, failed in kills.items() if test in failed) for test in every}
    groups = collections.defaultdict(list)
    for test, mutant_ids in kill_set.items():
        if mutant_ids:
            groups[mutant_ids].append(test)
    return {
        'survivors': [mutant_id for mutant_id, failed in kills.items() if not failed],
        'idle': [test for test, mutant_ids in kill_set.items() if not mutant_ids],
        'identical': [{'mutants': sorted(mutant_ids), 'tests': tests}
                      for mutant_ids, tests in groups.items() if len(tests) > 1],
        'subsets': [(narrow, broad)
                    for narrow, narrow_ids in kill_set.items()
                    for broad, broad_ids in kill_set.items()
                    if narrow_ids and narrow_ids < broad_ids],
        'removable': removable(kill_set, judge, keep_first),
    }


def main():
    args = parse_args()
    try:
        run(args)
    except SystemExit as stop:
        if stop.code not in (None, 0) and args.report and args.report not in args.merge:
            with open(args.report, 'w') as f:
                json.dump({'error': str(stop.code)}, f, indent=1)
        raise

def load_report(path):
    with open(path) as f:
        saved = json.load(f)
    if 'error' in saved:
        sys.exit(f"{path} is from a run that stopped: {saved['error']}")
    return saved

def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root')
    parser.add_argument('--mutants')
    parser.add_argument('--merge', nargs='+', default=[], metavar='KILLS_JSON')
    parser.add_argument('--tests', nargs='+', default=[])
    parser.add_argument('--group', nargs='+', action='append', default=[],
                        metavar=('TASK', 'TEST'))
    parser.add_argument('--judge', nargs='+', default=['*'], metavar='PATTERN')
    parser.add_argument('--keep-first', nargs='+', default=[], metavar='CLASS_PATTERN')
    parser.add_argument('--only', nargs='+', default=[], metavar='MUTANT_ID')
    parser.add_argument('--drop', nargs='+', default=[], metavar='MUTANT_ID')
    parser.add_argument('--workers', type=int, default=min(4, max(1, (os.cpu_count() or 4) // 4)))
    parser.add_argument('--shared-state', nargs='+', default=SHARED_STATE_TESTS, metavar='CLASS_PATTERN')
    parser.add_argument('--report')
    return parser.parse_args()

def run(args):
    if args.report in args.merge:
        sys.exit(f'--report {args.report} is also merged; write each batch to a new report')
    saved = [load_report(path) for path in args.merge]
    if not args.mutants:
        if not saved:
            sys.exit('pass --mutants to run, or --merge to analyse saved reports')
        report(merge(saved, args.drop), args)
        return
    if not args.root:
        sys.exit('--mutants needs --root')
    root = os.path.abspath(args.root)
    with open(args.mutants) as f:
        mutants = json.load(f)
    if args.only:
        unknown = set(args.only) - {mutant['id'] for mutant in mutants}
        if unknown:
            sys.exit(f'--only names unknown mutants: {sorted(unknown)}')
        mutants = [mutant for mutant in mutants if mutant['id'] in args.only]
    groups = [(None, args.tests)] if args.tests else []
    for task, *tests in args.group:
        if not tests:
            sys.exit(f'--group {task}: name at least one test class after the task')
        groups.append((None if task == '-' else task, tests))
    if not groups:
        sys.exit('pass --tests or at least one --group')
    missing = sorted({mutant['file'] for mutant in mutants if not os.path.isfile(os.path.join(root, mutant['file']))})
    if missing:
        sys.exit(f'mutant files not found under --root {root} (a mutant names its file relative to it): {missing[:5]}')

    acquire_lock(root)
    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(signum, raise_on_signal)
    try:
        restored = recover(root)
        if restored:
            print(f'restored {restored}, left mutated by a killed run', file=sys.stderr)
        started = time.monotonic()
        baseline, every = run_groups(root, groups, BASELINE_TIMEOUT_S)
        if baseline:
            sys.exit(f'baseline is not green: {baseline}')
        if not every:
            sys.exit('the baseline ran no test: check the --tests filters and the group tasks')
        timeout = max(MIN_RUN_TIMEOUT_S, RUN_TIMEOUT_FACTOR * (time.monotonic() - started))

        kills = run_mutants(root, mutants, groups, args.workers, args.shared_state, timeout)
    finally:
        for leftover in (EVENTS, LISTENER):
            if os.path.exists(os.path.join(root, leftover)):
                os.remove(os.path.join(root, leftover))
        release_lock(root)

    report(merge([{'tests': every, 'kills': kills}, *saved], args.drop), args)

def report(matrix, args):
    findings = analyze(matrix['tests'], matrix['kills'], args.judge, args.keep_first)
    print('== Mutants no test kills (untested lines) ==')
    for mutant_id in findings['survivors']:
        print(f'  {mutant_id}')
    print('\n== Tests that kill no mutant ==')
    for test in findings['idle']:
        print(f'  {test}')
    print('\n== Identical kill sets (fail for exactly the same reason) ==')
    for group in findings['identical']:
        print(f"  {group['mutants']}")
        for test in group['tests']:
            print(f'    - {test}')
    print('\n== Strict subsets (covered by a broader test) ==')
    for narrow, broad in findings['subsets']:
        print(f'  {narrow}\n    ⊂ {broad}')
    print('\n== Covered by the other tests together (removable, narrowest first) ==')
    for test in findings['removable']:
        print(f'  {test}')

    if args.report:
        with open(args.report, 'w') as f:
            json.dump(matrix, f, indent=1)


if __name__ == '__main__':
    main()
