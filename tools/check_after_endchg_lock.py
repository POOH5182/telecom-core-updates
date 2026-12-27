"""V530: 후도면 세 단계 (미완료 -> 연결완료 -> 최종완료) + 최종완료 코어는 자동 기능이 안 바꿔요.

User (2026-12-27): 1-2-3-4, 2-3 절단 -> 1-2-4-3. Every number joined but 111/222 stayed 미완료
「전도면과 다른 곳으로 이어져요 (전도면 끝 4, 후도면 끝 3)」. 「연결완료 상태에서 최종완료처리까지 돼야
내가 코어배정한 게 픽스돼서 안 움직이게」, 「픽스한 거에서 움직이면 다시 완료상태나 미완료상태로」.
- all joined, only the end 함체 changed (ends at a real end spot) -> ready + endchg (연결완료 · 끝 함체 4 -> 3)
- 최종확인 -> 최종완료 (done); a core that stops in the middle (the cable goes on) stays 미완료 (dest)
- 최종완료 numbers are left alone by automatic joins (work_view_after_locked_slots)
- the user's own edit moves it -> 「다시 확인」, and the lock is gone.
- the 후도면 cable table 「연결」 and the red stop dots show the same stage (work_view_after_table_sync)."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class AfterEndChangeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        self.n1=b.add_node('1',0,0);self.n2=b.add_node('2',300,0);self.n3=b.add_node('3',600,0);self.n4=b.add_node('4',900,0)
        self.c12=b.add_cable(self.n1,self.n2,'','36C','기설');self.c23=b.add_cable(self.n2,self.n3,'','72C','절단');self.c34=b.add_cable(self.n3,self.n4,'','36C','기설')
        for n,cid in ((1,'111'),(2,'222')):
            for c in (self.c12,self.c23,self.c34):put(b,c,n,cid)
            b.conn.execute("UPDATE cores SET signal='on',detail=? WHERE core_index=? AND core_id=?",('D'+cid,n,cid))
            b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.n2,self.c12,n,self.c23,n))
            b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.n3,self.c23,n,self.c34,n))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
        self.e(op='core_confirm',view='before',keys=['111','222'],on=True)
        # 절단 케이블의 3번 쪽 끝을 4번으로 (1-2-4-3): 4번에서 3-4와 자동으로 이어지고 3번이 끝
        self.new=self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4)['new_cable']
    def tearDown(self):self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def rows(self):
        st=self.app.work_view_live_scene().get('afterst',{})
        return {r['id']:r for r in st.get('rows',[])}

    def test_end_change_is_connected_then_final(self):
        r=self.rows()
        self.assertIn('111',r,'core 111 in 후도면 현황')
        x=r['111']
        self.assertTrue(x['ready'],x.get('why'));self.assertEqual(x.get('endchg'),dict(b=['4'],a=['3']))
        self.assertIn('연결완료',x['why'][0]);self.assertEqual(x['state'],'undone','not final before 최종확인')
        self.e(op='after_confirm',view='after',keys=['111'],on=True,paths={x['key']:x['apath']})
        self.assertEqual(self.rows()['111']['state'],'done','최종확인 -> 최종완료')
        print('PASS end changed but all joined = connected, final confirm makes it final')

    def test_cable_table_and_dots_follow_status(self):
        sc=self.app.work_view_live_scene()
        r=sc['cores'][self.c34][0]
        self.assertEqual((r['a'],r['da'],r.get('dk')),('111',True,'conn'),r.get('ra'))
        self.assertNotIn('111',(sc.get('stops') or {}).get('after',{}),'no red stop dot for a connected core')
        x=self.rows()['111']
        self.e(op='after_confirm',view='after',keys=['111'],on=True,paths={x['key']:x['apath']})
        sc=self.app.work_view_live_scene()
        self.assertEqual(sc['cores'][self.new][0].get('dk'),'final');self.assertEqual(sc['cores'][self.c34][1].get('dk'),'conn')
        print('PASS cable table and red dots show the same stage as the status list')

    def test_stop_in_middle_stays_undone(self):
        a=self.a()
        with a.action('setup'):
            n5=a.add_node('5',600,300);a.add_cable(self.n3,n5,'','12C','신설')  # 3번에서 케이블이 더 가요 -> 3은 끝 자리가 아님
        a.conn.commit();a.close()
        x=self.rows()['111']
        self.assertFalse(x['ready'],'a core that stops where the cable goes on is not connected');self.assertEqual(x['reasons'],['dest'])
        print('PASS a core that stops in the middle stays undone')

    def test_final_core_is_locked_until_user_moves_it(self):
        x=self.rows()['111']
        self.e(op='after_confirm',view='after',keys=['111'],on=True,paths={x['key']:x['apath']})
        a=self.a()
        try:
            fixed=wf.work_view_after_locked_slots(a)
            self.assertIn((self.c34,1),fixed);self.assertNotIn((self.c34,2),fixed,'222 not confirmed -> not locked')
        finally:a.close()
        # 자동 잇기 guard: a confirmed core whose 4번 join is missing is not joined by the 절단 끝 자동 잇기
        a=self.a()
        a.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(self.n4,self.new,self.new));a.conn.commit()
        conf=wf.work_view_after_confirmed(a);g=wf._wv_graph(a,True)
        p=[f'{s[0]}#{s[1]}' for s in sorted(wf._wv_comp(g,[(self.c12,1)])) if not s[0].startswith('PORT:')]
        key=next(iter(conf));conf[key]['path']=p
        wf._wv_state_put(a,wf.AFTER_CONFIRM_KEY,conf);a.conn.commit()
        try:
            joins=wf.work_view_copy_autojoin(self.b,a,dry=True)
            self.assertFalse([j for j in joins if (self.new,1) in j[1:]],'final core not auto-joined')
            self.assertTrue([j for j in joins if (self.new,2) in j[1:]],'other core still auto-joined')
        finally:a.close()
        print('PASS final numbers are left alone by automatic joins')

    def test_user_edit_unlocks(self):
        x=self.rows()['111']
        self.e(op='after_confirm',view='after',keys=['111'],on=True,paths={x['key']:x['apath']})
        a=self.a()
        with a.action('코어 연결 해제'):a.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?) AND (core1_index=1 OR core2_index=1)',(self.n4,self.new,self.new))
        a.conn.commit()
        try:self.assertNotIn((self.c34,1),wf.work_view_after_locked_slots(a),'moved -> no longer locked')
        finally:a.close()
        y=self.rows()['111']
        self.assertTrue(y['again'],'moved -> 다시 확인');self.assertNotEqual(y['state'],'done')
        print('PASS the user moving a final core unlocks it (check again)')

    def test_lock_blocks_until_unlocked(self):
        x=self.rows()['111']
        self.e(op='after_confirm',view='after',keys=['111'],on=True,paths={x['key']:x['apath']})
        with self.assertRaises(ValueError) as cm:self.e(op='splice_del',view='after',node=self.n4,cable=self.c34,n=1)
        msg=str(cm.exception);self.assertIn('[[lock:111]]',msg);self.assertIn('111',msg.split('[[')[0])
        a=self.a()
        try:self.assertTrue(a.splice_for(self.n4,self.c34,1),'nothing changed')
        finally:a.close()
        self.assertEqual(self.rows()['111']['state'],'done')
        with self.assertRaises(ValueError):self.e(op='core_clear',view='after',cable=self.c34,ns=[1,2])
        a=self.a()
        try:self.assertEqual(a.core(self.c34,2)['core_id'],'222','a mixed batch is refused whole, 222 not cleared either')
        finally:a.close()
        self.e(op='splice_del',view='after',node=self.n4,cable=self.c34,n=2)  # 222 is not locked
        self.e(op='after_confirm',view='after',keys=['111'],on=False)  # 자물쇠 풀기
        self.assertTrue(self.rows()['111']['ready'],'unlocked -> back to 연결완료')
        self.e(op='splice_del',view='after',node=self.n4,cable=self.c34,n=1)
        self.assertFalse(self.rows()['111']['ready'])
        self.app.work_view_history({'view':'after'})  # Ctrl+Z the unjoin
        self.assertTrue(self.rows()['111']['ready'])
        print('PASS a final core cannot be moved until unlocked, mixed batches refused whole, undo consistent')

    def test_detail_edit_allowed_while_locked(self):
        x=self.rows()['111']
        self.e(op='after_confirm',view='after',keys=['111'],on=True,paths={x['key']:x['apath']})
        a=self.a()
        with a.action('내역'):a.conn.execute("UPDATE cores SET detail='NEW' WHERE cable_id=? AND core_index=1",(self.c34,))
        a.conn.commit()
        try:
            pre={}
            wf.work_view_after_lock_check(wf.work_view_after_lock_sigs(a),a)
        finally:a.close()
        self.assertEqual(self.rows()['111']['state'],'done','detail text does not unlock')
        print('PASS editing detail text keeps the lock')

    def test_page_words(self):
        html=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for w in ('최종완료','연결완료 · 최종확인 대기','연결완료 · 끝 함체 바뀜','function afEndRows','!r.endchg','function lockBox','자물쇠 풀기','[[lock:'):
            self.assertIn(w,html,w)
        print('PASS page shows the three stage words')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::after end-change lock check failed');raise SystemExit(1)
