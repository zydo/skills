"""Local process harness. Replace the login shell, never execute a real CLI."""

import os
import shlex
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import auto_resume as ar
from compare import WALLS


def provider(root, agent, job):
    if job == "probe":
        with (root / "probes").open("a") as f:
            print(agent, file=f)
        time.sleep(0.08)
    else:
        (root / job).touch()
        deadline = time.monotonic() + 10
        while len(list(root.glob("job-*"))) < 6:
            if time.monotonic() > deadline:
                sys.exit(11)
            time.sleep(0.02)
    if not (root / "recovered").exists():
        print(WALLS[agent], file=sys.stderr)
        sys.exit(9)
    if job != "probe":
        with (root / ("done-" + job)).open("x") as f:
            print(agent, file=f)
    print("ok")


def harness(agent):
    original = ar.run

    def intercept(cmd, **kw):
        argv = cmd if ar.WINDOWS else shlex.split(cmd[-1])[1:]
        assert [Path(argv[0]).stem, *argv[1:]] == ar.PROBE_COMMANDS[agent]
        return original([sys.executable, __file__, "provider", agent, "probe"], **kw)

    ar.run = intercept
    ar.login_shell = lambda: "mock"
    ar.main()


if __name__ == "__main__":
    mode, cli = sys.argv[1:3]
    del sys.argv[1:3]
    if mode == "provider":
        provider(Path(os.environ["AUTO_RESUME_HOME"]), cli, sys.argv[1])
    else:
        harness(cli)
