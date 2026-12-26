package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
)

const MarketPage = 8

var ErrLotGone = errors.New("lot_unavailable")

// The escrow holds the whole instance, including mods, or an empty stored
// vehicle. Only the public projection of a lot goes over the wire.
type Lot struct {
	Bid                            int
	ID, Place, Seller, Label, Kind string
	Price                          int64
	Rating                         int
	Sold                           int
	Asset                          MarketAsset
}

type MarketAsset struct {
	Stack      Stack
	Vehicle    *Vehicle
	SellerName string
}

type MarketChange struct {
	Action string
	Actor  string
	Lot    Lot
}

// Apply shares the player's save transaction. IDs are never reused and lots
// cannot be edited, so a single conditional write settles competing orders.
func (m *MarketChange) Apply(ctx context.Context, tx *sql.Tx) error {
	if m == nil {
		return nil
	}
	l := m.Lot
	var res sql.Result
	var err error
	switch m.Action {
	case "list", "order":
		raw, e := json.Marshal(l.Asset)
		if e != nil {
			return e
		}
		res, err = tx.ExecContext(ctx, `INSERT INTO market_lot(id,place,seller,price,rating,label,kind,created,asset,total,product,bid) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)`, l.ID, l.Place, m.Actor, l.Price, l.Rating, l.Label, l.Kind, time.Now().UnixMilli(), string(raw), l.Price*int64(l.Asset.Stack.Qty), l.Asset.Stack.Item, l.Bid)
	case "fill":
		raw, e := json.Marshal(l.Asset)
		if e != nil {
			return e
		}
		res, err = tx.ExecContext(ctx, `UPDATE market_lot SET sold=1,asset=$5,rating=$6 WHERE id=$1 AND place=$2 AND seller<>$3 AND sold=0 AND price=$4 AND bid=1`, l.ID, l.Place, m.Actor, l.Price, string(raw), l.Rating)
	case "buy":
		res, err = tx.ExecContext(ctx, `UPDATE market_lot SET sold=1 WHERE id=$1 AND place=$2 AND seller<>$3 AND sold=0 AND price=$4 AND bid=0`, l.ID, l.Place, m.Actor, l.Price)
	case "cancel", "claim":
		sold := 0
		if m.Action == "claim" {
			sold = 1
		}
		res, err = tx.ExecContext(ctx, `DELETE FROM market_lot WHERE id=$1 AND place=$2 AND seller=$3 AND sold=$4 AND bid=$5`, l.ID, l.Place, m.Actor, sold, l.Bid)
	default:
		return ErrLotGone
	}
	if err != nil {
		return err
	}
	n, err := res.RowsAffected()
	if err != nil {
		return err
	}
	if n != 1 {
		return ErrLotGone
	}
	if m.Action == "buy" || m.Action == "fill" {
		_, err = tx.ExecContext(ctx, `INSERT INTO market_trade(id,place,product,price,units,rating,traded) VALUES($1,$2,$3,$4,$5,$6,$7)`, l.ID, l.Place, l.Asset.Stack.Item, l.Price, l.Asset.Stack.Qty, l.Rating, time.Now().UnixMilli())
		return err
	}
	return nil
}

type MarketQuery struct {
	Bids                                          bool
	Place, Actor, ID, Search, Sort, Kind, Product string
	Mine                                          bool
	Page                                          int
	Budget                                        int64
}

func (s *Store) Lots(ctx context.Context, q MarketQuery) ([]Lot, error) {
	args := []any{q.Place}
	where := "place=$1"
	add := func(field string, value any) {
		args = append(args, value)
		where += fmt.Sprintf(" AND %s$%d", field, len(args))
	}
	if q.ID != "" {
		add("id=", q.ID)
	} else {
		if q.Mine {
			add("seller=", q.Actor)
		} else {
			where += " AND sold=0"
			if q.Bids {
				where += " AND bid=1"
			} else {
				where += " AND bid=0"
			}
		}
		if q.Product != "" {
			add("product=", q.Product)
		}
		if q.Kind != "" {
			add("kind=", q.Kind)
		}
		if q.Search != "" {
			term := strings.NewReplacer("!", "!!", "%", "!%", "_", "!_").Replace(strings.ToLower(q.Search))
			add("label LIKE ", "%"+term+"%")
			where += " ESCAPE '!'"
		}
		if q.Budget >= 0 {
			add("total<=", q.Budget)
		}
	}
	order := "price ASC,rating DESC"
	switch q.Sort {
	case "quality":
		order = "rating DESC,price ASC"
	case "total":
		order = "total ASC,rating DESC"
	case "latest":
		order = "created DESC"
	}
	if q.Bids {
		switch q.Sort {
		case "total":
			order = "total DESC"
		case "quality":
			order = "rating ASC,price DESC"
		case "latest":
		default:
			order = "price DESC,rating ASC"
		}
	}
	if q.Mine {
		order = "sold DESC," + order
	}
	rows, err := s.DB.QueryContext(ctx, `SELECT id,seller,price,rating,label,kind,sold,asset,bid FROM market_lot WHERE `+where+" ORDER BY "+order+fmt.Sprintf(",id LIMIT %d OFFSET %d", MarketPage+1, q.Page*MarketPage), args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var lots []Lot
	for rows.Next() {
		l := Lot{Place: q.Place}
		var raw string
		if err := rows.Scan(&l.ID, &l.Seller, &l.Price, &l.Rating, &l.Label, &l.Kind, &l.Sold, &raw, &l.Bid); err != nil {
			return nil, err
		}
		if err := json.Unmarshal([]byte(raw), &l.Asset); err != nil {
			return nil, err
		}
		lots = append(lots, l)
	}
	return lots, rows.Err()
}
