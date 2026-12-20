#!/usr/bin/env python3
"""Smoke test both free minis on synthetic fixtures. Stdlib only.

Usage: python3 smoke_test.py   (exit 0 = all pass, 1 = a check failed)
"""
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAILS = []


def run(script, *args):
    p = subprocess.run([sys.executable, str(HERE / script), *map(str, args)],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def check(name, got, want, extra=""):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'} {name}: got {got} (want {want}) {extra}")
    if not ok:
        FAILS.append(name)


def make_tar(path):
    with tarfile.open(path, "w:gz") as tf:
        data = b"hello backup\n"
        info = tarfile.TarInfo("app/data.txt")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))


def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # envleak: clean / drift / missing
        clean = root / "clean"; clean.mkdir()
        (clean / ".env").write_text("API_KEY=fake-secret-value\nDEBUG=1\n")
        (clean / ".env.example").write_text("API_KEY=\nDEBUG=\n")
        code, out = run("envleak_mini.py", clean)
        check("envleak clean", code, 0)
        check("envleak never prints values", "fake-secret-value" in out, False)
        drift = root / "drift"; drift.mkdir()
        (drift / ".env").write_text("API_KEY=x\nEXTRA=1\n")
        (drift / ".env.example").write_text("API_KEY=\n")
        check("envleak drift", run("envleak_mini.py", drift)[0], 1)
        check("envleak missing .env", run("envleak_mini.py", root / "nope")[0], 2)
        # vps: fresh / stale / corrupt / missing
        fresh = root / "backup.tar.gz"; make_tar(fresh)
        check("vps fresh archive", run("vps_restore_mini.py", fresh)[0], 0)
        stale = root / "stale.tar.gz"; make_tar(stale)
        old = time.time() - 5 * 86400
        os.utime(stale, (old, old))
        check("vps stale archive", run("vps_restore_mini.py", stale)[0], 1)
        corrupt = root / "corrupt.tar.gz"; corrupt.write_bytes(b"not a tarball")
        check("vps corrupt archive", run("vps_restore_mini.py", corrupt)[0], 1)
        check("vps missing path", run("vps_restore_mini.py", root / "nope")[0], 2)
    print(f"RESULT {'ok' if not FAILS else 'FAIL: ' + ', '.join(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
