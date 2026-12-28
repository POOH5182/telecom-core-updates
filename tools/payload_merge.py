"""Merge another branch into the current one, including the program inside release_payload/.

The program (telecom_core_app.pyw and the hand-written top of workflow_v<N>.py) lives only in the
base64 transport files, so a plain `git merge` conflicts there whenever both sides released.
This tool merges them like text (3-way, git merge-file), gives the result a NEW version number
(max of both sides + 1, label YYMMDD.NNv for today in Korea) and rebuilds release_payload/.

  python tools/payload_merge.py origin/main            # e.g. on test-channel: take in main
  python tools/payload_merge.py origin/fix/some-fix    # put a small fix into the test program

Planning/cloud sources, notes and checks merge as normal files (.gitattributes: union for the
notes, AGENTS.md and release_checks.txt). If the program text itself conflicts, the tool stops,
undoes the merge and prints where; fix by hand then.
"""
import base64
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_MARKERS = ['\n\n# BEGIN TELECOM CLOUD CLIENT\n', '\n\n# BEGIN TELECOM AFTER PLANNER\n', '\n\n# BEGIN TELECOM FIELD SURVEY\n',
                  '\n\n# BEGIN TELECOM CONNECTION ROUTES\n', '\n\n# BEGIN TELECOM COMPLETION\n', '\n\n# BEGIN TELECOM TABLE SORT\n']
VERSION_LINES = (r'^import workflow_v[0-9]+ as workflow$', r'^APP_UPDATE_NUMBER = [0-9]+$', r'^APP_VERSION_LABEL = "[^"]*"$')
PLACEHOLDERS = ('import workflow_vXXX as workflow', 'APP_UPDATE_NUMBER = XXX', 'APP_VERSION_LABEL = "XXX"')


def git(*args, check=True):
    result = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if check and result.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{result.stdout}{result.stderr}")
    return result


def show(ref, path):
    return subprocess.run(['git', 'show', f'{ref}:{path}'], cwd=ROOT, capture_output=True, check=True).stdout


def program_at(ref):
    """(version, label, pyw text, workflow top text) of the program in ref's release_payload."""
    parts = json.loads(show(ref, 'release_payload/parts.json'))
    data = base64.b64decode(''.join(show(ref, f'release_payload/{name}').decode('ascii') for name in parts))
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        meta = json.loads(z.read('version.json'))
        version = meta['version']
        pyw = z.read('telecom_core_app.pyw').decode('utf-8')
        top = z.read(f'workflow_v{version}.py').decode('utf-8')
    for marker in BUNDLE_MARKERS:
        top = top.split(marker)[0]
    label = re.search(r'^APP_VERSION_LABEL = "([^"]*)"$', pyw, re.M).group(1)
    return version, label, pyw, top, meta


def neutral(text):
    for pattern, holder in zip(VERSION_LINES, PLACEHOLDERS):
        text = re.sub(pattern, holder, text, count=1, flags=re.M)
    return text


def merge_text(base, ours, theirs, name):
    with tempfile.TemporaryDirectory() as folder:
        files = []
        for tag, text in (('ours', ours), ('base', base), ('theirs', theirs)):
            path = Path(folder) / f'{tag}_{name}'
            path.write_text(text, encoding='utf-8', newline='\n')
            files.append(str(path))
        result = subprocess.run(['git', 'merge-file', '-p', '-L', 'ours', '-L', 'base', '-L', 'theirs', *files],
                                capture_output=True, text=True, encoding='utf-8')
        if result.returncode < 0 or result.returncode > 127:
            raise SystemExit('git merge-file failed for ' + name)
        return result.stdout, result.returncode


def next_label(labels, now=None):
    day = time.strftime('%y%m%d', time.gmtime((now or time.time()) + 9 * 3600))
    used = [int(m.group(1)) for m in (re.fullmatch(day + r'\.([0-9]{2})v', x or '') for x in labels) if m]
    return f'{day}.{max(used, default=0) + 1:02d}v'


def merge(their_ref):
    if git('status', '--porcelain').stdout.strip():
        raise SystemExit('Commit or stash your changes first.')
    base_ref = git('merge-base', 'HEAD', their_ref).stdout.strip()
    b, o, t = program_at(base_ref), program_at('HEAD'), program_at(their_ref)
    merged_pyw, c1 = merge_text(neutral(b[2]), neutral(o[2]), neutral(t[2]), 'telecom_core_app.pyw')
    merged_top, c2 = merge_text(b[3], o[3], t[3], 'workflow_top.py')
    if c1 or c2:
        print('::error::The program text conflicts (' + ', '.join(n for n, c in (('telecom_core_app.pyw', c1), ('workflow top', c2)) if c)
              + '). Nothing was changed. Merge by hand.')
        for line in (merged_pyw if c1 else merged_top).splitlines():
            if line.startswith(('<<<<<<<', '>>>>>>>')):
                print('   ', line)
        return 1
    version = max(o[0], t[0]) + 1
    label = next_label([o[1], t[1]] + ([program_at('origin/main')[1]] if git('rev-parse', '--verify', '-q', 'origin/main', check=False).returncode == 0 else []))
    merged_pyw = (merged_pyw.replace(PLACEHOLDERS[0], f'import workflow_v{version} as workflow', 1)
                  .replace(PLACEHOLDERS[1], f'APP_UPDATE_NUMBER = {version}', 1)
                  .replace(PLACEHOLDERS[2], f'APP_VERSION_LABEL = "{label}"', 1))
    result = git('merge', '--no-commit', '--no-ff', their_ref, check=False)
    unmerged = [p for p in git('diff', '--name-only', '--diff-filter=U').stdout.split() if p]
    other = [p for p in unmerged if not p.startswith('release_payload/')]
    if other:
        git('merge', '--abort', check=False)
        print('::error::Files besides the program conflict: ' + ', '.join(other) + '. Nothing was changed. Merge by hand.')
        return 1
    if unmerged:
        git('checkout', '--ours', '--', *unmerged)
    app = ROOT / 'app'
    app.mkdir(exist_ok=True)
    for old in app.glob('workflow_v*.py'):
        old.unlink()
    (app / 'telecom_core_app.pyw').write_text(merged_pyw, encoding='utf-8', newline='\n')
    (app / f'workflow_v{version}.py').write_text(merged_top, encoding='utf-8', newline='\n')
    (app / 'version.json').write_text(json.dumps(dict(o[4], version=version), indent=2) + '\n', encoding='utf-8')
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_release.py'), '--prepare'], cwd=ROOT, check=True)
    git('add', '-A', 'release_payload')
    git('add', '-u')
    if [p for p in git('diff', '--name-only', '--diff-filter=U').stdout.split() if p]:
        raise SystemExit('Conflicts remain; check git status.')
    git('commit', '-q', '-m', f'Merge {their_ref} (program merged as V{version} {label})')
    print(f'Merged {their_ref}: program V{o[0]} + V{t[0]} -> V{version} ({label}). Push when checks look fine.')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(merge(sys.argv[1]))
