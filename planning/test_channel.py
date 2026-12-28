"""테스트 프로그램 (2026-12-28).

User: 「업데이트를 바로 하기보단 업데이트 서버를 따로 만들어서 거기서 테스트 다 해보고 넘기려고」.
A second, separate install next to the normal one:
  <프로그램 폴더>_테스트/   own data, own login, own locks and page, own desktop icon
  update_config.json  -> the test feed (GitHub prerelease 'test-channel', never 'latest')
  test_channel.json   -> marks the folder; the cloud client then refuses every server write
                         even if a normal build ever runs here (cloud/client.py CLOUD_TEST_CHANNEL)
Test builds (tools/test_channel.py) also turn CLOUD_TEST_CHANNEL on inside the program.
Drawings are downloaded from the server read-only; edits stay in the test folder.
"""

TEST_CHANNEL_TAG='test-channel'
TEST_CHANNEL_FEED='https://github.com/POOH5182/telecom-core-updates/releases/download/test-channel/latest.json'
TEST_CHANNEL_MARK='test_channel.json'
TEST_CHANNEL_SHORTCUT='통신코어도면 (테스트).lnk'
TEST_CHANNEL_SUFFIX='_테스트'


def test_channel_root(root):
    """Where the test program goes: a folder next to the normal program folder."""
    from pathlib import Path
    root=Path(root)
    return root.parent/(root.name+TEST_CHANNEL_SUFFIX)


def test_channel_is_test_home(home):
    from pathlib import Path
    try:return (Path(home)/TEST_CHANNEL_MARK).is_file()
    except (OSError,TypeError,ValueError):return False


def test_channel_install(root,app_folder,python,start=True,runner=None,platform=None,popen=None):
    """Install (or repair) the test program next to the normal one. Never writes into
    the normal program folder and never touches its data. Returns {'ok','message',...}."""
    import json,os,shutil,subprocess,sys,time
    from pathlib import Path
    root=Path(root).resolve();app_folder=Path(app_folder).resolve()
    if test_channel_is_test_home(root):
        return {'ok':False,'error':'지금 켜진 것이 테스트 프로그램이에요. 정식 프로그램에서 눌러 주세요.'}
    launcher=root/'telecom_updater.py'
    if not launcher.is_file():
        return {'ok':False,'error':'프로그램 폴더에 telecom_updater.py 가 없어 설치할 수 없어요. 실행.bat 으로 켠 정식 프로그램에서 눌러 주세요.'}
    names=[n for n in ('telecom_core_app.pyw','version.json') if (app_folder/n).is_file()]
    meta=json.loads((app_folder/'version.json').read_text(encoding='utf-8-sig')) if 'version.json' in names else {}
    workflow_name=f"workflow_v{meta.get('version')}.py"
    if len(names)!=2 or not (app_folder/workflow_name).is_file():
        return {'ok':False,'error':'지금 프로그램 파일을 찾지 못해 설치할 수 없어요.'}
    target=test_channel_root(root)
    if target==root or root in target.parents:
        return {'ok':False,'error':'테스트 폴더 위치가 올바르지 않아요.'}
    fresh=not target.exists()
    target.mkdir(parents=True,exist_ok=True)
    # The mark first: from here on, any program started in this folder is read-only on the server.
    (target/TEST_CHANNEL_MARK).write_text(json.dumps({'normal_root':str(root),'installed':time.strftime('%Y-%m-%d %H:%M:%S'),
        'note':'테스트 프로그램 폴더 · 서버의 진짜 도면은 바꾸지 않아요'},ensure_ascii=False,indent=2),encoding='utf-8')
    shutil.copy2(launcher,target/'telecom_updater.py')
    bat=root/'실행.bat'
    if bat.is_file():shutil.copy2(bat,target/'실행.bat')
    (target/'update_config.json').write_text(json.dumps({'enabled':True,'source':TEST_CHANNEL_FEED},indent=2),encoding='utf-8')
    if not (target/'telecom_core_app.pyw').is_file():
        # A first program to start from; the launcher then takes the newest test version.
        for name in ('telecom_core_app.pyw','version.json',workflow_name):
            shutil.copy2(app_folder/name,target/name)
    start_file,icon=desktop_write_support(target)
    icon_message=''
    if (platform or sys.platform)=='win32':
        pyw=desktop_pythonw(python)
        if pyw is None:icon_message='pythonw.exe 를 찾지 못해 바탕화면 아이콘은 못 만들었어요.'
        else:
            try:
                desktop_links({'TC_MODE':'write','TC_NAME':TEST_CHANNEL_SHORTCUT,'TC_PATHS':TEST_CHANNEL_SHORTCUT,'TC_BAT':'',
                               'TC_TARGET':str(pyw),'TC_ARGS':desktop_shortcut_args(start_file),'TC_DIR':str(target),
                               'TC_ICON':str(icon),'TC_DESC':'통신 코어 도면 테스트 프로그램 · 진짜 도면은 안 바뀌어요'},runner)
                mark=target/'data'/DESKTOP_MARK_FILE;mark.parent.mkdir(parents=True,exist_ok=True)
                mark.write_text(json.dumps({'made':True,'time':time.strftime('%Y-%m-%d %H:%M:%S')}),encoding='utf-8')
            except Exception as error:icon_message='바탕화면 아이콘을 못 만들었어요: '+str(error).splitlines()[0][:120]
    started=False
    if start:
        pyw=desktop_pythonw(python) if os.name=='nt' else None
        env={k:v for k,v in os.environ.items() if not k.startswith('TELECOM_')}
        flags=0
        if os.name=='nt':flags=getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0)|getattr(subprocess,'CREATE_NO_WINDOW',0)
        try:
            (popen or subprocess.Popen)([str(pyw or python),str(start_file)],cwd=str(target),env=env,stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags,close_fds=True)
            started=True
        except OSError as error:icon_message+=(' ' if icon_message else '')+'테스트 프로그램을 바로 켜지 못했어요: '+str(error)[:120]
    message=('테스트 프로그램을 설치했어요.' if fresh else '테스트 프로그램을 다시 준비했어요.')+' 바탕화면 「통신코어도면 (테스트)」 아이콘으로 켜요.'
    if started:message+=' 지금 새 창(탭)으로 켜지는 중이에요. 처음 한 번은 Google 로그인이 필요해요.'
    if icon_message:message+=' '+icon_message
    return {'ok':True,'message':message,'folder':str(target),'started':started,'fresh':fresh}


TEST_CHANNEL_REPO='POOH5182/telecom-core-updates'
TEST_CHANNEL_PROMOTE_PAGE='https://github.com/POOH5182/telecom-core-updates/actions/workflows/promote.yml'


def test_channel_promote_info(fetch=None):
    """「🚀 정식으로 넘기기」: what moves from the test program to the normal one (public GitHub
    data, no key). Returns {'ok','changes':[text],'ahead','page'}; only reads."""
    import json,re,urllib.request
    def get(url):
        if fetch is not None:return fetch(url)
        req=urllib.request.Request(url,headers={'Accept':'application/vnd.github+json','User-Agent':'telecom-core-app'})
        with urllib.request.urlopen(req,timeout=8) as response:return json.loads(response.read().decode('utf-8'))
    base='https://api.github.com/repos/'+TEST_CHANNEL_REPO
    try:
        # branches/… is unambiguous (a release tag is also called test-channel)
        sha=get(base+'/branches/test-channel')['commit']['sha']
        diff=get(base+'/compare/main...'+sha)
    except Exception as error:
        return {'ok':False,'error':'GitHub에서 바뀐 내용을 읽지 못했어요: '+str(error).splitlines()[0][:120]}
    changes=[]
    for item in diff.get('commits') or []:
        first=str(((item.get('commit') or {}).get('message')) or '').splitlines()[0].strip()
        if not first or first.startswith('Merge ') or '[skip ci]' in first:continue
        first=re.sub(r'^V[0-9]+\s*(?:\(([^)]*)\))?\s*:?\s*',lambda m:(m.group(1)+': ') if m.group(1) else '',first).strip()  # YYMMDD.NNv only
        changes.append(first[:200])
    return {'ok':True,'changes':changes,'ahead':int(diff.get('ahead_by') or 0),'behind':int(diff.get('behind_by') or 0),
            'page':TEST_CHANNEL_PROMOTE_PAGE}
