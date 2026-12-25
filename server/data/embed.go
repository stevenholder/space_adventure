// Package data embeds the gameplay content files so the server binary is
// self-contained (docs/ARCHITECTURE.md, "Server").
//
// The embed lives HERE, next to the JSON, rather than in internal/defs,
// because go:embed cannot reach into a parent directory — a package can only
// embed files at or below its own directory. Keeping the JSON at
// server/data/*.json also keeps every doc reference to those paths correct.
//
// Ownership (.omp/AGENTS.md): `game` owns the *.json in this directory;
// `netcode` owns this file. Adding a content file needs no change here — the
// patterns below are directory-wide.
package data

import (
	"embed"
	"io/fs"
)

//go:embed *.json haven/*.json haven/zones/*.json
//go:embed tidemark/*.json tidemark/zones/*.json cinderbank/*.json cinderbank/zones/*.json
//go:embed ilex/*.json ilex/zones/*.json conflict/*.json conflict/zones/*.json
//go:embed frontier
var FS embed.FS

// Frontier is the plan of the Contested Frontier (internal/frontier).
func Frontier() fs.FS {
	sub, err := fs.Sub(FS, "frontier")
	if err != nil {
		panic(err)
	}
	return sub
}
