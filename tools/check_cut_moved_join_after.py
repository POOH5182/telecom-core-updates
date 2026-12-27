"""V525: 3-4 내역 in 후도면 after the 절단 cable end was moved.

User (2026-12-27, drawing TEST 261224): 1-2 (36C) - 2-3 (72C 절단) - 3-4 (36C). The 72C end was
moved from 3 to 4 (cores went to the moved cable). Then 3-4 was joined to the 72C at 3 in
전도면 (3-4 got 111/222/333). In 후도면 3-4 stayed empty: the 72C number was empty there
(its core had moved), so the V483 mirror found no 코어ID on either side and did nothing.
Now the side that stays (기설 3-4) gets the 전도면 코어ID·내역·신호 (OFF cores are still
emptied by the V493 rule). No join is made to the empty cut number. A drawing already
broken this way is fixed when the page opens (after_link_fix). A number that once held a
코어ID in 후도면 (emptied by the user or a rule) is never filled again."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class CutMovedJoinTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        self.n1=b.add_node('1',0,0);self.n2=b.add_node('2',300,0);self.n3=b.add_node('3',600,0);self.n4=b.add_node('4',900,0)
        self.c12=b.add_cable(self.n1,self.n2,'','36C','기설');self.c23=b.add_cable(self.n2,self.n3,'','72C','절단');self.c34=b.add_cable(self.n3,self.n4,'','36C','기설')
        for n,(cid,det,sig) in enumerate((('111','가','on'),('222','나','on'),('333','다','off')),1):
            put(b,self.c12,n,cid);put(b,self.c23,n,cid)
            b.conn.execute('UPDATE cores SET detail=?,signal=? WHERE cable_id=? AND core_index=?',(det,sig,self.c12,n))
            b.conn.execute('UPDATE cores SET detail=? WHERE cable_id=? AND core_index=?',(det,self.c23,n))
            b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.n2,self.c12,n,self.c23,n))
        b.conn.commit();b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)
    def ids34(self):
        a=self.a()
        try:return [(str(r['core_id'] or ''),str(r['detail'] or '')) for r in a.cores(self.c34)][:3]
        finally:a.close()

    def test_join_after_move_fills_3_4(self):
        r=self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4);new=r['new_cable']
        self.e(op='splice_batch',view='before',node=self.n3,a_cable=self.c23,b_cable=self.c34,a_start=1,a_end=3,b_start=1,b_end=3)
        self.assertEqual([str(self.b.core(self.c34,n)['core_id']) for n in (1,2,3)],['111','222','333'],'전도면 3-4 joined')
        self.e(op='core_signal',view='before',cable=self.c34,n=1,signal='on');self.e(op='core_signal',view='before',cable=self.c34,n=2,signal='on')
        self.e(op='core_signal',view='before',cable=self.c34,n=3,signal='off')
        self.assertEqual(self.ids34(),[('111','가'),('222','나'),('','')],'후도면 3-4 keeps ON cores, OFF core emptied')
        a=self.a()
        try:
            self.assertFalse(a.splice_for(self.n3,self.c34,1),'no join to the empty cut number')
            self.assertEqual(str(a.core(new,1)['core_id']),'111','moved cable keeps its core')
        finally:a.close()
        print('PASS join at 3 after moving the cut end: 3-4 gets ON cores in after, OFF emptied, no join to empty cut')

    def test_broken_drawing_fixed_on_open(self):
        self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4)
        # old version: 전도면 joined + 3-4 filled, 후도면 3-4 left empty
        with self.b.action('old join'):
            for n,(cid,det) in enumerate((('111','가'),('222','나')),1):
                self.b.conn.execute("UPDATE cores SET core_id=?,detail=?,signal='on' WHERE cable_id=? AND core_index=?",(cid,det,self.c34,n))
                self.b.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.n3,self.c23,n,self.c34,n))
        self.assertEqual(self.ids34()[:2],[('',''),('','')])
        a=self.a()
        try:self.assertTrue(wf.after_link_fix_plan(self.b,a),'open fix finds 3-4')
        finally:a.close()
        self.e(op='after_link_fix',view='after')
        self.assertEqual(self.ids34()[:2],[('111','가'),('222','나')])
        a=self.a()
        try:self.assertFalse(wf.after_link_fix_plan(self.b,a),'nothing left to fix')
        finally:a.close()
        print('PASS drawing already missing 3-4 cores is fixed when the page opens')

    def test_user_cleared_number_stays_empty(self):
        r=self.e(op='cable_copy_to',view='during',cable=self.c23,end=self.n3,to=self.n4)
        self.e(op='splice_batch',view='before',node=self.n3,a_cable=self.c23,b_cable=self.c34,a_start=1,a_end=2,b_start=1,b_end=2)
        self.assertEqual(self.ids34()[0][0],'111')
        self.e(op='core_clear',view='after',cable=self.c34,ns=[1])
        self.assertEqual(self.ids34()[0][0],'','user emptied it in after')
        try:self.e(op='after_link_fix',view='after')
        except ValueError:pass  # nothing to fix
        a=self.a()
        try:self.assertFalse(wf.after_link_fix_plan(self.b,a))
        finally:a.close()
        self.assertEqual(self.ids34()[0][0],'','stays empty')
        print('PASS a number the user emptied in after is not filled again')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::cut moved join after check failed');raise SystemExit(1)
