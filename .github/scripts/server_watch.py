"""도면 서버 정기 점검 (읽기 전용). 로그인·도면 데이터는 건드리지 않는다.

- /auth/v1/settings 가 답하고, 로그인 없는 도면 요청이 「권한 없음」으로 바로 거절되면 정상.
- 시간초과·연결 실패·5xx 처럼 서버가 제대로 답하지 못하면 30초 간격으로 3번까지 다시 본다.
- 결과를 GITHUB_OUTPUT 의 status=ok|down, detail=... 로 남긴다. down 이면 종료 코드 1.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# 프로그램과 같은 서버 주소·공개 키 (cloud/client.py 는 tkinter 가 필요해서 글만 읽는다)
_SRC = (Path(__file__).resolve().parents[2] / 'cloud' / 'client.py').read_text(encoding='utf-8')
CLOUD_URL = re.search(r"^CLOUD_URL = '([^']+)'", _SRC, re.M).group(1)
CLOUD_KEY = re.search(r"^CLOUD_KEY = '([^']+)'", _SRC, re.M).group(1)


class CloudError(Exception):
    def __init__(self, message, code=''):
        super().__init__(message)
        self.code = code


def cloud_http(path, body=None):
    headers = {'apikey': CLOUD_KEY, 'Accept': 'application/json', 'User-Agent': 'Telecom-Core-Watch'}
    data = None
    if body is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(CLOUD_URL + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            content = response.read(1024 * 1024)
            return json.loads(content) if content else None
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read(4096))
        except (ValueError, OSError):
            detail = {}
        raise CloudError(str(detail.get('message') or e.code), str(detail.get('code') or e.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise CloudError('연결 실패', 'network') from None


def check_once():
    started = time.monotonic()
    settings = cloud_http('/auth/v1/settings')
    if not isinstance(settings, dict) or 'external' not in settings:
        return '로그인 설정 응답이 이상함'
    try:
        cloud_http('/rest/v1/rpc/telecom_call', {'request': {'action': 'list'}})
    except CloudError as error:
        if error.code not in ('42501', '401', 'PGRST301'):
            return f'도면 요청 오류 ({error.code})'
    else:
        return '로그인 없이 도면 목록이 열림 (권한 확인 필요)'
    took = time.monotonic() - started
    if took > 20:
        return f'응답이 너무 느림 ({took:.0f}초)'
    return ''


def main():
    problem = ''
    for attempt in range(3):
        try:
            problem = check_once()
        except CloudError as error:
            problem = f'서버 연결 실패 ({error.code})'
        except Exception as error:  # noqa: BLE001
            problem = f'점검 실패 ({type(error).__name__})'
        if not problem:
            break
        print(f'{attempt + 1}번째 점검: {problem}')
        if attempt < 2:
            time.sleep(30)
    status = 'down' if problem else 'ok'
    print('서버 상태:', '정상' if not problem else problem)
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a', encoding='utf-8') as f:
            f.write(f'status={status}\ndetail={problem}\n')
    return 1 if problem else 0


if __name__ == '__main__':
    sys.exit(main())
