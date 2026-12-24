# monitoring-service

Checks customers' sites on a schedule and alerts the account when a site stops answering.

## Glossary
- **Account** — a paying customer. Owns one or more sites.
- **Site** — a host an account has verified, e.g. `shop.example.com`. Belongs to exactly one account.
- **Check** — one request to a site's health URL, recorded as up or down.
- **Check interval** — how long a site may go unchecked before it is checked again.

## Invariants
- An account only ever sees and changes its own sites.
- Today every site is checked on the account-wide `defaultCheckIntervalMinutes` (default 5).
