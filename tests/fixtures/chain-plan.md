# Archive plan

Some text before the chain.

### Task 1: prepare

Model: sonnet · Needs: nothing

- [ ] **Step 1:** nothing in the chain.

Chain: archive · Tasks 2-4 · Cap: 15

### Task 2: copy the archive

Model: sonnet · Needs: any pool1 [why] · Limit: 45m
Start: `test -d "$CHAIN_T"` exit 0
Expect: `test -e "$CHAIN_T/new"` exit 0
Judge size: `cat "$CHAIN_T/size"` in 90G..120G, up to 150G

- [ ] **Step 1:** copy it.

```
### Task 9: not a task
Expect: `false` exit 0
```

### Task 3: remove the old copy

Model: sonnet · Needs: any pool1
Limit: 10m
Allowed: `rm -rf /srv/old`
Expect: `test -e "$CHAIN_T/old"` exit 1
Expect: `cat "$CHAIN_T/size"` = {2.size}

- [ ] **Step 1:** remove it.

### Task 4: unmount

Model: sonnet · Needs: nothing · Limit: 5m
Expect: `test -e "$CHAIN_T/mount"` exit 1
Ask: remove the mount?

- [ ] **Step 1:** unmount.

## Not in this plan

Nothing.
