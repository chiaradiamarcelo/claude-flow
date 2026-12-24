---
name: event-sourcing
description: Event sourcing — events as the source of truth, streams, rebuilding aggregates by folding events, appending events, deterministic folds and immutable events. Invoke when planning or reviewing anything that stores an aggregate as events, appends to a stream or folds events into state. Read `aggregates` first; every rule there holds here.
allowed-tools: Read, Glob, Grep
---

# Event sourcing

Event sourcing changes **how the aggregate is stored**, not what the domain looks like. The
`claude-flow:aggregates` skill still holds in full: the use case loads one aggregate,
calls its method and saves it, and the port speaks the aggregate. The events and the stream
are behind the repository.

Events are the truth; the aggregate folds them:

```
use case -> IncidentRepository.findById(reference)
              adapter: read the stream
              -> Incident.rebuiltFrom(events)
         -> incident.close(...)              (domain decides)
         -> IncidentRepository.save(incident)
              adapter: append the new events
```

## Storing the aggregate as events

1. **Events are the only source of truth.** State is what folding the stream's events gives.
   A column that disagrees with the fold is wrong by definition, and nothing reads it to decide.
2. **A stream is one aggregate's history**, identified by the aggregate's domain identity (the
   incident reference). The stream row carries what the store needs — its position, the keys
   of its unique indexes — and nothing the domain reads. Those columns are the store's index,
   not a projection: the adapter writes them in the same transaction as the events, from the
   aggregate it is saving, so they cannot drift; the aggregate loaded through them is still
   folded from its events, and the fold decides.
3. **The aggregate rebuilds itself; the adapter reads the stream.** Events are domain types,
   and what an event does to the aggregate is domain logic: `Incident.rebuiltFrom(events)`
   folds them through the aggregate's own private `apply`. The aggregate is itself a fold of
   events, like a projection, but a special one: built fresh from its own stream on every
   load, and the only fold allowed to decide. A fold belongs to what it builds, so it lives in
   the aggregate, not the adapter. The repository reads the stream in
   order, turns stored rows into domain events and hands them over. The use case receives
   `Incident`, never `List<IncidentEvent>`.
4. **Rebuilding is not deciding.** Rebuilding applies facts that already happened, so it runs
   no business rules. A new aggregate comes from a behavior method (`Incident.open(...)`) that
   records its first event. An event that cannot follow the current state (`IncidentClosed`
   before `IncidentOpened`) is corrupt history: rebuilding throws, never skips it.
5. **The aggregate records, the adapter appends.** A behavior method records the events it
   decided and applies them to itself. On `save` the repository reads the new events and
   appends them, with whatever is written alongside, **in one transaction**.
6. **The aggregate knows where it stands in its stream.** Its version is the number of events
   it was folded from: `rebuiltFrom(events)` sets it, as a projection keeps its checkpoint. On
   `save` the repository appends the new events at the positions after that version; a unique
   `(stream_id, position)` index (or a compare-and-set on the stream row) rejects the append if
   another request appended first, or if the same object is saved again, and the adapter turns
   that into a domain failure. The general rule is in `claude-flow:aggregates`.
7. **The fold is deterministic.** The same events give the same aggregate, today and in a year.
   Anything the fold depends on besides the events (a rules registry, thresholds) is
   versioned, the event records which version applied, and old versions are never removed
   while a stream can be re-folded.
8. **Events are facts in domain language, past tense** (`IncidentOpened`, `IncidentClosed`),
   carrying what the domain decided — not a row diff (`StatusColumnUpdated`).
9. **Events are immutable.** Fixing history means appending a correcting event — never
   `UPDATE` on an event. When an event's shape changes, the adapter upcasts the stored shape
   to the current one before the aggregate sees it, so the aggregate knows only the current
   shape of each event.

## Projections

Event sourcing fits well with CQRS: events are a natural source for read models. The rules
for projections are in `claude-flow:cqrs`.

## Smells — flag on sight

- A use case that folds events or appends events.
- A fold that reads the current time, configuration or another table.
- A repository adapter that applies events to the aggregate's fields itself instead of
  handing them to the aggregate.
- An aggregate that handles old shapes of its events (upcasting inside `apply`).
- An append whose positions come from the stream at write time (`max(position) + 1`) instead
  of from the version the aggregate was loaded at.

## Cross-references

- `claude-flow:aggregates` — read first; the repository and aggregate rules.
- `claude-flow:cqrs` — projections and read models, when reads are split from writes.
