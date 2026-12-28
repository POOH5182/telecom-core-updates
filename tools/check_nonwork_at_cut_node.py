"""V559 (user 2026-12-28): a 함체 with a 철거/절단 cable puts the cores of EVERY cable at that 함체 into the
전도면 현황 (미완료 대상). Cores that are not 작업코어 carry nwork (화면 「작업코어 아님」). One row per core ID,
empty numbers skipped. 후도면 현황 keeps only 작업코어. ASCII output only (Windows console)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_field_survey import wf
from check_during_status import cable,core,node


class NonWorkAtCutNode(unittest.TestCase):
    def data(self):
        # A --CUT(절단)-- B --OLD1(기설)-- C ; B --OLD2(기설)-- D ; C --FAR(기설)-- E (C has no cut cable)
        cables=[cable('CUT','절단','A','B'),cable('OLD1','기설','B','C'),cable('OLD2','기설','B','D'),cable('FAR','기설','C','E')]
        cores={'CUT':[core(1,'W-1','W-1','on')],
               'OLD1':[core(1,'W-1','W-1','on',s='유지'),core(2,'N-2','N-2','',s='유지'),core(3,'','','',s='유지')],
               'OLD2':[core(1,'N-2','N-2','',s='유지'),core(5,'N-5','N-5','on',s='유지')],
               'FAR':[core(1,'F-1','F-1','on',s='유지')]}
        return [node('A'),node('B'),node('C'),node('D'),node('E')],cables,cores

    def test_before_scope(self):
        nodes,cables,cores=self.data()
        st=wf.work_view_during_status(nodes,cables,cores,None,None)
        r={x['id']:x for x in st['rows'] if x.get('id')}
        inb={k for k,v in r.items() if v.get('bstate')}
        self.assertEqual(inb,{'W-1','N-2','N-5'},inb)          # F-1 is at C/E only -> out; empty number 3 -> out
        self.assertTrue(r['W-1'].get('work'));self.assertFalse(r['W-1'].get('nwork'))
        self.assertTrue(r['N-2'].get('nwork'));self.assertTrue(r['N-5'].get('nwork'))
        self.assertEqual(r['N-2']['nwork_at'],['NB'])
        self.assertEqual(st['btotal'],3)                         # N-2 sits on two cables at B -> counted once
        self.assertEqual(r['N-2']['bstate'],'undone')
        print('PASS cores of every cable at a cut/removed node join the before status once, marked non-work')

    def test_after_keeps_work_only(self):
        nodes,cables,cores=self.data()
        st=wf.work_view_during_status(nodes,cables,cores,None,None)
        keys=[]
        for it in st['rows']:
            if not it.get('bstate') or not it.get('id'):continue
            if it.get('rnonly') or (it.get('nwork') and not it.get('work')):continue
            keys.append(it['id'])
        self.assertEqual(keys,['W-1'])
        src=Path(wf.__file__).read_text(encoding='utf-8')
        for part in ("if it.get('rnonly') or (it.get('nwork') and not it.get('work')):continue","nwork:!!(it.nwork&&!it.work)",'k2-nw'):
            self.assertIn(part,src,part.encode('ascii','replace'))
        print('PASS after status / live work keep work cores only; page shows the non-work tag')


if __name__=='__main__':
    r=unittest.main(verbosity=1,exit=False).result
    if not r.wasSuccessful():print('::error::non-work cores at cut node check failed');sys.exit(1)
