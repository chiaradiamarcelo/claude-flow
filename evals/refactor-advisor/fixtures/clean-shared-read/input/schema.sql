CREATE TABLE invoices (
  reference   text        NOT NULL,
  account_id  bigint      NOT NULL,
  total_cents bigint      NOT NULL CHECK (total_cents >= 0),
  issued_at   timestamptz NOT NULL,
  PRIMARY KEY (account_id, reference)
);
