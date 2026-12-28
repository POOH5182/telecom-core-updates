"""테스트 프로그램 배포 (2026-12-28).

Branch 'test-channel' holds the code being tried. Its release_payload uses the NORMAL version
rules (next integer, YYMMDD.NNv label), so promoting = putting that commit on main.
GitHub Actions (.github/workflows/test-channel.yml) turns the payload into a TEST build:

  build    app/ (materialized) -> dist_test/: version 900000 + run number, label 「🧪테스트 …」,
           CLOUD_TEST_CHANNEL = True (server read-only), same three-file ZIP + latest.json
  publish  uploads to the prerelease 'test-channel' (never marked latest, so the normal
           program, its feed releases/latest/download/latest.json and the KakaoTalk alert
           are untouched)
  verify   downloads the public test feed and checks size + sha256
  promote  (run by Claude when the user says so) checks and pushes test-channel to main;
           the normal 「자동 업데이트 배포」 then runs every release check and publishes.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_release import build_release  # noqa: E402
from telecom_updater import validate_package, version_info  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPO = os.environ.get('GITHUB_REPOSITORY', 'POOH5182/telecom-core-updates')
TAG = 'test-channel'
FEED = f'https://github.com/{REPO}/releases/download/{TAG}/latest.json'
TEST_BASE = 900000


def test_number():
    run = int(os.environ.get('TEST_CHANNEL_RUN') or os.environ.get('GITHUB_RUN_NUMBER') or 0)
    if run <= 0:
        raise SystemExit('TEST_CHANNEL_RUN (or GITHUB_RUN_NUMBER) is required')
    return TEST_BASE + run


def korea_stamp():
    return time.strftime('%y%m%d.%H%M', time.gmtime(time.time() + 9 * 3600))


def transform(source, output, number, stamp=None):
    """Make the test build of the program in `source` (app/). Returns (manifest, label)."""
    source, output = Path(source), Path(output)
    meta = version_info(source)
    normal = meta['version']
    if number <= TEST_BASE or number <= normal:
        raise ValueError('test number must be above 900000 and the normal version')
    app = (source / 'telecom_core_app.pyw').read_text(encoding='utf-8')
    workflow = (source / f'workflow_v{normal}.py').read_text(encoding='utf-8')
    found = re.search(r'^APP_VERSION_LABEL = "([^"]*)"$', app, re.M)
    if not found or f'import workflow_v{normal} as workflow' not in app or f'APP_UPDATE_NUMBER = {normal}' not in app:
        raise ValueError('program version lines not found')
    label = f'🧪테스트 {stamp or korea_stamp()} (정식 {found.group(1)} 기준)'
    app = app.replace(f'import workflow_v{normal} as workflow', f'import workflow_v{number} as workflow', 1)
    app = app.replace(f'APP_UPDATE_NUMBER = {normal}', f'APP_UPDATE_NUMBER = {number}', 1)
    app = app.replace(found.group(0), f'APP_VERSION_LABEL = "{label}"', 1)
    if workflow.count('\nCLOUD_TEST_CHANNEL = False\n') != 1:
        raise ValueError('CLOUD_TEST_CHANNEL switch not found in the workflow file')
    workflow = workflow.replace('\nCLOUD_TEST_CHANNEL = False\n', '\nCLOUD_TEST_CHANNEL = True\n', 1)
    work = output / 'app'
    work.mkdir(parents=True, exist_ok=True)
    for old in work.glob('*'):
        old.unlink()
    (work / 'telecom_core_app.pyw').write_text(app, encoding='utf-8')
    (work / f'workflow_v{number}.py').write_text(workflow, encoding='utf-8')
    (work / 'version.json').write_text(json.dumps(dict(meta, version=number), indent=2) + '\n', encoding='utf-8')
    manifest = build_release(work, output)
    return manifest, label


def api(method, url, token, data=None, content_type='application/json'):
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
               'User-Agent': 'telecom-test-channel', 'X-GitHub-Api-Version': '2022-11-28'}
    body = None
    if data is not None:
        body = data if isinstance(data, bytes) else json.dumps(data).encode('utf-8')
        headers['Content-Type'] = content_type
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as response:
        raw = response.read()
        return json.loads(raw) if raw else None


def release_body(label, notes):
    return ('## ' + label + '\n' + notes.strip() + '\n\n'
            '이 Release는 **테스트 프로그램** 전용이에요 (prerelease). 정식 프로그램은 이 파일을 받지 않아요.\n')


def latest_notes():
    """The newest entry of RELEASE_NOTES.md (what this build adds), shortened."""
    text = (ROOT / 'RELEASE_NOTES.md').read_text(encoding='utf-8')
    parts = re.split(r'(?m)^## ', text)
    return (parts[1].partition('\n')[2] if len(parts) > 1 else '').strip()[:1400]


def publish(folder):
    token = os.environ['GH_TOKEN']
    folder = Path(folder)
    manifest = json.loads((folder / 'latest.json').read_text(encoding='utf-8'))
    label = (folder / 'label.txt').read_text(encoding='utf-8').strip()
    base = f'https://api.github.com/repos/{REPO}/releases'
    try:
        release = api('GET', f'{base}/tags/{TAG}', token)
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        release = api('POST', base, token, {'tag_name': TAG, 'target_commitish': os.environ.get('GITHUB_SHA', 'test-channel'),
                                            'name': '🧪 테스트 프로그램 업데이트', 'body': release_body(label, latest_notes()),
                                            'prerelease': True, 'make_latest': 'false'})
    if not release.get('prerelease'):
        raise SystemExit('test-channel release must stay a prerelease')
    assets = {a['name']: a for a in release.get('assets', [])}
    upload = release['upload_url'].split('{')[0]
    package = manifest['package']
    if package in assets:
        if assets[package]['size'] != manifest['size']:
            raise SystemExit('A different test package with the same name is already published')
    else:
        api('POST', f'{upload}?name={package}', token, (folder / package).read_bytes(), 'application/zip')
    if 'latest.json' in assets:
        api('DELETE', f"{base}/assets/{assets['latest.json']['id']}", token)
    api('POST', f'{upload}?name=latest.json', token, (folder / 'latest.json').read_bytes(), 'application/json')
    api('PATCH', f"{base}/{release['id']}", token, {'body': release_body(label, latest_notes()), 'prerelease': True,
                                                    'make_latest': 'false', 'name': '🧪 테스트 프로그램 업데이트'})
    print(f"Published test build {manifest['version']} ({label}) to the '{TAG}' prerelease.")


def fetch(url, limit):
    req = urllib.request.Request(url, headers={'User-Agent': 'telecom-test-channel', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read(limit + 1)


def verify(folder):
    expected = json.loads((Path(folder) / 'latest.json').read_text(encoding='utf-8'))
    for attempt in range(12):
        try:
            manifest = json.loads(fetch(FEED, 65536))
            if manifest == expected:
                break
        except (urllib.error.URLError, ValueError):
            pass
        time.sleep(10)
    else:
        raise SystemExit('The public test feed does not show the new test build yet')
    payload = fetch(FEED.rsplit('/', 1)[0] + '/' + manifest['package'], 8 * 1024 * 1024)
    validate_package(payload, manifest)
    normal = json.loads(fetch(f'https://github.com/{REPO}/releases/latest/download/latest.json', 65536))
    if normal['version'] >= TEST_BASE:
        raise SystemExit('The NORMAL feed points at a test build!')
    print(f"Test feed OK: {manifest['version']} {manifest['size']} bytes sha256 {manifest['sha256'][:12]}; normal feed still V{normal['version']}.")


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def promote(source='test-channel'):
    """Move a tested branch to the normal program (only when the user says so).
    source = 'test-channel' (everything in the test program) or a fix branch such as 'fix/xyz'
    (only that small fix; it was tried in the test program through tools/payload_merge.py).
    Full refspecs: a release TAG is also called test-channel."""
    if not re.fullmatch(r'[A-Za-z0-9._/-]{1,100}', source) or '..' in source:
        raise SystemExit('Invalid branch name')
    git('fetch', 'origin', '+refs/heads/main:refs/remotes/origin/main', f'+refs/heads/{source}:refs/remotes/origin/{source}')
    main, test = git('rev-parse', 'refs/remotes/origin/main'), git('rev-parse', f'refs/remotes/origin/{source}')
    if main == test:
        raise SystemExit(f'Nothing to move: {source} is the same as main.')
    if subprocess.run(['git', 'merge-base', '--is-ancestor', main, test], cwd=ROOT).returncode != 0:
        raise SystemExit(f'main has commits that {source} lacks: run "python tools/payload_merge.py origin/main" on {source} '
                         'first (re-test), then promote.')
    def payload_version(ref):
        return json.loads(git('show', f'{ref}:release_payload/latest.json'))['version']
    if payload_version(test) <= payload_version(main):
        raise SystemExit(f'{source} payload version must be above main. Bump the version first.')
    git('push', 'origin', f'{test}:refs/heads/main')
    print(f'Moved {source} ({test[:10]}, V{payload_version(test)}) to main. Watch 「자동 업데이트 배포」.')
    if source != 'test-channel':
        print('Then take main back into the test program: on test-channel run "python tools/payload_merge.py origin/main" and push.')
    return test


def main(argv):
    command = argv[1] if len(argv) > 1 else ''
    out = ROOT / 'dist_test'
    if command == 'build':
        manifest, label = transform(ROOT / 'app', out, test_number())
        (out / 'label.txt').write_text(label + '\n', encoding='utf-8')
        print(f"Test build {manifest['version']}: {manifest['package']} {manifest['size']} bytes")
    elif command == 'publish':
        publish(out)
    elif command == 'verify':
        verify(out)
    elif command == 'promote':
        source = argv[argv.index('--from') + 1] if '--from' in argv else 'test-channel'
        promote(source)
    else:
        raise SystemExit('usage: test_channel.py build|publish|verify|promote')


if __name__ == '__main__':
    main(sys.argv)
