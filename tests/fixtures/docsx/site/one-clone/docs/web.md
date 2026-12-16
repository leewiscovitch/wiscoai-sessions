---
summary: "The web tier: proxies"
status: current
checked: 2026-01-02
covers: [tools/deploy]
hosts: [web1]
---

# Web

The proxies (Ann, 2026-01-02: "yes, two") stand in front.

## Ports

```sh host=web1
tools/deploy --port 80   # see [x](docs/nope.md)
```

```sh host=none
echo hi
```

![the rack](rack.png) and [a page of two](../../two-clone/README.md) and [back](../README.md#one).

[def]: ../tools/deploy
