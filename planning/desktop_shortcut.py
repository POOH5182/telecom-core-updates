"""V239: 바탕화면 아이콘 하나로 HTML 작업도면 바로 열기.

User (2026-12-12): 「바탕화면 아이콘 하나로 켜자마자 HTML이 바로 뜨게」.
실행.bat shows a black console while the installed launcher checks for updates,
and the installed launcher (telecom_updater.py) never updates itself. So the
program (which does auto-update) makes, in the program folder:
  telecom_start.pyw   runs the SAME installed launcher (update check, backup,
                      rollback) with pythonw.exe -> no console window
  telecom_core.ico    the icon
and on the desktop the shortcut 「통신코어도면」 -> pythonw.exe telecom_start.pyw.
An existing desktop shortcut to this folder's 실행.bat is changed to the same
target (so there is still one icon). 실행.bat keeps working as before.

desktop_shortcut_plan(state, own, bat, made, force) decides (pure, tested on
Linux); desktop_shortcut_ensure(root, python, force) does it on Windows
(shell link object through ctypes: Unicode-safe, nothing on screen).
"""

DESKTOP_SHORTCUT_NAME='통신코어도면.lnk'
DESKTOP_START_FILE='telecom_start.pyw'
DESKTOP_ICON_FILE='telecom_core.ico'
DESKTOP_MARK_FILE='desktop_shortcut.json'

DESKTOP_START_SOURCE=r"""# 통신 코어 도면 - 바탕화면 아이콘용 시작 파일 (프로그램이 자동으로 만들고 고칩니다)
# pythonw.exe 로 실행되어 검은 창 없이, 실행.bat 과 같은 업데이트 확인을 거쳐 HTML 화면을 엽니다.
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / 'start_output.log'


def log(text):
    try:
        with LOG.open('a', encoding='utf-8') as stream:
            stream.write(time.strftime('%Y-%m-%d %H:%M:%S ') + str(text) + '\n')
    except OSError:
        pass


def tell(text):
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo('통신 코어 도면', text, parent=root)
        root.destroy()
    except Exception:
        pass


def main():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    try:
        if LOG.exists() and LOG.stat().st_size > 512 * 1024:
            LOG.replace(ROOT / 'start_output.previous.log')
    except OSError:
        pass
    try:
        import telecom_updater
    except Exception as exc:
        log('telecom_updater: ' + repr(exc))
        tell('프로그램 폴더에서 telecom_updater.py 를 찾지 못했어요.\n폴더 안의 실행.bat 으로 열어 주세요.')
        return 1
    try:
        return telecom_updater.Launcher(ROOT, report=log).run() or 0
    except Exception as exc:
        log('실행을 완료하지 못했습니다: ' + str(exc))
        if '이미 실행 중' in str(exc):
            tell('프로그램이 열리는 중이거나 이미 켜져 있어요.\n잠시 기다리거나 브라우저에 열린 화면을 찾아 주세요.')
        else:
            tell('프로그램을 열지 못했어요.\n' + str(exc) + '\n\n폴더 안의 실행.bat 으로 열어 보세요.')
        return 1


if __name__ == '__main__':
    sys.exit(main())
"""

DESKTOP_ICON_B64=(
    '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'
    'ULwlYeVGRjRTiPtrdHp6mNdxlOWZhCWasuWveVnbLCwYKEobWM4EmzoMnkEnV9YhWM5GTmVEWYlLbbZHuneIjaeDm8y0hnGuipO3'
    'iPG4leuus7rXaGzRpIj7bLPjiLv8l00TJzsYIj0WIzsXIz0ZLFUcMT8AVao9QDU2SGIhT7cjVMUiV8ogVMYkX+E+Y7ImY+gkYugk'
    'YOU/f/88zL1dcZJNy7tpaG9lfbJmw71rycOFouGEva+rWyqhiySrkiKnkZKulK2vl9LWen7Cdv/Bg//GuYfcwXDkJCPnZmjwdLD/'
    'kD/3xzLuyEgXHz8XLFgAP78SP6QAf38GoDwJsZ8OwKsA//8kJCQkJEggPX4kSNokYN8/a8k8uWtAPlRBUl9Cb9Faebxfg9Rek/hC'
    'wHBI1MVpboZzpZJxra59urqBysiV272pfmW3iKm9ln+4q3ugq8Gk4dbRirTenXPIk7bWnMHarrTXv2/NurLPvv7cyIXRyfPxPz7z'
    'Rkb7S6Dqf4LmnW3yoGfgrYvwss/pyGP7yaPlwsn/0D7t4p0AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFR7SRAAABAHRSTlP+/gD+/v////7+/v7//v8Ejv8FgP//'
    '/wT/BP//iP///wX/////iP///wH//4j//////4gE//////////////9xBf////8C//////8DAhNqq///////////h7QD/4hz////'
    '////////zBH//w3P/////////////////////xMzY9ku/wP//4gqWYL8/ydUzQT//////////////////////////////////yBW'
    'BP8C////AQcH/wdq////////////////////////////////////////////////////////////AAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAurBM3AAABjhJREFUeNqdl4dfE0kUxze7sxPYbBbxyLqwLjEmhhRpCiRBilRBASmCBRFU7L33s5fz7J7lLOed9bze'
    'e++9997+kHuzWcImLBj4fT58mM289903783szFC0TlWpx4ffUcdTq/Q+VKTlTaXjVqq3L2Ai/B052nHXHdVx9Ihmrgd4q+iJHccO'
    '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'
    'awgAf/8bNW8ZWuukS/fcGRlDS1gdO4wfSqrsPZMAAH9kbHkJHUkaPHdocX22x+kcUsYeQ5UaKVEXKEsbPIZQd8x2lNaMqOQdLGjr'
    'rgAkPHEAPz8HnT0zR3LJyudti8sXJ0oKn0FSZYyy2NIhV80yYstFRjRIaK4YKU4CDiEYKEw/P7+InMeM0s/FpR4iV84iWdJKUVx2'
    'h6uJeCiXhCWRpc+luubptJLi2c4eS5YmqFdKs3RtysTRtrMaHTsYKlEQPqMfUrodWs8zODgjWM8hV81OxLrcNTXjyG/jy8ni2+YS'
    'JTYYKEwiWc8iV81XcqxyZyyuZvW2efTndrHnuzLizYbi2bgAAD0kYeZXherWshvOuPDrpXfht9TlwlEXIzwgPoIkYOQ/f/9FW4lk'
    'XS6as+iQyq27h/IWIzwA//8kYeckYOUtva9BbctymeubVCqlakjcR0ncV1ndh4vCmvHrUp7qWaLoaaryi0Xi0ZYXIzwXIzskLkA5'
    'VZIkYuZYVTBHe+tpfq1nvYx5wZqqdFWmjiOyhm2grMDcc3fmh7rxlFTkl8LiqMwYIzsAf38qKlUjX+MlZvElYec5cet9kLiDjqW7'
    'mIXcZGfBp5rXp6jHqe/0gzXunWXly7sbL2IAP78eUL0eUcAkXeMIWxxUAAABAHRSTlP/////EGyr////////BAL//wX/Dv8DA///'
    '////Vf///////wD+/v7//v7+/v7+///7/v///////wH///7/////Aw7///9B//8D/////////////////wP//////xH/AkH/////'
    'EEH/Av//D////0ERz0H///8R//8E/////zD////K////r/9wBP///2qR//////////8R/////xFG/0EU/xas//////8TjjBK////'
    '//////8Ejv///////2z/tAT//////8oBbM3//////////////////4+x//8w//////////////////8uAgbLGEf/////////////'
    '/0EE/0EwuTThQgAAHX9JREFUeNrtnQmcFMW5wNeY+3x5ycv17je9U7PHDNjlwnK73UO3czAHw4izG/YtbB4s2eXBAwLhvkQQDMj1'
    'ENAnGC7x4IqKeOMZr0SNV7yiRhNjYtRoDl/y8qp6Zmequr+e7pnpXpaBz98POWZr6vv393311VfVVTWe01xqzgA4A+AMgDMAzgA4'
    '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'
    'AABJRU5ErkJggg=='
)

# Shortcuts go through the Windows shell link object (IShellLinkW) directly with
# ctypes: full Unicode (Korean folder names on any Windows language), no
# PowerShell/script host, nothing shown on screen.
DESKTOP_CLSID_SHELLLINK='00021401-0000-0000-C000-000000000046'
DESKTOP_IID_SHELLLINKW='000214F9-0000-0000-C000-000000000046'
DESKTOP_IID_PERSISTFILE='0000010B-0000-0000-C000-000000000046'


class DesktopLinks:
    """Read/write .lnk files. values = the TC_* dict (see desktop_shortcut_ensure)."""

    def __init__(self):
        import ctypes
        self.c=ctypes
        self.ole=ctypes.OleDLL('ole32')
        hr=ctypes.windll.ole32.CoInitializeEx(None,2)
        self.owns=hr in (0,1)

    def close(self):
        if self.owns:
            self.c.windll.ole32.CoUninitialize();self.owns=False

    def guid(self,text):
        import uuid
        return (self.c.c_ubyte*16).from_buffer_copy(uuid.UUID(text).bytes_le)

    def method(self,obj,index,*argtypes):
        c=self.c
        table=c.cast(obj,c.POINTER(c.POINTER(c.c_void_p))).contents
        return c.WINFUNCTYPE(c.HRESULT,c.c_void_p,*argtypes)(table[index])

    def release(self,obj):
        c=self.c
        if obj:
            table=c.cast(obj,c.POINTER(c.POINTER(c.c_void_p))).contents
            c.WINFUNCTYPE(c.c_ulong,c.c_void_p)(table[2])(obj)

    def open(self):
        c=self.c
        link=c.c_void_p();persist=c.c_void_p()
        self.ole.CoCreateInstance(c.byref(self.guid(DESKTOP_CLSID_SHELLLINK)),None,1,
                                  c.byref(self.guid(DESKTOP_IID_SHELLLINKW)),c.byref(link))
        try:self.method(link,0,c.c_void_p,c.c_void_p)(link,c.byref(self.guid(DESKTOP_IID_PERSISTFILE)),c.byref(persist))
        except OSError:self.release(link);raise
        return link,persist

    def desktop(self):
        c=self.c
        buf=c.create_unicode_buffer(1024)
        c.OleDLL('shell32').SHGetFolderPathW(None,0x0010,None,0,buf)  # CSIDL_DESKTOPDIRECTORY
        return buf.value

    def load(self,path):
        """(target, arguments) of a .lnk."""
        c=self.c;link,persist=self.open()
        try:
            self.method(persist,5,c.c_wchar_p,c.c_ulong)(persist,str(path),0)
            target=c.create_unicode_buffer(2048);args=c.create_unicode_buffer(4096)
            self.method(link,3,c.c_wchar_p,c.c_int,c.c_void_p,c.c_ulong)(link,target,2048,None,0)
            self.method(link,10,c.c_wchar_p,c.c_int)(link,args,4096)
            return target.value,args.value
        finally:self.release(persist);self.release(link)

    def save(self,path,target,args,folder,icon,desc):
        c=self.c;link,persist=self.open()
        try:
            self.method(link,20,c.c_wchar_p)(link,str(target))
            self.method(link,11,c.c_wchar_p)(link,str(args or ''))
            self.method(link,9,c.c_wchar_p)(link,str(folder or ''))
            if desc:self.method(link,7,c.c_wchar_p)(link,str(desc))
            if icon:self.method(link,17,c.c_wchar_p,c.c_int)(link,str(icon),0)
            self.method(link,15,c.c_int)(link,1)
            self.method(persist,6,c.c_wchar_p,c.c_int)(persist,str(path),1)
        finally:self.release(persist);self.release(link)

    def __call__(self,values):
        import os
        desk=self.desktop();own=os.path.join(desk,values['TC_NAME'])
        r={'desktop':desk,'own':own,'exists':False,'target':'','args':'','bats':[],'written':[]}
        if os.path.isfile(own):
            r['exists']=True
            try:r['target'],r['args']=self.load(own)
            except OSError:pass
        if values.get('TC_MODE')=='write':
            for p in str(values.get('TC_PATHS') or '').split('\n'):
                if not p:continue
                if not os.path.isabs(p):p=os.path.join(desk,p)
                self.save(p,values.get('TC_TARGET'),values.get('TC_ARGS'),values.get('TC_DIR'),values.get('TC_ICON'),values.get('TC_DESC'))
                r['written'].append(p)
        else:
            bat=values.get('TC_BAT') or ''
            try:names=sorted(os.listdir(desk))
            except OSError:names=[]
            for name in names:
                if not name.lower().endswith('.lnk'):continue
                p=os.path.join(desk,name)
                try:target,_=self.load(p)
                except OSError:continue
                if target and bat and desktop_same_path(target,bat):r['bats'].append(p)
        return r


def desktop_same_path(a,b):
    """Same file? Also when one side is a short 8.3 name (C:\\Users\\ABCDEF~1)."""
    import os
    def norm(value):
        value=str(value or '').strip().strip('"')
        if not value:return ''
        try:value=os.path.realpath(value)
        except (OSError,ValueError):pass
        return os.path.normcase(os.path.normpath(value))
    try:
        x,y=norm(a),norm(b)
        return bool(x) and x==y
    except Exception:return False


def desktop_shortcut_args(start):
    return '"'+str(start)+'"'


def desktop_shortcut_plan(state,own_start,target,made=False,force=False,start_exists=None):
    """Which shortcut files to (re)write. state = what the desktop has:
    {own, exists, target, args, bats}. Returns (paths, reason).
    - our icon missing: make it, unless it was made before and the user removed
      it (force = the HTML button makes it again). A 실행.bat shortcut of this
      folder is changed instead of adding a second icon.
    - our icon there: fix it when it points to this folder's start file with a
      different python, or to a start file that no longer exists (folder moved);
      leave it when it belongs to another program folder that still exists."""
    import os
    start_exists=start_exists or os.path.exists
    bats=[p for p in (state.get('bats') or []) if not desktop_same_path(p,state.get('own',''))]
    wanted=desktop_shortcut_args(own_start)
    if not state.get('exists'):
        if bats:return bats,'bat'
        if made and not force:return [],'removed'
        return [state.get('own')],'new'
    old=str(state.get('args') or '').strip().strip('"')
    ours=desktop_same_path(old,own_start)
    if ours:
        if desktop_same_path(state.get('target',''),target) and not force:return bats,('bat' if bats else 'ok')
        return [state.get('own')]+bats,'fix'
    if force or not old or not start_exists(old):return [state.get('own')]+bats,'moved'
    return bats,('bat' if bats else 'other')


def desktop_write_support(root):
    """Write telecom_start.pyw and the icon into the program folder (only when
    different). Returns (start, icon)."""
    import base64
    from pathlib import Path
    root=Path(root);start=root/DESKTOP_START_FILE;icon=root/DESKTOP_ICON_FILE
    want=DESKTOP_START_SOURCE.encode('utf-8')
    if not start.is_file() or start.read_bytes()!=want:
        temp=start.with_name(start.name+'.tmp');temp.write_bytes(want);temp.replace(start)
    data=base64.b64decode(''.join(DESKTOP_ICON_B64))
    if not icon.is_file() or icon.read_bytes()!=data:
        temp=icon.with_name(icon.name+'.tmp');temp.write_bytes(data);temp.replace(icon)
    return start,icon


def desktop_pythonw(python):
    from pathlib import Path
    exe=Path(python)
    candidate=exe if exe.name.lower()=='pythonw.exe' else exe.with_name('pythonw.exe')
    return candidate if candidate.is_file() else None


def desktop_links(values,runner=None):
    """Run one read/write on the desktop (runner = test double)."""
    if runner is not None:return runner(dict(values))
    links=DesktopLinks()
    try:return links(values)
    finally:links.close()


def desktop_shortcut_ensure(root,python,force=False,runner=None,platform=None):
    """Make/fix the desktop icon. Returns {'ok', 'reason', 'written', 'message'}."""
    import json,os,sys,time
    from pathlib import Path
    if (platform or sys.platform)!='win32':
        return {'ok':False,'reason':'platform','written':[],'message':'바탕화면 아이콘은 Windows에서만 만들 수 있어요.'}
    root=Path(root)
    if not (root/'telecom_updater.py').is_file():
        return {'ok':False,'reason':'no_launcher','written':[],'message':'프로그램 폴더에 telecom_updater.py 가 없어 아이콘을 만들 수 없어요.'}
    pyw=desktop_pythonw(python)
    if pyw is None:
        return {'ok':False,'reason':'no_pythonw','written':[],'message':'pythonw.exe 를 찾지 못해 아이콘을 만들 수 없어요.'}
    start,icon=desktop_write_support(root)
    mark=root/'data'/DESKTOP_MARK_FILE
    try:made=bool(json.loads(mark.read_text(encoding='utf-8')).get('made'))
    except (OSError,ValueError,AttributeError):made=False
    # 테스트 프로그램 folder (test_channel.json): its own icon name, never the normal 「통신코어도면」 icon.
    test=(root/'test_channel.json').is_file()
    base={'TC_NAME':'통신코어도면 (테스트).lnk' if test else DESKTOP_SHORTCUT_NAME,'TC_BAT':'' if test else str(root/'실행.bat'),'TC_TARGET':str(pyw),
          'TC_ARGS':desktop_shortcut_args(start),'TC_DIR':str(root),'TC_ICON':str(icon),
          'TC_DESC':'통신 코어 도면 · HTML 작업도면 바로 열기 (업데이트 확인 포함)'}
    state=desktop_links(dict(base,TC_MODE='read'),runner)
    paths,reason=desktop_shortcut_plan(state,start,pyw,made,force)
    written=[]
    if paths:
        written=desktop_links(dict(base,TC_MODE='write',TC_PATHS='\n'.join(paths)),runner).get('written') or []
        try:
            mark.parent.mkdir(parents=True,exist_ok=True)
            mark.write_text(json.dumps({'made':True,'time':time.strftime('%Y-%m-%d %H:%M:%S'),'written':written},ensure_ascii=False),encoding='utf-8')
        except OSError:pass
    if reason=='bat':message='바탕화면의 실행.bat 바로가기를 검은 창 없이 바로 열리는 아이콘으로 바꿨어요.'
    elif reason in ('new','fix','moved'):message='바탕화면에 「통신코어도면」 아이콘을 만들었어요. 이 아이콘을 누르면 바로 HTML 화면이 열려요.'
    elif reason=='ok':message='바탕화면 「통신코어도면」 아이콘이 이미 준비되어 있어요.'
    elif reason=='other':message='바탕화면 「통신코어도면」 아이콘이 다른 프로그램 폴더를 가리키고 있어 그대로 두었어요.'
    else:message='바탕화면 아이콘을 지우셔서 다시 만들지 않았어요.'
    return {'ok':True,'reason':reason,'written':written,'message':message}


DESKTOP_SHORTCUT_DELAY=6


def desktop_shortcut_background(root,python,log=None,delay=None):
    """Start once per program start; never blocks or breaks the start. Waits a
    few seconds first so the HTML page opens first and a start that fails right
    away does nothing."""
    import threading,time,traceback
    from pathlib import Path
    def work():
        time.sleep(DESKTOP_SHORTCUT_DELAY if delay is None else delay)
        try:result=desktop_shortcut_ensure(root,python)
        except Exception:result={'ok':False,'reason':'error','message':traceback.format_exc()[-800:]}
        try:
            path=Path(log or Path(root)/'data'/'desktop_shortcut.log');path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('a',encoding='utf-8') as stream:stream.write(time.strftime('%Y-%m-%d %H:%M:%S ')+str(result.get('reason'))+' '+str(result.get('message'))+'\n')
        except OSError:pass
    thread=threading.Thread(target=work,name='desktop-shortcut',daemon=True);thread.start()
    return thread
