#!/usr/bin/env python3
"""envleak_mini — free mini .env checker by Lính Chí Cốt (Cat Dev).

Key-only diff between .env and .env.example, plus a warning if git tracks
a real .env file. Values are never stored or printed: the parser captures
key names only. Stdlib only, no network.

Usage: python3 envleak_mini.py [DIR] [--json]
Exit:  0 = clean, 1 = issues found, 2 = cannot run (e.g. no .env)
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
SAFE_SUFFIXES = (".example", ".sample", ".template")


def read_keys(path):
    """Return list of key names in file order. Values are never captured."""
    keys = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = KEY_RE.match(line)
        if match:
            keys.append(match.group(1))
    return keys


def git_tracked_env_files(root):
    """Tracked .env* files (excluding examples), or None if not a git repo."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    tracked = []
    for name in proc.stdout.decode("utf-8", "replace").split("\0"):
        base = Path(name).name
        if (base == ".env" or base.startswith(".env.")) and not base.endswith(SAFE_SUFFIXES):
            tracked.append(name)
    return sorted(tracked)


def check(root):
    env_path = root / ".env"
    example_path = root / ".env.example"
    if not env_path.is_file():
        return None, f"no .env found in {root} — nothing to check"
    env_keys = read_keys(env_path)
    example_keys = read_keys(example_path) if example_path.is_file() else []
    report = {
        "directory": str(root),
        "env_keys": len(set(env_keys)),
        "example_present": example_path.is_file(),
        "example_keys": len(set(example_keys)),
        "undocumented": sorted(set(env_keys) - set(example_keys)),
        "missing_locally": sorted(set(example_keys) - set(env_keys)),
        "duplicates_in_env": sorted(k for k, n in Counter(env_keys).items() if n > 1),
        "duplicates_in_example": sorted(k for k, n in Counter(example_keys).items() if n > 1),
        "git_tracked_env_files": git_tracked_env_files(root),
    }
    report["issues"] = sum(
        len(report[k]) for k in
        ("undocumented", "missing_locally", "duplicates_in_env", "duplicates_in_example")
    ) + len(report["git_tracked_env_files"] or []) + (0 if report["example_present"] else 1)
    return report, None


def print_text(r):
    print(f"envleak_mini — {r['directory']}")
    print(f"  .env keys: {r['env_keys']}   .env.example keys: {r['example_keys']}"
          + ("" if r["example_present"] else "   (no .env.example!)"))
    def section(title, items, hint):
        if items:
            print(f"  {title}: {', '.join(items)}")
            print(f"    -> {hint}")
    section("Undocumented (in .env, not .env.example)", r["undocumented"],
            "add key names (no values) to .env.example so fresh deploys don't break")
    section("Missing locally (in .env.example, not .env)", r["missing_locally"],
            "set them in .env or remove them from .env.example")
    section("Duplicate keys in .env", r["duplicates_in_env"],
            "later value wins in most loaders — delete the stale line")
    section("Duplicate keys in .env.example", r["duplicates_in_example"],
            "keep one line per key")
    if r["git_tracked_env_files"] is None:
        print("  git: not a git repo (or git unavailable) — tracked-file check skipped")
    elif r["git_tracked_env_files"]:
        print(f"  WARNING git tracks: {', '.join(r['git_tracked_env_files'])}")
        print("    -> git rm --cached the file, add .env to .gitignore, and ROTATE every")
        print("       secret in it: anything ever committed must be treated as leaked")
    else:
        print("  git: no .env file tracked — good")
    print("  RESULT: " + ("clean" if r["issues"] == 0 else f"{r['issues']} issue(s) found"))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Key-only .env vs .env.example diff + git-tracked .env warning. Never prints values.")
    parser.add_argument("directory", nargs="?", default=".", help="project directory (default: .)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)
    report, error = check(Path(args.directory))
    if error:
        print(f"envleak_mini: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_text(report)
    return 0 if report["issues"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
