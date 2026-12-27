"""V528: 끝을 옮긴 절단 케이블은 양쪽 끝 함체에서 같은 코어ID와 자동으로 이어져요.

User (2026-12-27, TEST 261224): 1-2-3-4, 2-3 절단 -> end moved 3->4 (1-2-4-3). 111/222 showed
미완료 with red dots at 2 and 4 although every number held the same ID: the 2 joins were lost
(the first moved copy was deleted, the second copy had nothing to move) and 4 was never joined.
- moving the end joins at the new 함체 when exactly one other number there holds the same ID
- a far end whose joins were lost is joined again (also when the page opens)
- 2+ candidates, a join the user took apart, a locked 함체 -> nothing
- Ctrl+Z undoes the move together with the joins; 전도면 untouched."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class CopyAutoJoinTests(unittest.TestCase):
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
    def tearDown(self):self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def joined(self,node,cab,n,other):
        a=self.a()
        try:
            sp=a.splice_for(node,cab,n)
            return bool(sp) and other in {(sp['cable1_id'],sp['core1_index']),(sp['cable2_id'],sp['core2_index'])}
        finally:a.close()

    def test_move_joins_new_end(self):
        new=self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4)['new_cable']
        for n in (1,2):
            self.assertTrue(self.joined(self.n2,new,n,(self.c12,n)),f'far end 2 #{n}')
            self.assertTrue(self.joined(self.n4,new,n,(self.c34,n)),f'new end 4 #{n} joined automatically')
        self.assertFalse(self.b.splice_for(self.n4,self.c34,1),'before untouched')
        self.app.work_view_history({'view':'after'})
        a=self.a()
        try:self.assertIsNone(a.cable(new),'Ctrl+Z removes the copy and its joins together')
        finally:a.close()
        print('PASS moving the cut end joins the same core ID at the new facility, undo together')

    def test_lost_far_joins_fixed_on_open(self):
        new=self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4)['new_cable']
        a=self.a()  # old version: joins lost without a record (e.g. the first copy deleted, the second had nothing to move)
        a.conn.execute('DELETE FROM history_events');a.conn.execute('DELETE FROM history_groups')
        with a.action('old version'):a.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(new,new))
        a.conn.execute('DELETE FROM history_events');a.conn.execute('DELETE FROM history_groups');a.conn.commit()
        a.close()
        self.assertFalse(self.joined(self.n2,new,1,(self.c12,1)))
        a=self.a()
        try:self.assertEqual(len(wf.work_view_copy_autojoin(self.b,a,dry=True)),4)
        finally:a.close()
        self.assertTrue(self.app.work_view_off_sync_open(),'page open runs the fix once')
        for n in (1,2):
            self.assertTrue(self.joined(self.n2,new,n,(self.c12,n)));self.assertTrue(self.joined(self.n4,new,n,(self.c34,n)))
        self.assertFalse(self.app.work_view_off_sync_open(),'nothing left')
        print('PASS a drawing that lost the joins is joined again when the page opens')

    def test_user_unjoin_and_two_candidates(self):
        new=self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4)['new_cable']
        a=self.a();sp=a.splice_for(self.n4,new,1);a.close()
        self.e(op='splice_del',view='after',node=self.n4,cable=new,n=1) if False else None
        a=self.a()
        with a.action('코어 연결 해제'):a.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',(sp['node_id'],sp['cable1_id'],sp['core1_index'],sp['cable2_id'],sp['core2_index']))
        a.close()
        self.e(op='node_move',view='after',node=self.n1,x=10,y=10)
        self.assertFalse(self.joined(self.n4,new,1,(self.c34,1)),'a join the user took apart stays apart')
        # two numbers with 222 at 4 -> no join
        a=self.a()
        with a.action('setup'):
            x=a.add_cable(self.n4,self.n3,'','12C','기설');a.conn.execute("UPDATE cores SET core_id='333' WHERE cable_id=? AND core_index=1",(x,))
            a.conn.execute("UPDATE cores SET core_id='333' WHERE cable_id=? AND core_index=3",(self.c34,))
            a.conn.execute("UPDATE cores SET core_id='333' WHERE cable_id=? AND core_index=3",(new,))
        try:joins=wf.work_view_copy_autojoin(self.b,a,dry=True)
        finally:a.close()
        self.assertFalse([j for j in joins if j[1]==(new,3)],'2 candidates -> no join')
        print('PASS user-removed join stays apart, two candidates -> no join')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::copy autojoin check failed');raise SystemExit(1)
