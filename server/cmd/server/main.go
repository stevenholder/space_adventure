// Command server runs the Space Adventure authoritative game server:
// a WebSocket gateway on /ws and a fixed-tick (20 Hz) simulation.
//
// Subcommands:
//
//	server            run the server (default)
//	server site       run the account site of a mesh, and nothing else
//	server dump       run a JSONL input script through the sim and emit a
//	                  JSONL trajectory dump (see ARCHITECTURE "Client")
//	server codec      emit/parse wire frames as hex, for the cross-language
//	                  codec parity test (test/t12-codec-parity.mjs)
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"slices"
	"strconv"
	"strings"
	"sync/atomic"
	"syscall"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/server"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/web"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// buildID identifies the binary. Set at link time:
//
//	go build -ldflags "-X main.buildID=$(git rev-parse --short HEAD)"
//
// It exists because "is the server up?" is not the question anyone actually
// needs answered. A `curl /healthz` returns ok from WHATEVER is bound to that
// port -- a stale pod, a cluster left running from yesterday, a second copy
// someone forgot -- and a readiness check that cannot tell those from the
// build you just made is a check that cannot fail. That is not hypothetical:
// a packaged client was verified three times against a server image built
// before the feature under test, because a `go run` had lost the port bind
// and healthz answered anyway.
var buildID = "dev"

const (
	defaultListen = ":8080"
	// defaultMetrics is a SEPARATE listener on purpose: the prod ingress
	// routes the whole origin (deploy/prod/25-ingress.yaml) to -listen, so
	// anything mounted there is on the public internet. Prometheus
	// scrapes this port from inside the cluster; nothing routes it out.
	defaultMetrics = ":9100"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "server:", err)
		os.Exit(1)
	}
}

func run(args []string) error {
	if len(args) > 0 {
		sub := map[string]func([]string) error{
			"site":    runSite,
			"dump":    runDump,
			"drive":   runDrive,
			"flight":  runFlight,
			"codec":   runCodec,
			"collide": runCollide,
			"rocks":   runRocks,
			"pack":    runPack,
		}
		if run, ok := sub[args[0]]; ok {
			return run(args[1:])
		}
	}
	return runServer(args)
}

// newWorld builds the world of a place: Haven unless it says otherwise.
func newWorld(place string) (*server.Server, error) {
	if place == "space" {
		return server.NewSpace()
	}
	if strings.ContainsAny(place, `/\`) { // tests and development (test/world)
		return server.NewWorld(os.DirFS(place))
	}
	if slices.Contains(defs.Worlds, place) {
		return server.NewPlanet(place)
	}
	return server.NewHaven()
}

func runServer(args []string) error {
	fs := flag.NewFlagSet("server", flag.ContinueOnError)
	listen := fs.String("listen", defaultListen, "HTTP listen address")
	metrics := fs.String("metrics", defaultMetrics, "Prometheus /metrics listen address (empty disables)")
	if err := fs.Parse(args); err != nil {
		return err
	}

	// JSON lines on stdout: Alloy tails them to Loki. log.Printf elsewhere
	// flows through this handler as INFO, so no call site has to change.
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo})))
	shutdownTracing, err := initTracing(context.Background())
	if err != nil {
		return fmt.Errorf("tracing: %w", err)
	}
	defer func() {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = shutdownTracing(ctx) // flush the last spans on SIGTERM
	}()

	dsn := os.Getenv("DATABASE_URL")
	meshOn := os.Getenv("SA_MESH") == "1"
	if meshOn && os.Getenv("DATABASE_URL") == "" {
		return errors.New("SA_MESH=1 needs DATABASE_URL")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	// The private listener opens before everything slow, so that a mesh host
	// waiting for its place is seen to be alive (/healthz) and not ready.
	errCh := make(chan error, 3)
	var ready atomic.Pointer[server.Server] // the world once it serves, nil again when it drains
	if *metrics != "" {
		mm := http.NewServeMux()
		mm.Handle("/metrics", promhttp.Handler())
		mm.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "ok") })
		mm.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
			if s := ready.Load(); s == nil || !s.MeshLive() {
				http.Error(w, "not ready", http.StatusServiceUnavailable)
				return
			}
			fmt.Fprint(w, "ready")
		})
		msrv := &http.Server{Addr: *metrics, Handler: mm}
		defer msrv.Close()
		go func() {
			log.Printf("metrics: %s/metrics", *metrics)
			errCh <- msrv.ListenAndServe()
		}()
	}

	place := os.Getenv("SA_WORLD")
	if v := os.Getenv("SA_MESH_PLACE"); meshOn && v != "" {
		place = v
	} else if place != "" && place != "haven" && !slices.Contains(defs.Worlds, place) && !strings.ContainsAny(place, `/\`) {
		return fmt.Errorf("SA_WORLD: %q is no planet and not the path of a folder", place)
	}
	world, err := newWorld(place)
	if err != nil {
		return err
	}

	// Persistence is opt-in on DATABASE_URL. A failure here is fatal at
	// STARTUP on purpose: silently falling back to ephemeral sessions would
	// look identical to working, right up until players noticed their
	// progress was never saved. An unset DATABASE_URL is a deliberate
	// choice (every session ephemeral); a set-but-broken one is a mistake.
	var st *store.Store
	if dsn != "" {
		var err error
		st, err = store.Open(dsn)
		if err != nil {
			return fmt.Errorf("opening store: %w", err)
		}
		migrating, cancel := context.WithTimeout(ctx, 30*time.Second)
		err = st.Migrate(migrating)
		cancel()
		if err != nil {
			st.Close()
			return fmt.Errorf("migrating store: %w", err)
		}
		// Ships and rovers that are items in a database from before become
		// things in the world, once (docs/VEHICLES.md). There is no way back.
		converting, cancel := context.WithTimeout(ctx, 2*time.Minute)
		err = world.ConvertVehicles(converting, st)
		cancel()
		if err != nil {
			st.Close()
			return err
		}
		// SA_MESH=1: one host of several on this database, each with its own
		// place (docs/SERVER-MESH.md).
		if meshOn {
			st.DB.SetMaxOpenConns(mesh.MaxStore)
			capacity := 0
			if v := os.Getenv("SA_MESH_CAPACITY"); v != "" {
				if capacity, err = strconv.Atoi(v); err != nil || capacity < 1 {
					st.Close()
					return fmt.Errorf("SA_MESH_CAPACITY: %q is not a number of players", v)
				}
			}
			if err := world.StartMesh(ctx, server.MeshOptions{DSN: dsn, Place: os.Getenv("SA_MESH_PLACE"),
				Addr: os.Getenv("SA_MESH_ADDR"), Build: buildID,
				Limits: limits.Open(os.Getenv("SA_LIMITS_FILE"), capacity), NoTravel: os.Getenv("SA_MESH_TRAVEL") == "0"}); err != nil {
				st.Close()
				return err
			}
		} else if st.Dialect == "postgres" {
			n, err := mesh.LiveHosts(context.Background(), st.DB)
			if err == nil && n > 0 {
				err = fmt.Errorf("%d mesh host(s) run on this database; a server without SA_MESH=1 would overwrite their saves", n)
			}
			if err != nil {
				st.Close()
				return err
			}
		}
		if err := world.SetStore(st); err != nil {
			st.Close()
			return err
		}
		defer st.Close()
		log.Printf("persistence: enabled (%s)", st.Dialect)
	} else {
		log.Printf("persistence: disabled (DATABASE_URL unset) — sessions are ephemeral")
	}

	// Phase 22: a new character starts with nothing; SA_START funds a dev
	// fleet's (kind, bare-server harness) — never set it in prod.
	if spec := os.Getenv("SA_START"); spec != "" {
		if err := world.SetStart(spec); err != nil {
			return fmt.Errorf("SA_START: %w", err)
		}
		log.Printf("start: overridden by SA_START (%s)", spec)
	}
	// Phase 30: SA_CARRY_KG lifts the 40 kg base carry for a harness whose
	// SA_START seeds more than a body can carry. Dev fleets only.
	if v := os.Getenv("SA_CARRY_KG"); v != "" {
		kg, err := strconv.ParseFloat(v, 64)
		if err != nil || kg <= 0 {
			return fmt.Errorf("SA_CARRY_KG: %q is not a positive number", v)
		}
		world.SetCarryBase(kg)
		log.Printf("carry: base capacity %g kg (SA_CARRY_KG)", kg)
	}
	// Phase 33: SA_TIME_SCALE runs every gather/craft channel, machine job
	// and node respawn at that multiple (0.05 = twenty times faster) so a
	// harness walks the production chain from nothing in minutes. Dev
	// fleets only: NEVER set in prod (the kind/pandas manifests do not).
	if v := os.Getenv("SA_TIME_SCALE"); v != "" {
		f, err := strconv.ParseFloat(v, 64)
		if err != nil || f <= 0 || f > 1 {
			return fmt.Errorf("SA_TIME_SCALE: %q is not a number in (0, 1]", v)
		}
		world.SetTimeScale(f)
		log.Printf("time: channels, machine jobs and respawns x%g (SA_TIME_SCALE — never in prod)", f)
	}

	// Sealed freight between the worlds, as shadow runs: "1", or "demo" for one
	// demonstration a faction (docs/INTERPLANETARY.md). Dev fleets only until the
	// owner has decided what it carries.
	if v := os.Getenv("SA_FREIGHT"); v != "" {
		if err := world.SetFreight(v); err != nil {
			return fmt.Errorf("SA_FREIGHT: %w", err)
		}
	}

	// Phase 16: a server with a store seats only account characters.
	// SA_GUESTS=1 is the kind fleet's way back in (RUNBOOK "Who may join").
	world.SetGuests(os.Getenv("SA_GUESTS") == "1")
	switch {
	case st == nil:
		log.Printf("join: guests allowed (no store)")
	case world.Guests():
		log.Printf("join: guests allowed (SA_GUESTS)")
	default:
		log.Printf("join: accounts only")
	}

	mux := http.NewServeMux()

	// Phase 7: the account site lives in this binary. It needs the store —
	// without persistence there is nothing an account could manage, so a
	// storeless run simply has no site (the game endpoints stand alone).
	if st != nil {
		reg := world.Registry()
		spawn := world.StartPosition()
		site := &web.Handler{
			SkipNewTraining: os.Getenv("SA_ORBITAL_TRAINING") == "0",
			Store:           st,
			NewPlayer: func(token, name string) store.Player {
				p := server.NewDefaultPlayer(reg, token, name, spawn)
				p.Planet = world.Place()
				return p
			},
			Created: world.StartVehicles,
			Online:  world.OnlineCount,
			End:     world.EndSessions,
			Kick:    world.Kick,
			Retag:   world.Retag,
		}
		if meshOn {
			site.Retag, site.Edit = nil, world.EditCharacter
			site.Online = func() int { // of every place, not only this host's
				ctx, cancel := context.WithTimeout(context.Background(), time.Second)
				defer cancel()
				n, err := mesh.Online(ctx, st.DB)
				if err != nil {
					log.Printf("account site: players online: %v", err)
				}
				return max(n, world.OnlineCount()) // a trainee is here and not in the world yet
			}
		}
		site.Mount(mux)
		log.Printf("account site: enabled, orbital training for new characters: %t", !site.SkipNewTraining)
	}
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		fmt.Fprint(w, "ok")
	})
	// Deliberately NOT folded into /healthz: that path is the k8s probe
	// contract and wants to stay the cheapest possible 200.
	mux.HandleFunc("/version", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain")
		w.WriteHeader(http.StatusOK)
		fmt.Fprint(w, buildID)
	})
	mux.HandleFunc("/ws", world.HandleWS)
	mux.HandleFunc("GET "+server.PackPath, world.ServePack)

	// SA_MESH_LISTEN: where gateways reach this host (SERVER-MESH
	// "Connections"), with the site behind the same address. Private.
	if addr := os.Getenv("SA_MESH_LISTEN"); meshOn && addr != "" {
		secret := []byte(os.Getenv("SA_MESH_SECRET"))
		if len(secret) < mesh.MinSecret {
			return fmt.Errorf("SA_MESH_LISTEN needs SA_MESH_SECRET, %d characters or more", mesh.MinSecret)
		}
		private := http.NewServeMux()
		private.Handle("/", mux)
		private.Handle("/mesh/", world.StreamHandler(secret))
		psrv := &http.Server{Addr: addr, Handler: private}
		defer psrv.Close()
		go func() {
			log.Printf("mesh: gateways on %s", addr)
			errCh <- psrv.ListenAndServe()
		}()
	}

	srv := &http.Server{Addr: *listen, Handler: mux}

	// Which build, and how many players — the two questions a dashboard
	// asks first. Registered here rather than in package server because
	// the default registry is process-global and server.New runs many
	// times in tests; runServer runs once.
	registerBuild()
	prometheus.MustRegister(prometheus.NewGaugeFunc(prometheus.GaugeOpts{
		Name: "space_adventure_players_online",
		Help: "Live WebSocket sessions.",
	}, func() float64 { return float64(world.OnlineCount()) }))
	prometheus.MustRegister(world.MeshCollectors()...)

	// SA_SHUTDOWN_NOTICE: how long players are warned before a SIGTERM ends
	// the world (RUNBOOK "What players see"). Unset: no warning, a harness
	// or a developer wants the process gone. The pod's
	// terminationGracePeriodSeconds must cover it plus the final saves.
	var notice time.Duration
	if v := os.Getenv("SA_SHUTDOWN_NOTICE"); v != "" {
		if notice, err = time.ParseDuration(v); err != nil || notice < 0 {
			return fmt.Errorf("SA_SHUTDOWN_NOTICE: %q is not a duration like 30s", v)
		}
	}

	runCtx, stopWorld := context.WithCancel(context.Background()) // outlives ctx by the warning
	defer stopWorld()
	go world.Run(runCtx)

	if err := world.RecoverArrivals(ctx); err != nil {
		return err
	}
	world.MeshState("ready")
	go func() {
		log.Printf("listening on %s (world %s, build %s)", *listen, world.Place(), buildID)
		errCh <- srv.ListenAndServe()
	}()
	ready.Store(world)

	select {
	case err := <-errCh:
		if errors.Is(err, http.ErrServerClosed) {
			return nil
		}
		return err
	case err := <-world.MeshLost():
		stopWorld()
		world.CloseAll()
		return err
	case <-ctx.Done():
		stop() // a second signal ends the process at once
		log.Printf("shutting down: %d player(s) online, notice %s", world.OnlineCount(), notice)
		ready.Store(nil)
		world.MeshState("draining")
		world.WarnRestart(notice)
		stopWorld()
		// Close the WebSocket connections first: they are not "idle"
		// connections, so Shutdown alone would wait out its timeout.
		world.CloseAll()
		shutdown, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		return srv.Shutdown(shutdown)
	}
}

func registerBuild() {
	prometheus.MustRegister(prometheus.NewGaugeFunc(prometheus.GaugeOpts{
		Name:        "space_adventure_build_info",
		Help:        "Always 1; the build label is the git rev of server/ (same as /version).",
		ConstLabels: prometheus.Labels{"build": buildID},
	}, func() float64 { return 1 }))
}
