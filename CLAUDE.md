# Claude 작업 지침 (telecom-core-updates)

이 저장소는 사용자(오렌지, GitHub `POOH5182`)의 Windows 통신 코어 도면 프로그램과
자동 업데이트 배포 파이프라인이다. **항상 `AGENTS.md`를 처음부터 끝까지 읽고 함께 따른다.**
AGENTS.md의 버전별 규칙(V48~최신)은 이 파일보다 구체적이며, 충돌하면 사용자의 최신 지시를 우선한다.
사용자는 코딩 초보이므로 답변은 한국어로, 짧고 쉽게 한다.

## 작업 시작 전

1. 원격 `main`과 최신 Release(`gh release list`, `releases/latest/download/latest.json`)를
   확인해 현재 최신 버전을 기준으로 작업한다. (2026-10-06 기준 최신: V125)
2. 최신 원격 소스를 반영(`git fetch origin main` 후 fast-forward)한 다음 수정한다.
   로컬에 아직 게시하지 않은 작업(커밋 안 된 변경, push 안 된 커밋, 수정된 `app/`)이 있으면
   덮어쓰거나 버리지 말고 먼저 내용을 확인한 뒤 원격 변경과 합친다.
3. 배포(push) 직전에도 원격 main과 최신 Release를 다시 확인한다. 다른 곳에서 같은 번호나 더 높은
   버전이 배포되었으면 그 위에 합치고 버전 번호를 다시 올려 충돌을 피한다.
4. 처음 내려받은 상태에서 `app/`이 없으면 `python tools/materialize_release.py`로 준비한다.
   이미 수정 중인 `app/`이나 소스가 있으면 materialize를 다시 실행해 덮어쓰지 않는다.

## 사용자 승인 범위 (상시)

- 기능 수정·오류 수정 요청은 분석에서 멈추지 말고 구현 → 검증 → GitHub 게시 → 자동업데이트 배포까지 끝낸다.
- 공개 저장소 `POOH5182/telecom-core-updates`에 요청 기능의 소스, 검사 코드, 업데이트 파일을
  게시하는 것은 상시 승인되어 있다(2026-10-06 재확인). 같은 범위는 다시 묻지 않는다.
- 도구 자체의 권한 제한으로 막히면 무엇이 막혔는지 정확히 설명한다.
- 별도 설치파일·다운로드용 ZIP은 사용자가 요청할 때만 만든다.

## 테스트 프로그램 먼저 (사용자 지시 2026-12-28)

- 모든 업데이트는 먼저 **`test-channel` 브랜치**에 올린다 (main에 바로 push하지 않음). 기준은 `origin/test-channel`.
  버전 규칙은 아래와 같다(main·test-channel 중 큰 번호 +1). push하면 「테스트 프로그램 배포」가 같은 검사를 돌리고
  테스트용 번호(900000+)·「🧪테스트」 라벨로 바꿔 prerelease `test-channel`에만 올린다. 정식 Release·카톡은 그대로.
- 테스트 프로그램 사용자에게 "테스트 프로그램에 올렸어요 (정식은 아직)"라고 보고한다. 확인은 Actions 성공 +
  `https://github.com/POOH5182/telecom-core-updates/releases/download/test-channel/latest.json` 다운로드.
- **정식으로 넘기기는 사용자가 말하거나 누를 때만**: `python tools/test_channel.py promote`
  (main이 test-channel에 다 들어 있어야 함. 아니면 먼저 origin/main을 test-channel에 합치고 다시 테스트).
  그 뒤 아래 「검증과 완료 보고」대로 정식 배포를 확인한다.
- main에 다른 커밋이 생기면 test-channel에 합친다 (release_payload 충돌 시 양쪽 app을 materialize해 pyw 변경을 다시 적용 →
  버전 올림 → `--prepare`).
- **작은 수정만 따로** (5단계 같은 큰 작업이 테스트 중일 때): `origin/main`에서 `fix/<이름>` 브랜치를 만들어 고치고
  (버전 = main·test-channel 중 큰 번호 +1) push → test-channel에서 `python tools/payload_merge.py origin/fix/<이름>` → push
  (테스트 프로그램에서 확인). 사용자가 그 수정만 넘기라고 하면 `python tools/test_channel.py promote --from fix/<이름>`,
  그 뒤 test-channel에서 `python tools/payload_merge.py origin/main` → push.
- `payload_merge.py`는 release_payload 안 프로그램을 3-way로 합치고 새 버전 번호(+1)·라벨로 다시 만든다. 프로그램 글이 겹치면
  아무것도 안 바꾸고 멈춘다. 주의: Release 태그도 이름이 test-channel이라 git 명령엔 `refs/heads/test-channel`을 쓴다.
- 사용자 단추: 테스트 프로그램 주황 줄 「🚀 정식으로 넘기기」(관리자만) → 바뀌는 것 목록·재확인 → GitHub 「정식으로 넘기기」
  (promote.yml) 페이지에서 사용자가 Run workflow → test-channel을 main으로 옮기고 정식 배포 시작. 열쇠는 어디에도 저장하지 않는다.
- 테스트 프로그램은 서버를 읽기만 한다(cloud_http 차단, `tools/check_test_channel.py`). 이 보호를 약하게 만들지 않는다.

## 수정·배포 방식

- 원본 소스를 수정한다: `cloud/client.py`, `planning/*.py`, 그리고 `app/telecom_core_app.pyw`.
  `app/workflow_v<N>.py` 뒤에 붙는 planning/cloud 사본은 직접 고치지 않는다.
- 새 버전마다 정수 버전을 올리고 다음을 일치시킨다:
  `app/version.json`, `app/workflow_v<N>.py` 파일명, `telecom_core_app.pyw`의 `import workflow_v<N>`,
  `APP_UPDATE_NUMBER`(=N)와 화면 버전 `APP_VERSION_LABEL`(YYMMDD.NNv 예: 261122.08v — 한국 날짜 + 그날 몇 번째, 다음 날 01부터 — 사용자 지시 2026-11-21, 형식 변경 2026-11-22). 새 planning 모듈은 `tools/build_release.py`에 번들 순서를 추가한다.
- 수정 후 `python tools/build_release.py --prepare`로 `release_payload/`를 다시 만든다.
  (prepare 전 materialize 재실행 금지)
- 업데이트 ZIP은 3개 파일만: `telecom_core_app.pyw`, `workflow_v<N>.py`, `version.json`.
  `launcher_min`은 호환되는 한 1 유지. 설치된 실행기(`tools/telecom_updater.py`)와 `실행.bat` 호환을 깨지 않는다.
- 이미 배포된 버전의 파일을 덮어쓰지 않고 항상 새 버전으로 배포한다.
- `RELEASE_NOTES.md` 맨 위에 새 버전 설명(한국어)을 추가하고, `AGENTS.md` 맨 위에 새 버전 규칙을 기록한다.
- 변경 기능용 검사(`tools/check_*.py`)를 추가·갱신하고 `tools/release_checks.txt` 맨 아래에 한 줄(`명령 | 이름 | 초`)로 넣는다.
  (2026-12-23부터 publish.yml은 이 목록을 Windows 8대로 나눠 동시에 돌린다. publish.yml에 검사 단계를 직접 넣지 않는다.)
- 소스·payload·노트·검사를 한 커밋으로 `main`에 push하면 Actions(Windows)가 검증 후 Release를 게시한다.

## 검증과 완료 보고

- 이 클라우드 환경은 Linux라 Windows GUI 검사는 GitHub Actions(windows-latest)에서 실행된다.
  로컬에서는 가능한 비GUI 검사와 `python -m unittest discover -s tools -p "test_*.py"`를 먼저 돌린다.
- 완료 전 확인: Actions 최종 성공(`gh run list/view`), Release의 ZIP과 `latest.json`,
  sha256·크기 일치, 공개 주소
  `https://github.com/POOH5182/telecom-core-updates/releases/latest/download/latest.json`에서 실제 다운로드.
- 확인 전에는 "배포 완료"라고 말하지 않는다.
- 완료 보고는 버전, 변경 내용, 사용자가 눌러야 할 메뉴만 간단히.

## 서버·데이터 (Supabase)

- 로그인·사용자 승인·도면 동기화 서버는 Supabase 프로젝트 `fbjluujeorqhzihwmkii`
  (`cloud/client.py`의 `CLOUD_URL`과 일치 확인됨). 스키마는 `cloud/schema.sql`.
- 서버 수정이 필요하면 사용자 계정으로 Supabase 접근을 설정해 기존 프로젝트를 이어서 쓴다.
- Google 로그인, 관리자 승인, 사용자별 도면 접근 권한(소유자 검사)을 유지한다.
- 실제 도면, SQLite 데이터, 개인정보, 계정 토큰, 비밀번호, 서버 비밀키(service_role 등),
  관리자 이메일은 공개 저장소에 절대 올리지 않는다.
- 도면 데이터 손실 방지: 기존 백업, 충돌 사본, outbox, 삭제 보관(tombstone/cloud_deleted) 방식을 유지한다.
