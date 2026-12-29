"""Run outside CI to measure simultaneous claims without using real endpoints."""

import multiprocessing as mp
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import auto_resume as ar
from quota_pool import Pool


def claim(path, ready, start, output):
    ar.STATE = Path(path)
    ar.CONFIG = ar.STATE / "config.json"

    def mock_probe(agent, timeout_limit=None):
        with (ar.STATE / "requests").open("a") as f:
            print(agent, file=f)
        time.sleep(0.25)
        return "ok", "hello"

    ar.run_probe = mock_probe
    pool = Pool(ar, "codex", "local")
    ready.release()
    if start.wait(60):
        output.send(pool.wait(15))


def main(n):
    ctx = mp.get_context(
        "forkserver" if "forkserver" in mp.get_all_start_methods() else "spawn"
    )
    ready, start = ctx.Semaphore(0), ctx.Event()
    with tempfile.TemporaryDirectory() as root:
        ar.STATE = Path(root)
        ar.CONFIG = ar.STATE / "config.json"
        pool = Pool(ar, "codex", "local")
        pool.report()
        workers = []
        try:
            for i in range(n):
                reader, writer = ctx.Pipe(duplex=False)
                p = ctx.Process(target=claim, args=(root, ready, start, writer))
                p.start()
                writer.close()
                workers.append((p, reader))
            for _ in workers:
                assert ready.acquire(timeout=45)
            with pool.transaction() as db:
                db.execute("UPDATE pools SET due=0")
            start.set()
            for p, reader in workers:
                assert reader.poll(30) and reader.recv() == 0
                p.join(10)
                assert p.exitcode == 0
            calls = (ar.STATE / "requests").read_text().splitlines()
            assert calls == ["codex"], calls
            print(f"{len(workers)} processes resumed, {len(calls)} probe")
        finally:
            for p, reader in workers:
                if p.is_alive():
                    p.terminate()
                p.join()
                reader.close()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 100)
