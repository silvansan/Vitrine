// vitrine-agent runs on the vMix PC.
//
//	vitrine-agent install     install as a Windows service (run as administrator)
//	vitrine-agent uninstall   remove the service
//	vitrine-agent start|stop  control the installed service
//	vitrine-agent run         run in this console (for testing)
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"os"
	"os/signal"
	"path/filepath"
	"runtime"
	"syscall"
	"time"

	"github.com/silvansan/vitrine/agent/internal/app"
	"github.com/silvansan/vitrine/agent/internal/config"
	"github.com/silvansan/vitrine/agent/internal/service"
)

func usage() {
	fmt.Fprintf(os.Stderr, `Vitrine agent %s

Usage: vitrine-agent <command> [-config path]

Double-click vitrine-agent.exe to install or update it (asks for administrator rights).

Commands:
  setup       what a double-click does: copy to Program Files, install or update, start
  install     install and start the Windows service (as administrator)
  uninstall   stop and remove the Windows service
  start       start the installed service
  stop        stop the installed service
  run         run in this window (Ctrl+C to stop)
  version     print the version
  apply-update -target <exe>   (automatic updates) put this exe in place of <exe>

Default config: %s
`, app.Version, config.DefaultPath())
}

func setupLog(dataDir string, console bool) {
	_ = os.MkdirAll(dataDir, 0o755)
	path := filepath.Join(dataDir, "agent.log")
	if info, err := os.Stat(path); err == nil && info.Size() > 10<<20 {
		_ = os.Rename(path, path+".1")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		return
	}
	if console {
		log.SetOutput(io.MultiWriter(os.Stderr, file))
	} else {
		log.SetOutput(file)
	}
}

func runAgent(configPath string, console bool) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		for {
			cfg, err := config.Load(configPath)
			if err != nil {
				setupLog(filepath.Dir(configPath), console)
				log.Print(err)
				return err
			}
			setupLog(cfg.DataDir, console)
			a, err := app.New(cfg)
			if err != nil {
				log.Print(err)
				return err
			}
			err = a.Run(ctx)
			if ctx.Err() != nil {
				return nil
			}
			if !a.RestartRequested() {
				return err
			}
			log.Printf("restarting with the new settings")
			time.Sleep(500 * time.Millisecond)
		}
	}
}

func main() {
	if service.IsService() {
		path := config.DefaultPath()
		for i, arg := range os.Args {
			if arg == "-config" && i+1 < len(os.Args) {
				path = os.Args[i+1]
			}
		}
		if err := service.RunService(runAgent(path, false)); err != nil {
			log.Fatal(err)
		}
		return
	}

	if len(os.Args) < 2 {
		if runtime.GOOS == "windows" {
			// Double-clicked: install or update, asking for administrator rights.
			if err := service.Elevate("setup"); err != nil {
				fmt.Fprintln(os.Stderr, "error:", err)
				service.Pause()
			}
			return
		}
		usage()
		os.Exit(2)
	}
	command := os.Args[1]
	flags := flag.NewFlagSet(command, flag.ExitOnError)
	configPath := flags.String("config", config.DefaultPath(), "path to config.json")
	target := flags.String("target", "", "apply-update: the installed exe to replace")
	_ = flags.Parse(os.Args[2:])
	abs, _ := filepath.Abs(*configPath)

	var err error
	switch command {
	case "setup":
		port := 8090
		if cfg, cerr := config.Load(abs); cerr == nil {
			port = cfg.ListenPort()
		}
		if !service.IsAdmin() {
			err = service.Elevate("setup")
			break
		}
		err = service.Setup(abs, port)
		if err != nil {
			fmt.Fprintln(os.Stderr, "error:", err)
		}
		service.Pause()
		if err != nil {
			os.Exit(1)
		}
		return
	case "install":
		port := 8090
		if cfg, cerr := config.Load(abs); cerr == nil {
			port = cfg.ListenPort()
		} else {
			err = cerr
			break
		}
		err = service.Install(abs, port)
		if err == nil {
			fmt.Println("Installed and started.")
			fmt.Println("Next: start vitrine-tray.exe, then right-click its icon > Open settings, and fill in Connection.")
		}
	case "uninstall":
		err = service.Uninstall()
		if err == nil {
			fmt.Println("Removed.")
		}
	case "start":
		err = service.Control(true)
	case "stop":
		err = service.Control(false)
	case "run", "service":
		ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
		defer stop()
		err = runAgent(abs, true)(ctx)
	case "version":
		fmt.Println(app.Version)
	case "apply-update":
		err = applyUpdate(abs, *target)
	default:
		usage()
		os.Exit(2)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
}

// applyUpdate runs from a downloaded new version (started by the agent's updater): it replaces
// the installed exe, restarts the service, and leaves the result for the new agent to show.
func applyUpdate(configPath, target string) error {
	dataDir := filepath.Dir(configPath)
	if cfg, err := config.Load(configPath); err == nil {
		dataDir = cfg.DataDir
	}
	setupLog(dataDir, false)
	if target == "" {
		return fmt.Errorf("apply-update needs -target")
	}
	log.Printf("update: installing %s over %s", app.Version, target)
	err := service.ApplyUpdate(target)
	result := app.UpdateResult{Version: app.Version, OK: err == nil, At: time.Now()}
	if err != nil {
		result.Error = err.Error()
		log.Printf("update failed: %v", err)
	}
	if raw, jerr := json.Marshal(result); jerr == nil {
		_ = os.WriteFile(filepath.Join(dataDir, app.ResultFile), raw, 0o644)
	}
	return err
}
