---
name: migrations
description: Schema-migration safety rules for Postgres (Flyway SQL and Kotlin/Java migrations, Liquibase changesets) and ClickHouse — locks that block writes on live tables, CREATE INDEX without CONCURRENTLY, partitioned-table indexes, NOT VALID constraints, table rewrites, lock_timeout, unbatched backfills, ClickHouse mutations and TTL materialization, and migrations whose safety depends on a hand-run step they do not check. Invoke when writing or reviewing any migration, or any SQL that changes a production schema.
allowed-tools: Read, Glob, Grep
---

# Migrations

A migration runs once, against production, inside a deploy. What a test database proves
about it — Testcontainers included — is that the SQL parses: test tables are empty, so a
statement that blocks writes for ten minutes in production finishes in milliseconds in CI.
These rules exist to catch the cost that only production data reveals, by reading the
statement.

Every rule carries its severity: **[VIOLATION]** must be fixed, **[WARNING]** should be fixed
but does not block. A reviewer takes severities from here and never re-grades them.

Out of scope: whether the schema is a good design, naming, JPA entities, and the deploy
pipeline itself.

## 0. The project hook — read it first

The rules are repo-neutral. The repo's facts are declared in a `## Migrations` section of
its `CLAUDE.md` or `AGENTS.md` (root, and the module's own if it has one). Read it before
writing or reviewing. It declares:

| Key | Example |
|---|---|
| **Runner** — the tool, and how it uses transactions | Flyway 10: each versioned migration in its own transaction; a script whose statements are all non-transactional runs without one; `mixed=false` |
| **Timeouts** — `lock_timeout` / `statement_timeout` the runner or role sets | role `statement_timeout = 10min`, no `lock_timeout` |
| **Hot tables** — tables a write outage hurts (checkout, ingestion) | `orders` (16 hash partitions), `invoices` |
| **Small tables** — tables known to stay small enough to lock | `currencies`, `feature_flags` |
| **Engines / locations** — which location runs against which database | `db/migration` → Postgres 16; `db/clickhouse` → ClickHouse |
| **Runbooks** — where hand-run migration steps are documented | `docs/runbooks/` |

Where the section is missing, assume the runner **wraps** each migration in one transaction
(Flyway and Liquibase both do on Postgres), no `lock_timeout` is set, and **every existing
table is hot** — and say so once.

**How the common runners use transactions.**
- **Flyway SQL migration** — one transaction per file. A file whose statements are all
  non-transactional (`CREATE INDEX CONCURRENTLY`, `VACUUM`, …) runs without one; a file that
  mixes both fails unless `mixed=true`, in which case the transactional statements run
  without a transaction too. A script config file (`V…sql.conf`) with
  `executeInTransaction=false` turns the transaction off for that file.
- **Flyway Kotlin/Java migration** (`BaseJavaMigration`) — one transaction per class unless
  `canExecuteInTransaction()` returns `false`, in which case each statement autocommits.
- **Liquibase** — one transaction per changeset unless `runInTransaction="false"`.

**What counts as "existing".** A table created earlier in the same migration, or in
another migration of the same change, holds no production rows yet; locking it is free.
Every other table is existing. A table declared **small** in the hook is exempt from §1–§3.

## 1. Locks that block writes on an existing table

A statement that holds a lock blocking `INSERT`/`UPDATE`/`DELETE` for as long as it scans
or rewrites the table is a write outage of that length in production.

- **[VIOLATION]** `CREATE INDEX` (or `CREATE UNIQUE INDEX`) without `CONCURRENTLY` on an
  existing table. It holds a `SHARE` lock — reads continue, writes wait — for the whole
  build. Use `CREATE INDEX CONCURRENTLY`.
- **[VIOLATION]** `ALTER TABLE … ADD CONSTRAINT … UNIQUE` / `PRIMARY KEY` on an existing
  table — it builds the index under `ACCESS EXCLUSIVE`. Build it with
  `CREATE UNIQUE INDEX CONCURRENTLY`, then `ADD CONSTRAINT … USING INDEX`.
- **[VIOLATION]** `ADD CONSTRAINT … FOREIGN KEY` or `… CHECK` without `NOT VALID` on an
  existing table — the validation scan runs under the lock (for an FK, on **both** tables).
  Add it `NOT VALID`, then `VALIDATE CONSTRAINT` in a **later transaction**, which takes only
  `SHARE UPDATE EXCLUSIVE`. Under a wrapping runner that means a later migration (file,
  class or changeset).
- **[VIOLATION]** `VALIDATE CONSTRAINT` in the same transaction as the
  `ADD CONSTRAINT … NOT VALID` it validates. Postgres holds every lock until the transaction
  ends, so the validation scan still runs under the `ADD`'s lock (`ACCESS EXCLUSIVE` for a
  `CHECK`, `SHARE ROW EXCLUSIVE` on both tables for an FK). This is the same write outage as
  leaving out `NOT VALID`. Under a wrapping runner, two statements in one migration share
  one transaction.
- **[VIOLATION]** `ALTER COLUMN … SET NOT NULL` on an existing table with no validated
  `CHECK (col IS NOT NULL)` already present — a full scan under `ACCESS EXCLUSIVE`. Add the
  check `NOT VALID`, validate it in a later transaction, then `SET NOT NULL` (Postgres 12+
  skips the scan), then drop the check.
- **[VIOLATION]** A statement that rewrites the table under `ACCESS EXCLUSIVE`:
  `ALTER COLUMN … TYPE` to a type that is not binary-coercible (widening `varchar(n)` or
  `varchar` → `text` is fine; `int` → `bigint`, `text` → `jsonb` are not); `ADD COLUMN` with
  a **volatile** default (`gen_random_uuid()`, `clock_timestamp()`, `random()` — `now()` is
  stable and fine); `VACUUM FULL`, `CLUSTER`, `ALTER TABLE … SET TABLESPACE`.
- **[WARNING]** `DROP INDEX` without `CONCURRENTLY` on an existing table — brief, but it
  queues behind running queries and everything queues behind it (see §4).
- **[WARNING]** `REFRESH MATERIALIZED VIEW` without `CONCURRENTLY` on a view that is read in
  production.

## 2. Partitioned tables

A statement on a partitioned parent runs on **every partition, in one statement**, under
one lock set. A partitioned table is identified by `PARTITION BY` in the migration that
created it, `PARTITION OF` in its partitions, or the hook.

- **[VIOLATION]** `CREATE INDEX` on a partitioned parent. `CONCURRENTLY` is not allowed on a
  partitioned parent, so a plain one builds every partition while holding writes on all of
  them. The only non-blocking route is three steps:
  1. `CREATE INDEX CONCURRENTLY` on each partition;
  2. `CREATE INDEX … ON ONLY <parent>` (instant; the parent index starts invalid);
  3. `ALTER INDEX <parent_index> ATTACH PARTITION <partition_index>` for each partition
     (the parent index turns valid when the last one attaches).
- **[VIOLATION]** Treating `IF NOT EXISTS` as what makes a pre-built index safe. Postgres
  takes the table lock **before** it compares the index name, and on a partitioned parent
  that is the lock on every partition — so the statement still queues behind and blocks
  writes even when the index exists. Check the catalog first (§5) and skip the statement.

## 3. Data changes inside a migration

- **[VIOLATION]** An `UPDATE` or `DELETE` that touches every row (or an unbounded `WHERE`)
  of an existing table in one statement or one transaction. It holds row locks on every
  row it touches until commit, writes the whole table to WAL at once, and cannot be
  stopped part-way without losing all of it. Backfill in bounded batches, each in its own
  transaction — or move the backfill out of the migration into a job.
- **[WARNING]** A backfill that runs in the same transaction as a schema change on the same
  table — the schema change's lock is held for the backfill's duration.

## 4. Lock waits and timeouts

Any `ACCESS EXCLUSIVE` request — even one that would finish instantly — waits for every
running query on the table, and every query that arrives after it waits for **it**. A
migration stuck behind one long `SELECT` stops all traffic to the table.

- **[VIOLATION]** A statement that takes `ACCESS EXCLUSIVE` or `SHARE` on an existing table
  with no `lock_timeout` in force — set by the migration (`SET LOCAL lock_timeout = '5s'`
  inside its transaction, or `SET lock_timeout` on the session before it) or declared by the
  hook. Seconds, not minutes.
- **[VIOLATION]** Relying on `statement_timeout` to bound a write-blocking statement.
  `statement_timeout` bounds how long the lock is **held**: a ten-minute timeout is a
  ten-minute write outage that then rolls back and leaves the migration unapplied.
  `lock_timeout` bounds only the wait; neither makes a long build safe — §1–§2 do.
- **[VIOLATION]** `CREATE INDEX CONCURRENTLY` (or any `… CONCURRENTLY`) inside a
  transaction: the runner's (a Flyway Kotlin/Java migration that does not override
  `canExecuteInTransaction()`, a Liquibase changeset without `runInTransaction="false"`, a
  Flyway SQL file with `mixed=true` or `executeInTransaction=true`), an explicit `BEGIN`, or
  a **multi-statement string** sent in one JDBC call — Postgres runs a multi-statement
  simple query as one implicit transaction. It must be the only statement in its call and
  run outside any transaction.
- **[WARNING]** A `CONCURRENTLY` build with no handling of the invalid index a failed build
  leaves behind — check `pg_index.indisvalid` and drop/rebuild an invalid one, since
  `IF NOT EXISTS` will happily skip an invalid index forever.

## 5. Hand-run steps must fail closed

Some changes cannot be made safely by the runner (§2's partitioned index is the common
one), so the work is done by hand before deploy and the migration only records it. That is
acceptable **only if the migration refuses to do the dangerous version itself.**

- **[VIOLATION]** A migration whose safety depends on a step done by hand — a runbook in its
  comments, in the PR, or in a doc — and which, when the step was skipped, goes ahead and
  runs the blocking statement anyway. `IF NOT EXISTS` after a runbook comment is exactly
  this. The migration must **check the step's result** and **throw** with a pointer to the
  runbook when it is missing — a Kotlin/Java migration, or a SQL `DO` block that `RAISE`s:
  ```sql
  SELECT i.indisvalid
  FROM pg_index i
  WHERE i.indexrelid = to_regclass('public.idx_orders_customer_created');
  ```
  No row, or `indisvalid = false` → throw. A guard may instead build inline when the table
  is provably small, so empty dev and test databases still migrate, and throw otherwise.
  Prove it by counting with a limit, which reads at most threshold + 1 rows:
  ```sql
  SELECT count(*) AS n FROM (SELECT 1 FROM orders LIMIT 10001) s;  -- n > 10000 → throw
  ```
  A blocking statement reachable only past such a guard is not a §1–§2 finding.
- **[VIOLATION]** A guard that judges the table's size from planner statistics
  (`pg_class.reltuples`, `pg_stat_*.n_live_tup`). They are not a count. `reltuples` is -1 on
  a table never vacuumed or analyzed (0 before Postgres 14), which every threshold accepts.
  That is the state after a `pg_dump` restore, after `pg_upgrade` before Postgres 18, and on
  a partition autovacuum hasn't reached yet. So the blocking statement stays reachable on a
  full table. Report it at the blocking statement as §5.
- **[WARNING]** A hand-run step with no runbook the migration names (file path or link), so
  the operator who hits the throw has nowhere to go.

## 6. Compatibility with the code already running

A migration deploys before or after the application, never atomically with it. With
Spring Boot's Flyway or Liquibase auto-configuration, the migration runs when the **new**
version starts, while instances of the old version are still serving.

- **[VIOLATION]** Dropping or renaming a column or table that the currently deployed code
  still reads or writes (grep the repo for the name: SQL strings, `@Table` / `@Column`,
  repository queries). Expand → migrate code → contract: add the new shape, ship code that
  uses it, drop the old shape in a later change.
- **[WARNING]** Adding a `NOT NULL` column without a default to a table that deployed code
  inserts into — every insert fails until the new code ships.

## 7. ClickHouse

A ClickHouse `ALTER` that changes data is a **mutation**: it rewrites every affected part
in the background, competing with merges and inserts for disk and I/O, and it cannot be
rolled back.

- **[VIOLATION]** `ALTER TABLE … UPDATE` / `ALTER TABLE … DELETE` on an existing table
  without a `WHERE` narrowed to specific partitions — it rewrites the whole table. Prefer
  `ALTER TABLE … DROP PARTITION` for whole partitions, or lightweight `DELETE FROM`.
- **[VIOLATION]** `MODIFY TTL` on an existing table without
  `SETTINGS materialize_ttl_after_modify = 0` — it materializes the TTL across every part
  at once. Defer materialization to a runbook done partition by partition.
- **[VIOLATION]** `MODIFY COLUMN` changing a type, or `MATERIALIZE INDEX` /
  `MATERIALIZE COLUMN` / `MATERIALIZE TTL`, on an existing table — a full rewrite.
- **[WARNING]** `OPTIMIZE TABLE … FINAL` in a migration — a full merge of the table.
- **[WARNING]** A migration that must run on every host of a cluster with no `ON CLUSTER`
  and no step that runs it per host.

`ADD COLUMN` with a default, `ADD INDEX` (data-skipping, unmaterialized) and
`ADD PROJECTION` without `MATERIALIZE` are metadata-only and fine.
