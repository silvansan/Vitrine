package web

import (
	"context"
	"net"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestFromThisPC(t *testing.T) {
	for _, c := range []struct {
		remote, local string
		want          bool
	}{
		{"127.0.0.1:5000", "127.0.0.1", true},
		{"[::1]:5000", "::1", true},
		{"192.168.10.13:5000", "192.168.10.13", true},
		{"[::ffff:192.168.10.13]:5000", "192.168.10.13", true},
		{"192.168.10.40:5000", "192.168.10.13", false},
		{"nonsense", "192.168.10.13", false},
	} {
		r := httptest.NewRequest("GET", "/companion", nil)
		r.RemoteAddr = c.remote
		r = r.WithContext(context.WithValue(r.Context(), http.LocalAddrContextKey, &net.TCPAddr{IP: net.ParseIP(c.local), Port: 8090}))
		if got := fromThisPC(r); got != c.want {
			t.Errorf("from %s to %s: got %v, want %v", c.remote, c.local, got, c.want)
		}
	}
	r := httptest.NewRequest("GET", "/companion", nil)
	r.RemoteAddr = "192.168.10.13:5000"
	if fromThisPC(r) {
		t.Error("no local address known: must be refused")
	}
}
