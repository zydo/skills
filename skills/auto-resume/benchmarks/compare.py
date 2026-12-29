"""Offline replay. Use the same file against an unmodified script and the candidate."""

import csv
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import auto_resume as ar

WALLS = {
    "claude": "API Error: Request rejected (429) · Usage limit reached for 5 hour",
    "codex": "You've hit your usage limit. Your limit will reset at 3:00 PM",
    "grok": "429 Too Many Requests: rate limit exceeded",
    "agy": "Quota limit reached\nMODEL CREDITS  Refreshes in 2h 13m",
}


def replay(root, agent, n, shared, recovery=3600, skip=()):
    now = 1800000000
    start = now
    calls, deliveries = [], []
    screens = {str(i): WALLS[agent] for i in range(1, n + 1)}

    def probe(name):
        assert name == agent
        calls.append(now - start)
        if now - start >= recovery:
            for i in skip:
                screens[str(i)] = "working esc to interrupt"
            return "ok", "hello"
        return "limited", WALLS[agent]

    def send(group, message):
        deliveries.extend((tty, now - start) for tty in group)
        return set(group)

    state = {k: root / k for k in ("LOG", "INCLUDE", "CONFIG", "TEST_REQUEST")}
    with (
        patch.multiple(
            ar,
            **state,
            STATE=root,
            WINDOWS=False,
            proc=lambda pid: True,
            route_changed=lambda *_: False,
            same_target=lambda *_: True,
            read_screens=lambda _: screens,
            run_probe=probe,
            deliver_tmux=send,
            deliver_screen=send,
            deliver_iterm2=send,
            deliver_wezterm=send,
        ),
        patch.object(ar.time, "time", lambda: now),
    ):
        ar.write_listed(
            {
                i: dict(
                    tty=str(i),
                    started="mock",
                    agent=agent,
                    recheck="1",
                    **({"pool": "mock"} if shared else {}),
                )
                for i in range(1, n + 1)
            }
        )
        for tick in range(0, recovery + 301, 60):
            now = start + tick
            ar.fire_locked()
            if deliveries:
                break
    assert sorted(x for x, t in deliveries) == sorted(
        set(screens) - set(map(str, skip))
    ), deliveries
    assert all(t >= recovery for _, t in deliveries)
    return len(calls), len(deliveries), max(t - recovery for _, t in deliveries)


if __name__ == "__main__":
    shared = "--shared" in sys.argv
    out = csv.writer(sys.stdout)
    out.writerow(["agent", "sessions", "probes", "delivered", "delay_s"])
    for agent in WALLS:
        for n in (1, 2, 6, 10, 20, 50):
            with tempfile.TemporaryDirectory() as d:
                row = replay(Path(d), agent, n, shared)
                assert row[0] == 30 * (1 if shared else n), row
                out.writerow([agent, n, *row])
