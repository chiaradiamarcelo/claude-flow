---
name: mutation-check
description: Measure which tests in a finished change are redundant, which lines nothing tests, and which tests guard nothing, by breaking each changed line one at a time and recording which tests fail. Use when asked whether tests are redundant, "fail for the same reason", to "run a mutation check", or to trim a test-heavy PR. Kotlin/Java on Gradle, with PIT.
argument-hint: <PR number, branch, or source paths>
allowed-tools: Read, Write, Glob, Grep, Bash
---

Check the tests of: **$ARGUMENTS**

The `claude-flow:testing` skill's mutation question ("which mutation does this test rule out?")
is a thought experiment done while designing tests. This skill runs it for real on a
finished change. Each test's **kill set** is the set of mutants it fails under. Two
tests with the same kill set fail for exactly the same reason.

It runs the tests once per mutant, so it takes minutes. Use it on a finished change,
not inside the red-green loop.

## Step 1: Scope the change

1. List the production lines the change adds or alters (`gh pr diff <n>`, or
   `git diff <base>...HEAD` with test files excluded).
2. Find **every test class that reaches those lines**, not only the tests added next
   to them. Grep for the changed classes' callers and for the test classes that drive
   those callers. A use-case test class one level up is usually what makes a solitary
   test class redundant, and leaving it out hides that.

## Step 2: Generate the mutants PIT can

Run this before writing any mutant by hand. PIT mutates bytecode and runs only the
tests that cover each mutant, so it settles hundreds of mutants in a minute or two,
where a hand-written mutant costs a compile and a Gradle test run each. A
hand-written mutant that PIT would have generated is wasted time.

The project does not need PIT configured. `pit-run.py` applies the PIT Gradle plugin
through an init script written beside `--out`, so the build files stay as they are,
and turns on the full mutation matrix: every covering test runs against every
mutant, so each mutant lists every test that kills it. Step 4 makes the copy; make
it first. Name the changed files whole: PIT mutates whole classes, and `pit-kills.py`
keeps the mutants on changed lines.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/pit-run.py" --root "$WORK/checkout" [--project :service] \
  --mutate src/main/kotlin/com/example/bank/application/DepositMoney.kt ... \
  --tests com.example.bank.application.DepositMoneyTest 'com.example.bank.api.*' ... \
  --out "$WORK/pit-mutations.xml"
python3 "${CLAUDE_SKILL_DIR}/scripts/pit-kills.py" --root "$WORK/checkout" \
  --report "$WORK/pit-mutations.xml" --base <merge base> --out "$WORK/pit-kills.json"
```

- `--root` is the Gradle build root; `--project` names a subproject (`:service`)
  when the change lives in one, and `--mutate` paths are relative to `--root`.
- `--tests` takes test class names or patterns, as Gradle's `--tests` does. Tests in
  a source set other than `test` (an `integrationTest` set) need
  `--source-sets test integrationTest`.
- PIT runs the project's own JUnit launcher. When it stops with `TestEngine with ID
  'junit-jupiter' failed to discover tests`, the project has no
  `junit-platform-launcher` on its test runtime classpath; Gradle 9 requires one, so
  say so rather than adding it. When the JDK running Gradle cannot run PIT, pass
  another with `--java <JDK home>`.
- `pit-kills.py` leaves out mutants in code the compiler wrote, which no test can be
  expected to kill: Kotlin's null-check intrinsics, `$default` bridges, `equals`,
  `hashCode`, `toString`, `copy`, `componentN`, and the returned value of a property
  getter. It lists the mutants with no kill set (timed out, ran out of memory, did
  not load); write those by hand in Step 3 rather than dropping them, and never
  count one as untested.

PIT alone over-reports redundancy. It never drops one argument of a call or one field
of a constructor call, never touches an annotation, and never mutates Spring wiring,
so a test that owns one of those looks covered. Write the rest by hand in Step 3 and
merge the two reports.

When `pit-run.py` cannot run (no Gradle, PIT fails on the project), say why, and
write every mutant by hand in Step 3.

## Step 3: Write the mutants PIT cannot

Write `mutants.json` in the scratchpad: a list of `{"id", "file", "old", "new"}`,
with an optional 1-based `"line"` when `old` is not unique in the file. `file` is
relative to the copy's root.

With a PIT report, write only the kinds it cannot generate:

- **Per-field drops:** one mutant per named argument or field a changed constructor
  call or `copy(...)` sets (`copy(balance = …, updatedAt = now)` → drop `updatedAt`).
- **Call-site mutants:** pass the wrong argument, or a constant, at each call site.
- **Annotations and wiring:** drop `@Transactional`, `@Valid`, `@ExceptionHandler`,
  a `@JsonProperty`, a `@Bean` method's argument, a `@ConditionalOn…`.
- **Failure paths:** empty a `catch` body or change what it logs, rethrow from it,
  move a call that can throw out of the `try`, swap `runCatching { … }.getOrNull()`
  for the bare call.

Without a PIT report, aim for one mutant per decision the change makes:

- **Negate or drop a condition** (`if (a && b)` → `if (a)`, `==` → `!=`, `?:` default
  swapped).
- **Drop a statement or call** (the `save`, the `publish`, the `add`).
- **Swap a value** (a constant, a property read, the returned object).
- **Return early** from a branch.
- **Drop each field a changed builder sets**, and **break each failure path**, as above.

There is no fixed budget. Stopping early is what makes two tests look identical: the
mutant that would tell them apart was never written.

**Add a call-site mutant per caller.** A mutant inside a shared helper breaks every
caller at once, so every caller's tests get the same kill set and look redundant even
when they are not. Break each call site separately (skip the call, pass the wrong
argument) before calling two tests redundant.

Name mutants so the output reads on its own: `deposit-fee-callsite-zero`,
`save-updatedAt-drop`.

## Step 4: Run it on a copy

The script rewrites source files in place (restoring each one after its run), so never
point it at the working tree. Work in a **fresh directory from `mktemp -d`**, and never
delete or reuse a directory this run did not create:

```bash
WORK="$(mktemp -d)"
cp -cR <checkout> "$WORK/checkout"     # macOS APFS clone; on Linux: cp -R --reflink=auto
python3 "${CLAUDE_SKILL_DIR}/scripts/mutation-kill-matrix.py" \
  --root "$WORK/checkout" --mutants "$WORK/mutants.json" \
  --tests <test class> [<test class> ...] --report "$WORK/kills.json" \
  [--merge "$WORK/pit-kills.json"] [--only <id> ...] [--drop <id> ...]
```

- `--merge` adds saved reports to the matrix before it is analysed: the PIT report,
  or an earlier batch. With `--merge` and no `--mutants`, nothing runs. `--drop`
  removes mutants from the merged matrix.
- Tests are Gradle `--tests` filters. Tests under another test task (an
  `integrationTest` task, a subproject's `test`) go in a `--group <task> <test> ...`
  each, with `-` naming `test`. All groups run under every mutant and merge into one
  kill matrix, so leave none out.
- A test is named `<test class> :: <method>`, the same in both reports: a nested
  class is `Outer$Inner`, a parameterized invocation `<method>(<params>)[<n>]`.
- `--judge <pattern> ...` names the tests the verdict is about, as fnmatch patterns on
  `<test class> :: <method>`: the tests the change adds or changes the behaviour of,
  plus every test of a solitary test class whose decisions you mutated
  (`<test class>*`, which takes in its nested classes). A test edited only to keep
  compiling is not "changed" unless its class is solitary. Never pass a whole
  use-case or integration test class, nor any test a port's contract defines (the
  shared contract the fake and the real adapter each run, usually an abstract
  `<Port>Contract` class their test classes extend). A contract test proves the fake that sociable
  tests run on, and each one states one clause of the port, so it is never
  redundant, even of another test in the same contract. Only judged tests can come out
  removable; the rest still count as coverage. A test whose own decisions no mutant
  breaks only kills the shared happy-path mutants, so it always looks covered.
- `--keep-first <class pattern> ...` names the sociable test classes (a use-case or
  integration test class). Of two tests that cover each other, the one in such a
  class is removed last, so the solitary twin goes.
- The runner is the project's `gradlew` (or `gradle`) from `--root`, with your
  environment. Export whatever the project's tests need first.
- **Tests that need a database or another service** run the way the project runs
  them. A Testcontainers test starts its own container per run, so it needs nothing
  more than a running Docker. A test that expects a service the build does not start
  (a `docker compose` database) gets the project's own test infrastructure, started
  the way its docs or CI start it, under a project name of your own,
  `-p mcheck-<random>`, so it never touches containers someone else runs; bring it
  down with the same `-p` and `down -v` after the last batch, and before reporting
  when a run fails. When its ports are already taken, leave those tests out and say
  so; never point the run at a database you did not start. Name such test classes in
  `--shared-state <class pattern> ...`: they run one at a time while the rest run in
  parallel.
- It refuses to start unless the baseline is green, and while another run holds the
  same copy. Run one at a time, in the foreground.
- Each mutant costs one compile and one Gradle test run per group, several seconds,
  so fifty mutants run for minutes. The script runs several at once (`--workers`, by
  default a quarter of the CPU cores, at most 4), each in a copy of `--root` beside
  it with its own Gradle daemon. Split a run that may outlast your shell's timeout
  with `--only <id> ...` and merge the reports. A run that is killed anyway restores
  its mutated file at the next start.
- **Never rerun a mutant that has already run.** When you add mutants (to tell a pair
  apart, say), run only the new ones, `--only <new ids>`, with `--merge` naming the
  previous `--report`: each report holds everything merged into it, so the latest one
  is the whole matrix. A rewritten mutant gets a new id, and `--drop <old id>` removes
  its predecessor from the merged reports.
- Remove `$WORK` when the report is read; it holds a full copy of the checkout.
- `RUNNER-ERROR` under a mutant means it broke compilation, and the line after it is
  the compiler's error; `SUITE-ERROR <class>` means a test class failed before any of
  its tests ran (a Spring context that would not start). Neither is behaviour.
  Rewrite the mutant so it still compiles, or so the context still starts, unless a
  context that fails to start is the behaviour the mutant is about.
- `TIMEOUT` under a mutant means a run took five times the whole baseline (at least
  two minutes) and was stopped, usually a loop the mutant made endless. The mutant is
  caught, by no test in particular.
- `baseline is not green` naming `TIMEOUT` means an unmutated group ran for 20 minutes
  without exiting. Check how the project runs those tests (a flag it needs, a service
  it waits for) before rerunning.

## Step 5: Read the output

- **Identical kill sets: these tests fail for exactly the same reason.** One of them is
  redundant. Keep the sociable one, the test that goes through the use case.
- **Strict subset: one test is covered by a broader one.** This is usually incidental:
  a failure-path test also exercises the happy path. Keep it when it gives the clearer
  failure. Delete it when it is a solitary copy of a sociable test.
- **Covered by the other tests together: removable.** No single test covers it, but
  every mutant it kills is killed by tests that stay, so it fails for no reason of its
  own. The script removes the narrowest first, and `--keep-first` classes last, so of
  two identical tests the sociable one stays. A test outside `--judge` is never
  reported removable: no mutant broke its own decisions, so it has not been judged.
- **Tests that kill no mutant guard nothing in this change.** They may still guard
  older code. In a solitary test class judged whole, that is not the verdict: once its
  decisions are mutated, a test that still kills nothing is a delete.
- **Mutants no test kills are untested lines.** Each one is a missing test, or dead
  code. When no input can tell the mutant from the original (an equivalent mutant,
  say a boundary `<` → `<=` on a value that never equals the limit), it is neither:
  say so.

Kill sets only know the mutants you wrote. Two tests are only redundant if they still
match once every caller has its own call-site mutant (Step 3). When a pair cannot be
told apart, write the mutant that would separate them and rerun. Do not report the
pair as unsettled.

**Delete rather than narrow.** When every mutant a test kills is also killed by a test
that stays, the verdict is delete. Narrowing a test to fewer assertions is right only
when it owns a mutant no other test kills, and the verdict names that mutant. Never
give "narrow or delete" as the verdict.

## Step 6: Report, then change tests only when asked

Report one table of findings: the group, the tests in it, and the verdict (delete,
rewrite as sociable, or keep and why). Add the surviving mutants as missing tests.
Change test files only when the user asks. After a change, rerun the same mutants and
show that every mutant killed before is still killed.
