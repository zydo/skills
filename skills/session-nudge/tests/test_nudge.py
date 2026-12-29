import io
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nudge


class StatusTests(unittest.TestCase):
    def test_status_reports_missing_scheduler_without_installing_it(self):
        output = io.StringIO()
        with (
            patch.object(sys, "argv", ["nudge.py", "status"]),
            patch.object(nudge, "installed", return_value=False),
            patch.object(nudge, "install") as install,
            patch.object(nudge, "find_target", return_value=(10, "/dev/ttys010")),
            patch.object(nudge, "listed", return_value={}),
            patch.object(nudge, "proc", return_value={"command": "codex"}),
            redirect_stdout(output),
        ):
            nudge.main()
        install.assert_not_called()
        self.assertIn("scheduler job is missing", output.getvalue())
        self.assertIn("disabled", output.getvalue())


class FindTargetTests(unittest.TestCase):
    def test_api_worker_finds_the_unique_tui_in_the_project(self):
        shell = {"ppid": 1, "tty": None, "command": "bash -lc codex"}
        with ExitStack() as stack:
            stack.enter_context(patch.dict(nudge.os.environ, {"CLAUDE_PID": ""}, clear=True))
            stack.enter_context(patch.object(nudge, "claude_sessions", return_value=[]))
            stack.enter_context(patch.object(nudge.os, "getppid", return_value=100))
            stack.enter_context(
                patch.object(nudge, "proc", side_effect=lambda pid: shell if pid == 100 else None)
            )
            stack.enter_context(
                patch.object(nudge, "agent_tuis_in_cwd", return_value=[(90636, "/dev/ttys018")])
            )
            stack.enter_context(patch.object(nudge.os, "getcwd", return_value="/workspace/app"))
            self.assertEqual(nudge.find_target(None), (90636, "/dev/ttys018"))

    def test_api_worker_refuses_to_guess_between_project_terminals(self):
        shell = {"ppid": 1, "tty": None, "command": "bash -lc codex"}
        output = io.StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch.dict(nudge.os.environ, {"CLAUDE_PID": ""}, clear=True))
            stack.enter_context(patch.object(nudge, "claude_sessions", return_value=[]))
            stack.enter_context(patch.object(nudge.os, "getppid", return_value=100))
            stack.enter_context(
                patch.object(nudge, "proc", side_effect=lambda pid: shell if pid == 100 else None)
            )
            stack.enter_context(
                patch.object(
                    nudge,
                    "agent_tuis_in_cwd",
                    return_value=[(10, "/dev/ttys010"), (20, "/dev/ttys020")],
                )
            )
            stack.enter_context(patch.object(nudge.os, "getcwd", return_value="/workspace/app"))
            stack.enter_context(redirect_stdout(output))
            self.assertIsNone(nudge.find_target(None))
        self.assertIn("--pid 10", output.getvalue())
        self.assertIn("--pid 20", output.getvalue())

    def test_macos_cwd_reader_parses_lsof_output(self):
        result = subprocess.CompletedProcess(
            ["lsof"], 0, "p90636\nf cwd\nn/workspace/app\n", ""
        )
        with patch.object(nudge, "SYSTEM", "Darwin"), patch.object(
            nudge, "run", return_value=result
        ):
            self.assertEqual(nudge.process_cwd(90636), "/workspace/app")


class OneTimeNudgeTests(unittest.TestCase):
    def test_anchor_last_fires_first_at_the_anchor_minute(self):
        anchor = time.mktime((2026, 11, 15, 7, 30, 0, -1, -1, -1))
        last = int(nudge.anchor_last(anchor, 305))
        self.assertEqual(last + 305 * 60, anchor)
        # The fire tick delivers when now - last >= every*60 - 30: due at the
        # anchor minute, not one tick before it.
        self.assertGreaterEqual(anchor - last, 305 * 60 - 30)
        self.assertLess((anchor - 60) - last, 305 * 60 - 30)

    def test_local_time_rolls_to_tomorrow_when_it_has_passed(self):
        passed = time.mktime((2026, 10, 11, 2, 2, 0, -1, -1, -1))
        local = time.localtime(nudge.next_local_time("02:01", passed))
        self.assertEqual((local.tm_year, local.tm_mon, local.tm_mday), (2026, 10, 12))
        self.assertEqual((local.tm_hour, local.tm_min), (2, 1))

    def test_local_time_rejects_invalid_input(self):
        for value in ("25:00", "2:01", "02:60"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                nudge.next_local_time(value, 0)

    def test_scheduled_nudge_stays_queued_before_its_time(self):
        pid, tty = 90636, "/dev/ttys018"
        with tempfile.TemporaryDirectory(prefix="session-nudge-") as temp:
            state = Path(temp)
            include = state / "include"
            process = {"ppid": 1, "tty": tty, "started": "42", "command": "codex --yolo"}
            config = {"interval_minutes": 61, "message": "{now}: next {next}"}
            with ExitStack() as stack:
                stack.enter_context(patch.object(nudge, "STATE", state))
                stack.enter_context(patch.object(nudge, "INCLUDE", include))
                stack.enter_context(patch.object(nudge, "LOCK", state / "lock"))
                stack.enter_context(patch.object(nudge, "TEST_REQUEST", state / "test-request"))
                stack.enter_context(patch.object(nudge, "config", return_value=config))
                stack.enter_context(patch.object(nudge, "proc", return_value=process))
                stack.enter_context(patch.object(nudge, "is_agent_tui", return_value=process))
                stack.enter_context(patch.object(nudge, "log"))
                delivery = stack.enter_context(patch.object(nudge, "deliver_iterm2", return_value={tty}))
                stack.enter_context(patch.object(nudge, "deliver_tmux", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_wezterm", return_value=set()))
                at = int(time.time()) + 120
                nudge.schedule_once(pid, tty, at)
                with patch.object(nudge.time, "time", return_value=at - 60):
                    nudge.fire_locked()
                self.assertIn("once_at=", include.read_text())
                delivery.assert_not_called()

    def test_one_time_delivery_is_removed_and_sent_only_once(self):
        pid, tty = 90636, "/dev/ttys018"
        with tempfile.TemporaryDirectory(prefix="session-nudge-") as temp:
            state = Path(temp)
            include = state / "include"
            config = {
                "interval_minutes": 61,
                "message": "[{now}] Automated nudge; next {next}",
            }
            process = {"ppid": 1, "tty": tty, "started": "42", "command": "codex --yolo"}
            sent = []
            with ExitStack() as stack:
                stack.enter_context(patch.object(nudge, "STATE", state))
                stack.enter_context(patch.object(nudge, "INCLUDE", include))
                stack.enter_context(patch.object(nudge, "LOCK", state / "lock"))
                stack.enter_context(patch.object(nudge, "TEST_REQUEST", state / "test-request"))
                stack.enter_context(patch.object(nudge, "config", return_value=config))
                stack.enter_context(patch.object(nudge, "proc", return_value=process))
                stack.enter_context(patch.object(nudge, "is_agent_tui", return_value=process))
                stack.enter_context(patch.object(nudge, "log"))
                stack.enter_context(patch.object(nudge, "deliver_tmux", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_wezterm", return_value=set()))
                stack.enter_context(
                    patch.object(
                        nudge,
                        "deliver_iterm2",
                        side_effect=lambda targets, message: (sent.append(message) or {tty}),
                    )
                )
                nudge.schedule_once(pid, tty, int(time.time()) - 1)
                self.assertIn("once_at=", include.read_text())
                nudge.fire_locked()
                self.assertEqual(len(sent), 1)
                self.assertIn("none (one-time nudge)", sent[0])
                self.assertEqual(include.read_text(), "")
                nudge.fire_locked()
                self.assertEqual(len(sent), 1)


class FailedDeliveryKeepsScheduleTests(unittest.TestCase):
    def test_iterm_timeout_keeps_one_time_nudge_due(self):
        with tempfile.TemporaryDirectory(prefix="session-nudge-") as temp:
            state = Path(temp)
            include = state / "include"
            pid, tty = 90636, "/dev/ttys018"
            process = {"ppid": 1, "tty": tty, "started": "42", "command": "claude"}
            with ExitStack() as stack:
                stack.enter_context(patch.object(nudge, "STATE", state))
                stack.enter_context(patch.object(nudge, "INCLUDE", include))
                stack.enter_context(patch.object(nudge, "LOCK", state / "lock"))
                stack.enter_context(patch.object(nudge, "TEST_REQUEST", state / "test-request"))
                stack.enter_context(patch.object(nudge, "config", return_value={
                    "interval_minutes": 61, "message": "[{now}] next {next}"}))
                stack.enter_context(patch.object(nudge, "proc", return_value=process))
                stack.enter_context(patch.object(nudge, "is_agent_tui", return_value=process))
                stack.enter_context(patch.object(nudge, "log"))
                stack.enter_context(patch.object(nudge, "deliver_tmux", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_wezterm", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_screen", return_value=set()))

                def fail(targets, message):
                    nudge.deliver_iterm2.last_error = "AppleEvent timed out. (-1712)"
                    return set()

                stack.enter_context(patch.object(nudge, "deliver_iterm2", side_effect=fail))
                nudge.schedule_once(pid, tty, int(time.time()) - 1)
                nudge.fire_locked()
                self.assertIn("once_at=", include.read_text())

    def test_timeout_then_success_sends_the_kept_nudge(self):
        with tempfile.TemporaryDirectory(prefix="session-nudge-") as temp:
            state = Path(temp)
            include = state / "include"
            pid, tty = 90636, "/dev/ttys018"
            process = {"ppid": 1, "tty": tty, "started": "42", "command": "claude"}
            calls = {"n": 0}

            def deliver(targets, message):
                calls["n"] += 1
                if calls["n"] == 1:
                    nudge.deliver_iterm2.last_error = "AppleEvent timed out. (-1712)"
                    return set()
                nudge.deliver_iterm2.last_error = ""
                return {tty}

            with ExitStack() as stack:
                stack.enter_context(patch.object(nudge, "STATE", state))
                stack.enter_context(patch.object(nudge, "INCLUDE", include))
                stack.enter_context(patch.object(nudge, "LOCK", state / "lock"))
                stack.enter_context(patch.object(nudge, "TEST_REQUEST", state / "test-request"))
                stack.enter_context(patch.object(nudge, "config", return_value={
                    "interval_minutes": 61, "message": "[{now}] next {next}"}))
                stack.enter_context(patch.object(nudge, "proc", return_value=process))
                stack.enter_context(patch.object(nudge, "is_agent_tui", return_value=process))
                stack.enter_context(patch.object(nudge, "log"))
                stack.enter_context(patch.object(nudge, "deliver_tmux", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_wezterm", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_screen", return_value=set()))
                stack.enter_context(patch.object(nudge, "deliver_iterm2", side_effect=deliver))
                nudge.schedule_once(pid, tty, int(time.time()) - 1)
                nudge.fire_locked()
                self.assertIn("once_at=", include.read_text())
                nudge.fire_locked()
                self.assertEqual(include.read_text(), "")
                self.assertEqual(calls["n"], 2)



class AgentRecognitionTests(unittest.TestCase):
    def test_agy_is_an_agent_and_not_a_substring(self):
        self.assertIsNotNone(nudge.AGENT_RE.search("/usr/local/bin/agy --print"))
        self.assertIsNotNone(nudge.AGENT_RE.search("agy.exe"))
        self.assertIsNone(nudge.AGENT_RE.search("agency"))
        self.assertIsNone(nudge.AGENT_RE.search("magyar"))
        self.assertIsNotNone(nudge.AGENT_WORD.search("agy --dangerously-skip-permissions"))
        self.assertIsNone(nudge.AGENT_WORD.search("agency"))


if __name__ == "__main__":
    unittest.main()
