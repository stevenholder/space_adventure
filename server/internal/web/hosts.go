package web

// The public names (deploy/prod/25-ingress.yaml): pages live on one of them,
// the others send a visitor there. Game traffic (/ws, /api/*, /version,
// /healthz, /download/*) is routed before this and answers on every name,
// and any other host (kind, the LAN, a test server) just gets the site.

import (
	"net"
	"net/http"
	"strings"
)

const siteOrigin = "https://sunwarddivide.com"

var pageRedirectHosts = map[string]bool{
	"www.sunwarddivide.com": true,
	"api.sunwarddivide.com": true,
}

func pagesOnSiteHost(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		host := r.Host
		if h, _, err := net.SplitHostPort(host); err == nil {
			host = h
		}
		if pageRedirectHosts[strings.ToLower(host)] {
			http.Redirect(w, r, siteOrigin+r.URL.RequestURI(), http.StatusMovedPermanently)
			return
		}
		next.ServeHTTP(w, r)
	})
}
