# Offline quota recovery measurements

The baseline was the unmodified auto-resume-v0.1.3 script. The candidate
without an explicit group produced identical CSV output. Inputs use synthetic
screen text and a virtual provider clock. No live accounts or terminals are
needed. Grok uses a generic HTTP 429 fixture. This tests CLI integration
boundaries, not vendor-native orchestration.

## Terminal fan-out

Each row holds for each of Claude Code, Codex CLI, Grok Build and Antigravity
CLI. All terminals enter a wall together for one virtual hour. There are 30
probe intervals. Each simulated terminal received one continuation.

| Terminals | Baseline probes | Shared probes | Reduction |
|---:|---:|---:|---:|
| 1 | 30 | 30 | 0% |
| 2 | 60 | 30 | 50% |
| 6 | 180 | 30 | 83.3% |
| 10 | 300 | 30 | 90% |
| 20 | 600 | 30 | 95% |
| 50 | 1500 | 30 | 98% |

The latency sweep uses six terminals and each integer recovery offset in a
120-second interval for each CLI. The median was 59.5 s, nearest-rank P95
113 s and maximum 119 s. These are virtual delays after wall detection.
Scheduler drift, network duration, model startup and terminal I/O are excluded.

## Six-worker workload

Each simulated queue processes 300 tasks in 50 synchronized groups of six.
Task durations are uniform integer seconds from 60 to 300, with 30 paired
seeds from 42 through 71. Five outages at group boundaries last 7, 43, 3,
125 and 1 minutes. The policies see the same task times, with outages
triggered by work progress. The fixed policy models a 30-minute retry loop.
The independent policy models a two-minute poll per worker. The shared
policy uses the actual pool implementation with virtual time. Failed retries
exclude the initial failures that exposed the outages.

| Policy | Mean seconds | Median | P95 | Extra failed business retries | Probes | Tasks/hour |
|---|---:|---:|---:|---:|---:|---:|
| Fixed | 31271 | 31334 | 31615 | 30 | 0 | 34.5 |
| Independent | 24311 | 24374 | 24655 | 0 | 552 | 44.4 |
| Shared | 24311 | 24374 | 24655 | 0 | 92 | 44.4 |

The approximate 95% t interval for each mean is ±88 s over 30 seeds.
The same seeds are reused per agent. Shorter polling saves 6960 s in this
model. Pooling cuts requests without a further reduction in simulated time.
These numbers do not predict production throughput.

## Reproduction

Run from the skill directory. For a separate baseline, copy compare.py to
the same relative path in a clean v0.1.3 checkout and omit --shared.

```sh
python3 -m unittest discover -s tests -v
python3 benchmarks/compare.py > default.csv
python3 benchmarks/compare.py --shared > shared.csv
python3 benchmarks/contention.py 100
python3 benchmarks/latency.py > latency.csv
python3 benchmarks/queue_replay.py > queues.csv
```

The multi-agent integration test uses six real wrapper processes per CLI
and a simulated terminal. Each worker launches a local fake command. All
six fail before the provider recovers. The test advances the SQLite due
time for two rounds, intercepts CLI probe commands and checks their arguments.
One failed probe and one successful probe release the group. Exclusive output
files detect duplicate completions. Other tests cover the reverse direction,
where the terminal's probe releases a worker, cancellation, probe owner
exit, late replies, route isolation and suppressing delivery to busy sessions.

A separate local contention run released 100 waiting processes on a single mock probe. The stress script runs outside the regular unit test suite.
