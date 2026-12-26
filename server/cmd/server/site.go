package main

import (
	"cmp"
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/prometheus/client_golang/prometheus/promhttp"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/server"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/web"
)

// runSite is the account site of a mesh in a process of its own
// (docs/SERVER-MESH.md "The account site"), so that signing in costs no world
// its processor or memory. It needs DATABASE_URL and SA_MESH_SECRET; SA_WORLD
// is where new characters start (haven).
func runSite(args []string) error {
	fs := flag.NewFlagSet("server site", flag.ContinueOnError)
	listen := fs.String("listen", defaultListen, "HTTP listen address, for the gateway")
	metrics := fs.String("metrics", defaultMetrics, "private /metrics, /healthz and /readyz (empty disables)")
	if err := fs.Parse(args); err != nil {
		return err
	}
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo})))
	secret := []byte(os.Getenv("SA_MESH_SECRET"))
	if len(secret) < mesh.MinSecret {
		return fmt.Errorf("SA_MESH_SECRET needs at least %d characters", mesh.MinSecret)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	reg, err := startsIn(cmp.Or(os.Getenv("SA_WORLD"), "haven"))
	if err != nil {
		return fmt.Errorf("SA_WORLD: %w", err)
	}
	if spec := os.Getenv("SA_START"); spec != "" { // dev fleets only
		if err := defs.ApplyStartOverride(reg, spec); err != nil {
			return fmt.Errorf("SA_START: %w", err)
		}
	}
	dsn := os.Getenv("DATABASE_URL")
	db, err := mesh.Open(dsn)
	if err != nil {
		return err
	}
	defer db.Close()
	db.SetPool(2)
	st, err := store.Open(dsn)
	if err != nil {
		return fmt.Errorf("opening store: %w", err)
	}
	defer st.Close()
	st.DB.SetMaxOpenConns(mesh.MaxStore)
	migrating, cancel := context.WithTimeout(ctx, 30*time.Second)
	err = st.Migrate(migrating) // as every host does: whichever is first
	cancel()
	if err != nil {
		return fmt.Errorf("migrating store: %w", err)
	}

	of := server.NewSite(reg, st, db, secret)
	site := &web.Handler{
		SkipNewTraining: os.Getenv("SA_ORBITAL_TRAINING") == "0",
		Store:           st,
		NewPlayer:       of.NewPlayer,
		Created:         of.StartVehicles,
		Online:          of.Online,
		Edit:            of.EditCharacter,
		End:             of.EndSessions,
		Leave:           of.EndSessions, // no Kick: a host sees for itself that a character is no more
	}
	mux := http.NewServeMux()
	site.Mount(mux)
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "ok") })
	mux.HandleFunc("/version", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain")
		fmt.Fprint(w, buildID)
	})
	registerBuild()
	errs := make(chan error, 2)
	srv := &http.Server{Addr: *listen, Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	go func() { errs <- srv.ListenAndServe() }()
	log.Printf("account site: listening on %s (build %s)", *listen, buildID)
	if *metrics != "" {
		mm := http.NewServeMux()
		mm.Handle("/metrics", promhttp.Handler())
		mm.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "ok") })
		mm.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
			one, cancel := context.WithTimeout(r.Context(), time.Second)
			defer cancel()
			if ctx.Err() != nil || db.Ping(one) != nil {
				http.Error(w, "not ready", http.StatusServiceUnavailable)
				return
			}
			fmt.Fprint(w, "ready")
		})
		private := &http.Server{Addr: *metrics, Handler: mm}
		defer private.Close()
		go func() { errs <- private.ListenAndServe() }()
	}
	select {
	case err := <-errs:
		if errors.Is(err, http.ErrServerClosed) {
			return nil
		}
		return err
	case <-ctx.Done():
	}
	last, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	return srv.Shutdown(last)
}

// startsIn is the data of a planet, or of a folder (tests and development).
func startsIn(place string) (*defs.Registry, error) {
	if strings.ContainsAny(place, `/\`) {
		return defs.LoadWorld(os.DirFS(place))
	}
	return defs.LoadPlanet(place)
}
