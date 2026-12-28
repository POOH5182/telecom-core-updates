"""Run one shard of the Windows release checks listed in tools/release_checks.txt.

publish.yml starts several Windows machines at once; each runs
``python tools/run_release_checks.py --shard K --of N`` for its share.
Every check still runs exactly once across the shards, and publishing waits
until every shard has passed.

Checks are split by the seconds recorded in release_checks.txt (longest first,
always onto the shard with the least work so far), so each shard finishes at
about the same time. A check without a recorded time counts as DEFAULT_SECONDS.

Each check runs in its own process exactly as it did as a separate workflow
step (same command, same environment). A failing check does not stop the
shard: the rest still run so one run shows every failure, and the shard exits
non-zero at the end.
"""
from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST_FILE = ROOT / 'tools' / 'release_checks.txt'
DEFAULT_SECONDS = 8.0
CHECK_TIMEOUT = 600  # one hung check must not use up the whole job


# The 5-step screen is on in the program (user 2026-12-28). Older checks drive the 3-view page, so they run with it off;
# tools/check_work_stages.py turns it on for itself.
os.environ.setdefault('TELECOM_STAGES5', '0')

def load_checks(path: Path = LIST_FILE) -> list[tuple[str, str, float]]:
    checks = []
    for number, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        parts = [part.strip() for part in line.split('|')]
        if len(parts) < 2 or not parts[0]:
            raise ValueError(f'{path.name}:{number}: expected "command | name | seconds"')
        command, name = parts[0], parts[1]
        seconds = float(parts[2]) if len(parts) > 2 and parts[2] else DEFAULT_SECONDS
        checks.append((command, name, seconds))
    return checks


def split_shards(checks, count: int) -> list[list[tuple[str, str, float]]]:
    """Longest-first greedy split; deterministic for the same list."""
    if count < 1:
        raise ValueError('shard count must be at least 1')
    order = sorted(range(len(checks)), key=lambda i: (-checks[i][2], i))
    shards: list[list[int]] = [[] for _ in range(count)]
    loads = [0.0] * count
    for index in order:
        target = min(range(count), key=lambda k: (loads[k], k))
        shards[target].append(index)
        loads[target] += checks[index][2]
    # Keep the original list order inside a shard (same order as before).
    return [[checks[i] for i in sorted(shard)] for shard in shards]


def _say(text: str) -> None:
    sys.stdout.write(text + '\n')
    sys.stdout.flush()


def run_shard(shard: list[tuple[str, str, float]], label: str) -> int:
    failed = []
    timings = []
    started_all = time.monotonic()
    for position, (command, name, _seconds) in enumerate(shard, 1):
        _say(f'::group::[{label} {position}/{len(shard)}] {name}  ({command})')
        started = time.monotonic()
        try:
            code = subprocess.run([sys.executable, *shlex.split(command)], cwd=ROOT,
                                  timeout=CHECK_TIMEOUT).returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
        spent = time.monotonic() - started
        timings.append((spent, command))
        _say('::endgroup::')
        if code != 0:
            failed.append((command, name, code))
            _say(f'::error::FAILED ({code}) {command} -- {name}')
        else:
            _say(f'PASS {spent:5.1f}s {command}')
    total = time.monotonic() - started_all
    _say(f'{label}: {len(shard) - len(failed)}/{len(shard)} passed in {total:.0f}s')
    _say('slowest: ' + ', '.join(f'{Path(c.split()[0]).stem} {s:.0f}s'
                                 for s, c in sorted(timings, reverse=True)[:5]))
    for command, name, code in failed:
        _say(f'::error::FAILED ({code}) {command} -- {name}')
    return 1 if failed else 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, 'reconfigure'):
        # Check names are Korean; the Windows runner console is not UTF-8.
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--shard', type=int, default=1, help='1-based shard number')
    parser.add_argument('--of', type=int, default=1, help='number of shards')
    parser.add_argument('--list', action='store_true', help='print the split and exit')
    args = parser.parse_args(argv)
    if not 1 <= args.shard <= args.of:
        parser.error('--shard must be between 1 and --of')
    shards = split_shards(load_checks(), args.of)
    if args.list:
        for number, shard in enumerate(shards, 1):
            _say(f'shard {number}: {len(shard)} checks, ~{sum(c[2] for c in shard):.0f}s')
            for command, _name, seconds in shard:
                _say(f'    {seconds:4.0f}s {command}')
        return 0
    return run_shard(shards[args.shard - 1], f'shard {args.shard}/{args.of}')


if __name__ == '__main__':
    raise SystemExit(main())
