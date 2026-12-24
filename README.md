# claude-flow

A Claude Code plugin: a multi-agent development pipeline with Clean Architecture, test-first implementation, and parallel review gates — the agents, commands, skills, refactor catalog and worktree hook that make it up. The repo also carries a personal Claude Code configuration under [templates/](templates/) (`CLAUDE.md`, `settings.json`, statusline, RTK hook) that the plugin does not ship.

## Installing

```
/plugin marketplace add chiaradiamarcelo/claude-flow
/plugin install claude-flow@claude-flow
```

Or from a shell:

```bash
claude plugin marketplace add chiaradiamarcelo/claude-flow
claude plugin install claude-flow@claude-flow
```

`.claude-plugin/marketplace.json` makes this repo its own single-plugin marketplace, so there is no second repo to maintain. The agents, commands, skills, the refactor catalog and the worktree-warming hook all arrive with it, and upgrade when you re-sync the marketplace.

Installing the plugin is the only supported way to use it. Everything here addresses its own files through `${CLAUDE_PLUGIN_ROOT}`, which is unset in a plain copy of the tree — copied into `~/.claude/`, the refactor catalog and the mutation tools are unreachable, and every namespaced reference below points at nothing.

### Check it actually loaded

```bash
claude plugin details claude-flow@claude-flow
```

Look for **Agents (13)**. A plugin whose agents fail to load still installs, enables and reports success — the pipeline then has no architect, no developer and no reviewers, and the only symptom is that count.

### Updating after a merge

`plugin.json` has no `version` field on purpose, so Claude Code versions the plugin by
commit SHA and every merge to `main` counts as an update. Nobody bumps anything.

Turn on auto-update once and merges arrive by themselves: `/plugin` → **Marketplaces** →
`claude-flow` → **Enable auto-update**. It is off by default for third-party marketplaces
like this one. To turn it on for everyone in a repo that uses the plugin, commit this to
that repo's `.claude/settings.json` ([templates/settings.json](templates/settings.json) already has it):

```json
{
  "extraKnownMarketplaces": {
    "claude-flow": {
      "source": { "source": "github", "repo": "chiaradiamarcelo/claude-flow" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": { "claude-flow@claude-flow": true }
}
```

To update now instead of waiting:

```bash
claude plugin marketplace update claude-flow   # pull the new commits
claude plugin update claude-flow@claude-flow   # refresh the installed copy
```

A running session keeps the version it loaded until you run `/reload-plugins`. Auto-update
does not change that: it downloads the new copy in the background, some minutes after
the first message of a session, and the session then prompts for `/reload-plugins`. So
the first session after a merge can still run the old version. Reload, or pick it up at
the next launch.

Do not add a `version` back, either to `plugin.json` or to the plugin's entry in
`marketplace.json`. Either one pins installs to their cached copy until the string
changes, and a merged change without a bump never reaches anyone.

### Removing

```bash
claude plugin uninstall claude-flow@claude-flow
claude plugin marketplace remove claude-flow
```

### What stays yours

The plugin cannot carry these — each user or repo keeps its own:

| File | Why it is not in the plugin |
|---|---|
| `CLAUDE.md` | A plugin's `CLAUDE.md` is not loaded as context. Start from [templates/CLAUDE.md](templates/CLAUDE.md) — a personal global one; copy the parts you want |
| `settings.json` | `worktree.baseRef: fresh` (Step 0 relies on it) is a user setting, and so is the marketplace block that turns on auto-update (see above). The plugin registers its own hook — do **not** also register `on-enter-worktree.sh` in settings, or it fires twice (lock-guarded, so harmless, but pointless). Start from [templates/settings.json](templates/settings.json) |
| `.claude/pipeline.json` | Per-project reviewer triggers and skill injection — see below |
| `.claude/warm-deps.sh` | Per-repo dependency warming, when the default's ecosystem detection is not enough |

### Namespacing: why every reference says `claude-flow:`

Plugin agents, skills and commands are namespaced, and they **coexist** with personal and project ones of the same bare name: a session can offer both `testing` and `claude-flow:testing`, both `/run-reviewers` and `/claude-flow:run-reviewers`. A bare name resolves to whichever the session picks — possibly one tuned for another stack — and nothing about the result looks wrong. So everything here names its own components in full: the agents a command spawns, the skills an agent invokes, the commands one chains to. Frontmatter `name:` fields stay bare; that is the registration, not a reference.

The one deliberate exception is a **project-local replacement**: an agent under a project's `.claude/agents/` with the same name as a bundled worker or reviewer replaces it, and is spawned by its bare name.

### Working on this plugin

Load a checkout for one session, with no install, push or tag:

```bash
claude --plugin-dir /path/to/claude-flow
```

That is also how every live eval runs — `--plugin-dir` at the repo root — so an eval grades the working tree, not whatever version is installed.

## Prerequisites

### RTK (Rust Token Killer)

RTK is a token-optimized CLI proxy used by the hook in [templates/settings.json](templates/settings.json) (not by the plugin). Install it before using that config:

```bash
cargo install rtk
```

Requires `rtk >= 0.23.0` and `jq`.

- RTK repo: https://github.com/rtk-ai/rtk
- jq: https://jqlang.github.io/jq/download/

### Other dependencies

- `jq` — used by hooks and the statusline script

## How the flow works

The pipeline takes a feature from intent to reviewed, tested code — with human involvement only at the front (defining intent and approving scenarios). After that it runs autonomously, **one scenario at a time**.

### Step 0: Fresh worktree (mandatory)

Every feature starts in a clean, isolated worktree branched off the current default branch — never on the shared checkout's branch. The `EnterWorktree` tool creates it (with `worktree.baseRef: fresh` it fetches and branches off `origin/<default-branch>`), and a `PostToolUse` hook warms dependencies. All pipeline artifacts live inside this one worktree. (Skipped if the session is already in a worktree.)

### Phase 1: Intent and scenarios (human-driven)

Start any new feature or use case with:

```
/claude-flow:intent-and-goal <brief description of feature>
```

This command is interactive:

1. **Intent refinement** — clarifying questions to define the primary goal, secondary goals, and constraints.
2. **Scenario generation** — reads existing domain models and use cases to reuse the project's ubiquitous language, grills you with clarifying questions, then proposes Gherkin scenarios (happy path, empty state, edge cases, errors) with unique IDs (`SCENARIO-01`, `SCENARIO-02`, …). It then checks every business rule against the scenarios — *would any scenario fail if this rule were violated?* — and comes back with a question wherever none would. Iterate until you approve.
3. **Architectural decisions & trade-offs** — loads `clean-architecture` (plus `cqrs`, `api-conventions`, `configuration` or `migrations` when the feature calls for them), reads the code the scenarios touch and any existing ADRs, and lists the feature-wide decisions that are genuinely open (at least two viable options, costly to undo). Each becomes one row of a table — options considered, chosen, gains, costs/risks, reversibility, scenarios affected — with a recommendation you discuss and approve. Low-reversibility rows are offered as ADRs via `/adr`.
4. **Specification creation** — on approval, writes the Source-of-Truth `docs/specifications/<feature-slug>/specification.md` (intent, business rules, the approved `## Architectural Decisions` table, scenarios, and a `## BDD Acceptance Progress` checklist). Scenario plan files are written later, by the architect.

Then it **hands off automatically**: once `specification.md` is written it runs `/run-pipeline <feature-slug>`. You don't trigger the rest by hand.

The decisions step sits before any scenario is planned, so a choice spanning scenarios is made once and approved, and the table binds every scenario's plan. If an architect still hits an open decision the table doesn't cover, it doesn't choose: it ends with `BLOCKED: <question>`. `/run-pipeline` handles any agent that blocks the same way — it stops, relays the question, appends your answer to the table as the next `AD-NN` row, and re-runs that agent.

The coverage check in step 2 is not the same as asking whether a rule is *ambiguous*. A rule
can be perfectly clear and still have nothing that falsifies it — which is how a spec
stating that account numbers were unique reached implementation with no scenario exercising
a collision, and why an uncovered rule becomes a question to you rather than a note in the
margin (finding 16).

### Phase 2: Execution — `/run-pipeline` (sequential)

`/run-pipeline <feature-slug>` is the execution orchestrator. It first reads the approved `specification.md`; **if no approved spec exists it STOPs and writes no code**. (It knows nothing about how the spec was produced — its only precondition is "an approved spec exists," so it works equally well when run by hand.)

Then, for each unchecked scenario in `## BDD Acceptance Progress`, **top-to-bottom, one at a time** (never parallel or batched):

1. **`architect`** plans the scenario's **structure** → writes `SCENARIO-XX.md` with a `## Structure & Contracts` section: which layers/ports/adapters/controllers exist, where they live, the CQRS side, contract-test obligations, and the API surface (URL, method, status mapping) — realising the approved `## Architectural Decisions`, and blocking with `BLOCKED:` on anything they don't cover. It enumerates no tests, writes no code, and takes no architectural decision itself.
2. **`test-designer`** (the "prophet") appends a `## Ordered Test List (FLFI · TPP · Contradiction)` section: the ordered, justified sequence of tests that will drive the implementation — each row named by its business rule (FLFI), tagged with the transformation it forces (TPP), and the assumption it contradicts. Flags any structural gap with a `> Note to architect:` line. Writes no code.
3. **`developer`** executes the ordered test list **batch-red-per-test-class** — for each table of the plan (one test class): write its whole test batch, run once and verify every test is red for its planned reason (*batch-red-verified*), then implement the class to green and refactor — flipping each row's `Status ☐ → ✅` and honoring any notes. (Per-class rather than per-test because the design is decided up front by the architect + test-designer — see [finding 13](docs/findings/13-batch-vs-strict-tdd.md).)
4. The scenario's box gets checked, then the next scenario begins.

```
docs/specifications/deposit-money/
  specification.md          # SoT: intent, rules, architectural decisions, scenarios, progress checklist
  SCENARIO-01.md            # architect's Structure & Contracts + test-designer's Ordered Test List
  SCENARIO-02.md
```

### Phase 3: Review

After **all** scenarios are implemented, `/run-pipeline` runs `/run-reviewers` once over all changed files. `/run-reviewers` runs in the main conversation (not as a sub-agent, so it can spawn reviewer agents). With no arguments (pipeline mode), it:

1. Gets changed files via `git diff --name-only`. Falls back to `git ls-files` if no diff is available.
2. Collects reviewers from **two** sources — the bundled ones, listed in the command itself (a plugin's agents are not on the project's filesystem, so they cannot be grepped for), and any the project added under `.claude/agents/`. A project-local reviewer with a bundled one's name replaces it. An empty merged list is a **STOP**, never a PASS.
3. Applies project trigger overrides from the `reviewers` section of `.claude/pipeline.json` if it exists.
4. Matches changed files against each reviewer's `triggers` glob patterns.
5. Spawns **only relevant reviewers in parallel** (multiple Agent tool calls in a single message).
6. Consolidates all findings into a single report with a PASS/FAIL verdict.

Bundled reviewers (triggers in agent frontmatter, mirrored in `/run-reviewers` Step 2a — `scripts/check-reviewers.sh` keeps the two in sync):

| Reviewer | Default triggers | Checks |
|---|---|---|
| `test-reviewer` | `**/src/test/**`, `**/*Test.*`, `**/*IT.*`, `**/*AT.*` | GWT structure, naming, fakes vs mocks, redundant assertions, test logic, coverage strategy |
| `test-redundancy-reviewer` | `**/src/test/**`, `**/*Test.*`, `**/*IT.*`, `**/*AT.*` | Solitary tests that duplicate a sociable test class, tests that fail for the same reason, changed lines no test catches — static, then a PIT mutation check |
| `arch-reviewer` | `**/src/main/**` | Layer dependencies, domain purity, Clean Architecture patterns |
| `refactor-advisor` | `**/src/main/**` | Primitive obsession, misplaced logic, intent-revealing methods, naming, mapper cleanliness |
| `migration-reviewer` | `**/db/migration/**`, `**/db/changelog/**`, `**/migrations/**` | Production locking hazards in schema migrations (Flyway, Liquibase, ClickHouse) — write-blocking index builds, partitioned-table indexes, constraints without `NOT VALID`, table rewrites, missing `lock_timeout`, unbatched backfills — and hand-run steps the migration does not check |
| `config-reviewer` | `**/src/main/**`, Gradle build files, `.env` files, `*.env`, compose files (`docker-compose*`, `compose*`), k8s manifests, helm charts | Per-customer behaviour hardcoded in a deploy artifact — `if (account.id == …)`, constant lists of account IDs or emails, env or property lists of users or domains, features gated on the user's email domain — and overrides that shadow an existing account setting |
| `api-reviewer` | `**/api/**`, `**/controller/**`, `**/dto/**` | HTTP conventions, thin controllers, REST URLs, response modeling |
| `ui-test-reviewer` | `**/*.test.tsx`, `**/*.test.jsx` | React component/hook tests: naming, query priority, mocking, behavioral focus |
| `android-presentation-reviewer` | `**/presentation/**` | Compose screens/ViewModels: Humble View, atomic screen state, Composed Method |
| `android-ui-test-reviewer` | `**/androidTest/**`, `**/androidInstrumentedTest/**` | Compose UI tests: robot pattern, test tags, Robolectric caveats |

### Phase 4: Fix loop (bounded)

The verdict gates on **VIOLATIONs** (an advisory reviewer always emits a SUGGESTION, so gating on those would never pass):

- **FAIL** (one or more VIOLATIONs) → the orchestrator triages the findings by severity — every VIOLATION, then warnings and suggestions most-consequential first — and the `developer` runs in fix mode on that list, then `/run-reviewers` runs again. Repeat until **PASS or 2 fix rounds**.
- **PASS** → done.

Anything still unfixed when the budget is spent is recorded in the specification's `## Follow-ups` with its reason — including a defect the developer reported rather than fixed. A remaining VIOLATION headlines the final report rather than sitting in a footnote.

```
Step 0:   EnterWorktree         (fresh branch off origin/<default>)
Phase 1:  /intent-and-goal      → scenarios approved → trade-off table approved → writes specification.md
Phase 2:  /run-pipeline         architect → test-designer → developer, per scenario, ONE AT A TIME
Phase 3:  /run-reviewers        (once, all changed files; relevant reviewers in parallel)
Phase 4:  triage by severity → developer fix → /run-reviewers again, until PASS or 2 rounds
```

## Ad-hoc reviews

To review code outside the normal pipeline (legacy code, full project audit, specific layers):

```
/claude-flow:run-reviewers src/main, src/test
```

- Accepts one or more comma-separated paths
- Lists all files under each path, matches against reviewer triggers, spawns only relevant reviewers in parallel
- `/run-reviewers src/test` → only `test-reviewer` runs
- `/run-reviewers src/main` → only `arch-reviewer` + `refactor-advisor` run
- `/run-reviewers` (no path) → reviews all tracked files in the project

## Adding a new reviewer

Run:

```
/claude-flow:new-reviewer
```

or:

```
/claude-flow:new-reviewer android-presentation-reviewer
```

The command asks for:
- **Name** — kebab-case identifier
- **Purpose** — what the reviewer checks for
- **Triggers** — file glob patterns that activate it
- **Placement** — project-specific (`.claude/agents/`) or bundled in this plugin (`agents/`)
- **Checklist** — the specific rules it enforces
- **Model** — which model tier (defaults to sonnet)

It creates the agent file at the chosen location with `type: reviewer` and `triggers` in its frontmatter, plus the review rules and output format. A project-specific reviewer is discovered on the next run with no other registration. A bundled one also needs a row in `/run-reviewers` Step 2a — the command walks you through it.

### Reviewer discovery

`/run-reviewers` merges the bundled table with the project's own reviewers, found by grepping for `type: reviewer` under `<project>/.claude/agents/`. Reviewers under `~/.claude/agents/` are **not** collected. Each reviewer declares its triggers in its own frontmatter:

```yaml
---
name: dto-reviewer
description: Reviews API response DTOs for leaking domain internals.
type: reviewer
triggers: ["**/api/**", "**/controller/**", "**/dto/**"]
tools: Read, Glob, Grep
model: sonnet
---
```

### Bundled vs. project-specific reviewers

- **Bundled** (this plugin's `agents/`) — run on every project with the plugin enabled (e.g., `test-reviewer`, `arch-reviewer`). Spawned as `claude-flow:<name>`.
- **Project-specific** (`<project>/.claude/agents/`) — run only in that project. Spawned by bare name.

A project reviewer with the same name as a bundled one replaces it for that project — `/run-reviewers` does the replacing, since the two coexist as far as Claude Code is concerned.

### Per-project pipeline config (`.claude/pipeline.json`)

A single optional file at the project root customizes the pipeline per project. Both sections are optional:

```json
{
  "reviewers":   { "<reviewer-name>": ["glob", "!negglob"] },
  "agentSkills": { "<agent-name>":    ["skill-name"] }
}
```

- **`reviewers`** overrides a reviewer's frontmatter triggers by name. Global reviewers ship with defaults suited for Kotlin/Java conventions, so **no override is needed for Kotlin/Java projects**. Reviewers without an entry keep their defaults. `/run-reviewers` reads this section.
- **`agentSkills`** injects **additional** skills into a pipeline agent's session, keyed by agent name — write-side agents (`architect`, `test-designer`, `developer`) and reviewers (`test-reviewer`, …) alike. It is **additive**: the agent always loads its core skills, plus whatever is listed here. This is how a project layers in stack-specific conventions (e.g. Android) without editing the global agents.

To set up config, copy a template from [examples/](examples/) in this repo to `<project>/.claude/pipeline.json`.

Available templates:

| Template | For |
|---|---|
| `examples/pipeline.typescript.json` | TypeScript projects (`*.spec.ts`, `*.test.ts`, `__tests__/`) |
| `examples/pipeline.android.json` | Android/Kotlin projects (adds `android-ui-test-reviewer` triggers + `android-testing`/`android-ui-testing` skill injection into `test-designer`/`developer`/`test-reviewer`) |

## What's included

| Path | Purpose |
|---|---|
| **Plugin** | |
| [.claude-plugin/plugin.json](.claude-plugin/plugin.json) | The plugin manifest |
| [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json) | Makes this repo its own single-plugin marketplace |
| [hooks/hooks.json](hooks/hooks.json) | Registers the worktree-warming and intent-viewer hooks through `${CLAUDE_PLUGIN_ROOT}` |
| [hooks/on-enter-worktree.sh](hooks/on-enter-worktree.sh) | `PostToolUse` on `EnterWorktree` — launches the warm script detached; see [hooks/worktree-warming.md](hooks/worktree-warming.md) |
| [hooks/intent-viewer.sh](hooks/intent-viewer.sh) | When `/intent-and-goal` starts (typed, or launched by Claude as a skill), prints a link to a live HTML page and tells the session to mirror the intent, open questions, scenarios and decisions into it as they change. The page and its state live in `~/.claude/intent-viewer/` (override with `INTENT_VIEWER_DIR`); the command itself is unchanged. Tested by `hooks/intent-viewer.test.sh` |
| [warm-deps.sh](warm-deps.sh) | Default warm script — auto-detects the ecosystem; a repo's own `.claude/warm-deps.sh` overrides it |
| [scripts/check-reviewers.sh](scripts/check-reviewers.sh) | Asserts the bundled-reviewer table in `/run-reviewers` matches the agents' frontmatter, both directions. Run after touching a reviewer |
| **Templates** (personal config, not shipped by the plugin — copy into `~/.claude/`) | |
| [templates/CLAUDE.md](templates/CLAUDE.md) | Global instructions — workflow rules, test naming + test design rules (the test-first cycle itself is owned by the pipeline agents, not restated here) |
| [templates/RTK.md](templates/RTK.md) | RTK usage reference (referenced by CLAUDE.md) |
| [templates/settings.json](templates/settings.json) | Permissions, hooks, plugins (including this one), statusline config |
| [templates/statusline-command.sh](templates/statusline-command.sh) | Context window usage bar for the statusline |
| [templates/hooks/rtk-rewrite.sh](templates/hooks/rtk-rewrite.sh) | Pre-tool hook that rewrites commands through RTK |
| [templates/hooks/log-skill-invocation.sh](templates/hooks/log-skill-invocation.sh) | Pre-tool hook that logs each skill invocation |
| **Knowledge** | |
| [knowledge/refactor-catalog/](knowledge/refactor-catalog/index.md) | Language-agnostic catalog of code smells and refactorings (index + one file per pattern, read on demand by `refactor-advisor` through `${CLAUDE_PLUGIN_ROOT}`) |
| **Commands** | |
| [commands/intent-and-goal.md](commands/intent-and-goal.md) | `/intent-and-goal` — entry point: intent refinement + scenario generation + architectural trade-off table, then hands off to `/run-pipeline` |
| [commands/run-pipeline.md](commands/run-pipeline.md) | `/run-pipeline <feature-slug>` — execution orchestrator: per-scenario architect→test-designer→developer, reviewers, fix-loop (requires an approved spec) |
| [commands/new-reviewer.md](commands/new-reviewer.md) | `/new-reviewer` — guided creation of reviewer agents |
| [commands/run-reviewers.md](commands/run-reviewers.md) | `/run-reviewers <path>` — ad-hoc review of any folder (legacy code, full project) |
| [commands/review-pr.md](commands/review-pr.md) | `/review-pr <PR> [--fix] [--unattended] [--effort <level>]` — reviews a PR in three parallel, unbiased lanes (correctness via the `code-review` skill on Opus at medium effort, only realistic bugs as must-fix, conventions via `/run-reviewers` over the changed files, added comments via the `comments` skill); posts one summary comment, or fixes and pushes with `--fix` |
| [commands/mutation-audit.md](commands/mutation-audit.md) | `/mutation-audit <path>` — on-demand, filtered mutation audit (real survivors only; `--crap` for complexity×coverage). Backstop for suites you didn't generate; **not** part of `/run-pipeline` (see finding 14) |
| **Agents — pipeline** | |
| [agents/architect](agents/architect.md) | Plans the scenario's **Structure & Contracts** (layers/ports/adapters); writes no tests or code (invokes `clean-architecture`, `cqrs`; `aggregates`/`event-sourcing` for write-side ports) |
| [agents/test-designer](agents/test-designer.md) | Appends the **Ordered Test List** (FLFI · TPP · Contradiction) — the justified test order that drives the slice; writes no code (invokes `testing`) |
| [agents/developer](agents/developer.md) | Implements the plan (batch-red-per-class, batch-red-verified; invokes `clean-architecture`, `testing`) |
| **Agents — reviewers** | |
| [agents/test-reviewer](agents/test-reviewer.md) | Reviews test quality (GWT, naming, fakes, assertions, coverage strategy) |
| [agents/test-redundancy-reviewer](agents/test-redundancy-reviewer.md) | Reviews whether each test earns its place: solitary duplicates, same-reason tests, untested changed lines (invokes `testing`, `mutation-check`) |
| [agents/arch-reviewer](agents/arch-reviewer.md) | Reviews Clean Architecture structural compliance |
| [agents/refactor-advisor](agents/refactor-advisor.md) | Suggests code quality improvements (invokes `clean-architecture` skill) |
| [agents/migration-reviewer](agents/migration-reviewer.md) | Schema migrations that block writes on live tables, and hand-run steps the migration does not enforce (invokes `migrations`) |
| [agents/config-reviewer](agents/config-reviewer.md) | Per-customer behaviour in code or deploy config instead of account data, and overrides that shadow an existing account setting (invokes `configuration`) |
| [agents/api-reviewer](agents/api-reviewer.md) | Reviews API layer (HTTP conventions, thin controllers, REST URLs, response modeling) |
| [agents/ui-test-reviewer](agents/ui-test-reviewer.md) | Reviews React component/hook tests (naming, query priority, mocking, behavioral focus) |
| [agents/android-presentation-reviewer](agents/android-presentation-reviewer.md) | Reviews Android presentation layer (Compose screens, ViewModels, Humble View, atomic screen state) |
| [agents/android-ui-test-reviewer](agents/android-ui-test-reviewer.md) | Reviews Compose UI tests (robot pattern, test tags, Robolectric caveats) |
| **Skills** | |
| [skills/clean-architecture/](skills/clean-architecture/SKILL.md) | Folder structure, dependency rules, design and code conventions |
| [skills/configuration/](skills/configuration/SKILL.md) | What belongs in deploy configuration and what is account data, via one test: would this value differ for two customers on the same deployment? Inline ID branches, ID lists in code, env or properties, and identity gates, with where each goes instead |
| [skills/migrations/](skills/migrations/SKILL.md) | Schema-migration safety for Postgres under Flyway and Liquibase, and ClickHouse: write-blocking locks, partitioned-table indexes, `NOT VALID` then `VALIDATE`, `lock_timeout`, batched backfills, fail-closed hand-run steps, expand → contract |
| [skills/cqrs/](skills/cqrs/SKILL.md) | When to split write side (Repository + UseCase) from read side (Query); port naming, read-model shape, projections as read paths |
| [skills/aggregates/](skills/aggregates/SKILL.md) | The write side: the aggregate as consistency boundary, a repository that loads and saves it whole, storage (rows, streams, projections) kept in the adapter — with or without event sourcing |
| [skills/event-sourcing/](skills/event-sourcing/SKILL.md) | Aggregates stored as events: the aggregate folds its own events, the adapter reads and appends them, deterministic folds, immutable events |
| [skills/api-conventions/](skills/api-conventions/SKILL.md) | HTTP/REST boundary rules — controller shape, URL design, request/response modeling, status codes, validation ownership |
| [skills/testing/](skills/testing/SKILL.md) | Test structure, naming, fakes, coverage strategy, and the FLFI·TPP·Contradiction + mutation-question test-design procedure |
| [skills/mutation-check/](skills/mutation-check/SKILL.md) | Per-test kill matrix for a finished change: PIT through a Gradle init script plus hand-written source mutants, merged; reports redundant tests, untested lines and tests that guard nothing |
| [skills/ui-testing/](skills/ui-testing/SKILL.md) | React component/hook test conventions (naming, query priority, render, mocking) |
| [skills/android-testing/](skills/android-testing/SKILL.md) | General Android test conventions (JVM vs instrumented source set, Robolectric caveats) |
| [skills/android-ui-testing/](skills/android-ui-testing/SKILL.md) | Compose UI test conventions (robot pattern, test tags, Voyager patterns, Robolectric limits) |
| [skills/kotlin-conventions/](skills/kotlin-conventions/SKILL.md) | Kotlin style and idiom conventions |
| [skills/legacy-code/](skills/legacy-code/SKILL.md) | Working with untested/tangled/legacy code (Feathers) — characterization tests, seams, migrations |
| [skills/adr/](skills/adr/SKILL.md) | Architecture Decision Record creation |
| **Evals — testing the pipeline** | |
| [evals/README.md](evals/README.md) | Eval corpus + **testing strategy** — every fixture is a `test.json` (given/when/then) run by one engine; the confidence pyramid (unit → integration → acceptance/choreography), non-determinism and drift |
| [evals/evals](evals/evals) → [run_fixture.py](evals/run_fixture.py) | **The eval engine.** `./evals/evals --test <fixture>` runs one fixture (the agent-TDD red/green loop); `--list` lists all. `when.do` (agent/command/build) → handler; `then.grader` → a pure grade_* function |
| [evals/run_all.sh](evals/run_all.sh) | Suite runner — structural + reviewers (fingerprint-cached) + the other kinds via the engine; heavy kinds (developer/pipeline/orchestration) opt-in |
| [evals/eval_grade.py](evals/eval_grade.py) | The reviewer `verdict` grader (`grade_agent`) + the fingerprint cache (caching + diff-scoping), keyed on `test.json` |
| [evals/check_routing.py](evals/check_routing.py) | Deterministic grader for the `/run-reviewers` routing test |
| [evals/check_plan.py](evals/check_plan.py) | Deterministic grader for the **architect** agent — grades the plan *artifact* it writes (plan exists, writes no code, step ordering, must-mention), not a stdout verdict |
| [evals/check_build.py](evals/check_build.py) | Deterministic grader for the **developer** agent (integration layer) — parses JUnit XML after an independent `./gradlew test`: build green, tests actually ran, zero failures, required test classes present |
| [evals/check_spec.py](evals/check_spec.py) | Deterministic grader for the **`/intent-and-goal`** command — grades the `specification.md` artifact it writes (exists, no code, template sections, ≥ N Gherkin scenarios) |
| [evals/check_acceptance.py](evals/check_acceptance.py) | Deterministic grader for the **full pipeline** (acceptance) — build green + zero reviewer VIOLATIONs across the produced code (WARNING/SUGGESTION non-gating) |
| [evals/verify_acceptance.py](evals/verify_acceptance.py) | The harness's **independent verifier** for acceptance — after the real `/run-pipeline` command runs, *it* runs `./gradlew test` + a fresh reviewer pass and grades (never trusts the command's self-report) |
| [evals/golden-repo/](evals/golden-repo/) | Buildable Kotlin/JUnit5 Gradle skeleton (framework-free core) the developer agent implements into during integration + acceptance evals |
| [evals/golden-repo-spring/](evals/golden-repo-spring/) | Buildable Spring Boot + Spring Data JPA + H2 skeleton (full vertical slice: HTTP + persistence) for the `withdraw-money-spring` developer fixture — builds green on JDK 25 (finding 12) |
| [evals/tests/](evals/tests/) | **Harness self-tests** (stdlib `unittest`, model-free, $0) — routing parser (finding-01), choreography/refusal graders, workspace setup, and a runner wiring scan that asserts every fixture's `when.do`/`then.grader` is registered. Run via `evals/run_tests.sh` |
| [evals/check_choreography.py](evals/check_choreography.py) | Grader for the **choreography** test — asserts the real `/run-pipeline` command's call log (real session + fake workers) follows plan→implement→review→fix→re-review as an ordered subsequence |
| [evals/orchestration/](evals/orchestration/) | Choreography fixture — an approved spec + **fake worker agent definitions** that self-log, for testing the real `/run-pipeline` command's dance (opt-in: `run_all.sh orchestration`) |
| [evals/benchmark/README.md](evals/benchmark/README.md) | **Cost/quality benchmark** — runs the *whole* `/run-pipeline` on one frozen 9-scenario spec and scores the run against oracles the agents cannot see. Answers "what did this change cost, and did quality hold?", which no per-agent fixture can (findings 15, 16) |
| [evals/benchmark/bank-accounts/](evals/benchmark/bank-accounts/specification.md) | The **frozen spec** every arm runs verbatim — includes two deliberate *red-arrival chains* where a scenario is red only because its predecessor shipped without a guard |
| [evals/benchmark/run-arm.sh](evals/benchmark/run-arm.sh) | Materialise one arm; `--score` runs the oracles + scorecard. Refuses to overwrite an existing arm workspace |
| [evals/benchmark/oracle/](evals/benchmark/oracle/oracle.init.gradle.kts) | PIT + JaCoCo applied **out of band** via a Gradle init script, so agents never see a coverage or mutation plugin in the build they read |
| [evals/benchmark/rescore-cost.sh](evals/benchmark/rescore-cost.sh) | Re-derive every arm's cost side from stored transcripts without re-running the oracles (use after changing `extract_run.py`) |
| [evals/scorecard/extract_run.py](evals/scorecard/extract_run.py) | Transcript → normalised scorecard: API calls (keyed on `requestId`), tool calls per call, tokens, cache-read, generated chars by destination, and row-level quality |
| [evals/scorecard/baseline-gym-walls.md](evals/scorecard/baseline-gym-walls.md) | The Android datapoint of record — a real 13-scenario feature, 5h09, the run that started this programme |
| [docs/README.md](docs/README.md) | **Engineering findings (lab notebook)** — 17 measured discoveries: a grader bug that looked like model flakiness, skill-loading cost (~1.8×), the cost model, exhaustive corpora, generative-agent + integration + acceptance testing, orchestration-as-a-command (10), the test.json migration + cache decision (11), the v2 Spring/JPA vertical-slice integration (12), the strict-vs-batch-red TDD experiment (13), the mutation-gate spike (14), the pipeline cost programme (15), the rejected layered pipeline (16), and the developer on Sonnet (17) |
| **Other** | |
| [tools/mutation/](tools/mutation/) | Support scripts for `/mutation-audit` and the benchmark — `classify-survivors.py` (the mandatory junk-vs-real survivor filter), `crap.py` (JaCoCo XML → CRAP), `dry.py` (jscpd JSON → duplication summary) |
| [examples/](examples/) | Per-project `.claude/pipeline.json` templates (`pipeline.typescript.json`, `pipeline.android.json`) — reviewer trigger overrides + agent skill injection |