package app

import (
	"context"
	"encoding/json"
	"errors"
	"log"
	"os"
	"path/filepath"
	"sync"
	"time"

	"github.com/silvansan/vitrine/agent/internal/service"
	"github.com/silvansan/vitrine/agent/internal/updater"
)

// Updates: check GitHub every 6 hours; install automatically (mode "auto") at night (02:00–05:00)
// or in the first 10 minutes after the agent starts, and only when nothing is on screen.
const (
	updateEvery    = 6 * time.Hour
	updateAfterRun = 10 * time.Minute
)

// processStart: when this program started (not reset when saving settings restarts the app).
var processStart = time.Now()

// ResultFile is written by apply-update and read (then removed) by the new agent.
const ResultFile = "update-result.json"

// UpdateResult tells the settings page how the last update went.
type UpdateResult struct {
	Version string    `json:"version"`
	OK      bool      `json:"ok"`
	Error   string    `json:"error"`
	At      time.Time `json:"at"`
}

type updates struct {
	u        *updater.Updater
	started  time.Time
	mu       sync.Mutex
	failedAt map[string]time.Time // version -> last failed automatic install
}

func (a *App) updateMode() string {
	if a.Cfg.AutoUpdate == "manual" {
		return "manual"
	}
	return "auto"
}

func (a *App) initUpdates() {
	a.upd = &updates{
		u:        &updater.Updater{Current: Version, Dir: filepath.Join(a.Cfg.DataDir, "update")},
		started:  processStart,
		failedAt: map[string]time.Time{},
	}
	a.upd.u.SetState(func(s *updater.State) {
		s.Mode = a.updateMode()
		s.Unsupported = service.CanSelfUpdate()
	})
	a.readUpdateResult()
	// Old downloads.
	_ = os.RemoveAll(filepath.Join(a.Cfg.DataDir, "update"))
}

// readUpdateResult picks up how the last update went (written by apply-update about 20 s
// after this agent started, so it is checked again in the update loop).
func (a *App) readUpdateResult() {
	path := filepath.Join(a.Cfg.DataDir, ResultFile)
	raw, err := os.ReadFile(path)
	if err != nil {
		return
	}
	var r UpdateResult
	if json.Unmarshal(raw, &r) == nil {
		text := "Updated to " + r.Version + " on " + r.At.Local().Format("2 Jan 15:04") + "."
		if !r.OK {
			text = "The update to " + r.Version + " failed: " + r.Error
		}
		a.upd.u.SetState(func(s *updater.State) { s.LastResult = text })
		log.Print(text)
	}
	_ = os.Remove(path)
}

// UpdateState is shown on the settings page.
func (a *App) UpdateState() updater.State {
	s := a.upd.u.State()
	s.Mode = a.updateMode()
	return s
}

// CheckUpdate asks GitHub now.
func (a *App) CheckUpdate() (updater.State, error) {
	ctx, cancel := context.WithTimeout(a.ctx, 30*time.Second)
	defer cancel()
	_, err := a.upd.u.Check(ctx)
	return a.UpdateState(), err
}

// SetUpdateMode saves "auto" or "manual" in config.json (no restart needed).
func (a *App) SetUpdateMode(mode string) error {
	if mode != "manual" {
		mode = ""
	}
	a.Cfg.AutoUpdate = mode
	return a.Cfg.Save()
}

// idle: nothing on the projector and no audio playing.
func (a *App) idle() bool {
	st := a.Engine.Status()
	return st.AssetID == 0 && st.PendingID == 0 && st.Audio.AssetID == 0
}

// InstallUpdate downloads, checks and hands over to the new version. force: even if
// something is on screen (the settings page asks first).
func (a *App) InstallUpdate(force bool) error {
	if why := service.CanSelfUpdate(); why != "" {
		return errors.New(why)
	}
	if !force && !a.idle() {
		return errors.New("something is on the projector; take it off first, or update anyway")
	}
	st := a.upd.u.State()
	if st.Installing {
		return errors.New("already updating")
	}
	if st.Latest == "" || !st.Available {
		if _, err := a.CheckUpdate(); err != nil {
			return err
		}
		if st = a.upd.u.State(); !st.Available {
			return errors.New("this is already the latest version")
		}
	}
	a.upd.u.SetState(func(s *updater.State) { s.Installing = true; s.Error = "" })
	ctx, cancel := context.WithTimeout(a.ctx, 15*time.Minute)
	defer cancel()
	staged, err := a.upd.u.Stage(ctx)
	if err == nil {
		var self string
		if self, err = os.Executable(); err == nil {
			log.Printf("update: handing over to %s", staged)
			a.Web.Notice("Updating the agent to " + st.Latest + "; the tablets reconnect in a few seconds.")
			err = service.StartDetached(staged, "apply-update", "-config", a.Cfg.Path, "-target", self)
		}
	}
	if err != nil {
		a.upd.u.SetState(func(s *updater.State) { s.Installing = false; s.Error = "Update failed: " + err.Error() })
		log.Printf("update failed: %v", err)
		return err
	}
	return nil // the new exe stops this service in a moment
}

func (a *App) updateLoop(ctx context.Context) {
	timer := time.NewTimer(time.Minute)
	defer timer.Stop()
	lastCheck := time.Time{}
	for {
		select {
		case <-ctx.Done():
			return
		case <-timer.C:
		}
		timer.Reset(5 * time.Minute)
		a.readUpdateResult()
		if Version == "dev" {
			continue
		}
		if time.Since(lastCheck) >= updateEvery || lastCheck.IsZero() {
			lastCheck = time.Now()
			if _, err := a.CheckUpdate(); err != nil {
				log.Printf("update check: %v", err)
				continue
			}
		}
		st := a.UpdateState()
		if !st.Available || st.Mode != "auto" || st.Unsupported != "" || st.Installing {
			continue
		}
		now := time.Now()
		if !updater.InWindow(now) && time.Since(a.upd.started) > updateAfterRun {
			continue
		}
		a.upd.mu.Lock()
		failed := a.upd.failedAt[st.Latest]
		a.upd.mu.Unlock()
		if !failed.IsZero() && now.Sub(failed) < 24*time.Hour {
			continue
		}
		if !a.idle() {
			continue
		}
		log.Printf("update: %s is available; installing it automatically", st.Latest)
		if err := a.InstallUpdate(false); err != nil {
			a.upd.mu.Lock()
			a.upd.failedAt[st.Latest] = now
			a.upd.mu.Unlock()
		}
	}
}
