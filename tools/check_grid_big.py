"""V609 (user 2026-12-31 「함체 옮기는데 한칸한칸이 너무작아. 9칸을 하나로 해줘」):
HTML 작업도면 함체 격자 = 40 -> 120 (가로3 x 세로3, 예전 9칸이 한 칸).
- 화면 격자 무늬, 끌기·새 함체·방향키 모두 같은 GRID(120)를 씀.
- 격자 켜기/끄기 저장 이름(workview.grid40)은 그대로 (사용자 설정 유지).
- 표·파일로 만들 때 간격(BUILD_GRID 40)은 그대로."""
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
src=(ROOT/'planning'/'work_views.py').read_text(encoding='utf-8')
bad=[]
def need(cond,msg):
    if not cond:bad.append(msg)
need('const GRID=120;' in src,'GRID is 120')
need(len(re.findall(r'const GRID=',src))==1,'one GRID constant')
need('function snapV(v){return gridOn?Math.round(v/GRID)*GRID:v}' in src,'snapV uses GRID')
need("pattern',{id:'gridPat',width:GRID,height:GRID" in src,'grid pattern uses GRID')
need('const st=(gridOn?GRID:5)*(big?5:1);' in src,'arrow keys step one GRID')
need(src.count('snapV(')>=6,'drag/add/key use snapV')
need("localStorage.getItem('workview.grid40')" in src,'grid on/off pref name kept')
need('BUILD_GRID=40' in src,'build spacing kept')
need('40칸 격자에 맞춰' not in src and '격자 켜짐 40 ' not in src,'no old 40 text left')
need('격자 켜짐 120' in src,'shortcut help says 120')
for m in bad:print('::error::check_grid_big: '+m)
if bad:sys.exit(1)
print('PASS check_grid_big')
