"""V536: server conflict code PT409 (not SQLSTATE 40001).

2026-12-28 the server jammed for an hour: telecom_call raised DRAWING_CONFLICT as serialization_failure
(40001), PostgREST retried that transaction forever, and every other request waited on its lock.
- No cloud SQL file raises serialization_failure; DRAWING_CONFLICT / DRAWING_LOCKED use errcode PT409.
- The client treats PT409 as a conflict (the PC work becomes a 「충돌 보관」 copy, nothing lost) and still
  accepts 40001 from a server that was not upgraded.
All PASS/error lines are ASCII (Windows console)."""
import hashlib
import json
import re
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from check_field_survey import wf

ROOT = Path(__file__).resolve().parents[1]
A = '11111111-1111-1111-1111-111111111111'


def sql_checks():
    for name in ('schema.sql', 'upgrade_drawing_delete.sql', 'upgrade_shared_drawings.sql'):
        text = (ROOT / 'cloud' / name).read_text(encoding='utf-8')
        assert not re.search(r'raise\s+serialization_failure', text, re.I), name + ': 40001 makes PostgREST retry forever'
        assert "errcode='PT409', message='DRAWING_CONFLICT'" in text, name
    shared = (ROOT / 'cloud' / 'upgrade_shared_drawings.sql').read_text(encoding='utf-8')
    assert "errcode='PT409', message='DRAWING_LOCKED'" in shared
    for name in ('verify_drawing_delete.sql', 'verify_shared_drawings.sql', 'verify_permissions.sql'):
        text = (ROOT / 'cloud' / name).read_text(encoding='utf-8')
        assert 'when serialization_failure' not in text, name
    print('PASS sql: conflicts raise PT409, never serialization_failure')


class Jobs:
    busy = False

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def run(self, fn, done, failed):
        result = self.answers.pop(0)
        self.calls.append(result)
        if isinstance(result, Exception):
            failed(result)
        else:
            done(result(self.last) if callable(result) else result)
        return True


def conflict_copy(code):
    assert code in wf.CONFLICT_CODES
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        ctl = wf.CloudController.__new__(wf.CloudController)
        ctl.home = home
        ctl.index_path = home / 'cloud_index.json'
        ctl.index = {'docs': {A: {'name': 'TEST', 'stem': 'a' * 32, 'base_revision': 3}}, 'current': A, 'deleted': {}}
        ctl.current = A
        ctl.lock_session = 'S'
        ctl.access_lost = False
        ctl.retry_at = 0
        notes = []
        ctl.status = SimpleNamespace(set=notes.append)
        ctl.status_label = SimpleNamespace(configure=lambda **k: None)
        ctl.app = SimpleNamespace(update_title=lambda: None, _work_view_html_start=True)
        ctl.editable_idle = lambda: False
        ctl.save_status = lambda drawing_id=None: 'ok'
        payload = b'drawing bytes'
        request = dict(id=A, name='TEST', base_revision=3, operation_id='op-1',
                       sha256=hashlib.sha256(payload).hexdigest(), payload='ZHJhd2luZyBieXRlcw==', _signature='sig')
        wf.cloud_json(ctl.outbox() / (A + '.json'), request)
        sent = []

        def success():
            pending = sorted(ctl.outbox().glob('*.json'))
            req = json.loads(pending[0].read_bytes())
            sent.append(req)
            return {'id': req['id'], 'sha256': req['sha256'], 'revision': req['base_revision'] + 1}

        class Answers(Jobs):
            def run(self, fn, done, failed):
                if not self.answers:
                    raise AssertionError('server called again in a loop')
                item = self.answers.pop(0)
                if isinstance(item, Exception):
                    failed(item)
                else:
                    done(item())
                return True

        ctl.jobs = Answers([wf.CloudError('다른 PC에서 수정된 도면입니다.', code), success])
        ctl.send_next()
        docs = ctl.index['docs']
        copies = [k for k, v in docs.items() if '충돌 보관' in v['name']]
        assert len(copies) == 1, docs
        new_id = copies[0]
        assert ctl.current == new_id, 'the open drawing follows the PC copy'
        assert sent and sent[0]['id'] == new_id and sent[0]['base_revision'] == 0 and sent[0]['sha256'] == request['sha256'], sent
        assert not list(ctl.outbox().glob('*.json')), 'both outbox files handled'
        assert A in docs, 'server original stays in the list'
        assert ctl.open_refused and ctl.open_refused['id'] == new_id
    print('PASS client: code %s -> conflict copy sent with the PC payload, no retry loop' % code)


def main():
    sql_checks()
    assert wf.CONFLICT_CODES == ('PT409', '40001')
    for code in wf.CONFLICT_CODES:
        conflict_copy(code)
    print('ALL PASS conflict code')


if __name__ == '__main__':
    main()
