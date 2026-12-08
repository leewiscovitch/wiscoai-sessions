// Package gitx runs git by its command, every call under a timeout, never asking anything: the board's one way
// to git (format.md, the write step). Another implementation of lanex can do the same with any git.
package gitx

import (
	"bytes"
	"context"
	"fmt"
	"os"
	"os/exec"
	"strings"
	"time"
)

// FetchTimeout bounds a call that talks to a remote (fetch, push, ls-remote): the plan's 5 s to start from.
const FetchTimeout = 5 * time.Second

// LocalTimeout bounds a call that stays on this host, when the caller gave no deadline.
const LocalTimeout = 30 * time.Second

// Error is a git call that failed: its arguments, its stderr, its exit code (-1 when it did not run or was cut).
type Error struct {
	Args   []string
	Stderr string
	Code   int
	Err    error
}

func (e *Error) Error() string {
	msg := strings.TrimSpace(e.Stderr)
	if msg == "" && e.Err != nil {
		msg = e.Err.Error()
	}
	return fmt.Sprintf("git %s: %s", strings.Join(e.Args, " "), msg)
}

func (e *Error) Unwrap() error { return e.Err }

// Run runs git with the arguments in dir and returns its stdout (also when it failed); err is an *Error.
func Run(ctx context.Context, dir string, args ...string) (string, error) {
	return RunEnv(ctx, dir, nil, args...)
}

// RunEnv is Run with extra environment lines (KEY=value) on top of this process's.
func RunEnv(ctx context.Context, dir string, env []string, args ...string) (string, error) {
	return RunIn(ctx, dir, env, "", args...)
}

// RunIn is RunEnv with a text on git's stdin.
func RunIn(ctx context.Context, dir string, env []string, stdin string, args ...string) (string, error) {
	if _, ok := ctx.Deadline(); !ok {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, LocalTimeout)
		defer cancel()
	}
	full := append([]string{
		"-c", "core.hooksPath=/dev/null", // the owner's hooks never run in the board
		"-c", "commit.gpgsign=false",
		"-c", "advice.detachedHead=false",
	}, args...)
	cmd := exec.CommandContext(ctx, "git", full...)
	cmd.Dir = dir
	cmd.WaitDelay = time.Second // an ssh left holding the pipes does not hang the call
	cmd.Env = append(baseEnv(), env...)
	if stdin != "" {
		cmd.Stdin = strings.NewReader(stdin)
	}
	var out, errb bytes.Buffer
	cmd.Stdout = &out
	cmd.Stderr = &errb
	err := cmd.Run()
	if err != nil {
		code := -1
		if ee, ok := err.(*exec.ExitError); ok && ctx.Err() == nil {
			code = ee.ExitCode()
		}
		if ctx.Err() != nil {
			err = fmt.Errorf("timed out: %w", ctx.Err())
		}
		return out.String(), &Error{Args: args, Stderr: errb.String(), Code: code, Err: err}
	}
	return out.String(), nil
}

// baseEnv: this process's environment, git's messages in English, no prompt, ssh in batch mode unless the
// caller chose its own ssh command.
func baseEnv() []string {
	env := os.Environ()
	env = append(env, "LC_ALL=C", "GIT_TERMINAL_PROMPT=0")
	if os.Getenv("GIT_SSH_COMMAND") == "" {
		env = append(env, "GIT_SSH_COMMAND=ssh -o BatchMode=yes -o ConnectTimeout=5")
	}
	return env
}
