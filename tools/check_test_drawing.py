"""V229: 테스트 도면 — one new practice drawing with many cases, never overwriting.

The drawing is made from a system (임시도면) file and a field (현장반영) copy, so
every case shows with the program's own rules: 시스템과 내역/연결 다름, 연결됨·
내역 다름, 현장 신규 / 시스템에만 있는 케이블, 임시코어, 같은 ID 중복, all signals,
절단 (1차) and 철거 (2차) cables. The HTML button saves the open drawing first and
opens the new one; 후도면 is made on the first 전+후도면 edit as usual."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code,wf
from check_work_views import FakeApp

Store=code['Store']


def by_name(store):
    return {str(c['cable_id']):c['id'] for c in store.cables()}


class TestDrawingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def build(self,name='테스트도면_1'):
        return wf.build_test_drawing(Store,self.home/'test',name)

    def test_files_and_never_overwrite(self):
        r=self.build()
        for path in (r['path'],r['scenario']/'gis.sqlite3',r['scenario']/'before.sqlite3'):self.assertTrue(path.exists(),path)
        self.assertFalse((r['scenario']/'after.sqlite3').exists(),'후도면 is made by the program on the first 전+후도면 edit')
        stamp=r['path'].read_bytes()
        with self.assertRaises(ValueError):self.build()
        self.assertEqual(r['path'].read_bytes(),stamp)
        self.assertTrue(wf.test_drawing_name().startswith('테스트도면_'))
        print('PASS test drawing = new files only (main + gis + field), an existing name is refused')

    def test_cases_show_with_program_rules(self):
        r=self.build();b=Store(r['scenario']/'before.sqlite3')
        try:
            self.assertTrue(wf.field_slot_mode(b))
            names=by_name(b);ref=wf.field_reference(b)
            slots=wf.work_view_field_compare(b,ref)['slots']
            tags={(k.split('#')[0],int(k.split('#')[1])):v['t'] for k,v in slots.items()}
            self.assertEqual(tags[(names['K-002'],2)],'시스템과 내역 다름')
            self.assertEqual(tags[(names['K-002'],4)],'시스템과 연결 다름')
            self.assertIn('연결',tags[(names['K-003'],9)])
            linked=wf.work_view_linked_mismatch(b)
            self.assertIn(names['K-005']+'#5',linked)
            fresh,missing=wf.work_view_cable_compare(b,ref)
            self.assertEqual(fresh.get(names['K-현장1']),'현장 신규')
            self.assertEqual([m['name'] for m in missing],['K-007'])
            data=wf.work_view_data(b,None,{'rows':[]})
            dup=[i for i in data['issues']['before'] if i['kind']=='중복']
            self.assertEqual([(i['id'],i['n']) for i in dup],[('T-103',[3,22])])
            temp=r['temp'];self.assertTrue(temp.startswith('임시-'))
            slots_temp={(row['cable_id'],row['core_index']) for row in b.conn.execute('SELECT cable_id,core_index FROM cores WHERE core_id=?',(temp,))}
            self.assertEqual(slots_temp,{(names['K-002'],10),(names['K-003'],10),(names['K-현장1'],1)})
            signals={row[0] for row in b.conn.execute('SELECT DISTINCT signal FROM cores')}
            self.assertTrue({'on','off','','error','exception'}<=signals,signals)
            empty=b.core(names['K-001'],20);self.assertEqual((empty['core_id'],empty['signal']),('','on'))
            status={c['cable_id']:c['status'] for c in b.cables()}
            self.assertEqual((status['K-002'],status['K-006'],status['K-001']),('절단','철거','기설'))
            self.assertEqual(wf.cable_phase_name(b,names['K-002']),'1차작업')
            self.assertEqual(wf.cable_phase_name(b,names['K-006']),'2차작업')
            self.assertEqual(len(wf.TEST_DRAWING_CASES),11);self.assertGreaterEqual(len(wf.TEST_DRAWING_STEPS),10)
        finally:b.close()
        main=Store(r['path'])
        try:self.assertEqual(main.conn.execute("SELECT value FROM meta WHERE key='active_scenario'").fetchone()[0],'before')
        finally:main.close()
        print('PASS field differences, linked mismatch, new/missing cables, temp core, duplicate ID, signals, cut/removed phases')

    def test_after_made_on_first_during_edit(self):
        r=self.build();folder=r['scenario']
        store=Store(r['path']);app=FakeApp(store,'before',folder);app.cable_k=''
        app.scenario_path=lambda kind:folder/(kind+'.sqlite3')
        try:
            names=by_name(store);nodes={n['name']:n['id'] for n in store.nodes()}
            done=app.work_view_edit({'op':'cable_add','view':'during','a':nodes['함체A'],'b':nodes['함체B'],'status':'신설','spec':'12C','cable_id':'N-001'})
            self.assertTrue(done['ok']);self.assertTrue((folder/'after.sqlite3').exists())
            after=Store(folder/'after.sqlite3')
            try:
                roles={c['cable_id']:c['status'] for c in after.cables()}
                self.assertIn('신설',roles.values());self.assertEqual(roles.get('K-002'),'절단')
            finally:after.close()
        finally:store.close()
        print('PASS phase-1 new cable in during view makes the after drawing')

    def test_button_saves_and_opens_new_drawing(self):
        root=self.home/'app';(root/'data'/'projects').mkdir(parents=True)
        old=Store(root/'data'/'projects'/'내도면.sqlite3')
        opened=[]
        class App:
            work_view_test_drawing=code['App'].work_view_test_drawing
            store=old;cloud=None;status=SimpleNamespace(set=lambda text:None)
            def save_current_drawing(self,silent=False):self.saved=True
            def switch_project(self,path):opened.append(path)
            def after(self,ms,fn):fn()
        app=App()
        try:
            with patch.dict(code['App'].work_view_test_drawing.__globals__,{'app_dir':lambda:root}):
                result=app.work_view_test_drawing({})
                self.assertTrue(result['ok'] and app.saved)
                name=result['name'];target=root/'data'/'projects'/(name+'.sqlite3')
                self.assertEqual(opened,[target]);self.assertTrue((root/'scenarios'/name/'before.sqlite3').exists())
                self.assertTrue((root/'scenarios'/name/'gis.sqlite3').exists())
                self.assertEqual(app.work_view_test_drawing({'check':name}),{'ok':True,'open':False,'name':'내도면'})
                self.assertEqual(len(result['cases']),11)
            self.assertTrue((root/'data'/'projects'/'내도면.sqlite3').exists())
        finally:old.close()
        print('PASS HTML button: saves the open drawing, makes a new one in the drawing list and opens it')

    def test_page_has_button(self):
        text=Path(wf.__file__).read_text(encoding='utf-8')
        for token in ('id="tabTest"','makeTestDrawing','showTestGuide',"api('test_drawing'"):self.assertIn(token,text)
        app_text=(Path(__file__).resolve().parents[1]/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("'test_drawing':self.work_view_test_drawing",app_text)
        print('PASS page has the test drawing tab and the program serves it')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():print('::error::test drawing checks failed');sys.exit(1)
