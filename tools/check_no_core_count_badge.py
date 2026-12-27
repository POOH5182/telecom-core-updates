"""V498 (user 2026-12-27: 절단 3코어 철거3코어 이런거 없애줘).

Cable name pill no longer has the 「철거/절단 N코어」 (전도면), 「옮긴 절단 N코어」, 「신설 N코어」 (후도면) count pills.
Other badges (철거 대기, 절체 N, ● 끝 옮기기 필요, 차수 단계) stay."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    t = (ROOT / 'planning' / 'work_views.py').read_text(encoding='utf-8')
    i = t.index('function cableBadge(c)')
    body = t[i:t.index('\n}\n', i)]
    for bad in ("+'코어'", "'옮긴 절단 '", "'신설 '+k"):
        assert bad not in body, 'count pill still there: %r' % bad
    for need in ("'● 끝 옮기기 필요'", "'절체 '+k", "'철거 대기 · 남은 코어 '", 'if(movedCut(c))return null;'):
        assert need in body, 'missing: %r' % need
    print('PASS no core count badge on cables')


if __name__ == '__main__':
    main()
