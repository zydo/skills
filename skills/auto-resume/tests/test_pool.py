import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import auto_resume as ar
from quota_pool import Pool, temporary
from compare import WALLS, replay
from test_auto_resume import WALL_PROXY

HERE = Path(__file__).resolve().parent
DRIVER = str(HERE / "mock_cli.py")


class Pools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, AUTO_RESUME_HOME=tmp.name, AUTO_RESUME_PROBE_CMD="")
        for p in [
            patch.dict(os.environ, self.env),
            patch.multiple(
                ar,
                STATE=self.root,
                CONFIG=self.root / "config.json",
                INCLUDE=self.root / "include",
                LOG=self.root / "log",
                TEST_REQUEST=self.root / "test",
                run_probe=self.no_network,
            ),
        ]:
            p.start()
            self.addCleanup(p.stop)

    def no_network(self, *args, **kwargs):
        raise AssertionError("unexpected provider call")

    def due(self, pool):
        with pool.transaction() as db:
            db.execute("UPDATE pools SET due=0 WHERE id=?", (pool.key,))

    def test_isolation_and_crash(self):
        pool = Pool(ar, "codex", "team")
        pool.report()
        self.assertEqual(Pool(ar, "codex", "other").wait(), 0)
        self.assertEqual(Pool(ar, "agy", "team").wait(), 0)
        with patch.dict(os.environ, AUTO_RESUME_PROBE_CMD="other-route"):
            self.assertEqual(Pool(ar, "codex", "team").wait(), 0)
        self.assertEqual(pool.wait(0.03), 3)
        self.due(pool)
        with patch.object(ar, "run_probe", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                pool.poll()
        self.assertEqual(pool.poll()[0], "pending")
        with (
            patch.object(ar.time, "time", return_value=time.time() + 110),
            patch.object(ar, "run_probe", return_value=("ok", "hello")),
        ):
            self.assertEqual(pool.wait(), 0)
            pool.report()
            self.assertGreater(pool.poll()[1] - time.time(), 470)

    def test_concurrent_claim(self):
        pool = Pool(ar, "codex", "a")
        pool.report()
        self.due(pool)

        def probe(agent):
            time.sleep(0.1)
            return "ok", "hello"

        with (
            patch.object(ar, "run_probe", side_effect=probe) as p,
            ThreadPoolExecutor(16) as ex,
        ):
            results = list(ex.map(lambda _: pool.poll()[0], range(100)))
            self.assertTrue(set(results) <= {"pending", "ok"})
            self.assertEqual(p.call_count, 1)

    def test_outages(self):
        for msg in [
            *WALLS.values(),
            WALL_PROXY,
            "HTTP 502 Bad Gateway",
            "503 Service Unavailable",
            "429 Too Many Requests",
            "API Error: 503 所有供应商已熔断",
        ]:
            self.assertTrue(temporary(ar, msg), msg)
        for msg in [
            "API Error: invalid api key",
            "403 Forbidden",
            "API Error: model not found",
            "API Error: invalid schema",
            "API Error: context window",
            "Build failed",
        ]:
            self.assertFalse(temporary(ar, msg), msg)

    def test_delivery(self):
        for agent in WALLS:
            for shared in (False, True):
                with tempfile.TemporaryDirectory() as d:
                    self.assertEqual(
                        replay(Path(d), agent, 6, shared, 420, (1, 2)),
                        (4 if shared else 24, 4, 60),
                    )

    def test_cli(self):
        def call(*args):
            return subprocess.run(
                [
                    sys.executable,
                    DRIVER,
                    "main",
                    "codex",
                    args[0],
                    "--agent",
                    "codex",
                    "--pool",
                    "a",
                    *args[1:],
                ],
                env=self.env,
                timeout=10,
                capture_output=True,
            )

        cmd = ["run", "--", sys.executable, "-c"]
        self.assertEqual(call(*cmd, "import sys;sys.exit(17)").returncode, 17)
        self.assertEqual(
            call(
                *cmd,
                "import sys;print('429 Too Many Requests',file=sys.stderr);sys.exit(9)",
            ).returncode,
            9,
        )
        self.assertEqual(call("wait", "--timeout", "0.02").returncode, 3)
        err = self.root / "err"
        err.write_text(WALL_PROXY)
        self.assertEqual(call("report", "--error-file", str(err)).returncode, 0)
        self.assertNotIn(b"CC Switch", (self.root / "quota.db").read_bytes())

    def test_multi_agent(self):
        for agent in WALLS:
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as d:
                self.scenario(agent, Path(d))

    def scenario(self, agent, root):
        env = dict(self.env, AUTO_RESUME_HOME=str(root))
        with patch.multiple(
            ar,
            STATE=root,
            INCLUDE=root / "include",
            WINDOWS=False,
            proc=lambda _: True,
            same_target=lambda *_: True,
            route_changed=lambda *_: False,
            read_screens=lambda _: {"main": WALLS[agent]},
            deliver_tmux=lambda *_: {"main"},
        ):
            pool = Pool(ar, agent, "team")
            children = []
            try:
                for i in range(6):
                    children.append(
                        subprocess.Popen(
                            [
                                sys.executable,
                                DRIVER,
                                "main",
                                agent,
                                "run",
                                "--agent",
                                agent,
                                "--pool",
                                "team",
                                "--timeout",
                                "40",
                                "--retry-on-limit",
                                "--",
                                sys.executable,
                                DRIVER,
                                "provider",
                                agent,
                                f"job-{i}",
                            ],
                            env=env,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                        )
                    )
                deadline = time.monotonic() + 15
                while pool.poll()[0] == "ok":
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(0.03)
                ar.write_listed(
                    {1: dict(tty="main", agent=agent, pool="team", recheck="1")}
                )
                ar.fire_locked()
                self.assertEqual(ar.listed()[1]["state"], "walled")
                for attempt in [1, 2]:
                    if attempt == 2:
                        (root / "recovered").touch()
                    self.due(pool)
                    deadline = time.monotonic() + 12
                    while True:
                        with pool.transaction() as db:
                            state, due = db.execute(
                                "SELECT status,due FROM pools"
                            ).fetchone()
                        if due > time.time():
                            break
                        self.assertLess(time.monotonic(), deadline)
                        time.sleep(0.03)
                    self.assertEqual(state, "limited" if attempt == 1 else "ok")
                    self.assertEqual(
                        (root / "probes").read_text().splitlines(), [agent] * attempt
                    )
                    if attempt == 1:
                        self.assertFalse(list(root.glob("done-*")))
                        self.assertTrue(all(c.poll() is None for c in children))
                sessions = ar.listed()
                sessions[1]["probe"] = "1"
                ar.write_listed(sessions)
                ar.fire_locked()
                self.assertIn("nudged", ar.listed()[1])
                for child in children:
                    out, err = child.communicate(timeout=10)
                    self.assertEqual(child.returncode, 0, err)
                    self.assertEqual(out.strip(), b"ok")
                    self.assertIn(WALLS[agent].splitlines()[0].encode(), err)
                self.assertEqual(len(list(root.glob("done-*"))), 6)
                self.assertEqual(len((root / "probes").read_text().splitlines()), 2)
            finally:
                for child in children:
                    if child.poll() is None:
                        child.kill()
                    child.communicate()

    def test_late_owner_and_recovery(self):
        pool = Pool(ar, "codex", "late")
        pool.report()
        self.due(pool)

        def late(agent):
            future = time.time() + 120
            with (
                patch.object(ar.time, "time", return_value=future),
                patch.object(
                    ar, "run_probe", return_value=("limited", "429 Too Many Requests")
                ),
            ):
                self.assertEqual(pool.poll()[0], "limited")
            return "ok", "stale"

        with patch.object(ar, "run_probe", side_effect=late):
            self.assertEqual(pool.poll()[0], "pending")
        self.assertEqual(pool.wait(0.02), 3)

    def test_auth_and_lease_timeout(self):
        pool = Pool(ar, "agy", "personal")
        pool.report()
        self.due(pool)
        with patch.object(ar, "run_probe", return_value=("error", "timeout")):
            self.assertEqual(pool.wait(0.02), 3)
        with patch.object(ar, "run_probe", return_value=("error", "401 Unauthorized")):
            self.assertEqual(pool.wait(), 4)
        self.due(pool)
        with patch.object(ar, "run_probe", return_value=("ok", "hello")):
            self.assertEqual(pool.wait(), 0)

    def test_waiter_cancellation(self):
        pool = Pool(ar, "grok", "test")
        pool.report()
        with patch.object(ar.time, "sleep", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                pool.wait()
        self.assertEqual(pool.poll()[0], "pending")

    def test_staggered_walls(self):
        pool = Pool(ar, "claude", "a")
        t = time.time()
        with patch.object(ar.time, "time", return_value=t):
            pool.report()
        with patch.object(ar.time, "time", return_value=t + 119):
            pool.report()
            self.assertEqual(pool.poll(), ("pending", t + 120))

    def test_process_exit_during_probe(self):
        pool = Pool(ar, "codex", "exit")
        pool.report()
        self.due(pool)
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import os,sys;sys.path.insert(0,sys.argv[1]);import auto_resume as a;"
                "a.run_probe=lambda *args:os._exit(0);"
                "a.quota_pool.Pool(a,'codex','exit').poll()",
                str(Path(__file__).resolve().parents[1] / "scripts"),
            ],
            env=self.env,
            check=True,
            timeout=10,
        )
        self.assertEqual(pool.poll()[0], "pending")
        with (
            patch.object(ar.time, "time", return_value=time.time() + 110),
            patch.object(ar, "run_probe", return_value=("ok", "hello")),
        ):
            self.assertEqual(pool.wait(), 0)

    def test_terminal_probe_releases_workers(self):
        for agent in WALLS:
            with (
                self.subTest(agent=agent),
                patch.multiple(
                    ar,
                    WINDOWS=False,
                    proc=lambda _: True,
                    same_target=lambda *_: True,
                    route_changed=lambda *_: False,
                    read_screens=lambda _: {"a": WALLS[agent]},
                    deliver_tmux=lambda *_: {"a"},
                ),
                patch.object(ar, "run_probe", return_value=("ok", "hello")) as probe,
            ):
                ar.write_listed(
                    {1: dict(tty="a", agent=agent, pool="terminal", recheck="1")}
                )
                ar.fire_locked()
                pool = Pool(ar, agent, "terminal")
                self.assertEqual(pool.poll()[0], "pending")
                with patch.object(ar.time, "time", return_value=time.time() + 125):
                    ar.fire_locked()
                    self.assertEqual(pool.wait(), 0)
                probe.assert_called_once_with(agent)

    def test_probe_interval_includes_command_time(self):
        pool = Pool(ar, "codex", "timing")
        pool.report()
        now = time.time() + 120

        def slow(agent):
            nonlocal now
            now += 5
            return "limited", "429 Too Many Requests"

        with (
            patch.object(ar.time, "time", lambda: now),
            patch.object(ar, "run_probe", side_effect=slow),
        ):
            self.assertEqual(pool.poll()[0], "limited")
            now += 115
            self.assertEqual(pool.poll()[0], "limited")
