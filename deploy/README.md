# deploy — local kind deployment

- Owner: `infra`

The full stack runs in a kind cluster (namespace `space-adventure`):

| Component | Image (built from) | Port | Notes |
|---|---|---|---|
| server | `space-adventure/server:latest` (`Dockerfile.server`) | 8080, 9100 | WS at `/ws`, health at `/healthz`, build id at `/version`; readiness + liveness probes on `/healthz`. Prometheus `/metrics` on 9100, in-cluster only. JSON logs on stdout; traces to `OTEL_EXPORTER_OTLP_ENDPOINT` when set |
| alloy | `grafana/alloy:v1.20.1` | 12345, 4317 | Scrapes the server's ServiceMonitor (metrics), tails every pod's stdout in the namespace (logs), receives the server's OTLP traces on Service `alloy:4317`; stamps `env=kind` / `deployment.environment=kind` and pushes all three over OTLP to the LGTM box (`observability/`) |

There is no client container. The client is a packaged Godot desktop build
(`make godot-build`) that connects to this cluster; it is not something the
cluster serves. The browser client and its nginx pod were retired in ROADMAP
U18.

Root `Makefile` targets:

| Target | Does |
|---|---|
| `make up` | Create the kind cluster if absent, build + load the server image, `kubectl apply -f deploy/manifests/` plus the metrics stack (`observability/bootstrap` then `observability/kind`), wait for the rollouts, print access URLs. Safe to re-run: an existing cluster is reused. Fails fast on missing toolchain, docker daemon down, or a busy host port. |
| `make check-server` | Assert that whatever answers on the host port is the build in this working tree, by comparing `/version` against the git rev. `godot-run` depends on it. |
| `make down` | Stop port-forwards (verifies the host ports are actually free), delete the cluster, remove logs. Leaves nothing running. |

Access (default host ports):

- server: `http://localhost:18080/healthz` — WS `ws://localhost:18080/ws`

Override with `make up SERVER_PORT=...`.

Files:

- `kind.yaml` — kind cluster config (single control-plane node)
- `mesh/` — the hosts of the server mesh, one folder a place. By itself it is
  development only: two sector hosts in their own namespace
  (`make mesh-up`, `docs/SERVER-MESH.md` "Two hosts on kind")
- `manifests/` — namespace, server Deployment+Service, Postgres; all labeled
  `app.kubernetes.io/part-of=space-adventure`, idempotent `kubectl apply`
- `observability/` — `bootstrap/` (cluster-scoped: vendored ServiceMonitor
  CRD, Alloy's ClusterRole, the CI Role widened for it; once by hand on the
  pandas, every `make up` on kind), `base/` (Alloy, the server
  ServiceMonitor, `config.alloy`), and `kind/` / `prod/` overlays that
  differ only in the `env` / `cluster` labels stamped on every series
  (and log / span: `deployment.environment`, `k8s.cluster.name`).
  `deploy/prod` includes `prod/`, so a production release ships it;
  RUNBOOK "Metrics".
- `rehearsal/` — `prod/game` on the kind stack, for `target=rehearsal`.
- `prod/` — the real cluster (the pandas). `prod/game` is the gateway and a host for
  each place. Applied only by a production
  release: a manual `workflow_dispatch` of `.github/workflows/deploy.yml`
  from `main`. Merging to `main` deploys nothing (#152); RUNBOOK
  "Deploy and release". The release applies the CANDIDATE's copy of
  `prod/` (checked out into `candidate/`), while the release tooling comes
  from the dispatch revision. The same workflow's `rehearsal` target runs
  the candidate's kind manifests (`manifests/`) in a throwaway cluster
  inside the runner.
- `.logs/` — port-forward logs (created by `make up`, removed by `make down`;
  not committed)

Both Dockerfiles use the repo root as build context, so `make up` builds them
with `-f Dockerfile.<x> .`. `ROOT` is overridable (`make up ROOT=<dir>`) to
point the context at a mirror tree — used to validate the pipeline before
`server/` is compilable.
