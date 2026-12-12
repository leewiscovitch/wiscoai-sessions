// Command lanex: lanes, claims and the board for sessions on several hosts, the board kept in a git repo. The
// contract is docs/lanex/ (format.md, commands.md, hooks.md); this file only picks the command.
package main

import (
	"errors"
	"fmt"
	"io"
	"os"
	_ "time/tzdata" // the display zone loads on a host with no zoneinfo

	"github.com/leewiscovitch/wiscoai-sessions/internal/beat"
	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/hook"
	"github.com/leewiscovitch/wiscoai-sessions/internal/lanes"
)

// version is set at release (-ldflags "-X main.version=..."); a build from the tree says dev.
var version = "0.1.0-dev"

var commands = map[string]func(args []string, stdout io.Writer) error{
	"claim":       lanes.ClaimCmd,
	"release":     lanes.ReleaseCmd,
	"list":        lanes.ListCmd,
	"thing":       lanes.ThingCmd,
	"open":        lanes.OpenCmd,
	"state":       lanes.StateCmd,
	"show":        lanes.ShowCmd,
	"merge":       lanes.MergeCmd,
	"push":        lanes.PushCmd,
	"close":       lanes.CloseCmd,
	"log":         lanes.LogCmd,
	"coordinator": lanes.CoordinatorCmd,
	"ask":         lanes.AskCmd,
	"hook":        hook.Cmd,
	"beat":        beat.Cmd,
	"setup":       setupCmd,
	"migrate":     lanes.MigrateCmd,
	"primary":     primaryCmd,
	"doctor":      doctorCmd,
}

const help = `lanex [--wide|--json]
lanex setup --remote <name> <URL> [--primary]
lanex primary <name>
lanex doctor
lanex migrate [--from <folder>]
lanex thing add <thing> [<pool>...] | lanex thing rm <thing>
lanex claim <thing> | --any <pool> [--lane <lane>] [--for "<text>"]
lanex release <thing>
lanex list
lanex open <lane> --repo <path|name> [--task "<text>"] [--model <m>] [--needs "<text>"]
lanex state [<lane>] <state> ["<note>"]
lanex show [<lane>]
lanex merge [<lane>] [--no-wait]
lanex push [main|HEAD] [--no-wait]
lanex close [<lane>] [--gone]
lanex log <slug> [--lane <lane>]
lanex coordinator set <session-id> [--note "<text>"] | lanex coordinator [--history|--line]
lanex ask "<question>" [--lane <lane>]
lanex hook start|ask|prompt|turn-end|end
lanex beat
lanex --version`

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 || args[0] == "--wide" || args[0] == "--json" {
		return report(lanes.BoardCmd(args, stdout), stdout, stderr)
	}
	switch args[0] {
	case "--version":
		fmt.Fprintln(stdout, "lanex "+version)
		return exit.Done
	case "--help", "help":
		fmt.Fprintln(stdout, help)
		return exit.Done
	}
	cmd, ok := commands[args[0]]
	if !ok {
		fmt.Fprintf(stderr, "lanex: unknown command '%s'\n", args[0])
		return exit.Usage
	}
	return report(cmd(args[1:], stdout), stdout, stderr)
}

// report prints an outcome as commands.md says (stdout's line as it is, the message after "lanex: ") and gives
// its exit code; an error that is not an *exit.Error is the command's own state failing (3).
func report(err error, stdout, stderr io.Writer) int {
	if err == nil {
		return exit.Done
	}
	var e *exit.Error
	if !errors.As(err, &e) {
		fmt.Fprintln(stderr, "lanex: "+err.Error())
		return exit.Failed
	}
	if e.Stdout != "" {
		fmt.Fprintln(stdout, e.Stdout)
	}
	if e.Msg != "" {
		fmt.Fprintln(stderr, "lanex: "+e.Msg)
	}
	return e.Code
}

func setupCmd(args []string, stdout io.Writer) error {
	const usage = "usage: lanex setup --remote <name> <URL> [--primary]"
	var name, url string
	primary := false
	for i := 0; i < len(args); i++ {
		switch args[i] {
		case "--remote":
			if i+2 >= len(args) {
				return exit.New(exit.Usage, usage)
			}
			name, url = args[i+1], args[i+2]
			i += 2
		case "--primary":
			primary = true
		default:
			return exit.New(exit.Usage, "unknown option %s", args[i])
		}
	}
	if name == "" {
		return exit.New(exit.Usage, usage)
	}
	line, err := board.Setup(board.HomeDir(), name, url, primary)
	if err != nil {
		return err
	}
	fmt.Fprintln(os.Stderr, "lanex: "+line)
	return nil
}

func primaryCmd(args []string, stdout io.Writer) error {
	if len(args) != 1 {
		return exit.New(exit.Usage, "usage: lanex primary <name>")
	}
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return err
	}
	defer b.Close()
	return b.SetPrimary(args[0])
}

func doctorCmd(args []string, stdout io.Writer) error {
	if len(args) != 0 {
		return exit.New(exit.Usage, "usage: lanex doctor")
	}
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return err
	}
	defer b.Close()
	return b.Doctor(stdout)
}
