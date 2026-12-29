import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nudge as tool


REAL_PROC = tool.proc


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        state = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for key in ("STATE", "INCLUDE", "LOCK", "CONFIG", "LOG", "TEST_REQUEST", "VERIFIED"):
            stack.enter_context(patch.object(tool, key, state if key == "STATE" else state / key))
        stack.enter_context(patch.object(tool, "backend", return_value="cron"))
        stack.enter_context(patch.object(tool.shutil, "which", return_value="crontab"))
        self.run_cmd = stack.enter_context(patch.object(tool, "run"))
        self.process = {"tty": "/dev/old", "started": "123", "command": "codex"}
        stack.enter_context(patch.object(tool, "proc", return_value=self.process))
        stack.enter_context(patch.object(tool, "find_target", return_value=(111, "/dev/old")))
        stack.enter_context(patch.object(tool, "ensure_installed"))
        stack.enter_context(redirect_stdout(io.StringIO()))
        stack.enter_context(redirect_stderr(io.StringIO()))

    def cli(self, *args):
        with patch.object(sys, "argv", ["helper", *args]):
            tool.main()

    def test_cron_read_errors_never_write(self):
        for action in (tool.install, tool.uninstall):
            for code, error in [(1, "permission denied"), (2, "I/O error"), (127, "missing")]:
                with self.subTest(action=action.__name__, code=code):
                    self.run_cmd.reset_mock()
                    self.run_cmd.return_value = subprocess.CompletedProcess([], code, "", error)
                    with self.assertRaises(SystemExit):
                        action()
                    self.assertEqual([c.args[0] for c in self.run_cmd.call_args_list],
                                     [["crontab", "-l"]])

    def test_cron_first_install_and_removal_failure(self):
        self.run_cmd.side_effect = [
            subprocess.CompletedProcess([], 1, "", "no crontab for example\n"),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
        tool.install()
        line = self.run_cmd.call_args.kwargs["input"]
        self.assertIn(tool.CRON_MARK, line)
        self.run_cmd.side_effect = [
            subprocess.CompletedProcess([], 0, "other job\n" + line, ""),
            subprocess.CompletedProcess([], 1, "", "write failed"),
        ]
        with self.assertRaises(SystemExit):
            tool.uninstall()
        self.assertEqual(self.run_cmd.call_args.kwargs["input"], "other job\n")

    def test_pid_reuse_and_legacy_entries_expire(self):
        for change in ({"tty": "/dev/new"}, {"started": "124"}, {}):
            with self.subTest(change=change), ExitStack() as stack:
                self.process.update(tty="/dev/old", started="123")
                self.cli("on")
                entry = tool.listed()[111]
                self.assertEqual(entry["started"], "123")
                entry.update(probe="1", last="1")
                if not change:
                    del entry["started"]
                tool.write_listed({111: entry})
                self.process.update(change)
                send = stack.enter_context(patch.object(tool, "deliver_tmux", return_value=set()))
                tool.fire_locked()
                self.assertFalse(tool.listed())
                send.assert_not_called()

    def test_anchored_recurrence_never_starts_early(self):
        start = 1800000000
        with ExitStack() as stack:
            stack.enter_context(patch.object(tool, "WINDOWS", False))
            stack.enter_context(patch.object(tool, "next_local_time", return_value=start))
            clock = stack.enter_context(patch.object(tool.time, "time", return_value=start - 60))
            send = stack.enter_context(patch.object(tool, "deliver_tmux", return_value={"/dev/old"}))
            self.cli("on", "--every", "20", "--anchor-at", "07:30")
            clock.return_value = start - 1
            tool.fire_locked()
            send.assert_not_called()
            self.cli("on", "--every", "10")
            tool.fire_locked()
            send.assert_not_called()
            clock.return_value = start
            tool.fire_locked()
            send.assert_called_once()
            self.assertNotIn("anchor_at", tool.listed()[111])
            clock.return_value = start + 600
            tool.fire_locked()
            self.assertEqual(send.call_count, 2)

    def test_live_pid_requires_explicit_intent_before_install(self):
        with patch.object(tool, "installed", return_value=False), patch.object(tool, "install") as install, \
                patch.object(tool, "e2e_test", return_value=True) as test:
            with self.assertRaises(SystemExit):
                self.cli("test", "--pid", "111")
            install.assert_not_called()
            test.assert_not_called()

    def test_disposable_and_live_identity_checks(self):
        for live in (True, False):
            with self.subTest(live=live), ExitStack() as stack:
                stack.enter_context(patch.object(tool, "installed", return_value=True))
                stack.enter_context(patch.object(tool, "spawn_target", return_value=lambda: None))
                stack.enter_context(patch.object(tool.time, "sleep"))
                ready = type("Ready", (), {"group": lambda self, n: "111"})()
                stack.enter_context(patch.object(tool, "wait_for", return_value=ready))

                def trigger():
                    self.assertTrue(tool.same_target(111, tool.listed(tool.TEST_REQUEST)[111]))
                    return True

                stack.enter_context(patch.object(tool, "trigger_now", side_effect=trigger))
                with self.assertRaises(SystemExit) as result:
                    self.cli("test", *(["--pid", "111", "--live-input"] if live else ["--channel", "tmux"]))
                self.assertEqual(result.exception.code, 0)
                self.assertEqual(tool.VERIFIED.exists(), not live)

    def test_unix_process_snapshot(self):
        self.run_cmd.return_value = subprocess.CompletedProcess(
            [], 0, "1 pts/5 Mon Dec  7 07:02:31 2026 codex --resume x\n", ""
        )
        with patch.object(tool, "WINDOWS", False):
            # Exercise the parser before the test fixture substitutes a mock process.
            snapshot = REAL_PROC(111)
        self.assertEqual(snapshot["started"], "Mon-Dec-7-07:02:31-2026")
        self.assertEqual(snapshot["tty"], "/dev/pts/5")
        self.assertEqual(snapshot["command"], "codex --resume x")
