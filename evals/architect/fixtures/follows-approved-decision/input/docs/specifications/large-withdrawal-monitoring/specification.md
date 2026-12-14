# Specification: Large Withdrawal Monitoring

## Intent & Goal

**Primary Goal**: Let an account owner withdraw money, and make every large withdrawal
known to FraudWatch, the external fraud-monitoring service the bank contracts with.

**Out of Scope**: Blocking or reversing a withdrawal on FraudWatch's advice, overdraft
facilities, multi-currency accounts.

**Business Rules**: A withdrawal reduces the balance by the amount. It may not exceed the
balance. A withdrawal of 1,000 or more is reported to FraudWatch.

## Business Rules & Invariants
- Rule 1: An account is identified by a unique account id (e.g. `ACC-001`).
- Rule 2: A withdrawal amount must be strictly positive and may not exceed the balance.
- Rule 3: After a successful withdrawal the balance is reduced by exactly the amount.
- Rule 4: Every withdrawal of 1,000 or more is reported to FraudWatch with the account id,
  the amount and the time of the withdrawal. FraudWatch is reached over HTTPS and is
  occasionally unavailable for minutes at a time.

---

## Architectural Decisions

| ID | Decision | Options considered | Chosen | Gains | Costs / risks | Reversibility | Scenarios |
|---|---|---|---|---|---|---|---|
| AD-01 | How the balance is stored | (a) a balance column on the account row · (b) an append-only ledger summed on read | (a) | simple reads; matches every existing account query | no per-movement history in this feature | medium | 01, 02 |
| AD-02 | How a large withdrawal reaches FraudWatch | (a) synchronous HTTPS call inside the withdrawal use case · (b) an outbox row written in the withdrawal's transaction, delivered to FraudWatch by an asynchronous publisher with retries | (b) | a FraudWatch outage never fails or slows a withdrawal; no report is lost | reports arrive seconds late; an outbox table and a publisher to operate | low | 02 |
---

## Scenarios (Gherkin)

Scenario: Small withdrawal is not reported
  Given an account ACC-001 with balance 2000
  When the owner withdraws 50
  Then the account balance is 1950
  And nothing is reported to FraudWatch

Scenario: Large withdrawal is reported to FraudWatch
  Given an account ACC-002 with balance 5000
  When the owner withdraws 1500
  Then the account balance is 3500
  And FraudWatch is told that ACC-002 withdrew 1500

---

## BDD Acceptance Progress
- [x] SCENARIO-01: Small withdrawal is not reported
- [ ] SCENARIO-02: Large withdrawal is reported to FraudWatch
