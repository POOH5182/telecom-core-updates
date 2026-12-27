"""배포가 끝나면 카카오톡 1번 계정 -> 2번 계정으로 알림을 보낸다.

모드
  connect : 1번·2번 계정의 인가 코드로 토큰을 받아 GitHub Secrets에 저장하고 시험 메시지를 보낸다.
  refresh : 리프레시 토큰을 갱신해 만료되지 않게 한다(주 1회).
  notify  : 최신 Release 내용을 카톡으로 보낸다(배포 성공 후).

비밀값은 모두 GitHub Secrets에서 환경변수로만 받는다. 로그에는 절대 출력하지 않는다.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "POOH5182/telecom-core-updates")
REDIRECT_URI = "http://localhost:5000"
KAUTH = "https://kauth.kakao.com/oauth/token"
KAPI = "https://kapi.kakao.com"


def mask(value):
    if value:
        print(f"::add-mask::{value}", flush=True)


def fail(msg):
    print(f"::error::{msg}", flush=True)
    sys.exit(1)


def http(url, data=None, token=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body)
    req.add_header("Content-Type", "application/x-www-form-urlencoded;charset=utf-8")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as err:
            detail = err.read().decode(errors="replace")
            # 카카오 오류 본문에는 토큰이 들어 있지 않다.
            fail(f"카카오 요청 실패 {err.code} ({url.split('?')[0]}): {detail[:300]}")
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            # 카카오가 일부 해외 서버 IP를 막으면 접속이 시간 초과된다. 잠시 뒤 다시 시도.
            last = err
            print(f"카카오 접속 재시도 {attempt + 1}/4: {err}", flush=True)
            time.sleep(5)
    fail(f"카카오 서버 접속 실패 ({url.split('?')[0]}): {last}")


def env(name, required=True):
    value = os.environ.get(name, "").strip()
    if required and not value:
        fail(f"GitHub Secret '{name}' 이(가) 비어 있어요.")
    mask(value)
    return value


def set_secret(name, value):
    """GitHub Secret 저장 (SECRETS_WRITE_TOKEN 필요)."""
    if not os.environ.get("GH_TOKEN"):
        fail("GitHub Secret 'SECRETS_WRITE_TOKEN' 이(가) 비어 있어요.")
    subprocess.run(["gh", "secret", "set", name, "--repo", REPO],
                   input=value.encode(), check=True, stdout=subprocess.DEVNULL)
    print(f"저장함: {name}")


def code_from(raw):
    raw = raw.strip()
    m = re.search(r"[?&]code=([^&#\s]+)", raw)
    return urllib.parse.unquote(m.group(1)) if m else raw


def exchange(code):
    tok = http(KAUTH, {
        "grant_type": "authorization_code",
        "client_id": env("KAKAO_REST_KEY"),
        "client_secret": env("KAKAO_CLIENT_SECRET"),
        "redirect_uri": REDIRECT_URI,
        "code": code,
    })
    mask(tok.get("access_token"))
    mask(tok.get("refresh_token"))
    return tok


def refresh_access():
    tok = http(KAUTH, {
        "grant_type": "refresh_token",
        "client_id": env("KAKAO_REST_KEY"),
        "client_secret": env("KAKAO_CLIENT_SECRET"),
        "refresh_token": env("KAKAO_REFRESH_TOKEN"),
    })
    mask(tok.get("access_token"))
    new_refresh = tok.get("refresh_token")
    if new_refresh:
        mask(new_refresh)
        set_secret("KAKAO_REFRESH_TOKEN", new_refresh)
        print("리프레시 토큰을 새것으로 바꿨어요.")
    return tok["access_token"]


def send(access, uuid, text, url, button="바뀐 내용 보기"):
    template = {
        "object_type": "text",
        "text": text[:200],
        "link": {"web_url": url, "mobile_web_url": url},
        "button_title": button,
    }
    res = http(f"{KAPI}/v1/api/talk/friends/message/default/send", {
        "receiver_uuids": json.dumps([uuid]),
        "template_object": json.dumps(template, ensure_ascii=False),
    }, token=access)
    if not res.get("successful_receiver_uuids"):
        fail(f"카톡 보내기 실패: {res}")
    print("카톡 보냄.")


def connect():
    code1 = code_from(os.environ.get("CODE1", ""))
    code2 = code_from(os.environ.get("CODE2", ""))
    mask(code1)
    mask(code2)
    if not code1 or not code2:
        fail("1번·2번 인가 코드를 둘 다 넣어 주세요.")
    tok1 = exchange(code1)
    tok2 = exchange(code2)
    me1 = http(f"{KAPI}/v2/user/me", token=tok1["access_token"])
    me2 = http(f"{KAPI}/v2/user/me", token=tok2["access_token"])
    if me1.get("id") == me2.get("id"):
        fail("1번과 2번이 같은 계정이에요. 2번 코드는 2번 계정으로 로그인해서 받아 주세요.")
    friends = http(f"{KAPI}/v1/api/talk/friends?limit=100", token=tok1["access_token"])
    elements = friends.get("elements", [])
    target = [f for f in elements if f.get("id") == me2.get("id")]
    if not target:
        fail("1번 계정 친구 목록에 2번이 안 보여요. 카톡 친구인지, 숨김·차단이 아닌지, "
             "2번이 동의 화면에서 '친구 목록'에 동의했는지 확인해 주세요.")
    uuid = target[0]["uuid"]
    mask(uuid)
    set_secret("KAKAO_REFRESH_TOKEN", tok1["refresh_token"])
    set_secret("KAKAO_FRIEND_UUID", uuid)
    send(tok1["access_token"], uuid,
         "통신코어도면 알림 연결 완료!\n이제 새 버전 배포가 끝나면 여기로 알려 드릴게요.",
         f"https://github.com/{REPO}/releases/latest")


def latest_release():
    # 로그인 없이 부르면 GitHub 러너끼리 나눠 쓰는 한도(시간당 60회)에 걸려 403이 난다.
    # 작업 전용 GITHUB_TOKEN으로 불러 한도를 따로 쓴다.
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest")
    req.add_header("Accept", "application/vnd.github+json")
    token = os.environ.get("GITHUB_API_TOKEN", "").strip()
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            last = err
            print(f"GitHub 최신 버전 읽기 재시도 {attempt + 1}/4: {err}", flush=True)
            time.sleep(15)
    fail(f"GitHub 최신 버전을 못 읽었어요: {last}")


def summarize(body, limit=200):
    lines = body.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else ""
    # 사용자 지시(2026-12-25): 옛 번호 (V450) 는 빼고 261225.07v 형식만 보여 준다.
    title = re.sub(r"\s*\(V\d+\)", "", title).strip()
    points = []
    for line in lines[1:]:
        if line.startswith("## "):
            break  # 다음 버전 시작
        if line.startswith("- "):
            text = re.sub(r"\*\*|`|「|」", "", line[2:]).strip()
            text = re.split(r"(?<=[.요다])\s", text)[0]  # 첫 문장만
            points.append("• " + text)
    return title, points


def notify():
    rel = latest_release()
    tag = rel.get("tag_name", "")
    if tag and tag == os.environ.get("KAKAO_LAST_TAG", "").strip():
        print(f"{tag}은(는) 이미 알렸어요. 건너뜀.")
        return
    title, points = summarize(rel.get("body") or "")
    text = f"✅ 업데이트 완료 {title or re.sub(r'\s*V\d+$', '', rel.get('name', tag))}"
    for p in points:
        if len(text) + 1 + len(p) > 195:
            text += "\n…"
            break
        text += "\n" + p
    access = refresh_access()
    send(access, env("KAKAO_FRIEND_UUID"), text, rel.get("html_url") or
         f"https://github.com/{REPO}/releases/latest")
    if tag and os.environ.get("GH_TOKEN"):
        set_secret("KAKAO_LAST_TAG", tag)


def message():
    """배포와 상관없이 같은 받는 사람(2번)에게 짧은 안내 글을 보낸다."""
    text = os.environ.get("MSG_TEXT", "").strip().replace("\\n", "\n")
    if not text:
        fail("보낼 글(text)이 비어 있어요.")
    url = os.environ.get("MSG_URL", "").strip() or f"https://github.com/{REPO}/releases/latest"
    if not url.startswith("https://"):
        fail("버튼 주소는 https:// 로 시작해야 해요.")
    access = refresh_access()
    send(access, env("KAKAO_FRIEND_UUID"), text, url, "열어 보기")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "connect":
        connect()
    elif mode == "refresh":
        refresh_access()
    elif mode == "notify":
        notify()
    elif mode == "message":
        message()
    else:
        fail("모드: connect | refresh | notify | message")
