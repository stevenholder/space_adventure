package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"maps"
	"net/http"
	"os"
	"slices"
	"strconv"
	"sync"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
)

// runLine is L8 of docs/PLAYER-LIMITS.md: many clients who want in at the same
// moment, each from an address of its own. They stay for -dur and only ping, as a waiting game does.
// How the players already in fare meanwhile is what another meshload measures.
func runLine(args []string) error {
	fs := flag.NewFlagSet("meshload line", flag.ContinueOnError)
	target := fs.String("url", "", "gateway, ws://host:port/ws")
	n := fs.Int("n", 1000, "clients")
	dur := fs.Duration("dur", 20*time.Second, "how long they stay")
	remote := fs.Bool("remote", false, "allow a target that is not loopback: only a throwaway namespace of your own")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if err := safeTarget(*target, *remote); err != nil {
		return err
	}
	var (
		mu     sync.Mutex
		answer []float64 // ms: from the start of the dial to the first word from the server
		ends   = map[string]int{}
		places = map[int]int{} // the last position each was told
		told   int
	)
	run, start := time.Now().UnixNano(), time.Now()
	until := start.Add(*dur)
	one := func(i int) (end string) {
		head := http.Header{"CF-Connecting-IP": {fmt.Sprintf("10.98.%d.%d", i/250, i%250+1)}}
		began := time.Now()
		conn, _, err := websocket.DefaultDialer.Dial(*target+"?delta=1&queue=1", head)
		if err != nil {
			return "not connected"
		}
		defer conn.Close()
		if err := conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeHello(protocol.Hello{
			ClientVer: protocol.VersionPhase29, Name: fmt.Sprintf("line %d", i), Token: fmt.Sprintf("line-%d-%d", run, i)})); err != nil {
			return "lost"
		}
		conn.SetReadDeadline(until)
		done := make(chan struct{})
		defer close(done)
		go func() {
			for {
				select {
				case <-done:
					return
				case <-time.After(2 * time.Second):
					_ = conn.WriteMessage(websocket.BinaryMessage, protocol.EncodePing(protocol.Ping{}))
				}
			}
		}()
		at := 0
		defer func() {
			if at > 0 {
				mu.Lock()
				places[at]++
				mu.Unlock()
			}
		}()
		for first := true; ; first = false {
			_, b, err := conn.ReadMessage()
			var closed *websocket.CloseError
			switch {
			case errors.As(err, &closed):
				return "closed " + strconv.Itoa(closed.Code)
			case err != nil && time.Now().Before(until):
				return "lost"
			case err != nil && first:
				return "no answer"
			case err != nil && at > 0:
				return "still waiting"
			case err != nil:
				return "in the game"
			}
			if first { // a word is anything: a place in the line, or the game
				mu.Lock()
				answer = append(answer, float64(time.Since(began).Microseconds())/1000)
				mu.Unlock()
			}
			if typ, p, err := protocol.DecodeServerFrame(b); err == nil && typ == protocol.MsgQueue {
				if q, err := protocol.DecodeQueue(p); err == nil {
					at = q.Position
					mu.Lock()
					told++
					mu.Unlock()
				}
			}
		}
	}
	var wg sync.WaitGroup
	for i := range *n {
		wg.Go(func() {
			end := one(i)
			mu.Lock()
			ends[end]++
			mu.Unlock()
		})
	}
	wg.Wait()
	twice := 0
	for _, c := range places {
		twice += c - 1
	}
	last := 0
	if len(places) > 0 {
		last = slices.Max(slices.Collect(maps.Keys(places)))
	}
	return json.NewEncoder(os.Stdout).Encode(map[string]any{"clients": *n, "ends": ends, "first_answer_ms": quantile(answer),
		"queue_messages": told, "last_position": last, "positions_told_twice": twice})
}
