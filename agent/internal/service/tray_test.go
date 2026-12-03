package service

import (
	"os"
	"path/filepath"
	"testing"

	"github.com/silvansan/vitrine/agent/internal/trayexe"
)

func TestWriteTray(t *testing.T) {
	dir := t.TempDir()
	saved := trayexe.Exe
	defer func() { trayexe.Exe = saved }()

	trayexe.Exe = nil
	if err := WriteTray(dir); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(dir, trayexe.Name)); err == nil {
		t.Fatal("a dev build (no tray inside) must not write one")
	}

	trayexe.Exe = []byte("tray v1")
	if err := WriteTray(dir); err != nil {
		t.Fatal(err)
	}
	trayexe.Exe = []byte("tray v2")
	if err := WriteTray(dir); err != nil {
		t.Fatal(err)
	}
	if got, _ := os.ReadFile(filepath.Join(dir, trayexe.Name)); string(got) != "tray v2" {
		t.Fatalf("new tray expected, got %q", got)
	}
	if got, _ := os.ReadFile(filepath.Join(dir, "vitrine-tray.old.exe")); string(got) != "tray v1" {
		t.Fatalf("the running old tray is moved aside, got %q", got)
	}
	// Same content: nothing changes.
	if err := WriteTray(dir); err != nil {
		t.Fatal(err)
	}
	cleanOldTrays(dir)
	if matches, _ := filepath.Glob(filepath.Join(dir, "vitrine-tray.old*.exe")); len(matches) != 0 {
		t.Fatalf("old trays should be cleaned: %v", matches)
	}
}
