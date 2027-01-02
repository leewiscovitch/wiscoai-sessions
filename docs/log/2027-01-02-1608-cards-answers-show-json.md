# 2027-01-02 · lane cards-answers · `jobx show <job> --json` for an ask

Model: opus. From the owner's lab plan for questions on a card (Task 2): a program that starts an ask has to read its answer.

## Done

- `bin/jobx`: `jobx show <job> --json`, an ask only: one object with `over`, `exit`, `killed`, `cost_usd`, `paid`, `answer`. The text of `show` holds
  the question and the output too, so a program reading it would take a forged `answer:` line for the real one
- The queue is read before the result, and a queue that can't be read is exit 3: "over, with no result" always means the job is gone

Checked: `tests/jobx_test.py` whole (340 tests, in six parts side by side), the new tests failing on the code before. Not run: on a job runner
(the next role run there brings it).

Next: in the owner's lab, lane cards-page: Task 2b of its plan, model opus.
