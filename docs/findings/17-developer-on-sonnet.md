# 17 — The developer runs on Sonnet

**Date:** 2026-12-14 · **Decision:** `agents/developer.md` moves from `model: opus` to `model: sonnet`.

## Change

When the developer starts, the architect and test-designer have already planned the scenario:
it carries out a written, ordered test list, one test class at a time (finding 13). The question
was whether carrying out a plan that specific needs Opus.

## Where the numbers come from

Unlike findings 13–16, these numbers were **not** measured on this repo's benchmark. They come
from a TypeScript port of the same pipeline, with the same agents and the same arm discipline:
the whole `/run-pipeline`, unattended, on a frozen bank-accounts spec, one workspace per arm,
and scoring the agents could not see. The scoring was mutation testing with each surviving
mutant read by hand, CRAP and duplication, the build and tests, red arrival from the plan
files, cost per role at API list price, and reading the code against the spec's rules. Each
round had one arm with the developer on Opus and three on Sonnet, and the developer's `model:`
was the only difference.

Confirming it here is one Sonnet arm on `evals/benchmark/` (`./run-arm.sh developer-sonnet`,
then `--score`), compared with the existing Opus scorecards. That arm has not run yet.

## Effect

**Round 1, 9 scenarios.** Sonnet cost 37% less and matched Opus on every oracle. Two of the
three Sonnet arms lost a movement when two saves of one account raced; the Opus arm did not.
No scenario asked for the race to be handled.

**Round 2.** The spec gained the race as a tenth scenario, with a rule and a settled design
decision. All four arms ran again:

| | Opus | Sonnet (mean of 3) |
|---|---|---|
| Cost per pipeline run | $40.83 | **$20.91 (−49%)** |
| Developer cost | $20.97 | **$5.88 (−72%)** |
| Span | 147 min | 64 min |
| Mutation score | 96.4% | 90.5% (78–98%) |
| Real test gaps, after reading each surviving mutant | 0 | 0 / 0 / 1 |
| Stale save of an account | refused | refused in all three |

## Why

The gap in round 1 was in the spec, not in the developer. Sonnet builds what the spec and the
plan ask for; Opus sometimes adds a guard nobody asked for, and the pipeline cannot rely on
that. A requirement has to be named upstream, whichever model the developer runs on. The
follow-up that would have put the race in the spec — `/intent-and-goal` and the architect
asking about concurrent writes to one aggregate — is a separate change.

## Limits

- One Opus arm per round.
- Two Sonnet arms in round 2 hit the account's spend limit after all ten scenarios were built
  but before their final review, so their cost is understated by about $2–5 each.
- Measured on a TypeScript stack, not on this repo's Kotlin/Spring fixture (above).

## Verdict

Adopted. The developer runs on Sonnet; the architect already does, and the test-designer stays
on Opus.
