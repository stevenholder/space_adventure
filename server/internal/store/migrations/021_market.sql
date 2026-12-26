-- Whole lots. A sold row is the seller's uncollected credit receipt.
CREATE TABLE market_lot (
    id TEXT PRIMARY KEY,
    place TEXT NOT NULL,
    seller TEXT NOT NULL REFERENCES player(character_id) ON DELETE CASCADE,
    sold INTEGER NOT NULL DEFAULT 0,
    price BIGINT NOT NULL,
    total BIGINT NOT NULL,
    rating INTEGER NOT NULL,
    label TEXT NOT NULL,
    product TEXT NOT NULL,
    kind TEXT NOT NULL,
    created BIGINT NOT NULL,
    asset TEXT NOT NULL
);
CREATE INDEX market_browse ON market_lot(place,sold,price,id);
CREATE INDEX market_compare ON market_lot(place,product,sold,price);
CREATE INDEX market_mine ON market_lot(seller,place,sold);
