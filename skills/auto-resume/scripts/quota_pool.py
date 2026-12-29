"""Explicit sharing groups for terminal watchers and noninteractive callers."""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import re
import random
import sqlite3
import subprocess
import sys
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path


def pool_name(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", value):
        raise argparse.ArgumentTypeError("use a short, non-secret pool label")
    return value


def auth_error(text):
    return re.search(
        r"(?i)\b401\b|invalid[_ -]api[_ -]key|authentication failed|unauthorized", text
    )


class Pool:
    """A lease covers only the network call. The owner token fences late replies."""

    def __init__(self, ar, agent, name):
        self.ar = ar
        if agent not in ar.PROBE_COMMANDS:
            raise ValueError("unknown CLI")
        self.agent = agent
        self.db = ar.STATE / "quota.db"
        self.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        route = [agent, pool_name(name), *ar.probe_command(agent)]
        self.key = hashlib.sha256(repr(route).encode()).hexdigest()
        self.step = ar.probe_minutes() * 60
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS pools (
                id TEXT PRIMARY KEY, status TEXT, due REAL, owner TEXT,
                expiry REAL, recovered REAL, strikes INTEGER)""")
            db.execute(
                "INSERT OR IGNORE INTO pools VALUES (?, 'ok', 0, '', 0, 0, 0)",
                (self.key,),
            )

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.db, timeout=5)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def report(self, delay=None):
        """Duplicate reports never postpone a scheduled check."""
        now = time.time()
        with self.transaction() as db:
            status, recovered, strikes = db.execute(
                "SELECT status,recovered,strikes FROM pools WHERE id=?", (self.key,)
            ).fetchone()
            if status in ("limited", "error"):
                return
            strikes = min(3, strikes + 1) if recovered and now - recovered < 600 else 0
            delay = max(delay or 0, min(self.step * 4**strikes, max(3600, self.step)))
            db.execute(
                """UPDATE pools SET status='limited',due=?,strikes=? WHERE id=?""",
                (now + delay, strikes, self.key),
            )

    def poll(self, budget=None):
        now = time.time()
        timeout = int(self.ar.config()["probe_timeout_seconds"])
        with self.transaction() as db:
            status, due, owner, expiry = db.execute(
                "SELECT status,due,owner,expiry FROM pools WHERE id=?", (self.key,)
            ).fetchone()
            if status == "ok" or (status == "auth" and now < due):
                return status, 0
            if now < due or (owner and now < expiry):
                return "pending", max(due, expiry)
            token = uuid.uuid4().hex
            db.execute(
                "UPDATE pools SET owner=?,expiry=? WHERE id=?",
                (token, now + timeout + 10, self.key),
            )
        # No write transaction is held while waiting on the provider.
        try:
            if budget is None or budget >= timeout:
                result, text = self.ar.run_probe(self.agent)
            else:
                result, text = self.ar.run_probe(self.agent, timeout_limit=budget)
            if result != "ok" and auth_error(text):
                result = "auth"
        except (OSError, subprocess.SubprocessError):
            result = "error"
        # A caller with a short deadline must not push back the other waiters.
        if budget is not None and budget < timeout and result == "error":
            with self.transaction() as db:
                db.execute(
                    "UPDATE pools SET owner='',expiry=0 WHERE id=? AND owner=?",
                    (self.key, token),
                )
            return "error", time.time() + self.step
        due = now + self.step
        now = time.time()
        with self.transaction() as db:
            changed = db.execute(
                """UPDATE pools SET status=?,due=?,owner='',expiry=0,
                recovered=CASE WHEN ?='ok' THEN ? ELSE recovered END
                WHERE id=? AND owner=?""",
                (result, due, result, now, self.key, token),
            ).rowcount
        return (result, due) if changed else ("pending", now + 1)

    def wait(self, timeout=None):
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            left = None if end is None else end - time.monotonic()
            if left is not None and left <= 0:
                return 3
            status, due = self.poll(left)
            if end is not None and time.monotonic() >= end:
                return 3
            if status == "ok":
                return 0
            if status == "auth":
                return 4
            pause = max(0.05, min(2, due - time.time()))
            if end is not None:
                pause = min(pause, max(0, end - time.monotonic()))
            time.sleep(pause)


def temporary(ar, text):
    if auth_error(text):
        return False
    bottom = ar.screen_bottom(text)
    _, excludes, catalog = ar.load_patterns()
    blocked = ar.compile_patterns(excludes)
    if blocked and blocked.search(bottom):
        return False
    walls = ar.compile_patterns(catalog)
    return bool(
        ar.proxy_quota_wall(bottom)
        or (walls and walls.search(bottom))
        or re.search(
            r"(?i)\b(429|502|503|504)\b.{0,20}(too many requests|bad gateway|unavailable|gateway timeout)",
            bottom,
        )
    )


def execute(command):
    """Pass stdout through, tee only the diagnostic tail. Never replay stdin."""
    tail = b""
    with subprocess.Popen(command, stderr=subprocess.PIPE) as child:
        try:
            while chunk := child.stderr.read1(8192):
                sys.stderr.buffer.write(chunk)
                sys.stderr.buffer.flush()
                tail = (tail + chunk)[-8192:]
            return child.wait(), tail.decode(errors="replace")
        except BaseException:
            child.kill()
            raise


def cli(ar, args):
    action = args[0]
    parser = argparse.ArgumentParser(prog="auto-resume " + action, allow_abbrev=False)
    parser.add_argument("--agent", required=True, choices=ar.PROBE_COMMANDS)
    parser.add_argument("--pool", required=True, type=pool_name)
    if action == "report":
        parser.add_argument("--error-file", type=Path, required=True)
    else:
        parser.add_argument("--timeout", type=float)
    if action == "run":
        parser.add_argument("--retry-on-limit", action="store_true")
        parser.add_argument("--max-retries", type=int, default=1)
        parser.add_argument("command", nargs=argparse.REMAINDER)
    opt = parser.parse_args(args[1:])
    timeout = getattr(opt, "timeout", None)
    if timeout is not None and (not math.isfinite(timeout) or timeout <= 0):
        parser.error("timeout must be positive and finite")
    if action == "run":
        if len(opt.command) < 2 or opt.command[0] != "--" or opt.max_retries < 0:
            parser.error("supply -- COMMAND and a nonnegative retry count")
    try:
        pool = Pool(ar, opt.agent, opt.pool)
        if action == "report":
            with opt.error_file.open("rb") as f:
                f.seek(max(0, os.fstat(f.fileno()).st_size - 8192))
                text = f.read().decode(errors="replace")
            if not temporary(ar, text):
                return 4 if auth_error(text) else 1
            pool.report()
            return 0
        if action == "wait":
            return pool.wait(timeout)
        remaining = opt.max_retries if opt.retry_on_limit else 0
        retrying = False
        while True:
            code = pool.wait(timeout)
            if code:
                return code
            if retrying:
                time.sleep(random.uniform(0, 0.5))
                if pool.poll()[0] != "ok":
                    continue
            code, text = execute(opt.command[1:])
            if code <= 0 or not temporary(ar, text):
                return code if code >= 0 else 128 - code
            pool.report()
            if not remaining:
                return code
            remaining -= 1
            retrying = True
    except KeyboardInterrupt:
        return 130
    except (OSError, sqlite3.Error) as exc:
        print(exc, file=sys.stderr)
        return 1
