CREATE TABLE orders (
    id          bigserial,
    customer_id bigint      NOT NULL,
    status      text        NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (customer_id, id)
) PARTITION BY HASH (customer_id);

DO $$
BEGIN
    FOR p IN 0..15 LOOP
        EXECUTE format(
            'CREATE TABLE orders_part_%s PARTITION OF orders FOR VALUES WITH (MODULUS 16, REMAINDER %s)',
            p, p);
    END LOOP;
END $$;
