package web

import (
	"net/http"
	"testing"
)

func TestPagesOnSiteHost(t *testing.T) {
	ts, _ := newTestSite(t)
	c := &http.Client{CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	for _, tc := range []struct {
		host, path string
		code       int
		to         string
	}{
		{"sunwarddivide.com", "/", 200, ""},
		{"localhost:18080", "/login.html", 200, ""},
		{"www.sunwarddivide.com", "/login.html?a=1", 301, "https://sunwarddivide.com/login.html?a=1"},
		{"API.sunwarddivide.com:443", "/", 301, "https://sunwarddivide.com/"},
		{"api.sunwarddivide.com", "/%2F%2Fevil.example/", 301, "https://sunwarddivide.com/%2F%2Fevil.example/"},
		{"api.sunwarddivide.com", "/api/stats", 200, ""},
		{"api.sunwarddivide.com", "/api/me", 401, ""},
	} {
		req, err := http.NewRequest("GET", ts.URL+tc.path, nil)
		if err != nil {
			t.Fatal(err)
		}
		req.Host = tc.host
		r, err := c.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		r.Body.Close()
		if r.StatusCode != tc.code || r.Header.Get("Location") != tc.to {
			t.Errorf("%s%s = %d %q, want %d %q", tc.host, tc.path, r.StatusCode, r.Header.Get("Location"), tc.code, tc.to)
		}
	}
}
