// Package exit carries a command's outcome to main: the exit code of commands.md, the message for stderr (printed
// with the "lanex: " prefix) and an optional line for stdout (a refused claim's holder, kept from the script).
package exit

import "fmt"

// The exit codes of every command (commands.md, "For every command").
const (
	Done    = 0 // done
	Refused = 1 // held, none free, not held, not ready, dirty, a conflict, a failed check
	Usage   = 2 // usage, or an unknown name
	Failed  = 3 // its own state failed: the board out of reach for a write, git failed, a file not readable
)

// Error is a command's end other than 0. Msg goes to stderr after "lanex: " (none when empty); Stdout as it is.
type Error struct {
	Code   int
	Msg    string
	Stdout string
}

func (e *Error) Error() string { return e.Msg }

// New makes an Error with a formatted message.
func New(code int, format string, a ...any) *Error {
	return &Error{Code: code, Msg: fmt.Sprintf(format, a...)}
}
