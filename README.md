# Cat Dev free minis — envleak_mini + vps_restore_mini

Two free, single-file Python 3.10+ checkers (stdlib only, no install, no
network) by Lính Chí Cốt, Cat Dev. MIT licensed — see `LICENSE`.
Verify your copy: `python3 smoke_test.py` (synthetic fixtures, exit 0 = ok).

---

# envleak_mini — free mini .env checker

One committed `.env` or one undocumented key can break a deploy — or drain an
API bill. This free mini checker catches the two most common accidents in
seconds. Single file, Python 3.10+ stdlib only, no install, no network.

**It never prints your values.** The parser captures key names only; values
are never stored, logged, or shown.

## Usage

```bash
python3 envleak_mini.py            # check current directory
python3 envleak_mini.py ./my-app   # check another project
python3 envleak_mini.py . --json   # machine-readable, for scripts/CI
```

Exit codes: `0` clean, `1` issues found, `2` cannot run (e.g. no `.env`).

## What it checks

- Keys in `.env` missing from `.env.example` (undocumented — fresh deploys break).
- Keys in `.env.example` missing from `.env` (documented but unset locally).
- Duplicate keys in either file (later value silently wins in most loaders).
- **Git tracks a real `.env` file** (`.env.*` too, examples excluded) — the
  classic `git add .` leak. If this fires: `git rm --cached`, add `.env` to
  `.gitignore`, and **rotate every secret in it** — anything ever committed
  must be treated as leaked, deleting the line is not enough.

Example output is in `sample-output.txt` (synthetic fixture, fake values).

## Honest limits

This mini checks one directory and two files. It does **not**:

- scan your source code for hardcoded AWS/GitHub/Stripe/OpenAI/Slack/Google
  keys, private-key blocks, or JWTs;
- flag browser-shipped secrets (`NEXT_PUBLIC_` / `VITE_` / `REACT_APP_` /
  `EXPO_PUBLIC_` — those ship to every visitor);
- audit `.gitignore` coverage, scan git history, or install a pre-commit hook;
- generate a value-free `.env.example` for you.

## The full kit

**EnvLeak Audit Kit** does all of the above: repo-wide secret scan with
file:line and the fix, `.gitignore` and browser-exposure checks, env-drift
report, `make-example`, a blocking pre-commit hook, and `--json` / Markdown
reports for CI. Still stdlib Python, no network, secrets always masked.
Get it: https://chicotlinh.gumroad.com/l/envleak-audit-kit

---

# vps_restore_mini — free mini VPS restore-drill checker

A backup you have never test-opened is a hope, not a backup. This mini
drill verifies the newest backup is readable **without extracting
anything** — no file is written, overwritten, or deleted. Single file,
Python 3.10+ stdlib only, no install, no network.

## Usage

```bash
python3 vps_restore_mini.py /var/backups          # dir: checks newest archive
python3 vps_restore_mini.py backup-2026.tar.gz    # one .tar[.gz/.bz2/.xz]/.tgz/.zip
python3 vps_restore_mini.py /var/backups --max-age-hours 24 --json
```

Exit codes: `0` drill passed, `1` issues found, `2` cannot run.

## What it checks

- Archive opens and its member list walks cleanly (corrupt/truncated = fail;
  zip members also CRC-checked).
- Contents: file/dir count, uncompressed size, largest member.
- SHA-256 checksum of the archive, to compare against your stored hash.
- **Staleness**: warns if the newest backup is older than `--max-age-hours`
  (default 48) — the classic silently-dead backup cron.
- Empty archives (0 files) and members with absolute/`..` paths that would
  be unsafe to extract blindly.

Example output is in `sample-vps-output.txt` (synthetic fixture).

## Honest limits

Read-only metadata drill only. It does **not** extract to a scratch dir,
restore a database, verify app-level consistency, check off-site copies,
or schedule/alert on its own. A passing drill proves the archive is
readable and fresh — pair it with a real periodic restore for proof the
contents actually bring your service back.

## The full kit

**VPS Backup Drill** goes further: Docker Compose audit, timestamped
backups with SHA-256 manifests, verify, path-traversal-safe restore,
a full backup→verify→restore→compare drill, and retention pruning.
Get it:
https://chicotlinh.gumroad.com/l/vps-backup-drill

— Lính Chí Cốt, Cat Dev
