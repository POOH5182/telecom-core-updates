"""V302: 12C core color order (user, 2026-12-16).

1~12 = 청 등 녹 적 황 자 갈 흑 백 회 연청 연등, then 13번부터 again (n-1)%12.
Checks the FIBER table in every HTML page source (work views + old html view)."""
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WANT=['청','등','녹','적','황','자','갈','흑','백','회','연청','연등']


def names(path):
    s=path.read_text(encoding='utf-8')
    m=re.findall(r"const FIBER=\[(.*?)\]\];",s)
    assert len(m)==1,f'{path.name}: FIBER table count {len(m)}'
    return re.findall(r"\['([^']+)','#[0-9a-fA-F]{6}'",m[0]+']')


def main():
    ok=True
    for rel in ('planning/work_views.py','planning/html_view.py'):
        got=names(ROOT/rel)
        if got!=WANT:
            print(f'::error::{rel}: 12C color order is wrong ({len(got)} colors)');ok=False
        else:
            print(f'PASS {rel}: 12 colors in user order')
    s=(ROOT/'planning/work_views.py').read_text(encoding='utf-8')
    if s.count('FIBER[(Math.max(1,')<2 or ')-1)%12]' not in s:
        print('::error::work_views: core number -> color must repeat every 12');ok=False
    else:
        print('PASS color repeats every 12 cores (13 = first color again)')
    return 0 if ok else 1


if __name__=='__main__':
    sys.exit(main())
