"""Offline six-worker queue model. No commands, real terminals or network calls."""

import csv
import random
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import auto_resume as ar
from quota_pool import Pool, temporary
from compare import WALLS


def run(agent, policy, work, root):
    clock = 1800000000
    start = clock
    calls = wasted = 0
    delays = []
    outages = {
        5: (
            7,
            "403 CC Switch quota protection: weekly 100% ≥ 98% reset 2030-01-01T00:00:00Z",
        ),
        15: (43, WALLS[agent]),
        25: (3, "503 Service Unavailable"),
        35: (125, "429 weekly limit reached"),
        45: (1, "502 Bad Gateway"),
    }

    def probe(name):
        nonlocal calls
        calls += 1
        return ("ok", "hello") if clock >= reset else ("limited", reason)

    with (
        patch.multiple(ar, STATE=root, CONFIG=root / "cfg", run_probe=probe),
        patch.object(ar.time, "time", lambda: clock),
    ):
        pool = Pool(ar, agent, "mock")
        for batch in range(50):
            if batch in outages:
                minutes, reason = outages[batch]
                assert temporary(ar, reason), reason
                reset = clock + minutes * 60
                if policy == "fixed":
                    while clock < reset:
                        clock += 1800
                        if clock < reset:
                            wasted += 6
                elif policy == "independent":
                    while True:
                        clock += 120
                        if all(x == "ok" for x in [probe(agent)[0] for _ in range(6)]):
                            break
                else:
                    for _ in range(6):
                        pool.report()
                    while True:
                        clock += 120
                        states = [pool.poll()[0] for _ in range(6)]
                        if states == ["ok"] * 6:
                            break
                        assert clock < reset + 7200
                delays.append(clock - reset)
            clock += max(work[batch * 6 : batch * 6 + 6])
    return clock - start, calls, wasted, sum(delays), max(delays)


if __name__ == "__main__":
    writer = csv.writer(sys.stdout)
    writer.writerow(
        [
            "agent",
            "seed",
            "policy",
            "seconds",
            "probes",
            "failed_retries",
            "delay_s",
            "worst_delay_s",
        ]
    )
    for agent in WALLS:
        for seed in range(42, 72):
            rng = random.Random(seed)
            work = [rng.randint(60, 300) for _ in range(300)]
            for policy in ("fixed", "independent", "shared"):
                with tempfile.TemporaryDirectory() as d:
                    writer.writerow(
                        [agent, seed, policy, *run(agent, policy, work, Path(d))]
                    )
