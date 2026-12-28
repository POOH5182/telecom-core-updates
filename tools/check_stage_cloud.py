"""5단계 ①·② (stage1/stage2.sqlite3) on the server (fake server, production controller).
- 저장·불러오기(다른 PC)·복사·삭제 보관(drawing.zip)·공유(같은 payload) 모두 ①②가 같이 가요.
- zip 파일 이름은 예전 그대로 (CLOUD_FILES): ①②는 before.sqlite3 안의 표(cloud_stage_files)로 실려 가요.
- ①②가 열려 있을 때 저장하면 working = ③ (예전 프로그램은 ③을 열어요), ①은 지금 고친 그대로 실려 가요.
- 예전 정식 프로그램(이 기능 없음)이 받아서 ③을 고치고 다시 저장해도 ①②가 안 없어져요.
- 테스트 프로그램은 서버에 저장하지 않아요 (가짜 서버 rows 그대로).
Fake drawings only. Prints stay ASCII (Windows console)."""
import base64
import copy
import io
import os
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import smoke_cloud_windows as smoke

cloud,ns=smoke.cloud,smoke.ns


def node_names(path):
    c=sqlite3.connect(path)
    try:return sorted(r[0] for r in c.execute('SELECT name FROM nodes'))
    finally:c.close()


def has_table(path):
    c=sqlite3.connect(path)
    try:return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name=?",(cloud.CLOUD_STAGE_TABLE,)).fetchone())
    finally:c.close()


def stage_file(path,name,pair='gis'):
    s=ns['Store'](path)
    try:s.add_node(name,0,0);s.conn.commit()
    finally:s.close()
    c=sqlite3.connect(path)
    try:
        if pair=='gis':c.execute("INSERT OR REPLACE INTO meta VALUES('stage_pair','gis')")
        c.commit()
    finally:c.close()


def zip_files(data,folder):
    folder.mkdir(parents=True,exist_ok=True);names=[]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():(folder/n).write_bytes(z.read(n));names.append(n)
    return sorted(names)


class StageCloudTests(unittest.TestCase):
    def setUp(self):
        smoke.HEADLESS=True
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.env=patch.dict(os.environ,{});self.env.start()
        self.info=patch.object(cloud.messagebox,'showinfo');self.info.start()
        self.warning=patch.object(cloud.messagebox,'showwarning');self.warning.start()
        self.server=smoke.Server();self.app,self.c=smoke.make_app(self.root/'pc-one',self.server)
        self.key=smoke.new_drawing(self.app,self.c,'synthetic drawing')
        s=self.app.store;s.add_node('field-3',0,0);s.conn.commit()
        s.backup_to(self.app.scenario_path('before'))
        s.add_node('after-4',100,0);s.backup_to(self.app.scenario_path('after'))
        stage_file(self.app.scenario_path('stage1'),'gis-1');stage_file(self.app.scenario_path('stage2'),'temp-2')

    def tearDown(self):
        for c in getattr(self,'extra',[]):
            if not c.closing:c.finish_close()
        if not self.c.closing:self.c.finish_close()
        self.warning.stop();self.info.stop();self.env.stop();self.temp.cleanup()

    def payload(self,key=None):
        return base64.b64decode(self.server.rows[key or self.key]['payload'])

    def second_pc(self,name='pc-two'):
        app,c=smoke.make_app(self.root/name,self.server);self.extra=getattr(self,'extra',[])+[c]
        return app,c

    def test_save_keeps_old_file_names_and_carries_1_2(self):
        self.c.sync_now();smoke.pump(self.app,self.c)
        data=self.payload();names=zip_files(data,self.root/'z')
        self.assertTrue(set(names)<=cloud.CLOUD_FILES,names)                     # older programs accept it
        self.assertNotIn('stage1.sqlite3',names)
        self.assertTrue(has_table(self.root/'z'/'before.sqlite3'))
        self.assertFalse(has_table(self.root/'z'/'working.sqlite3'))
        self.assertEqual(sorted(cloud.cloud_unpack(data)),names)
        # local files stay clean (no carrier table in the PC's own files)
        self.assertFalse(has_table(self.app.scenario_path('before')))
        print('PASS save: zip names unchanged, 1 and 2 ride inside before.sqlite3')

    def test_other_pc_copy_and_deleted_archive_get_1_2(self):
        self.c.sync_now();smoke.pump(self.app,self.c)
        app2,c2=self.second_pc();c2.open_drawing(self.server.rows[self.key]);smoke.pump(app2,c2)
        folder=app2.scenario_folder()
        self.assertEqual(node_names(folder/'stage1.sqlite3'),['gis-1']);self.assertEqual(node_names(folder/'stage2.sqlite3'),['temp-2'])
        self.assertFalse(has_table(folder/'before.sqlite3'))
        # copy (복사본) carries them too
        before=set(self.c.index['docs'])
        with patch.object(cloud.simpledialog,'askstring',return_value='copy'):self.c.copy_drawing(self.server.rows[self.key])
        smoke.pump(self.app,self.c);new=(set(self.c.index['docs'])-before).pop()
        nf=self.c.home/'scenarios'/self.c.entry(new)['stem']
        self.assertEqual(node_names(nf/'stage1.sqlite3'),['gis-1']);self.assertEqual(node_names(nf/'stage2.sqlite3'),['temp-2'])
        names=zip_files(self.payload(new),self.root/'zc');self.assertTrue(has_table(self.root/'zc'/'before.sqlite3'))
        # deleted drawings keep a drawing.zip with 1 and 2 inside
        data=cloud.cloud_bundle(self.app.store,self.app.scenario_folder());zip_files(data,self.root/'zd')
        c=sqlite3.connect(self.root/'zd'/'before.sqlite3')
        try:got=sorted(r[0] for r in c.execute('SELECT name FROM '+cloud.CLOUD_STAGE_TABLE))
        finally:c.close()
        self.assertEqual(got,['stage1','stage2'])
        print('PASS other PC download, copy and the delete archive all get 1 and 2 back')

    def test_open_1_2_sends_3_as_working_and_live_1(self):
        s=self.app.store
        src=sqlite3.connect(self.app.scenario_path('stage1'))
        try:src.backup(s.conn)
        finally:src.close()
        s.add_node('gis-1-live-edit',50,0);s.conn.commit()
        self.c.sync_now();smoke.pump(self.app,self.c)
        zip_files(self.payload(),self.root/'z')
        self.assertEqual(node_names(self.root/'z'/'working.sqlite3'),['field-3'])     # older program opens 3
        app2,c2=self.second_pc();c2.open_drawing(self.server.rows[self.key]);smoke.pump(app2,c2)
        self.assertEqual(node_names(app2.scenario_folder()/'stage1.sqlite3'),['gis-1','gis-1-live-edit'])
        self.assertEqual(node_names(app2.store.path),['field-3'])
        print('PASS while 1/2 are open: server working = 3, 1 travels with the latest edit')

    def test_older_program_round_trip_keeps_1_2(self):
        self.c.sync_now();smoke.pump(self.app,self.c)
        data=self.payload()
        # older normal program: same client minus the stage carrier (no pack / unpack, old CLOUD_FILES)
        old_files={'working.sqlite3','gis.sqlite3','before.sqlite3','after.sqlite3'}
        with patch.object(cloud,'cloud_stage_pack',lambda *a,**k:False),patch.object(cloud,'cloud_stage_unpack',lambda *a,**k:[]),patch.object(cloud,'CLOUD_FILES',old_files):
            app3,c3=self.second_pc('old-pc');c3.open_drawing(self.server.rows[self.key]);smoke.pump(app3,c3)
            folder=app3.scenario_folder()
            self.assertFalse((folder/'stage1.sqlite3').exists());self.assertTrue(has_table(folder/'before.sqlite3'))
            # the old program opens 3 (before), edits it, saves the snapshot back, syncs
            st=app3.store;src=sqlite3.connect(folder/'before.sqlite3')
            try:src.backup(st.conn)
            finally:src.close()
            st.add_node('old-pc-edit',300,0);st.conn.commit();st.backup_to(folder/'before.sqlite3')
            st.add_node('old-after',400,0);st.backup_to(folder/'after.sqlite3')
            c3.sync_now();smoke.pump(app3,c3)
        self.assertEqual(self.server.rows[self.key]['revision'],3)
        app4,c4=self.second_pc('new-pc');c4.open_drawing(self.server.rows[self.key]);smoke.pump(app4,c4)
        f4=app4.scenario_folder()
        self.assertEqual(node_names(f4/'stage1.sqlite3'),['gis-1']);self.assertEqual(node_names(f4/'stage2.sqlite3'),['temp-2'])
        self.assertIn('old-pc-edit',node_names(f4/'before.sqlite3'))
        print('PASS an older normal program opens, edits and saves the drawing; 1 and 2 survive')

    def test_test_program_never_writes(self):
        rows=copy.deepcopy(self.server.rows)
        calls=[]
        real=self.server.call
        def spy(action,**request):calls.append(action);return real(action,**request)
        self.server.call=spy
        with patch.object(cloud,'CLOUD_TEST_CHANNEL',True):
            for action in ('save','delete','lock','share'):
                with self.assertRaises(cloud.CloudError) as e:cloud.cloud_http('/rest/v1/rpc/telecom_call',{'request':{'action':action,'id':'x'}},'token')
                self.assertEqual(e.exception.code,'test_readonly')
            self.app.store.add_node('test-only',0,0);self.app.store.conn.commit()
            try:
                self.c.sync_now();smoke.pump(self.app,self.c)
            except Exception:pass
        self.assertNotIn('save',calls);self.assertEqual(self.server.rows,rows)
        print('PASS test program: save/delete/lock/share refused before leaving the PC, fake server unchanged')


if __name__=='__main__':
    unittest.main(verbosity=1)
