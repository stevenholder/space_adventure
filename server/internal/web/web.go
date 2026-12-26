// Phase 7 — the account site and its API, served from the game server
// binary (docs/ROADMAP.md Phase 7). The site itself is embedded plain
// HTML/CSS/JS — no build toolchain, C47's spirit applied to the web.
//
// Security posture, all enforced here:
//   - sessions are HttpOnly SameSite=Strict cookies backed by web_session
//     rows (revocable, restart-proof); the game client gets the same row
//     from game-login and sends it as a bearer (Phase 16);
//   - every mutating route requires the X-Requested-With header, which a
//     cross-site form cannot set (CSRF);
//   - login and register ride a token bucket per address (gate.ClientIP), and
//     the routes that ask for the password again one per account;
//   - passwords are argon2id at rest and never logged.

package web

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"maps"
	"net/http"
	"slices"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"

	"space-adventure/server/data"
	"space-adventure/server/internal/gate"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/rate"
	"space-adventure/server/internal/server"
	"space-adventure/server/internal/store"
)

//go:embed site
var siteFS embed.FS

const (
	sessionCookie  = "sa_session"
	sessionTTL     = 30 * 24 * time.Hour
	minPasswordLen = 8
	maxCharacters  = 5
)

// bodies are the four model + gender ids a character may wear (GDD
// "Characters").
var bodies = map[string]bool{
	store.DefaultBody: true, "char.player.f": true, "char.ubc": true, "char.ubc.f": true,
}

// hairs are the hair piece ids a character may pick (GDD "Faces and hair
// (Phase 17)"): store.DefaultHair plus the `hair.<style>` rows of
// art/manifest.json. The server never reads the manifest at runtime;
// TestHairsMatchManifest fails when the two drift apart.
var hairs = map[string]bool{
	store.DefaultHair: true, "hair.beard": true, "hair.buns": true, "hair.buzzed": true,
	"hair.buzzed_female": true, "hair.long": true, "hair.simple_parted": true,
	"hair.waves": true, "hair.crop": true, "hair.high_bun": true, "hair.sweep": true, "hair.fade": true,
}

// skins and suits are the palette ids a character may pick (GDD "Skin and
// suit colours (Phase 21)"): art/manifest.json's `palettes`, never free
// RGB. TestPalettesMatchManifest fails when the two drift apart.
var skins = map[string]bool{
	"skin.01": true, "skin.02": true, "skin.03": true, "skin.04": true,
	"skin.05": true, "skin.06": true, "skin.07": true, "skin.08": true,
}

var suits = map[string]bool{
	"suit.slate": true, "suit.rust": true, "suit.olive": true, "suit.navy": true,
	"suit.bone": true, "suit.charcoal": true, "suit.teal": true, "suit.maroon": true,
}

// Handler is the account site. Store is required; NewPlayer builds the
// default player row for a freshly minted character (the server owns
// what a new player starts with); Online reports live connections for the
// landing page.
type Handler struct {
	SkipNewTraining bool
	Store           *store.Store
	NewPlayer       func(token, name string) store.Player
	Created         func(store.Player) // told of every new character; may be nil
	Online          func() int
	// Kick drops live sessions of deleted characters so their saves cannot
	// re-create the rows (server.Kick). Nil: no game server in-process.
	Kick func(tokens []string)
	// End ends the sessions of characters after a full save: a new password
	// signs out whoever plays them (server.EndSessions).
	End func(ctx context.Context, tokens []string)
	// Leave, for a site apart from the mesh's hosts, is Kick's part before the
	// deletion: it ends the sessions while it can still be seen where they are.
	Leave func(ctx context.Context, tokens []string)
	// Retag points a live session of an edited character at its new name
	// and looks so its saves do not write the old ones back (server.Retag).
	// Nil: no game server in-process.
	Retag func(token, name, hair, skin, suit, bodyID string)
	// Edit, on a mesh host, writes an edit instead of the store and Retag: a
	// live session is saved and ended first, on whichever host it is
	// (server.EditCharacter). mesh.ErrHeld: it could not be.
	Edit func(ctx context.Context, token, name, hair, skin, suit, bodyID string) error

	tries *rate.Keyed // at a password: by address, and by account once signed in
}

// Mount registers every route on mux.
func (h *Handler) Mount(mux *http.ServeMux) {
	h.tries = rate.NewKeyed(0.2, 5)
	site, _ := fs.Sub(siteFS, "site")
	mux.Handle("/", pagesOnSiteHost(siteCache(http.FileServer(http.FS(site)))))

	mux.Handle("/download/", newDownloads())
	mux.HandleFunc("/api/stats", h.stats)
	mux.HandleFunc("/api/register", h.mutating(h.limited(h.register)))
	mux.HandleFunc("/api/login", h.mutating(h.limited(h.login)))
	mux.HandleFunc("/api/game-login", h.mutating(h.limited(h.gameLogin))) // the launcher
	mux.HandleFunc("/api/logout", h.mutating(h.withAccount(h.logout)))
	mux.HandleFunc("/api/me", h.withAccount(h.me))
	mux.HandleFunc("/api/characters", h.characters)
	mux.HandleFunc("/api/characters/", h.character) // /api/characters/<token>
	mux.HandleFunc("/api/password", h.mutating(h.withAccount(h.asksPassword(h.password))))
	mux.HandleFunc("/api/delete", h.mutating(h.withAccount(h.asksPassword(h.deleteAccount))))
}

// siteCache lets browsers and the CDN keep art and fonts for a day, and
// makes them ask again for pages, styles and scripts: those must change
// together on a release, and embedded files carry no modification time.
func siteCache(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		cc := "no-cache"
		if strings.HasPrefix(r.URL.Path, "/img/") || strings.HasPrefix(r.URL.Path, "/fonts/") {
			cc = "public, max-age=86400"
		}
		w.Header().Set("Cache-Control", cc)
		next.ServeHTTP(w, r)
	})
}

// itemNames is items.json's id → name, for the account page.
var itemNames = func() map[string]string {
	raw, err := data.FS.ReadFile("items.json")
	if err != nil {
		panic(err) // embedded: a build without it is broken
	}
	var table struct {
		Items []struct{ ID, Name string }
	}
	if err := json.Unmarshal(raw, &table); err != nil {
		panic(err)
	}
	names := make(map[string]string, len(table.Items))
	for _, it := range table.Items {
		names[it.ID] = it.Name
	}
	return names
}()

// ---- middleware ------------------------------------------------------------

type accountCtx struct {
	id      string
	session string
}

func (h *Handler) mutating(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		csrf(next)(w, r)
	}
}

// csrf is mutating's header rule without its POST rule, for the PATCH and
// DELETE of /api/characters/<token> (the caller has checked the method).
func csrf(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Requested-With") == "" {
			http.Error(w, "missing X-Requested-With", http.StatusForbidden)
			return
		}
		next(w, r)
	}
}

// limited is the login/register bucket: burst 5, refill 1 per 5 s per address.
func (h *Handler) limited(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if !h.tries.Allow(gate.ClientIP(r), time.Now()) {
			http.Error(w, "slow down", http.StatusTooManyRequests)
			return
		}
		next(w, r)
	}
}

// asksPassword is the same bucket for the routes that ask a signed-in caller for
// the password again, per account: a session alone must not get to guess it.
func (h *Handler) asksPassword(next func(http.ResponseWriter, *http.Request, accountCtx)) func(http.ResponseWriter, *http.Request, accountCtx) {
	return func(w http.ResponseWriter, r *http.Request, a accountCtx) {
		if !h.tries.Allow("account "+a.id, time.Now()) {
			http.Error(w, "slow down", http.StatusTooManyRequests)
			return
		}
		next(w, r, a)
	}
}

func (h *Handler) withAccount(next func(http.ResponseWriter, *http.Request, accountCtx)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sid := bearer(r)
		if sid == "" {
			if c, err := r.Cookie(sessionCookie); err == nil {
				sid = c.Value
			}
		}
		if sid == "" {
			http.Error(w, "not logged in", http.StatusUnauthorized)
			return
		}
		accountID, err := h.Store.GetSession(r.Context(), sid, time.Now().UnixMilli())
		if err != nil {
			http.Error(w, "session lookup failed", http.StatusInternalServerError)
			return
		}
		if accountID == "" {
			http.Error(w, "not logged in", http.StatusUnauthorized)
			return
		}
		next(w, r, accountCtx{id: accountID, session: sid})
	}
}

// bearer is the game client's session: "Authorization: Bearer <id>". It
// wins over a cookie — a client that sends one meant it.
func bearer(r *http.Request) string {
	const prefix = "bearer "
	a := r.Header.Get("Authorization")
	if len(a) > len(prefix) && strings.EqualFold(a[:len(prefix)], prefix) {
		return strings.TrimSpace(a[len(prefix):])
	}
	return ""
}

// ---- handlers --------------------------------------------------------------

func (h *Handler) stats(w http.ResponseWriter, r *http.Request) {
	players, err := h.Store.CountPlayers(r.Context())
	if err != nil {
		http.Error(w, "stats unavailable", http.StatusInternalServerError)
		return
	}
	writeJSON(w, map[string]any{"players": players, "online": h.Online()})
}

type credsReq struct {
	Email    string `json:"email"`
	Password string `json:"password"`
}

func (h *Handler) register(w http.ResponseWriter, r *http.Request) {
	var req credsReq
	if !readJSON(w, r, &req) {
		return
	}
	req.Email = strings.ToLower(strings.TrimSpace(req.Email))
	if !strings.Contains(req.Email, "@") || len(req.Email) < 3 || len(req.Email) > 254 {
		http.Error(w, "that is not an email address", http.StatusBadRequest)
		return
	}
	if len(req.Password) < minPasswordLen {
		http.Error(w, "password too short (8 minimum)", http.StatusBadRequest)
		return
	}
	release := kdfGate(w)
	if release == nil {
		return
	}
	defer release()
	hash, err := hashPassword(req.Password)
	if err != nil {
		http.Error(w, "hashing failed", http.StatusInternalServerError)
		return
	}
	id, err := randomHex()
	if err != nil {
		http.Error(w, "id failed", http.StatusInternalServerError)
		return
	}
	err = h.Store.CreateAccount(r.Context(), &store.Account{
		ID: id, Email: req.Email, PwHash: hash, CreatedMs: time.Now().UnixMilli(),
	})
	if errors.Is(err, store.ErrEmailTaken) {
		http.Error(w, "email already registered", http.StatusConflict)
		return
	}
	if err != nil {
		http.Error(w, "registration failed", http.StatusInternalServerError)
		return
	}
	h.startSession(w, r, id)
}

func (h *Handler) login(w http.ResponseWriter, r *http.Request) {
	if acc := h.verifyLogin(w, r); acc != nil {
		h.startSession(w, r, acc.ID)
	}
}

// verifyLogin is the shared check behind login and game-login: the account
// on success, nil after it has written the error.
func (h *Handler) verifyLogin(w http.ResponseWriter, r *http.Request) *store.Account {
	var req credsReq
	if !readJSON(w, r, &req) {
		return nil
	}
	acc, err := h.Store.GetAccountByEmail(r.Context(), strings.ToLower(strings.TrimSpace(req.Email)))
	if err != nil {
		http.Error(w, "login failed", http.StatusInternalServerError)
		return nil
	}
	release := kdfGate(w)
	if release == nil {
		return nil
	}
	defer release()
	// One code path for wrong email and wrong password: verify against a
	// dummy hash when the account is absent, so timing does not say which.
	hash := dummyHash
	if acc != nil {
		hash = acc.PwHash
	}
	if !verifyPassword(req.Password, hash) || acc == nil {
		http.Error(w, "wrong email or password", http.StatusUnauthorized)
		return nil
	}
	return acc
}

// gameLogin is the launcher's sign-in: the site's session row, returned in
// the body for an Authorization header instead of set as a cookie. It mints
// nothing: a new account has no characters and the character select
// creates the first (GDD "Character select").
func (h *Handler) gameLogin(w http.ResponseWriter, r *http.Request) {
	acc := h.verifyLogin(w, r)
	if acc == nil {
		return
	}
	sid, ok := h.newSession(w, r, acc.ID)
	if !ok {
		return
	}
	writeJSON(w, map[string]any{"session": sid, "name": acc.Email})
}

// mintCharacter makes a character the way a guest starts (NewPlayer), owned
// from its first INSERT: one PutPlayer with AccountID set, so a name the
// index refuses leaves no orphan row. store.ErrNameTaken passes through.
func (h *Handler) mintCharacter(ctx context.Context, acc *store.Account, name, body, hair, skin, suit string) (store.Player, error) {
	token, err := randomHex()
	if err != nil {
		return store.Player{}, err
	}
	p := h.NewPlayer(token, name)
	p.Body = body
	p.Hair = hair
	p.Skin, p.Suit = skin, suit
	p.AccountID = acc.ID
	// The select lists characters oldest first (created_ms, then the random
	// token). Two creates in one millisecond would tie and come back in token
	// order, so a new character is stamped strictly after the account's newest.
	existing, err := h.Store.AccountPlayers(ctx, acc.ID)
	if err != nil {
		return store.Player{}, err
	}
	p.CreatedMs = time.Now().UnixMilli()
	for _, e := range existing {
		if e.CreatedMs >= p.CreatedMs {
			p.CreatedMs = e.CreatedMs + 1
		}
	}
	create := h.Store.CreateTrainee
	if h.SkipNewTraining {
		create = h.Store.PutPlayer
	}
	if err := create(ctx, &p); err != nil {
		return store.Player{}, err
	}
	if h.Created != nil {
		h.Created(p)
	}
	return p, nil
}

func (h *Handler) startSession(w http.ResponseWriter, r *http.Request, accountID string) {
	sid, ok := h.newSession(w, r, accountID)
	if !ok {
		return
	}
	http.SetCookie(w, &http.Cookie{
		Name:     sessionCookie,
		Value:    sid,
		Path:     "/",
		MaxAge:   int(sessionTTL.Seconds()),
		HttpOnly: true,
		SameSite: http.SameSiteStrictMode,
		// Secure when the CLIENT's leg is TLS — Cloudflare terminates and
		// forwards the scheme; plain LAN http keeps working without it.
		Secure: r.TLS != nil || r.Header.Get("X-Forwarded-Proto") == "https",
	})
	writeJSON(w, map[string]any{"ok": true})
}

// newSession writes the web_session row; false after it has written the
// error.
func (h *Handler) newSession(w http.ResponseWriter, r *http.Request, accountID string) (string, bool) {
	sid, err := randomHex()
	if err != nil {
		http.Error(w, "session failed", http.StatusInternalServerError)
		return "", false
	}
	now := time.Now()
	if err := h.Store.CreateSession(r.Context(), sid, accountID,
		now.UnixMilli(), now.Add(sessionTTL).UnixMilli()); err != nil {
		http.Error(w, "session failed", http.StatusInternalServerError)
		return "", false
	}
	return sid, true
}

func (h *Handler) logout(w http.ResponseWriter, r *http.Request, a accountCtx) {
	if err := h.Store.DeleteSession(r.Context(), a.session); err != nil {
		http.Error(w, "logout failed", http.StatusInternalServerError)
		return
	}
	http.SetCookie(w, &http.Cookie{Name: sessionCookie, Value: "", Path: "/", MaxAge: -1})
	writeJSON(w, map[string]any{"ok": true})
}

func (h *Handler) me(w http.ResponseWriter, r *http.Request, a accountCtx) {
	acc, err := h.Store.GetAccount(r.Context(), a.id)
	if err != nil || acc == nil {
		http.Error(w, "account lookup failed", http.StatusInternalServerError)
		return
	}
	players, err := h.Store.AccountPlayers(r.Context(), a.id)
	if err != nil {
		http.Error(w, "player lookup failed", http.StatusInternalServerError)
		return
	}
	type playerView struct {
		Name      string       `json:"name"`
		Body      string       `json:"body"`
		Hair      string       `json:"hair"`
		Skin      string       `json:"skin"`
		Suit      string       `json:"suit"`
		Credits   int64        `json:"credits"`
		Inventory store.Stacks `json:"inventory"`
		LastSeen  int64        `json:"last_seen_ms"`
	}
	views := make([]playerView, 0, len(players))
	names := map[string]string{} // item id → display name, for what is listed
	for _, p := range players {
		for _, it := range p.Inventory {
			if n := itemNames[it.Item]; n != "" {
				names[it.Item] = n
			}
		}
		views = append(views, playerView{Name: p.Name, Body: p.Body, Hair: p.Hair, Skin: p.Skin, Suit: p.Suit, Credits: p.Credits,
			Inventory: p.Inventory, LastSeen: p.UpdatedMs})
	}
	writeJSON(w, map[string]any{"email": acc.Email, "players": views, "names": names})
}

// characterView is one row of GET and POST /api/characters.
type characterView struct {
	Token    string `json:"token"`
	Name     string `json:"name"`
	Body     string `json:"body"`
	Hair     string `json:"hair"`
	Skin     string `json:"skin"`
	Suit     string `json:"suit"`
	Credits  int64  `json:"credits"`
	LastSeen int64  `json:"last_seen_ms"`
}

// viewCharacter shows p to its account. key is what opens it (Store.LoginKeys):
// the only name of it that leaves the server.
func viewCharacter(p store.Player, key string) characterView {
	return characterView{Token: key, Name: p.Name, Body: p.Body, Hair: p.Hair,
		Skin: p.Skin, Suit: p.Suit, Credits: p.Credits, LastSeen: p.UpdatedMs}
}

// characters is GET (list) and POST (create) on one path; POST keeps the
// CSRF header rule every mutating route has.
func (h *Handler) characters(w http.ResponseWriter, r *http.Request) {
	switch r.Method {
	case http.MethodGet:
		h.withAccount(h.listCharacters)(w, r)
	case http.MethodPost:
		h.mutating(h.withAccount(h.createCharacter))(w, r)
	default:
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
	}
}

func (h *Handler) listCharacters(w http.ResponseWriter, r *http.Request, a accountCtx) {
	players, err := h.Store.AccountPlayers(r.Context(), a.id) // oldest first
	if err != nil {
		http.Error(w, "character lookup failed", http.StatusInternalServerError)
		return
	}
	keys, err := h.Store.LoginKeys(r.Context(), a.id) // after the rows: a new character has one
	if err != nil {
		http.Error(w, "character lookup failed", http.StatusInternalServerError)
		return
	}
	out := make([]characterView, 0, len(players))
	for _, p := range players {
		out = append(out, viewCharacter(p, keys[p.Token]))
	}
	writeJSON(w, out)
}

func (h *Handler) createCharacter(w http.ResponseWriter, r *http.Request, a accountCtx) {
	var req struct {
		Name string `json:"name"`
		Body string `json:"body"`
		Hair string `json:"hair"` // optional: "" is hair.none
		Skin string `json:"skin"` // optional: "" is skin.01
		Suit string `json:"suit"` // optional: "" is suit.slate
	}
	if !readJSON(w, r, &req) {
		return
	}
	// SanitizeName turns an empty name into "Player 0"; that is not a pick.
	name := server.SanitizeName(req.Name, 0)
	if !nameOK(name) || (name == server.SanitizeName("", 0) && strings.TrimSpace(req.Name) != name) {
		http.Error(w, "bad name", http.StatusBadRequest)
		return
	}
	req.Body = playerBody(req.Body)
	if !validBody(req.Body) {
		http.Error(w, "bad body", http.StatusBadRequest)
		return
	}
	if req.Hair == "" {
		req.Hair = store.DefaultHair
	}
	if !hairs[req.Hair] {
		http.Error(w, "bad hair", http.StatusBadRequest)
		return
	}
	if req.Skin == "" {
		req.Skin = store.DefaultSkin
	}
	if !skins[req.Skin] {
		http.Error(w, "bad skin", http.StatusBadRequest)
		return
	}
	if req.Suit == "" {
		req.Suit = store.DefaultSuit
	}
	if !suits[req.Suit] {
		http.Error(w, "bad suit", http.StatusBadRequest)
		return
	}
	ctx := r.Context()
	taken, err := h.Store.CharacterNameTaken(ctx, name)
	if err != nil {
		http.Error(w, "name check failed", http.StatusInternalServerError)
		return
	}
	if taken {
		http.Error(w, "name taken", http.StatusConflict)
		return
	}
	// Count-then-insert can race to six under two simultaneous creates;
	// harmless, and the next create is refused again.
	n, err := h.Store.CountAccountPlayers(ctx, a.id)
	if err != nil {
		http.Error(w, "count failed", http.StatusInternalServerError)
		return
	}
	if n >= maxCharacters {
		http.Error(w, "character limit", http.StatusConflict)
		return
	}
	acc, err := h.Store.GetAccount(ctx, a.id)
	if err != nil || acc == nil {
		http.Error(w, "account lookup failed", http.StatusInternalServerError)
		return
	}
	p, err := h.mintCharacter(ctx, acc, name, req.Body, req.Hair, req.Skin, req.Suit)
	if errors.Is(err, store.ErrNameTaken) { // the index caught a racing create
		http.Error(w, "name taken", http.StatusConflict)
		return
	}
	if err != nil {
		http.Error(w, "character mint failed", http.StatusInternalServerError)
		return
	}
	writeJSON(w, viewCharacter(p, p.Token)) // a new one has no other key yet
}

// character is PATCH (edit) and DELETE on /api/characters/<token>
// (Phase 18), with every mutating route's CSRF header rule.
func (h *Handler) character(w http.ResponseWriter, r *http.Request) {
	switch r.Method {
	case http.MethodPatch:
		csrf(h.withAccount(h.editCharacter))(w, r)
	case http.MethodDelete:
		csrf(h.withAccount(h.deleteCharacter))(w, r)
	default:
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
	}
}

// ownCharacter reads the path's token and its row; nil after it has
// written the error. Another account's token and an unknown one are the
// same 404, so a token cannot be probed.
func (h *Handler) ownCharacter(w http.ResponseWriter, r *http.Request, a accountCtx) *store.Player {
	key := strings.TrimPrefix(r.URL.Path, "/api/characters/")
	if key == "" || strings.Contains(key, "/") {
		http.Error(w, "no such character", http.StatusNotFound)
		return nil
	}
	var row *store.Player
	token, err := h.Store.TokenOf(r.Context(), key)
	if err == nil && token != "" {
		row, err = h.Store.GetPlayer(r.Context(), token)
	}
	if err != nil {
		http.Error(w, "character lookup failed", http.StatusInternalServerError)
		return nil
	}
	if row == nil || row.AccountID != a.id {
		http.Error(w, "no such character", http.StatusNotFound)
		return nil
	}
	return row
}

// Legacy clients may still send a Vanguard selection. Only NPCs use those assets now.
func playerBody(id string) string {
	switch id {
	case "char.ubc":
		return "char.player~B082008"
	case "char.ubc.f":
		return "char.player.f~C021049"
	}
	return id
}

// Builds encode a frame and two integer percentages. Lean is the remainder.
func validBody(id string) bool {
	if bodies[id] {
		return true
	}
	base, v, ok := strings.Cut(id, "~")
	if !ok || len(v) != 7 || !(base == "char.player" && (v[0] == 'B' || v[0] == 'D') || base == "char.player.f" && v[0] == 'C') {
		return false
	}
	for _, c := range v[1:] {
		if c < '0' || c > '9' {
			return false
		}
	}
	value := func(s string) int { return int(s[0]-'0')*100 + int(s[1]-'0')*10 + int(s[2]-'0') }
	return value(v[1:4])+value(v[4:]) <= 100
}

// editCharacter changes name, hair, skin and/or suit with create's rules; an omitted
// or empty field is unchanged, and a character may keep (or re-case) its
// own name. The base model remains fixed.
func (h *Handler) editCharacter(w http.ResponseWriter, r *http.Request, a accountCtx) {
	var req struct {
		Build string `json:"build"`
		Name  string `json:"name"`
		Hair  string `json:"hair"`
		Skin  string `json:"skin"`
		Suit  string `json:"suit"`
	}
	if !readJSON(w, r, &req) {
		return
	}
	row := h.ownCharacter(w, r, a)
	if row == nil {
		return
	}
	ctx := r.Context()
	// The client sends a character's own body back with every edit; an old
	// plain Colonist keeps it, but nobody can go back to one.
	if req.Build != "" && req.Build != row.Body {
		base, _, _ := strings.Cut(playerBody(row.Body), "~")
		next, _, _ := strings.Cut(req.Build, "~")
		if base != next || bodies[req.Build] || !validBody(req.Build) {
			http.Error(w, "bad build", http.StatusBadRequest)
			return
		}
		row.Body = req.Build
	}
	name, hair, skin, suit := row.Name, row.Hair, row.Skin, row.Suit
	if req.Name != "" {
		name = server.SanitizeName(req.Name, 0)
		if !nameOK(name) || (name == server.SanitizeName("", 0) && strings.TrimSpace(req.Name) != name) {
			http.Error(w, "bad name", http.StatusBadRequest)
			return
		}
	}
	if req.Hair != "" {
		if !hairs[req.Hair] {
			http.Error(w, "bad hair", http.StatusBadRequest)
			return
		}
		hair = req.Hair
	}
	if req.Skin != "" {
		if !skins[req.Skin] {
			http.Error(w, "bad skin", http.StatusBadRequest)
			return
		}
		skin = req.Skin
	}
	if req.Suit != "" {
		if !suits[req.Suit] {
			http.Error(w, "bad suit", http.StatusBadRequest)
			return
		}
		suit = req.Suit
	}
	if !strings.EqualFold(name, row.Name) {
		taken, err := h.Store.CharacterNameTaken(ctx, name)
		if err != nil {
			http.Error(w, "name check failed", http.StatusInternalServerError)
			return
		}
		if taken {
			http.Error(w, "name taken", http.StatusConflict)
			return
		}
	}
	edit := h.Store.EditCharacter
	if h.Edit != nil {
		edit = h.Edit
	}
	if err := edit(ctx, row.Token, name, hair, skin, suit, row.Body); err != nil {
		if errors.Is(err, mesh.ErrHeld) {
			http.Error(w, "character is in the game", http.StatusConflict)
			return
		}
		if errors.Is(err, store.ErrNameTaken) { // the index caught a racing edit
			http.Error(w, "name taken", http.StatusConflict)
			return
		}
		http.Error(w, "edit failed", http.StatusInternalServerError)
		return
	}
	if h.Retag != nil {
		h.Retag(row.Token, name, hair, skin, suit, row.Body)
		// A live save that snapshotted the old row may have landed after
		// the edit; Retag waited it out, so write the edit once more.
		if err := h.Store.EditCharacter(ctx, row.Token, name, hair, skin, suit, row.Body); err != nil {
			log.Printf("web: edit sweep: %v", err)
		}
	}
	got, err := h.Store.GetPlayer(ctx, row.Token)
	if err != nil || got == nil {
		http.Error(w, "character lookup failed", http.StatusInternalServerError)
		return
	}
	writeJSON(w, viewCharacter(*got, strings.TrimPrefix(r.URL.Path, "/api/characters/")))
}

// deleteCharacter removes one owned character and kicks a live session of
// it the way an account delete does; the account's other characters stay.
func (h *Handler) deleteCharacter(w http.ResponseWriter, r *http.Request, a accountCtx) {
	row := h.ownCharacter(w, r, a)
	if row == nil {
		return
	}
	if h.Leave != nil {
		h.Leave(r.Context(), []string{row.Token})
	}
	if err := h.Store.DeletePlayer(r.Context(), row.Token); err != nil {
		http.Error(w, "delete failed", http.StatusInternalServerError)
		return
	}
	if h.Kick != nil {
		h.Kick([]string{row.Token})
		// A save in flight when the delete committed can re-INSERT the
		// row; Kick waited it out, so sweep once more.
		if err := h.Store.DeletePlayer(r.Context(), row.Token); err != nil {
			log.Printf("web: character delete sweep: %v", err)
		}
	}
	writeJSON(w, map[string]any{"ok": true})
}

// nameOK is the character-name rule after SanitizeName: 3–16 runes of
// letters, digits, space, hyphen and apostrophe; no edge or double spaces.
func nameOK(name string) bool {
	if n := utf8.RuneCountInString(name); n < 3 || n > 16 {
		return false
	}
	if strings.TrimSpace(name) != name || strings.Contains(name, "  ") {
		return false
	}
	for _, c := range name {
		if !unicode.IsLetter(c) && !unicode.IsDigit(c) && c != ' ' && c != '-' && c != '\'' {
			return false
		}
	}
	return true
}

func (h *Handler) password(w http.ResponseWriter, r *http.Request, a accountCtx) {
	var req struct {
		Old string `json:"old"`
		New string `json:"new"`
	}
	if !readJSON(w, r, &req) {
		return
	}
	release := kdfGate(w)
	if release == nil {
		return
	}
	defer release()
	acc, err := h.Store.GetAccount(r.Context(), a.id)
	if err != nil || acc == nil || !verifyPassword(req.Old, acc.PwHash) {
		http.Error(w, "wrong password", http.StatusUnauthorized)
		return
	}
	if len(req.New) < minPasswordLen {
		http.Error(w, "password too short (8 minimum)", http.StatusBadRequest)
		return
	}
	hash, err := hashPassword(req.New)
	if err != nil {
		http.Error(w, "hashing failed", http.StatusInternalServerError)
		return
	}
	if err := h.Store.SetPassword(r.Context(), a.id, hash, a.session); err != nil {
		http.Error(w, "change failed", http.StatusInternalServerError)
		return
	}
	if h.End != nil {
		keys, err := h.Store.LoginKeys(r.Context(), a.id)
		if err != nil {
			log.Printf("web: ending the sessions after a new password: %v", err)
		}
		h.End(r.Context(), slices.Collect(maps.Keys(keys)))
	}
	writeJSON(w, map[string]any{"ok": true})
}

func (h *Handler) deleteAccount(w http.ResponseWriter, r *http.Request, a accountCtx) {
	var req struct {
		Password string `json:"password"`
	}
	if !readJSON(w, r, &req) {
		return
	}
	release := kdfGate(w)
	if release == nil {
		return
	}
	defer release()
	acc, err := h.Store.GetAccount(r.Context(), a.id)
	if err != nil || acc == nil || !verifyPassword(req.Password, acc.PwHash) {
		http.Error(w, "wrong password", http.StatusUnauthorized)
		return
	}
	if h.Leave != nil {
		all, err := h.Store.AccountPlayers(r.Context(), a.id)
		if err != nil {
			http.Error(w, "delete failed", http.StatusInternalServerError)
			return
		}
		var leaving []string
		for _, p := range all {
			leaving = append(leaving, p.Token)
		}
		h.Leave(r.Context(), leaving)
	}
	tokens, err := h.Store.DeleteAccount(r.Context(), a.id)
	if err != nil {
		http.Error(w, "delete failed", http.StatusInternalServerError)
		return
	}
	if h.Kick != nil && len(tokens) > 0 {
		h.Kick(tokens)
		// A save already in flight when the delete committed can still
		// land after it; Kick waited it out, so sweep once more (the
		// cascade is idempotent and the zombie keeps its account_id).
		if _, err := h.Store.DeleteAccount(r.Context(), a.id); err != nil {
			log.Printf("web: delete sweep: %v", err)
		}
	}
	http.SetCookie(w, &http.Cookie{Name: sessionCookie, Value: "", Path: "/", MaxAge: -1})
	writeJSON(w, map[string]any{"ok": true})
}

// ---- plumbing --------------------------------------------------------------

func readJSON(w http.ResponseWriter, r *http.Request, v any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 4096)
	if err := json.NewDecoder(r.Body).Decode(v); err != nil {
		http.Error(w, "bad request body", http.StatusBadRequest)
		return false
	}
	return true
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}
