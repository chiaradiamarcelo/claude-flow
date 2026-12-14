---
name: configuration
description: Use whenever writing or reviewing code or deploy config that makes one customer, account, user or domain behave differently from the rest — an `if (account.id == …)`, a constant list of account IDs or emails, an env var or property holding a list of users, a feature gated on the user's email domain or an `isStaff`-style check. Defines what belongs in deploy configuration and what is account data, via a single test.
allowed-tools: Read, Glob, Grep
---

# Configuration

Deploy configuration — env vars, `application.yml` / `application.properties`, k8s overlays,
compose files, Gradle `buildConfigField`s, constants in code — describes **how a deployment is
wired**: which database, which queue, which region this pod serves, how many workers. Account
data — settings, flags, attributes stored with the account — describes **how one customer is
served**. The two have different owners, different lifecycles and different audiences, and
putting the second into the first is the mistake this skill exists to stop.

## The test

Before adding a value to an env var, a property, a config file or a constant, ask:

> **Would this value be different for two customers — or two users — on the same deployment?**
>
> **Yes** → it is account data. It belongs where accounts live, not in a deploy artifact.
> **No — it changes per environment** (prod, staging, local, region) **or not at all** → it is
> configuration. An env var, a property or a constant is the right home.

## Why it matters

A per-customer value in a deploy artifact fails in the same ways every time:

- **It becomes a second source of truth.** When the account also has a setting for the same
  concept, the two drift, and whichever the code happens to read last wins. Nobody notices,
  because the setting the product, support and the dashboard show still looks right.
- **It is invisible.** No one outside the repo can see that account 123 is special, so no one
  can tell a customer why it behaves differently.
- **It needs a deploy to change** (or, on mobile, an app release), so it is never cleaned up.
  Lists outlive the customers in them by years; most entries end up being cancelled accounts.
- **It gets copied.** Two services that need the same rule get two hand-edited copies, which
  drift from each other too.
- **It puts personal data in git.** An email address committed to source lives in the history
  forever.

## The four forms

All four are the same defect. Review them the same way.

1. **Inline branch** — the identifier is in the condition itself:
   ```kotlin
   if (account.id == 48213L) { … }
   when (user.id) { 9077L -> return true }
   if (domain in setOf("acme.com", "globex.com")) { … }
   ```
2. **Constant list in code** — the identifiers are named, but still shipped with the build:
   ```kotlin
   private val INTERNAL_ACCOUNTS = listOf(InternalAccount(userId = 70412, adminEmail = "jane@acme.io"), …)
   ```
3. **List in env or deploy config** — the identifiers live outside the code but are still
   deployed with it:
   ```kotlin
   @Value("\${render.us-only-accounts:}") private val usOnlyAccounts: List<Long>
   ```
   ```yaml
   # application-prod.yml
   render:
     us-only-accounts: ${US_ONLY_RENDERING_FOR_USERS:}
   ```
   ```env
   # k8s/overlays/prod/vars.env
   US_ONLY_RENDERING_FOR_USERS=31337,40210,52977,…
   ```
   On Android the same list ships inside the app:
   `buildConfigField("String", "BETA_USER_IDS", "\"31337,40210\"")`.
4. **Identity gate** — who gets a feature is decided by pattern-matching who the user is,
   instead of by a flag or entitlement targeted at their account:
   ```kotlin
   if (user.email.endsWith("@acme.io")) showBetaPanel()
   val audience = if (isStaffEmail(email)) Audience.INTERNAL else Audience.ROLLOUT
   ```
   Wrapping the match in a shared helper does not change what it is; it spreads it to every
   caller. "Staff see it first" is a rollout, and rollouts are what feature flags are for —
   a flag can be granted to one partner, revoked from one employee, or opened to everyone
   without a deploy. A domain match can do none of those.

Moving form 1 or 2 into form 3 is not a fix. It only moves the list somewhere the code reviewer
cannot see it.

## Rules

- **[VIOLATION]** Per-account behaviour that **shadows an existing account setting or flag** —
  an inline branch, list, property or env var that overrides, forces or duplicates a value the
  account already stores (a region, a plan capability, a feature toggle). Read the setting
  instead. Two sources of truth for one decision is the case that silently misroutes customers.
- **[VIOLATION]** A **personal email address** (a person's, not a role address like
  `support@`) in non-test source or deploy config.
- **[WARNING]** **New per-account behaviour keyed on identifiers** in any of the three forms,
  where no setting exists yet. The fix is to add one (see *Where it goes instead*). If the PR
  ships the hardcoded form anyway, it needs a follow-up ticket to move it, linked in the PR.
- **[WARNING]** A **new identity gate** — a feature, screen or behaviour enabled by matching
  the user's email, email domain or a staff/internal check derived from it, including a new
  caller of an existing helper that does so. The fix is a feature flag or entitlement.
- **[WARNING]** A **new entry in an existing per-account list** — extending a known-bad list.
  The list is legacy; growing it is new debt.
- **[SUGGESTION]** A change that **touches a legacy per-account list or branch** without adding
  to it (reads it, removes entries, moves it). Ask for, or link, a ticket to retire it.

### Where it goes instead

Take the first that fits:

1. **A setting for this concept already exists** → read it. If some accounts need a value the
   product does not allow for their plan, that is a product decision to raise, not a list to
   keep. Encode the decision in the setting (a data migration that sets it for those accounts
   is fine — that is account data in the account store).
2. **It is a product capability some accounts have and others don't** → add an account setting
   or attribute, and a data migration that sets it for the accounts that need it.
3. **It is a rollout, experiment, beta or temporary toggle** — including "staff see it
   first" → a feature flag targeted by account.
4. **It classifies accounts** (internal, test, partner, abusive) for reporting, billing or
   cleanup → an attribute on the account, or a table, not a list in code. Gating a feature on
   that attribute is still a flag's job.
5. **It is the input of a one-off script** → pass the identifiers as an argument or input file.
   Don't commit them.

### Not this rule

- **Tests, fixtures, seeds, contract tests** — a test needs concrete identifiers.
- **Values that apply to every account** — a threshold, a default, a limit.
- **Role addresses in copy** — `support@acme.io` in an error message is not a gate.
- **Data migrations** (a Flyway or Liquibase script) that set a setting for specific
  accounts — that is the fix, not the defect.
- **Per-environment values** — a region a pod serves, a URL, a pool size, a Spring profile.

## Spotting it

These are the shapes to search for, in writing and in review:

- An identifier field compared to a literal: `userId`, `user.id`, `accountId`, `customerId`,
  `companyId`, `domain`, `email` with `==`, `!=`, `===`, `when` branches, `equals(…)`.
- `in`, `contains(…)`, `any { … }` over a literal `listOf`/`setOf`/`mapOf` of IDs, emails or
  domains.
- An env var or property read as a list and used as a membership test: `System.getenv("X")
  ?.split(",")`, `@Value("\${…}") … List<…>`, a `@ConfigurationProperties` field typed
  `List<Long>`/`Set<String>` of accounts, a `BuildConfig` string split into IDs.
- An email or domain matched in a condition: `.endsWith("@…")`, `.contains("@…")`, a `Regex` on
  an email, and helpers named like `isStaffEmail`, `isInternalUser`, `isEmployee` — plus their
  callers.
- Env and property names ending in `_USERS`, `_USER_IDS`, `_ACCOUNTS`, `_CUSTOMERS`,
  `_DOMAINS`, `_EMAILS`, `_IDS` (or `-users`, `-accounts`, `-ids` in YAML keys), or containing
  `FOR_USERS`, `ALLOWED_`, `DISABLED_`, `IGNORED_`.
- Comma-separated numeric IDs or email addresses as values in `.env`, `application*.yml`,
  `application*.properties`, compose or k8s files, or a `buildConfigField`.
