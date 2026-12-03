package service

import (
	"bytes"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/silvansan/vitrine/agent/internal/trayexe"
)

// WriteTray puts the tray carried inside this agent into dir. A running tray keeps working:
// its exe is renamed out of the way (Windows allows renaming a running program, not
// overwriting it) and it restarts itself as the new version when it sees the agent changed.
func WriteTray(dir string) error {
	if len(trayexe.Exe) == 0 {
		return nil // dev build: no tray inside
	}
	target := filepath.Join(dir, trayexe.Name)
	if current, err := os.ReadFile(target); err == nil && bytes.Equal(current, trayexe.Exe) {
		return nil
	}
	if _, err := os.Stat(target); err == nil {
		old := filepath.Join(dir, "vitrine-tray.old.exe")
		if os.Remove(old) != nil {
			if _, err := os.Stat(old); err == nil {
				// The previous old tray is still running: another name.
				old = filepath.Join(dir, fmt.Sprintf("vitrine-tray.old-%d.exe", time.Now().Unix()))
			}
		}
		if err := os.Rename(target, old); err != nil {
			return fmt.Errorf("moving the old tray: %w", err)
		}
	}
	tmp := target + ".new"
	if err := os.WriteFile(tmp, trayexe.Exe, 0o755); err != nil {
		return err
	}
	return os.Rename(tmp, target)
}

// cleanOldTrays removes trays left from earlier updates (once they no longer run).
func cleanOldTrays(dir string) {
	matches, _ := filepath.Glob(filepath.Join(dir, "vitrine-tray.old*.exe"))
	for _, path := range matches {
		_ = os.Remove(path)
	}
}
