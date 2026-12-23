"""V382: 확인 필요 목록 「후도면 경로 없음」 줄의 사유 = 전도면 신호 상태.
- 한쪽 OFF(또는 ON) + 다른 쪽 확인 안 됨 -> 「전도면 양단 신호 확인 안 됨」
- 한쪽 ON + 한쪽 OFF -> 「전도면 양단 신호 안맞음」, 양쪽 모름 -> 「전도면 신호 확인 안 됨」
- 양쪽 ON인데 후도면에 없음 -> 그대로 「후도면 경로 없음」
- 후도면 현황 칸 순서: 신호없음/해지 왼쪽, 불일치정리 오른쪽
Prints stay ASCII (Windows console)."""
import unittest
from pathlib import Path

from check_field_survey import wf


def row(n,b,sb='',hb=''):
    return dict(n=n,b=b,a='',bd='',ad='',sb=sb,sa='',hb=hb,eb='',ea='')


class BrokenReason(unittest.TestCase):
    def issues(self,rows_a,rows_b):
        cables=[dict(id='A',role='철거',in_before=True),dict(id='B',role='기설',in_before=True),dict(id='N',role='신설',in_before=False)]
        cores={'A':rows_a,'B':rows_b,'N':[]}
        return wf.work_view_issues(cables,cores)['broken']

    def test_half_off(self):
        out=self.issues([row(1,'4874652','off',['part','x'])],[row(5,'4874652','',['wait','y'])])
        self.assertEqual(out[0]['head'],'전도면 양단 신호 확인 안 됨')
        self.assertIn('OFF',out[0]['text'])

    def test_mismatch(self):
        out=self.issues([row(1,'X1','on')],[row(5,'X1','off')])
        self.assertEqual(out[0]['head'],'전도면 양단 신호 안맞음')

    def test_unknown(self):
        out=self.issues([row(1,'X2')],[row(5,'X2')])
        self.assertEqual(out[0]['head'],'전도면 신호 확인 안 됨')

    def test_both_on_keeps_route_reason(self):
        out=self.issues([row(1,'X3','on')],[row(5,'X3','on')])
        self.assertEqual(out[0]['head'],'후도면 경로 없음')

    def test_page_uses_head(self):
        src=Path(wf.__file__).read_text(encoding='utf-8')
        self.assertIn("i.head||'후도면 경로 없음'",src)

    def test_after_tile_order(self):
        # V382 (user): 후도면 현황 신호없음/해지 왼쪽, 불일치정리 오른쪽
        src=Path(wf.__file__).read_text(encoding='utf-8')
        self.assertLess(src.index("tile('a:off'"),src.index("tile('a:mm'"))


if __name__=='__main__':
    unittest.main(verbosity=2)
