package updater

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestNewer(t *testing.T) {
	cases := []struct {
		a, b string
		want bool
	}{
		{"0.1.28", "0.1.27", true}, {"0.2.0", "0.1.99", true}, {"1.0.0", "0.9.9", true},
		{"0.1.27", "0.1.27", false}, {"0.1.26", "0.1.27", false}, {"0.1.28", "dev", false},
		{"0.1.28", "dev-abc1234", false}, {"v0.1.30", "0.1.29", true}, {"garbage", "0.1.1", false},
	}
	for _, c := range cases {
		if got := Newer(c.a, c.b); got != c.want {
			t.Errorf("Newer(%q, %q) = %v", c.a, c.b, got)
		}
	}
}

func TestWindow(t *testing.T) {
	at := func(h int) time.Time { return time.Date(2026, 12, 3, h, 30, 0, 0, time.Local) }
	if InWindow(at(1)) || !InWindow(at(2)) || !InWindow(at(4)) || InWindow(at(5)) || InWindow(at(14)) {
		t.Fatal("the night window is 02:00–05:00")
	}
}

// A fake GitHub: the release, the exe (a script that answers "version") and SHA256SUMS.
func fakeGitHub(t *testing.T, exe []byte, sums string, withAssets bool) *httptest.Server {
	var srv *httptest.Server
	srv = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/repos/" + Repo + "/releases/latest":
			assets := ""
			if withAssets {
				assets = fmt.Sprintf(`{"name":"vitrine-agent.exe","browser_download_url":"%[1]s/dl/exe"},{"name":"SHA256SUMS","browser_download_url":"%[1]s/dl/sums"}`, srv.URL)
			}
			fmt.Fprintf(w, `{"tag_name":"v0.1.30","html_url":"https://github.com/x","published_at":"2026-12-03T10:00:00Z","assets":[%s]}`, assets)
		case "/dl/exe":
			_, _ = w.Write(exe)
		case "/dl/sums":
			_, _ = w.Write([]byte(sums))
		default:
			http.NotFound(w, r)
		}
	}))
	t.Cleanup(srv.Close)
	return srv
}

func TestCheckAndStage(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("uses a shell script as the fake exe")
	}
	exe := []byte("#!/bin/sh\necho 0.1.30\n")
	sum := sha256.Sum256(exe)
	sums := hex.EncodeToString(sum[:]) + "  vitrine-agent.exe\n" + strings.Repeat("0", 64) + "  vitrine-tray.exe\n"

	// Release created but its files not uploaded yet: not offered.
	srv := fakeGitHub(t, exe, sums, false)
	u := &Updater{Current: "0.1.27", Dir: t.TempDir(), APIBase: srv.URL}
	st, err := u.Check(context.Background())
	if err != nil || st.Latest != "0.1.30" || st.Available {
		t.Fatalf("without files the release isn't available yet: %+v %v", st, err)
	}

	srv = fakeGitHub(t, exe, sums, true)
	u.APIBase = srv.URL
	if st, _ = u.Check(context.Background()); !st.Available {
		t.Fatalf("0.1.30 should be offered to 0.1.27: %+v", st)
	}
	path, err := u.Stage(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	if got, _ := os.ReadFile(path); string(got) != string(exe) || filepath.Base(path) != ExeName {
		t.Fatalf("staged the wrong file: %s", path)
	}

	// A damaged download is refused.
	bad := fakeGitHub(t, []byte("#!/bin/sh\necho 0.1.30 # changed\n"), sums, true)
	u.APIBase = bad.URL
	_, _ = u.Check(context.Background())
	if _, err := u.Stage(context.Background()); err == nil || !strings.Contains(err.Error(), "damaged") {
		t.Fatalf("a wrong checksum must be refused, got %v", err)
	}

	// An exe that says another version is refused.
	liar := []byte("#!/bin/sh\necho 0.0.1\n")
	ls := sha256.Sum256(liar)
	srv = fakeGitHub(t, liar, hex.EncodeToString(ls[:])+"  vitrine-agent.exe\n", true)
	u.APIBase = srv.URL
	_, _ = u.Check(context.Background())
	if _, err := u.Stage(context.Background()); err == nil || !strings.Contains(err.Error(), "says it is") {
		t.Fatalf("a wrong version must be refused, got %v", err)
	}

	// The same version is not offered.
	u.Current = "0.1.30"
	if st, _ = u.Check(context.Background()); st.Available {
		t.Fatal("the same version is not an update")
	}
}
