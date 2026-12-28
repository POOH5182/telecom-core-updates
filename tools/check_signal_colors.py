"""V515 (user 2026-12-27): 신호 ON을 도면과 같은 초록으로 통일. 화면의 모든 신호 색은 SIG_C 한 표에서 나온다
(코어 표 ON 배지·도면 점·현황·절단판정·목록). ON 초록, OFF 회색, 신호확인필요 노랑(검은 글자). Prints stay ASCII."""
import re
import unittest

from pathlib import Path

SRC=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')


class SignalColors(unittest.TestCase):
    def test_one_table(self):
        self.assertEqual(len(re.findall(r'\bSIG_C=\{',SRC)),1,'exactly one SIG_C table')
        m=re.search(r"var SIG_C=\{([^}]*)\}",SRC);self.assertTrue(m)
        t=dict(re.findall(r"(\w+):'(#[0-9a-f]{6})'",m.group(1)))
        self.assertEqual(t['on'],'#16a34a');self.assertEqual(t['off'],'#64748b');self.assertEqual(t['wait'],'#ffd600')  # V563
        self.assertEqual(len(set(t[k] for k in ('on','off','mismatch','errcore','wait','exception','error'))),7,'signal colours all different')
        self.assertIn("var TRACE_SIG_C={'':SIG_C.wait,on:SIG_C.on,off:SIG_C.off",SRC)
        self.assertNotIn('#d00000',SRC,'old red ON colour is gone from the HTML page')
        for mark in ("tag('신호 ON',SIG_C.on)","on:['신호 ON',SIG_C.on]","td.sg-on{color:#15803d","sg-wait","chk:['신호확인필요',SIG_C.wait]"):
            self.assertIn(mark,SRC)
        print('PASS one signal colour table (ON green, OFF gray, check yellow) used by table, map dot, lists')


if __name__=='__main__':
    unittest.main(verbosity=1)
