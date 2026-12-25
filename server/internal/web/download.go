package web

// /download/windows and /download/linux: a stable link to the newest
// release's installer at the downloads address (tools/release/downloads.sh).
//
// Until a release has been published there, and whenever it does not answer,
// the GitHub releases, which deploy.yml still publishes too (#527). GitHub's
// own releases/latest/download/... skips pre-releases, and there is nothing
// else, so that lookup is ours as well.

import (
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"slices"
	"strings"
	"sync"
	"time"
)

const (
	downloadsURL = "https://downloads.sunwarddivide.com"
	releasesRepo = "stevenholder/space_adventure"
)

type installer struct {
	name string // as deploy.yml's Velopack pack step publishes it
	feed string // the Velopack feed of its channel
}

var installers = map[string]installer{
	"windows": {"SpaceAdventure-win-Setup.exe", "releases.win.json"},
	"linux":   {"SpaceAdventure.AppImage", "releases.linux.json"},
}

type ghAsset struct {
	Name        string `json:"name"`
	DownloadURL string `json:"browser_download_url"`
}

type ghRelease struct {
	Draft     bool      `json:"draft"`
	Published time.Time `json:"published_at"`
	Assets    []ghAsset `json:"assets"`
}

type downloads struct {
	base string // downloadsURL, a fake in tests
	api  string // https://api.github.com, a fake in tests
	http *http.Client

	mu       sync.Mutex
	links    map[string]link // by installer name
	releases []ghRelease
	fetched  time.Time
}

// link is what a lookup at the downloads address gave: "" for nothing there.
type link struct {
	url     string
	fetched time.Time
}

func newDownloads() *downloads {
	return &downloads{
		base:  downloadsURL,
		api:   "https://api.github.com",
		http:  &http.Client{Timeout: 10 * time.Second},
		links: map[string]link{},
	}
}

// published is the installer's address at the downloads address, "" when no
// release is there or it does not answer; either is kept a minute. The file
// keeps its name from release to release and Cloudflare caches it, so the
// link carries the version: a new release is a new address.
func (d *downloads) published(in installer) string {
	d.mu.Lock()
	defer d.mu.Unlock()
	if l, ok := d.links[in.name]; ok && time.Since(l.fetched) < time.Minute {
		return l.url
	}
	url := ""
	if v, err := d.newest(in.feed); err != nil {
		log.Printf("download: %s: %v (using the GitHub releases)", in.feed, err)
	} else {
		url = d.base + "/" + in.name + "?v=" + v
	}
	d.links[in.name] = link{url, time.Now()}
	return url
}

// newest is the highest x.y.z version a Velopack feed names.
func (d *downloads) newest(feed string) (string, error) {
	resp, err := d.http.Get(d.base + "/" + feed)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", errors.New(resp.Status)
	}
	var f struct {
		Assets []struct{ Version string }
	}
	if err := json.NewDecoder(resp.Body).Decode(&f); err != nil {
		return "", err
	}
	best, top := "", [3]int{-1}
	for _, a := range f.Assets {
		var v [3]int
		if _, err := fmt.Sscanf(a.Version, "%d.%d.%d", &v[0], &v[1], &v[2]); err != nil {
			continue
		}
		if slices.Compare(v[:], top[:]) > 0 {
			best, top = fmt.Sprintf("%d.%d.%d", v[0], v[1], v[2]), v
		}
	}
	if best == "" {
		return "", errors.New("names no release")
	}
	return best, nil
}

// list is the newest releases, cached five minutes: a visitor per click
// would burn the 60/h anonymous API budget fast.
func (d *downloads) list() ([]ghRelease, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	if d.releases != nil && time.Since(d.fetched) < 5*time.Minute {
		return d.releases, nil
	}
	resp, err := d.http.Get(d.api + "/repos/" + releasesRepo + "/releases?per_page=20")
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, errors.New("github releases: " + resp.Status)
	}
	var rs []ghRelease
	if err := json.NewDecoder(resp.Body).Decode(&rs); err != nil {
		return nil, err
	}
	d.releases, d.fetched = rs, time.Now()
	return rs, nil
}

// resolve is where to send the visitor for the newest release carrying name.
func (d *downloads) resolve(name string) (string, error) {
	rs, err := d.list()
	if err != nil {
		return "", err
	}
	// Not GitHub's list order: it is not by date (same-day tags come back
	// shuffled), so take the latest published release that has the asset.
	var url string
	var newest time.Time
	for _, r := range rs {
		if r.Draft || !r.Published.After(newest) {
			continue
		}
		for _, a := range r.Assets {
			if a.Name == name {
				url, newest = a.DownloadURL, r.Published
			}
		}
	}
	if url == "" {
		return "", errors.New("no release carries " + name)
	}
	return url, nil
}

func (d *downloads) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	in, ok := installers[strings.TrimPrefix(r.URL.Path, "/download/")]
	if !ok {
		http.NotFound(w, r)
		return
	}
	if url := d.published(in); url != "" {
		http.Redirect(w, r, url, http.StatusFound)
		return
	}
	url, err := d.resolve(in.name)
	if err != nil {
		http.Error(w, "download unavailable right now: "+err.Error(), http.StatusBadGateway)
		return
	}
	http.Redirect(w, r, url, http.StatusFound)
}
