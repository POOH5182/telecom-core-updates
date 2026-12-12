"""V242: a new drawing opens in the HTML 작업도면 at once.

A brand-new drawing is empty, so it used to count as 임시도면 (gis) and the
page said "임시도면 단계라 작업도면으로 볼 수 없어요 ... 기존 프로그램에서 계속".
- empty drawing -> becomes 현장반영 (작업전) by itself, picker reason ''
- a real 임시도면 (with data) -> reason tells to press 「현장반영으로 전환」 (no
  기존 프로그램 hint); the switch runs copy_gis_to_field right away without
  showing the old window
All PASS/error lines are ASCII."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from check_field_survey import code

App=code['App'];W=code['workflow']


class Fake:
    work_view_picker_reason=App.work_view_picker_reason
    work_view_empty_to_field=App.work_view_empty_to_field
    work_view_switch=App.work_view_switch
    scenario_kind=App.scenario_kind
    set_scenario_kind=App.set_scenario_kind
    work_view_drawing_name=App.work_view_drawing_name
    def __init__(self,store,folder):
        self.store=store;self.folder=folder;self.cloud=None;self.shown=0;self.copied=0;self.snap=0
    def scenario_path(self,kind):return self.folder/(kind+'.sqlite3')
    def update_title(self):pass
    def save_current_snapshot(self):self.snap+=1
    def work_view_show_app(self,payload=None):self.shown+=1
    def after(self,ms,fn):pass
    def copy_gis_to_field(self):
        self.copied+=1;self.set_scenario_kind('before');return True


class NewDrawingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.app=Fake(code['Store'](self.folder/'new.sqlite3'),self.folder)
    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_empty_drawing_opens(self):
        self.assertEqual(self.app.scenario_kind(),'gis','empty drawing starts as gis')
        self.assertEqual(self.app.work_view_picker_reason(),'')
        self.assertEqual(self.app.scenario_kind(),'before');self.assertEqual(self.app.snap,1)
        self.assertEqual(self.app.shown,0)

    def test_gis_with_data_switches_without_old_window(self):
        self.app.store.add_node('A',100,100);self.app.set_scenario_kind('gis')
        reason=self.app.work_view_picker_reason()
        self.assertIn('현장반영으로 전환',reason);self.assertNotIn('기존 프로그램',reason)
        self.assertEqual(self.app.scenario_kind(),'gis','data drawing is not changed by itself')
        r=self.app.work_view_switch({'kind':'before'})
        self.assertTrue(r['ok']);self.assertFalse(r['started']);self.assertEqual(self.app.copied,1)
        self.assertEqual(self.app.shown,0,'old window not shown');self.assertEqual(self.app.scenario_kind(),'before')
        self.assertEqual(self.app.work_view_picker_reason(),'')

    def test_picker_page_has_no_old_program_button(self):
        page=W.drawing_picker_document({'token':'T','version':'x','email':'','reason':'r','gis':True})
        self.assertIn('toBefore',page);self.assertNotIn('stayApp',page)


if __name__=='__main__':
    unittest.main()
