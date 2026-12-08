package lanes

import (
	"io"
	"os"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/view"
)

// BoardCmd is `lanex`, `lanex --wide`, `lanex --json` (commands.md, "The board"): every lane on one line, the
// questions, the free and reserved things; read once from the primary (or the last fetched board, said so).
func BoardCmd(args []string, stdout io.Writer) error {
	wide, asJSON := false, false
	for _, a := range args {
		switch a {
		case "--wide":
			wide = true
		case "--json":
			asJSON = true
		default:
			return exit.New(exit.Usage, "unknown option %s", a)
		}
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	stale, asOf, err := b.Read()
	if err != nil {
		return err
	}
	s, err := b.Snapshot(stale, asOf)
	if err != nil {
		return err
	}
	if asJSON {
		return view.JSON(stdout, s)
	}
	width := 80
	if f, ok := stdout.(*os.File); ok {
		width = view.TermWidth(f)
	}
	view.Board(stdout, s, width, wide)
	return nil
}
