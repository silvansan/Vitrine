// Package updater keeps the agent up to date from the GitHub releases of Vitrine.
//
// It finds the latest release, downloads vitrine-agent.exe next to the data folder, checks it
// against the release's SHA256SUMS and that it runs ("version"), then hands over to it
// ("apply-update"): the new exe stops the service, swaps the files, starts the service and
// puts the old exe back if the new one doesn't start.
package updater

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Repo is where the releases are.
const Repo = "silvansan/Vitrine"

// ExeName is the asset to install.
const ExeName = "vitrine-agent.exe"

// State is what the settings page shows.
type State struct {
	Current     string    `json:"current"`
	Latest      string    `json:"latest"`
	Available   bool      `json:"available"`
	Newer       bool      `json:"newer"` // a newer version exists (maybe not installable yet)
	ReleaseURL  string    `json:"release_url"`
	Published   time.Time `json:"published"`
	CheckedAt   time.Time `json:"checked_at"`
	Error       string    `json:"error"`
	Installing  bool      `json:"installing"`
	Mode        string    `json:"mode"` // "auto" or "manual"
	LastResult  string    `json:"last_result"`
	Unsupported string    `json:"unsupported,omitempty"` // why this agent can't update itself
}

// Updater checks and stages new versions. Install is done by the caller (see Apply).
type Updater struct {
	Current string       // this agent's version ("dev" never updates)
	Dir     string       // where downloads are staged
	HTTP    *http.Client // nil = default with timeouts
	APIBase string       // https://api.github.com (tests change it)

	mu      sync.Mutex
	state   State
	release *release
}

type release struct {
	Tag       string    `json:"tag_name"`
	HTMLURL   string    `json:"html_url"`
	Published time.Time `json:"published_at"`
	Draft     bool      `json:"draft"`
	Pre       bool      `json:"prerelease"`
	Assets    []struct {
		Name string `json:"name"`
		URL  string `json:"browser_download_url"`
	} `json:"assets"`
}

func (u *Updater) client() *http.Client {
	if u.HTTP != nil {
		return u.HTTP
	}
	return &http.Client{Timeout: 10 * time.Minute}
}

// State returns the last known state.
func (u *Updater) State() State {
	u.mu.Lock()
	defer u.mu.Unlock()
	s := u.state
	s.Current = u.Current
	return s
}

// SetState changes fields the caller owns (mode, installing, last result).
func (u *Updater) SetState(f func(*State)) {
	u.mu.Lock()
	defer u.mu.Unlock()
	f(&u.state)
}

// Check asks GitHub for the latest release.
func (u *Updater) Check(ctx context.Context) (State, error) {
	base := u.APIBase
	if base == "" {
		base = "https://api.github.com"
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, base+"/repos/"+Repo+"/releases/latest", nil)
	if err != nil {
		return u.State(), err
	}
	req.Header.Set("Accept", "application/vnd.github+json")
	req.Header.Set("User-Agent", "vitrine-agent/"+u.Current)
	resp, err := u.client().Do(req)
	if err == nil && resp.StatusCode != http.StatusOK {
		resp.Body.Close()
		err = fmt.Errorf("GitHub answered %s", resp.Status)
	}
	if err != nil {
		u.SetState(func(s *State) { s.Error = "Couldn't check for updates: " + err.Error(); s.CheckedAt = time.Now() })
		return u.State(), err
	}
	defer resp.Body.Close()
	var rel release
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&rel); err != nil {
		return u.State(), err
	}
	latest := strings.TrimPrefix(rel.Tag, "v")
	u.mu.Lock()
	u.release = &rel
	u.state.Latest = latest
	u.state.ReleaseURL = rel.HTMLURL
	u.state.Published = rel.Published
	u.state.CheckedAt = time.Now()
	u.state.Error = ""
	// The release is created before its files are uploaded: only offer it once both are there.
	u.state.Newer = Newer(latest, u.Current)
	u.state.Available = u.state.Newer && hasAssets(rel)
	u.mu.Unlock()
	return u.State(), nil
}

// Stage downloads the latest release's exe, checks its SHA-256 and that it runs, and returns
// its path. Call Check first.
func (u *Updater) Stage(ctx context.Context) (string, error) {
	u.mu.Lock()
	rel := u.release
	u.mu.Unlock()
	if rel == nil {
		return "", errors.New("check for updates first")
	}
	version := strings.TrimPrefix(rel.Tag, "v")
	var exeURL, sumsURL string
	for _, a := range rel.Assets {
		switch a.Name {
		case ExeName:
			exeURL = a.URL
		case "SHA256SUMS":
			sumsURL = a.URL
		}
	}
	if exeURL == "" || sumsURL == "" {
		return "", fmt.Errorf("release %s has no %s with SHA256SUMS; update by hand", rel.Tag, ExeName)
	}
	sums, err := u.get(ctx, sumsURL, 1<<16)
	if err != nil {
		return "", fmt.Errorf("downloading SHA256SUMS: %w", err)
	}
	want := ""
	for _, line := range strings.Split(string(sums), "\n") {
		fields := strings.Fields(line)
		if len(fields) == 2 && strings.TrimPrefix(fields[1], "*") == ExeName {
			want = strings.ToLower(fields[0])
		}
	}
	if want == "" {
		return "", errors.New("SHA256SUMS doesn't list " + ExeName)
	}
	exe, err := u.get(ctx, exeURL, 200<<20)
	if err != nil {
		return "", fmt.Errorf("downloading %s: %w", ExeName, err)
	}
	sum := sha256.Sum256(exe)
	if got := hex.EncodeToString(sum[:]); got != want {
		return "", fmt.Errorf("the download is damaged (SHA-256 %s, expected %s)", got[:12], want[:12])
	}
	dir := filepath.Join(u.Dir, version)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	path := filepath.Join(dir, ExeName)
	if err := os.WriteFile(path, exe, 0o755); err != nil {
		return "", err
	}
	// It must run and be the version it claims.
	vctx, cancel := context.WithTimeout(ctx, 20*time.Second)
	defer cancel()
	out, err := exec.CommandContext(vctx, path, "version").Output()
	if err != nil {
		return "", fmt.Errorf("the new version doesn't start: %w", err)
	}
	if got := strings.TrimSpace(string(out)); got != version {
		return "", fmt.Errorf("the new exe says it is %q, expected %q", got, version)
	}
	return path, nil
}

func hasAssets(rel release) bool {
	exe, sums := false, false
	for _, a := range rel.Assets {
		exe = exe || a.Name == ExeName
		sums = sums || a.Name == "SHA256SUMS"
	}
	return exe && sums
}

func (u *Updater) get(ctx context.Context, url string, limit int64) ([]byte, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", "vitrine-agent/"+u.Current)
	resp, err := u.client().Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, errors.New(resp.Status)
	}
	var buf bytes.Buffer
	n, err := io.Copy(&buf, io.LimitReader(resp.Body, limit+1))
	if err != nil {
		return nil, err
	}
	if n > limit {
		return nil, errors.New("file too large")
	}
	return buf.Bytes(), nil
}

// Newer reports whether version a (e.g. "0.1.28") is newer than b. A "dev" or unknown b
// never updates.
func Newer(a, b string) bool {
	pa, okA := parse(a)
	pb, okB := parse(b)
	if !okA || !okB {
		return false
	}
	for i := 0; i < 3; i++ {
		if pa[i] != pb[i] {
			return pa[i] > pb[i]
		}
	}
	return false
}

func parse(v string) ([3]int, bool) {
	var out [3]int
	parts := strings.Split(strings.TrimPrefix(v, "v"), ".")
	if len(parts) != 3 {
		return out, false
	}
	for i, p := range parts {
		n, err := strconv.Atoi(p)
		if err != nil {
			return out, false
		}
		out[i] = n
	}
	return out, true
}

// InWindow reports whether t is in the night window for automatic updates (02:00–05:00).
func InWindow(t time.Time) bool {
	return t.Hour() >= 2 && t.Hour() < 5
}
