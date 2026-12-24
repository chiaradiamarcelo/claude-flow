---
name: aggregates
description: The write side of CQRS — aggregates, their consistency boundary, and the repository that loads and saves them whole. Invoke when planning or reviewing a write-side port, a use case that changes state, or an adapter that persists domain objects; and whenever a port, use case or domain type mentions how something is stored (rows, streams, snapshots, projection payloads). Applies with or without event sourcing.
allowed-tools: Read, Glob, Grep
---

# Aggregates and their repository

The write side of a system answers one question: **may this change happen, and what does it
change?** The aggregate answers it. The repository makes the aggregate available and keeps it.
Nothing else is on the write path.

```
  request ──► use case ──► repository.findById ──► incident.close(...) ──► repository.save
                                                            │
                                           the only place a business rule runs
```

How the aggregate is stored — tables, rows, an event stream, a snapshot, the
projections refreshed beside it — is **the adapter's business**. None of it reaches the use case,
the port or the domain.

## The aggregate

- **It is the consistency boundary.** Everything that must be true *together* after a change
  lives in one aggregate, and one change loads, changes and saves one aggregate.
- **Its invariants shape it, not the schema.** What goes inside is what must be consistent
  together, not what sits in one table or hangs off a foreign key. It may still match the
  tables, but because its invariants put it there, not the schema.
- **It is small.** It holds only what its invariants need together. If loading it whole is too
  slow, the boundary is wrong: split it, do not load it in parts.
- **It decides.** Its behavior lives in its own methods (`incident.close(reason, at)`,
  `order.addLine(...)`). They check invariants and either refuse or change state. A use case
  that reads fields, branches on them and writes fields back is doing the aggregate's job — an
  anemic domain model; the refactor catalog's *Anemic domain model to rich model* entry has the
  steps.
- **It knows nothing about storage.** No `rowId` or `streamId` used for anything but
  identity, no `isDirty`, no `toRow()`, no `pendingEvents` that the caller must remember to
  flush. If an event-sourced aggregate records new events, the *repository* reads them when
  it saves. The use case never sees them. The one storage fact it does carry is the version it
  was loaded at (see optimistic locking below), and only the repository reads it.
- **Its identity is a domain identity** (the incident's reference, the order number), not a
  database surrogate key the domain had to learn.

## The repository port

A repository has two methods: one that retrieves an aggregate by its identity, and one that
saves it.

| Port shape | Verdict |
|---|---|
| `findById(reference): Incident`, `save(incident)` | ✅ speaks the aggregate |
| `streamOf(reference)`, `appendEvents(streamId, events)` | ❌ speaks the storage |
| `save(incident, snapshotRow, staffRow)`, `writeProjections(...)` | ❌ the caller builds what the adapter stores |
| `updateStatus(reference, status)` | ❌ a partial update moves the rule to the caller |

Rules:

1. **Name the port after the aggregate**, never after the storage: `IncidentRepository`, not
   `IncidentStreamRepository`, `IncidentRowStore` or `IncidentEventLog`. If the storage
   changed tomorrow (rows → events, Postgres → anything), the port's name and signature would
   not change. That is the test.
2. **Load and save whole aggregates.** `findById` returns one aggregate; `save` takes one.
   No lazy loading: an aggregate missing part of itself cannot check its invariants. No
   partial updates (`updateStatus(id, status)`) — that moves the rule to the caller.
3. **Whatever is written alongside is the adapter's job.** A snapshot row, an outbox message,
   the projections refreshed in the same transaction: the adapter derives them from the
   aggregate it was given. The use case does not build them and the port does not mention
   them. (See the `claude-flow:cqrs` skill for projections.)
4. **One save is one transaction.** Everything the save writes commits or rolls back
   together; the port promises that, so the use case never opens a transaction itself.
5. **With optimistic locking, the aggregate carries the version it was loaded at and the save
   checks it.** Between a load and its save, another request may have changed the same
   aggregate. The aggregate keeps the version it was loaded at; it is not part of its behavior,
   and nothing but the repository reads it. On `save` the repository writes only if the stored
   aggregate is still at that version (a version column in the `UPDATE`'s `WHERE`, or the next
   positions in an event stream), and turns a lost race into a domain failure the use case
   understands (`IncidentChangedConcurrently`). The same check stops a second save of the same
   object: the store has moved past the version it was loaded at. The version lives on the
   aggregate rather than in a map inside the adapter, so any instance of the repository can
   save it and nothing is hidden.

## The use case

Orchestration only: load the aggregate, call its method, save it, report the outcome.

```kotlin
// ✅
val incident = incidents.findById(reference)
incident.close(reason, now)               // domain decides
incidents.save(incident)                  // adapter stores

// ❌ — the use case knows the storage
val stream = streams.streamOf(reference)
val incident = Incident.rebuiltFrom(stream.events)        // the use case rebuilds it
val closed = incident.closeEvents(reason, now)
streams.append(stream.id, closed)                         // appending is storage
snapshots.write(incident.toSnapshotRow())                 // projections are storage
```

## Smells — flag on sight

- A port, use case or domain type whose name or signature contains **stream, event log, row,
  record, table, snapshot, projection, payload** — other than
  a domain concept that genuinely carries that word.
- A use case that **rebuilds** domain objects (folds events, maps rows) or **builds** what is
  stored (rows, payloads, projection entries).
- A domain object with storage-only fields (`persisted`, `dirty`) or methods
  (`toRow`, `fromRecord`, `toPersistence`).
- An aggregate with a child collection only because of a foreign key, or one that loads parts
  of itself lazily (proxies, a getter that queries).
- A repository with methods beyond `findById` and `save` — lists and filters are reads and
  belong to a `*Query` (see `claude-flow:cqrs`).
- A use case that reads, passes or sets the aggregate's version; a port that takes an
  `expectedVersion`.
- A save that does not check the loaded version (an `UPDATE` without it in the `WHERE`, an
  append that computes the next position at write time), so the last writer silently wins.
- Two write ports for one aggregate (`IncidentStreamRepository` + `IncidentSnapshotWriter`)
  that the use case must call in the right order.

The fix is always the same move: **push the storage concept behind the port, and let the port
speak the aggregate.** The refactor catalog's *Storage-shaped write port* entry has the steps.

## Cross-references

- `claude-flow:cqrs` — the split this skill is one half of; the read side (`*Query`, read
  models) lives there.
- `claude-flow:event-sourcing` — the same rules when the aggregate is stored as events.
- `claude-flow:clean-architecture` — layers and the repository adapter conventions.
