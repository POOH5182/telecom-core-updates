"""Publish a complete validated draft, then make it latest. Never clobber a release."""
import hashlib
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from telecom_updater import validate_package

ROOT = Path(__file__).resolve().parents[1]


class GitHubRequestError(RuntimeError):
    def __init__(self, method, status, detail):
        self.status = status
        super().__init__(f'GitHub {method} failed ({status}): {detail}')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GitHub:
    def __init__(self, repository, token):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) or not token:
            raise ValueError('Repository and scoped Actions token are required.')
        self.prefix = 'https://api.github.com/repos/' + repository
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, method, path, data=None, content_type=None):
        url = path if path.startswith('https://') else self.prefix + path
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != 'https' or parsed.hostname not in {'api.github.com', 'uploads.github.com'}:
            raise ValueError('Unexpected GitHub API host.')
        headers = {'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json',
                   'User-Agent': 'Telecom-Core-Release'}
        if data is not None:
            if not isinstance(data, bytes):
                data = json.dumps(data).encode('utf-8')
                content_type = 'application/json'
            headers['Content-Type'] = content_type or 'application/octet-stream'
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=45) as response:
                body = response.read()
                return json.loads(body) if body else None
        except urllib.error.HTTPError as exc:
            if method == 'GET' and exc.code == 404:
                return None
            # Do not emit token-bearing request headers or temporary upload URLs.
            detail = exc.read().decode('utf-8', errors='replace')[:1500]
            raise GitHubRequestError(method, exc.code, detail) from None


def release_number(release):
    match = re.fullmatch(r'v([0-9]+)', (release or {}).get('tag_name', ''))
    return int(match[1]) if match else 0


def matching_assets(release, expected):
    assets = {item['name']: item for item in release.get('assets', [])}
    return all(name in assets and assets[name].get('state') == 'uploaded'
               and assets[name].get('size') == len(data)
               and assets[name].get('digest') == 'sha256:' + hashlib.sha256(data).hexdigest()
               for name, data in expected.items())


def release_title(version, notes):
    """User (2026-12-25): show only the YYMMDD.NNv label, not the old V number."""
    match = re.search(r'^## ([0-9]{6}\.[0-9]{2}v) \(V' + str(version) + r'\)', notes or '', re.M)
    return f'통신 코어 도면 {match[1]}' if match else f'통신 코어 도면 V{version}'


def publish(api, manifest, expected, commit, notes):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('A full source commit SHA is required.')
    version = manifest['version']
    latest = api.request('GET', '/releases/latest')
    if release_number(latest) > version:
        print('A newer version is already published; leaving latest unchanged.')
        return latest
    tag = f'v{version}'
    release = api.request('GET', '/releases/tags/' + tag)
    if release and not release['draft']:
        if not matching_assets(release, expected):
            raise RuntimeError(f'{tag} already exists with different files. Increase the version; do not overwrite it.')
        print(f'{tag} is already published with the same verified assets.')
        return release
    metadata = {'tag_name': tag, 'target_commitish': commit, 'name': release_title(version, notes),
                'body': notes, 'draft': True, 'prerelease': False, 'make_latest': 'false'}
    if release:
        release = api.request('PATCH', '/releases/' + str(release['id']), metadata)
    else:
        release = api.request('POST', '/releases', metadata)
    release_id = release['id']
    upload = release['upload_url'].split('{', 1)[0]
    old = {item['name']: item for item in release.get('assets', [])}
    for name, data in expected.items():
        asset = old.get(name)
        if asset and matching_assets({'assets': [asset]}, {name: data}):
            continue
        if asset:
            # A failed upload can leave a partial asset in our unpublished draft.
            api.request('DELETE', '/releases/assets/' + str(asset['id']))
        api.request('POST', upload + '?name=' + urllib.parse.quote(name, safe=''), data,
                    'application/json' if name.endswith('.json') else 'application/zip')
    verified = api.request('GET', '/releases/' + str(release_id))
    if not verified or not verified['draft'] or not matching_assets(verified, expected):
        raise RuntimeError('Uploaded assets did not verify; release remains a draft.')
    latest = api.request('GET', '/releases/latest')
    if release_number(latest) > version:
        print('A newer version appeared during upload; keeping this release as a draft.')
        return latest
    published = api.request('PATCH', '/releases/' + str(release_id),
                            {'draft': False, 'prerelease': False, 'make_latest': 'true'})
    if not published or published.get('draft') or not matching_assets(published, expected):
        raise RuntimeError('Release publication was not confirmed.')
    print('Published ' + published['html_url'])
    return published


def release_notes_body(text, limit=100000):
    """GitHub release body max 125000 characters (V374 notes passed it): newest whole sections only."""
    if len(text) <= limit:
        return text
    parts = text.split('\n## ')
    body = parts[0]
    for part in parts[1:]:
        if len(body) + len(part) + 4 > limit:
            break
        body += '\n## ' + part
    return body.rstrip() + '\n\n(이전 버전 내용은 저장소의 RELEASE_NOTES.md에 있어요.)\n'


def publish_with_retry(api, manifest, expected, commit, notes, sleep=time.sleep):
    # Reconcile the whole draft after an ambiguous network result. Retrying an
    # upload POST alone can duplicate an asset that GitHub already accepted.
    delays = (5, 15, 30, 45)
    for attempt in range(len(delays) + 1):
        try:
            return publish(api, manifest, expected, commit, notes)
        except (GitHubRequestError, urllib.error.URLError, TimeoutError) as error:
            if isinstance(error, GitHubRequestError) and error.status not in (408, 429, 500, 502, 503, 504):
                raise
            if attempt == len(delays):
                raise
            delay = delays[attempt]
            print(f'Temporary GitHub failure; rechecking verified draft assets in {delay}s ({attempt + 1}/{len(delays)}).', flush=True)
            sleep(delay)


def main():
    directory = ROOT / 'dist'
    manifest_bytes = (directory / 'latest.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    archive = (directory / manifest['package']).read_bytes()
    validate_package(archive, manifest)
    api = GitHub(os.environ['GITHUB_REPOSITORY'], os.environ['GH_TOKEN'])
    release = publish_with_retry(api, manifest, {manifest['package']: archive, 'latest.json': manifest_bytes},
                      os.environ['GITHUB_SHA'], release_notes_body((ROOT / 'RELEASE_NOTES.md').read_text(encoding='utf-8')))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
            output.write(f"배포 확인: [{release['tag_name']}]({release['html_url']})\n")


if __name__ == '__main__':
    main()
