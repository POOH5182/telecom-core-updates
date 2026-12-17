"""V273: core signal = 신호확인필요(기본) / ON / OFF / 양단신호 안맞음.

양단신호 안맞음 is picked by hand or found automatically: one side ON and
another side OFF, or ON but the same core ID is left on separate pieces.
Prints stay ASCII (Windows console)."""
from pathlib import Path
import tempfile
import unittest
from check_field_survey import code,wf
from check_temporary_route_rename import fixture


def set_path(s,cables,signals,core_id='REAL-1'):
    with s.action('signal path'):
        for c,signal in zip(cables,signals):
            s.conn.execute("UPDATE cores SET core_id=?,detail='x',status1='normal',signal=? WHERE cable_id=? AND core_index=1",(core_id,signal,c))
        s.conn.execute("UPDATE cores SET core_id='',detail='',signal='' WHERE cable_id=? AND core_index=6",(cables[0],))


class SignalStates(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name);self.s=None
    def tearDown(self):
        if self.s:self.s.close()
        self.temp.cleanup()

    def make(self,signals,field=True,core_id='REAL-1'):
        self.s,self.n,self.c=fixture(self.home/('f%d.sqlite3'%len(list(self.home.iterdir()))),field)
        set_path(self.s,self.c,signals,core_id);return self.s

    def test_on_and_off_is_mismatch(self):
        for field in (True,False):
            with self.subTest(field=field):
                s=self.make(('on','','off'),field)
                found=wf.work_view_signal_mismatch(s)
                self.assertEqual(sorted(found),sorted((c,1) for c in self.c))
                self.assertIn('OFF',found[(self.c[0],1)])
                s.close();self.s=None

    def test_temporary_id_by_splice_only(self):
        s=self.make(('on','','off'),core_id='임시-3')
        self.assertEqual(sorted(wf.work_view_signal_mismatch(s)),sorted((c,1) for c in self.c))

    def test_one_signal_is_fine(self):
        s=self.make(('on','','on'))
        self.assertEqual(wf.work_view_signal_mismatch(s),{})
        s.close();self.s=None
        s=self.make(('','',''))
        self.assertEqual(wf.work_view_signal_mismatch(s),{})

    def test_on_but_not_joined_is_not_mismatch(self):
        # V326 (user): ON and not joined / other end not entered is NOT 양단신호 안맞음
        s=self.make(('on','on','on'))
        with s.action('cut join'):s.conn.execute('DELETE FROM splices WHERE node_id=?',(self.n[2],))
        self.assertEqual(wf.work_view_signal_mismatch(s),{})

    def test_one_side_on_other_waits(self):
        # V326: one end ON, the other ends blank -> blank ends 'wait', ON end 'part'
        s=self.make(('on','',''))
        half={};self.assertEqual(wf.work_view_signal_mismatch(s,half=half),{})
        self.assertEqual(half[(self.c[0],1)][0],'part');self.assertEqual(half[(self.c[2],1)][0],'wait')
        self.assertIn('ON',half[(self.c[2],1)][1]);self.assertIn('1곳',half[(self.c[0],1)][1]);self.assertNotIn((self.c[1],1),half,'middle number ignored (V341)')
        data=wf.work_view_data(s,None)
        row=next(r for r in data['cores'][self.c[2]] if r['n']==1)
        self.assertEqual(row['hb'][0],'wait');self.assertEqual(row['xb'],'')
        with s.action('all on'):s.conn.execute("UPDATE cores SET signal='on' WHERE core_index=1")
        half={};wf.work_view_signal_mismatch(s,half=half);self.assertEqual(half,{})

    def test_after_ignores_cut_cable(self):
        s=self.make(('on','','off'))
        with s.action('cut'):s.conn.execute("UPDATE cables SET status='절단' WHERE id=?",(self.c[2],))
        self.assertEqual(wf.work_view_signal_mismatch(s,live_only=True),{})
        self.assertTrue(wf.work_view_signal_mismatch(s))

    def test_rows_carry_auto_flag(self):
        s=self.make(('on','','off'))
        data=wf.work_view_data(s,None)
        row=next(r for r in data['cores'][self.c[1]] if r['n']==1)
        self.assertTrue(row['xb']);self.assertTrue(row['xa']);self.assertTrue(row['xd'])
        other=next(r for r in data['cores'][self.c[1]] if r['n']==2)
        self.assertEqual((other['xb'],other['xa'],other['xd']),('','',''))

    def test_labels_and_page(self):
        labels=code['SIGNAL_LABELS']
        self.assertEqual(labels['mismatch'],'양단신호 안맞음');self.assertEqual(labels[''],'확인필요')
        self.assertEqual(wf.core_signal_code('양단신호 안맞음'),'mismatch')
        page=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        for part in ("SIG_PICK=['','on','off','mismatch','errcore','exception']","mismatch:'양단신호 안맞음'","'신호확인필요 (기본)'",'function sigShow','sigCell(r,','양단신호 안맞음 (자동)','function sigHalf',"wait:'#d97706'",'sg-half'):
            self.assertIn(part,page)
        self.assertNotIn('sigCell(r.sa||r.sb)',page)


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::check_signal_states failed');raise SystemExit(1)
    print('PASS check_signal_states')
