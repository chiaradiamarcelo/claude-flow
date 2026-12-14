## Caller must know the internals → Redesign the interface

### The heuristic

> **If using a function correctly forces you to look inside it and understand how it works, the
> function has to be redesigned.**

What a caller needs to know should be in the signature: its name, its parameter types and its
return type. When correct use also depends on something the signature doesn't say (an alias, a key
format, a column name, a call order, the shape a result is cast to), that hidden knowledge is part of
the contract, but nothing checks it. The function's author can change the internals, every caller
still compiles, and every caller is broken. Nothing goes red until production.

Ask about each function a change adds or calls:

1. **To call this correctly, did I have to read its body?** Count the times you needed an alias, a
   string format, a column or field name, an ordering or a precondition that the types don't state.
2. **If the body changed and the signature didn't, would my call still compile but be wrong?** If
   so, the caller depends on the internals.

Both "yes" → redesign the interface so the hidden knowledge either moves inside the function or
shows up in its types.

### Smell: what it looks like

- **An open query across a module boundary**, the most common case in adapters. Two adapters run
  nearly the same query, so a helper is extracted. It returns an **unfinished query**: a SQL
  fragment with a table alias, a jOOQ `SelectConditionStep`, a JPA `CriteriaQuery` or a Spring
  Data `Specification` that callers still have to complete. Each caller adds its own select list
  and conditions, then reads the result by column names it knows the helper's joins produce:

  ```kotlin
  // InvoiceReadsSql.kt
  fun invoicesOfAccount(): String =
      "FROM invoices i JOIN accounts a ON a.id = i.account_id WHERE i.account_id = :accountId"

  // JdbcInvoiceListQuery.kt: the caller must know the aliases `i` and `a`
  jdbc.sql("SELECT i.reference, a.company_name ${invoicesOfAccount()}")
      .param("accountId", accountId)
      .query { rs, _ -> InvoiceListRow(rs.getString("reference"), rs.getString("company_name")) }
  ```

  The joins and aliases live in one file, the select list and row mapping in each caller, and
  they are joined only by strings.
- **Callers rebuild an internal format.** A function returns a `Map<String, …>` keyed by a string
  it composes internally (`"$region:$tier"`), so callers rebuild the same string to look things
  up. Change the separator, and every lookup quietly returns `null`.
- **The caller casts an untyped result.** A function returns `Any`, `Map<String, Any?>` or a raw
  row, and each caller casts it (`as List<InvoiceRow>`, `row["total"] as Long`) to the shape it
  knows the body produces.
- **Undeclared call order.** `init()` must run before `use()`, or the caller has to pass in an
  object that the function mutates and then read the mutation back.
- **A behaviour switch whose meaning lives in the body.** For example `load(id, true)`, where
  `true` means "skip the cache", and only the body says so.

### Trigger

- Writing a call that needs a second editor tab open on the callee's body.
- A cast, or a hand-built key or column name, at a call site, whose correctness depends on another
  function's body.
- A review that finds duplication and is tempted to fix it by extracting the *shared part of the
  mechanism* (a query fragment, a key format, a base shape) rather than the *shared result*.
  **That moves the duplication behind a leaky interface instead of removing it.**

### Refactoring

1. Decide what callers really need back, in domain terms (listings, a price, a snapshot), and make
   that the return type: `List<InvoiceListing>`, not a SQL fragment; `priceOf(region, tier)`, not
   `Map<String, Long>`.
2. Move the hidden knowledge inside the function: the joins, select list, row mapping and any
   cast; the key format; the init-before-use order. Make it `private` (or `internal`) to the
   module.
3. Turn each caller-specific variation into a **typed parameter** that the function applies
   itself, such as `scope: InvoiceScope`, a sealed type, an enum or a data class of options, so
   callers choose from what the function supports instead of reaching into how it works.
4. If moving the function creates a dependency cycle between packages or modules (the new home
   imports something from a place that imports it back), put the function in its own leaf
   package instead. On the JVM, a cycle between two `object`s or companion objects can also
   hand one of them a `val` that is still `null` while the other initialises, and the compiler
   doesn't catch it.
5. Delete the callers' casts, key builders and row types.

### Structure after refactoring

- Each shared function returns domain values and takes typed narrowing parameters.
- Whatever the body relies on (aliases, formats, ordering) is private to the module.
- A caller can be written from the signature alone, and if the internals change, either the
  callers stay correct or they stop compiling. They are never silently wrong.

### Tests

- Pure refactor: the existing tests (the adapters' contract tests, run against the fake and the
  real implementation) stay green and are the safety net.
- Every typed parameter the function accepts is covered through its public entry point, not
  through a test of the internals.

### Example

An invoice read side in a Spring service. The list adapter and the detail adapter both loaded an
account's invoices joined to the account. A review recommended a shared query, which produced
`invoicesOfAccount(): String`, a `FROM … WHERE` fragment. Each adapter prepended a select list
written against the fragment's aliases and mapped the rows by column name into a row type it
declared itself.

The fix was `invoiceListingsOf(jdbc, accountId, scope)`, in its own package. It returns
`List<InvoiceListing>` and owns the select list, the row mapping and the aliases. The detail
adapter narrows it with `InvoiceScope.Reference(reference)`, and the list adapter with
`InvoiceScope.IssuedBetween(from, to)`.
