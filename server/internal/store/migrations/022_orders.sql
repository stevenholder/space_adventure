-- Existing offers stay on the ask side. A filled bid holds the delivery
-- until the buyer collects it. Executions survive collection.
ALTER TABLE market_lot ADD COLUMN bid INTEGER NOT NULL DEFAULT 0;
CREATE INDEX market_orders ON market_lot(place,bid,sold,product,price);
CREATE TABLE market_trade (
    id TEXT PRIMARY KEY,
    place TEXT NOT NULL,
    product TEXT NOT NULL,
    price BIGINT NOT NULL,
    units INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    traded BIGINT NOT NULL
);
CREATE INDEX market_volume ON market_trade(place,traded,product);
CREATE INDEX market_history ON market_trade(place,product,traded);
