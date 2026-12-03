//go:build windows

package service

import (
	"fmt"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"time"

	"golang.org/x/sys/windows/svc"
	"golang.org/x/sys/windows/svc/mgr"
)

// StartDetached starts a program that keeps running when the service stops.
func StartDetached(path string, args ...string) error {
	cmd := exec.Command(path, args...)
	const detachedProcess = 0x00000008
	cmd.SysProcAttr = &syscall.SysProcAttr{
		CreationFlags: detachedProcess | syscall.CREATE_NEW_PROCESS_GROUP,
		HideWindow:    true,
	}
	return cmd.Start()
}

// CanSelfUpdate reports whether this agent runs as the installed service (only then can it
// replace itself).
func CanSelfUpdate() string {
	if !IsService() {
		return "Automatic updates work when the agent runs as the Windows service (not with `run`)."
	}
	return ""
}

// ApplyUpdate runs from the new, downloaded exe: it stops the service, puts itself in place
// of target (keeping the old exe as vitrine-agent.old.exe), starts the service and checks it
// stays running. If it doesn't, the old exe goes back.
func ApplyUpdate(target string) error {
	src, err := os.Executable()
	if err != nil {
		return err
	}
	backup := target[:len(target)-len(".exe")] + ".old.exe"
	time.Sleep(time.Second) // let the agent answer the settings page first

	m, err := mgr.Connect()
	if err != nil {
		return err
	}
	defer m.Disconnect()
	s, err := m.OpenService(Name)
	if err != nil {
		return fmt.Errorf("service %s is not installed", Name)
	}
	defer s.Close()

	log.Printf("update: stopping the agent")
	_, _ = s.Control(svc.Stop)
	waitStopped(s)
	time.Sleep(500 * time.Millisecond) // the exe is free once the process has exited

	_ = os.Remove(backup)
	if err := os.Rename(target, backup); err != nil {
		_ = s.Start()
		return fmt.Errorf("keeping the old version: %w", err)
	}
	if err := copyFile(src, target); err != nil {
		_ = os.Rename(backup, target)
		_ = s.Start()
		return fmt.Errorf("putting the new version in place: %w", err)
	}
	// The matching tray (inside this exe); a running tray restarts itself as the new one.
	cleanOldTrays(filepath.Dir(target))
	if err := WriteTray(filepath.Dir(target)); err != nil {
		log.Printf("update: tray not updated: %v", err)
	}
	log.Printf("update: starting the new version")
	if err := startAndWatch(s); err == nil {
		log.Printf("update: done")
		return nil
	} else {
		log.Printf("update: the new version didn't stay running (%v); going back", err)
	}
	_, _ = s.Control(svc.Stop)
	waitStopped(s)
	time.Sleep(500 * time.Millisecond)
	_ = os.Remove(target)
	if err := os.Rename(backup, target); err != nil {
		return fmt.Errorf("going back failed, reinstall by hand: %w", err)
	}
	if err := s.Start(); err != nil {
		return fmt.Errorf("the old version doesn't start either: %w", err)
	}
	return fmt.Errorf("the new version didn't start; the old one is running again")
}

// startAndWatch starts the service and checks it is still running 20 seconds later.
func startAndWatch(s *mgr.Service) error {
	if err := s.Start(); err != nil {
		return err
	}
	deadline := time.Now().Add(20 * time.Second)
	for time.Now().Before(deadline) {
		time.Sleep(time.Second)
		st, err := s.Query()
		if err != nil {
			return err
		}
		if st.State == svc.Stopped {
			return fmt.Errorf("it stopped (exit code %d)", st.Win32ExitCode)
		}
	}
	return nil
}
