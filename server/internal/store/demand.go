package store

import (
	"context"
	"time"
)

// Prices are per unit. A zero day is a gap, never a zero-credit sale.
type MarketStats struct {
	Wanted int64      `json:"wanted"`
	Funded int64      `json:"funded"`
	Bid    int64      `json:"bid"`
	Ask    int64      `json:"ask"`
	Volume int64      `json:"volume"`
	Value  int64      `json:"value"`
	Days   [7]float64 `json:"days"`
}

type Execution struct {
	Price  int64 `json:"price"`
	Units  int   `json:"units"`
	Rating int   `json:"rating"`
	Time   int64 `json:"time"`
}

func (s *Store) Demand(ctx context.Context, place string, now time.Time) (map[string]*MarketStats, error) {
	stats := map[string]*MarketStats{}
	get := func(id string) *MarketStats {
		if stats[id] == nil {
			stats[id] = &MarketStats{}
		}
		return stats[id]
	}
	rows, err := s.DB.QueryContext(ctx, `SELECT product,
 SUM(CASE WHEN bid=1 THEN total/price ELSE 0 END),
 SUM(CASE WHEN bid=1 THEN total ELSE 0 END),
 MAX(CASE WHEN bid=1 THEN price ELSE 0 END),
 COALESCE(MIN(CASE WHEN bid=0 THEN price END),0)
 FROM market_lot WHERE place=$1 AND sold=0 GROUP BY product`, place)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var id string
		var st MarketStats
		if err := rows.Scan(&id, &st.Wanted, &st.Funded, &st.Bid, &st.Ask); err != nil {
			return nil, err
		}
		stats[id] = &st
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	// Unix day boundaries are UTC on both databases. Include today so far.
	first := now.UnixMilli()/86400000 - 6
	trades, err := s.DB.QueryContext(ctx, `SELECT product,traded/86400000,SUM(units),SUM(price*units)
 FROM market_trade WHERE place=$1 AND traded>=$2 AND traded<$3
 GROUP BY product,traded/86400000`, place, first*86400000, (first+7)*86400000)
	if err != nil {
		return nil, err
	}
	defer trades.Close()
	for trades.Next() {
		var id string
		var day, qty, value int64
		if err := trades.Scan(&id, &day, &qty, &value); err != nil {
			return nil, err
		}
		st := get(id)
		st.Volume += qty
		st.Value += value
		st.Days[day-first] = float64(value) / float64(qty)
	}
	return stats, trades.Err()
}

func (s *Store) History(ctx context.Context, place, product string) ([]Execution, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT price,units,rating,traded FROM market_trade
 WHERE place=$1 AND product=$2 ORDER BY traded DESC,id DESC LIMIT 12`, place, product)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []Execution{}
	for rows.Next() {
		var e Execution
		if err := rows.Scan(&e.Price, &e.Units, &e.Rating, &e.Time); err != nil {
			return nil, err
		}
		out = append(out, e)
	}
	return out, rows.Err()
}
