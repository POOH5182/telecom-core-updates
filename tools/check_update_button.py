"""V244: 업데이트 from the HTML page, and a newer start replaces an older running one.

- 「⟳ 업데이트 확인」 reads the same latest.json the launcher uses; new -> 「지금 업데이트」
- 지금 업데이트: save, closing record, a waiter that runs telecom_start.pyw after this
  program ends, then quit (no old window)
- take_gui_lock: a running OLDER version (record version lower or missing) is asked
  to quit via its page server, then this start waits and goes on; same version ->
  its page is reopened as before
All PASS/error lines are ASCII."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from check_field_survey import code

App=code['App'];G=App.__init__.__globals__;ROOT=Path(__file__).resolve().parents[1]


class Lock:
    held=True
    def __init__(self,home,name):
        if Lock.held:raise RuntimeError('busy')
    def __enter__(self):return self
    def __exit__(self,*a):return False


class Fake:
    work_view_update=App.work_view_update
    def __init__(self,root):
        self.root=root;self.saved=0;self.quit=0
        self.store=type('S',(),{'conn':type('C',(),{'hold_commit':0})(),'_history_depth':0})()
    def save_current_drawing(self,silent=False):self.saved+=1
    def work_view_quit(self,payload=None):self.quit+=1;return {'ok':True}


def manifest(folder,version):
    zipname=f'telecom_core_update_v{version}.zip'
    (folder/'latest.json').write_text(json.dumps(dict(schema=1,product='telecom-core-python',version=version,launcher_min=1,package=zipname,size=10,sha256='0'*64)))
    return str(folder/'latest.json')


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        shutil.copy(ROOT/'tools'/'telecom_updater.py',self.root/'telecom_updater.py')
        (self.root/'data').mkdir()
        self.env=patch.dict(os.environ,TELECOM_APP_HOME=str(self.root));self.env.start()
        G['_CLOUD_ROOT_HOME']=None
    def tearDown(self):
        self.env.stop();self.temp.cleanup()

    def test_check_and_now(self):
        app=Fake(self.root);mine=G['APP_UPDATE_NUMBER']
        v=app.work_view_update({'action':'check'})['value'];self.assertFalse(v['new']);self.assertIn('주소',v['error'])
        (self.root/'update_config.json').write_text(json.dumps(dict(enabled=True,source=manifest(self.root,mine))))
        v=app.work_view_update({'action':'check'})['value'];self.assertFalse(v['new']);self.assertEqual(v['latest'],mine)
        r=app.work_view_update({'action':'now'});self.assertFalse(r['started']);self.assertEqual(app.quit,0)
        manifest(self.root,mine+1)
        v=app.work_view_update({'action':'check'})['value'];self.assertTrue(v['new']);self.assertEqual(v['latest'],mine+1)
        started=[]
        with patch.object(G['subprocess'],'Popen',lambda args,**kw:started.append((args,kw)) or object()):
            r=app.work_view_update({'action':'now'})
        self.assertTrue(r['started']);self.assertEqual(app.saved,1);self.assertEqual(app.quit,1)
        args,kw=started[0];self.assertEqual(args[1],'-c');self.assertEqual(args[3],str(os.getpid()))
        self.assertTrue(args[4].endswith('telecom_start.pyw') and Path(args[4]).is_file())
        self.assertFalse([k for k in kw['env'] if k.startswith('TELECOM_')],'clean env for the new launcher')
        rec=json.loads((self.root/'data'/'work_view_open.json').read_text());self.assertTrue(rec['closing'])

    def test_waiter_runs_start_after_exit(self):
        start=self.root/'s.py';(self.root/'ran.txt').unlink(missing_ok=True)
        start.write_text("from pathlib import Path\nPath(__file__).with_name('ran.txt').write_text('ok')\n")
        dead=subprocess.Popen([sys.executable,'-c','pass']);dead.wait()
        subprocess.run([sys.executable,'-c',G['WORK_VIEW_UPDATE_WAITER'],str(dead.pid),str(start)],timeout=60,check=True)
        self.assertEqual((self.root/'ran.txt').read_text(),'ok')

    def test_newer_start_retires_older(self):
        take=G['take_gui_lock'];now=[0.0]
        def sleep(t):
            now[0]+=t
            if asked and now[0]>3:Lock.held=False
        clock=lambda:now[0];asked=[];reopened=[]
        rec={'url':'http://127.0.0.1:5/?t=x'}  # an old program (no version)
        Lock.held=True
        with ExitStack() as locks:
            ok=take(locks,Lock,self.root,record=lambda:rec,reopen=lambda u:reopened.append(u) or True,retire=lambda u:asked.append(u) or True,sleep=sleep,clock=clock,mine=244)
        self.assertTrue(ok);self.assertEqual(len(asked),1);self.assertEqual(reopened,[],'old page not reopened while it ends')
        # same version -> reopen its page (unchanged V236 behaviour)
        asked.clear();Lock.held=True;now[0]=0
        rec={'url':'http://127.0.0.1:5/?t=x','version':244}
        with ExitStack() as locks:
            ok=take(locks,Lock,self.root,record=lambda:rec,reopen=lambda u:reopened.append(u) or True,retire=lambda u:asked.append(u) or True,sleep=sleep,clock=clock,mine=244)
        self.assertFalse(ok);self.assertEqual(asked,[]);self.assertEqual(len(reopened),1)
        self.assertTrue(G['work_view_record_older']({'version':243},244));self.assertFalse(G['work_view_record_older']({'version':244},244))

    def test_page_has_button(self):
        html=code['workflow'].WORK_VIEW_TEMPLATE
        for mark in ('id="tabUpd"','function checkUpdate','function updateNow',"api('update',{action:'now'})",'upd-new'):
            self.assertIn(mark,html)

    def test_record_has_version(self):
        G['work_view_open_record']('http://127.0.0.1:9/?t=a')
        rec=json.loads((self.root/'data'/'work_view_open.json').read_text())
        self.assertEqual(rec['version'],G['APP_UPDATE_NUMBER'])


if __name__=='__main__':
    unittest.main()
