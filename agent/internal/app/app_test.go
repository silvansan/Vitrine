package app

import (
	"path/filepath"
	"testing"

	"github.com/silvansan/vitrine/agent/internal/config"
)

// The first heartbeat can run before the web server listens; it crashed the agent.
func TestScreensBeforeListening(t *testing.T) {
	cfg, err := config.Load(filepath.Join(t.TempDir(), "config.json"))
	if err != nil {
		t.Fatal(err)
	}
	a, err := New(cfg)
	if err != nil {
		t.Fatal(err)
	}
	if got := a.Web.Screens(); len(got) != 0 {
		t.Fatalf("got %v, want no tablets", got)
	}
}
