## Storage-shaped write port

### Smell

A write-side port speaks the storage instead of the aggregate. Its name or signature carries
**streams, events, rows, snapshots or projection payloads**, so the use case has to
know how the aggregate is stored to use it:

- it rebuilds domain objects itself (folds events, maps rows);
- it builds what gets stored (snapshot rows, projection payloads, events to append);
- it carries the version from load to save (`expectedVersion`) instead of leaving it on the
  aggregate;
- it calls two or three write ports in the right order for one change.

The domain and application layers now depend on a storage decision. Changing the storage —
rows to events, one projection to two — rewrites the use case, and every test of it has to
seed storage shapes instead of aggregates. Event sourcing does not cause this, and does not
excuse it: the same leak happens with plain tables.

### Trigger

You read a use case and find a fold or a row mapper in it; or a port named
`*StreamRepository`, `*EventStore`, `*RowWriter`, `*SnapshotWriter`; or a method like
`append(streamId, events)` or `save(entity, row)` on the write side.

### Refactoring

1. Name the aggregate the use case is really deciding about (`Incident`). If the domain has no
   such type — only events or rows — introduce it, with its behavior as methods.
2. Declare a port named after the aggregate (`IncidentRepository`) with aggregate-shaped
   methods: `findById(reference): Incident`, `save(incident)`.
3. If the aggregate is stored as events, move the fold into it: `Incident.rebuiltFrom(events)`
   applies each event through the aggregate's own `apply`. Move the loaded version onto the
   aggregate too: it is the number of events it was folded from.
4. Move into its adapter, in this order: reading the stream or mapping the rows (load),
   writing the new events or rows only if the aggregate is still at its loaded version (save),
   mapping a lost race to a domain failure, and the refresh of any snapshot or projection
   written alongside.
5. Rewrite the use case as load → call the aggregate → save. Delete the old storage ports.
6. Replace the storage-shaped fake with a fake repository that stores aggregates.

### Structure after refactoring

- **Domain:** the aggregate, and if it is event-sourced its events and the fold over them — no
  rows or payloads.
- **Port:** `<Aggregate>Repository` — loads and saves aggregates; one save is one transaction.
- **Adapter:** owns reading and appending events (or mapping rows) and projection refresh.
- **Read side:** projections read through `*Query` ports, never by the write path.

### Tests

- The use case's tests seed aggregates through the fake repository and assert on aggregates
  and outcomes — no event lists.
- The port's contract test (fake + real adapter) pins: save-then-load round-trips the
  aggregate; whatever is written alongside (projection rows) matches the saved aggregate;
  saving an aggregate that another save changed since it was loaded fails with the domain
  failure, and so does saving the same object twice.

### Example

**Kotlin — incidents, event-sourced**

Before — the use case drove the stream:

```kotlin
interface IncidentStreamRepository {
    fun streamOf(reference: IncidentReference): IncidentStream   // streamId + events
    fun write(change: StreamWrite)                               // events + snapshot row + staff row
}

val stream = streams.streamOf(reference)
val incident = Incident.fold(stream.events)
incident.close(reason, now)
streams.write(
    StreamWrite(
        reference = incident.reference,
        events = incident.newEvents,
        snapshot = incident.toSnapshotRow(),
        staffRow = incident.toStaffRow(),
    ),
)
```

After — the use case speaks incidents:

```kotlin
interface IncidentRepository {
    fun findById(reference: IncidentReference): Incident
    fun save(incident: Incident)
}

val incident = incidents.findById(reference)
incident.close(reason, now)
incidents.save(incident)
```
