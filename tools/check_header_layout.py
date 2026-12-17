"""V330: 작업도면 HTML 위쪽 헤더가 공유 줄이 보일 때 너무 커지던 문제.

V327 added the share strip (#shStrip) as a 5th child of .app, but .app was still a
4-row grid (auto auto 1fr auto). When the strip is shown (shared drawing), the 1fr
row fell on the header, so the header (and its tab rows) stretched to fill half of
the screen and the map shrank. .app is now a flex column: every bar keeps its own
height and only .body grows, however many bars are shown."""
import re
import unittest

from check_field_survey import wf


def page():
    return wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))


class HeaderLayoutTests(unittest.TestCase):
    def test_app_is_flex_column(self):
        t=page()
        self.assertIn('.app{display:flex;flex-direction:column;height:100vh',t)
        self.assertIn('.app>*{flex:0 0 auto}',t,'bars keep their natural height')
        self.assertIn('.app>.body{flex:1 1 0;min-height:0}',t,'only the drawing area grows')
        self.assertNotRegex(t,r'\.app\{[^}]*grid-template-rows','no fixed row count (extra bars broke it)')

    def test_share_strip_is_inside_app(self):
        t=page()
        m=re.search(r'<div class="app" id="app">(.*?)<header class="top">',t,re.S)
        self.assertTrue(m)
        self.assertIn('id="shStrip"',m.group(1))


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if result.wasSuccessful():
        print('PASS check_header_layout')
    else:
        print('::error::check_header_layout failed')
        raise SystemExit(1)
