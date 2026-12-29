#!/usr/bin/env python3
"""Auto-resume for coding-agent terminals (Claude Code, Codex CLI, Grok Build,
Antigravity CLI).

A background job from the OS scheduler (launchd on macOS, a systemd user timer
or cron on Linux, Task Scheduler on Windows) runs `auto_resume.py fire` every
minute. Each opted-in agent TUI gets its screen read; when the session sits at
an endpoint stall (usage wall, rate limit, gateway circuit-break, outage),
nothing is typed into it — instead a headless probe ("hello" on a fresh
context via claude -p / codex exec / grok -p / agy -p) polls the endpoint until it
answers, and only then is a resume nudge typed into the session. Busy or
healthy sessions are never touched; there are no interval nudges here.

usage: auto_resume.py [--pid N]          (no action: read-only status)
       auto_resume.py status|enable|on|disable|off [--pid N]
       auto_resume.py install [--elevated] [--probe-minutes N] [--probe-timeout N] | uninstall
       auto_resume.py test [--channel tmux|wezterm|iterm2|console | --pid N --live-input]
       auto_resume.py on [--pid N] [--pool NAME]
       auto_resume.py report --agent CLI --pool NAME --error-file PATH
       auto_resume.py wait --agent CLI --pool NAME [--timeout SECONDS]
       auto_resume.py run --agent CLI --pool NAME [--timeout SECONDS]
                          [--retry-on-limit [--max-retries N]] -- COMMAND ...
       auto_resume.py fire                (what the scheduler runs each minute)

Wall recognition is data-driven: scripts/wall_patterns.txt holds the stall
markers, the exclusion list and the phrasing catalog (English, Chinese,
gateway families), mined from real transcript corpora; ~/.local/state/
auto-resume/patterns adds machine-local lines on top.
"""

from __future__ import annotations

import argparse
import quota_pool
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

SYSTEM = platform.system()  # Darwin | Linux | Windows
WINDOWS = SYSTEM == "Windows"
SCRIPT = Path(__file__).resolve()
TEMPLATES = SCRIPT.parent.parent / "templates"
NAME = "auto-resume"
LAUNCHD_LABEL = "local.auto-resume"
CRON_MARK = "# auto-resume"

if WINDOWS:
    STATE = (
        Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / NAME
    )
else:
    STATE = (
        Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
        / NAME
    )
STATE = Path(os.environ.get("AUTO_RESUME_HOME") or STATE)
INCLUDE = STATE / "include"  # "PID tty=... agent=... state=... probe=..." per opted-in TUI
CONFIG = STATE / "config.json"  # {"probe_minutes": 2, "probe_timeout_seconds": 90, ...}
LOG = STATE / "auto-resume.log"
TEST_REQUEST = STATE / "test-request"  # one-shot: the next fire nudges only these PIDs
VERIFIED = STATE / "verified"  # written when an end-to-end test passes
LOCK = STATE / "lock"  # serializes fire runs and edits of the opt-in list
LOCAL_PATTERNS = STATE / "patterns"  # extra wall-pattern lines, one regex per line

DEFAULT_MESSAGE = (
    "[{now}] Auto-resume: the endpoint answers again - the usage wall or outage has "
    "lifted. Continue working where you left off; ignore stale limit/error notices "
    "above."
)
TEST_MARKER = "auto-resume-test-target"
AGENT_RE = re.compile(
    r"(^|[\s/\\\"])(claude|codex|grok|agy)(-tui)?(\.exe)?(\"|\s|$)|@anthropic-ai[/\\]claude-code|"
    + TEST_MARKER,
    re.I,
)

# Probe commands: one fresh-context, minimal request through the same CLI and
# auth the session itself uses, so "probe OK" means "this session can talk".
PROBE_COMMANDS = {
    "claude": ["claude", "-p", "hello", "--strict-mcp-config"],
    "codex": ["codex", "exec", "--skip-git-repo-check", "hello"],
    "grok": ["grok", "-p", "hello"],
    "agy": ["agy", "-p", "hello"],
}
AGENT_WORD = re.compile(r"\b(claude|codex|grok|agy)\b", re.I)
DEFAULT_PROBE_MINUTES = 2
DEFAULT_PROBE_TIMEOUT = 90
MAX_PROBE_ERRORS = 10  # consecutive failed probes before standing down
FALSE_RESUME_WINDOW = 600  # a wall this soon (s) after a resume means the probe misled


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    kw.setdefault("capture_output", True)
    kw.setdefault("text", True)
    # Another process's argv or a terminal's screen may hold bytes that are not
    # UTF-8; a strict decode would crash the whole tick after a good probe.
    kw.setdefault("errors", "replace")
    if WINDOWS:  # under pythonw every console child would flash a window
        kw.setdefault("creationflags", 0x08000000)  # CREATE_NO_WINDOW
    try:
        return subprocess.run(cmd, **kw)
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def log(msg: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > 1_000_000:  # keep the newer half
        LOG.write_text(LOG.read_text(errors="replace")[-500_000:])
    with LOG.open("a") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def config() -> dict:
    try:
        cfg = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        cfg = {}
    cfg.setdefault("probe_minutes", DEFAULT_PROBE_MINUTES)
    cfg.setdefault("probe_timeout_seconds", DEFAULT_PROBE_TIMEOUT)
    cfg.setdefault("probe_command", "")  # non-empty: used verbatim for probes
    cfg.setdefault("message", DEFAULT_MESSAGE)
    cfg.setdefault("elevated", False)  # Windows: register the task with highest privileges
    return cfg


def save_config(**changes) -> None:
    cfg = config()
    cfg.update(changes)
    STATE.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2) + "\n")


def probe_minutes() -> int:
    try:
        return max(1, int(config()["probe_minutes"]))
    except (KeyError, TypeError, ValueError):
        return DEFAULT_PROBE_MINUTES


# --- processes ---------------------------------------------------------------


def proc(pid: int) -> dict | None:
    """{'ppid', 'tty', 'started', 'command'} of a live process, or None. tty is None without one."""
    if WINDOWS:
        out = run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}' | "
                "Select-Object ParentProcessId,Name,CommandLine,"
                "@{Name='Started';Expression={$_.CreationDate.ToUniversalTime().Ticks.ToString()}} | ConvertTo-Json",
            ]
        )
        try:
            p = json.loads(out.stdout)
        except ValueError:
            return None
        if not p or not p.get("Started"):
            return None
        # No tty notion on Windows; delivery attaches to the process's console.
        return {
            "ppid": p.get("ParentProcessId") or 0,
            "tty": "console",
            "started": p["Started"],
            "command": p.get("CommandLine") or p.get("Name") or "",
        }
    # Keep the start time and terminal in the same process snapshot. UTC
    # and the C locale make the interactive and scheduled snapshots comparable.
    out = run(["ps", "-o", "ppid=,tty=,lstart=,command=", "-ww", "-p", str(pid)],
              env={**os.environ, "LC_ALL": "C", "TZ": "UTC0"})
    parts = out.stdout.strip().split(None, 7)
    if out.returncode or len(parts) != 8:
        return None
    ppid, tty, *date, command = parts
    started = "-".join(date)
    # macOS prints "??" and Linux "?" for no controlling terminal.
    tty = None if "?" in tty else (tty if tty.startswith("/dev/") else "/dev/" + tty)
    return {"ppid": int(ppid), "tty": tty, "started": started, "command": command}


def is_agent_tui(pid: int) -> dict | None:
    p = proc(pid)
    return p if p and p["tty"] and AGENT_RE.search(p["command"]) else None


def same_target(pid: int, fields: dict) -> bool:
    """An old entry without a start time cannot identify a process safely."""
    p = is_agent_tui(pid)
    return bool(p and fields.get("started") and p.get("started") == fields["started"]
                and p["tty"] == fields.get("tty"))


def target_identity(pid: int, tty: str) -> dict:
    p = is_agent_tui(pid)
    if not p or p["tty"] != tty or not p.get("started"):
        raise SystemExit("Cannot verify the intended agent terminal. No opt-in saved.")
    return {"tty": tty, "started": p["started"]}


def claude_sessions() -> list[dict]:
    out = []
    for f in (Path.home() / ".claude" / "sessions").glob("*.json"):
        try:
            out.append(json.loads(f.read_text()))
        except (OSError, ValueError):
            pass
    return out


def process_cwd(pid: int) -> str | None:
    """Read a process cwd on platforms that expose it."""
    if SYSTEM == "Darwin":
        result = run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"])
        if result.returncode:
            return None
        for line in result.stdout.splitlines():
            if line.startswith("n"):
                return os.path.realpath(line[1:])
    elif SYSTEM == "Linux":
        try:
            return os.path.realpath(f"/proc/{pid}/cwd")
        except OSError:
            return None
    return None


def agent_tuis_in_cwd(cwd: str) -> list[tuple[int, str]]:
    """Find agent TUI processes in cwd when called from an API worker."""
    if WINDOWS:
        return []
    result = run(["ps", "-axo", "pid=,tty=,command=", "-ww"])
    candidates = []
    if result.returncode:
        return candidates
    for line in result.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) != 3:
            continue
        pid_text, tty_text, command = parts
        if not pid_text.isdigit() or "?" in tty_text or not AGENT_RE.search(command):
            continue
        pid = int(pid_text)
        process = proc(pid)
        if process and process["tty"] and process_cwd(pid) == cwd:
            candidates.append((pid, process["tty"]))
    return sorted(candidates)


def find_target(explicit: int | None) -> tuple[int, str] | None:
    """(pid, tty) of the agent TUI whose terminal shows this session; None after printing why."""
    if explicit:
        p = proc(explicit)
        if not p or not p["tty"]:
            print(f"pid {explicit} is not running in a terminal; no change made.")
            return None
        return explicit, p["tty"]

    # Claude Code names its TUI in CLAUDE_PID.
    me = int(os.environ.get("CLAUDE_PID") or 0)
    sessions = {int(s.get("pid", 0)): s for s in claude_sessions()}
    if me and sessions.get(me, {}).get("kind", "interactive") == "interactive":
        p = is_agent_tui(me)
        if p:
            return me, p["tty"]

    # Otherwise the nearest agent ancestor with a terminal (Codex, or Claude
    # Code without CLAUDE_PID).
    pid, seen = os.getppid(), set()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        p = proc(pid)
        if not p:
            break
        if p["tty"] and AGENT_RE.search(p["command"]):
            return pid, p["tty"]
        pid = p["ppid"]

    # A Claude Code background session is shown through an interactive TUI
    # attached to it, which the session files do not name: take the single
    # one in the same working directory.
    if me in sessions:
        cwd = sessions[me].get("cwd") or os.getcwd()
        tuis = sorted(
            (pid, p["tty"])
            for pid, s in sessions.items()
            if s.get("kind") == "interactive" and s.get("cwd") == cwd
            for p in [is_agent_tui(pid)]
            if p
        )
        if len(tuis) == 1:
            return tuis[0]
        if tuis:
            print(
                "Several claude terminals could be showing this session; rerun with --pid:"
            )
            for pid, tty in tuis:
                print(f"  --pid {pid}  ({tty}, {sessions[pid].get('name', '')})")
            return None
        print(
            f"No interactive claude terminal in {cwd} shows this session, so a resume "
            "nudge could not reach it anyway; no change made."
        )
        return None

    # API/tool workers are not necessarily children of the visible agent TUI.
    # Match by project cwd instead, and refuse to guess if multiple terminals fit.
    cwd = os.path.realpath(os.getcwd())
    tuis = agent_tuis_in_cwd(cwd)
    if len(tuis) == 1:
        return tuis[0]
    if tuis:
        print(f"Several agent terminals are open in {cwd}; rerun with --pid:")
        for pid, tty in tuis:
            print(f"  --pid {pid}  ({tty})")
        return None
    print(f"Not inside an agent terminal and no agent TUI was found in {cwd}; no change made.")
    return None


# --- opt-in list ----------------------------------------------------------------


def listed(path: Path | None = None) -> dict[int, dict[str, str]]:
    """PID -> its key=value fields; other words on a line are ignored."""
    path = INCLUDE if path is None else path
    entries = {}
    if path.exists():
        for line in path.read_text().splitlines():
            words = line.split()
            if words and words[0].isdigit():
                entries[int(words[0])] = dict(
                    w.split("=", 1) for w in words[1:] if "=" in w
                )
    return entries


def write_listed(entries: dict[int, dict[str, str]]) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    live = {p: f for p, f in entries.items() if proc(p)}  # drop ended sessions
    tmp = INCLUDE.with_suffix(".tmp")
    tmp.write_text(
        "".join(
            " ".join([str(p)] + [f"{k}={v}" for k, v in f.items()]) + "\n"
            for p, f in sorted(live.items())
        )
    )
    os.replace(tmp, INCLUDE)


def _num(value: str | None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# --- wall-pattern catalog -------------------------------------------------------
# scripts/wall_patterns.txt (and $STATE/patterns on top) hold three kinds of
# line, all case-insensitive regex fragments matched against the bottom of the
# visible pane and against probe output:
#   @ ...  stall markers: any of these means the turn hit an endpoint error
#          (Claude Code renders every endpoint error as "API Error: ...", which
#          is language-independent and covers models/gateways never seen here)
#   ! ...  exclusions: errors a fresh request cannot get past (bad schema,
#          context window, content policy, model not supported) - never wall
#   anything else: known wall phrasings, mined from real transcripts


def pattern_files() -> list[Path]:
    return [SCRIPT.parent / "wall_patterns.txt", LOCAL_PATTERNS]


def load_patterns() -> tuple[list[str], list[str], list[str]]:
    stalls, excludes, catalog = [], [], []
    for src in pattern_files():
        if not src.exists():
            continue
        try:
            lines = src.read_text().splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("@"):
                stalls.append(line[1:].strip())
            elif line.startswith("!"):
                excludes.append(line[1:].strip())
            else:
                catalog.append(line)
    return stalls, excludes, catalog


def compile_patterns(fragments: list[str]) -> re.Pattern | None:
    good = []
    for frag in fragments:
        try:
            re.compile(frag, re.I)
        except re.error as e:
            log(f"wall_patterns: dropping invalid pattern {frag!r}: {e}")
            continue
        good.append(frag)
    if not good:
        return None
    return re.compile("|".join(f"(?:{g})" for g in good), re.I)


BUSY_RE = re.compile(r"esc to interrupt|esc to cancel", re.I)


def screen_bottom(text: str | None) -> str:
    """The last 12 non-empty lines: where limit notices sit. Readers may return
    the whole scrollback (iTerm2 does), so nothing may be read from its start."""
    return "\n".join([line for line in (text or "").splitlines() if line.strip()][-12:])


def proxy_quota_wall(text: str) -> bool:
    """Recognize a quota rejection even when the proxy translates the message."""
    # Terminal line wrapping can split the product name or the comparison.
    if not re.search(r"(?<!\d)(?:403|429)(?!\d)", text):
        return False
    compact = re.sub(r"\s+", "", text).casefold()
    if not re.search(r"cc[-_]?switch|codexquota|codex_quota_protection", compact):
        return False
    percent = r"(\d{1,3}(?:[.,]\d+)?)%"
    for used, threshold in re.findall(percent + r"(?:≥|>=|≧)" + percent, compact):
        if float(used.replace(",", ".")) >= float(threshold.replace(",", ".")):
            return True
    return False


def wall_line(text: str | None) -> str:
    """The newest bottom line that looks like a wall, for the log."""
    stalls, _excludes, catalog = load_patterns()
    pattern = compile_patterns(stalls + catalog)
    if proxy_quota_wall(screen_bottom(text)):
        return "proxy quota threshold reached"
    hits = [x for x in screen_bottom(text).splitlines() if pattern and pattern.search(x)]
    return " ".join(hits[-1].split())[:160] if hits else ""


def classify_screen(text: str | None) -> str:
    """busy | walled | idle | unknown from the visible pane text.

    busy wins: a turn is running (spinner footer, permission dialog), so even
    a fresh error line is being retried and nothing may be typed. A stall at
    the bottom - endpoint error markers or known wall phrasings, minus the
    exclusion list - is the wall state. Everything else is idle.
    """
    if not text:
        return "unknown"
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return "unknown"
    if BUSY_RE.search("\n".join(lines[-6:])):
        return "busy"
    stalls, excludes, catalog = load_patterns()
    bottom = screen_bottom(text)
    if excludes:
        excl = compile_patterns(excludes)
        if excl and excl.search(bottom):
            return "idle"
    if proxy_quota_wall(bottom):
        return "walled"
    hit = None
    if stalls:
        hit = compile_patterns(stalls)
    if catalog:
        cat = compile_patterns(catalog)
        if cat and cat.search(bottom):
            hit = cat
    if hit and hit.search(bottom):
        # A draft beneath an old error would be submitted along with the nudge.
        newest = list(hit.finditer(bottom))[-1]
        for line in bottom[newest.start():].splitlines()[1:]:
            prompt = re.match(r"^\s*[❯›▌]\s*(.*)$", line)
            if prompt and prompt[1] and not prompt[1].startswith("? for shortcuts"):
                return "busy"
        return "walled"
    return "idle"


def parse_reset_time(text: str, now: float | None = None, fresh: bool = True) -> int | None:
    """Epoch of the reset moment a stall message names, best effort.

    The last message in the text wins: older notices sit above it. A bare clock
    time that has passed today means tomorrow when the message is fresh (a probe
    reply). On a screen (fresh=False) it usually means the notice is old and the
    wall has lifted already, so more than 12 hours ahead counts as unknown.

    Handles the shapes seen in real corpora: "resets at 7pm (Asia/Shanghai)",
    "resets Nov 17 6:00pm", "limit resets 17:00", "continuing automatically
    in 2h 13m", relay-style "reset at 2026-10-20 05:55:31". None when the
    text names no usable time (probing then stays on its cadence).
    """
    if not text:
        return None
    now = now if now is not None else time.time()
    chunk = text[-8000:]
    tz = None

    def zone_of(part: str):
        names = re.findall(r"\(([A-Za-z]{1,20}/[A-Za-z_+|-]{1,30})\)", part)
        if not names:
            return None
        try:
            from zoneinfo import ZoneInfo

            return ZoneInfo(names[-1])
        except Exception:
            return None

    def base_now() -> datetime:
        if tz is not None:
            return datetime.fromtimestamp(now, tz)
        return datetime.fromtimestamp(now)

    def epoch_of(cand: datetime) -> int | None:
        try:
            return int(cand.timestamp())
        except (OverflowError, OSError, ValueError):
            return None

    months = {m: i for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

    segs = re.findall(r"(?:resets?|resetting|refreshes|automatically)[^\n]{0,80}", chunk, re.I)
    for seg in reversed(segs):
        tz = zone_of(seg) or zone_of(chunk)
        # ISO datetime first: "reset at 2026-10-20 05:55:31"
        iso = re.search(
            r"(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?"
            r"(?:\.\d+)?(Z|[+-]\d{2}:?\d{2})?", seg, re.I)
        if iso:
            if iso.group(7):
                try:
                    stamp = iso.group().upper().replace("Z", "+00:00")
                    stamp = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", stamp)
                    return int(datetime.fromisoformat(stamp).timestamp())
                except (ValueError, OverflowError, OSError):
                    continue
            y, mo, d, h, mi = (int(iso.group(i)) for i in range(1, 6))
            sec = int(iso.group(6) or 0)
            try:
                cand = base_now().replace(
                    year=y, month=mo, day=d, hour=h, minute=mi,
                    second=sec, microsecond=0)
            except ValueError:
                cand = None
            if cand is not None:
                epoch = epoch_of(cand)
                if epoch:
                    return epoch
        # relative: "in 2h 13m", "in 45m", "in 90s"
        rel = re.search(
            r"\bin\s+((?:\d+\s*(?:hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\s*){1,3})",
            seg, re.I)
        if rel:
            total = sum(
                int(v) * {"h": 3600, "m": 60, "s": 1}[u]
                for v, u in re.findall(r"(\d+)\s*([hms])", rel.group(1), re.I)
            )
            if total > 0:
                return int(now) + total
        md = re.search(
            r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+"
            r"(\d{1,2})(?:st|nd|rd|th)?\b",
            seg, re.I)
        day_first = re.search(
            r"\bon\s+(\d{1,2})(?:st|nd|rd|th)?\s+"
            r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", seg, re.I)
        clock = re.search(
            r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?", seg, re.I)
        hour = minute = None
        if clock:
            hour, minute = int(clock.group(1)), int(clock.group(2) or 0)
            if clock.group(3).lower() == "p":
                if hour != 12:
                    hour += 12
            elif hour == 12:
                hour = 0
        else:
            clock = re.search(r"\b(?:at\s+)?(\d{1,2}):(\d{2})\b", seg)
            if clock:
                hour, minute = int(clock.group(1)), int(clock.group(2))
        if hour is None or not (0 <= hour <= 23):
            continue
        if minute is None or not (0 <= minute <= 59):
            continue
        b = base_now()
        try:
            if md or day_first:
                month, day = md.groups() if md else day_first.groups()[::-1]
                cand = b.replace(month=months[month.lower()],
                                 day=int(day), hour=hour, minute=minute,
                                 second=0, microsecond=0)
            else:
                cand = b.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except ValueError:
            continue
        epoch = epoch_of(cand)
        if epoch is None:
            continue
        if epoch <= now - 60:  # that moment already passed today: take the next one
            if md or day_first:
                try:
                    epoch = epoch_of(cand.replace(year=cand.year + 1))
                except ValueError:
                    epoch = None
            else:
                epoch = epoch_of(cand + timedelta(days=1))
        if epoch and not fresh and epoch > now + (60 * 86400 if md or day_first else 12 * 3600):
            return None
        if epoch and epoch > now - 60:
            return epoch
    return None


# --- endpoint probe -------------------------------------------------------------


def probe_command(agent: str) -> list[str]:
    override = (
        os.environ.get("AUTO_RESUME_PROBE_CMD") or config()["probe_command"] or ""
    ).strip()
    if override:
        return shlex.split(override)
    return list(PROBE_COMMANDS.get(agent) or PROBE_COMMANDS["claude"])


def probe_cwd() -> Path:
    d = STATE / "probe-cwd"
    d.mkdir(parents=True, exist_ok=True)
    return d


def agent_of(pid: int, fields: dict) -> str:
    """Which agent CLI this TUI runs, for picking the probe command."""
    known = (fields.get("agent") or "").lower()
    if known in PROBE_COMMANDS:
        return known
    cmd = (proc(pid) or {}).get("command", "")
    for name in PROBE_COMMANDS:
        if re.search(rf"(?:^|[/\\\s\"']){name}(?:$|[\s\"'.-])", cmd, re.I):
            return name
    return "claude"


POSIX_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "mksh", "yash"}


def login_shell() -> str:
    """The user's own login shell, so a probe sees the exports their shells
    see; /bin/sh when it is not a POSIX shell (the probe command is quoted
    for one)."""
    shell = ""
    try:
        import pwd

        shell = pwd.getpwuid(os.getuid()).pw_shell
    except (ImportError, KeyError):
        shell = os.environ.get("SHELL", "")
    if shell and Path(shell).name in POSIX_SHELLS and os.access(shell, os.X_OK):
        return shell
    return "/bin/sh"


def route_changed(pid: int, agent: str) -> bool:
    """True when Claude Code's settings were rewritten after this session began.

    A provider switcher edits settings.json: a new `claude -p` then talks to the
    new provider while the running session may stay on the old one, so a probe
    can be answered by an endpoint the session does not use.
    """
    if agent != "claude" or WINDOWS:
        return False
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    out = run(["ps", "-o", "lstart=", "-p", str(pid)], env={**os.environ, "LC_ALL": "C"})
    try:
        began = datetime.strptime(" ".join(out.stdout.split()), "%a %b %d %H:%M:%S %Y")
        return (base / "settings.json").stat().st_mtime > began.timestamp() + 5
    except (OSError, ValueError):
        return False


def run_probe(agent: str, timeout_limit=None) -> tuple[str, str]:
    """("ok" | "limited" | "error", output). "ok" = the endpoint answered a
    fresh minimal request; "limited" = the reply itself reports a wall;
    "error" = anything else (network, auth, broken CLI) - keep probing, the
    wall may still lift."""
    cmd = probe_command(agent)
    resolved = shutil.which(cmd[0])
    if resolved:
        cmd = [resolved] + cmd[1:]
    timeout = int(config()["probe_timeout_seconds"])
    if timeout_limit is not None:
        timeout = min(timeout, timeout_limit)
    if not WINDOWS:
        # A login shell picks up proxy/API-env exports the scheduler job lacks.
        cmd = [login_shell(), "-lc", "exec " + shlex.join(cmd)]
    try:
        out = run(cmd, cwd=str(probe_cwd()), timeout=timeout)
    except subprocess.TimeoutExpired:
        return "error", f"probe timed out after {timeout}s"
    # Startup diagnostics can bury the final proxy error.
    text = ((out.stdout or "") + "\n" + (out.stderr or ""))[-8000:]
    if out.returncode == 0 and (out.stdout or "").strip():
        return "ok", text
    if proxy_quota_wall(text):
        return "limited", text
    stalls, _excludes, catalog = load_patterns()
    markers = compile_patterns(stalls)
    walls = compile_patterns(catalog)
    if (walls and walls.search(text)) or (markers and markers.search(text)):
        return "limited", text
    return "error", text[:400]


# --- screen readers ---------------------------------------------------------------


def read_tmux(ttys: set[str]) -> dict[str, str]:
    got = {}
    if not shutil.which("tmux") or not ttys:
        return got
    out = run(["tmux", "list-panes", "-a", "-F", "#{pane_tty} #{pane_id}"])
    for line in out.stdout.splitlines():
        tty, _, pane = line.partition(" ")
        if tty in ttys:
            cap = run(["tmux", "capture-pane", "-p", "-t", pane])
            if cap.returncode == 0:
                got[tty] = cap.stdout
    return got


def read_wezterm(ttys: set[str]) -> dict[str, str]:
    got = {}
    if not shutil.which("wezterm") or not ttys:
        return got
    out = run(["wezterm", "cli", "list", "--format", "json"])
    try:
        panes = json.loads(out.stdout or "[]")
    except ValueError:
        return got
    for pane in panes:
        tty, pid = pane.get("tty_name"), pane.get("pane_id")
        if tty in ttys:
            cap = run(["wezterm", "cli", "get-text", "--pane-id", str(pid)])
            if cap.returncode == 0:
                got[tty] = cap.stdout
    return got


def applescript_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def iterm2_running() -> bool:
    return (
        SYSTEM == "Darwin"
        and "iTerm.app/Contents/MacOS/iTerm2"
        in run(["ps", "axww", "-o", "command="]).stdout
    )


ITERM_READ_SCRIPT = """
with timeout of 60 seconds
  tell application "iTerm2"
    set wanted to {{{ttys}}}
    set res to ""
    repeat with wid in (get id of every window)
      try
        repeat with t in tabs of window id wid
          repeat with s in sessions of t
            try
              set tt to tty of s as text
              if tt is in wanted then
                set res to res & "@AR-BEGIN " & tt & linefeed & (contents of s) & linefeed & "@AR-END" & linefeed
              end if
            end try
          end repeat
        end repeat
      end try
    end repeat
    return res
  end tell
end timeout"""


def read_iterm2(ttys: set[str]) -> dict[str, str]:
    got = {}
    if not ttys or not iterm2_running():
        return got
    script = ITERM_READ_SCRIPT.replace(
        "{{{ttys}}}", ", ".join(applescript_str(t) for t in sorted(ttys))
    )
    out = run(["osascript", "-"], input=script)
    if out.returncode:
        log(f"iterm2: read failed: {out.stderr.strip()}")
        return got
    for block in re.split(r"^@AR-BEGIN ", out.stdout, flags=re.M)[1:]:
        tty, _, body = block.partition("\n")
        tty = tty.strip()
        body = body.split("@AR-END", 1)[0]
        if tty in ttys:
            got[tty] = body
    return got


def read_screens(ttys: set[str]) -> dict[str, str]:
    """Visible pane text per tty from whichever multiplexer hosts it.

    GNU screen and Windows consoles have no reader: their sessions stay
    unclassifiable, so auto-resume never fires for them (logged at opt-in).
    """
    got: dict[str, str] = {}
    for reader in (read_tmux, read_wezterm, read_iterm2):
        left = ttys - got.keys()
        if left:
            got.update(reader(left))
    return got


# --- delivery ---------------------------------------------------------------------


def deliver_tmux(targets: dict[str, int], message: str) -> set[str]:
    sent = set()
    if not shutil.which("tmux"):
        return sent
    out = run(["tmux", "list-panes", "-a", "-F", "#{pane_tty} #{pane_id}"])
    for line in out.stdout.splitlines():
        tty, _, pane = line.partition(" ")
        if tty in targets and tty not in sent:
            if (
                run(["tmux", "send-keys", "-t", pane, "-l", "--", message]).returncode
                == 0
            ):
                time.sleep(0.5)
                run(["tmux", "send-keys", "-t", pane, "Enter"])
                time.sleep(1)
                run(["tmux", "send-keys", "-t", pane, "Enter"])
                sent.add(tty)
                log(f"tmux {pane} ({tty}): sent")
    return sent


def deliver_wezterm(targets: dict[str, int], message: str) -> set[str]:
    sent = set()
    if not shutil.which("wezterm"):
        return sent
    out = run(["wezterm", "cli", "list", "--format", "json"])
    try:
        panes = json.loads(out.stdout or "[]")
    except ValueError:
        return sent
    for pane in panes:
        tty, pid = pane.get("tty_name"), str(pane.get("pane_id"))
        if tty in targets and tty not in sent:
            send = ["wezterm", "cli", "send-text", "--pane-id", pid, "--no-paste"]
            if run(send + [message]).returncode == 0:
                time.sleep(0.5)
                run(send + ["\r"])
                time.sleep(1)
                run(send + ["\r"])
                sent.add(tty)
                log(f"wezterm pane {pid} ({tty}): sent")
    return sent


def deliver_iterm2(targets: dict[str, int], message: str) -> set[str]:
    if not iterm2_running():
        return set()
    ttys = ", ".join(applescript_str(t) for t in targets)
    script = f"""
with timeout of 60 seconds
  tell application "iTerm2"
    set ok to {{}}
    -- By window id: "item N of windows" follows z-order, which shifts as
    -- windows open, close or come to the front. try: a window or session
    -- closing mid-loop must not abort the others.
    repeat with wid in (get id of every window)
      try
        repeat with t in tabs of window id wid
          repeat with s in sessions of t
            try
              set tt to tty of s as text
              if tt is in {{{ttys}}} then
                tell s to write text {applescript_str(message)} newline NO
                delay 0.5
                tell s to write text (ASCII character 13) newline NO
                copy tt to end of ok
                delay 1
                tell s to write text (ASCII character 13) newline NO
              end if
            end try
          end repeat
        end repeat
      end try
    end repeat
    set {{tid, AppleScript's text item delimiters}} to {{AppleScript's text item delimiters, linefeed}}
    set res to ok as text
    set AppleScript's text item delimiters to tid
    return res
  end tell
end timeout"""
    out = run(["osascript", "-"], input=script)
    if out.returncode:
        log(f"iterm2: osascript failed: {out.stderr.strip()}")
    sent = {t for t in out.stdout.split("\n") if t in targets}
    for t in sorted(sent):
        log(f"iterm2 {t}: sent")
    return sent


def _session_id_of(pid: int) -> str:
    """The --session-id argument of a claude TUI process, if any."""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            args = f.read().decode("utf-8", "replace").split("\0")
    except OSError:
        return ""
    for i, a in enumerate(args):
        if a == "--session-id" and i + 1 < len(args):
            return args[i + 1]
    return ""


def _pty_sock_token(pid: int) -> str:
    """For daemon-hosted TUIs: the session token in an ancestor's
    cc-daemon pty socket path (/tmp/.../pty/<uuid>.sock)."""
    p = pid
    for _ in range(5):
        try:
            with open(f"/proc/{p}/cmdline", "rb") as f:
                args = f.read().decode("utf-8", "replace").replace("\0", " ")
        except OSError:
            break
        m = re.search(r"/pty/([0-9a-f-]+\.sock)", args)
        if m:
            return m.group(1)
        try:
            p = int(run(["ps", "-o", "ppid=", "-p", str(p)]).stdout.strip())
        except ValueError:
            break
    return ""


def _viewer_sockets(pid: int) -> str:
    """All unix socket paths the process holds, from ss -xp."""
    out = run(["ss", "-xp"])
    hits = []
    for line in out.stdout.splitlines():
        if re.search(rf'pid={pid},', line):
            m = re.search(r'(/tmp/\S+\.sock)', line)
            if m:
                hits.append(m.group(1))
    return " ".join(hits)


def deliver_screen(targets: dict[str, int], message: str) -> set[str]:
    """GNU screen: both direct TUIs in a window and hosted-viewer sessions.

    A resumed (`--resume --fork-session`) or background-hosted Claude session
    runs its TUI on a daemon-created pty no terminal multiplexer owns, but a
    viewer client inside a GNU screen window relays keystrokes to it.
    Matching: a target whose tty IS a screen window tty is delivered into
    that session directly; otherwise the viewer client whose process holds
    the target's cc-daemon pty socket (its path names the session) is used.
    Same-cwd is never enough on its own - several sessions can share a cwd.
    Single-window screen sessions only: window ttys are not enumerable from
    outside, so with several windows the right one cannot be picked safely.
    """
    sent = set()
    if shutil.which("screen") is None:
        return sent
    target_meta: dict[str, tuple[int, str]] = {}  # target tty -> (pid, sock token)
    for tty, pid in targets.items():
        target_meta[tty] = (pid, _pty_sock_token(pid))
    ls = run(["screen", "-ls"])
    for line in ls.stdout.splitlines():
        m = re.match(r"\t(\S+)\t\(", line)
        if not m:
            continue
        # Detached sessions are delivered into too: their windows and the
        # agent TUIs inside them are alive even with nobody watching.
        name = m.group(1)
        screen_pid = name.split(".", 1)[0]
        if not screen_pid.isdigit():
            continue
        windows = run(["screen", "-S", name, "-Q", "windows"]).stdout.splitlines()
        if len(windows) != 1:
            log(
                f"screen {name}: {len(windows)} windows -- skipped"
                " (single-window sessions only)"
            )
            continue
        window_ttys = set()
        for proc_line in run(["ps", "-eo", "pid=,ppid=,tty=,cmd="]).stdout.splitlines():
            parts = proc_line.strip().split(None, 3)
            if len(parts) >= 3 and parts[1] == screen_pid and re.match(r"pts/", parts[2]):
                window_ttys.add(parts[2].removeprefix("/dev/"))
        viewers = []  # (tty, cwd, session id hint from socket)
        for proc_line in run(["ps", "-eo", "pid=,ppid=,tty=,cmd="]).stdout.splitlines():
            parts = proc_line.strip().split(None, 3)
            if len(parts) < 4 or parts[2].removeprefix("/dev/") not in window_ttys:
                continue
            if not AGENT_WORD.search(parts[3]):
                continue
            try:
                viewers.append((parts[2].removeprefix("/dev/"), process_cwd(int(parts[0])), int(parts[0])))
            except ValueError:
                continue
        for target_tty, (target_pid, sock_token) in target_meta.items():
            if target_tty in sent:
                continue
            chosen_viewer = None
            direct = target_tty.removeprefix("/dev/") in window_ttys
            if direct:
                chosen_viewer = ("direct", "", 0)
            else:
                target_sid = _session_id_of(target_pid)
                for v_tty, v_cwd, v_pid in viewers:
                    if v_tty == target_tty:
                        continue
                    if _session_id_of(v_pid) == target_sid and target_sid:
                        chosen_viewer = ("sid", v_tty, v_pid)
                        break
                if chosen_viewer is None and sock_token:
                    for v_tty, v_cwd, v_pid in viewers:
                        if sock_token in _viewer_sockets(v_pid):
                            chosen_viewer = ("sock", v_tty, v_pid)
                            break
            if chosen_viewer is None:
                log(f"screen {name}: no viewer of target {target_tty} found -- skipped")
                continue
            if run(["screen", "-S", name, "-p", "0", "-X", "stuff", message]).returncode:
                continue
            time.sleep(0.5)
            run(["screen", "-S", name, "-p", "0", "-X", "stuff", "\r"])
            time.sleep(1)
            run(["screen", "-S", name, "-p", "0", "-X", "stuff", "\r"])
            sent.add(target_tty)
            log(f"screen {name} ({chosen_viewer[0]} -> {target_tty}): sent")
    return sent


def deliver_console(pid: int, message: str) -> bool:
    """Windows: write key events into the console input buffer of pid."""
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class KEY_EVENT_RECORD(ctypes.Structure):
        _fields_ = [
            ("bKeyDown", wintypes.BOOL),
            ("wRepeatCount", wintypes.WORD),
            ("wVirtualKeyCode", wintypes.WORD),
            ("wVirtualScanCode", wintypes.WORD),
            ("uChar", wintypes.WCHAR),
            ("dwControlKeyState", wintypes.DWORD),
        ]

    class EVENT(ctypes.Union):
        _fields_ = [("KeyEvent", KEY_EVENT_RECORD), ("_pad", ctypes.c_byte * 16)]

    class INPUT_RECORD(ctypes.Structure):
        _fields_ = [("EventType", wintypes.WORD), ("Event", EVENT)]

    k32.CreateFileW.restype = wintypes.HANDLE

    def keys(text: str, vk: int = 0) -> ctypes.Array:
        recs = (INPUT_RECORD * (2 * len(text)))()
        for i, ch in enumerate(text):
            for j, down in enumerate((True, False)):
                r = recs[2 * i + j]
                r.EventType = 1  # KEY_EVENT
                r.Event.KeyEvent = KEY_EVENT_RECORD(down, 1, vk, 0, ch, 0)
        return recs

    def write(handle, recs) -> bool:
        n = wintypes.DWORD()
        return bool(k32.WriteConsoleInputW(handle, recs, len(recs), ctypes.byref(n)))

    k32.FreeConsole()
    if not k32.AttachConsole(pid):
        log(f"console pid {pid}: AttachConsole failed ({ctypes.get_last_error()})")
        return False
    try:
        h = k32.CreateFileW(
            "CONIN$", 0xC0000000, 3, None, 3, 0, None
        )  # RW, share RW, OPEN_EXISTING
        if h in (None, wintypes.HANDLE(-1).value):
            log(f"console pid {pid}: cannot open CONIN$ ({ctypes.get_last_error()})")
            return False
        ok = write(h, keys(message))
        time.sleep(0.5)
        ok = write(h, keys("\r", 0x0D)) and ok
        time.sleep(1)
        write(h, keys("\r", 0x0D))
        k32.CloseHandle(h)
    finally:
        k32.FreeConsole()
    log(f"console pid {pid}: {'sent' if ok else 'write failed'}")
    return ok


@contextmanager
def state_lock(wait: float = 50):
    """Exclusive lock on the state directory; yields False if not acquired in time.

    Without it two overlapping ticks (cron does not wait for the previous run,
    and a test fire can coincide with a tick) would both see a session as due
    and double-act, and an `on` racing a tick could lose its edit. A probe
    holds the lock for up to its timeout, so ticks during a probe are skipped.
    """
    STATE.mkdir(parents=True, exist_ok=True)
    f = open(LOCK, "a+")
    deadline = time.time() + wait
    while True:
        try:
            if WINDOWS:
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() > deadline:
                f.close()
                yield False
                return
            time.sleep(0.5)
    try:
        yield True
    finally:
        if WINDOWS:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        f.close()


def fire() -> None:
    """One scheduler tick, under the state lock so overlapping ticks cannot double-act."""
    with state_lock() as locked:
        if locked:
            fire_locked()
        else:
            log("previous run still holds the lock -- tick skipped")


def fire_locked() -> None:
    """Watch each opted-in session: probe while it sits at a wall, resume on recovery."""
    cfg = config()
    now = time.time()
    step = probe_minutes() * 60
    if TEST_REQUEST.exists():
        # Delivery-pipeline test: nudge these PIDs regardless of screen state.
        sessions = listed(TEST_REQUEST)
        TEST_REQUEST.unlink()
        nudges = {pid: sessions[pid].copy() for pid in sessions}
        log(f"--- test fire for pid {', '.join(map(str, sessions))}")
    else:
        everything = listed()
        # An opted-in TUI that exited leaves its PID behind, and the system may
        # hand that PID to an unrelated process: drop it before probing or
        # reading its old terminal.
        sessions = {p: f for p, f in everything.items() if same_target(p, f)}
        nudges: dict[int, dict] = {}
        probes: list[int] = []
        reads: list[int] = []
        changed = len(sessions) != len(everything)
        for pid, f in sessions.items():
            probe_at = _num(f.get("probe"))
            # Migrate reset-only timers from previous versions.
            if probe_at and f.get("reset") and probe_at > now + step and not _num(f.get("strikes")):
                probe_at = now + step
                f["probe"] = str(int(probe_at))
                changed = True
            recheck_at = _num(f.get("recheck"))
            if probe_at is not None and now >= probe_at:
                probes.append(pid)
            elif recheck_at is not None and now >= recheck_at:
                reads.append(pid)
        if reads:
            screens = read_screens(
                {sessions[p]["tty"] for p in reads if sessions[p].get("tty")}
            )
        for pid in reads:
            # The watch loop: opted-in sessions are re-read on cadence (a
            # local, token-free read) so a wall entered at any later moment is
            # still caught; only walls trigger endpoint probes and nudges.
            f = sessions[pid]
            tty = f.get("tty", "?")
            text = screens.get(f.get("tty"))
            state = classify_screen(text) if text is not None else "unknown"
            prev = f.get("state", "")
            f["state"] = state
            if state == "walled":
                f.pop("recheck", None)  # probes take over the loop until recovery
                reset = parse_reset_time(screen_bottom(text), fresh=False)
                f["reset"] = str(int(reset)) if reset else ""
                log(f"{tty} (pid {pid}): wall text: {wall_line(text)}")
                # Walled again right after a resume: that probe's answer did not
                # hold for this session, so try less and less often.
                nudged = _num(f.get("nudged"))
                if nudged and now - nudged < FALSE_RESUME_WINDOW:
                    strikes = int(f.get("strikes", "0") or 0) + 1
                else:
                    strikes = 0
                f["strikes"] = str(strikes)
                wait = min(step * 4**strikes, max(step, 3600))
                f["probe"] = str(int(now + wait))
                if f.get("pool"):
                    pool = quota_pool.Pool(sys.modules[__name__], agent_of(pid, f), f["pool"])
                    pool.report(wait)
                    f["pool_key"] = pool.key
                hint = datetime.fromtimestamp(reset).astimezone().isoformat() if reset else "unknown"
                log(f"{tty} (pid {pid}): wall on screen, reset estimate {hint}, "
                    f"next probe in {int(wait // 60)} min (backoff level {strikes})")
            else:  # busy, idle or unknown: keep watching
                f["recheck"] = str(int(now + step))
                if state != prev and state == "busy":
                    log(f"{tty} (pid {pid}): working -- auto-resume holds until it stops")
                elif "probe" in f or "reset" in f:
                    f.pop("probe", None)
                    f.pop("reset", None)
                    f.pop("perr", None)
                    log(f"{tty} (pid {pid}): screen no longer shows a wall -- watching")
            changed = True
        for pid in probes:
            f = sessions[pid]
            tty = f.get("tty", "?")
            if not same_target(pid, f):
                del sessions[pid]
                changed = True
                continue
            agent = agent_of(pid, f)
            if f.get("pool"):
                pool = quota_pool.Pool(sys.modules[__name__], agent, f["pool"])
                if pool.key != f.get("pool_key"):
                    # Never treat a new route's initially healthy row as a successful probe.
                    pool.report()
                    f["pool_key"] = pool.key
                outcome, due = pool.poll()
                if outcome == "pending":
                    f["probe"] = str(int(min(due, now + 60)))
                    changed = True
                    continue
                text = "shared probe " + outcome
            else:
                outcome, text = run_probe(agent)
            if not same_target(pid, f):
                del sessions[pid]
                changed = True
                continue
            if outcome == "ok":
                log(
                    f"{tty} (pid {pid}): probe answered: {' '.join(text.split())[:120]!r}"
                    + (
                        " (settings.json changed since this session started, so the "
                        "probe may have used another provider)"
                        if route_changed(pid, agent)
                        else ""
                    )
                )
                f.pop("probe", None)
                f.pop("reset", None)
                f.pop("perr", None)
                # Re-read first: the TUI may have resumed itself (Claude Code
                # auto-continues after plan walls; retry loops self-heal).
                state = "unknown"
                if f.get("tty"):
                    more = read_screens({f["tty"]})
                    if f["tty"] in more:
                        state = classify_screen(more[f["tty"]])
                f["state"] = state
                if state == "busy":
                    f["recheck"] = str(int(now + step))
                    log(
                        f"{tty} (pid {pid}): endpoint is back -- session is running "
                        "again on its own, no nudge typed"
                    )
                elif state == "unknown":
                    f["recheck"] = str(int(now + step))
                    log(f"{tty} (pid {pid}): screen unavailable after probe, checking again")
                elif state == "idle":
                    # The wall is gone from the screen: someone continued by
                    # hand and the turn has finished. Typing now would start
                    # unasked work.
                    f["recheck"] = str(int(now + step))
                    log(
                        f"{tty} (pid {pid}): endpoint is back -- the wall is no "
                        "longer on screen, no nudge typed"
                    )
                else:
                    f["recheck"] = str(int(now + step))
                    f["nudged"] = str(int(now))
                    nudges[pid] = f.copy()
                    log(f"{tty} (pid {pid}): endpoint is back -- resuming it")
            elif outcome == "limited":
                f.pop("perr", None)
                reset = parse_reset_time(text) or _num(f.get("reset"))
                f["reset"] = str(int(reset)) if reset else ""
                f["probe"] = str(int(now + step))
                log(f"{tty} (pid {pid}): still walled -- next probe in {probe_minutes()} min")
            else:
                errs = int(f.get("perr", "0") or 0) + 1
                f["perr"] = str(errs)
                snippet = " ".join(text.split())[:200]
                if errs >= MAX_PROBE_ERRORS:
                    # The probe itself keeps failing (network, auth, broken
                    # CLI). Fall back to watching; the next wall sighting
                    # probes again.
                    f.pop("probe", None)
                    f.pop("reset", None)
                    f.pop("perr", None)
                    f["recheck"] = str(int(now + step))
                    log(
                        f"{tty} (pid {pid}): {errs} probes failed in a row "
                        f"(last: {snippet}) -- back to watching"
                    )
                else:
                    f["probe"] = str(int(now + step))
                    log(
                        f"{tty} (pid {pid}): probe failed ({outcome}): {snippet} "
                        f"-- retry in {probe_minutes()} min"
                    )
            changed = True
        if changed:
            write_listed(sessions)
        if not nudges:
            return

    # One message per terminal per tick; several opted-in PIDs on one terminal
    # collapse into a single delivery.
    groups: dict[str, int] = {}
    seen: set[str] = set()
    for pid in sorted(nudges):
        if same_target(pid, nudges[pid]):
            key = nudges[pid]["tty"] if not WINDOWS else str(pid)
            if key in seen:
                log(f"pid {pid}: terminal {key} already nudged this tick -- skipped")
                continue
            seen.add(key)
            groups[key] = pid
        else:
            log(f"pid {pid}: gone or not a claude/codex/grok/agy terminal -- skipped")
    stamp = datetime.now().astimezone()
    if all(f.get("test") == "disposable" for f in nudges.values()):
        message = TEST_MARKER
    else:
        message = cfg["message"].format(now=stamp.strftime("%H:%M:%S %Z"), next="")
    if WINDOWS:
        for pid in groups.values():
            if same_target(pid, nudges[pid]):
                deliver_console(pid, message)
        return
    left = dict(groups)
    for channel in (deliver_tmux, deliver_wezterm, deliver_iterm2, deliver_screen):
        for tty, pid in list(left.items()):
            if not same_target(pid, nudges[pid]):
                del left[tty]
        if left:
            for tty in channel(left, message):
                left.pop(tty, None)
    for tty, pid in left.items():
        log(
            f"{tty} (pid {pid}): no delivery channel (not tmux, screen, WezTerm or iTerm2) -- skipped"
        )


# --- scheduler --------------------------------------------------------------------


def python_for_scheduler() -> str:
    if WINDOWS:
        w = Path(sys.executable).with_name("pythonw.exe")
        return str(w if w.exists() else sys.executable)
    # A PATH entry like /opt/homebrew/bin/python3 survives upgrades better
    # than the versioned sys.executable.
    return shutil.which("python3") or sys.executable


def runtime_dir() -> Path:
    """Snapshot location on the boot volume (Darwin only; see below)."""
    return Path.home() / "Library" / "Application Support" / NAME


def runtime_sources() -> list[Path]:
    return [SCRIPT, SCRIPT.with_name("quota_pool.py"), SCRIPT.parent / "wall_patterns.txt"] + sorted(
        p for p in TEMPLATES.glob("*") if p.is_file()
    )


def runtime_current() -> bool:
    try:
        return all((runtime_dir() / f.relative_to(SCRIPT.parent.parent)).read_bytes()
                   == f.read_bytes() for f in runtime_sources())
    except OSError:
        return False


def sync_runtime_copy() -> Path:
    """Copy the runtime files onto the boot volume and return the script path.

    macOS gives launchd agents no Removable-Volumes grant: a background job
    reading this skill off an external drive gets "Operation not permitted"
    (python even blocks forever in open()). The scheduler job therefore runs
    a copy kept on the boot volume, refreshed when needed by
    `on`/`install`/`test`. The checkout stays the source of truth;
    edits land in the job at the next such command.
    """
    dst = runtime_dir()
    sources = runtime_sources()
    missing = []
    for f in sources:
        rel = f.relative_to(SCRIPT.parent.parent)
        target = dst / rel
        try:
            data = f.read_bytes()
        except OSError:
            missing.append(str(f))
            continue
        try:
            if not target.exists() or target.read_bytes() != data:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        except OSError as e:
            raise SystemExit(f"cannot refresh the runtime copy at {target}: {e}")
    if missing and not (dst / "scripts" / SCRIPT.name).exists():
        raise SystemExit(
            "cannot read the skill source to snapshot (volume asleep or ejected?): "
            + ", ".join(missing)
        )
    return dst / "scripts" / SCRIPT.name


def scheduler_script() -> Path:
    """Script path the scheduler job should run (the boot-volume copy on macOS)."""
    if SYSTEM == "Darwin":
        return runtime_dir() / "scripts" / SCRIPT.name
    return SCRIPT


def render(name: str, xml: bool = False) -> str:
    cfg = config()
    values = {
        "PYTHON": python_for_scheduler(),
        "SCRIPT": str(scheduler_script()),
        "LABEL": LAUNCHD_LABEL,
        "NAME": NAME,
        "STATE_DIR": str(STATE),
        "CRON_MARK": CRON_MARK,
        "RUN_LEVEL": "HighestAvailable" if cfg["elevated"] else "LeastPrivilege",
    }
    text = (TEMPLATES / name).read_text()
    for k, v in values.items():
        if xml:
            v = v.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        text = text.replace("{{" + k + "}}", v)
    return text


def backend() -> str:
    if SYSTEM == "Darwin":
        return "launchd"
    if WINDOWS:
        return "schtasks"
    if run(["systemctl", "--user", "show-environment"]).returncode == 0:
        return "systemd"
    return "cron"


def launchd_plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"


def systemd_dir() -> Path:
    return (
        Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        / "systemd"
        / "user"
    )


def crontab_lines() -> list[str]:
    out = run(["crontab", "-l"], env={**os.environ, "LC_ALL": "C"})
    if out.returncode == 0 and "\ufffd" not in out.stdout:
        return out.stdout.splitlines()
    if (out.returncode == 1 and not out.stdout and
            re.fullmatch(r"(?:crontab: )?no crontab for \S+", out.stderr.strip())):
        return []
    raise SystemExit(f"Could not read crontab safely: {out.stderr.strip()}")


def write_crontab(lines: list[str]) -> None:
    out = run(["crontab", "-"], input="".join(line + "\n" for line in lines))
    if out.returncode:
        raise SystemExit(f"crontab failed: {out.stderr.strip()}")


def installed() -> bool:
    """True when the job exists, is loaded and matches what the templates render now."""
    b = backend()
    if b == "launchd":
        p = launchd_plist()
        return (
            p.exists()
            and runtime_current()
            and p.read_text() == render("launchd.plist", xml=True)
            and run(
                ["launchctl", "print", f"gui/{os.getuid()}/{LAUNCHD_LABEL}"]
            ).returncode
            == 0
        )
    if b == "systemd":
        d = systemd_dir()
        return (
            all(
                (d / f"{NAME}.{ext}").exists()
                and (d / f"{NAME}.{ext}").read_text() == render(f"systemd.{ext}")
                for ext in ("service", "timer")
            )
            and run(
                ["systemctl", "--user", "is-active", f"{NAME}.timer"]
            ).stdout.strip()
            == "active"
        )
    if b == "cron":
        return render("crontab.txt").strip() in crontab_lines()
    out = run(["schtasks", "/Query", "/TN", NAME, "/XML"])
    return (
        out.returncode == 0
        and str(SCRIPT) in out.stdout
        and python_for_scheduler() in out.stdout
    )


def install() -> str:
    b = backend()
    STATE.mkdir(parents=True, exist_ok=True)
    if b == "launchd":
        sync_runtime_copy()
        p = launchd_plist()
        p.parent.mkdir(parents=True, exist_ok=True)
        domain = f"gui/{os.getuid()}"
        run(["launchctl", "bootout", f"{domain}/{LAUNCHD_LABEL}"])
        p.write_text(render("launchd.plist", xml=True))
        out = run(["launchctl", "bootstrap", domain, str(p)])
        if out.returncode:
            raise SystemExit(f"launchctl bootstrap failed: {out.stderr.strip()}")
        return f"launchd agent {LAUNCHD_LABEL} ({p})"
    if b == "systemd":
        d = systemd_dir()
        d.mkdir(parents=True, exist_ok=True)
        for ext in ("service", "timer"):
            (d / f"{NAME}.{ext}").write_text(render(f"systemd.{ext}"))
        run(["systemctl", "--user", "daemon-reload"])
        out = run(["systemctl", "--user", "enable", "--now", f"{NAME}.timer"])
        if out.returncode:
            raise SystemExit(f"systemctl enable failed: {out.stderr.strip()}")
        run(["systemctl", "--user", "restart", f"{NAME}.timer"])
        return f"systemd user timer {NAME}.timer ({d})"
    if b == "cron":
        if not shutil.which("crontab"):
            raise SystemExit(
                "No systemd user session and no crontab: cannot schedule auto-resume."
            )
        lines = [line for line in crontab_lines() if not line.endswith(CRON_MARK)] + [
            render("crontab.txt").strip()
        ]
        write_crontab(lines)
        return "crontab entry"
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "task.xml"
        xml.write_text(render("windows-task.xml", xml=True), encoding="utf-16")
        out = run(["schtasks", "/Create", "/TN", NAME, "/XML", str(xml), "/F"])
    if out.returncode:
        raise SystemExit(
            f"schtasks /Create failed: {(out.stderr or out.stdout).strip()}"
        )
    return f"Task Scheduler task {NAME}"


def uninstall() -> str:
    b = backend()
    if b == "launchd":
        run(["launchctl", "bootout", f"gui/{os.getuid()}/{LAUNCHD_LABEL}"])
        launchd_plist().unlink(missing_ok=True)
    elif b == "systemd":
        run(["systemctl", "--user", "disable", "--now", f"{NAME}.timer"])
        for ext in ("service", "timer"):
            p = systemd_dir() / f"{NAME}.{ext}"
            if p.exists():
                p.unlink()
        run(["systemctl", "--user", "daemon-reload"])
    elif b == "cron":
        current = crontab_lines()
        lines = [line for line in current if not line.endswith(CRON_MARK)]
        if lines != current:
            write_crontab(lines)
    else:
        run(["schtasks", "/Delete", "/TN", NAME, "/F"])
    return f"Removed the {b} job; opt-ins and log stay in {STATE}."


def ensure_installed() -> None:
    if not installed():
        print(f"Scheduler job was missing or out of date; installed {install()}.")
    if not VERIFIED.exists():
        print_questions(
            setup_questions(),
            "First-run setup (no end-to-end test has passed here yet)",
        )


# --- first-run setup questions ---------------------------------------------------
# Things the OS needs from the user before reads and nudges can happen. The
# agent asks each with its question tool, acts on the answer, then runs `test`
# after a concrete fix. A disposable pass writes VERIFIED.


def ask(header: str, question: str, options: list[tuple[str, str]]) -> str:
    lines = [f"ASK-USER [{header}]: {question}"]
    lines += [f"    - {label}: {then}" for label, then in options]
    return "\n".join(lines)


def in_multiplexer() -> bool:
    return bool(os.environ.get("TMUX")) or os.environ.get("TERM_PROGRAM") == "WezTerm"


def is_admin() -> bool:
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def q_macos_automation() -> str:
    py = python_for_scheduler()
    return ask(
        "Permission",
        f"Ready to run the auto-resume test? Screen reads and nudges go through iTerm2 via "
        f"AppleScript, so macOS will ask once whether {Path(py).name} ({py}) may control "
        "iTerm2; please click OK when that prompt appears. (If it was dismissed earlier: "
        f"System Settings > Privacy & Security > Automation > {Path(py).name} > turn on iTerm2.)",
        [
            ("Ready / allowed", "run `auto_resume.py test`"),
            (
                "No prompt appeared",
                "check the Automation list together. Only with separate approval, `tccutil reset AppleEvents` "
                "makes macOS ask again, then rerun `auto_resume.py test`",
            ),
        ],
    )


def q_channel() -> str:
    return ask(
        "Terminal",
        "This terminal cannot be typed into or read from a background job. Auto-resume needs "
        "sessions in tmux or WezTerm"
        + (", or iTerm2" if SYSTEM == "Darwin" else "")
        + ". Do you want to run sessions that should auto-resume inside one of those?",
        [
            (
                "Use tmux",
                "install tmux if missing (brew/apt/dnf) and start agent sessions inside it",
            ),
            ("Use another supported terminal", "start agent sessions there"),
            (
                "Leave it",
                "auto-resume cannot watch this terminal; nothing will fire here",
            ),
        ],
    )


def q_linger() -> str:
    user = os.environ.get("USER", "")
    return ask(
        "Linger",
        "Auto-resume runs as a systemd user timer, which stops when you log out -- but agent "
        "sessions inside a detached tmux keep running. Enable lingering so the timer keeps "
        "firing while you are logged out?",
        [
            ("Yes, enable linger", f"run `loginctl enable-linger {user}`"),
            ("No", "auto-resume only fires while logged in"),
        ],
    )


def q_cron() -> str:
    return ask(
        "Cron",
        "No systemd user session here, so auto-resume was scheduled with crontab, but no cron "
        "daemon seems to be running. Start one?",
        [
            (
                "Start cron",
                "e.g. `sudo service cron start` (Debian/Ubuntu) or `sudo systemctl "
                "enable --now crond` (Fedora); then run `auto_resume.py test`",
            ),
            ("Skip", "the job will never fire until cron runs"),
        ],
    )


def q_windows_elevated() -> str:
    return ask(
        "Elevation",
        "This agent runs in an elevated (Administrator) terminal. The scheduled task runs "
        "without elevation by default and Windows will not let it read or type in an elevated "
        "console. Register the task with highest privileges?",
        [
            (
                "Yes",
                "run `auto_resume.py install --elevated` from this elevated terminal, then `auto_resume.py test`",
            ),
            (
                "No, I'll use normal terminals",
                "run agent sessions in non-elevated terminals",
            ),
        ],
    )


def setup_questions() -> list[str]:
    qs = []
    if SYSTEM == "Darwin":
        if iterm2_running() and not os.environ.get("TMUX"):
            qs.append(q_macos_automation())
        if os.environ.get("TERM_PROGRAM") not in (
            "iTerm.app",
            "WezTerm",
        ) and not os.environ.get("TMUX"):
            qs.append(q_channel())
    elif WINDOWS:
        if is_admin() and not config()["elevated"]:
            qs.append(q_windows_elevated())
    else:
        b = backend()
        if (
            b == "systemd"
            and "Linger=no"
            in run(
                [
                    "loginctl",
                    "show-user",
                    os.environ.get("USER", ""),
                    "--property=Linger",
                ]
            ).stdout
        ):
            qs.append(q_linger())
        if b == "cron" and not any(
            run(["pgrep", "-x", d]).returncode == 0 for d in ("cron", "crond", "cronie")
        ):
            qs.append(q_cron())
        if not in_multiplexer():
            qs.append(q_channel())
    return qs


def failure_questions(log_text: str) -> list[str]:
    """Questions that match why a test failed, read from its log lines."""
    qs = []
    if re.search(r"iterm2: (?:osascript failed|read failed).*\((-1712|-1743|-10004)\)", log_text):
        qs.append(q_macos_automation())
    if re.search(r"AttachConsole failed \(5\)", log_text):
        qs.append(q_windows_elevated())
    if "no delivery channel" in log_text and not qs:
        qs.append(q_channel())
    if not log_text.strip() and backend() == "cron":
        qs.append(q_cron())
    return qs


def print_questions(qs: list[str], title: str) -> None:
    if qs:
        print(f"{title}: resolve the relevant prerequisites before retrying. "
              "Stop if the same problem persists.")
        print("\n".join(qs))
    else:
        print(
            f"{title}: no OS setup questions; run `auto_resume.py test` to confirm disposable "
            "delivery."
        )


def trigger_now() -> bool:
    """Ask the scheduler to run the job now. False for cron (it runs within a minute)."""
    b = backend()
    if b == "launchd":
        return (
            run(
                ["launchctl", "kickstart", f"gui/{os.getuid()}/{LAUNCHD_LABEL}"]
            ).returncode
            == 0
        )
    if b == "systemd":
        return (
            run(
                ["systemctl", "--user", "start", "--no-block", f"{NAME}.service"]
            ).returncode
            == 0
        )
    if b == "schtasks":
        return run(["schtasks", "/Run", "/TN", NAME]).returncode == 0
    return False


# --- end-to-end test --------------------------------------------------------------


def test_target(result: str) -> None:
    """Runs in the test terminal: record our pid, then every line typed at us
    until the test closes the terminal (or 3 minutes pass)."""
    with open(result, "a") as f:
        f.write(f"ready {os.getpid()}\n")
    deadline = time.time() + 180
    for line in sys.stdin:
        with open(result, "a") as f:
            f.write(f"line {line}")
        if time.time() > deadline:
            break


def spawn_target(channel: str, result: Path):
    """Open a throwaway terminal running test_target; returns a cleanup callable."""
    cmd = [sys.executable, str(SCRIPT), "_target", str(result), TEST_MARKER]
    if channel == "tmux":
        sess = f"{NAME}-test-{os.getpid()}"
        run(
            [
                "tmux",
                "new-session",
                "-d",
                "-s",
                sess,
                "-x",
                "250",
                "-y",
                "50",
                " ".join(map(sh_quote, cmd)),
            ]
        )
        return lambda: run(["tmux", "kill-session", "-t", sess])
    if channel == "wezterm":
        out = run(["wezterm", "cli", "spawn", "--new-window", "--"] + cmd)
        pane = out.stdout.strip()
        return lambda: run(["wezterm", "cli", "kill-pane", "--pane-id", pane])
    if channel == "iterm2":
        shell = " ".join(map(sh_quote, cmd))
        out = run(
            [
                "osascript",
                "-e",
                f'tell application "iTerm2" to id of (create window with '
                f"default profile command {applescript_str(shell)})",
            ]
        )
        wid = out.stdout.strip()
        return lambda: run(
            [
                "osascript",
                "-e",
                f'tell application "iTerm2" to repeat with w in windows\n'
                f"if id of w is {wid or -1} then close w\nend repeat",
            ]
        )
    if channel == "console":
        p = subprocess.Popen(cmd, creationflags=0x00000010)  # CREATE_NEW_CONSOLE
        return p.kill
    raise SystemExit(f"unknown channel {channel}")


def sh_quote(s: str) -> str:
    return (
        s if re.fullmatch(r"[\w@%+=:,./-]+", s) else "'" + s.replace("'", "'\\''") + "'"
    )


def default_channel() -> str | None:
    if WINDOWS:
        return "console"
    if shutil.which("tmux"):
        return "tmux"
    if os.environ.get("TERM_PROGRAM") == "WezTerm" and shutil.which("wezterm"):
        return "wezterm"
    if iterm2_running():
        return "iterm2"
    return None


def wait_for(
    path: Path, pattern: str, seconds: float, start: int = 0
) -> re.Match | None:
    """Poll path's text from offset start until pattern matches."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        m = re.search(pattern, path.read_text()[start:] if path.exists() else "")
        if m:
            return m
        time.sleep(0.5)
    return None


def e2e_test(channel: str | None, pid: int | None) -> bool:
    """Fire the real scheduler job at one terminal and check the nudge arrived."""
    b = backend()
    log_start = len(LOG.read_text()) if LOG.exists() else 0
    cleanup = None
    if pid:
        p = is_agent_tui(pid)
        if not p:
            print(f"pid {pid} is not a claude, codex, grok or agy process in a terminal.")
            return False
        sent_re = rf"{re.escape(p['tty'])}\)?: sent|pid {pid}: sent"
        result = None
    else:
        channel = channel or default_channel()
        if not channel:
            print(
                "No test channel available here (needs tmux, WezTerm, iTerm2 or Windows)."
            )
            return False
        result = STATE / f"test-{os.getpid()}.out"
        result.unlink() if result.exists() else None
        cleanup = spawn_target(channel, result)
        m = wait_for(result, r"ready (\d+)", 15)
        if not m:
            cleanup()
            print(f"Test terminal ({channel}) did not start.")
            return False
        pid = int(m.group(1))
    try:
        target = p if result is None else is_agent_tui(pid)
        if not target or not target.get("started"):
            print("Cannot verify the test terminal.")
            return False
        kind = "disposable" if result else "live"
        TEST_REQUEST.write_text(f"{pid} tty={target['tty']} started={target['started']} test={kind}\n")
        how = "triggered" if trigger_now() else "waiting for the next cron minute"
        print(
            f"Test target pid {pid} via {channel or 'existing terminal'}; {b} job {how}..."
        )
        if result:
            ok = bool(
                wait_for(result, rf"line {TEST_MARKER}", 90 if b == "cron" else 30)
            )
            # The job logs "sent" only after its trailing CR; close the
            # terminal after that.
            wait_for(LOG, r"(?s)test fire.*(: sent|skipped)", 10, log_start)
        else:
            deadline = time.time() + (90 if b == "cron" else 30)
            ok = False
            while time.time() < deadline and not ok:
                time.sleep(1)
                ok = bool(wait_for(LOG, sent_re, 0.1, log_start))
    finally:
        if TEST_REQUEST.exists():
            TEST_REQUEST.unlink()
        if cleanup:
            time.sleep(0.5)
            cleanup()
        if result and result.exists():
            result.unlink()
    tail = LOG.read_text()[log_start:].strip() if LOG.exists() else ""
    if not ok:
        print("FAIL: no delivery confirmed.")
    elif result is None:
        print("Delivery logged for the live terminal. Submission is unverified.")
    else:
        print("PASS: the disposable target received and submitted the message.")
    if tail:
        print("log:\n  " + tail.replace("\n", "\n  "))
    if ok and result is not None:
        VERIFIED.write_text(
            f"{datetime.now():%Y-%m-%d %H:%M:%S} {b} {channel or 'existing terminal'}\n"
        )
    elif not ok:
        print_questions(failure_questions(tail), "To fix")
    return ok


# --- cli --------------------------------------------------------------------------


def main() -> None:
    args = sys.argv[1:]
    if args[:1] and args[0] in ("wait", "run", "report"):
        sys.exit(quota_pool.cli(sys.modules[__name__], args))
    if {"-h", "--help", "help"} & set(args):
        return print(__doc__.strip())
    if args[:1] == ["_target"]:
        return test_target(args[1])
    action = args.pop(0) if args and not args[0].startswith("-") else "status"
    action = {"on": "enable", "off": "disable"}.get(action, action)
    parser = argparse.ArgumentParser(allow_abbrev=False)
    if action in ("status", "enable", "disable", "test"):
        parser.add_argument("--pid", type=int)
    if action == "enable":
        parser.add_argument("--pool", type=quota_pool.pool_name)
    if action == "test":
        parser.add_argument("--channel", choices=("tmux", "wezterm", "iterm2", "console"))
        parser.add_argument("--live-input", action="store_true")
    if action == "install":
        parser.add_argument("--elevated", action="store_true")
        parser.add_argument("--probe-minutes", type=int)
        parser.add_argument("--probe-timeout", type=int)
    options = parser.parse_args(args)
    pid = getattr(options, "pid", None)
    if pid is not None and pid < 1:
        parser.error("--pid must be positive")
    if action == "test":
        if bool(pid) != options.live_input or (pid and options.channel):
            parser.error("use a disposable channel or explicitly authorize --pid N --live-input")
        if not installed():
            print(f"Scheduler job was missing or out of date; installed {install()}.")
        sys.exit(0 if e2e_test(options.channel, pid) else 1)
    if action == "fire":
        return fire()
    if action == "uninstall":
        return print(uninstall())

    if action == "install":
        changes = {}
        if options.elevated:
            changes["elevated"] = True
        for key, value in (("probe_minutes", options.probe_minutes),
                           ("probe_timeout_seconds", options.probe_timeout)):
            if value is not None:
                if value < 1:
                    parser.error(f"{key} must be positive")
                changes[key] = value
        if changes:
            save_config(**changes)
        print(
            f"Installed {install()}; probes run every {config()['probe_minutes']} min "
            "while a session sits at a wall."
        )
        if not VERIFIED.exists():
            print_questions(setup_questions(), "First-run setup")
        return

    if action not in ("status", "enable", "disable"):
        sys.exit(__doc__.strip())
    if action == "status" and not installed():
        print("The scheduler job is missing or out of date.")

    explicit_pid = pid is not None
    found = find_target(pid)
    if not found:
        return
    pid, tty = found
    if action == "enable":
        identity = target_identity(pid, tty)
        ensure_installed()
    if action in ("enable", "disable"):
        with state_lock() as locked:
            if not locked:
                sys.exit("The auto-resume state is busy (a probe is running); try again in a minute.")
            entries = listed()
            if action == "enable":
                if not same_target(pid, identity):
                    sys.exit("Agent terminal changed. No opt-in saved.")
                f = entries.get(pid, {})
                if any(f.get(k) != v for k, v in identity.items()):
                    f = {}
                f.pop("probe", None)
                f.pop("reset", None)
                f.pop("perr", None)
                f.pop("nudged", None)
                f.pop("strikes", None)
                f["state"] = ""
                f["recheck"] = str(int(time.time()))  # first screen read next tick
                f.update(identity)
                if options.pool:
                    f["pool"] = options.pool
                else:
                    f.pop("pool", None)
                if not f.get("agent"):
                    f["agent"] = agent_of(pid, {})
                session = (os.environ.get("CLAUDE_CODE_SESSION_ID") or "")[:8]
                if session:
                    f["session"] = session
                # One opt-in per terminal: a new one replaces any other on it.
                if not WINDOWS:
                    for other in [q for q, g in entries.items() if q != pid and g.get("tty") == tty]:
                        del entries[other]
                        print(f"(replaced the earlier opt-in of pid {other} on {tty})")
                entries[pid] = f
            else:
                entries.pop(pid, None)
            write_listed(entries)
    f = listed().get(pid)
    if f and not same_target(pid, f):
        f = None
    p = proc(pid)
    cmd = (p or {}).get("command", "")
    exe = (
        cmd[1:].split('"', 1)[0] if cmd.startswith('"') else (cmd.split() or ["pid"])[0]
    )
    name = re.split(r"[/\\]", exe)[-1]
    who = (
        f"terminal {tty} ({name} pid {pid})"
        if explicit_pid
        else f"this session (terminal {tty}, {name} pid {pid})"
    )
    if f:
        state = f.get("state") or "watching"
        if f.get("probe"):
            nxt = datetime.fromtimestamp(float(f["probe"])).astimezone()
            extra = f"usage wall on screen; next probe {nxt:%H:%M:%S}"
            if f.get("reset"):
                rst = datetime.fromtimestamp(float(f["reset"])).astimezone()
                extra += f" (estimated reset {rst:%Y-%m-%d %H:%M:%S %Z})"
        elif f.get("recheck"):
            extra = "session is working or clear; probing starts if a wall appears"
        else:
            extra = "clear; probing starts if a wall appears"
        print(
            f"Auto-resume for {who}: enabled ({state}; {extra}; probe every "
            f"{probe_minutes()} min)."
        )
    else:
        print(f"Auto-resume for {who}: disabled.")


if __name__ == "__main__":
    main()
