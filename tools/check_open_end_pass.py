"""V401 (user 2026-12-24: 「임시함체든 함체든 끝단에 있는건 따로 연결이 없어도돼」):
an 임시 함체 (openEnd, from a system file) has no splice data of its own. The same real
코어ID arriving there on exactly two cables is not 시스템상 끊김 / 미접속, and a core that
just arrives there is a 끝단. Real breaks at real 함체 still show, 3+ cables at an 임시
함체 still show, and once the 임시 함체 is confirmed (openEnd gone) only real splices count."""
import json
import sys
import tempfile
import unittest
import runpy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
code=runpy.run_path(str(ROOT/'app'/'telecom_core_app.pyw'),run_name='field_check')
wf=code['App'].__init__.__globals__['workflow']


class OpenEndPass(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'w.sqlite3')
        s.conn.execute("INSERT INTO meta VALUES('active_scenario','before')");s.conn.commit()
        self.a=s.add_node('A',0,0);self.j=s.add_node('J',240,0);self.t=s.add_node('임시 T',480,0)
        self.k=s.add_node('K',720,0);self.z=s.add_node('임시 Z',960,0)
        for nid,name in ((self.t,'T'),(self.z,'Z')):
            s.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True,'tempName':name}),nid))
        s.conn.commit()
        self.c1=s.add_cable(self.a,self.j,'C1','12C','기설');self.c2=s.add_cable(self.j,self.t,'C2','12C','기설')
        self.c3=s.add_cable(self.t,self.k,'C3','12C','기설');self.c4=s.add_cable(self.k,self.z,'C4','12C','기설')
        def put(cable,n,cid):s.update_core(cable,n,(cid,cid+' 내역','normal','',''))
        # X1: A-J spliced, K spliced, meets C2#1 / C3#5 only at 임시 T (no splice data there)
        for cable,n in ((self.c1,1),(self.c2,1),(self.c3,5),(self.c4,5)):put(cable,n,'X1')
        s.connect(self.j,(self.c1,1),(self.c2,1));s.connect(self.k,(self.c3,5),(self.c4,5))
        # X2: just arrives at 임시 T (2 cables there) -> 끝단, not 미접속
        for cable in (self.c1,self.c2):put(cable,2,'X2')
        s.connect(self.j,(self.c1,2),(self.c2,2))
        # X3: real break at the real 함체 J (same ID on two cables, not joined)
        for cable in (self.c1,self.c2):put(cable,3,'X3')
        s.conn.commit()
    def tearDown(self):self.s.close();self.temp.cleanup()

    def sysbreak(self):
        found={};wf.work_view_signal_mismatch(self.s,system=found);return found

    def done(self,slot):
        entry=(wf.completion_report(self.s).get('by_slot') or {}).get(slot) or {}
        return entry.get('complete'),entry.get('reason','')

    def test_pass_through_temp_node_is_not_broken(self):
        sb=self.sysbreak()
        for slot in ((self.c1,1),(self.c2,1),(self.c3,5),(self.c4,5)):
            self.assertNotIn(slot,sb,sb)
            ok,why=self.done(slot);self.assertTrue(ok,why)
        for slot in ((self.c1,2),(self.c2,2)):
            ok,why=self.done(slot);self.assertTrue(ok,why)
        links=wf.work_view_open_end_links(self.s)
        self.assertEqual(links,[((self.c2,1),(self.c3,5))],links)
        # nothing is written: no splice at 임시 T
        n=self.s.conn.execute('SELECT COUNT(*) FROM splices WHERE node_id=?',(self.t,)).fetchone()[0]
        self.assertEqual(n,0)
        D=wf.work_view_data(self.s,None)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertEqual(rows[(self.c2,1)]['ks'],'');self.assertEqual(rows[(self.c3,5)]['ks'],'')
        # path ends for 최종확인: C1#1 and C4#5 are ends, C2#1 / C3#5 are middle
        self.assertLessEqual(rows[(self.c1,1)]['jb'],1);self.assertLessEqual(rows[(self.c4,5)]['jb'],1)
        self.assertEqual(rows[(self.c2,1)]['jb'],2);self.assertEqual(rows[(self.c3,5)]['jb'],2)
        print('PASS same core ID passing a temp end node is joined for checks (no splice written)')

    def test_real_breaks_still_show(self):
        sb=self.sysbreak()
        self.assertIn((self.c1,3),sb,sb);self.assertIn((self.c2,3),sb,sb)
        brk=wf.work_view_breaks(self.s)
        self.assertTrue(any(b['node']==self.j and b['id']=='X3' for b in brk),brk)
        print('PASS a real break at a real enclosure is still shown')

    def test_three_cables_at_temp_node_still_break(self):
        s=self.s;w=s.add_node('W',480,240);c5=s.add_cable(self.t,w,'C5','12C','기설')
        for cable in (self.c2,self.c3,c5):s.update_core(cable,4,('X4','X4 내역','normal','',''))
        s.conn.commit()
        sb=self.sysbreak()
        self.assertTrue(all((c,4) in sb for c in (self.c2,self.c3,c5)),sb)
        print('PASS three cables of one core ID at a temp node still show as broken')

    def test_confirmed_node_uses_real_splices(self):
        s=self.s
        s.conn.execute("UPDATE nodes SET name='T',extra_json='{}' WHERE id=?",(self.t,));s.conn.commit()
        sb=self.sysbreak()
        self.assertIn((self.c2,1),sb,sb);self.assertIn((self.c3,5),sb,sb)
        ok,_=self.done((self.c2,1));self.assertFalse(ok)
        s.connect(self.t,(self.c2,1),(self.c3,5));s.conn.commit()
        sb=self.sysbreak();self.assertNotIn((self.c2,1),sb,sb)
        print('PASS after the temp node is confirmed only its real splices count')


if __name__=='__main__':
    unittest.main(verbosity=1)
