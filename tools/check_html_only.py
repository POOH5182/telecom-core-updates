"""V364 (user: 기존 프로그램은 아예 삭제해줘): only the HTML screen is left.

- The work page and the 도면 고르기 page have no 「기존 프로그램」 tab / 「기존 화면」
  button, and the page server has no show_app route.
- The login page has no 「로그인 창 보기」 button.
- The 「시작할 때 HTML 작업도면 열기」 on/off is gone: start always opens HTML.
- The old window is never made visible: work_view_show_app / unhide only map it
  see-through (alpha 0) to carry question windows, and the 30 s veil timeout
  no longer shows it.
All PASS/error lines are ASCII (Windows console)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
failed = []


def check(ok, message):
    if not ok:
        failed.append(message)
        print('::error::' + message)


app = (ROOT / 'app' / 'telecom_core_app.pyw').read_text(encoding='utf-8')
views = (ROOT / 'planning' / 'work_views.py').read_text(encoding='utf-8')
picker = (ROOT / 'planning' / 'drawing_picker.py').read_text(encoding='utf-8')
login = (ROOT / 'planning' / 'login_view.py').read_text(encoding='utf-8')
old = '\uae30\uc874 \ud504\ub85c\uadf8\ub7a8'  # 기존 프로그램
old_screen = '\uae30\uc874 \ud654\uba74'  # 기존 화면

for name, text in (('work page', views), ('picker page', picker), ('login page', login)):
    check('id="tabApp"' not in text and 'id="showApp"' not in text and "'show_app'" not in text, name + ' still has the old program button')
    check(old not in text and old_screen not in text, name + ' still mentions the old program')
check('id="showTk"' not in login, 'login page still has the old login window button')
check("'show_app':" not in app, 'page server still routes show_app')
start = app.split('def work_view_start_enabled(self):', 1)[1].split('\n    def ', 1)[0]
check(re.search(r'\n\s+return True\s*$', start) is not None, 'start must always open HTML')
check("add_checkbutton(label='\uc2dc\uc791\ud560 \ub54c HTML" not in app, 'start on/off menu item still there')
timeout = app.split('def work_view_veil_timeout(self):', 1)[1].split('\n    def ', 1)[0]
check('unveil' not in timeout, 'veil timeout must not show the old window')
veil = app.split('def work_view_veil(self):', 1)[1].split('\n    def ', 1)[0]
check('veil_timeout' not in veil, 'veil must not schedule showing the old window')
unhide = app.split('def work_view_unhide_app(self):', 1)[1].split('\n    def ', 1)[0]
check('work_view_veil()' in unhide and 'unveil' not in unhide, 'unhide must keep the window see-through')
show = app.split('def work_view_show_app(self,payload=None):', 1)[1].split('\n    def ', 1)[0]
check('work_view_unhide_app()' in show and 'unveil' not in show and 'topmost' not in show, 'show_app must not bring the old screen up')
watch = app.split('def work_view_watch_hidden(self):', 1)[1].split('\n    def ', 1)[0]
check('work_view_hide_app()' in watch, 'window must hide again after question windows close')
fail = app.split('def auto_open_work_view(self):', 1)[1].split('\n    def ', 1)[0]
check('work_view_unhide_app' not in fail and 'on_close' in fail, 'HTML start failure must not fall back to the old screen')

if failed:
    sys.exit(1)
print('PASS V364 HTML only: no old program tab/button/route, start always HTML, old window never shown')
