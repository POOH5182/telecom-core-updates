"""5단계 작업 순서 (테스트용 프로그램, user 2026-12-28):
① 전도면(GIS) -> ② 임시 후도면 -> ③ 전도면(현장) -> ④ 후도면 -> ⑤ 실시간 작업.
- ①② = stage1/stage2 파일, ③④ = 예전 before/after 파일 (짝 바꾸기 = 저장·백업 후 다른 짝 열기)
- ③이 없으면 ①을 복사해서 만들고, ①은 그대로
- ①에는 신호·현장 자료를 못 넣음
- ②는 ①에서 처음~끝까지 이어진 코어만 자동 배치 (신호는 안 봄)
Fake drawings only (no real names). Prints stay ASCII (Windows console)."""
import os
import shutil
import subprocess
import sqlite3
import tempfile
import unittest
from pathlib import Path

os.environ['TELECOM_STAGES5']='1'
from check_field_survey import code
from check_work_views import FakeApp
from check_after_final_confirm import put,splice

W=code['App'].__init__.__globals__['workflow']
App=code['App']


class StageApp(FakeApp):
    scenario_pair=App.scenario_pair
    scenario_path=App.scenario_path
    work_view_stage=App.work_view_stage
    work_view_stage_info=App.work_view_stage_info
    work_view_stage_legacy_move=App.work_view_stage_legacy_move
    work_view_stage_legacy_fill=App.work_view_stage_legacy_fill
    work_view_stage_fill3_open=App.work_view_stage_fill3_open
    work_view_stage_sync_new=App.work_view_stage_sync_new
    work_view_stage_after_make=App.work_view_stage_after_make
    work_view_stage_after=App.work_view_stage_after
    work_view_stage_last=App.work_view_stage_last
    work_view_stage_seen=App.work_view_stage_seen
    work_view_stage_done=App.work_view_stage_done
    work_view_stage_done_data=App.work_view_stage_done_data
    work_view_stage_status=App.work_view_stage_status
    work_view_stage_locked=App.work_view_stage_locked
    work_view_stage_side_locked=App.work_view_stage_side_locked
    def __init__(self,store,folder):
        super().__init__(store,'before',folder);self.scenario_saved_revision=None
    def scenario_kind(self):
        row=self.store.conn.execute("SELECT value FROM meta WHERE key='active_scenario'").fetchone()
        return str(row[0]) if row else 'before'
    def save_current_snapshot(self):
        self.store.conn.commit();self.store.backup_to(self.scenario_path(self.scenario_kind()))
    def manual_backup(self,silent=False):
        p=self.folder/'backup';p.mkdir(exist_ok=True);out=p/f'b{len(list(p.iterdir()))}.sqlite3';self.store.backup_to(out);return out
    def replace_current_from(self,path):
        self.store.conn.commit();src=sqlite3.connect(path)
        try:src.backup(self.store.conn)
        finally:src.close()
        self.store.create_schema()


def drawing(path,broken=False,new_cable=False):
    b=code['Store'](path)
    b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
    m=b.add_node('MDF',0,0);a=b.add_node('A',400,0);bn=b.add_node('B',800,0);e=b.add_node('E',1200,0)
    k=b.add_cable(m,a,'K','12C','기설');r=b.add_cable(a,bn,'R','12C','철거');t=b.add_cable(bn,e,'T','12C','기설')
    for n in (1,2):
        put(b,k,n,f'X{n}',f'd{n}');put(b,r,n,f'X{n}',f'd{n}');put(b,t,n,f'X{n}',f'd{n}')
        splice(b,a,(k,n),(r,n))
        if not (broken and n==2):splice(b,bn,(r,n),(t,n))
    nw=b.add_cable(a,bn,'N','12C','신설') if new_cable else None
    b.conn.commit();b.close()
    return dict(a=a,b=bn,k=k,r=r,t=t,n=nw)


def nodes(path):
    c=sqlite3.connect(path)
    try:return c.execute('SELECT COUNT(*) FROM nodes').fetchone()[0]
    finally:c.close()


class WorkStageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_file_names(self):
        self.assertEqual(W.stage_file_name('before','gis'),'stage1');self.assertEqual(W.stage_file_name('after','gis'),'stage2')
        self.assertEqual(W.stage_file_name('before','field'),'before');self.assertEqual(W.stage_file_name('after','field'),'after')
        self.assertEqual(W.stage_file_name('gis','gis'),'gis')
        self.assertEqual([W.stage_of('gis','before'),W.stage_of('gis','after'),W.stage_of('field','before'),W.stage_of('field','after'),W.stage_of('field','after',True)],[1,2,3,4,5])
        self.assertTrue(W.stages5_on())
        print('PASS stage files: 1=stage1 2=stage2 3=before 4=after, 5 = live on 4')

    def legacy_drawing(self):
        for f in ('before','after','work'):
            for ext in ('.sqlite3','.sqlite3-wal','.sqlite3-shm'):
                if (self.folder/(f+ext)).exists():(self.folder/(f+ext)).unlink()
        drawing(self.folder/'before.sqlite3')
        shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        st=code['Store'](self.folder/'after.sqlite3')
        try:
            st.conn.execute("UPDATE meta SET value='after' WHERE key='active_scenario'");st.add_node('NEWA',0,300);st.conn.commit()
        finally:st.close()
        shutil.copy(self.folder/'before.sqlite3',self.folder/'work.sqlite3')

    def sig(self,name):
        return W.stage_content_sig(self.folder/name)

    def test_existing_drawing_moves_to_1_and_2_keeps_3_4(self):
        # user 2026-12-28/29: old drawing = before -> 1, after -> 2 ; 3/4 stay made (the empty request was cancelled)
        self.legacy_drawing();b0=self.sig('before.sqlite3');a0=self.sig('after.sqlite3')
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            info=app.work_view_stage_info();self.assertEqual(info['pair'],'field')
            self.assertEqual([info['files'][k]['nodes'] for k in '1234'],[4,5,4,5])
            self.assertEqual(self.sig('before.sqlite3'),b0);self.assertEqual(self.sig('after.sqlite3'),a0);self.assertIsNone(info['filled'])
            self.assertEqual(self.sig('stage1.sqlite3'),b0);self.assertEqual(self.sig('stage2.sqlite3'),a0)
            c=sqlite3.connect(self.folder/'stage1.sqlite3')
            try:
                meta=dict(c.execute('SELECT key,value FROM meta'))
                self.assertEqual((meta.get('stage_pair'),meta.get('active_scenario')),('gis','before'));self.assertTrue(meta.get(W.STAGE_LEGACY_KEY))
            finally:c.close()
            r=app.work_view_stage({'n':1});self.assertTrue(r['changed']);self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],4)
            r=app.work_view_stage({'n':3});self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],4)
        finally:store.close()
        print('PASS existing drawing: before -> 1, after -> 2 (copies), 3/4 kept as they were')

    def test_v593_emptied_drawing_gets_3_4_back(self):
        self.legacy_drawing();b0=self.sig('before.sqlite3');a0=self.sig('after.sqlite3')
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            app.work_view_stage_legacy_move()
            keep=self.folder/'backup';keep.mkdir(exist_ok=True)
            shutil.copy(self.folder/'before.sqlite3',keep/'before_cleared_20261229_000000_000000.sqlite3')
            shutil.copy(self.folder/'after.sqlite3',keep/'after_cleared_20261229_000000_000000.sqlite3')
            for f,k in (('before.sqlite3','before'),('after.sqlite3','after')):
                (self.folder/f).unlink();W.stage_new_empty(code['Store'],self.folder/f,'field');W.stage_mark(self.folder/f,'field',k)
            (self.folder/W.STAGE_CLEAR_MARK).write_text('x',encoding='utf-8')
            W.stage_new_empty(code['Store'],self.folder/'e.sqlite3','field');app.replace_current_from(self.folder/'e.sqlite3')
            store.conn.execute("UPDATE meta SET value='before' WHERE key='active_scenario'");store.conn.commit()
            info=app.work_view_stage_info()
            self.assertEqual(self.sig('before.sqlite3'),b0);self.assertEqual(self.sig('after.sqlite3'),a0)
            self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],4)
            self.assertTrue(info['filled']['made'])
            self.assertIsNone(app.work_view_stage_info()['filled'])
        finally:store.close()
        print('PASS drawing emptied by the test program: 3/4 put back from backup, open 3 reloaded, once')

    def test_empty_3_4_start_from_1_2_and_filled_ones_kept(self):
        self.legacy_drawing()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            app.work_view_stage_legacy_move()
            (self.folder/'after.sqlite3').unlink()
            store.add_node('FIELD-NEW',0,0);store.conn.commit()
            app.work_view_stage_info()
            self.assertEqual(nodes(self.folder/'before.sqlite3'),5)
            self.assertEqual(self.sig('after.sqlite3'),self.sig('stage2.sqlite3'))
        finally:store.close()
        print('PASS empty 4 starts as a copy of 2; 3 with content never overwritten')

    def test_steps_do_not_change_each_other(self):
        # user 2026-12-29: editing 3 never changes 1, editing 4 never changes 2 (and the other way)
        self.legacy_drawing()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            app.work_view_stage_info()
            s1=self.sig('stage1.sqlite3');s2=self.sig('stage2.sqlite3')
            def cab(st,name):return st.conn.execute('SELECT id FROM cables WHERE cable_id=?',(name,)).fetchone()[0]
            def nid(st,name):return st.conn.execute('SELECT id FROM nodes WHERE name=?',(name,)).fetchone()[0]
            edits=[('core id + detail',lambda st:put(st,cab(st,'T'),5,'Q5','new detail')),
                   ('signal',lambda st:st.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=1",(cab(st,'K'),))),
                   ('join',lambda st:splice(st,nid(st,'B'),(cab(st,'R'),3),(cab(st,'T'),3))),
                   ('facility move',lambda st:st.update_node_pos(nid(st,'A'),444,55)),
                   ('cable add',lambda st:st.add_cable(nid(st,'MDF'),nid(st,'E'),'ADD','12C','신설')),
                   ('cable delete',lambda st:(lambda k:(st.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(k,k)),st.conn.execute('DELETE FROM cores WHERE cable_id=?',(k,)),st.conn.execute('DELETE FROM cables WHERE id=?',(k,))))(st.conn.execute('SELECT MAX(id) FROM cables').fetchone()[0]))]
            for side in ('before','after'):
                for name,fn in edits:
                    app.work_view_apply(side,'시설 만들기',fn)
                    self.assertEqual(self.sig('stage1.sqlite3'),s1,'3/4 %s %s changed 1'%(side,name))
                    self.assertEqual(self.sig('stage2.sqlite3'),s2,'3/4 %s %s changed 2'%(side,name))
            app.save_current_snapshot()
            self.assertNotEqual(self.sig('before.sqlite3'),s1);self.assertNotEqual(self.sig('after.sqlite3'),s2)   # edits landed in 3/4
            self.assertEqual(self.sig('stage1.sqlite3'),s1);self.assertEqual(self.sig('stage2.sqlite3'),s2)
            app.work_view_stage({'n':1})
            b3=self.sig('before.sqlite3');b4=self.sig('after.sqlite3')
            for side in ('before','after'):
                for name,fn in edits:
                    app.work_view_apply(side,'시설 만들기',fn)
                    self.assertEqual(self.sig('before.sqlite3'),b3,'1/2 %s %s changed 3'%(side,name))
                    self.assertEqual(self.sig('after.sqlite3'),b4,'1/2 %s %s changed 4'%(side,name))
            app.save_current_snapshot();self.assertNotEqual(self.sig('stage1.sqlite3'),s1);self.assertNotEqual(self.sig('stage2.sqlite3'),s2)
            self.assertEqual(self.sig('before.sqlite3'),b3);self.assertEqual(self.sig('after.sqlite3'),b4)
        finally:store.close()
        print('PASS 3 edits never change 1, 4 edits never change 2, 1/2 edits never change 3/4 (core, detail, join, signal, position, cable add/delete)')

    def test_tested_drawing_keeps_3_4_work(self):
        self.legacy_drawing()
        W.stage_new_empty(code['Store'],self.folder/'stage1.sqlite3','gis')
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            store.add_node('FIELD-EDIT',0,0);store.conn.commit()
            app.work_view_stage_info()
            self.assertEqual(nodes(self.folder/'stage1.sqlite3'),5);self.assertEqual(nodes(self.folder/'before.sqlite3'),5)
            self.assertTrue([f for f in (self.folder/'backup').iterdir() if f.name.startswith('stage1_before_move_')])
        finally:store.close()
        for f in ('stage1.sqlite3','stage2.sqlite3',W.STAGE_LEGACY_MARK,W.STAGE_FILL_MARK):(self.folder/f).unlink(missing_ok=True)
        self.legacy_drawing()
        W.stage_new_empty(code['Store'],self.folder/'stage1.sqlite3','gis')
        st=code['Store'](self.folder/'stage1.sqlite3');st.add_node('G',0,0);st.conn.commit();st.close()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            info=app.work_view_stage_info();self.assertEqual(nodes(self.folder/'stage1.sqlite3'),1);self.assertFalse((self.folder/'stage2.sqlite3').exists())
            self.assertIsNone(info['filled']);self.assertEqual(nodes(self.folder/'before.sqlite3'),4)
        finally:store.close()
        for f in ('stage1.sqlite3',W.STAGE_FILL_MARK):(self.folder/f).unlink(missing_ok=True)
        self.legacy_drawing()
        W.stage_new_empty(code['Store'],self.folder/'stage1.sqlite3','gis')
        shutil.copy(self.folder/'stage1.sqlite3',self.folder/'work2.sqlite3')
        store=code['Store'](self.folder/'work2.sqlite3');app=StageApp(store,self.folder)
        try:
            self.assertEqual(app.scenario_pair(),'gis');app.work_view_stage_info()
            self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],4);self.assertEqual(app.scenario_pair(),'gis')
            self.assertEqual(nodes(self.folder/'before.sqlite3'),4)
        finally:store.close()
        print('PASS drawings tried in the test program: edits carried into 1, filled 1 never replaced, open 1 reloaded')

    def test_new_drawing_3_gets_1_even_if_an_empty_3_file_exists(self):
        # user 2026-12-29 (test 261229.0902, new drawing): ③ had no ① content because an empty ③ file already existed
        st=code['Store'](self.folder/'work.sqlite3')
        st.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");st.conn.commit();st.close()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            app.work_view_stage({'n':1})
            self.assertTrue((self.folder/'before.sqlite3').exists());self.assertEqual(nodes(self.folder/'before.sqlite3'),0)   # the empty ③ file
            for k in ('S1','S2','S3'):store.add_node(k,0,0)
            store.conn.commit()
            r=app.work_view_stage({'n':3});self.assertIn('①',r['made'])
            self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],3)
            self.assertEqual(nodes(self.folder/'stage1.sqlite3'),3)
            # ③ with content is never replaced by ①
            store.add_node('FIELD',0,0);store.conn.commit()
            app.work_view_stage({'n':1});store.add_node('S4',0,0);store.conn.commit()
            app.work_view_stage({'n':3});self.assertEqual(sorted(r[0] for r in store.conn.execute('SELECT name FROM nodes')),['FIELD','S1','S2','S3'])
        finally:store.close()
        print('PASS new drawing: empty 3 file gets 1 when opened; 3 with content never replaced')

    def test_open_page_on_empty_3_fills_from_1_and_4_from_2(self):
        st=code['Store'](self.folder/'work.sqlite3')
        st.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");st.conn.commit();st.close()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            drawing(self.folder/'stage1.sqlite3',new_cable=True);W.stage_mark(self.folder/'stage1.sqlite3','gis')
            shutil.copy(self.folder/'stage1.sqlite3',self.folder/'stage2.sqlite3');W.stage_mark(self.folder/'stage2.sqlite3','gis','after')
            info=app.work_view_stage_info()
            self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],4)               # open ③ filled
            self.assertTrue(info['filled'] and '③' in info['filled']['made'][-1])
            self.assertEqual(info['files']['3']['nodes'],4);self.assertEqual(info['files']['4']['nodes'],0)    # ④ made when first shown (③ + ② FIX)
            app.work_view_stage_after({});self.assertEqual(nodes(self.folder/'after.sqlite3'),4)
            self.assertEqual(nodes(self.folder/'stage1.sqlite3'),4)
            self.assertIsNone(app.work_view_stage_info()['filled'])
        finally:store.close()
        print('PASS page opened on an empty 3: filled from 1; 4 made from 3 + FIX of 2 when shown; 1 untouched')

    def test_new_from_2_reaches_4_and_deletes_follow(self):
        # user 2026-12-29: 2번에서 만든 신설은 4번에 처음엔 있고, 4번에서 지우면 없어져도 되고(다시 안 생김),
        # 2번에서 또 만들면 4번에 생기고, 2번에서 지우면 4번에서도 지워짐; 4번 일은 2번에 영향 없음
        self.legacy_drawing()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        def names(f,t='nodes',col='name'):
            c=sqlite3.connect(self.folder/f)
            try:return sorted(r[0] for r in c.execute(f'SELECT {col} FROM {t}'))
            finally:c.close()
        def in2(fn):
            st=code['Store'](self.folder/'stage2.sqlite3')
            try:fn(st);st.conn.commit()
            finally:st.close()
        try:
            app.work_view_stage_info()
            mdf=store.conn.execute("SELECT id FROM nodes WHERE name='MDF'").fetchone()[0]
            in2(lambda st:st.add_cable(mdf,st.add_node('N2',0,500),'NEW1','12C','신설'))
            info=app.work_view_stage_info()
            self.assertIn('N2',names('after.sqlite3'));self.assertIn('NEW1',names('after.sqlite3','cables','cable_id'))
            self.assertTrue(any('②' in m for m in info['filled']['made']))
            self.assertEqual(nodes(self.folder/'after.sqlite3'),6)
            # delete it in ④ -> stays deleted, ② untouched
            s2=W.stage_content_sig(self.folder/'stage2.sqlite3')
            def drop(st):
                k=st.conn.execute("SELECT id FROM cables WHERE cable_id='NEW1'").fetchone()[0]
                st.conn.execute('DELETE FROM cores WHERE cable_id=?',(k,));st.conn.execute('DELETE FROM cables WHERE id=?',(k,))
            app.work_view_apply('after','시설 만들기',drop)
            app.work_view_apply('after','시설 만들기',lambda st:st.add_node('OWN4',9,9))
            app.work_view_stage_info()
            self.assertNotIn('NEW1',names('after.sqlite3','cables','cable_id'));self.assertIn('NEW1',names('stage2.sqlite3','cables','cable_id'))
            self.assertEqual(W.stage_content_sig(self.folder/'stage2.sqlite3'),s2)
            # made again in ② -> appears in ④
            in2(lambda st:st.add_cable(mdf,st.add_node('N3',0,700),'NEW2','12C','신설'))
            app.work_view_stage_info();self.assertIn('NEW2',names('after.sqlite3','cables','cable_id'));self.assertIn('N3',names('after.sqlite3'))
            # deleted in ② -> deleted in ④ (NEWA = old 신설 in both, NEW2 = taken from ②); ④'s own OWN4 stays
            def del2(st):
                k=st.conn.execute("SELECT id FROM cables WHERE cable_id='NEW2'").fetchone()[0]
                st.conn.execute('DELETE FROM cores WHERE cable_id=?',(k,));st.conn.execute('DELETE FROM cables WHERE id=?',(k,))
                for n in ('NEWA','N3'):st.conn.execute('DELETE FROM nodes WHERE name=?',(n,))
            in2(del2)
            info=app.work_view_stage_info();a4=names('after.sqlite3')
            self.assertNotIn('NEW2',names('after.sqlite3','cables','cable_id'));self.assertNotIn('NEWA',a4);self.assertNotIn('N3',a4)
            self.assertIn('OWN4',a4);self.assertIn('N2',a4)
            self.assertTrue(any('지움' in m for m in info['filled']['made']))
            # ③ and ① never touched by any of this
            self.assertEqual(names('stage1.sqlite3'),['A','B','E','MDF'])
            self.assertIsNone(app.work_view_stage_info()['filled'])
        finally:store.close()
        print('PASS new in 2 -> in 4; deleted in 4 stays deleted; made again in 2 -> in 4; deleted in 2 -> deleted in 4; own 4 work kept; 2 untouched')

    def test_rebuild_brings_new_from_2(self):
        s,app,ids=self.build_1_2_3()
        try:
            mdf=s.conn.execute("SELECT id FROM nodes WHERE name='MDF'").fetchone()[0]
            st=code['Store'](self.folder/'stage2.sqlite3')
            try:st.add_cable(mdf,st.add_node('N9',0,900),'NEW9','12C','신설');st.conn.commit()
            finally:st.close()
            r=app.work_view_stage_after({})
            c=sqlite3.connect(self.folder/'after.sqlite3')
            try:self.assertTrue(c.execute("SELECT 1 FROM cables WHERE cable_id='NEW9'").fetchone())
            finally:c.close()
            self.assertEqual(r['value']['brought']['cables'].__len__(),1)
        finally:s.close()
        print('PASS rebuild 4 from 2 brings the new cables made in 2')

    def test_new_drawing_starts_empty_1(self):
        st=code['Store'](self.folder/'work.sqlite3')
        st.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");st.conn.commit();st.close()
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            r=app.work_view_stage({'n':1});self.assertEqual(r['made'],'①');self.assertEqual(nodes(self.folder/'stage1.sqlite3'),0)
            store.add_node('S1',0,0);store.conn.commit()
            st=code['Store'](self.folder/'before.sqlite3');st.add_node('S3',0,0);st.conn.commit();st.close()
            self.assertIsNone(app.work_view_stage_info()['filled'])                                       # new 5-step drawing: 3 stays
            self.assertEqual(nodes(self.folder/'before.sqlite3'),1)
        finally:store.close()
        print('PASS a new (empty) drawing still starts with an empty 1')

    def test_new_3_is_copy_of_1(self):
        drawing(self.folder/'stage1.sqlite3')
        W.stage_mark(self.folder/'stage1.sqlite3','gis')
        shutil.copy(self.folder/'stage1.sqlite3',self.folder/'work.sqlite3')
        store=code['Store'](self.folder/'work.sqlite3');app=StageApp(store,self.folder)
        try:
            self.assertEqual(app.scenario_pair(),'gis')
            r=app.work_view_stage({'n':3});self.assertTrue(r['changed']);self.assertIn('①',r['made'])
            self.assertEqual(app.scenario_pair(),'field');self.assertEqual(store.conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0],4)
            self.assertTrue(W.field_slot_mode(store))
            # ③ changes do not reach ①
            store.conn.execute("UPDATE cores SET signal='on',detail='field' WHERE core_index=1");store.conn.commit()
            app.save_current_snapshot()
            c=sqlite3.connect(self.folder/'stage1.sqlite3')
            try:self.assertEqual(c.execute("SELECT COUNT(*) FROM cores WHERE signal='on' OR detail='field'").fetchone()[0],0)
            finally:c.close()
        finally:store.close()
        print('PASS a new 3 is made by copying 1; 3 edits never change 1')

    def test_1_blocks_signal_and_survey(self):
        drawing(self.folder/'stage1.sqlite3');W.stage_mark(self.folder/'stage1.sqlite3','gis')
        store=code['Store'](self.folder/'stage1.sqlite3');app=StageApp(store,self.folder)
        try:
            for label in ('코어 신호 변경','코어 신호 한번에 변경','선번조사결과입력'):
                with self.assertRaises(ValueError) as e:app.work_view_apply('before',label,lambda s:None)
                self.assertIn('①',str(e.exception))
        finally:store.close()
        print('PASS 1 (GIS) refuses signal and survey input')

    def test_2_places_only_complete_cores(self):
        ids=drawing(self.folder/'stage1.sqlite3',broken=True,new_cable=True)
        W.stage_mark(self.folder/'stage1.sqlite3','gis')
        shutil.copy(self.folder/'stage1.sqlite3',self.folder/'stage2.sqlite3');W.stage_mark(self.folder/'stage2.sqlite3','gis','after')
        before=code['Store'](self.folder/'stage1.sqlite3');after=code['Store'](self.folder/'stage2.sqlite3')
        try:
            after.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(ids['r'],ids['r']));after.conn.commit()
            whole=W.stage_gis_complete_keys(before);self.assertEqual(whole,{'x1'})
            with after.action(W.AUTO_NEW_LABEL):res=W.auto_new_apply(before,after)
            placed={str(r[0]) for r in after.conn.execute("SELECT core_id FROM cores WHERE cable_id=? AND core_id<>''",(ids['n'],))}
            self.assertEqual(placed,{'X1'},res)
            _,report=W.auto_new_plan(before,after)
            text=str(report);self.assertIn('처음~끝까지',text)
            # the same drawing as a normal (3/4) pair places both (no complete-only rule)
            W.stage_mark(self.folder/'stage1.sqlite3','field')
        finally:before.close();after.close()
        before=code['Store'](self.folder/'stage1.sqlite3')
        try:self.assertIsNone(W.stage_gis_complete_keys(before))
        finally:before.close()
        print('PASS 2 places only cores joined start to end in 1 (no signals); others listed')

    def build_1_2_3(self):
        """① 6 cores all joined, ② places them on the new cable and confirms all (FIX),
        ③ = copy of ① with field changes like the example picture."""
        d=self.folder;b=code['Store'](d/'stage1.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        m=b.add_node('MDF',0,0);a=b.add_node('A',400,0);bn=b.add_node('B',800,0);e=b.add_node('E',1200,0)
        k=b.add_cable(m,a,'K','12C','기설');r=b.add_cable(a,bn,'R','12C','철거');t=b.add_cable(bn,e,'T','12C','기설');nw=b.add_cable(a,bn,'N','12C','신설')
        for n in range(1,7):
            put(b,k,n,f'X{n}',f'd{n}');put(b,r,n,f'X{n}',f'd{n}');put(b,t,n,f'X{n}',f'd{n}');splice(b,a,(k,n),(r,n));splice(b,bn,(r,n),(t,n))
        b.conn.commit();b.close();W.stage_mark(d/'stage1.sqlite3','gis')
        shutil.copy(d/'stage1.sqlite3',d/'w.sqlite3');s=code['Store'](d/'w.sqlite3');app=StageApp(s,d)
        app.work_view_ensure_after()
        a2=code['Store'](d/'stage2.sqlite3')
        try:
            with a2.action(W.AUTO_NEW_LABEL):W.auto_new_apply(s,a2)
            got=[(x[0],x[1]) for x in a2.conn.execute("SELECT core_index,core_id FROM cores WHERE cable_id=? AND core_id<>''",(nw,))]
            self.assertEqual(got,[(n,f'X{n}') for n in range(1,7)])
            paths={f'x{n}':[f'{k}#{n}',f'{nw}#{n}',f'{t}#{n}'] for n in range(1,7)}
            W.work_view_after_confirm_set(a2,list(paths),True,paths);a2.conn.commit()
            self.assertEqual(len(W.work_view_after_lock_sigs(a2)),6)
        finally:a2.close()
        app.work_view_stage({'n':3})
        s.conn.execute("UPDATE cores SET signal='on' WHERE core_id<>''")
        s.conn.execute("UPDATE cores SET detail='new2' WHERE core_id='X2'")                       # 내역만 다름
        s.conn.execute("DELETE FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=3) OR (cable2_id=? AND core2_index=3))",(bn,r,r))
        s.conn.execute("UPDATE cores SET core_id='',detail='' WHERE cable_id=? AND core_index=3",(t,))
        put(s,t,8,'X3','d3');splice(s,bn,(r,3),(t,8))                                                 # 3번 -> 8번
        s.conn.execute("DELETE FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=4) OR (cable2_id=? AND core2_index=4))",(bn,r,r))  # 끊김
        s.conn.execute("UPDATE cores SET signal='off' WHERE core_id='X5'")                          # 신호 OFF
        for c in (k,r,t):put(s,c,7,'X7','d7')                                                        # 새 코어
        s.conn.execute("UPDATE cores SET signal='on' WHERE core_id='X7'");splice(s,a,(k,7),(r,7));splice(s,bn,(r,7),(t,7));s.conn.commit()
        return s,app,dict(k=k,r=r,t=t,n=nw)

    def test_4_keeps_fix_and_releases_field_changes(self):
        s,app,ids=self.build_1_2_3()
        try:
            stage2=(self.folder/'stage2.sqlite3').read_bytes();stage1=(self.folder/'stage1.sqlite3').read_bytes()
            r=app.work_view_stage_after({})
            res=r['value'];why={x['id']:x['why'] for x in res['released']}
            self.assertEqual(sorted(res['kept']),['X1','X2','X6']);self.assertEqual(res['detail_diff'],['X2'])
            self.assertEqual(why,{'X3':'현장에서 T 3번 → 8번','X4':'함체 B에서 끊김','X5':'현장 신호 OFF'})
            self.assertIn('FIX 유지 3개',r['text']);self.assertIn('FIX 풀림 3개',r['text'])
            a4=code['Store'](self.folder/'after.sqlite3')
            try:
                self.assertEqual(sorted(W.work_view_after_lock_sigs(a4)),['x1','x2','x6'])   # still 최종완료 (locked) in ④
                on_n={x[0]:(x[1],x[2]) for x in a4.conn.execute("SELECT core_index,core_id,detail FROM cores WHERE cable_id=? AND core_id<>''",(ids['n'],))}
                self.assertEqual(on_n[2],('X2','new2'))                                       # 자리는 그대로, 내역은 ③ 값
                self.assertIn(7,on_n);self.assertNotIn(5,on_n)                                # 새 코어 자동 배치, OFF는 자리 비움
                self.assertNotIn('x7',W.work_view_after_confirmed(a4))                        # 새로 놓인 코어는 미완료
                self.assertEqual(W.stage_released(a4)['released'][0]['id'],'X3')
            finally:a4.close()
            self.assertEqual((self.folder/'stage2.sqlite3').read_bytes(),stage2)              # ② 그대로
            self.assertEqual((self.folder/'stage1.sqlite3').read_bytes(),stage1)              # ① 그대로
            # rebuild keeps the old ④ as a copy
            app.work_view_stage_after({})
            self.assertTrue(list(self.folder.glob('after_previous_*.sqlite3')))
            info=app.work_view_stage_info();self.assertEqual(len(info['released']['released']),3)
        finally:s.close()
        print('PASS 4 keeps FIX of unchanged cores, releases changed ones with reasons, 1 and 2 untouched')

    def test_4_first_edit_takes_over_2(self):
        s,app,ids=self.build_1_2_3()
        try:
            self.assertFalse((self.folder/'after.sqlite3').exists())
            app.work_view_ensure_after()
            a4=code['Store'](self.folder/'after.sqlite3')
            try:self.assertEqual(sorted(W.work_view_after_confirmed(a4)),['x1','x2','x6'])
            finally:a4.close()
            self.assertIn('FIX 유지 3개',app._work_view_after_made)
        finally:s.close()
        print('PASS 4 made for the first time takes over the FIX of 2')

    def test_browser_4_bar(self):
        node_bin=shutil.which('node')
        if not node_bin or subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        s,app,ids=self.build_1_2_3()
        try:app.work_view_stage_after({});app.work_view_stage_seen({'n':3});page=app.work_view_text(live='T')
        finally:s.close()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS4,encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('STAGE_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['STAGE_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:].encode('ascii','replace'))
        self.assertIn('ALLOK',r.stdout)
        print('PASS browser: 4 shows kept / released counts, reasons and the rebuild button (two presses)')

    def test_remembers_last_step_per_drawing(self):
        drawing(self.folder/'before.sqlite3')
        store=code['Store'](self.folder/'before.sqlite3');app=StageApp(store,self.folder)
        try:
            self.assertEqual(app.work_view_stage_info()['last'],0)          # first open -> page goes to 1
            app.work_view_stage_seen({'n':4});self.assertEqual(app.work_view_stage_last(),4)
            self.assertEqual(app.work_view_stage_info()['last'],4)
            with self.assertRaises(ValueError):app.work_view_stage_seen({'n':9})
            other=self.folder/'other';other.mkdir()
            app2=StageApp(store,other);self.assertEqual(app2.work_view_stage_last(),0)   # each drawing its own
        finally:store.close()
        print('PASS last step remembered per drawing (first open = 0 -> step 1)')

    def test_browser_opens_on_last_step(self):
        node_bin=shutil.which('node')
        if not node_bin or subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        drawing(self.folder/'before.sqlite3',new_cable=True)
        store=code['Store'](self.folder/'before.sqlite3');app=StageApp(store,self.folder)
        try:
            first=app.work_view_text(live='T')
            app.work_view_stage_seen({'n':4});again=app.work_view_text(live='T')
        finally:store.close()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'first.html').write_text(first,encoding='utf-8');(d/'again.html').write_text(again,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS_LAST,encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:].encode('ascii','replace'))
        self.assertIn('ALLOK',r.stdout)
        print('PASS browser: first open goes to 1 (GIS), next open goes to the last step and remembers it')

    def test_status_again_rule(self):
        st=W.stage5_status({1:dict(done=True,at='2026-12-28 10:00:00'),2:dict(done=True,at='2026-12-28 11:00:00'),
                            3:dict(done=True,at='2026-12-28 12:00:00'),4:dict(done=True,at='2026-12-28 13:00:00')})
        self.assertEqual([st[str(n)]['again'] for n in range(1,6)],[False]*5)
        st=W.stage5_status({1:dict(done=True,at='2026-12-28 10:00:00'),2:dict(done=True,at='2026-12-28 11:00:00'),
                            3:dict(done=False,at='2026-12-28 12:00:00',reopen_at='2026-12-28 14:00:00'),4:dict(done=True,at='2026-12-28 13:00:00')})
        self.assertTrue(st['4']['again']);self.assertIn('③',st['4']['why']);self.assertFalse(st['2']['again'])   # ③ does not touch ②
        st=W.stage5_status({1:dict(done=True,at='2026-12-28 15:00:00'),2:dict(done=True,at='2026-12-28 11:00:00')})
        self.assertTrue(st['2']['again'])                                                                   # ① again -> ②
        print('PASS done / again rule: 1->2, 2,3->4, 4->5; 3 does not touch 2')

    def test_done_locks_and_undo_unlocks_without_emptying(self):
        s,app,ids=self.build_1_2_3()
        try:
            app.work_view_stage_after({})
            n4=nodes(self.folder/'after.sqlite3');b4=(self.folder/'after.sqlite3').read_bytes()
            r=app.work_view_stage_done({'n':4,'on':True});self.assertTrue(r['status']['4']['done'])
            self.assertEqual(nodes(self.folder/'after.sqlite3'),n4)
            with self.assertRaises(ValueError) as e:app.work_view_apply('after','시설 만들기',lambda st:st.add_node('Z',0,0))
            self.assertIn('완료 풀기',str(e.exception))
            with self.assertRaises(ValueError):app.work_view_stage_after({})                     # no rebuild while done
            # ⑤ (live labels) still works while ④ is done
            self.assertEqual(W.stage5_step('field','after','실시간 작업 체크'),5)
            # editing ③ while ④ is done does not touch ④
            stamp=(self.folder/'after.sqlite3').read_bytes()
            app.work_view_apply('before','시설 만들기',lambda st:st.add_node('NEW3',0,0))
            self.assertEqual((self.folder/'after.sqlite3').read_bytes(),stamp)
            # ③ done (live store) -> its own edits refused; saved with the drawing file
            app.work_view_stage_done({'n':3,'on':True});self.assertTrue(app.work_view_stage_locked(3))
            c=sqlite3.connect(self.folder/'before.sqlite3')
            try:self.assertTrue(W.stage5_done_read(c)['3']['done'])
            finally:c.close()
            with self.assertRaises(ValueError):app.work_view_apply('before','시설 만들기',lambda st:st.add_node('X',0,0))
            st=app.work_view_stage_done({'n':3,'on':False})['status']
            self.assertFalse(st['3']['done']);self.assertTrue(st['4']['again'])                 # ④ asks 다시 확인
            app.work_view_apply('before','시설 만들기',lambda st:st.add_node('AFTER-UNDO',0,0))
            st=app.work_view_stage_done({'n':4,'on':False})['status'];self.assertFalse(st['4']['done'])
            self.assertGreaterEqual(nodes(self.folder/'after.sqlite3'),n4)
            self.assertTrue(app.work_view_stage_info()['done']['3']['reopen_at'])
        finally:s.close()
        print('PASS done = locked (also auto changes), undo unlocks, later steps ask again, nothing emptied')

    def test_existing_drawing_starts_not_done(self):
        drawing(self.folder/'before.sqlite3')
        store=code['Store'](self.folder/'before.sqlite3');app=StageApp(store,self.folder)
        try:self.assertEqual([app.work_view_stage_info()['done'][str(n)]['done'] for n in range(1,6)],[False]*5)
        finally:store.close()
        print('PASS existing drawings start with every step not completed')

    def test_browser_guide_cards_and_done(self):
        node_bin=shutil.which('node')
        if not node_bin or subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        s,app,ids=self.build_1_2_3()
        try:app.work_view_stage_seen({'n':3});page=app.work_view_text(live='T')
        finally:s.close()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS_GUIDE,encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('STAGE_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['STAGE_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:].encode('ascii','replace'))
        self.assertIn('ALLOK',r.stdout)
        for line in r.stdout.splitlines():
            if line.startswith('ROWS '):print('INFO header height',line[5:])
        print('PASS browser: top bar A (steps left, name+version right, guide row 2), left count, two-press complete, green done line, undo')

    def test_browser_stage_bar(self):
        node_bin=shutil.which('node')
        if not node_bin:print('SKIP node not installed');return
        if subprocess.run([node_bin,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        drawing(self.folder/'stage1.sqlite3',new_cable=True);W.stage_mark(self.folder/'stage1.sqlite3','gis')
        store=code['Store'](self.folder/'stage1.sqlite3');app=StageApp(store,self.folder)
        try:page=app.work_view_text(live='T')
        finally:store.close()
        self.assertIn('renderStage5Bar',page)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node_bin,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('STAGE_SHOT'):
                for f in d.glob('shot*.png'):shutil.copy(f,Path(os.environ['STAGE_SHOT'])/f.name)
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:].encode('ascii','replace'))
        self.assertIn('ALLOK',r.stdout)
        print('PASS browser: 5 stage buttons; same pair = view only, other pair = ask the program and reload')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:1});const errors=[];const calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url();if(/\/api\/stage$/.test(u))calls.push(r.request().postData());r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,changed:true,made:''})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(300);
  const btns=await pg.$$eval('#views [data-st5]',a=>a.map(b=>b.textContent));
  check(btns.length===5,'five buttons: '+JSON.stringify(btns));
  check((await pg.$eval('#views .view.on',b=>b.dataset.st5))==='1','1 is on in the gis pair at start');
  await pg.screenshot({path:path.join(dir,'shot-bar.png'),clip:{x:0,y:0,width:1500,height:120}});
  await pg.click('#views [data-st5="2"]');await pg.waitForTimeout(100);
  check(await pg.evaluate(()=>view)==='after','2 = after view of the same pair');
  check(calls.length===0,'no program call inside one pair');
  check((await pg.$eval('#views .view.on',b=>b.dataset.st5))==='2','2 is on');
  const nav=pg.waitForNavigation({timeout:5000}).catch(()=>null);
  await pg.click('#views [data-st5="4"]');await nav;await pg.waitForTimeout(300);
  check(calls.length===1&&JSON.parse(calls[0]).n===4,'other pair asks the program: '+JSON.stringify(calls));
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


BROWSER_JS4=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:2});const errors=[];const calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url();if(/\/api\/stage_after$/.test(u))calls.push(1);r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,text:'x'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(300);
  check((await pg.$eval('#views .view.on',b=>b.dataset.st5))==='3','3 on at start (field pair)');
  check(await pg.$eval('#st5Bar',e=>e.style.display==='none'),'bar hidden on 3');
  await pg.click('#views [data-st5="4"]');await pg.waitForTimeout(200);
  check(await pg.evaluate(()=>view)==='after','4 = after view');
  const t=await pg.$eval('#st5Bar',e=>e.textContent);
  check(t.includes('FIX 유지 3개')&&t.includes('FIX 풀림 3개')&&t.includes('내역다름 1'),'counts: '+t);
  await pg.click('#st5Toggle');const li=await pg.$$eval('#st5Bar .st5-li',a=>a.map(x=>x.textContent));
  check(li.length===3&&li.some(x=>x.includes('3번 → 8번')),'reasons: '+JSON.stringify(li));
  await pg.screenshot({path:path.join(dir,'shot-4.png')});
  await pg.click('#st5Build');check(calls.length===0,'first press only asks');
  check((await pg.$eval('#st5Build',b=>b.textContent)).includes('한 번 더'),'asks again');
  const nav=pg.waitForNavigation({timeout:5000}).catch(()=>null);await pg.click('#st5Build');await nav;
  check(calls.length===1,'second press builds');
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


BROWSER_JS_LAST=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
async function open(browser,file){const html=fs.readFileSync(path.join(dir,file),'utf8');const pg=await browser.newPage();const calls=[];const errors=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url();const name=u.split('/api/')[1];calls.push([name,r.request().postData()]);
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(name==='stage'?{ok:false,error:'stop here'}:{ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(500);return {pg,calls,errors}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  let o=await open(browser,'first.html');
  const st=o.calls.filter(c=>c[0]==='stage');
  check(st.length===1&&JSON.parse(st[0][1]).n===1,'first open asks for step 1: '+JSON.stringify(o.calls));
  check(!o.calls.some(c=>c[0]==='stage_seen'),'nothing remembered before the switch: '+JSON.stringify(o.calls));
  check(!o.errors.length,'errors: '+o.errors.join('|'));
  o=await open(browser,'again.html');
  check(!o.calls.some(c=>c[0]==='stage'),'same pair: no switch');
  check(await o.pg.evaluate(()=>view)==='after','opens on 4 (after view)');
  check((await o.pg.$eval('#views .view.on',b=>b.dataset.st5))==='4','4 is on');
  await o.pg.click('#views [data-st5="3"]');await o.pg.waitForTimeout(200);
  const seen=o.calls.filter(c=>c[0]==='stage_seen').map(c=>JSON.parse(c[1]).n);
  check(JSON.stringify(seen)==='[4,3]','remembers each step shown: '+JSON.stringify(seen));
  check(!o.errors.length,'errors: '+o.errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


BROWSER_JS_GUIDE=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900},deviceScaleFactor:2});const errors=[];const done=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url();let body={ok:true};
    if(/\/api\/stage_done$/.test(u)){const b=JSON.parse(r.request().postData());done.push(b);const st={};for(let i=1;i<=5;i++)st[i]={done:false,at:'',reopen_at:'',again:false,why:''};
      if(b.on)st[b.n]={done:true,at:'2026-12-28 15:50:00',reopen_at:'',again:false,why:''};else st[b.n].reopen_at='2026-12-28 16:00:00';body={ok:true,status:st}}
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  check((await pg.$eval('#views .view.on',b=>b.dataset.st5))==='3','opens on 3');
  const labels=await pg.$$eval('#st5Guide .st5-i b',a=>a.map(x=>x.textContent));
  check(JSON.stringify(labels)===JSON.stringify(['넣을 것','할 일']),'one line: '+JSON.stringify(labels));
  check(await pg.$eval('#st5Guide',e=>e.parentElement.matches('header.top')),'line sits inside the header');
  check((await pg.$eval('#st5Guide',e=>e.title)).includes('끝나면'),'full wording on hover');
  const geo=await pg.evaluate(()=>{const g=$('st5Guide'),v=$('views'),h=document.querySelector('header.top');return {gt:g.getBoundingClientRect().top,vb:v.getBoundingClientRect().bottom,gh:g.getBoundingClientRect().height,hh:h.getBoundingClientRect().height}});
  check(geo.gt>=geo.vb-2&&geo.gh<40,'one line under the step buttons: '+JSON.stringify(geo));
  check(!(await pg.$('.st5-card')),'no card row below the header');
  const top=await pg.evaluate(()=>{const r=e=>e.getBoundingClientRect(),h=document.querySelector('header.top'),v=$('views'),f=h.querySelector('.file'),g=$('st5Guide'),a=h.querySelector('.actions');
    return {brand:getComputedStyle(h.querySelector('.brand')).display,vl:r(v).left-r(h).left,fr:r(h).right-r(f).right,ft:r(f).top,vt:r(v).top,vb:r(v).bottom,at:r(a).top,gt:r(g).top,gw:r(g).width,hw:r(h).width,
      name:f.textContent,hasVer:!!f.querySelector('#ver')}});
  check(top.brand==='none','logo + 작업도면 text gone: '+JSON.stringify(top));
  check(top.vl<20&&top.fr<20,'steps at far left, name+version at far right: '+JSON.stringify(top));
  check(top.hasVer&&!top.name.includes('telecom_core'),'version sits under the drawing name');
  check(Math.abs(top.at-top.vt)<12&&Math.abs(top.ft-top.vt)<16,'buttons and name on the first row at 1500px: '+JSON.stringify(top));
  check(top.gt>=top.vb-2&&top.gw>top.hw*0.9,'guide line = second row, full width: '+JSON.stringify(top));
  await pg.screenshot({path:path.join(dir,'shot-top-1500.png'),clip:{x:0,y:0,width:1500,height:150}});
  for(const w of [1440,1366]){await pg.setViewportSize({width:w,height:900});await pg.waitForTimeout(120);
    console.log('ROWS '+w+' '+await pg.evaluate(()=>Math.round(document.querySelector('header.top').getBoundingClientRect().height)));
    await pg.screenshot({path:path.join(dir,'shot-top-'+w+'.png'),clip:{x:0,y:0,width:w,height:150}})}
  await pg.setViewportSize({width:1500,height:900});await pg.waitForTimeout(120);
  await pg.evaluate(()=>{D.during=Object.assign({},D.during||{},{bundone:4});renderHeader()});
  check((await pg.$eval('#st5Guide',e=>e.textContent)).includes('남은 코어 4개'),'left count');
  await pg.screenshot({path:path.join(dir,'shot-cards.png'),clip:{x:0,y:0,width:1500,height:230}});
  await pg.click('#st5Do');check(done.length===0,'first press asks (cores left)');
  check((await pg.$eval('#st5Do',b=>b.textContent)).includes('그래도 완료'),'asks again with the count');
  await pg.click('#st5Do');await pg.waitForTimeout(150);
  check(done.length===1&&done[0].n===3&&done[0].on===true,'completes 3: '+JSON.stringify(done));
  check((await pg.$eval('#st5Guide',e=>e.className)).includes('st5-g-ok'),'green done line');
  check((await pg.$eval('#views [data-st5="3"]',b=>b.textContent)).startsWith('✓'),'button shows the check');
  await pg.screenshot({path:path.join(dir,'shot-done.png'),clip:{x:0,y:0,width:1500,height:200}});
  await pg.click('#st5Undo');await pg.waitForTimeout(150);
  check(done.length===2&&done[1].on===false,'undo sends off');
  check((await pg.$eval('#st5Guide',e=>e.textContent)).includes('풀었어요'),'shows it was reopened');
  check(await pg.$('#st5Guide #st5Do'),'reopened line keeps the complete button');
  await pg.setViewportSize({width:1100,height:900});await pg.waitForTimeout(150);
  const narrow=await pg.evaluate(()=>{const b=$('st5Do').getBoundingClientRect(),g=$('st5Guide').getBoundingClientRect();return {bw:b.width,br:b.right,gr:g.right}});
  check(narrow.bw>60&&narrow.br<=narrow.gr+1,'narrow window: button stays whole: '+JSON.stringify(narrow));
  await pg.screenshot({path:path.join(dir,'shot-narrow.png'),clip:{x:0,y:0,width:1100,height:200}});
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
