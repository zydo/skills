import io
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import auto_resume as ar

# Real shapes from ~/.claude/projects transcripts and current TUIs.
WALL_ZH = (
    "API Error: 503 所有供应商已熔断，无可用渠道. This is a server-side issue, "
    "usually temporary — try again in a moment.\n\n❯ ? for shortcuts"
)
WALL_RELAY = (
    "API Error: Request rejected (429) · [1308][Usage limit reached for 5 hour. "
    "Your limit will reset at 2026-10-20 05:55:31] (error type api_error)\n\n❯ "
)
WALL_PLAN = "Usage limit reached · limit resets 7:00pm\n\n❯ ? for shortcuts"
WALL_CODEX = "You've hit your usage limit. Your limit will reset at 3:00 PM\n▌"
# Antigravity CLI (agy): strings its binary shows on a quota wall.
WALL_PROXY = (
    "unexpected status 403 Forbidden: CC Switch local proxy failed while handling "
    "Codex endpoint /responses. cause: Codex 官方额度保护 (quota protection): "
    "每周 (weekly): 100.00% ≥ 98%（重置 / reset: 2027-01-02T22:50:13+00:00）。"
    "已暂停新的官方请求"
)
LOW_BALANCE = "⚠ weekly limit: only 2% left · resets at 2:50 PM on 2 Jan · /status"
WALL_AGY = "Quota limit reached\nMODEL CREDITS  Refreshes in 2h 13m\n> "
WALL_AGY_CREDITS = "Out of credits · Upgrade to keep going\n> "
BUSY = "✻ Cogitating… (esc to interrupt · 12 tokens · up arrow to edit)"
DIALOG = "Allow Bash command? (esc to cancel)"
IDLE = "⏺ Done. The tests pass.\n\n❯ ? for shortcuts   Context left until auto-compact: 91%"


def wall_texts():
    return [WALL_ZH, WALL_RELAY, WALL_PLAN, WALL_CODEX, WALL_AGY, WALL_AGY_CREDITS]


class ClassifyTests(unittest.TestCase):
    def test_proxy_protection_and_low_balance(self):
        for text in (WALL_PROXY, "Official requests\npaused", WALL_PROXY + "\n" + LOW_BALANCE,
                     LOW_BALANCE.replace("2%", "0%")):
            self.assertEqual(ar.classify_screen(text), "walled")
        self.assertEqual(ar.classify_screen(LOW_BALANCE), "idle")
        self.assertEqual(ar.classify_screen("403 Forbidden"), "idle")
        self.assertEqual(ar.classify_screen(WALL_PROXY + "\n" + BUSY), "busy")

    def test_every_real_wall_shape_is_walled(self):
        for text in wall_texts():
            with self.subTest(text=text[:40]):
                self.assertEqual(ar.classify_screen(text), "walled")

    def test_usage_warning_is_not_a_wall(self):
        text = ("⏺ Published.\n\n  You've used 92% of your weekly limit · resets Dec 19 at 11am "
                "(America/Los_Angeles) · try /model sonnet · ~2× runway\n\n❯ ")
        self.assertEqual(ar.classify_screen(text), "idle")

    def test_busy_beats_a_wall_error_line(self):
        text = WALL_ZH.splitlines()[0] + "\n" + BUSY
        self.assertEqual(ar.classify_screen(text), "busy")

    def test_dialog_counts_as_busy(self):
        self.assertEqual(ar.classify_screen(DIALOG), "busy")

    def test_excluded_stalls_are_idle(self):
        for text in (
            "API Error: Claude's response exceeded the 32000 output token maximum.\n❯",
            "API Error: 400 The requested model is not supported.\n❯",
            "API Error: 400 [1301][System detected potentially unsafe or sensitive "
            "content in input or generation.]\n❯",
            "API Error: 422 格式转换错误: Your input exceeds the context window of "
            "this model.\n❯",
        ):
            with self.subTest(text=text[:40]):
                self.assertEqual(ar.classify_screen(text), "idle")

    def test_wall_far_above_the_bottom_is_idle(self):
        text = "\n".join(
            ["usage limit reached box"] + [f"chat {i}" for i in range(24)] + ["⏺ ok", IDLE]
        )
        self.assertEqual(ar.classify_screen(text), "idle")

    def test_idle_normal_screen(self):
        self.assertEqual(ar.classify_screen(IDLE), "idle")

    def test_empty_screen_is_unknown(self):
        self.assertEqual(ar.classify_screen(""), "unknown")
        self.assertEqual(ar.classify_screen(None), "unknown")
        self.assertEqual(ar.classify_screen("\n\n\n"), "unknown")

    def test_stream_disconnect_and_draft(self):
        error = "■ stream disconnected before completion: error sending request"
        self.assertEqual(ar.classify_screen(error), "walled")
        for prompt in ("❯", "›", "▌"):
            self.assertEqual(ar.classify_screen(error + "\n" + prompt + " wait"), "busy")

    def test_network_outage_counts_as_a_wall(self):
        self.assertEqual(
            ar.classify_screen(
                "API Error: Can't reach the API server — check your internet or "
                "DNS (ENOTFOUND) (error type server_error)\n\n❯ "
            ),
            "walled",
        )


class PatternTests(unittest.TestCase):
    def test_builtin_catalog_has_all_three_groups(self):
        stalls, excludes, catalog = ar.load_patterns()
        self.assertTrue(any("api" in s for s in stalls))
        self.assertTrue(any("context window" in e for e in excludes))
        self.assertTrue(any("usage limit reached" in c for c in catalog))
        self.assertTrue(any("熔断" in c for c in catalog))

    def test_local_patterns_file_is_merged(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / "patterns"
            local.write_text("# comment\n\nmy-private-wall-phrase\n!never-resume-this\n")
            with patch.object(ar, "LOCAL_PATTERNS", local):
                stalls, excludes, catalog = ar.load_patterns()
            self.assertIn("my-private-wall-phrase", catalog)
            self.assertIn("never-resume-this", excludes)

    def test_invalid_patterns_are_dropped(self):
        with patch.object(ar, "log", lambda *_: None):
            broken = ar.compile_patterns(["ok-pattern", "(unclosed"])
        self.assertIsNotNone(broken)
        self.assertTrue(broken.search("saw an OK-PATTERN here"))
        self.assertFalse(broken.search("(unclosed"))


class ParseResetTests(unittest.TestCase):
    def setUp(self):
        # 2026-11-10 12:00:00 local, so "today" boundaries are deterministic.
        self.now = time.mktime((2026, 11, 10, 12, 0, 0, -1, -1, -1))

    def test_codex_year_rollover_and_proxy_offsets(self):
        now = datetime(2026, 12, 27, 3, 6).timestamp()
        self.assertEqual(ar.parse_reset_time(LOW_BALANCE, now, fresh=False),
                         datetime(2027, 1, 2, 14, 50).timestamp())
        for stamp in ("22:50:13+00:00", "22:50:13Z", "14:50:13-08:00", "14:50:13-0800"):
            text = WALL_PROXY.replace("22:50:13+00:00", stamp)
            self.assertEqual(ar.parse_reset_time(text, now),
                             datetime(2027, 1, 2, 22, 50, 13, tzinfo=ZoneInfo("UTC")).timestamp())

    def test_iso_datetime_from_relay_messages(self):
        got = ar.parse_reset_time(
            "[1308][Usage limit reached for 5 hour. Your limit will reset at "
            "2026-10-20 05:55:31]", now=self.now)
        self.assertEqual(
            datetime.fromtimestamp(got), datetime(2026, 10, 20, 5, 55, 31))

    def test_reltime(self):
        got = ar.parse_reset_time(
            "Usage limit reached · continuing automatically in 2h 13m", now=self.now)
        self.assertEqual(got, int(self.now) + 2 * 3600 + 13 * 60)

    def test_12h_clock_rolls_to_tomorrow_when_passed(self):
        got = ar.parse_reset_time("resets at 7:00am", now=self.now)
        local = datetime.fromtimestamp(got)
        self.assertEqual((local.year, local.month, local.day), (2026, 11, 11))
        self.assertEqual((local.hour, local.minute), (7, 0))

    def test_12h_clock_stays_today_when_ahead(self):
        got = ar.parse_reset_time("resets at 7pm", now=self.now)
        self.assertEqual(datetime.fromtimestamp(got), datetime(2026, 11, 10, 19, 0))

    def test_named_zone(self):
        # One hour before 5pm Shanghai, so the moment is safely in the future
        # regardless of this machine's local timezone.
        five_pm = datetime(2026, 11, 10, 17, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
        now = int(five_pm.timestamp()) - 3600
        got = ar.parse_reset_time("resets at 5pm (Asia/Shanghai)", now=now)
        self.assertEqual(datetime.fromtimestamp(got, ZoneInfo("Asia/Shanghai")), five_pm)

    def test_month_day(self):
        got = ar.parse_reset_time("resets Nov 17 6:00pm", now=self.now)
        self.assertEqual(datetime.fromtimestamp(got), datetime(2026, 11, 17, 18, 0))

    def test_agy_refreshes_in(self):
        got = ar.parse_reset_time(WALL_AGY, now=self.now)
        self.assertEqual(got, int(self.now) + 2 * 3600 + 13 * 60)

    def test_newest_message_wins(self):
        text = "resets 9am (Asia/Tokyo)\n" + "old output\n" * 2000 + "You've hit your 5-hour limit · resets 6:30pm"
        got = ar.parse_reset_time(text, now=self.now)
        self.assertEqual(datetime.fromtimestamp(got), datetime(2026, 11, 10, 18, 30))

    def test_old_notice_on_screen_is_not_moved_to_tomorrow_or_next_year(self):
        for text in ("resets 11:40am", "resets Nov 9 6:00pm"):
            with self.subTest(text=text):
                self.assertIsNone(ar.parse_reset_time(text, now=self.now, fresh=False))
        got = ar.parse_reset_time("resets 2:40am", now=self.now + 11 * 3600, fresh=False)
        self.assertEqual(datetime.fromtimestamp(got), datetime(2026, 11, 11, 2, 40))

    def test_no_usable_time(self):
        for text in ("", "limit reached", "Usage limit reached · try later"):
            with self.subTest(text=text):
                self.assertIsNone(ar.parse_reset_time(text, now=self.now))


class ProbeTests(unittest.TestCase):
    def test_default_commands_per_agent(self):
        with patch.object(ar, "config", return_value={"probe_command": ""}):
            with patch.dict(ar.os.environ, {}, clear=True):
                self.assertEqual(ar.probe_command("claude")[0], "claude")
                self.assertEqual(ar.probe_command("codex")[:2], ["codex", "exec"])
                self.assertEqual(ar.probe_command("grok")[:2], ["grok", "-p"])
                self.assertEqual(ar.probe_command("agy")[:2], ["agy", "-p"])
                self.assertIn("hello", ar.probe_command("unknown-agent"))

    def test_env_override_is_used_verbatim(self):
        with patch.dict(ar.os.environ, {"AUTO_RESUME_PROBE_CMD": "echo ok"}, clear=True):
            self.assertEqual(ar.probe_command("claude"), ["echo", "ok"])

    def test_agent_of_reads_the_tui_command(self):
        def proc(pid):
            return {"ppid": 1, "tty": "/dev/ttys001",
                    "command": f"/opt/homebrew/bin/{pid} --flag"}
        self.assertEqual(ar.agent_of(1, {"agent": "codex"}), "codex")
        with patch.object(ar, "proc", side_effect=lambda p: {
                "ppid": 1, "tty": "/dev/ttys001", "started": "42", "command": "claude --resume x"}):
            self.assertEqual(ar.agent_of(2, {}), "claude")
        with patch.object(ar, "proc", side_effect=lambda p: {
                "ppid": 1, "tty": "/dev/ttys001",
                "command": "/opt/example/.local/bin/agy --dangerously-skip-permissions"}):
            self.assertEqual(ar.agent_of(3, {}), "agy")
        self.assertTrue(ar.AGENT_RE.search("/opt/example/.local/bin/agy --resume x"))

    def _probe(self, stdout, stderr="", returncode=0):
        with tempfile.TemporaryDirectory() as temp:
            with ExitStack() as stack:
                stack.enter_context(patch.object(ar, "STATE", Path(temp)))
                stack.enter_context(patch.object(
                    ar, "config", return_value={
                        "probe_command": "", "probe_timeout_seconds": 90}))
                stack.enter_context(patch.dict(ar.os.environ, {}, clear=True))
                stack.enter_context(patch.object(
                    ar.shutil, "which", return_value=None))
                stack.enter_context(patch.object(
                    ar, "run", return_value=subprocess.CompletedProcess(
                        ["stub"], returncode, stdout, stderr)))
                return ar.run_probe("claude")

    def test_healthy_reply_is_ok(self):
        self.assertEqual(self._probe("Hello! Ready to help.")[0], "ok")

    def test_wall_reply_is_limited(self):
        for text in ("Usage limit reached. Your limit will reset at 7pm",
                     "API Error: 503 所有供应商已熔断，无可用渠道"):
            with self.subTest(text=text[:30]):
                self.assertEqual(self._probe(text, returncode=1)[0], "limited")

    def test_proxy_protection_after_verbose_startup(self):
        status, output = self._probe("", "startup warning\n" * 1000 + WALL_PROXY, 1)
        self.assertEqual(status, "limited")
        self.assertIn("quota protection", output)

    def test_other_failures_are_errors(self):
        self.assertEqual(self._probe("", "network unreachable", 2)[0], "error")

    def test_timeout_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            with ExitStack() as stack:
                stack.enter_context(patch.object(ar, "STATE", Path(temp)))
                stack.enter_context(patch.object(
                    ar, "config", return_value={
                        "probe_command": "", "probe_timeout_seconds": 90}))
                stack.enter_context(patch.dict(ar.os.environ, {}, clear=True))
                stack.enter_context(patch.object(ar.shutil, "which", return_value=None))

                def raise_timeout(cmd, **kw):
                    raise subprocess.TimeoutExpired(cmd, 90)
                stack.enter_context(patch.object(ar, "run", side_effect=raise_timeout))
                self.assertEqual(ar.run_probe("claude")[0], "error")


class FireFlowTests(unittest.TestCase):
    """fire_locked state machine with the screen, probe and delivery stubbed."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        state = Path(self.temp.name)
        self.include = state / "include"
        self.sent = []
        self.results = {}
        self.probe = ("ok", "")
        patches = [
            patch.object(ar, "STATE", state),
            patch.object(ar, "INCLUDE", self.include),
            patch.object(ar, "LOCK", state / "lock"),
            patch.object(ar, "TEST_REQUEST", state / "test-request"),
            patch.object(ar, "LOG", state / "log"),
            patch.object(ar, "config", return_value={
                "probe_minutes": 2, "probe_timeout_seconds": 90,
                "probe_command": "", "message": "[{now}] resume {next}"}),
            patch.object(ar, "log", lambda *_: None),
            patch.object(ar, "proc", return_value={
                "ppid": 1, "tty": "/dev/ttys001", "started": "42", "command": "claude --resume x"}),
            patch.object(ar, "is_agent_tui", return_value={
                "ppid": 1, "tty": "/dev/ttys001", "started": "42", "command": "claude --resume x"}),
            patch.object(ar, "read_screens", side_effect=self._screens),
            patch.object(ar, "run_probe", side_effect=self._probe_stub),
            patch.object(ar.shutil, "which", return_value=None),
            patch.object(ar, "deliver_tmux", side_effect=self._deliver),
            patch.object(ar, "deliver_wezterm", return_value=set()),
            patch.object(ar, "deliver_iterm2", return_value=set()),
            patch.object(ar, "deliver_screen", return_value=set()),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _screens(self, ttys):
        out = {}
        for tty in ttys:
            text = self.results.get("screen")
            if text is not None:
                out[tty] = text
        return out

    def _probe_stub(self, agent):
        outcome, text = self.probe
        return outcome, text

    def _deliver(self, targets, message):
        self.sent.append(message)
        return set(targets)

    def write_entry(self, **fields):
        ar.write_listed({4242: {"tty": "/dev/ttys001", "agent": "claude", "started": "42", **fields}})

    def read_entry(self):
        return ar.listed().get(4242, {})

    def test_healthy_prose_never_starts_a_probe(self):
        for screen in ("Added rate limit tests. All 12 tests passed.",
                       "Your credit balance is $35.00.", "The connection error was fixed.",
                       "I fixed the API error.", "Weekly limit: 67% remaining",
                       "Updated the service unavailable page.", "Rate limit tests passed"):
            with self.subTest(screen=screen), patch.object(ar.time, "time", return_value=1000) as clock:
                self.write_entry(recheck="1")
                self.results["screen"] = screen + "\n› "
                ar.fire_locked()
                clock.return_value += 121
                ar.fire_locked()
                ar.run_probe.assert_not_called()
                self.assertNotIn("probe", self.read_entry())
                self.assertFalse(self.sent)

    def test_process_replaced_during_probe(self):
        self.write_entry(probe="1")
        self.results["screen"] = WALL_RELAY
        def replace_process(agent):
            ar.is_agent_tui.return_value["started"] = "43"
            return "ok", "hello"
        with patch.object(ar, "run_probe", side_effect=replace_process):
            ar.fire_locked()
        ar.read_screens.assert_not_called()
        self.assertFalse(self.sent)
        self.assertEqual(ar.listed(), {})

    def test_first_read_schedules_probe_without_typing(self):
        self.write_entry(recheck=str(int(time.time()) - 5), state="")
        self.results["screen"] = WALL_RELAY
        ar.fire_locked()
        entry = self.read_entry()
        self.assertEqual(entry["state"], "walled")
        self.assertIn("probe", entry)
        self.assertNotIn("recheck", entry)
        self.assertEqual(self.sent, [])

    def test_known_reset_schedules_probe_after_it(self):
        self.write_entry(recheck=str(int(time.time()) - 5), state="")
        self.results["screen"] = WALL_RELAY  # "reset at 2026-10-20 05:55:31" is past
        ar.fire_locked()
        entry = self.read_entry()
        self.assertLess(int(entry["probe"]), int(time.time()) + 3 * 60)

    def test_probe_ok_while_still_walled_resumes(self):
        self.write_entry(probe=str(int(time.time()) - 5), state="walled")
        self.results["screen"] = WALL_RELAY  # re-read after probe still shows it
        ar.fire_locked()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("resume", self.sent[0])
        entry = self.read_entry()
        self.assertNotIn("probe", entry)
        self.assertIn("recheck", entry)

    @staticmethod
    def _plan_wall(minutes):
        at = datetime.fromtimestamp(time.time() + minutes * 60)
        return f"You've hit your 5-hour limit · resets {at:%I:%M%p}\n\n❯ ? for shortcuts"

    def test_reset_is_read_from_the_bottom_of_a_long_scrollback(self):
        self.write_entry(recheck=str(int(time.time()) - 5), state="")
        self.results["screen"] = "resets in 9h\n" + "older output\n" * 3000 + self._plan_wall(60)
        ar.fire_locked()
        self.assertAlmostEqual(int(self.read_entry()["reset"]), time.time() + 3600, delta=90)
        self.assertAlmostEqual(int(self.read_entry()["probe"]), time.time() + 120, delta=3)

    def test_early_recovery_while_reset_is_still_ahead(self):
        self.write_entry(probe="1", reset=str(int(time.time()) + 3600), state="walled")
        self.probe = ("ok", "Hello.")
        self.results["screen"] = self._plan_wall(60)
        ar.fire_locked()
        ar.fire_locked()
        self.assertEqual(len(self.sent), 1)
        self.assertNotIn("probe", self.read_entry())

    def test_proxy_protection_keeps_polling_after_nine_errors(self):
        self.write_entry(probe="1", state="walled", perr="9")
        self.probe = ("limited", WALL_PROXY)
        ar.fire_locked()
        entry = self.read_entry()
        self.assertNotIn("perr", entry)
        self.assertAlmostEqual(int(entry["probe"]), time.time() + 120, delta=3)
        self.assertEqual(self.sent, [])

    def test_previous_reset_timer_is_shortened(self):
        later = str(int(time.time()) + 3600)
        self.write_entry(probe=later, reset=later, state="walled")
        ar.fire_locked()
        self.assertAlmostEqual(int(self.read_entry()["probe"]), time.time() + 120, delta=3)

    def test_unreadable_screen_does_not_receive_a_resume(self):
        self.write_entry(probe="1", state="walled")
        ar.fire_locked()
        self.assertEqual(self.sent, [])
        self.assertIn("recheck", self.read_entry())

    def test_countdown_left_on_screen_does_not_block_after_the_reset(self):
        past = str(int(time.time()) - 30)
        self.write_entry(probe=past, reset=past, state="walled")
        self.results["screen"] = WALL_AGY
        ar.fire_locked()
        self.assertEqual(len(self.sent), 1)

    def test_wall_right_after_a_resume_backs_off(self):
        delays = []
        self.results["screen"] = WALL_ZH  # names no reset time
        strikes = "0"
        for _ in range(4):
            now = int(time.time())
            self.write_entry(recheck=str(now - 5), state="", nudged=str(now - 130), strikes=strikes)
            ar.fire_locked()
            entry = self.read_entry()
            strikes = entry["strikes"]
            delays.append(round((int(entry["probe"]) - now) / 60))
        self.assertEqual(delays, [8, 32, 60, 60])
        self.write_entry(recheck=str(now - 5), state="", nudged=str(now - 7200), strikes=strikes)
        ar.fire_locked()
        self.assertEqual(self.read_entry()["strikes"], "0")

    def test_probe_ok_with_session_running_again_types_nothing(self):
        self.write_entry(probe=str(int(time.time()) - 5), state="walled")
        self.results["screen"] = BUSY  # re-read: it resumed by itself
        ar.fire_locked()
        self.assertEqual(self.sent, [])
        entry = self.read_entry()
        self.assertIn("recheck", entry)
        self.assertNotIn("probe", entry)

    def test_probe_ok_with_wall_gone_from_screen_types_nothing(self):
        self.write_entry(probe=str(int(time.time()) - 5), state="walled")
        self.results["screen"] = IDLE  # continued by hand, turn finished
        ar.fire_locked()
        self.assertEqual(self.sent, [])
        entry = self.read_entry()
        self.assertEqual(entry["state"], "idle")
        self.assertIn("recheck", entry)
        self.assertNotIn("probe", entry)

    def test_ended_session_whose_pid_was_reused_is_dropped_unprobed(self):
        self.write_entry(probe=str(int(time.time()) - 5), state="walled")
        probed = []
        self.probe = ("ok", "hello")
        with patch.object(ar, "is_agent_tui", return_value=None), \
                patch.object(ar, "run_probe", side_effect=lambda a: probed.append(a) or self.probe):
            ar.fire_locked()
        self.assertEqual(probed, [])
        self.assertEqual(self.sent, [])
        self.assertEqual(ar.listed(), {})

    def test_probe_limited_schedules_next_round(self):
        self.write_entry(probe=str(int(time.time()) - 5), state="walled")
        self.probe = ("limited", "Usage limit reached. Your limit will reset at 7:00pm")
        ar.fire_locked()
        entry = self.read_entry()
        self.assertIn("probe", entry)
        self.assertEqual(self.sent, [])

    def test_ten_probe_errors_fall_back_to_watching(self):
        self.write_entry(probe=str(int(time.time()) - 5), state="walled", perr="9")
        self.probe = ("error", "connection refused")
        ar.fire_locked()
        entry = self.read_entry()
        self.assertNotIn("probe", entry)
        self.assertIn("recheck", entry)
        self.assertEqual(self.sent, [])

    def test_busy_then_walled_then_busy_transitions(self):
        self.write_entry(recheck=str(int(time.time()) - 5), state="")
        self.results["screen"] = BUSY
        ar.fire_locked()
        self.assertIn("recheck", self.read_entry())
        # still in the future: the next tick reads nothing
        ar.fire_locked()
        self.assertEqual(self.sent, [])
        # wall appears while working
        entries = ar.listed()
        entries[4242]["recheck"] = str(int(time.time()) - 5)
        ar.write_listed(entries)
        self.results["screen"] = WALL_ZH
        ar.fire_locked()
        self.assertIn("probe", self.read_entry())
        # endpoint returns, session resumes itself
        self.probe = ("ok", "")
        entries = ar.listed()
        entries[4242]["probe"] = str(int(time.time()) - 5)
        ar.write_listed(entries)
        self.results["screen"] = BUSY
        ar.fire_locked()
        self.assertEqual(self.sent, [])
        self.assertIn("recheck", self.read_entry())

    def test_idle_screen_keeps_watching_without_nudging(self):
        self.write_entry(recheck=str(int(time.time()) - 5), state="busy")
        self.results["screen"] = IDLE
        ar.fire_locked()
        entry = self.read_entry()
        self.assertEqual(entry["state"], "idle")
        self.assertIn("recheck", entry)
        self.assertEqual(self.sent, [])


class DeliveryTests(unittest.TestCase):
    def test_one_delivery_per_terminal_and_message_is_formatted(self):
        sent = []
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            with ExitStack() as stack:
                stack.enter_context(patch.object(ar, "STATE", state))
                stack.enter_context(patch.object(ar, "INCLUDE", state / "include"))
                stack.enter_context(patch.object(ar, "LOCK", state / "lock"))
                stack.enter_context(patch.object(ar, "TEST_REQUEST", state / "tr"))
                stack.enter_context(patch.object(ar, "LOG", state / "log"))
                stack.enter_context(patch.object(ar, "config", return_value={
                    "message": "[{now}] resume {next}"}))
                stack.enter_context(patch.object(ar, "log", lambda *_: None))
                stack.enter_context(patch.object(ar, "proc", return_value={
                    "ppid": 1, "tty": "/dev/ttys001", "started": "42", "command": "claude"}))
                stack.enter_context(patch.object(ar, "is_agent_tui", return_value={
                    "ppid": 1, "tty": "/dev/ttys001", "started": "42", "command": "claude"}))
                stack.enter_context(patch.object(
                    ar, "deliver_iterm2",
                    side_effect=lambda targets, msg: (sent.append(msg), set(targets))[1]))
                stack.enter_context(patch.object(ar, "deliver_tmux", return_value=set()))
                stack.enter_context(patch.object(ar, "deliver_wezterm", return_value=set()))
                stack.enter_context(patch.object(ar, "deliver_screen", return_value=set()))
                ar.TEST_REQUEST.write_text("4242 tty=/dev/ttys001 started=42\n4243 tty=/dev/ttys001 started=42\n")
                ar.fire_locked()
        self.assertEqual(len(sent), 1)
        self.assertRegex(sent[0], r"^\[\d\d:\d\d:\d\d [A-Z]+\] resume")
        self.assertNotIn("{now}", sent[0])


class FindTargetTests(unittest.TestCase):
    def test_api_worker_finds_the_unique_tui_in_the_project(self):
        shell = {"ppid": 1, "tty": None, "command": "bash -lc codex"}
        with ExitStack() as stack:
            stack.enter_context(patch.dict(ar.os.environ, {"CLAUDE_PID": ""}, clear=True))
            stack.enter_context(patch.object(ar, "claude_sessions", return_value=[]))
            stack.enter_context(patch.object(ar.os, "getppid", return_value=100))
            stack.enter_context(
                patch.object(ar, "proc", side_effect=lambda pid: shell if pid == 100 else None)
            )
            stack.enter_context(
                patch.object(ar, "agent_tuis_in_cwd", return_value=[(90636, "/dev/ttys018")])
            )
            stack.enter_context(patch.object(ar.os, "getcwd", return_value="/workspace/app"))
            self.assertEqual(ar.find_target(None), (90636, "/dev/ttys018"))

    def test_api_worker_refuses_to_guess_between_project_terminals(self):
        shell = {"ppid": 1, "tty": None, "command": "bash -lc codex"}
        output = io.StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch.dict(ar.os.environ, {"CLAUDE_PID": ""}, clear=True))
            stack.enter_context(patch.object(ar, "claude_sessions", return_value=[]))
            stack.enter_context(patch.object(ar.os, "getppid", return_value=100))
            stack.enter_context(
                patch.object(ar, "proc", side_effect=lambda pid: shell if pid == 100 else None)
            )
            stack.enter_context(
                patch.object(
                    ar,
                    "agent_tuis_in_cwd",
                    return_value=[(10, "/dev/ttys010"), (20, "/dev/ttys020")],
                )
            )
            stack.enter_context(patch.object(ar.os, "getcwd", return_value="/workspace/app"))
            stack.enter_context(redirect_stdout(output))
            self.assertIsNone(ar.find_target(None))
        self.assertIn("--pid 10", output.getvalue())
        self.assertIn("--pid 20", output.getvalue())


class RunTests(unittest.TestCase):
    def test_undecodable_output_does_not_crash(self):
        out = ar.run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ok \\xb5 end')"])
        self.assertEqual(out.returncode, 0)
        self.assertIn("ok", out.stdout)


class LoginShellTests(unittest.TestCase):
    """The probe runs under the user's own POSIX login shell."""

    def _shell(self, pw_shell, executable=True):
        entry = type("pw", (), {"pw_shell": pw_shell})()
        with patch("pwd.getpwuid", return_value=entry), \
                patch.object(ar.os, "access", return_value=executable):
            return ar.login_shell()

    @unittest.skipIf(ar.WINDOWS, "no login shells on Windows")
    def test_posix_login_shell_is_used(self):
        self.assertEqual(self._shell("/opt/homebrew/bin/bash"), "/opt/homebrew/bin/bash")

    @unittest.skipIf(ar.WINDOWS, "no login shells on Windows")
    def test_non_posix_or_missing_shell_falls_back_to_sh(self):
        self.assertEqual(self._shell("/opt/homebrew/bin/fish"), "/bin/sh")
        self.assertEqual(self._shell("/bin/zsh", executable=False), "/bin/sh")


class DefaultActionTests(unittest.TestCase):
    """Calls without an action never mutate the scheduler or a running watch."""

    def _run(self, *args):
        out = io.StringIO()
        with patch.object(sys, "argv", ["auto_resume.py", *args]), redirect_stdout(out):
            ar.main()
        return out.getvalue()

    def test_delayed_enable_does_not_install_or_enable(self):
        with patch.object(ar, "ensure_installed") as ensure, patch.object(ar, "find_target") as target:
            with self.assertRaises(SystemExit):
                self._run("on", "--at", "10:45")
        ensure.assert_not_called()
        target.assert_not_called()

    def test_status_check_does_not_refresh_macos_snapshot(self):
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            plist = Path(temp) / "launchd.plist"
            plist.write_text("old")
            stack.enter_context(patch.object(ar, "SYSTEM", "Darwin"))
            stack.enter_context(patch.object(ar, "launchd_plist", return_value=plist))
            stack.enter_context(patch.object(ar, "runtime_dir", return_value=Path(temp)))
            stack.enter_context(patch.object(ar, "find_target", return_value=None))
            sync = stack.enter_context(patch.object(ar, "sync_runtime_copy"))
            self._run("status")
            sync.assert_not_called()
            self.assertEqual(list(Path(temp).iterdir()), [plist])

    def test_bare_call_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            state = Path(tmp)
            proc = {"tty": "/dev/ttys999", "command": "claude", "started": "42"}
            for name, value in (("STATE", state), ("INCLUDE", state / "include"),
                                ("LOCK", state / "lock"), ("CONFIG", state / "config.json"),
                                ("installed", lambda: False),
                                ("install", lambda: self.fail("unexpected install")),
                                ("find_target", lambda pid: (pid or 4242, "/dev/ttys999")),
                                ("agent_of", lambda *a: "claude"),
                                ("proc", lambda pid: proc)):
                stack.enter_context(patch.object(ar, name, value))
            self.assertIn("disabled", self._run("status"))
            self.assertIn("disabled", self._run())
            self.assertEqual(list(state.iterdir()), [])
            with patch.object(ar, "ensure_installed"):
                self.assertIn("enabled", self._run("on"))
            entries = ar.listed()
            entries[4242].update(state="walled", probe="1900000000")
            ar.write_listed(entries)
            self.assertIn("next probe", self._run())
            self.assertEqual(ar.listed()[4242]["probe"], "1900000000")
            self.assertIn("disabled", self._run("off"))
            self.assertIn("disabled", self._run("--pid", "4242"))


if __name__ == "__main__":
    unittest.main()
