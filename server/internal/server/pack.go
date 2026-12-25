package server

import (
	"encoding/json"
	"net/http"
	"strconv"
	"strings"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// PackPath is where a place's world file is (docs/FRONTIER.md "The world file"):
// /pack/<place>/<sha256>.
const PackPath = "/pack/"

// pack is the world file of this place.
type pack struct {
	path   string
	file   []byte
	frame  []byte // the message that names it
	solids []protocol.Collider
}

func newPack(place string, cs []protocol.Collider, ps []protocol.Prop) (*pack, error) {
	w, err := frontier.Open()
	if err != nil {
		return nil, err
	}
	file, sha := w.Pack(cs, ps)
	name, err := json.Marshal(map[string]any{"place": place, "sha256": sha, "bytes": len(file)})
	if err != nil {
		return nil, err
	}
	return &pack{path: PackPath + place + "/" + sha, file: file, frame: frame(protocol.MsgPack, name), solids: w.Solids()}, nil
}

// ServePack answers GET /pack/<place>/<sha256>. What has a name never changes.
func (s *Server) ServePack(w http.ResponseWriter, r *http.Request) {
	if s.pack == nil || r.URL.Path != s.pack.path || !strings.HasPrefix(r.URL.Path, PackPath) {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
	w.Header().Set("Content-Length", strconv.Itoa(len(s.pack.file)))
	_, _ = w.Write(s.pack.file)
}

// PackFile is the world file, nil for a place without one. For the tools of cmd/server.
func (s *Server) PackFile() []byte {
	if s.pack == nil {
		return nil
	}
	return s.pack.file
}

// Solid is everything static that stops a body, in the order it is stepped against.
func (s *Server) Solid() []protocol.Collider { return s.solid }

// Terrain is the ground of this place.
func (s *Server) Terrain() *terrain.Field { return s.terrain }
