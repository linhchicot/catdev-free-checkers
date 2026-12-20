#!/usr/bin/env python3
"""vps_restore_mini — free mini VPS backup restore-drill checker.

Verifies a backup is actually readable BEFORE you need it: opens the
archive, walks its member list, checksums the file, and warns if the
newest backup is stale. It NEVER extracts anything — no file is written,
overwritten, or deleted. Stdlib only, no network.

Usage:
  python3 vps_restore_mini.py /var/backups            # dir: checks newest archive
  python3 vps_restore_mini.py backup-2026.tar.gz      # one tarball / zip
  python3 vps_restore_mini.py /var/backups --max-age-hours 24 --json

Exit codes: 0 ok, 1 issues found (stale/corrupt/empty/unsafe paths),
2 cannot run (path missing, no archives in dir, unsupported file).
"""
import argparse, hashlib, json, sys, tarfile, time, zipfile
from pathlib import Path

ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".tar.bz2", ".tar.xz", ".tar", ".zip")

def is_archive(p: Path) -> bool:
    return p.name.lower().endswith(ARCHIVE_SUFFIXES)

def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def unsafe(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    return name.startswith("/") or ".." in parts

def inspect(p: Path) -> dict:
    """Walk member metadata only. Never extracts."""
    files = dirs = total = 0
    newest_member = 0.0
    largest = ("", 0)
    bad_paths = []
    if zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as z:
            bad = z.testzip()  # CRC-checks members, extracts nothing
            if bad:
                raise ValueError(f"CRC check failed on member: {bad}")
            for i in z.infolist():
                if unsafe(i.filename): bad_paths.append(i.filename)
                if i.is_dir(): dirs += 1; continue
                files += 1; total += i.file_size
                if i.file_size > largest[1]: largest = (i.filename, i.file_size)
                try: newest_member = max(newest_member, time.mktime(i.date_time + (0, 0, -1)))
                except (ValueError, OverflowError): pass
    else:
        with tarfile.open(p, "r:*") as t:  # raises on corrupt/truncated header
            for m in t:  # streaming member walk; data is skipped, not extracted
                if unsafe(m.name): bad_paths.append(m.name)
                if m.isdir(): dirs += 1; continue
                if not m.isfile(): continue
                files += 1; total += m.size
                if m.size > largest[1]: largest = (m.name, m.size)
                newest_member = max(newest_member, float(m.mtime or 0))
    return {"files": files, "dirs": dirs, "uncompressed_bytes": total,
            "largest_member": largest[0], "largest_bytes": largest[1],
            "newest_member_mtime": newest_member or None,
            "unsafe_paths": bad_paths[:10]}

def fmt_bytes(n: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB": return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="backup directory or single .tar[.gz/.bz2/.xz]/.tgz/.zip")
    ap.add_argument("--max-age-hours", type=float, default=48,
                    help="warn if newest backup is older than this (default 48)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    target = Path(a.path).expanduser()
    if not target.exists():
        print(f"error: no such path: {target}", file=sys.stderr); return 2
    candidates = []
    if target.is_dir():
        candidates = sorted((p for p in target.iterdir()
                             if p.is_file() and not p.is_symlink() and is_archive(p)),
                            key=lambda p: p.stat().st_mtime, reverse=True)
        if not candidates:
            print(f"error: no backup archives ({', '.join(ARCHIVE_SUFFIXES)}) in {target}",
                  file=sys.stderr); return 2
        archive = candidates[0]
    elif is_archive(target):
        archive = target
    else:
        print(f"error: unsupported file (want {', '.join(ARCHIVE_SUFFIXES)}): {target}",
              file=sys.stderr); return 2

    issues, info = [], {}
    st = archive.stat()
    age_h = (time.time() - st.st_mtime) / 3600
    info.update(path=str(archive), archive_bytes=st.st_size,
                age_hours=round(age_h, 2), archives_in_dir=len(candidates) or 1,
                sha256=sha256_of(archive))
    if age_h > a.max_age_hours:
        issues.append(f"newest backup is {age_h:.1f}h old (limit {a.max_age_hours:g}h) "
                      "— is the backup job still running?")
    try:
        info.update(inspect(archive))
    except Exception as e:  # corrupt/truncated/unreadable archive
        issues.append(f"archive NOT readable: {type(e).__name__}: {e}")
        info.update(files=0, dirs=0, uncompressed_bytes=0, unsafe_paths=[])
    else:
        if info["files"] == 0:
            issues.append("archive contains 0 files — a backup of nothing restores nothing")
        if info["unsafe_paths"]:
            issues.append(f"{len(info['unsafe_paths'])} member(s) with absolute/'..' paths "
                          f"(e.g. {info['unsafe_paths'][0]}) — unsafe to extract blindly")
    info["issues"] = issues
    info["ok"] = not issues

    if a.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"backup:      {info['path']}")
        if target.is_dir():
            print(f"archives:    {info['archives_in_dir']} in dir, checking newest")
        print(f"age:         {age_h:.1f}h (limit {a.max_age_hours:g}h)")
        print(f"size:        {fmt_bytes(info['archive_bytes'])} on disk, "
              f"{fmt_bytes(info['uncompressed_bytes'])} uncompressed")
        print(f"contents:    {info['files']} files, {info['dirs']} dirs"
              + (f", largest {info['largest_member']} ({fmt_bytes(info['largest_bytes'])})"
                 if info.get("largest_member") else ""))
        print(f"sha256:      {info['sha256']}")
        print("extracted:   nothing (read-only drill)")
        for i in issues: print(f"ISSUE: {i}")
        print("RESULT: " + ("ok — backup readable, drill passed" if not issues
                            else f"{len(issues)} issue(s) found"))
    return 0 if not issues else 1

if __name__ == "__main__":
    sys.exit(main())
