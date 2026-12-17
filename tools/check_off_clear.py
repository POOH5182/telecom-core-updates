"""V339 (user 2026-12-17): one end OFF, other blank -> blank end 확인필요 + OFF end 한쪽
(same as ON); a core whose ends are both OFF and is 최종확인 -> 후도면 path cleared
(empty cores, splices removed), Ctrl+Z undoes both. Prints stay ASCII."""
from pathlib import Path
import tempfile
import unittest
from check_field_survey import code,wf
from check_work_views import FakeApp,put


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class OffClear(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        n=[b.add_node(f'N{i}',i*300,0) for i in range(3)];self.n=n
        self.k1=b.add_cable(n[0],n[1],'K1','12C','기설');self.k2=b.add_cable(n[1],n[2],'K2','12C','기설')
        for cab in (self.k1,self.k2):put(b,cab,1,'X1');put(b,cab,2,'Y2')
        join(b,n[1],(self.k1,1),(self.k2,1));join(b,n[1],(self.k1,2),(self.k2,2))
        b.conn.execute("UPDATE cores SET signal=''");b.conn.commit()
        b.backup_to(self.folder/'after.sqlite3')
        a=code['Store'](self.folder/'after.sqlite3');a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit();a.close()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):self.b.close();self.temp.cleanup()
    def a(self):return code['Store'](self.folder/'after.sqlite3')
    def e(self,**kw):return self.app.work_view_edit(kw)

    def test_off_one_side_waits(self):
        with self.b.action('off one'):self.b.conn.execute("UPDATE cores SET signal='off' WHERE cable_id=? AND core_index=1",(self.k1,))
        half={};self.assertEqual(wf.work_view_signal_mismatch(self.b,half=half),{})
        self.assertEqual(half[(self.k2,1)][0],'wait');self.assertIn('OFF',half[(self.k2,1)][1])
        self.assertEqual(half[(self.k1,1)][0],'part')
        page=self.app.work_view_text(live='T');self.assertIn("(s[0]==='on'||s[0]==='off')&&h&&h[0]==='part'",page)
        print('PASS one end OFF, other blank -> wait / part like ON')

    def test_blank_middle_and_confirmed_no_half(self):
        # V341: both path ends ON with a blank middle number -> no 한쪽; confirmed -> no marks
        b=self.b;n3=b.add_node('N3',900,0);k3=b.add_cable(self.n[2],n3,'K3','12C','기설');put(b,k3,1,'X1')
        join(b,self.n[2],(self.k2,1),(k3,1))
        with b.action('ends on'):b.conn.execute("UPDATE cores SET signal='on' WHERE core_index=1 AND cable_id IN (?,?)",(self.k1,k3))
        half={};wf.work_view_signal_mismatch(b,half=half);self.assertEqual(half,{},'middle blank ignored')
        with b.action('one end'):b.conn.execute("UPDATE cores SET signal='' WHERE cable_id=? AND core_index=1",(k3,))
        half={};wf.work_view_signal_mismatch(b,half=half);self.assertEqual(half[(self.k1,1)][0],'part')
        self.e(op='core_confirm',view='before',keys=['X1'],on=True)
        rows={r['n']:r for r in self.app.work_view_live_scene()['cores'][self.k1]}
        self.assertFalse(rows[1]['hb'],'confirmed core has no half mark')
        print('PASS blank middle ignored, confirmed core loses the half mark')

    def test_both_off_confirm_clears_after(self):
        with self.b.action('both off'):self.b.conn.execute("UPDATE cores SET signal='off' WHERE core_index=1")
        r=self.e(op='core_confirm',view='before',keys=['X1'],on=True);self.assertTrue(r['ok'],r)
        a=self.a()
        try:
            for cab in (self.k1,self.k2):
                self.assertEqual(str(a.core(cab,1)['core_id'] or ''),'','after path cleared');self.assertEqual(str(a.core(cab,2)['core_id'] or ''),'Y2','other core kept')
            self.assertFalse(a.splice_for(self.n[1],self.k1,1),'splice removed');self.assertTrue(a.splice_for(self.n[1],self.k1,2))
        finally:a.close()
        self.assertEqual(self.b.core(self.k1,1)['core_id'],'X1','before untouched')
        print('PASS both ends OFF + final confirm -> after path becomes empty cores')

    def test_on_confirm_keeps_after(self):
        with self.b.action('both on'):self.b.conn.execute("UPDATE cores SET signal='on' WHERE core_index=1")
        r=self.e(op='core_confirm',view='before',keys=['X1'],on=True);self.assertTrue(r['ok'],r)
        a=self.a()
        try:self.assertEqual(str(a.core(self.k1,1)['core_id'] or ''),'X1')
        finally:a.close()
        with self.b.action('mix'):self.b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=2",(self.k1,));self.b.conn.execute("UPDATE cores SET signal='off' WHERE cable_id=? AND core_index=2",(self.k2,))
        a=self.a()
        try:self.assertEqual(wf.work_view_off_clear(a,self.b,['Y2']),0,'ON+OFF is not cleared')
        finally:a.close()


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::check_off_clear failed');raise SystemExit(1)
    print('PASS check_off_clear')
