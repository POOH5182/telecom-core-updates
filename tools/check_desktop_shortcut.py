"""V239: one desktop icon opens the HTML screen right away (no console, no old window).

User (2026-12-12): 「바탕화면 아이콘 하나로 켜자마자 HTML이 바로 뜨게」.
- The program writes telecom_start.pyw + telecom_core.ico into its folder and a
  desktop shortcut 「통신코어도면」 -> pythonw.exe telecom_start.pyw. That file runs
  the SAME installed launcher (update check/backup/rollback), only without a
  console. An existing desktop shortcut to this folder's 실행.bat is changed
  instead of adding a second icon. A removed icon is not made again unless the
  HTML 「🖥 바탕화면 아이콘」 button asks.
- The old program window is see-through from its first moment until the HTML
  page takes over (it used to show for 1-2 s); the login window hides at once.
Windows part: real shortcuts on the desktop and a real start through the
shortcut target with pythonw (no console anywhere, GUI owns its lock).
All PASS/error lines are ASCII (Windows console)."""
import ast
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / 'app' / 'version.json').read_text())['version']
sys.path.insert(0, str(ROOT / 'app'))
wf = __import__(f'workflow_v{VERSION}')


def fail(text):
    print('::error::' + text)
    sys.exit(1)


def check(cond, text):
    if not cond:
        fail(text)


def plan_cases():
    own = r'C:\Users\u\Desktop\통신코어도면.lnk'
    start = r'C:\prog\telecom_start.pyw'
    pyw = r'C:\py\pythonw.exe'
    plan = wf.desktop_shortcut_plan
    gone = lambda p: False
    there = lambda p: True
    base = {'own': own, 'exists': False, 'target': '', 'args': '', 'bats': []}
    check(plan(base, start, pyw) == ([own], 'new'), 'first start must make the icon')
    check(plan(base, start, pyw, made=True) == ([], 'removed'), 'removed icon must not come back by itself')
    check(plan(base, start, pyw, made=True, force=True) == ([own], 'new'), 'button must make it again')
    bat = r'C:\Users\u\Desktop\실행.bat - 바로 가기.lnk'
    check(plan(dict(base, bats=[bat]), start, pyw) == ([bat], 'bat'), 'bat shortcut must be changed instead of a 2nd icon')
    mine = dict(base, exists=True, target=pyw, args='"' + start + '"')
    check(plan(mine, start, pyw, made=True) == ([], 'ok'), 'correct icon must stay')
    check(plan(dict(mine, target=r'C:\old\pythonw.exe'), start, pyw) == ([own], 'fix'), 'python moved -> fix')
    other = dict(mine, args='"D:\\other\\telecom_start.pyw"')
    check(plan(other, start, pyw, start_exists=there) == ([], 'other'), 'icon of another live folder must stay')
    check(plan(other, start, pyw, start_exists=gone) == ([own], 'moved'), 'icon of a moved folder must be fixed')
    check(plan(dict(other, bats=[bat]), start, pyw, start_exists=there) == ([bat], 'bat'), 'bat shortcut of this folder still changed')
    print('PASS desktop icon plan: first start makes it, bat shortcut converted, removed icon respected, moved folder fixed, other folder left')


def support_files():
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        start, icon = wf.desktop_write_support(home)
        check(start.name == 'telecom_start.pyw' and icon.name == 'telecom_core.ico', 'support file names')
        source = start.read_text(encoding='utf-8')
        compile(source, str(start), 'exec')
        tree = ast.parse(source)
        names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        check('Launcher' in names, 'start file must run the installed launcher')
        data = icon.read_bytes()
        check(data[:4] == b'\x00\x00\x01\x00' and int.from_bytes(data[4:6], 'little') >= 4, 'icon must be a multi-size .ico')
        stamp = start.stat().st_mtime_ns
        time.sleep(0.02)
        wf.desktop_write_support(home)
        check(start.stat().st_mtime_ns == stamp, 'unchanged start file must not be rewritten')
        # The start file runs the launcher and reports launcher errors without a console.
        shutil.copy(ROOT / 'tools' / 'telecom_updater.py', home / 'telecom_updater.py')
        (home / 'telecom_updater.py').write_text(
            (home / 'telecom_updater.py').read_text(encoding='utf-8') +
            "\nclass Launcher:\n    def __init__(self, root, report=print):\n        report('fake start ' + str(root))\n    def run(self):\n        (ROOT / 'ran.txt').write_text('ok')\n        return 0\n",
            encoding='utf-8')
        env = os.environ.copy()
        env['PYTHONUTF8'] = '1'
        done = subprocess.run([sys.executable, str(start)], cwd=tempfile.gettempdir(), env=env, capture_output=True, timeout=60)
        check(done.returncode == 0 and (home / 'ran.txt').is_file(), 'start file did not run the launcher: ' + repr(done.stderr[-300:]))
        check('fake start' in (home / 'start_output.log').read_text(encoding='utf-8'), 'launcher messages must go to start_output.log')
    print('PASS telecom_start.pyw + telecom_core.ico written once, start file runs the installed launcher from any folder, messages logged')


def ensure_with_fake_shell():
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        r = wf.desktop_shortcut_ensure(home, sys.executable, platform='win32')
        check(not r['ok'] and r['reason'] == 'no_launcher', 'no launcher -> no icon')
        (home / 'telecom_updater.py').write_text('# launcher\n')
        py = home / 'py'
        py.mkdir()
        (py / 'python.exe').write_text('')
        r = wf.desktop_shortcut_ensure(home, py / 'python.exe', platform='win32')
        check(not r['ok'] and r['reason'] == 'no_pythonw', 'no pythonw -> no icon')
        (py / 'pythonw.exe').write_text('')
        desk = {'lnk': {}}
        calls = []

        def runner(cmd, env=None, **kw):
            check(cmd[0] == 'powershell.exe' and '-EncodedCommand' in cmd, 'PowerShell call shape')
            script = base64.b64decode(cmd[cmd.index('-EncodedCommand') + 1]).decode('utf-16-le')
            check('WScript.Shell' in script and 'GetFolderPath' in script, 'script uses the real desktop folder')
            calls.append(env['TC_MODE'])
            own = 'D:\\Desk\\' + env['TC_NAME']
            out = {'desktop': 'D:\\Desk', 'own': own, 'exists': own in desk['lnk'], 'target': '', 'args': '', 'bats': [], 'written': []}
            if own in desk['lnk']:
                out['target'], out['args'] = desk['lnk'][own]
            if env['TC_MODE'] == 'write':
                for p in env['TC_PATHS'].split('\n'):
                    desk['lnk'][p] = (env['TC_TARGET'], env['TC_ARGS'])
                    out['written'].append(p)
            text = base64.b64encode(json.dumps(out).encode('utf-8'))
            return SimpleNamespace(returncode=0, stdout=b'noise\r\n' + text + b'\r\n', stderr=b'')

        r = wf.desktop_shortcut_ensure(home, py / 'python.exe', runner=runner, platform='win32')
        check(r['ok'] and r['reason'] == 'new' and calls == ['read', 'write'], 'first ensure must write: ' + repr(r))
        target, args = desk['lnk']['D:\\Desk\\통신코어도면.lnk']
        check(target == str(py / 'pythonw.exe') and args == '"' + str(home / 'telecom_start.pyw') + '"', 'shortcut target/args')
        check(json.loads((home / 'data' / 'desktop_shortcut.json').read_text(encoding='utf-8'))['made'], 'made mark saved')
        r = wf.desktop_shortcut_ensure(home, py / 'python.exe', runner=runner, platform='win32')
        check(r['reason'] == 'ok' and calls[-1] == 'read', 'second ensure must not rewrite')
        desk['lnk'].clear()
        r = wf.desktop_shortcut_ensure(home, py / 'python.exe', runner=runner, platform='win32')
        check(r['reason'] == 'removed' and not desk['lnk'], 'removed icon came back')
        r = wf.desktop_shortcut_ensure(home, py / 'python.exe', force=True, runner=runner, platform='win32')
        check(r['reason'] == 'new' and desk['lnk'], 'button did not make the icon again')
        r = wf.desktop_shortcut_ensure(home, py / 'python.exe')
        if sys.platform != 'win32':
            check(not r['ok'] and r['reason'] == 'platform', 'non-Windows must refuse politely')
    print('PASS ensure: PowerShell read/write (base64 JSON answer), mark saved, no rewrite when correct, removed respected, button forces')


def app_wiring():
    app = (ROOT / 'app' / 'telecom_core_app.pyw').read_text(encoding='utf-8')
    client = (ROOT / 'cloud' / 'client.py').read_text(encoding='utf-8')
    views = (ROOT / 'planning' / 'work_views.py').read_text(encoding='utf-8')
    check("workflow.desktop_shortcut_background(app_dir(),sys.executable)" in app, 'start must ensure the icon')
    check("'desktop_icon':self.work_view_desktop_icon" in app, 'page route desktop_icon')
    check("if self._work_view_html_start:self.work_view_veil()" in app, 'start window must be veiled')
    check(app.count('self.work_view_unveil()') >= 3, 'every show/hide path must unveil')
    check('self.hide_for_web()\n                self.after(300, self.hide_for_web)' in client, 'login window must hide at once')
    check('id="tabIcon"' in views and "api('desktop_icon'" in views, 'HTML button')
    # The veil really works on a Tk window and is undone by hide/show.
    try:
        import tkinter as tk
        root = tk.Tk()
    except Exception as exc:
        print('SKIP Tk veil part (no display): ' + type(exc).__name__)
        print('PASS app wiring: start ensures icon, page button route, veiled start window, login hides at once')
        return
    try:
        import runpy
        code = runpy.run_path(str(ROOT / 'app' / 'telecom_core_app.pyw'), run_name='desktop_check')
        App = code['App']
        holder = SimpleNamespace()
        for name in ('work_view_veil', 'work_view_unveil', 'work_view_veil_timeout', 'work_view_unhide_app', 'work_view_desktop_icon'):
            bound = getattr(App, name).__get__(root)
            setattr(holder, name, bound)
            setattr(root, name, bound)
        # X11 without a compositor ignores -alpha; Windows (the gate) checks the real value.
        win = sys.platform == 'win32'
        alpha = lambda: float(root.attributes('-alpha'))
        veiled = lambda: bool(root.__dict__.get('_work_view_veiled'))
        check(holder.work_view_veil() and veiled() and (not win or alpha() == 0.0), 'veil did not make the window see-through')
        root.withdraw()
        holder.work_view_veil_timeout()
        check(veiled() and (not win or alpha() == 0.0), 'withdrawn window keeps the veil until shown')
        holder.work_view_unhide_app()
        check(not veiled() and alpha() == 1.0 and root.state() != 'withdrawn', 'unhide must unveil')
        holder.work_view_veil()
        holder.work_view_veil_timeout()
        check(not veiled() and alpha() == 1.0, 'timeout must unveil a shown window')
        answer = holder.work_view_desktop_icon({})
        if sys.platform != 'win32':
            check(answer.get('ok') is False and answer.get('error'), 'button answer off Windows')
    finally:
        root.destroy()
    print('PASS app wiring: start ensures icon, page button route, veiled start window undone by hide/show/timeout, login hides at once')


def windows_real():
    if sys.platform != 'win32':
        print('Windows desktop shortcut part runs on Windows only.')
        return
    sys.path.insert(0, str(ROOT / 'tools'))
    import check_desktop_launch as gate
    from telecom_updater import InstanceLock, UpdateError
    made = []
    with tempfile.TemporaryDirectory(prefix='telecom icon ') as temp:
        home = Path(temp)
        pid = None
        try:
            shutil.copy(ROOT / 'tools' / 'telecom_updater.py', home / 'telecom_updater.py')
            gate.write_program(home, VERSION)
            (home / 'data').mkdir()
            (home / 'update_config.json').write_text(json.dumps(dict(enabled=False, source='')))
            (home / '실행.bat').write_text('@echo off\r\n', encoding='ascii')
            env = dict(TC_NAME=wf.DESKTOP_SHORTCUT_NAME, TC_BAT=str(home / '실행.bat'))
            state = wf.desktop_powershell(dict(env, TC_MODE='read'))
            desktop = Path(state['desktop'])
            own = desktop / wf.DESKTOP_SHORTCUT_NAME
            if own.exists():
                own.unlink()
            batlink = desktop / '실행.bat - 바로 가기 (test).lnk'
            made += [own, batlink]
            wf.desktop_powershell(dict(env, TC_MODE='write', TC_PATHS=str(batlink), TC_TARGET=str(home / '실행.bat'),
                                       TC_ARGS='', TC_DIR=str(home), TC_ICON=str(home / '실행.bat'), TC_DESC='test'))
            pyw = Path(sys.executable).with_name('pythonw.exe')
            r = wf.desktop_shortcut_ensure(home, sys.executable)
            check(r['ok'] and r['reason'] == 'bat' and not own.exists(), 'bat shortcut was not converted: ' + repr(r))
            state = wf.desktop_powershell(dict(env, TC_MODE='read'))
            check(not state['bats'], 'bat shortcut still points to the bat')
            batlink.unlink()
            (home / 'data' / wf.DESKTOP_MARK_FILE).unlink()
            r = wf.desktop_shortcut_ensure(home, sys.executable)
            check(r['reason'] == 'new' and own.exists(), 'icon not made: ' + repr(r))
            state = wf.desktop_powershell(dict(env, TC_MODE='read'))
            check(wf.desktop_same_path(state['target'], pyw), 'icon target is not pythonw: ' + repr(state['target']))
            check(wf.desktop_same_path(state['args'], home / 'telecom_start.pyw'), 'icon args: ' + repr(state['args']))
            check(wf.desktop_shortcut_ensure(home, sys.executable)['reason'] == 'ok', 'correct icon rewritten')
            own.unlink()
            check(wf.desktop_shortcut_ensure(home, sys.executable)['reason'] == 'removed' and not own.exists(), 'removed icon came back')
            check(wf.desktop_shortcut_ensure(home, sys.executable, force=True)['reason'] == 'new' and own.exists(), 'force failed')
            print('PASS Windows real desktop: bat shortcut converted, icon -> pythonw telecom_start.pyw, kept, removed respected, button remakes')
            # Start exactly like the icon does: pythonw telecom_start.pyw.
            run_env = os.environ.copy()
            for key in ('TELECOM_APP_HOME', 'TELECOM_LAUNCHED', 'TELECOM_GUI_DETACHED', 'TELECOM_READY_PATH', 'TELECOM_READY_TOKEN'):
                run_env.pop(key, None)
            starter = subprocess.Popen([str(pyw), str(home / 'telecom_start.pyw')], cwd=str(desktop), env=run_env)
            check(starter.wait(timeout=60) == 0, 'start through the icon target failed: ' +
                  ((home / 'start_output.log').read_text(encoding='utf-8', errors='replace') if (home / 'start_output.log').exists() else ''))
            gui = gate.until(lambda: (v if (v := gate.read(home / 'gui.json')).get('mapped') else None))
            pid = gui['pid']
            boot = gate.read(home / 'bootstrap.json')
            check(gui['console'] == 0 and boot.get('console') == 0, 'a console window was created: ' + repr((boot, gui)))
            check(gate.alive(pid), 'GUI ended')
            with InstanceLock(home):
                pass
            try:
                with InstanceLock(home, 'telecom_gui.lock'):
                    pass
            except UpdateError:
                pass
            else:
                fail('GUI started from the icon does not hold its lock')
            check('V' in (home / 'start_output.log').read_text(encoding='utf-8', errors='replace'), 'launcher report not logged')
            (home / 'close.gui').touch()
            gate.until(lambda: not gate.alive(pid))
            pid = None
            print('PASS Windows icon start: pythonw telecom_start.pyw ran the installed launcher, no console at any step, GUI owns its lock, launcher exited')
        finally:
            (home / 'close.gui').touch()
            pid = pid or gate.read(home / 'gui.json').get('pid')
            if pid:
                try:
                    gate.until(lambda: not gate.alive(pid), 3)
                except AssertionError:
                    subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
            for p in made:
                try:
                    p.unlink()
                except OSError:
                    pass


if __name__ == '__main__':
    plan_cases()
    support_files()
    ensure_with_fake_shell()
    app_wiring()
    windows_real()
