"""The sharded release checks must still run every listed check exactly once."""
import re
import shlex
import unittest
from pathlib import Path

import run_release_checks as rrc

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github' / 'workflows' / 'publish.yml'


class ReleaseCheckListTest(unittest.TestCase):
    def setUp(self):
        self.checks = rrc.load_checks()

    def test_every_listed_script_exists(self):
        for command, name, _seconds in self.checks:
            script = ROOT / shlex.split(command)[0]
            self.assertTrue(script.is_file(), f'{command} ({name}) is missing')

    def test_no_duplicate_commands(self):
        commands = [c for c, _n, _s in self.checks]
        self.assertEqual(len(commands), len(set(commands)))

    def test_shards_cover_every_check_once(self):
        workflow = WORKFLOW.read_text(encoding='utf-8')
        count = int(re.search(r'RELEASE_SHARDS:\s*(\d+)', workflow).group(1))
        shard_list = re.search(r'shard:\s*\[([\d,\s]+)\]', workflow).group(1)
        self.assertEqual([int(x) for x in shard_list.split(',')], list(range(1, count + 1)))
        shards = rrc.split_shards(self.checks, count)
        flat = sorted(c for shard in shards for c in shard)
        self.assertEqual(flat, sorted(self.checks))
        self.assertTrue(all(shards))

    def test_publish_waits_for_all_shards(self):
        workflow = WORKFLOW.read_text(encoding='utf-8')
        publish = workflow.split('\n  publish:', 1)[1]
        self.assertRegex(publish, r'needs:\s*checks')
        self.assertIn('python tools/publish_release.py', publish)
        self.assertNotIn('publish_release.py', workflow.split('\n  publish:', 1)[0])

    def test_split_is_balanced(self):
        shards = rrc.split_shards([('a', 'a', 60)] + [(f'c{i}', 'c', 5) for i in range(40)], 4)
        loads = [sum(c[2] for c in s) for s in shards]
        self.assertLessEqual(max(loads) - min(loads), 5)


if __name__ == '__main__':
    unittest.main()
