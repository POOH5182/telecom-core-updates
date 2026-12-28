"""V563 (user 2026-12-28): one path look + small clean-ups.

- Cable / box / 함체 click paths: no dashes, only arrows in the cable's own colour with a white edge (시안 「다」),
  at least one arrow on every path cable (browser checks: check_trace_flow, check_node_dest, check_trace_own_color).
- 후도면 cable priority 1, 2 circles only while choosing / changing the order (browser: check_prio_numbers).
- No lock emoji in front of the spec on path pills (lock marks elsewhere stay).
- 신호확인필요 yellow = #ffd600 with dark text where it is a fill.
- 접속 보기: cable click, then one core -> only that core's numbers red (browser: check_box_font).
Prints stay ASCII."""
import re
import unittest
from pathlib import Path

SRC=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')


class PathArrowLook(unittest.TestCase):
    def test_marks(self):
        self.assertIn("wait:'#ffd600'",SRC)
        self.assertIn("[style*=\"color:#ffd600\"]{color:#1f2937!important",SRC)
        self.assertIn("t=spec+' · '+num,",SRC)
        self.assertNotRegex(SRC,r"t=lk\?'\U0001F512")
        self.assertIn("if(!picking&&!(prioDraft&&prioDraft.node===n.id))return;",SRC)
        self.assertIn("const show=px<150?1:px<380?2:4",SRC)
        self.assertIn("function allTraceNums()",SRC)
        body=SRC[SRC.index('function traceFlow('):SRC.index('const movedCut=')]
        self.assertNotIn("class:'trace-flow",body)
        print('PASS path = own-colour arrows only, prio only while choosing, no lock on pill, #ffd600, core focus')


if __name__=='__main__':
    unittest.main(verbosity=2)
