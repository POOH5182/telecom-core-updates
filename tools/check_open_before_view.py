"""V360: 도면을 처음 열면 항상 전도면(before)부터 보여요 (지난 보기를 기억하지 않음).

User: 처음 도면 켰을때 기본상태는 전도면 상태로."""
import unittest

from check_view_names import page


class OpenBeforeView(unittest.TestCase):
    def test_start_view_is_before(self):
        t=page()
        self.assertIn("let view='before';",t)
        self.assertNotIn("localStorage.getItem('workview.mode')",t,'old saved view must not decide the start view')
        self.assertNotIn("return VISIBLE[v]?v:'during'",t)


if __name__=='__main__':
    r=unittest.main(exit=False,verbosity=1).result
    if r.wasSuccessful():print('PASS check_open_before_view')
    else:print('::error::check_open_before_view failed');raise SystemExit(1)
