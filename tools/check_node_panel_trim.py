"""V347: 함체(시설) 패널에 「시설 안 접속」 칸과 「이 보기에서 연결된 케이블」 목록이 없어요 (user request)."""
import re
import unittest
from pathlib import Path

SRC=(Path(__file__).resolve().parent.parent/'planning'/'work_views.py').read_text(encoding='utf-8')


class NodePanelTrimTests(unittest.TestCase):
    def body(self):
        m=re.search(r'function renderNode\(n\)\{(.*?)\n\}\n',SRC,re.S)
        self.assertIsNotNone(m,'renderNode not found')
        return m.group(1)

    def test_no_splice_form_in_node_panel(self):
        b=self.body()
        self.assertNotIn('spliceForm(n)',b)
        self.assertNotIn('bindSplice(n)',b)
        print('PASS node panel has no splice section')

    def test_no_cable_list_in_node_panel(self):
        b=self.body()
        self.assertNotIn('연결된 케이블',b)
        self.assertNotIn("bindList(",b)
        print('PASS node panel has no connected cable list')

    def test_other_parts_stay(self):
        b=self.body()
        for mark in ('midBox(n)','infoForm(\'node\',n)','fieldForm(n)','cmpBox(n)','termBtn(n)','turnBtn'):
            self.assertIn(mark,b)
        print('PASS node panel keeps info, field, survey, mid, turn parts')


if __name__=='__main__':
    unittest.main()
