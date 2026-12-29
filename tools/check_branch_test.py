"""V247: 분기 예시 (10함체) test drawing + 표로 만들기 중간 통과.

- One press makes a NEW 전도면 drawing from the 10 함체 tables with the
  「표로 만들기」 rules (3분기 at 나, 4분기 at 다, 고리 라/자 -> 차, twisted numbers).
- 중간 통과: the same cable ID in two columns of one 표 = the cable goes on
  through that 함체; cores not joined to another cable in the 표 pass n <-> n.
- Works in any table order: a cable already running A-B is split at the
  middle 함체 (same cable ID on both pieces, B's 연결 kept, cut cores not copied).
- 끊긴 코어 3개: 18 (차), 12 (라), 8 (자); 6 ends at 말단 아 (V268). 되돌리기 restores."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code,wf

Store=code['Store']
TABLES={n:wf.branch_test_table(h,r) for n,h,r in wf.BRANCH_TEST_TABLES}


def ends(store):
    names={n['id']:n['name'] for n in store.nodes()}
    return sorted((str(c['cable_id']),tuple(sorted((names[c['n1id']],names[c['n2id']])))) for c in store.cables())


def breaks(store):
    return sorted((b['name'],b['id']) for b in wf.work_view_breaks(store))


class BranchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def fresh(self):
        s=Store(self.home/'d.sqlite3');s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");s.conn.commit();return s

    def put(self,s,name):
        with s.action('표로 도면 만들기'):return wf.work_view_build_commit(s,name,TABLES[name],one_side=False)   # 연습 표: 일부러 끊긴 줄

    def test_branch_drawing(self):
        r=wf.build_branch_test_drawing(Store,self.home/'t','분기예시_1')
        self.assertTrue(r['path'].exists() and (r['scenario']/'before.sqlite3').exists())
        with self.assertRaises(ValueError):wf.build_branch_test_drawing(Store,self.home/'t','분기예시_1')
        s=Store(r['scenario']/'before.sqlite3')
        try:
            self.assertEqual(s.conn.execute("SELECT value FROM meta WHERE key='active_scenario'").fetchone()[0],'before')
            self.assertEqual(sorted(n['name'] for n in s.nodes()),sorted('가나다라마바사아자차'))
            self.assertEqual(wf.work_view_build_open_ends(s),[])
            e=ends(s);self.assertEqual(len(e),11)
            self.assertIn(('100000000001',('가','나')),e);self.assertIn(('100000000001',('나','차')),e)
            branch=[x for x in e if '나' in x[1]];self.assertEqual(len(branch),5,'나 = 144C in/out + 3분기')
            self.assertEqual(len([x for x in e if '다' in x[1]]),5,'다 = 72C + 4분기')
            # V268 (user): 아 is a 말단 (one cable), so 900006 ending there is no 끊김
            self.assertEqual(breaks(s),sorted([('차','900018'),('라','900012'),('자','900008')]))
            # 중간 통과 at 나: 16,17,18,19,20 joined n<->n and carry the ID to 차
            na=next(n['id'] for n in s.nodes() if n['name']=='나')
            a,b=[c for c in s.cables() if c['cable_id']=='100000000001']
            for n in (16,17,18,19,20):
                self.assertTrue(s.splice_for(na,a['id'],n),n);self.assertEqual(s.core(b['id'],n)['core_id'],f'9000{n}')
            self.assertEqual(len(wf.work_view_build_log(s)),10)
            self.assertEqual(wf.work_view_build_status(s)['issues'],[])
        finally:s.close()
        tsv=wf.branch_test_tsv();self.assertEqual(len(tsv),10);self.assertIn('100000000001/144C\t100000000002/72C',tsv['나'])
        print('PASS branch example: 10 nodes, 11 cables, 3/4-way branch, midspan pass, ring, 3 breaks (end node A-ah excluded)')

    def test_midspan_any_order_and_undo(self):
        s=self.fresh()
        try:
            self.put(s,'가');self.put(s,'차')
            self.assertIn(('100000000001',('가','차')),ends(s))
            p=wf.work_view_build_preview(s,'나',TABLES['나'])
            self.assertEqual([(c['action'],c['pass_']) for c in p['columns'] if c['pass_']],[('나눔','in'),('나눔','out')])
            run,states,text=self.put(s,'나');self.assertIn('그냥 지나감 5코어',text)
            e=ends(s);self.assertIn(('100000000001',('가','나')),e);self.assertIn(('100000000001',('나','차')),e)
            self.assertEqual(breaks(s),[],'V268: 차 has one cable so far = 말단, no 끊김 yet')
            far=[c for c in s.cables() if c['cable_id']=='100000000001' and '차' in [n['name'] for n in s.nodes() if n['id'] in (c['n1id'],c['n2id'])]][0]
            self.assertEqual(s.core(far['id'],1)['core_id'],'','cut core is not copied on')
            self.assertEqual(s.core(far['id'],16)['core_id'],'900016')
            log=wf.work_view_build_log(s)
            with s.action('되돌리기'):wf.work_view_build_undo(s,log[-1]['id'])
            self.assertIn(('100000000001',('가','차')),ends(s));self.assertNotIn('나',[n['name'] for n in s.nodes()])
        finally:s.close()
        print('PASS midspan: cable already A-B is split at the middle; only the cut cores leave; undo restores A-B')

    def test_single_column_hint_and_three_columns(self):
        s=self.fresh()
        try:
            self.put(s,'가');self.put(s,'차')
            p=wf.work_view_build_preview(s,'나',[['코어ID','코어명','100000000001/144C'],['900001','회선01','1']])
            self.assertIn('두 칸',p['columns'][0]['warn'])
        finally:s.close()
        print('PASS a single column of a cable that already runs elsewhere hints at the two-column midspan')

    def test_button(self):
        root=self.home/'app';(root/'data'/'projects').mkdir(parents=True)
        old=Store(root/'data'/'projects'/'내도면.sqlite3');opened=[]
        class App:
            work_view_test_drawing=code['App'].work_view_test_drawing
            store=old;cloud=None;status=SimpleNamespace(set=lambda text:None)
            def save_current_drawing(self,silent=False):self.saved=True
            def switch_project(self,path):opened.append(path)
            def after(self,ms,fn):fn()
        app=App()
        try:
            with patch.dict(code['App'].work_view_test_drawing.__globals__,{'app_dir':lambda:root}):
                r=app.work_view_test_drawing({'kind':'branch'})
            self.assertTrue(r['ok'] and app.saved);self.assertEqual(r['kind'],'branch')
            self.assertTrue(r['name'].startswith('분기예시_'));self.assertEqual(opened,[root/'data'/'projects'/(r['name']+'.sqlite3')])
            self.assertTrue((root/'scenarios'/r['name']/'before.sqlite3').exists())
            self.assertEqual(len(r['cases']),len(wf.BRANCH_TEST_CASES))
        finally:old.close()
        text=Path(wf.__file__).read_text(encoding='utf-8')
        for token in ('id="tabTestBranch"',"makeTestDrawing('branch')",'id="testBranch"',"kind:'branch'",'중간 통과'):self.assertIn(token,text)
        print('PASS HTML buttons (work view + drawing list) make and open the branch example')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():print('::error::branch test drawing checks failed');sys.exit(1)
