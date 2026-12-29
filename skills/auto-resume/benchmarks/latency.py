"""Measure virtual recovery delay across the entire two-minute probe interval."""

import csv
import sys
import tempfile
from pathlib import Path
from compare import WALLS, replay

if __name__ == "__main__":
    writer = csv.writer(sys.stdout)
    writer.writerow(["agent", "reset_s", "delay_s", "deliveries"])
    for agent in WALLS:
        for reset in range(361, 481):
            with tempfile.TemporaryDirectory() as d:
                probes, delivered, delay = replay(Path(d), agent, 6, True, reset)
                assert delay < 120 and delivered == 6 and probes == 4
                writer.writerow([agent, reset, delay, delivered])
