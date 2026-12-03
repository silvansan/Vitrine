// Package trayexe carries the tray program (vitrine-tray.exe) inside the agent, so the agent
// is one file to download and every update brings the matching tray. The release build puts
// the real exe here before building the agent; in dev builds the file is empty.
// Don't commit a built vitrine-tray.exe here: the committed file stays empty.
package trayexe

import _ "embed"

//go:embed vitrine-tray.exe
var Exe []byte

// Name is the tray's file name next to the agent.
const Name = "vitrine-tray.exe"
