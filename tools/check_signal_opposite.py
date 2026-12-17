"""V313: a number with no signal getting the opposite ON/OFF of the other end
keeps the other end as it was (both shown 양단신호 안맞음); a number that
already had a signal changes the normal way. Prints stay ASCII."""
from pathlib import Path
import tempfile
import unittest
from check_field_survey import code,wf
from check_work_views import FakeApp,put


def join(store,node,a,b):
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));store.conn.commit()


class SignalOpposite(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        n=[b.add_node(f'N{i}',i*300,0) for i in range(3)]
        self.k1=b.add_cable(n[0],n[1],'K1','12C','기설');self.k2=b.add_cable(n[1],n[2],'K2','12C','기설')
        for cab in (self.k1,self.k2):put(b,cab,1,'R1')
        join(b,n[1],(self.k1,1),(self.k2,1))
        b.conn.execute("UPDATE cores SET signal='on' WHERE cable_id=? AND core_index=1",(self.k1,));b.conn.execute("UPDATE cores SET signal='' WHERE cable_id=? AND core_index=1",(self.k2,));b.conn.commit()
        self.app=FakeApp(b,'before',self.folder)
    def tearDown(self):self.b.close();self.temp.cleanup()
    def sig(self,cab):return str(self.b.core(cab,1)['signal'] or '')
    def e(self,**kw):return self.app.work_view_edit(kw)

    def test_blank_end_gets_opposite(self):
        self.assertTrue(wf.work_view_signal_opposite(self.b,(self.k2,1),'off'))
        self.assertFalse(wf.work_view_signal_opposite(self.b,(self.k2,1),'on'))
        r=self.e(op='core_signal',view='before',cable=self.k2,n=1,signal='off')
        self.assertTrue(r['ok'],r)
        self.assertEqual((self.sig(self.k1),self.sig(self.k2)),('on','off'),'other end keeps ON')
        found=wf.work_view_signal_mismatch(self.b)
        self.assertIn((self.k1,1),found);self.assertIn((self.k2,1),found)
        print('PASS blank end + opposite signal -> only that end, both shown mismatch')

    def test_on_stays_on_this_cable(self):
        # V329 (user): ON on one cable does not reach the other end
        with self.b.action('blank'):self.b.conn.execute("UPDATE cores SET signal='' WHERE core_index=1")
        r=self.e(op='core_signal',view='before',cable=self.k1,n=1,signal='on');self.assertTrue(r['ok'],r)
        self.assertEqual((self.sig(self.k1),self.sig(self.k2)),('on',''))
        r=self.e(op='core_signals',view='before',cable=self.k2,ns=[1],signal='off');self.assertTrue(r['ok'],r)
        self.assertEqual((self.sig(self.k1),self.sig(self.k2)),('on','off'))
        print('PASS signal saved on the clicked cable only')

    def test_same_end_change_is_normal(self):
        self.assertFalse(wf.work_view_signal_opposite(self.b,(self.k1,1),'off'),'end that had a signal: normal change')

    def test_same_id_unjoined(self):
        with self.b.action('unjoin'):self.b.conn.execute('DELETE FROM splices')
        self.assertTrue(wf.work_view_signal_opposite(self.b,(self.k2,1),'off'),'same real ID counts too')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::check_signal_opposite failed');raise SystemExit(1)
    print('PASS check_signal_opposite')
