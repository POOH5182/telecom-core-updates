"""V545 (user 2026-12-28): an RN inner core (IN port) not joined to any cable in 전도면, and not a
작업코어, showed as 완료 by itself in 후도면. V598: with no data on any cable it is 자료 대기 (not 미완료); it is
not counted in 후도면 현황 nor 실시간 작업. A 작업코어 at an RN port is still counted.
Prints stay ASCII (Windows console)."""
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp,put


class RNPortNotWork(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        a=b.add_node('A',0,0);m=b.add_node('M',300,0);rn=self.rn=b.add_node('RN1',600,0,node_type='rn')
        cut=self.cut=b.add_cable(a,m,'K','12C','절단');old=b.add_cable(m,rn,'R','12C','기설')
        put(b,cut,1,'W-1');put(b,old,1,'W-1');b.connect(m,(cut,1),(old,1))
        b.ensure_ports(rn)
        # IN port: core ID with no cable joined (not a 작업코어); P1: the work core W-1 joined
        b.conn.execute("UPDATE ports SET core_id='LONE-1',detail='lone' WHERE node_id=? AND port_index=1",(rn,))
        b.conn.execute("UPDATE ports SET core_id='W-1' WHERE node_id=? AND port_index=2",(rn,))
        b.connect(rn,('PORT:'+rn,2),(old,1))
        b.conn.execute("UPDATE cores SET signal='on' WHERE core_id='W-1'");b.conn.commit()
        self.app=FakeApp(b,'before',self.folder)

    def tearDown(self):
        self.b.close();self.temp.cleanup()

    def scene(self):
        sc=self.app.work_view_scene();return sc.get('value',sc) if isinstance(sc,dict) and 'value' in sc else sc

    def test_before_lone_port_is_waiting(self):
        # V598 (user 2026-12-29: RN 내부는 연결 안 되어 있어도 돼, 자료 없는 게 맞아): a port core on no cable at all = 자료 대기,
        # not 전도면 미완료 any more (it joins by itself once a cable at the RN gets that core ID)
        rows={str(r.get('id')):r for r in self.scene()['during']['rows']}
        self.assertTrue('LONE-1' not in rows or rows['LONE-1'].get('bstate')!='undone',rows.get('LONE-1'))
        self.assertFalse(rows['W-1'].get('rnonly'))
        print('PASS before view: lone RN port core (no data on any cable) is waiting, not undone')

    def test_after_and_live_skip_lone_port(self):
        sc=self.scene()
        # 후도면 = same drawing (copy): before V545 the lone port had equal ends there -> counted 완료
        import shutil
        self.b.conn.commit();shutil.copy(self.folder/'before.sqlite3',self.folder/'after.sqlite3')
        after=code['Store'](self.folder/'after.sqlite3')
        after.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");after.conn.commit()
        try:self.after_checks(after,sc)
        finally:after.close()  # Windows: close before the temp folder is removed

    def after_checks(self,after,sc):
        st=wf.work_view_after_status(self.b,after,sc['during'])
        ids={str(r['id']) for r in st['rows']}
        self.assertNotIn('LONE-1',ids);self.assertIn('W-1',ids)
        self.assertEqual(st['total'],1)
        live=wf.live_work_status(self.b,after,st)
        self.assertNotIn('LONE-1',str(live))
        print('PASS after view and live work: lone RN port core (not a work core) not counted, work core still counted')


if __name__=='__main__':unittest.main(verbosity=1)
