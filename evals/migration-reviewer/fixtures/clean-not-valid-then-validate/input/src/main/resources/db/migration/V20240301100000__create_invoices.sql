CREATE TABLE invoices (
    id           bigserial PRIMARY KEY,
    order_id     bigint      NOT NULL,
    amount_cents bigint      NOT NULL,
    issued_at    timestamptz NOT NULL DEFAULT now()
);
