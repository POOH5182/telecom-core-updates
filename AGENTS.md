# Telecom Core updater project
## V611 / 270101.01v (user 2026-12-31: 「케이블클릭하면 접속보기 안눌렀는데 이 접속보기가 안나오게」「케이블 클릭시 케이블마다 몇C씩 쓰는지 표시」, 예시안 「다」 = 쓰는수/규격 + 막대)
- routeBoxes() returns when route && !route.all (plain cable click, 접속 보기 off) unless `routeBoxCable` (test-only flag, default false).
  접속 보기 on (route.all) boxes unchanged. Old checks that measure cable-route boxes set routeBoxCable=true (check_cable_route_numbers
  after the V611 block, check_trace_flow).
- routeUse() (called before traceNums in draw): g.route-use > g.trace-num.use-pill per route cable, white pill 「u/nC」 + bar (rect.use-bar /
  rect.use-fill) in specColor; pointer-events none. Counts routeUseCounts(): other cables = distinct numbers on that cable in
  routeShow()/route.splices (PORT: skipped); clicked cable = rows with b||a (phase chip → routePhNums length). Hidden when coreOnly().
  Class trace-num on purpose → fixLabels moves it off 함체/labels and hides the plain spec pill (V561). Check: check_cable_route_numbers.
## V610 / 261231.04v (user 2026-12-31: 「함체사이에 케이블 2조가 지나가는데 케이블이 잘 안보여」「원래는 잘보이는데 도면을 축소하니깐 안보임」, 예시안 → 「가로 해줘」 = 가안 축소해도 간격 유지; 3조도 같은 방식)
- Cause: ppath gap P_GAP=26 is in drawing units (shrinks when zoomed out) while cableWidthFit keeps each line >= 8px on screen
  → 2~3 parallel cables merged into one line. Fix (work_views.py JS): parK = parStep(labK) (1 below 26/14 ≈ 1.86x, then 1.2^n steps);
  pgeo(n,k) → screen gap 14px (n>2: bundle <= 36px, gap >= 9px), ends 9px from centre, taper 34px; ppath(...,k) / geoFor use parK.
  applyGeo recomputes every group of 2+ shown cables when parK>1; parK 1 = stored c.geo shapes exactly as before.
  fixLabels sets parK and parRedrawSoon() → one draw() 180ms after the wheel stops on a new step.
- labHover: re-appending the hovered pill could lose mouseleave (pill stuck on long ID) → a one-time document mousemove ends it.
- Check: check_parallel_zoom.py (+ check_view_names harness gets parStep/pgeo + P_*_PX consts). Any new js_fn harness that
  pulls ppath/geoFor must include parStep, pgeo and those consts.
## V609 / 261231.03v (user 2026-12-31: 「함체 옮기는데 한칸한칸이 너무작아. 9칸을 하나로 해줘」)
- HTML 작업도면 const GRID 40 -> 120 (3x3). snapV/grid pattern/arrow-key step/node_add all use GRID, so one constant.
  Snap is absolute (round to multiple of 120), so old nodes on 40 jump onto 120 only when moved. localStorage key
  'workview.grid40' kept (user's on/off). BUILD_GRID (표·파일 만들기 spacing) stays 40 on purpose. Check: check_grid_big.py;
  check_key_move_snap / check_work_cores updated to 120.
## V608 / 261231.02v (user 2026-12-31: 「함체명 읽을때 네모 코어연결정보는 제외하고 읽어」 — screenshot name 「■ 코어연결정보 1543F313#2」)
- The 이름_규격_ID text sat in the same cell as the 「■ 코어연결정보」 label. work_view_strip_label / JS fiStripLabel drop a leading
  label (기호 ■□◆● etc. + 코어연결정보·연결선로·함체 이름/명, spaces allowed) from the parsed name.
- work_view_name_parts_plan also lists 함체 whose stored name only changes by that strip (spec/ID empty = kept) → name_parts_fix on
  open renames + merges 「임시 X». Check: check_file_name_parts.py (label cases + test_label_name_fixed).
## V607 / 261231.01v (user 2026-12-31: 「도면명 수정할수있게」)
- Route rename_drawing {id ('' = open drawing), name} → App.work_view_rename_drawing. Cloud: CloudController.web_rename —
  owner only (row.mine False refused), view-only open drawing refused, other-holder lock refused. Open drawing / never-sent /
  test program: entry['name'] only (+persist, update_title); tick→capture sends it (synced_name != name). Other server drawing:
  jobs.run load → save(same payload/sha, base_revision=loaded revision, note) → cache name+synced_name, base_revision advanced only
  if it matched; status in web_drawings()['rename'] (page polls like delete). Test program never renames other server drawings.
- PC mode: renames data/projects/<name>.sqlite3 + scenarios/<name>; open drawing and default telecom_core refused; value pc=True.
- work_view_prefs_rename(old,new): route_boxes/measures/tally_checks keyed by drawing NAME move to the new name (never overwrite).
  Any new per-drawing pref keyed by M.name must be added there.
- UI: picker 「✏ 이름 바꾸기」 #selRen (canRen) + F2 + prompt(); work page ☰ 더보기 #tabRename + dblclick #fname → renameDrawing()
  (updates M.name/#fname and moves the page's prefs keys). Check: check_drawing_rename.py.
## V606 / 261230.04v (user 2026-12-30: 「이 기본으로 계속 떠있는 이 화면 접을 수 있는」「이 안에 있는 걸 하나도 안 써」 = right panel when nothing is picked)
- body.side-idle (separate from the saved V404 side-off) hides the side panel when nothing is selected. renderSide() → sideIdleUpdate():
  selection/newCable → open (sidePeek reset); selection cleared with sideTab unchanged → sideRest() (sideTab='check', folded);
  any code that opens a tab sets `sidePeek=true` next to `sideTab='x'` (all feature entry points) → stays open; sideShow() = open.
- Fold button / \ key: idle → open (no re-render, typed text kept); open with nothing picked → idle again (no side_off saved);
  something picked → old side_off fold (saved). ☰ 더보기 「오른쪽 칸 열기」 #sidePeekBtn. No feature removed.
- localStorage workSideAuto='0' = always show (old behaviour). Browser checks that click side tabs with nothing picked set it via
  addInitScript (a page that runs localStorage.clear() must set it again). New feature opening a side tab: add sidePeek=true.
  Check: check_side_idle.py (+ check_side_fold updated).
## V605 / 261230.03v (user 2026-12-30: 「도면전체에서 작업차수 찾는법을 모르겠어」 「차수지정했는데 차수별로 보는겡엇는데?」)
- Cause: cable/core phase ops write to the OPEN drawing (scenario_kind), but the 작업도면 read cable tags from `after or before`
  and core r.ph from the 후도면 slot → phases set with 전도면 open never showed when a 후도면 existed (bar hidden, no chips).
  Fix: scene c.phases = workflow.cable_phase_tags_pair(after,before) (union); r.ph = _work_view_phase_join (후도면 slot + 전도면 slot).
  Tally keeps the old cable_tags (tally_tags = cable_phase_tags(after or before)): the union made untagged cores fall back to a
  cable's first tag (check_work_tally test_phase_split).
- Top row 「차수 ▾」 (#phTopBtn/#phMenu, left of search, always shown) → pickPhase (same as bottom bar); label 「차수: 1차 ▾」 purple
  while on; no phases → help text where to set one. phaseFlow no longer needs LIVE. Bottom bar max-width max(340px,100%-660px).
- Check: check_phase_route (top menu + other-drawing phases). Local Linux: check_work_tally test_browser_tab fails on base too.
## V604 / 261230.02v (user 2026-12-29: 「한쪽에서 정하면 그 코어는 자동으로 쭉 차수정해지게 해줘 그 와중에 충돌이 일어나면 진짜 1차 2차 두번작업해야되는경우가 있고. 아님 엇갈리게 되는 경우가 있으니까 추가할건지 오류인지 체크할수있게」; asked before: 「양쪽에서 차수를 정해야돼?」)
- planning/work_phase.py: path = core ID numbers + splices (PORT: skipped) followed through other core IDs (_phase_graph/_phase_component).
  set_core_phase_path / set_cable_phase_path (HTML ops core_phase / cable_phase now call these, return a message string) give the
  phase to the path's other IDs that have none; those are kept in state['project']['phase_auto'] {core_id: phase} so a later change
  or clear moves them too. An ID with ANOTHER phase is never overwritten (counted as 충돌 in the message).
- phase_conflicts(store) (in work_view_phase_info → D.phase.conflicts): per path component, conflict = IDs show different phase
  sets, or an ID shows 2+ cable-derived phases, or an own phase hides a different cable phase (extra). Approved double work = every
  ID owns the same 2+ phases. 'fills' = path with one phase whose other IDs have none.
- phase_conflict_resolve(ids,names,mode): 'set' = every ID owns exactly names (2 = 두 번 작업, 1 = 오류 → 하나만; other phases
  get it in excluded_cores); 'fill' = empty IDs get the phase (auto). pyw op 'phase_resolve'.
- Page: phase bar chip #phConfBtn (red when conflicts) → floating #phConf list (renderPhConf), Esc closes, read-only disables.
  Core-phase rule unchanged otherwise (own beats cable, [[V206]]). Check: check_phase_path_conflict.py.
## V603 / 261230.01v (user 2026-12-30: 「케이블 누르고 가만히 있는데 차수 적는것 밑에 경고등같은게 계속 깜빡깜빡거려 없애줘」 + screenshot of the core edit box)
- Removed the orange `<span class="ed-l">경로 지정</span>` tag from routeTool() (work_views.py). .ed-l is made for the .ed-row grid;
  inside the plain .route-tool div it overflowed onto the 「🧭 경로 지정해서 배치」 button. Could not reproduce a blink headless (no CSS
  animation in the edit box) — the tag was the thing the user pointed at. Button, pick mode box, results unchanged. Don't re-add the tag.
- Check: check_route_tool_label.py.
## V602 / 261229.11v (user 2026-12-29: 「해당 케이블에서 차수별로 나눠서 코어진행방향」 + 「전체에서 해당 차수 작업경로」 + 「케이블 눌러서 해당 차수」, then 「만들어서 바로 넘겨줘」)
- Core phase (JS rowPhs) = row r.ph (core beats cable, already short names) else cable's own phase else 「차수 없음」; rows without ID skipped.
- Cable route: route.ph ('' = all). routeShow() with routeCore==null and route.ph → routeShowFrom(seed = that phase's numbers of the
  clicked cable) = same splices/stops/cables filter as one core; cache key 'ph:'+name in route._core. routeEnds() filters 말단 counts.
  routePanel chips [data-rph] (hidden when every core is 차수 없음) → setRoutePh (clears box pick, row trace). Single core pick still wins.
- Whole drawing: phaseFlow() when bottom bar phaseF is set and nothing else shows (no route/trace/corePick/node route) → cables with
  c.phases ∋ phaseF get route-glow + traceFlow; direction BFS from office (OFFICE_RE) over those cables, other parts start at a
  degree-1 non-RN/가입자 end. Bar chip with a cable route open sets route.ph; showRoute starts on phaseF when the cable has it.
- Gotcha: routePanel has a local `coreHtml` (was `cores`, shadowed the global → TDZ error). Check: check_phase_route.py.
## V601 / 261229.10v (user 2026-12-29: 「함체이름_규격_접속함체ID」, 「함체이름은 다양하니깐 너가 구분」, then 「파일 안에 그 형식대로 넣을게… 코어연결정보 밑에」; straight to main, not test-channel)
- Rule (Python work_view_file_name_parts = JS fiNameParts): split from the END — last `_` part digits only = 함체 ID, before it digits+C = 규격,
  everything before = 함체 이름 (may contain `_`). Strips extension, folder, trailing ` (1)`. Other shapes = None (old behaviour).
- JS fiTableParts(rows): first matching cell in rows up to the 코어ID header (「■ 코어연결정보」 밑), else anywhere; fiGroups sets
  g.name/g.inner/g.finfo. Single file without inner cell → file name parts → else old (system = before first `_`, plain = whole name).
- node_build takes optional spec/hid → work_view_build_commit(spec,hid) → work_view_set_file_details (hamche only, not openEnd, 신설
  keeps old ID, empty = keep) before states (so the after-drawing mirror + undo carry it). bdFinfo state for single/따로 열기.
- 「그동안 안 된 것」: data name_fix = work_view_name_parts_plan(before); page op name_parts_fix once on open (both drawings):
  rename 「X_288C_123」 → X + details, merge 「임시 X」 into it; skipped when another real X exists. Check: check_file_name_parts.py.
## V600 / 261229.09v (user 2026-12-29: 「액셀파일을 넣으면 그 파일 내용 정리와 오류만 쉽게… 쓸데없는 자료 너무 많아」, picked 예시 「가 · 요약 3줄 + 확인할 것만」)
- buildSave success → bdDone={name,file,node,text,again,p:bdPrev} and the side shows bdDoneHtml (instead of the V599 toast + close):
  green 「✓ 잘 들어갔어요」 / red 「⚠ 확인할 것 N건 · 나머지 M줄은 넣었어요」 (N = issues error/conflict; warn only under 자세히),
  3 lines 만든 함체·RN / 케이블 (count·새로·이음·spec·임시) / 코어 (줄·포트·가입자), red cards per error + 「도면에서 보기」,
  「자세히」 fold (rn.line, cable list, 참고), links 되돌리기 (matching log) · 붙여 넣기로 넣기 · 넣은 기록. No drop zone/paste/log on it.
- Closes with 닫기, select() of another item, or the top 📂 button (openBuild clears bdDone → normal panel). bdFile = dropped file name.
- RN port without cable number is NOT an error (another thread: 자료 대기). Check: check_node_build browser (done card).
## V599 / 261229.08v (user 2026-12-29: 「평소에 이 창이 계속 떠있는데 안떠있게」 = right 「📂 파일 넣기」 panel)
- Cause: sideTab stayed 'build' after a save (buildSave set sideTab='build' + bdMsg '✓ …'), so every later renderSide with nothing
  selected showed the panel again. Now: buildSave success → toast 5s, sideTab='work', bdMsg=''. select(k) with sideTab 'build' and
  no table being typed (bdGrid/bdText empty) → sideTab='work'. importFiles with several groups doesn't open the panel (modal only).
  Drop-anywhere on the map unchanged; record/undo via the top button. Check: check_node_build browser.
## V598 (261229.07v, test-channel) RN 포트 「자료 대기」
- User 2026-12-29: RN inner ports not joined are fine when the data is not there yet; join by itself once neighbour RN/함체
  data puts the core ID on a cable. rn_port_waiting(store,node,idx,core_id) = rn_join_plan 'nocable' AND core ID on NO cable
  anywhere AND RN not 철거/절단. Waiting -> rn_ports_info warn '' + wait=True (counts.wait), rn_port_problems skips it (no ⚠
  badge, no 전도면 미완료), file screen state 'wait' (gray 「자료 대기」, not counted as 확인). Core on a cable elsewhere, many
  candidates, 철거 RN = still red. Autojoin unchanged (rn_port_autojoin after every edit). Check: check_rn_port_wait.
## V597 / 261229.06v (user 2026-12-29: 「파일로 함체 넣을 때 짝없는 코어 → 그 라인 빨간색, 안 고치면 입력 안 되게」, picked 「나 · 표 그대로 빨간 줄」)
- work_view_unpaired(store,nid,parsed,rn): row with ≥2 non-PORT cable columns, number in one only, real (non-임시) core id, not on that
  RN's ports (file or drawing) → unpaired (item error). Replaces V589 one-side skip/restore (removed). Applies to first import AND re-import.
- work_view_build_run returns unpaired + src (system file: src_rows/src_cols map clean rows/cols back to raw file cells);
  work_view_unpaired_grid → preview `unpaired=[{r,need,core_id,detail,row}]` (grid row index, empty grid columns).
  work_view_build_commit raises 「짝 없는 코어 N줄…」 when any is left. one_side=False only for practice drawings/tests.
- UI: bdMarkGrid marks grid rows g-bad (red) + need cells g-need (dashed), ✕ (g-del) removes the row, fixed rows g-fixed (green),
  disables [data-act=bdsave]; upHtml red alert + 「빨간 줄로 ↓」; buildSave blocks; batch fiRun marks such groups bad → 「따로 열기」.
- Checks: check_reimport_diff (unpaired tests + browser_unpaired). Old fixtures with intentional gaps (check_branch_test,
  check_breaks_colors, check_file_import) build with the block off.
## V596 / 261229.05v (user 2026-12-29: ②에서 만든 신설이 ④에 없음 → 처음엔 있고, ④에서 지우면 없어져도 됨, ②에서 또 만들면 ④에 생김, ②에서 지우면 ④에서도 지움, ④→② 영향 없음)
- Cause: ④ = identity copy of ③ (= copy of ①); 신설 drawn in ② live only in stage2, so transfer released them ("②의 케이블이나 번호가 ④에 없어요").
- stage_bring_new: ② items not in ① and not in ④ and not in workflow_state 'stage_new_from2' → copied into ④ (facility rows + RN
  port labels, cable rows + empty cores); then stage_after_transfer(only_cables=brought) puts ② FIX cores on them (skips cores
  already FIX in ④), auto_new_apply places the rest. stage_drop_gone: linked items (recorded, or same id in ②④ and not in ①) missing
  from ② → deleted in ④ in one undo group (STAGE_SYNC_LABEL); a facility still holding a ④-own cable is kept.
- Runs from work_view_stage_info in the field pair (work_view_stage_sync_new, backup first, skipped when ④ is done/locked) and inside
  「↻ ②에서 ④ 다시 만들기」. stage_content_sig ignores 'stage_new_from2'.

## V595 / 261229.04v (user 2026-12-29 test 261229.0902 「TEST 261228」: ③에 ①과 같은 게 안 들어가 있음; ④ = ② 작업 + ③에서 바뀐 것만)
- Cause: a new drawing's ③ file (before.sqlite3) already existed EMPTY (saved when switching to ①), and ③ was copied from ① only
  when the file was missing. Now: work_view_stage(→③) copies ① (field_slot_copy) when ③ has no facilities; work_view_stage_fill3_open
  does the same on page load when the open ③ is empty. ③ with facilities is never replaced.
- ④: when step ④ is shown, ②③ have facilities and ④ has none, the page calls 'stage_after' once (sessionStorage workview.st5auto4)
  = ③ identity copy + ② FIX/joins for unchanged cores, changed ones released with reasons. Existing ④ is never rebuilt automatically.

## V594 / 261229.03v (user 2026-12-29: ③④도 만들어져 있어야 · ③→① / ④→② 영향 없게; cancels V593 「비워줘」, test only)
- work_view_stage_legacy_clear REMOVED. work_view_stage_legacy_fill (once per moved folder, marker stage_legacy_filled.txt):
  empty ③ ← newest backup/before_cleared_* (V593) else exact copy of ①; empty/missing ④ ← backup/after_cleared_* else copy of ②.
  Never overwrites a ③/④ with facilities. Exact copies (not field_slot_copy) so ③/④ identities stay paired like ①/②.
- Independence is by files: ①② = stage1/2, ③④ = before/after; work_view_apply mirrors only inside a pair (③→④, ①→②).
  check_work_stages test_steps_do_not_change_each_other edits core/detail/join/signal/position/cable add+delete both ways.

## V592 / 261229.01v (user 2026-12-28: 「대각선이 아니라 가로세로로 우선, 대각선은 후순위」; 2026-12-29: 예시안은 원할 때만, 바로 작업)
- work_view_fit_spot off-axis cost FIT_DIAG_COST=(260 for 45°, 400 other) (was 30/55): bigger than name-zone (≤144) and
  direction (≤220) costs, smaller than on-a-line/crossing (300–900) → axis spots always first unless blocked.
  check_fit_place: test_axis_first (every new line axis-aligned when free). Preview previews/html-시안/V586-가로세로우선/.
## V591 / 261228.59v (V590 test run failed: Korean PASS line) (user 2026-12-28 13:52Z: 기존 도면 전도면→①, 후도면→② + 지금까지 한 것 정식으로)
- stages5_on() is now ON in every build (TELECOM_STAGES5=0 turns it off). tools/run_release_checks.py sets TELECOM_STAGES5=0 by
  default because older checks drive the 3-view page; check_work_stages.py sets 1 for itself.
- Legacy move (work_view_stage_legacy_move, from work_view_stage_info and on switching to ①): once per drawing when ① is missing/empty
  and before.sqlite3 has facilities: copy before → stage1 (meta stage_pair=gis, stage_legacy_moved), after → stage2 if ② empty.
  before/after (③④) are never written; old ①② files go to backup/*_before_move_*; marker file stage_legacy_moved.txt beside them
  blocks a second move even if ① is emptied later. Copies drop stage5_done (steps start not done).

## V589 / 261228.57v (user 2026-12-28: 「기존 함체·RN에 자료 다시 넣으면 어디가 달라지는지만 체크, 내가 최종확인, 같은 건 말 안 해도 됨」 picked 나 한 표; 「처음 넣을 때 맞은편 코어가 안 나와 있으면 생성 안 되게」) — TEST CHANNEL
- work_view_build_run(store,name,table,picks=None,one_side=True): `again` = node already real (not created, not 임시 확정).
  Re-import: work_view_reimport_diffs (keys id|cable|n · detail|cable|n · link|a|b · unlink|a|b · port|label; only cells on
  cables already there, new cables always go in). Preview value: again, diffs, same. Commit op node_build with `picks` list =
  cells to take from the file; _reimport_mark_items flags rows (keep_id/keep_det/nolink/pick_id/relink → work_view_bulk_row),
  _reimport_after cuts picked unlinks and restores unpicked RN ports (+ their joins). No `picks` = old behaviour (test drawings).
  Picking an id conflict rewrites the whole joined component (store._write_core_identity), else 오류코어.
- First import (created/confirmed): work_view_one_side_skip — table with ≥2 cable columns, row with one number only, real core ID,
  not on this RN's ports (file or drawing) → item error BUILD_ONE_SIDE_TEXT, remembered in workflow_state work_view_build_one_side;
  work_view_one_side_restore puts them back when a later RN file brings that ID on a port. Branch practice drawing passes one_side=False.
- Page: rdHtml/bindRd (one table 칸·도면 지금·파일·고르기, kind chips, 「보이는 것 모두 도면/파일」, footer 최종확인 · 도면에 넣기 with
  confirm); fiRun skips existing nodes (「따로 열기」). Check: check_reimport_diff.
## V588 / 261228.56v (user 2026-12-28: 글상자는 회색인데 해당 글상자 연결선은 파란색 그대로) — TEST CHANNEL
- Box-to-box line dims (class rt-dim-line, element opacity .22 so the marker arrowheads fade too) when a box pick leaves it out, or when core focus (allHot) makes both its boxes cold. Lit lines unchanged. Check: check_box_font.

- V587 / 261228.55v (user 2026-12-28 「전도면 현황에서 보류 대신 신호없음/예외」, picked 가; test-channel first): 전도면 tiles =
  완료 (bstate done, bsig not off/exc) · 미완료 (small 「확인 대기 N」/「보류 N」) · 신호없음/예외 (new key d:oe = done && bsig
  off|exc; chips doff/exc always shown). No d:hold tile in 전도면 (hold cores stay in 미완료's 보류 group; 보류 button kept).
  % / 「N개 중 M개 끝남」 unchanged. Done OFF row shows 「해지」 when detail has 해지. Replaces the V565 「OFF in 완료」 rule.
  Checks: check_final_confirm / check_errcore / check_status_list_tidy updated.
## V586 (261228.54v, test-channel) RN 지나가는 코어 자동 연결
- User 2026-12-28: RN has no core details for a core, the same core arrives from both sides (core 1 / core 1) but shows unjoined
  -> join automatically. work_view_open_end_groups now also covers type 'rn' nodes (same V403 rules: real ID on exactly 2
  cables, both free there, not autoSameNumberExcluded, remembered in work_view_open_end_joined, RN file build unjoins first),
  skipping core IDs that sit on that RN's ports. Different/empty IDs never join. Check: check_rn_pass_join.
## V585 (261228.53v, test-channel) RN 차수 색
- User 2026-12-28 picked 시안 2번 (only the 「N차」 badge changes colour): RN_LV_COL 1차 #111827/white, 2차 #7c3aed/white,
  3차 #facc15 with #1f2937 text; unknown = old RN_LV_C blue. Use rnLvCol(lv)/rnLvChip() for every 차수 badge/chip (map badge,
  RN panel chip, 불통 list). Proof: check_rn_second_level browser test.
## V584 / 261228.52v (user 2026-12-28: 「함체를 계속 넣으면 아무데나 자꾸 만들어지는데 기존 구성에서 어울리게 배치」) — TEST CHANNEL
- work_view_fit_spot(store, anchors, prefer, mid, skip_cables) = one place picker for file-made 함체·RN·임시 함체: candidates around
  anchors (16 angles × cable length L·0.75–2.5, L = median real cable length clamped 240–480), scored: node+name zone ellipse
  (150×110), near cable lines (<70), new line crossing old lines, new line passing other nodes, |len−L|, off-axis angle, away from
  the anchor's other joins (prefer). mid mode (split pass-through) = near the midpoint, no length cost, split cable skipped.
- _build_anchor_ids: 연결 접속점 names already on the drawing (real first, then temp); RN-only file → nodes of cables carrying its
  port core IDs (real end of an open cable weighs 3). No anchors → just outside the drawing bbox (_build_new_place).
- _build_open_node no longer uses BUILD_OPEN_ANGLES/radius; temps placed one by one so each avoids the previous. Existing nodes
  never move; 이음 (hole) / 임시 확정 keep the hole spot. Check: check_fit_place (made-up data). Preview: previews/html-시안/V584-새함체자리/.
## V583 / 261228.51v (user 2026-12-28 picked 「가」 top bar: previews/html-시안/윗줄-정리/)
- TEST CHANNEL only (ST5): header.top gets class st5-top. .brand hidden; #fname + #ver moved into .file > .st5-id (name over version,
  'telecom_core · ' prefix dropped), flex order views 1 → tools 2 → actions 3 → file 4 (far right) → #st5Guide 5 (basis 100% = row 2).
  Compact: step padding, hidden 「비어 있음」 small (title + dim keep it), search 96px (170 on focus). <1440px: guide shares row 2 with
  the name box (header stays 2 rows at 1366/1440/1500). check_work_stages browser test asserts the layout + prints header heights.

## V582 (261228.50v, test-channel) 1차 RN 포트 이름 + 넘친 S_P = U_P
- User 2026-12-28: 1차 = I_P→IN, M_P→MP, S_P→SP, U_P→P (rn_port_display level 1, JS rnPortName lv 1; rnPortText also S_P).
- rn_ports_plan: last split stage (S, else M) numbered over spec, NO U_ rows, overflow ≤ spec u → S_P(s+k) = U_Pk (alias kept,
  note). With U_ rows present the old 규격 밖 rule stays (check_rn_ports). Proof: check_rn_second_level (1차 file both orders).
## V581 / 261228.49v (user 2026-12-28: 2차 RN = I_P → IN, M_P → SP, U_P → P · 「M_P만 달라짐」 + 첫 실제 2차 RN 파일)
- Display only (stored labels stay): rn_port_display(label,has_s,level) / JS rnPortName(p,id) use the RN 차수 (rn_levels / n.rnlv, same as the 차수 badge): 2차 M_Pn → SPn, 3차 M_Pn → Pn, 1차 unchanged (M_P·S_P; user not asked yet). rn_ports_info passes the level; rn_impact passes per-RN level; rnPortText also maps M_P.
- 선번조사결과입력 RN 내부 column accepts every alias (rn_port_aliases: I_P1/IP1/IN, M_P2/MP2/SP2 …); size = number of ports.
- Real 2차 file shape: port cell merged A:B (포트 | blank | 상태 | 코어ID | 내역 | 번호) -> _rn_port_rest drops the blank before a state word (rn_port_cells + rn_system_block base detection). Name line with a space / no 국사명 -> if the cable section above names the same 전산화번호, that spelling wins (alias kept in block). Specs 1:8/4RN, 1:2:8/4RN already parsed. Check: check_rn_second_level (made-up data only; never commit the user's file).
## V580 / 261228.48v (user 2026-12-28: 글상자 클릭 시 짝 상자가 어느 케이블인지 확실하게, 시안 「다」) — TEST CHANNEL
- Box pick (routePick) pair = pick + pick.mate: rb-main stroke = specColor(own cable) (navy for RN PORT boxes), white fill; g.rb-chip (rect + text.rb-tag.rb-chip-t = spec) on the box top-left, resized by rbChipFit in fixLabels; dashed line.rb-guide + circle.rb-guide-dot (white, coloured ring) from the box edge to its anchor on the cable.
- Pair cables: path.rb-cable-hi.rb-cable-pair (wider, opacity ~.54) over onward rb-cable-next (glowOp*.6). Onward chain boxes keep the old soft look + text caption. Numbers keep their rule. No pill at the cable (V549).
- Check: check_box_font (pair colours/chip/guide, pair glow > onward).

## V579 / 261228.47v (user 2026-12-28 picked 「가」: 단계 설명 = 단추 바로 밑 한 줄)
- TEST CHANNEL. #st5Guide now lives INSIDE header.top (after #tools, before .actions) as a flex item (flex 1 1 420px, nowrap, ellipsis):
  넣을 것 · 할 일 · 남은 코어 · ✓ 완료하기 (끝나면 text = hover title). Same line for done (green) / again / reopened (yellow).
  st5Fit() shifts it under the step buttons when it wrapped to the second row. Old card row and 접기 (workview.st5fold) removed.
  Ask with a mockup first before any screen-layout change (user rule 2026-12-28).

## V578 / 261228.46v (user 2026-12-28: 「12C 끝을 당겨서 놓으면 끝미정은 없어지게」 + 「절단케이블 당길 때도 그냥 당겨서」)
- TEST CHANNEL. Op 'open_end_attach' {cable,to} -> work_view_open_end_attach (work_views.py): only the openEnd (끝 미정/임시) end moves
  (direct SQL, joins at the old spot dropped), cores/코어ID/내역/신호 stay, openEnd node deleted when no cable is left; RN ports untouched.
  Mirror moves the same cable in the other drawing. RN IN joins by the normal edit tail (rn_port_autojoin_edit, same ID only).
  Reply 'attach' {node,rn,removed}; page: rnInAfterAttach -> joined toast, or RN selected + IN picker (rnFix, rnFixCable = dropped cable).
- Grips (g.end-grip) only on the selected cable (endGrips): 'open' blue, 'cut' orange at both ends of an uncopied 절단/철거 cable,
  'redo' at the moved end of a moved copy in 후도면. Plain drag (no Ctrl) -> startOpenDrag / startCopyDrag; Ctrl+drag on the cable body
  still works. One window.confirm before attach; drop on nothing = no change. CUT_MOVE_HINT = 「케이블 끝 ◎를 끌어 → 새 함체에 놓기」.
  check_open_end_attach (6 tests).
## V577 / 261228.45v (user 2026-12-28: 크기 조절해 놓은 화면 그대로 엑셀로 안 나오고 따로 기준이 있는 것처럼 다르게 나옴)
- TEST CHANNEL. xlsxExport: draw() with xcap, then xcapScreen(cap) reads the finished SVG (after fixLabels) in drawing units via
  world.getCTM().inverse()*el.getCTM(): cable cw-main stroke-width (V553), every visible pill rect+text in g.lab-c (spec colour,
  labSpot place/scale, hidden = none), g.rm-mark spots/scale (rmFit), node symbol scale (labScale ~0.7k), dashed ring, name card
  (measured width, tspans, bar, 철거 tag), node badges (rect followed by text, outside lab-n), path pills. cap.screen=1, cap.zoom=labK.
- xlsx_drawing uses those when present (old fields still work): boxes now drawn AFTER nodes (V550 top), sheet zoom = 100/zoom,
  fitToPage 1x1 A4 landscape, 'none'/url() paints = no fill. check_xlsx_drawing test_screen_sizes + browser asserts.
- Local run needs tkinter: apt-get install python3-tk then xvfb-run -a /usr/bin/python3.12 tools/check_xlsx_drawing.py.

## V576 / 261228.44v (user 2026-12-28: 단계 설명 = 카드 3개 「다」, 단계 완료 = 초록 단추 「가」)
- TEST CHANNEL. Step completion in workflow_state 'stage5_done' of the step's own file (STAGE5_FILE: ①stage1 ②stage2 ③before ④⑤after),
  so it travels with the drawing. Times use microseconds (again = a dep's at/reopen_at later than mine; STAGE5_DEPS 2<-1, 4<-2,3, 5<-4).
- Lock: work_view_apply refuses edits to a done step (stage5_step: 실시간 labels = ⑤) and skips mirror/auto into the other file when its step
  is done; open-time sweeps (takeover_once, off_sync_open, dangling_open) skip a done after file (work_view_stage_side_locked).
  Completing/reopening never empties anything; existing drawings = all not done. Route 'stage_done' {n,on}. check_work_stages (15 tests).

## V575 / 261228.43v (user 2026-12-28: 전도면(GIS)부터 시작, 그 뒤엔 마지막 종료한 단계로)
- TEST CHANNEL (stages5_on). Scenario folder file stage5_last.json {n,at} (this PC, per drawing). Page posts route 'stage_seen' {n}
  each time the shown step changes (only after the boot step, st5Boot); meta stages5.last. Boot: last (0 -> 1); same pair = setView,
  other pair = st5Go (switch + reload). Replaces "도면 열면 기본 보기 = 전도면" in the test program. check_work_stages (11 tests).

## V572 / 261228.40v (coordinator for user 2026-12-28: ①② saved on the server too, before promoting; old program must not lose them)
- ①② ride INSIDE the bundle, never as new zip names (old clients refuse names outside the old CLOUD_FILES): cloud_stage_pack puts table
  cloud_stage_files(name,stamp,data) into the bundle's before.sqlite3 (else working). Older programs keep before.sqlite3 whole (load, edit,
  backup_to back), so the table survives their saves. While ①② are open (working meta stage_pair='gis') the live store goes as stage1 and
  the bundle's working = before.sqlite3 (③), so an old program opens ③. cloud_stage_unpack runs after install / save_drawing_copy writes
  the files: newest stamp from before/working/after/gis -> stage1/stage2.sqlite3, carrier tables dropped. Local import copies stage files.
  Every save, copy, delete archive (drawing.zip), share and server daily copy uses cloud_bundle, so all carry ①②. No DB change (payload
  is opaque); only the 8MB zip cap counts ①② too. Test program still writes nothing (check_stage_cloud fake server + check_test_channel).
- check_stage_cloud.py (old-program round trip = same client with pack/unpack off and the old CLOUD_FILES).

## V571 / 261228.39v (user 2026-12-28: 작업 순서 = ①전도면(GIS) → ②임시 후도면 → ③전도면(현장) → ④후도면 → ⑤실시간 작업; 테스트 프로그램 먼저)
- TEST CHANNEL ONLY: planning/work_stages.py stages5_on() = CLOUD_TEST_CHANNEL (or env TELECOM_STAGES5=1 for checks). Normal build: nothing changes.
- Pairs: meta 'stage_pair'='gis' in the open drawing -> App.scenario_path('before'/'after') = stage1/stage2.sqlite3 (①②); no key = before/after (③④).
  Inside a pair every existing tool works unchanged (kinds stay 'before'/'after'). App.work_view_stage({n}) (route 'stage'): same pair -> page
  only; other pair -> save_current_snapshot + manual_backup + replace_current_from(other pair's before file). ① missing -> empty file;
  ③ missing -> field_slot_copy(stage1 -> before) (③ = copy of ①). Old gis.sqlite3 (임시도면) untouched.
- ① refuses STAGE_GIS_BLOCKED labels (신호 변경·선번조사결과입력·현장 코어 확정 …) in work_view_apply.
- ②: auto_new_plan drops runs whose core is not complete in ① (stage_gis_complete_keys; signals not looked at). FIX = the normal 후도면 최종확인 lock.
- ④: work_view_stage_after_make (route 'stage_after', also first work_view_ensure_after when stage2 exists): after_identity_copy(③) to staging,
  stage_after_transfer(①,②,③,④): ② confirmed cores whose ③ run key + members = ①'s and not broken in ③ keep their 신설 slots, joins, record
  (removed/cleared like _auto_place) and confirmation (still locked); others -> workflow_state 'stage_fix_released' {kept,released[{id,why}],
  detail_diff}; then auto_new_apply. Old ④ -> after_previous_*.sqlite3. Page: #st5Bar on ④ (counts, reasons, two-press rebuild).
- cloud: stage1/stage2 are NOT in CLOUD_FILES/cloud_bundle (checks need bundle == CLOUD_FILES; old clients reject extra names). They stay
  on this PC only (test uploads are blocked anyway). Before promote: decide syncing ①②, and working.sqlite3 holds ① while ①② are open.
- Names: bundled into one module, so never reuse an existing top-level name (STAGE_NAMES belongs to stage_delete; ours = STAGE5_NAMES).
  check_shared_drawings greps the exact guard line `for name in ('core','edit','switch','history')`: add routes on a separate line.
- check_work_stages.py. check_field_path_wins trace order [8,3,3] vs [3,3,8] is flaky (hash order), also on V569.
## V573 / 261228.41v (fix branch fix/promote-button; user 2026-12-28: 단추를 누르거나 말하면 정식으로)
- Test program orange bar #testPromote (admins, M.test only) -> api test_channel promote_info (planning/test_channel.py
  test_channel_promote_info: public GitHub branches/test-channel sha + compare main...sha, merges/[skip ci] dropped, V numbers
  stripped) -> two confirms -> promote_open opens TEST_CHANNEL_PROMOTE_PAGE (.github/workflows/promote.yml, workflow_dispatch:
  owner presses Run workflow; GITHUB_TOKEN pushes test-channel (or input fix/…) to main via tools/test_channel.py promote --from,
  then `gh workflow run publish.yml --ref main` because token pushes do not trigger push workflows). No key anywhere.
- Small fix alone: fix/<name> from main -> tools/payload_merge.py origin/fix/<name> on test-channel (3-way program merge, version
  max+1, label next today) -> promote --from fix/<name> when the user says. .gitattributes union for notes/AGENTS/release_checks.

## V570 / 261228.38v (user 2026-12-28: 업데이트 서버를 따로 만들어 테스트 다 해보고 넘기기; 설치는 관리자만)
- TEST CHANNEL. Branch `test-channel` (normal version rules in its payload). `.github/workflows/test-channel.yml` runs the same
  release checks, then `tools/test_channel.py build` (version 900000+run number, label 「🧪테스트 YYMMDD.HHMM (정식 … 기준)」,
  CLOUD_TEST_CHANNEL=True) -> `publish` to the PRERELEASE tag `test-channel` (never make_latest) -> `verify`. Feed:
  releases/download/test-channel/latest.json. Normal feed, publish.yml and Kakao (listens to 「자동 업데이트 배포」 only) untouched.
- Moving to the normal program only when the user says so: `python tools/test_channel.py promote` (main must be an ancestor of
  test-channel and the payload version above main) pushes test-channel to main; publish.yml then publishes as usual.
- cloud/client.py: CLOUD_TEST_CHANNEL (build flag, or test_channel.json in TELECOM_APP_HOME / program folder). cloud_http refuses every
  request except /auth/v1/token and telecom_call actions in CLOUD_TEST_READ_ACTIONS (profile catalog list load people users shares),
  code 'test_readonly'. Controller: capture/send_next/poll_remote/lock no-ops, save_status CLOUD_TEST_NOTE, test_refresh().
- planning/test_channel.py (bundled >=570): test_channel_install(root, app_folder, python) -> <root>_테스트 with test_channel.json,
  launcher, 실행.bat, update_config (test feed), program copy, 「통신코어도면 (테스트).lnk」. desktop_shortcut_ensure in a marked folder
  uses that name and no 실행.bat takeover. pyw: route 'test_channel' (install admin-only via work_view_is_admin(app), refresh),
  meta test/admin; HTML #tabTestApp (admins), #testBar orange strip + 「↻ 진짜 도면 다시 가져오기」.
- work_view_release_notes reads releases/tags/<tag> for a …/releases/download/<tag>/ feed. Check: tools/check_test_channel.py.

## V569 / 261228.37v (user 2026-12-28: 함체 이름 빼고 빈 곳이 너무 많음 → 예시 「나」, RN·가입자도)
- nameCardW(name) = canvas-measured bold NAME_FS(15) text width + NAME_PAD 8 each side, min 32, max 320 (was max(60,min(230,len*13+22)) with font 12.5). Used by the node card, labName two-line fold (h 42, tspans y+13.5+k*16), routeBoxes solid list, cable-route-number box avoid list and live-badge spot scoring. 철거 tag adds RM_NODE_TAG_W.
- check_name_card_fit. check_key_move_snap 'K box lined up with R box' fails on V567 too (pre-existing, local).


- V568 / 261228.36v (user 2026-12-28: 3-3-8인데 경로 그림은 3-3-3 + 12에 빨간 점; 「가」에서 3번에 다른 내역을 덮어씌우면?):
  work_view_trace_field(store,id,value) (pyw work_view_trace, 전도면 only) re-traces a V566 field-path core along kept slots (incl.
  virtual empty number): pills 12C·8번, no leftover, issues = completion reasons. rowTraceTarget uses r.fb for the empty number.
  field_system_sync(store): workflow_state 'field_system_records' {"cable#n":{id,detail,to,at}} for field_left numbers; called inside
  every 전도면 work_view_apply before and after the action (undo covers it). Row lb shows the record when the number now holds
  another core; record dropped when the number holds that ID again off the leftover list, or the ID is gone. Check: check_field_path_wins.py.

- V567 / 261228.35v (user 2026-12-28, picked 「나」): .dash.tall -> .dash-b flex column, .kpi-list flex:1, .wc-list flex:1
  (no 30vh cap) so the core list fills a dragged-tall 현황 card; normal size unchanged. cfActs: heading .cf-head with
  확정 풀기/최종확인 at the right, bconf text -> title. cfSlots: all slot details equal -> .cf-one (detail once + one
  line 「cable n번 SIG → …」, '-' = 확인 전); different details keep per-slot .mm-sl lines. Check: check_detail_under_row.py.
- V566 / 261228.34v (user 2026-12-28: 시스템 1-1-1/2-2-2/3-3-3, 현장 3-3-8로 넣었더니 8번 양단 안맞음·미완료·끊김 3; user chose 「가」):
  전도면 field 접속 decides the path. completion.field_path_identities(net,options) (kind 'before' only, Network copy only):
  empty number spliced into a one-real-ID piece = virtual that ID (report['field_ids']); when a piece of an ID is complete and another
  piece stops ONLY at 함체 the complete piece passes through, that piece is a leftover (report['field_left']) -> excluded entry
  「시스템상 X · 현장 연결은 C 8번」, not in by_id. work_view_signal_mismatch (before) and _wv_open_stops use the same maps.
  Rows: fb (field ID on an empty number, JS shows it, emptyJoinTag/cmJoin hide 빈 번호 접속 끊기), lb (gray note). Stored values untouched.
  Hand-marked end (V416) X3 case stays a break (leftover must stop where the kept piece goes through). Check: check_field_path_wins.py.
  Next (user asked): keep the system record apart so overwriting 3번 with another core keeps 「시스템상 1123 · 현장은 8번」.

- V565 / 261228.33v (user 2026-12-28, picked 「가」): 전도면 현황 tiles = 완료 · 미완료 · 보류 in one row (.kpis.k3); d:off
  tile removed (replaces V435). kpiCollect d:done now includes done OFF rows. Done chips (kSub when kpiSel d:done) = don / doff /
  exc, always shown (0 too). Done row: OFF = gray dot 「신호 OFF」; 「내역다름」 only on ready && !bsame. 완료 tile small text
  「내역다름 N개」 (bdoneDiff, ON only, hidden at 0); 미완료 「확인 대기 N」 moved under the name too. 후도면 tiles unchanged.
  Checks: check_status_list_tidy / check_final_confirm / check_errcore updated.
## V564 / 261228.32v (user 2026-12-28: 경로 색 통일·「다」 화살표만·우선순위 숫자 숨김·🔒 뺌·노랑 #ffd600·코어 하나만 빨강·글자 % 저장 안 됨)
- traceFlow/traceFlowMid: no path.trace-flow dashes; only flowArrows in specColor(c) with white edge; fitFlowArrows shows >=1 arrow. Cable/box/함체 click paths share the same look (aF=null while nodeRoute is on, so no double band).
- prioMarks only while prioPick or a prioDraft for that node. traceNums text = spec · N번 (no lock emoji). SIG_C.wait='#ffd600' (+ dark-text CSS); other #ca8a04 uses keep their meaning.
- 접속 보기 + core trace (traceSet + traceResult.nums) -> allFocus kind 'core': only that core's numbers red, per number.
- #boxFsVal oninput: saves box_font 600 ms after typing stops (no Enter needed); Escape cancels. check_box_font restarts with a stateful prefs mock + fresh browser.
- Checks: check_path_arrow_look (new); trace_flow/node_dest/trace_own_color/cable_band_unify/work_view_row_trace use arrows not dashes; prio_numbers expects none on a plain click.

- V563 / 261228.31v (user 2026-12-28: 코어 누르면 내역이 위가 아니라 누른 코어 밑에): klPlace(i,clear) moves #klAct right
  after the picked [data-kl] row inside .wc-list (class kl-under, purple left line, :empty hidden); called on row click
  (clears old content) and after renderDash binds rows (keeps it under kpiPick). No pick -> back above the list. Replaces
  the 2026-12-23 V378 "box stays above" note. Check: tools/check_detail_under_row.py.
## V562 / 261228.30v (user 2026-12-28: 36C 와 36C 몇 번 같이 나와 있는 것 수정)
- fixLabels: a cable with a g.trace-num path pill always hides its plain g.lab-c (was: shown unless the path pill moved — V316 rule replaced). labHover skips such cables. Cause it showed: V558 g.sel-top raised the clicked cable's pill over the path pill. check_zoom_labels updated.

- V561 / 261228.29v (user 2026-12-28: 안 끊었는데 끊김, 몇 번이나 말했는데 안 고쳐짐; 빈 신설 번호에 접속이 남아 지울 수도 없음).
  Cause found on the real drawing (another thread, read-only copy): 「코어 접속 (두 케이블)」 joined 신설 n ↔ 기설 at a 함체 and the
  자동 배치 in the same save moved that core to another number of the same 신설 cable -> hand join left on an EMPTY number. V527 stops new
  cases; old ones only mended by 「자동 배치로 고치기」. V552 same-ID sweep can't (기설 number not free).
  Now: after_dangling_plan (planning/after_same_id.py) finds a join holding an empty number q of a cable with exactly one 자동 배치 core
  (not 📌 fixed) on another number of it that has no join at that node -> App.work_view_dangling_open (from work_view_scene) backs up,
  remembers the spot in meta work_view_dangling_tried (outside undo: Ctrl+Z is not redone), and runs work_view_apply('after') with
  auto_new_setting redo_ids (V527 hand_join puts the core back). Core already joined there (user 틀기) -> nothing. why-box: place with
  mend=true + 「빈 번호 접속에 다시 맞추기」 (op auto_new redo_ids). Core rows carry ja (후도면 splice count); table tag 「빈 번호 · 접속 N곳
  남음」; core_clear accepts empty numbers with joins (cuts joins only, no mirror to the other drawing). FakeApp in check_work_views got
  work_view_dangling_open; App calls it via getattr. Check: check_after_dangling.py. Proven on a pre-fix copy of the real drawing: one spot found, mended, da=True; the drawing the user fixed with 틀기 -> [] (left alone).

- V560 / 261228.28v (user 2026-12-28: 취소하고 원래대로): V559 nwork rule REVERTED. 전도면 현황 counts 작업코어 (+RN port
  rows) only again; no 「작업코어 아님」 tag; check_nonwork_at_cut_node.py removed; check_final_confirm / check_status_work_only
  fixtures back to V558. Stored confirmations for those keys are simply ignored (no row). Do not re-add without the user.
- V559 / 261228.27v (user 2026-12-28: 2번함체에 절단·철거 케이블이 붙어 있으면 그 함체 모든 케이블 코어 = 미완료 대상, 작업코어
  아니면 「작업코어 아님」). work_view_during_status: rem_nodes = ends of 철거·절단 cables; every other in_before cable at such a node
  -> its 전도면 core IDs get item(..)['nwork']=True (+nwork_at names) unless work. Before loop counts work OR nwork (btotal etc.).
  work_view_after_status skips nwork-only rows (like V545 rnonly) -> 후도면·실시간 unchanged. JS k2Row line 2 「작업코어 아님」
  (.k2-nw) + tooltip. Partly replaces V487 (kept-cable breaks stay out only when the cable is NOT at a removed-cable node).
  Check: tools/check_nonwork_at_cut_node.py (+ fixtures in check_final_confirm / check_status_work_only).
## V558 / 261228.26v (user 2026-12-28, 접속 보기 follow-ups; V553/V555/V556 work never released alone, all in here)
- routeChain BFS seeds both ways (partner cable + box's own cable). allFocus(): routePick -> {kind:'box'} (wins over the selected cable); allHot seeds only that splice (per number).
- routeRuns never merges across a 12-core unit (either side); routeBoxUnits + routeUnitLines -> place(...,units): one line per unit of the box's own numbers.
- allFrom(): with 접속 보기 + cable/함체 focus, hot cables get route-glow + traceFlow outward (rOn/rFlow), others route-off. autoRoute still skips showRoute while route.all.
- End of draw(): g.route-boxes appended last (V550); its g.route-pick-cable moved back before gL (path under 함체/labels); rb-hot/route-pick boxes moved last in the layer; selected 함체 (g.lab-node + its rn-port/side tags) or cable pill (g.lab-c) moved into g.sel-top above the boxes.
- applyScene() -> allRefresh(): re-asks route all (30ms debounce) while 접속 보기 is on (route?route.all:allWant). Covers edit/undo/redo/auto joins.
- text.rb-tag captions sized 11.5*min(4,labK), re-sized in fixLabels. Check: check_box_font.py.

## V557 / 261228.25v (user 2026-12-28: 함체를 철거로 하면 테두리 검정 → 예시 4번 「다」)
- isRemovedClosure(n) (role 철거, not rn/sub, shape circle_x) → v overridden by RM_NODE_V (outline #0f172a, fill #d1d5db): ring + X black, grey inside; name card bar black + g.rm-node-tag 「철거」 (RM_NODE_TAG_W=44 added to lw, name text shifted +22). Tag g comes AFTER the name text: labName reads NG.children [sh,rc,bar,tx] by position, and moves the tag when the card becomes two lines.
- 전+후도면 dashed ring (rem '7 5') and 임시 dashes unchanged; the role badge above the node (y-58) is skipped for 철거 함체 (tag already says it). Checks: check_removed_closure_black; check_work_view_design looks for "(n.border||'#1565c0')"; check_rn_system_import finds the line by path.cw-main.

## V556 / 261228.24v (user 2026-12-28: 새 버전 알림을 노란 줄에 — 예시 다, 바뀐 내용 한 줄까지)
- #updBell (dark top bar) removed. renderNextBar appends updBarHtml(): div.nb-upd (margin-left:auto) = 「🔔 <ver>」 + span.nb-ut (first title from latest_label after 「—」, else first 「- 」 line of notes; (Vnnn) stripped) + button#nbUpd 「지금 업데이트」 = startUpdate() in one press. Only when updInfo.new and LIVE. checkUpdate re-renders the bar.
- updInfo is a `let` declared far below renderNextBar: updBarHtml reads it in try (TDZ on first render). nb-upd flex-shrink 100 so the change text shrinks first; button/version flex:none. Checks: check_update_dialog (bar text, narrow 900px, one-press update), check_ui_simplify (updBell dropped from top-bar ids).

- V555 / 261228.23v (user 2026-12-28: 72C에서 6번 코어내역을 없앴는데 접속 보기 상자 6↔6이 남아 있음). core_clear now disconnects every
  join of the cleared number (store.disconnect per node -> auto-join exclusion + history, so the V552 open sweep never rejoins) before
  update_core, in both 전도면 and 후도면 (no more 임시코어 left behind in field drawings). Other cable keeps its details. Confirm text says
  the join is cut; one Ctrl+Z restores both. Mirror to the other drawing uses the same clear. check_core_move test_clear_field updated.

- V554 / 261228.22v (user 2026-12-28: 케이블 눌렀을 때 숨김코어 기능 없애줘). V501 empty-row hiding removed from renderCable:
  cabShowEmpty / cabRowEmpty / cabRowsShown / cabEmptyRow / #cabEmpty / .empty-tgl gone, rows = rowsFor(c) (바뀐 칸만 still works), old
  localStorage 'workview.cabEmpty' removed on load. Do not re-add hiding of cable core rows. 288C opens ~<1.5 s in the check.
  Checks: check_cable_all_cores.py (new); check_ui_simplify / check_core_move updated.
## V553 / 261228.21v (user 2026-12-28: 축소하면 케이블이 너무 얇음, 평소에도 좀 굵게 → 예시 「다」)
- cableWidthFit(svg,k) in fixLabels after rmFit: every g.cable path keeps data-sw0/da0; factor f=max(1,8*max(1,k)/sw0(main)) so the main line is >= 8 screen px always (about 2x the old 4 at 100%). cw-line (rim+main) and trace-flow width x f, cw-line dasharray x f (trace-flow dash gap NOT scaled, keeps 26 loop); cw-hit >= 14*k; other bands (sel-glow, route-glow, break...) only >= 22*k.
- Checks that find the cable line must use `path.cw-main` (not stroke-width===cableStyle().w or dash '18 10'). check_cable_min_width.
- Marks count 0 after select(cable)->select(null) zoom-in in tests is pre-existing (same on V551), not this change.
- V552 / 261228.20v (user 2026-12-28: 후도면에서 코어가 쭉 연결은 돼 있는데 함체에서 안 이어짐, 자동연결 돼야 하는 것 아니야?). Cause: 후도면
  same-ID join (V102 after_auto_changed) only looks at facilities touched by an edit, so old breaks stay. planning/after_same_id.py (bundled >=551):
  after_same_id_activate runs once per 후도면 on 작업도면 open (work_view_after_takeover_once loop; meta after_same_id_sweep_v552 only written
  when something was joined, so a clean open stays read-only): after_auto_pairs minus _after_same_id_skip (철거 numbers, mid_state nodes,
  numbers whose splice at that node was deleted by a step still in history). Log workflow_state work_view_same_id_log. Read route same_id_why
  (blocked reasons + skipped + free pairs + log), op after_same_id_join (NOT same_id_join = 전도면 tool) clears autoSameNumberExcluded/Deleted keys
  for the two numbers then store.connect. Page: editBox sidBox (after/during, r.a), bindSid confirm. check_after_same_id; check_mid_splice fixture
  marks the sweep done (its 중접 pick test needs the free same-ID pair).

## V551 / 261228.19v (user 2026-12-28: 접속보기 상자가 RN 이름 뒤에 있어 안 보임 → 최상단)
- Replaces V311 (boxes under 함체 layer): draw() ends with world.appendChild(g.route-boxes) after fixLabels/port tags. routeBoxes solid[] also takes each name card (lw=max(60,min(230,len*13+22)) × y+38..y+70) so auto-placed boxes avoid it; dragged boxes stay.
- check_cable_route_numbers: boxes last layer + clear of name cards. check_key_move_snap: 접속 보기 starts on (V548) -> click only if off.

## V550 / 261228.18v (user 2026-12-28: 「IN」 표가 너무 큼 → 예시 「다」 = 36C 규격 이름표보다 조금 크게)
- RN side port tag (rn-side-tag) = height 26, font 14 (「→ N번」 10.5), arrow tip still n.x+40 (placeRnSideTags unchanged); purple pin (rn-port-pin) = height 26, font 14 too. Cable spec pill is 22 / 11.5 -> ratio ~1.18 at every zoom (both scale k). placeRnPins hh/half 13; if no clear spot it may slide a little toward the RN symbol (to 22*0.7k) before giving up. Check: check_trace_rn_port (ratio 1.1-1.3).

## V549 / 261228.17v (user 2026-12-28: 접속보기 상자 클릭 → 케이블 규격 중복 표시)
- Picked box (V321) drew g.rb-cable-tag (spec pill) at the box line's cable end, doubling the cable's own pill and covering box captions. Removed; line + dot stay. check_cable_route_numbers expects 0 tags.

## V548 / 261228.16v (user 2026-12-28: 접속 보기 기본 켜짐+켜짐/꺼짐 저장, 케이블·함체 누르면 그 코어만 빨간 숫자 — 시안 나)
- prefs box_all (1/0, app whitelist). loadPrefs: only when the prefs reply has a value object and box_all!==0 -> showAllBoxes(true). Button click saves box_all. Button lit = route.all || allWant.
- With route.all, a cable click no longer swaps to the cable route (autoRoute skips; select() keeps route.all for any kind). allFocus() = sel (cable/node) while route.all; allHot() floods route.splices from that cable's / 함체's pairs (adjacency cached on route._adj). Pair 5th flag -> routeRuns bit 4 -> b.hot: hot numbers #dc2626 (tspan.rt-hot), others pale (rt-cold), boxes with none g.rb-cold opacity .3, hot boxes g.rb-hot red rim. Broken (bad) items get 「✕」 only while focused. Empty click (sel null) = all blue.
- showAllBoxes ignores a route reply without splices (old test mocks). Big drawing (120 함체, 144C all spliced): route all 0.6s, draw 0.2s.
- Check: check_box_font.py (red/pale/faded, node click, empty click, ✕, start on/off by saved box_all).

- V547 / 261228.15v (user 2026-12-28: 「맞는 것 모두 확정 없애」). Removed #afAllTop (후도면 summary green bar, whole bar gone) and
  #afAll (af-groups row now 「하나씩 최종확인」 text) + afConfirmAll. One-by-one 최종확인 and V373 lock unchanged; 실시간 작업
  「작업완료 모두 최종확인」 (lvConfAll) not touched. Do not bring a bulk confirm back. Check: tools/check_after_lock_bundle.py.
- V546 / 261228.14v (user 2026-12-28: 후도면에서 끌어 옮겼는데 도면에 바로 반영 안 됨 + 11490404 미완료). After #cmGo success: rowTrace=null,
  traceSet cleared, draw(), traceRow(c,to) (the old number's trace stayed). Move menu in 「내역만」 with joins on the old number shows .cm-cut
  warning (path breaks, links listed). Checked: 접속도 같이 swap keeps RN PORT joins (PORT:<rn> splice follows to the new number).
## V545 / 261228.13v (user 2026-12-28: 전도면 RN 내부에서 배정 안 된 IN 코어가 후도면에서 자동으로 완료, 작업대상 코어도 아니었음)
- Not a real join: the V439 rnport row (work_view_rn_undone, added only for 전도면 미완료 「RN 내부 안 이어짐」) entered
  work_view_after_status scope; its 후도면 comp = the same lone port -> terma==termb -> ready -> 완료. work_view_rn_undone now sets
  rnonly=True on rows it creates and on non-work rows it pulls in (bstate was ''); after_status skips rnonly rows, so 후도면 현황
  and 실시간 작업 (live_work_status uses afterst rows) leave them out. 전도면 unchanged. Check: tools/check_rn_port_not_work.py.

## V544 / 261228.12v (user 2026-12-28: 코어연결도보기 글자 2000%까지 + 접속보기를 되돌리기 옆에 — 시안 나)
- 「코어연결도 보기」 (#allBoxes, same id) moved out of ☰ 더보기 into header .actions span#connPair, left of #undoPair; text 「접속<span.ct> 보기」 (ct hidden <=1420px), class on = blue while route.all. No 「코어연결도 보기/끄기」 text left on screen.
- #boxFs (가− input% 가+) sits in #connPair, shown only while route.all (renderAllBtn; draw() also calls it in try). <=1640px it floats just under the button (absolute) so the header stays one row down to 1366 (search 80px <=1420).
- BOX_FS_MAX 2000 (prefs clamp 60..2000 in app). boxFsStepUp/Dn: 10 to 200, 50 to 500, 100 to 1000, 250 above. #boxFsVal is an <input>: Enter/blur = set (clamped, rounded to 10), Esc = cancel, Up/Down = step, dblclick = 100.
- xlsx_drawing box font cap 30 -> 400pt (2000% = 200pt). Check: check_box_font.py (steps, typed, 2000% box size, xlsx 200pt, top row at 1920/1500/1366).

- V543 / 261228.11v (user 2026-12-28 picked the words): 후도면 「절단 · 옮기기 전」 badge + selected cable (sel.id===c.id) -> hint pill
  CUT_MOVE_HINT 「Ctrl + 케이블 끝을 끌어 → 새 함체에 놓기」 (vertical cable: right of the badge; horizontal: under it). Drawn as g.cut-hint
  inside the label L, left out of the pill size (labBB) and cloned after layout into g.cut-hint-top on the top layer with L's transform
  (above 함체). Gesture = Ctrl+mousedown on the cable grabs the nearer end -> drop on a 함체 = cable_copy_to. check_cut_move_hint.
## V542 / 261228.10v (user 2026-12-28: 「수정 가능」 -> 「수정 모드」, 그 왼쪽에 되돌리기 — 예시 2번 글자 단추)
- Header .actions: span#undoPair (#undoBtn 「↶ 되돌리기」, #redoBtn 「↷ 다시 하기」, text in span.ut hidden under 1520px) left of #mode-badge. Click = undoRedo() (same as Ctrl+Z/Y). Badge text 「수정 모드」 (both places + footer); no 「수정 가능」 left.
- Dim state: scene `hist` = {before|after: workflow.work_view_hist_state(store)} (same pick as Store.undo/redo); App.work_view_scene_build adds it AND the scene dict return must carry hist=. renderUndo() runs in renderHeader and after shApply; hidden when !LIVE or share strip on (보기 전용). Dim click does nothing.
- Search box narrows (140px <1700, 100px <1420) so the header stays one row down to 1366. Check: check_undo_buttons.py.

## V541 / 261228.09v (user 2026-12-28: 케이블 자체가 12C 이하 빨강·36C 파랑·72C 초록·144C 분홍·288C 갈색 — 무조건 규격 색)
- Cause: legend 「색: 상태별」 was saved in prefs (color_mode role) -> lines by status (기설 blue, 절단 red); and pills used ROLE_C for 기설/절단 even in 규격별.
- Now `const colorMode='spec'` (switch #lgColor removed from legend, prefs.color_mode ignored; server prefs key kept harmless). Spec pill lc = specColor(c) for every state (selected = navy). Marks/dash/「신설」 text distinguish states. Do not bring back status colours for cable lines/pills. Check: check_spec_colors_always.py (all states x sizes, 3 views, zoomed out, saved role ignored).

## V540 / 261228.08v (user 2026-12-28: 축소하면 「IN」과 다음 케이블 「12C · 1번」·함체 이름표가 겹쳐 안 보임)
- fixLabels: after obs (함체 기호·이름표·rm-mark) is built, every g.trace-num path pill that hits obs, a port badge (g.rn-port-pin / g.rn-side-tag) or another path pill moves along its own cable with labSpot (data-cid set = data-cable), same as V398 spec pills; a moved pill hides that cable's lab-c (spec is in the pill). Path pills + badges go into keep so spec pills avoid them.
- placeRnPins: starts right outside the RN symbol (30*0.7k), marches along the cable until clear of BOTH end facilities' real name cards (folded/zoomed size) and the far symbol; no room -> beside the line; else at start. Node groups now carry data-id. Check: check_trace_rn_port (zoom x1.6/x2.5 no overlap).

## V539 / 261228.07v (user 2026-12-28: 신설 케이블은 기설과 색 똑같이 + 규격 앞에 「신설 12C」)
- newTag(c) = '신설 ' when roleOf(c)==='신설' and not movedCut; text0(c) = newTag + spec + =LOT= is THE spec label text (main pill text, hover full, traceNums pill 「신설 12C · 1번」 and its title, rmSpots pill width, xcap label). 신설 line = specColor(c) with NEW_DASH (both cableStyleRole places), pill lc = specColor for 철거 and 신설. Legend role item 「신설 (규격 색·점선)」. Stage 신설완료/철거대기 unchanged. Check: check_new_cable_label.py. (check_after_check browser test already failed on main before this - not related.)

## V538 / 261228.06v (user 2026-12-28: 축소하면 RN 옆 「IN」 글씨가 너무 작아 안 보임)
- RN right-side port tag (rnSelTag not-pin: picking orange / not linked red / done fallback) = g.rn-port-tag.rn-side-tag[data-node]; placeRnSideTags(k) (called from fixLabels next to placeRnPins) scales it k (same screen size as 함체 names) and pushes it out to n.x+46*0.7k so the grown RN symbol / red focus ring never covers it. Drawn coords unchanged (left n.x+40, centre n.y). Purple pins already scaled (V506). Check: check_trace_rn_port.

- V537 / 261228.05v (user 2026-12-28: 전도면 현황 미완료 압축 = 코어연결 안 된 것 · 신호 안 된 것, 사유 따로 + 문구 바꾸기). Display only.
  Before d:undone groups K2_GB/K2_ORDB via k2Ord: fix 「연결 안 됨」 (bbrk/brkon/sys/rnport; reason k2Stop or 「RN 포트 연결 필요」
  + signal word when also unsettled, e.g. 「끊김 · 한쪽만 ON」, sys -> 「신호 미확인」) -> sig 「신호 미확정」 (half, halfoff, chk, mix)
  -> ok 「확인 대기」 (reason 「연결됨 · 양쪽 ON」/「양쪽 OFF」/「예외」) -> hold 「보류」 own group last. k2Stop: numeric name ->
  「N번 함체에서 끊김」. bagain -> k2EndChg: only changed ends 「끝 함체 바뀜 · 3 → 4」. After view groups unchanged.
  Check: tools/check_status_list_tidy.py (+ check_final_confirm row text 양쪽 ON).
- V536 / 261228.04v (user 2026-12-28: server Unhealthy, 2,598/2,600 Postgres errors). Cause: telecom_call raised DRAWING_CONFLICT /
  DRAWING_LOCKED as serialization_failure (SQLSTATE 40001); PostgREST 14 retries 40001 forever (Supabase KB "infinite transaction
  retries"), so one stale save (08:55 KST) looped every second and every other request waited on its advisory lock. NEVER raise 40001
  (or 40P01) from our SQL: conflicts use errcode 'PT409' (HTTP 409). Live dispatch patched 09:47 KST (old def saved in
  telecom_backup.function_defs); repo SQL + verify files match. client CONFLICT_CODES=('PT409','40001') (old servers). Server extras
  (cloud/upgrade_self_heal.sql, applied): pg_cron telecom-heal-stuck every minute ends PostgREST requests running >3 min / idle in
  transaction >2 min (log telecom_private.server_heal_log); telecom-daily-copy 04:00 KST refreshes telecom_backup.*_daily. Snapshot
  telecom_backup.*_20261228 taken before the fix. .github/workflows/server-watch.yml: every 30 min read-only check, KakaoTalk only on
  state change. Check: tools/check_conflict_code.py.
- V535 / 261228.03v (user 2026-12-28: 더보기에 사용자관리가 없어졌어; Supabase DB was unhealthy). admin_users: when the server call
  fails for an admin (cached profile role), return {admin:True, rows:None, error} instead of raising, so #tabUsers/#usersBtn stay visible
  with an orange 「!」 and the panel says the server is not answering (keeps the last loaded list if any). Check: check_user_admin.py.
- V534 / 261228.02v (user 2026-12-28: 사용자관리 승인대기·차단이 상태가 아예 안 바뀜). Client path verified end to end (real
  WorkViewServer + page + fake server) = works, so cause is on the live server (not visible from here). admin_set now re-reads 'users'
  after set_status and raises a clear error if the status did not change (shows server answer); server errors keep their code;
  page shows the failure in red + alert(). Check: tools/check_user_admin.py.
- V532 / 261227.58v (user 2026-12-27: 「최종완료된 코어의 위치를 바꾸고 싶을 땐 자물쇠 풀어야 가능하게」 + 🔒 on the path). Replaces the
  V373 "user edit unlocks + notifies" rule. work_view_after_lock_sigs(store) = {key: ((slot,idkey)...), name} of confirmed cores whose
  single piece == saved path; work_view_after_lock_check(pre,store) raises WorkViewLocked(ValueError) ending "[[lock:k|k]]" when a
  still-confirmed core's sig changed. work_view_apply: pre_lock before the after-target action, check inside the action (rollback =
  nothing changed, whole batch refused); 전도면 edits: after side checked (pre_other) -> after part not applied, note carries the tag.
  Skipped for 작업정책: and OFF_SYNC_LABEL. Detail/signal edits are not in the sig. Undo not guarded (stack order keeps it consistent).
  JS api() strips [[lock:..]] from error/note and opens lockBox (🔓 자물쇠 풀기 = after_confirm on:false). 🔒: afLockRow(id), trace pill,
  core card (ccLock), doneCell final, afTag. check_after_endchg_lock test_lock_blocks_until_unlocked.
- V531 / 261227.57v (user 2026-12-27 first image = cable table 「연결」 미완료). work_view_after_table_sync(data) (called in
  work_view_scene_build right after afterst): for every afterst row, slots in apath with a core ID and da not None get dk 'final'
  (state done) / 'conn' (ready) + da True, or da False + 현황 why; stops['after'] drops ready/done keys. JS doneCell(d,reason,dk)
  shows 최종완료/연결완료. Old completion_report untouched (it keeps retired cut cables in degree -> 3 = transit, and flags the leftover
  join to an empty cut number) — numbers outside afterst keep it. check_after_endchg_lock test_cable_table_and_dots_follow_status.
- V530 / 261227.56v (user 2026-12-27: 「연결완료 상태에서 최종완료처리까지 돼야 내가 코어배정한 게 픽스돼서 안 움직이게」, 「픽스한 거에서
  움직이면 다시 완료상태나 미완료상태로」). work_view_after_status 'dest' branch: no split and _wv_real_ends(ga,terma,termb) (every
  후도면 end = 전도면 end, rn/sub, terminal_marked, or <=1 live cable there; >=2 ends) -> ready=True + row['endchg']={b,a} + why
  「연결완료 · 끝 함체 X → Y · 최종확인 필요」; else 'dest' as before; RN swap miss clears endchg. JS: afTag 최종완료 / 연결완료,
  afReadyRows excludes endchg (no bulk confirm), afEndRows group 「연결완료 · 끝 함체 바뀜」, k2 ok group label in a:undone.
  work_view_after_locked_slots(store): slots (+ports) of confirmed cores whose current single piece == saved path. Skipped by
  work_view_copy_autojoin, work_view_mirror_links (after_link_fix/V499/V525), mid_apply + _mid_far_join, rn_port_autojoin.
  auto_new already keeps them (auto_after_locked). User edits still move them -> again. check_after_endchg_lock.
- V529 / 261227.55v (user 2026-12-27: 작업중 표시 원래 주황 -> 다시 주황 + 작업중 표시와 글자 겹침). LV_ON_C back to #f97316 (node ring,
  node badge, cable 🔧 badge); own-colour band + white/green ✓ 작업 끝 unchanged. Node live ring = g.lv-node (local coords, translate+scale),
  node badge = g.lv-node.lv-nb in the top g.lv-badges layer; lvPlace sets both to scale max(1,labK*.7) = same as the node group (sn).
  lvNodeLay(id) gives badge width / centre / ring radius: 🚧 imp-work-node goes right of the badge, tally/turn (left) and brk/mid (right)
  badges go outside the ring. Cable badges also avoid lv-nb / imp-work-node / tally / brk / mid / turn / term badges. check_live_badges.
- V528 / 261227.54v (user 2026-12-27, TEST 261224: 1-2-3-4 -> 2-3 절단, 끝 3->4 (1-2-4-3); 111/222 same numbers but 미완료, red
  dots at 2 and 4). Read the drawing: first copy deleted (its node-2 joins went with it), 2-3 set 기설 and back to 절단, second copy
  had no 후도면 splice at 2 to move; 4 was never joined (manual rule). work_view_copy_autojoin(before,after,dry): for every
  CABLE_COPY_KEY copy, at both its end 함체: copy number with a real ID, unjoined there -> join to the single other number at that
  함체 (cable not 철거·절단, unjoined) with the same ID; skip 0/2+ candidates, editLocked node, pairs deleted or undone in history.
  conn-only (read-only stores ok). run_auto runs it (label COPY_AUTOJOIN_LABEL) after auto_new/mid, before off_sync(True);
  work_view_off_sync_open also triggers on a dry hit (old drawings once). work_view_cable_copy_to far-end splices: DELETE+INSERT
  instead of UPDATE (splices rows are all key columns -> Store.undo _update_row built "SET WHERE" and Ctrl+Z of a copy failed).
  Remaining in TEST 261224: 111/222 미완료 「전도면과 다른 곳으로 이어져요 · 전도면 끝 4 · 후도면 끝 3」 (path end moved) + a leftover
  후도면 splice at 3 between 3-4 and the empty cut number. Check: check_copy_autojoin.py.
- V527 / 261227.53v (user 2026-12-27: 후도면 11490404 번호는 다 이어진 것 같은데 끊김 표시): real break - 신설 자동 배치 re-planned
  and moved the core C8d5 5 -> 1 while the user's 코어 접속 (36C 1 <-> C8d5 5 at 임시 1744X112) stayed; join() skipped silently.
  new_cable_auto.auto_new_plan: hand_join(run,nid,p) = a 신설 number joined by the USER (not in any record's add = tool_joins) to the
  run's 기설 end, empty or same core, no other splice. Such a number is freed from busy for that run, end_info makes it hard
  (weight 1e7), and the 'manual' end check lets it through. Tool-made joins don't count (다시 배치·고정 풀기·우선순위 unchanged).
  「자동 배치로 고치기」(redo_ids) mends cores already moved. Check: tools/check_auto_keeps_user_join.py.

- V526 / 261227.52v (user 2026-12-27: 케이블내역에서 코어ID가 3줄 4줄로 나옴 -> 가로로 쭉). Cause: .cid word-break:break-all let the
  long 코어내역 squeeze the 코어ID column. Cable core table (renderCable, all views) th/td get class cid1 = white-space:nowrap +
  word-break:normal; .sub tags/errors under the ID still wrap. Keep the cable-table 코어ID on one line. Check: check_core_id_one_line.py (browser).
- V525 / 261227.51v (user 2026-12-27, TEST 261224: 2-3 절단 끝을 3->4로 옮긴 뒤 3에서 3-4를 이었더니 후도면 3-4 내역 없음).
  Cause: the 전도면 join promoted 111/222 into 3-4 (전도면), the V483 mirror saw both 후도면 numbers empty (the cut 72C's cores
  had moved to the copy) and left it. work_view_mirror_links: both empty and exactly one side 철거·절단 in the target -> the
  staying side gets the 전도면 코어ID·내역·신호, no join to the empty cut number; skipped when the number has a 내역 or
  _wv_slot_had_value (history_events ever held a 코어ID there = emptied by user/rule/move). Same branch drives after_link_fix
  on page open, so drawings already broken are filled once. OFF cores are emptied afterwards by V493 off_sync (run_auto).
  The copy and 3-4 stay unjoined at 4 (미완료 「같은 코어ID 경로가 2개로 끊어짐」) until 코어 접속. Check: check_cut_moved_join_after.py.
- V522 / 261227.48v (user 2026-12-27 「1번해줘」 = 전도면 최종확인도 끝단 바뀌면 다시 확인, like 후도면 V373). work_view_core_paths(store[,keys])
  = {key: {path: sorted "cable#n" of every cores row with that ID, ends: sorted 함체 names where a number has no splice (PORT: joins =
  end)}}. work_view_confirm_set(on) stores path+ends (re-confirm with a new path rewrites the entry). work_view_during_status(...,paths)
  (caller passes work_view_core_paths(before)): key in conf with a saved path != current -> bagain/bwas/bnow, bstate undone, bready+1
  when bsig ready/off/exc; auto 완료 rule untouched (it only applies to keys not in conf). Old entries without path: never 'again';
  scene bconf_fill = count, page fillConfirmPaths -> op confirm_path_fill (work_view_confirm_paths_fill, light) once. JS k2Info: bagain ->
  ok group (ready/off/exc) or fix group, why 「다시 확인 · was → now」; tooltip 「끝단 바뀜」. Rename/move = same path.
  ALSO: the page data dict at the end of work_view_scene_build lists keys explicitly - V483's after_link_fix was missing there (page-open
  fix never ran); now after_link_fix and bconf_fill are passed. New scene keys must be added to that dict. Check: check_final_confirm_path.py.
- V521 / 261227.47v (user 2026-12-27 "2번": 실시간 작업 주황 띠도 본래 색 띠 + 배지). drawLive cable item = cableBand(c,g,'lv-cglow on|done')
  (+ on: path.lv-cflow stroke traceDark(own), dash 14 12). Badges only tell states apart: LV_ON_C navy 「🔧 작업 중」, LV_DONE_C
  white/green 「✓ 작업 끝」 (lvCableBadge -> g.lv-badges). lvPlace(k) runs at the END of fixLabels (after label moves): scores spots
  perpendicular at .5/.35/.65 of the cable, real lab-c / rm-mark boxes (screen->world) never overlapped, nodes/name cards after.
  lv-layer is inserted before the labels layer. Node rings keep LV_ON_C/LV_DONE_C. check_live_badges.
- V520 / 261227.46v (user 2026-12-27: 옮길땐 전 내역과 바꿀내역 알려주고 최종동의필요). Read route core_move_preview
  (App.work_view_core_move_preview -> workflow.core_move_preview: before/after of n and to for both ways joins/only, links texts
  '함체 · spec (ID) N번', swap, field, other {name,exists,follow=core_move_mirror_ok}). openMoveMenu loads it (cmPrev), table
  지금(전)→옮긴 후 with .cm-d marks, mode buttons [data-cmm] repaint only, save only via #cmGo (「✔ 이대로 옮기기」). check_core_move.
## V533 / 261228.01v (user 2026-12-28: 후도면 옮긴 절단도 빨간 별 + 선택 테두리 색 = 규격 색 + 한쪽으로만 이어지면 그쪽으로만 화살표 + 철거 케이블 검정 말고 본래 색)
- 철거 cable line = specColor(c) also in 「색: 상태별」 (cableStyleRole) and its spec pill lc = specColor (ROLE_C 철거 #424242 no longer used for the line/pill; X marks keep identifying 철거). Legend role item 「철거 (규격 색) ✕」. Excel export label_fill unchanged.
- rmMovedKind(): moved cut mark = 'cut' (red) in 후도면, 'moved' (yellow) elsewhere; legend rmKey(rmMovedKind()). Line/role colours unchanged.
- Highlight bands/dashes use specColor(c) (not cableStyle(c).color) in every place: cableBand, trace-glow, traceFlow colours, box-pick rb-cable-hi, nodeRoute flow, live lv-cflow. Never cableStyle(c).color for highlights (check_after_star_band_dir asserts absent).
- traceDirs: clicked cable k = first of the path -> from entry (flows toward next cable), last -> from exit (toward previous), only cable or middle -> 'mid'; cores disagreeing on the clicked cable -> 'mid'. routeFrom: clicked cable with splices at only one end flows toward that end; none/both -> 'mid'. check_trace_flow updated (K one way; wait 200ms before reading box-pick arrows - SMIL timing), check_cable_copy_drag (after stars red, ignore halo #f6f8fb).

## V524 / 261227.50v (user 2026-12-27: X 크기가 다 다름 — 기존 작은 것을 키워야 하는데 큰 부호를 하나 더 추가한 것 같음)
- Cause: V517 rmFit shrank each mark separately (k, .7k, .5k, world) near facilities -> big + tiny marks on one cable.
- Now rmFit(svg,k) re-places marks per cable on every fixLabels: rmSpots(c,line,L,s,k) (removalMarks = rmSpots(...,1,1)) avoids the visible spec pill (short spec width, scaled k), badge, end name cards (scaled k), facility symbols (34*max(1,.7k)) with radius MARK_R*s, spacing 150*k. s = first of [k,.7k,.5k] (min 1) where the cable has any spot; ALL marks of that cable use that s; no spot -> no marks (never tiny). Old marks are removed and redrawn (before the transparent hit path). Check: check_removal_badges (same size per cable at every zoom step).

## V523 / 261227.49v (user 2026-12-27: X 겉 동그라미 없애기, 절단도 똑같이 -> 예시 「나」)
- rmGlyph draws NO circle: X (±10, stroke 4.6, round) / star(15,6.4) (edge #111 1.6) over the same shape in halo colour RM_HALO '#f6f8fb' (X stroke 10, star stroke 6). RM_BADGE = {x #111, wait #64748b, cut #ff1744, moved #facc15}. MARK_R 17, rmFit radius 17. Legend rmKey scale .58. Positions/count/zoom rules from V517 unchanged. Do not bring back the round badge. Check: check_removal_badges (asserts no el('circle') in rmGlyph).

## V519 / 261227.45v (user 2026-12-27: 케이블 강조는 다 똑같은 식으로 = mockup 3 everywhere)
- cableBand(c,g,cls) (after traceDark) = cableStyle(c).color band (TRACE_C glowW/glowOp). Used for route-glow (cable click + 코어연결도
  route.all), nr-glow (함체 코어 길, one band, flow traceDark), rb-cable-hi (box pick; pressed band x1.15, onward x.8; flow traceDark), route-pick
  (경로 지정), rn-pick-glow (RN 포트 케이블 고르기; line own colour +4, no dash), sel-glow (selected cable, label navy), hit-glow (찾기).
  Line = st.color always, +2 when highlighted. g.cable.route-off (not labels) opacity .14. Box tags rb-cable-tag navy. nr-pill swatch = stopped
  cable own colour. route.colors from the server only decide membership now. Unchanged on purpose: hasBad red, 작업 중 stripes, live-work
  orange/green, signal colours, 연결도 box blue (HL_C). tr.rn-fix-on light blue. Checks updated: node_dest, rn_system_import, box_rn_port,
  trace_flow; new tools/check_cable_band_unify.py.

## V518 / 261227.44v (user 2026-12-27 picked mockup 3 「케이블 본래 색 살리기」 for the core path; V517 was another thread's 철거·절단 badges)
- var TRACE_C {glowOp .32, glowW 26, pill #1e293b, fade .14} + traceDark(hex,f=.55). Trace band (path.trace-glow) stroke = cableStyle(c).color,
  flowing dashes/arrows = traceDark(that colour), traced line +2 px, non-traced cables get .trace-off (opacity .14). Pill 「● 12C · N번」, RN
  rn-port-pin and core card border/ID = #1e293b. No purple on the core path any more (cable-click route colours from the server unchanged).
  Checks: tools/check_trace_own_color.py; glow counts in check_esc_step_back / check_field_inbox / check_work_view_row_trace now use .trace-glow.

## V517 / 261227.43v (user 2026-12-27: 케이블 철거표시 별표가 너무 작음 -> 예시 「나」 동그라미 배지)
- removal/cut marks = `rmBadge(g,x,y,k)` (g.rm-mark data-x/y/k; k = x 철거 | wait 철거대기 | cut 절단 | moved 옮긴 절단) drawn by rmGlyph with RM_BADGE colours: circle r13 + white 2.5 halo + ring, X (±5.6, w3.4) or star(8.6,3.8). V235 colours kept (철거 X #111, 철거대기 #64748b, moved star #facc15).
- removalMarks: MARK_R 16, also avoids both end facilities' name cards (y+41..71). fixLabels calls rmFit(svg,k) after placeRnPins: badge scale max(1,k) (same screen size as spec pills), then k*.7, k*.5 if it touches a facility symbol/name card (screen coords), else hidden; hidden marks skipped in label obstacles.
- Legend uses rmKey(k) inline svg (철거/절단/옮긴 절단/철거 대기). xcap (엑셀 도형) mark data unchanged. Check: tools/check_removal_badges.py (browser); check_removal_marks updated.

## V516 / 261227.42v (user 2026-12-27: 연결도 RN 포트 상자 누르면 RN 내부 안 보임 + 노랑·보라·주황 강조 촌스러움 → 예시 「가」 파랑)
- work_views.py pickBox: a box whose cable is 'PORT:<RN id>' -> pickBoxPort(k): sel = that RN directly (route/boxes kept, like the cable
  branch), cmpOpen forced on, rnBoxPorts={node,ports:Set(labels)} from boxPortLabels (splice.names[port index]); rnCmpHtml marks those rows
  tr.nc-on (with rnFocus); rnLoad scrolls to them. Cleared by clearBoxRows (box off / Esc 'box' step / empty floor), select(), cable box.
- Box-pick colours: var HL_C (defined before traceFlow). PKC pressed HL_C.strong #1d4ed8, partner/onward HL_C.soft #60a5fa (glows, flowing
  dashes, rtArrowOn, box-to-box line), pressed box fill #dbeafe stroke #1e3a8a width 3.2, others opacity .35 + grayscale. Rows: tr.boxhit
  #dbeafe + blue top/bottom lines + navy bar; tr.hit #f0f6ff; tr.rsel #dbeafe navy bar; rsel-bar blue; .nc-t tr.nc-on #dbeafe navy 4px border.
- Core trace colours NOT changed yet (user choosing from mockups): var TRACE_C {line,glow,glowOp,pill} = old purple; change only there.
  Check: tools/check_box_rn_port.py (also updated check_cable_route_numbers, check_trace_flow, check_node_compare_layout colours).

## V515 / 261227.41v (user 2026-12-27: 신호 ON을 도면과 같은 초록으로 통일)
- ONE signal colour table `var SIG_C` (defined next to TRACE_SIG_C, before first use): on #16a34a, off #64748b, wait/신호확인필요 #ca8a04 (dark text via .sg-wait and `.st[style*="#ca8a04"]`), mismatch #ea580c, errcore/보류 #db2777, exception/예외 #0d9488, error #dc2626, sysbrk #0369a1. TRACE_SIG_C (map dot) derives from it. Core table ON badge, td.sg-on (green), 신호 menu, 작업코어 list, KSUB_T/K2_C/CUT_S, 현황 tiles (d:chk/d:hold/d:exc/off) all use SIG_C. Never hard-code a signal colour again; old red #d00000 must not return (check_signal_colors). Tk-only #d00000 (reference_details) untouched.

- V514 / 261227.40v (user 2026-12-27: 현황 주석 지저분 -> 예시 「가」 + 다른 목록도 똑같이). Display only (counts/judgement unchanged).
  kpiListBox d:/a: rows (bv, during reasons, av, aoff) -> k2Row: .wc-it.k2 two lines (.k2-1 dot+id+.k2-why, .k2-2 detail; RN rows
  prefix RN name·port; note 「· 사유:」), tooltip = cable·n / detail / state. k2Info(it) -> {g ok|fix|sig|'', c, why}; d:undone and
  a:undone (not 멈춘 함체별) sorted by group (stable) with .k2-grp heads. Mapping: ready/off/exc -> ok; mix, rnport, brkon/sys/bbrk
  (「<함체>에서 끊김」 via stopsOf), after brk/rn/dest/wait/again -> fix; half/halfoff/chk/hold (+ 「· 끊김」) and after sig -> sig.
  Done = no reason except 내역 다름/불일치정리/예외. Off = 양쪽 OFF / 한쪽 OFF (offrows.both) / 해지 (detail has 해지). Live rows
  = lvRow (same shape). Top: .of = 「N개 중 M개 끝남」 (old sentence in title); tiles name+number (no 코어 unit); long ready
  err-notes removed (after keeps 「확인 대기 N + 맞는 것 모두 확정」). List title = tile name (old label in title). Chips smaller.
  Check: tools/check_status_list_tidy.py.
- V513 / 261227.39v (user 2026-12-27: 선번조사 표 케이블 고르는 칸이 칸만큼 크게, 열 추가하면 글 잘림, 남은 자리 쓰기 + 같은 방향 중복 선택 회색
  + 선번조사 결과 넣을 때 신호여부도). work_views.py svGridHtml: th.dir = grip + label.dsel (two-line .dl: 방향 함체 / sub(c) = cableName,
  no-ID duplicates get 「N번째」) + transparent select over it + small button.x (`.list button` is width:100% — that is what squeezed the old select).
  Options used by another column (cables, PORT, SIG) are disabled. Help text = details.sv-help (svHelp keeps open state). svDirs gets 'SIG'
  at the end (sent as '@@SIG'); SIG cells = input list=svSigList, classes sg-on/off/bad, change -> ON/OFF. Server: BULK_SIGNAL_HEADERS ->
  column kind 'signal', item['signal'] via work_view_bulk_signal; work_view_survey_signals writes only the row's own slots (V329), blank =
  unchanged, via field_slot_write/_write_core (history -> bulk undo restores). Preview rows carry slot.signal [old,new], value.signals count.
  Do not make the 「+ 새 케이블」 in the table yet (user: 나중에). Check: tools/check_survey_signal_header.py; check_node_bulk updated for SIG.
- V512 / 261227.38v (user 2026-12-27: 전도면 현황에서 RN으로 가는 코어 클릭했더니 가운데 상단에 정보 안 나옴). Cause: #coreCard needs
  traceResult; a core only on an RN port (no cable) never gets one. ccSolo {id,rn,port,det,sig,why} set in rnFocusSet (현황 RN 내부
  안 이어짐 via rnPickFromList, RN 포트 표 unlinked port via rnPortTrace); ccSoloNow() shows it while rnFocus is that port and no
  trace (detail from rnInfo row when loaded); red pill why/「케이블과 안 이어짐」 + RN name·port. Edit works (detail_bulk covers
  ports); after save rn_ports is re-read. Hides with rnFocus (select/Esc). Check: tools/check_core_card.py.
- V511 / 261227.37v (user 2026-12-27: 코어 자체를 어디에서든 누르고 코어내역 수정 쉽게 + 코어내역 완전히 보이게 (코어 카드)).
  #coreCard .cc-h wraps; .cc-det white-space normal (never ellipsis; long text wraps). Click #ccDet / ✎ #ccEd (LIVE, id) ->
  ccStart: input #ccIn + 저장/취소 (Enter/Esc stopPropagation, Esc keeps the core path). ccSave -> ccCount(id,new,old) over shown
  cables (same id slots changing, of which detail != old, + path slots in traceResult.nums with another core ID); diff/other > 0
  -> #ccCf confirm (counts) then #ccSure; save = edit('detail_bulk',{items:[[id,new]]}) (same op as 코어내역 일괄: every slot +
  RN ports, both drawings, orig kept, log, one Ctrl+Z). coreCard0 skips re-render while editing (draw() keeps typed text);
  error -> .cc-msg. Check: tools/check_core_card.py (CoreCardSave).
- V510 / 261227.36v (user: 철거 RN과 신설 RN 짝 맺으니 철거 RN에 ⚠3). Cause: scene rn_bad = rn_port_problems(after) then before;
  after's 신설 자동 배치 (V374 RN 교체 routes) removes the 철거 cable splices incl. the old RN port joins in 후도면 (intended), before kept
  them, but the after entry stayed because before had no entry. Now after results drop RNs whose scene role is 철거. work_view_rn_ports
  (during/after) reads 전도면 for a 철거 RN (status 철거 in either file, or missing in 후도면). No data loss. check_rn_swap.py
  test_removed_rn_no_warning_after_pair.

- V509 / 261227.35v (user 2026-12-27: 케이블 우클릭에 규격도, 케이블·함체 처음 그릴 때도 그 메뉴로 클릭해서). work_views.py: cable ctx
  szRow (data-csz, M.sizes) -> ctxSize = cable_info + ask:1; pyw cable_info with ask and no confirm returns confirm from
  workflow.work_view_resize_warning (cores with ID/내역 + splices past the new size, both files). newCableMenu (pickCableEnd(n,e)
  2nd click; data-nst status, data-nsz size = cable_add at once; old side form still rendered for ID/LOT). addNodeAt -> newNodeMenu
  (name prefilled autoNodeName, before view status 기설/철거, data-nkd kind = node_add type+kind+status at once, Enter = tool kind).
  node_add takes optional kind (subscriber kind) and status. Check: check_node_type_menu (server + browser).
## V508 / 261227.34v (user 2026-12-27: 「이 도구 없어도 됨 … 케이블 함체 등등 만들 수 있게 조그만한게」 + 「파일넣기도 더보기로」)
- Floating tools box (V355 drag/minimize, V501 ⋯ 더) is gone. `#tools` (class top-tools) sits in header right after `#views`: 5 small `button[data-t]` (TOOL_SHORT labels). Shortcuts unchanged.
- `#allLock #gridBtn #cutBtn(not 후도면) #owBtn(전도면 only)` are rendered by renderTools into ☰ 더보기 「도구」 (`#mmToolBtns`), same ids. `#fileIn` moved into the menu 「도면」 group (drag-drop stays).
- `#toolHint` (canvas top centre) = active make tool + 그만 (#thTool), N개 선택 + #mselDel, cut/overwrite/lock on with off buttons; hidden when nothing is on. coreCardPlace avoids #toolHint. The old #coreInfo line went with the box (core card shows it). Do not bring back a floating tools box.
- Checks: check_tools_drag (rewritten for this), check_ui_simplify, check_top_menu_tools (drag part removed).

## V507 / 261227.33v (user 2026-12-27: 케이블 「N번」·신호 묶기 = 예시 「나」, RN 포트 = 예시 1번)
- traceNums(): one purple pill 「● 12C · 1번」 (spec+LOT · traceNumText) drawn ON the cable name label (covers the spec pill; no up-arrow, no separate ON/OFF pill). Dot colour = signal via TRACE_SIG_C (''=yellow 신호확인필요, on green, off gray, mismatch orange, errcore pink 보류, exception sky 예외, error red); title = 「신호 ON」 etc. traceNumSig returns raw value or null (no core row = no dot). Click still goTraceNum. g.trace-sig data-sig ('check' for '').
- Connected RN port (rnSelTag done: rnJust or tracePortTag, now carry `cable`) = purple 「P1」/「IN」 pin g.rn-port-tag.done.rn-port-pin ON that cable just outside the RN (placeRnPins: up/side = RN edge, down = under the RN name card; rescaled in fixLabels). Falls back to the old right-side tag only if the cable doesn't touch the RN. Picking (orange) / not linked (red) tags unchanged. User chose NOT to build the RN port fan-out (예시 3번). Checks: check_trace_core_numbers, check_trace_rn_port, check_rn_system_import.

- V506 / 261227.32v (user 2026-12-27: 코어 카드 첫번째줄 빼곤 다 없어도 됨, 경로는 딱히 안 보여줘도 돼). #coreCard = ONE line:
  코어ID · 내역(.cc-det, flex-shrink with ellipsis, title = full) · sigShow · stateTag · 이어짐/확인 필요 · small ✕ (#ccOff).
  Removed: path lines / cable·번호 chips (coreCardPath), 「cable N번」 text, #ccFold + workview.coreCardFold. Width = content
  (max min(900, free width between #dash and canvas right)), centred there, under #tools when overlapping. Do not re-add the path.
  Check: tools/check_core_card.py.
## V505 / 261227.31v (user 2026-12-27: 새 업데이트 알림을 더보기 밖에)
- Top bar `#updBell` (before `#moreBtn`) shows only when `checkUpdate` finds `updInfo.new`; click = `updateNow` (update dialog). Auto check every 10 min while open (was 30). Keep `#tabUpd` in ☰ 더보기 too. Checked by check_update_dialog / check_ui_simplify.

- V504 / 261227.30v (user 2026-12-27: 코어를 클릭하면 코어 정보를 가운데 위에 띄워주면 보기 편할 듯). section.float.core-card #coreCard in
  #canvas, drawn by coreCard() at the end of draw() (after traceNums) from traceResult/traceId (+ rowTrace busy/empty) -> every core
  click path (cable row traceRow, node window cmpTrace, 현황 listPathShow, 코어 추적 tab, fixGo, RN) shows the same card; clearRowTrace
  / select() of another thing / escStep core step / ✕ (#ccOff) hide it. coreCardAt {cable,n} = clicked slot (set in traceRow, cmpTrace,
  fixGo; cleared in clearRowTrace) picks the row for 내역·신호(sigShow)·상태(stateTag). Path = every group/path as one line
  (clicked cable's group first, later groups prefixed 「✂ 끊김」, max 4 lines); .cc-c chips -> goTraceNum. #ccFold = one line
  (localStorage workview.coreCardFold). coreCardPlace(): centred between #dash right edge and canvas right, moved under #tools
  when they overlap; re-placed on resize. Check: tools/check_core_card.py.
- V503 / 261227.29v (user: 「코어 뻗어가는 길 · 전도면 기준 · 끄기」 상자 필요 없음). nodeRouteLabels no longer builds #nrLegend
  (removes a leftover one); routes go off with Esc / empty-floor click / another click. check_node_dest asserts no legend.
- V502 / 261227.28v (user 2026-12-27: 단계 표시 없애고 「다음 할 일」만): nextSteps() and the .nb-steps step buttons
  (data-nbs) removed from #nextBar; renderNextBar = nextTodo text + #nbGo + #nbLater only. Do not re-add the steps.
  Check: check_ui_simplify.py (no [data-nbs]).
- V501 / 261227.27v (user 2026-12-27: 기능이 많아져 단순화 · 손 덜 가게 → 시안 그림 previews/html-시안/화면단순화 보고 「응 해줘」;
  자동 확정은 이번에 넣지 말 것). Look/layout only, no data rule changed. Header = brand · fname · #views (compact pills) ·
  .actions (badge, search, #fileIn, #moreBtn ☰ 더보기, #tabQuit ⏻). #moreMenu (hidden, closes on outside mousedown / Esc /
  item click except .box-fs) holds the old buttons with the SAME ids (#appTabs is now the 도면 group div: tabPick/tabShare/
  tabUsers; reload, switchKind, copyAll, allBoxes, xlsxOut, boxFs, allBoxReset, fit, helpBtn, .mm-live groups tabTest*/tabUpd/
  tabIcon shown when LIVE). #strip hidden; #nextBar = renderNextBar() (called from renderHeader and a renderDash wrapper):
  steps sys/survey/before/after/live (click = fileIn / survey tab / setView) + nextTodo(): issues first (goIssue, 「나중에」 =
  nextSkip++), else KPI d:undone / a:undone / a:mm, else next step. Side tabs: SIDE_GROUPS todo/input/find/more; head =
  sideTabsHtml(tabs) (.gtab data-grp + .subtabs with the old .tab data-tab buttons); sideTab 'more' = moreGrid cards.
  Node panel: nodeTop(n,sp) = #spOpen · #svOpen big buttons (removed from cmpActions) + details#ntCopy (nodeCopyBox);
  nodeMore(n) details#nodeMore = nodeTallyBox · prioBox · impBox (auto-open while prioDraft/prioPick). midBox/fieldForm/rnBox/
  tempBtn stay visible. Cable panel: cabRowsShown hides rows with no a/b/ad/bd/m/signal unless picked/hit (cabShowEmpty,
  localStorage workview.cabEmpty, tr.empty-tgl #cabEmpty); details#cabMore = impBox · phaseRow · pasteForm · side-f.
  Tools: .tb-x on rn/sub/allLock/gridBtn/cutBtn/owBtn/hint unless active; #tbMore (workview.toolsMore). Legend folded
  (#lgOpen/#lgClose, workview.legendOpen). Tests clicking moved buttons use JS .click() or open the menu/details first.
  Check: tools/check_ui_simplify.py.
- V500 / 261227.26v (user 2026-12-27: rn은 한쪽에서만 신호가 나오면 됨. rn내부쪽엔 신호를 잘 안잼). work_view_rn_side_slots(store) =
  numbers on a cable ending at an RN that are not joined to another cable at that RN (go into a port or stop there). Rows get nb;
  bslots[6] = RN-side flag. work_view_during_status: a core with an RN-side number -> ready = sig on and ANY end/RN-side number ON,
  offready = sig off and any OFF (ON+OFF still mismatch; ER/brkon rules unchanged, so RN without port stays 미완료). V425 auto 완료
  follows. work_view_signal_mismatch: groups with a PORT or RN-side member get no half ('wait'/'part') marks. Ordinary 함체 cores
  still need both ends. Check: tools/check_rn_one_side.py.
- V499 / 261227.25v (user 2026-12-27: 44 -기설- 123 -철거(+후도면 신설)- 12 뒤에 함체 42323·기설 12C 만들고 직결·신호 -> 후도면 새 케이블
  배정 해제 3, 신설 0코어). Cause: V483 mirror looked for the 철거 cable slot in 후도면, but auto_new had moved the ID to the 신설 cable
  (철거 slot empty) -> skipped; 임시 joins typed to real IDs later were never mirrored either. work_view_mirror_links now swaps a 철거·절단
  side for the unjoined non-removed slot at that node carrying the ID (holder); 임시 IDs never copied. after_link_fix_plan is slot-level
  (기설 after slot empty, no splice anywhere, before real ID, not in fixed list) and work_view_apply runs workflow.after_link_fix on the
  후도면 after every non-light 전도면 edit (before run_auto, own action), so 신설 auto placement then keeps the cores. Old drawings fixed
  on page open (op after_link_fix). Check: tools/check_after_link_mirror.py (NewCableReplacesRemovedTests).
- V498 / 261227.24v (user 2026-12-27: 절단 3코어 철거3코어 이런거 없애줘): cableBadge(c) no longer returns the count pills
  「철거/절단 N코어」 (전도면), 「옮긴 절단 N코어」 and 「신설 N코어」 (후도면); movedCut -> null. Kept: 차수 단계 badges, 철거 대기,
  절체 N, ● 끝 옮기기 필요 / 절단 · 옮기기 전. Do not re-add. Check: check_no_core_count_badge.py.
- V497 / 261227.23v (user 2026-12-27: 선택한 케이블 표시 글자 표시 안 해도 됨): removed the g.rn-pick-lab 「📍 선택한 케이블」 pill
  drawn above the chosen RN cable. Orange band (.rn-pick-glow), other cables gray and rn-port-tag next to the RN stay. Do not
  re-add it. check_rn_system_import.py expects no .rn-pick-lab.
- V496 / 261227.22v (user): node title row = termBtn(n) -> tgRow(workTgl + termBtn + midSet/midUnset + turnBtn) toggle buttons
  (.tg-btn, .on = filled color, short labels 작업중·끝단함체·중접함체·트는함체; ids kept: impMark/termBtn/midSet|midUnset/turnBtn).
  Cable title row gets tgRow(workTgl). impBox no longer has the work button; bindWorkTgl -> rn_work. midBox returns '' when not mid
  (bindMid binds set/unset before the box check); old turn row removed; read-only keeps the pills. lvSideBox lost 🔧 작업 시작.
- V495 / 261227.21v (user 2026-12-27: 전도면에서 절단으로 해 두면 후도면에도 그 절단 케이블이 있어야; 한쪽 함체가 철거면
  그 끝을 검은 동그라미로, 다른 함체에 갖다 대면 거기 연결). JS cutAfter(c) = role 절단, not copied, in_after (or no 후도면 yet):
  shown() in 'after' view too. cutLoose(c) = its ends whose node is hidden (nodeShown false, 철거) -> g.cut-end black circle
  (gL layer) at that node; mousedown -> startCopyDrag(c,e,force end) -> same op cable_copy_to (view 'during', V258/V272 rules:
  ON/확인필요 cores move, take back auto-placed, rejoin with copies at the same 함체). Plain click on the circle = select cable.
  Ctrl+drag of a cut cable also works in 후도면. Badge 「● 끝 옮기기 필요」. 후도면 현황 cutLooseBox() 「⚫ 연결할 곳 없는 절단
  케이블 N개」 ([data-cutgo] -> select + focusOn end). Re-place: scene cable src (= cut cable id of a moved copy, pyw
  scene_cables src); in 후도면 Ctrl+drag the moved end of a copy -> op cable_copy_move {cable: cut id, to} ->
  work_view_cable_copy_move (old 함체 joins of the copy removed, end column updated, joins again with copies already at the new
  함체, CABLE_COPY_KEY node updated; one undo step). 전도면 never changed; Ctrl+drag in 전도면 kept. Check: check_cut_end_after.py.
- V494 / 261227.20v (실시간 작업, user): live list order = lvSortRows at the end of lvRows: '' 코어번호순 (row cable name, n),
  cable id = 기준 케이블 번호순 (rows.nums[cid] first, others below a .lv-odiv divider), 'st' = old status order. localStorage
  workview.liveOrder; #lvOrd select in the list head, cable side button data-lvord. lvTags no longer adds the 🔧 작업 중 tag; lvActs: doing row = work1 only,
  worked/check = work0 (↩ 작업중으로) + conf + mm (+fix); signal ON/OFF and ✎ 코어 고치기 buttons removed (user). afterst rows carry bpath (전도면 cable#n);
  live rows carry nums {cable id: number} (apath first, then bpath). Check: tools/check_live_work.py.
- V493 / 261227.19v (user 2026-12-27: 신호가 OFF인 코어는 후도면에서 볼 때 신호없음/해지로 배치는 되고 케이블에서 내역 자체를 없앰).
  work_view_off_keys(before,after) = 작업코어 (ID on 철거·절단 cable) whose 전도면 cable numbers have OFF and no ON/안맞음/보류/예외
  (one end OFF is enough; ON+OFF auto mismatch excluded) + V339 최종확인 OFF-only keys. work_view_off_sync(before,after,clear):
  후도면 numbers (cores+ports) with those IDs -> emptied, splices removed, old values kept in workflow_state
  'work_view_off_cleared_v493'; key no longer OFF -> kept numbers put back where still empty, splices re-added when both ends
  carry the ID. App run_auto: off_sync(False) before auto_new_apply, off_sync(True) after auto/mid (same undo step). Page open:
  work_view_off_sync_open (read-only work_view_off_sync_needed; skipped while cloud.edit_block()) -> work_view_apply once.
  work_view_after_status offscope = bsig off OR sig off (halfoff too). work_view_off_clear (V339) now delegates to the sync.
  전도면 never changed. Check: tools/check_off_after_clear.py (+ updated after_link_mirror, cable_copy_drag, er_test_drawing,
  new_cable_auto, work_views: OFF 작업코어 no longer stays in 후도면).
- V492 / 261227.18v (user: 72C 철거케이블을 골랐는데 코어가 없어요). Not a 철거 rule: spT.a/b stayed stale ('' when the node had one
  cable at spReset, or a cable id that no longer exists) while the select showed its first enabled option, so spSlots got no cable.
  spFix(n,list) at the top of spHtml re-picks A/B from the current nodeCables (+RN port), A != B. Check: check_splice_batch
  test_browser_stale_cable.
- V491 / 261227.17v (user 2026-12-27: 코어 상태가 코어절체면 같은 코어는 모든 케이블에 똑같이 들어가야 함; 기설 케이블엔 「-」).
  work list method (r.m) only covers source/current slots (철거·절단 cables). work_view_spread_methods(cores) after the cores loop
  in work_view_data copies m to every row whose 전도면/후도면 코어ID matches (casefold), 절단절체 beats 코어절체. KPI counts
  (method_ids) unchanged. Check: check_method_spread.py.
- V490 / 261227.16v (user 2026-12-27: 3060067227 코어가 RN 내부 P1과 연결 — 눌렀을 때 안 나옴 → P1 표시). rnSelTag() last fallback
  tracePortTag(): when traceSet is shown, parse traceResult group step ends 「RN이름 / P1」 (field slot trace) or 「RN이름(P1)」
  (older trace) for a shown rn node -> green done tag {port, num=step.n} (V476 rn-port-tag), memo per traceResult.
  Any core trace (list, row, 코어 추적) gets it. Check: tools/check_trace_rn_port.py (both trace modes).
- V489 / 261227.15v (user 2026-12-27: 현황 코어 한 번 클릭 = 경로 표시, 더블클릭 = 그 위치로 이동, 한 번 클릭 이동 X; RN P1 코어
  눌러도 안 나옴). [data-kl]/[data-wc]/[data-lr] click: listDbl(e) = e.detail>=2 -> listGo (kpiGoRow noTrace + listPathShow focus
  -> pathFocus centres on path nodes; RN row = focusOn RN). Single click -> listPathShow(it): view ID trace merged with listSlots
  (후도면 apath, live apath, 전도면 bslots, row cable#n); no panel jump (V424 single-click jump removed), no map move
  (rnPickFromList/rnFocusSet/rnFixShow take stay). afPathShow kept as alias. Checks: check_kpi_go_row, check_after_list_path,
  check_rn_system_import (next core: no cable panel).
- V488 / 261227.14v (user: 코어연결도 보기 때 RN 내부에서 나가는 코어도, 포트 상자는 RN 옆에서 시작; 끊김 코어 번호는 안 보여도 됨).
  splice_overview adds splices frm='PORT:<RN>' (port=True, names={port_index: label}, pairs [port idx, cable n, bad]).
  routeBoxes: rbPortCable() = pseudo 150px path from the RN centre perpendicular to the joined cable (right, or up for a horizontal
  cable) so the port box sits beside the RN; port side text = rnPortName. route.all skips stop (끊김) boxes. rbName() for tips.
  Checks: check_rn_system_import.py, check_cable_route_numbers.py (all boxes 8 -> 6, no route-stop).
- V487 / 261227.13v (user 2026-12-27: 작업코어가 아닌데 시스템상 끊김코어로 현황에 나옴 -> 수정): work_view_during_status
  counts a row in 전도면 현황 (bstate) only when it['work'] (core ID on a 철거·절단 cable); 'extra' rows (broken only on 기설)
  get bstate '' -> out of 전도면 and 후도면 현황 (after_status scope follows bstate). Replaces the V321 「현황 = 작업코어 +
  시스템상 끊김」 rule. Drawing 끊김 badge and cable table 미완료 (ks/db) unchanged; RN port rows (V439) unchanged.
  Check: tools/check_status_work_only.py (+ final_confirm / open_end_pass / stop_points use 철거 cables now).

- V486 / 261227.12v (user 2026-12-27: 케이블에서 내역 누르고 삭제도 할 수 있게, 드래그해서 다른 곳으로 옮기면 그쪽으로 배정되게).
  planning/core_move.py (bundled >=486 after live_work). Ops core_clear {view,cable,ns} = update_core('', '', status, signal) per number
  (same rules as emptying the ID: after cuts that number's splices, field slot drawings keep a temp ID when joined), mirror when same
  ID·detail; core_move {view,cable,n,to,joins} = joins True -> _auto_swap (row+splices; auto_new_move when an auto 신설 record holds it),
  False -> swap the 5 fields only (field: joined empty -> temp ID); swap when `to` has a core; mirror only when both numbers held the same
  ID·detail; label '후도면 코어 옮기기' on after (after_auto_changed skip). Page: editBox [data-eddel] per side, rangeBar #rselDel,
  Delete key -> coreDeleteKey() first (picked row / Shift range; window.confirm), rows draggable (bindCoreDrag, cmDrag, tr.cm-drop),
  drop -> #cmMenu (side radio in 전+후도면, 접속도 같이 / 내역만 / 취소, Esc). Check: tools/check_core_move.py (logic + playwright).
- V485 / 261227.11v (user 2026-12-27: 눌러서 잇기 - A에서 고른 케이블은 B에서 회색, 짝 없는 코어 노랑, 케이블 고르기를 목록 위에,
  양쪽 클릭 후 Enter/Space/연결, 한쪽 드래그 + 동일연결 (데이터 있으면 X, 임시코어는 연결, 기존 코어 내역이 지배) + X 했더니 내역이 남음).
  Page: spClickHtml columns with own select (spColOpts disables the other side's cable), sp-lone yellow / sp-pick blue, selection
  spT.sA/sB = [from,to] (mousedown + mouseenter drag, mouseup redraw), bar: 연결 (spJoinPicked; range + single = sequential) or
  동일연결 (spJoinSame, fill='b'|'a'); capture keydown Enter/Space while both picked. spRunJoin previews; 1 pair asks diff/empty,
  many = confirm summary. splice_batch_run(fill): has_data skip unless same real ID; after connect splice_join_promote (temp side ->
  real ID + real detail, all slots of that temp ID) and splice_join_diff memo per pair in workflow_state 'splice_join_memo'
  (snapshot = both components + temp ID slots). splice_del revert=1 (tool ✕): splice_join_revert restores slots still equal to
  the post-join value; no memo = link only (message 예전에 이은). V483 mirror wrapped: after-store memo for mirrored pairs; cut mirror
  cuts+reverts in 후도면 only when memo exists. Check: check_splice_batch (10 tests).
- V484 / 261227.10v (user 2026-12-27: 끝미정/임시함체 이름 한번 바꾸면 자동으로 풀리고 모양도 정상). node_info (pyw): after status/spec,
  a non-temp openEnd node whose name changed -> workflow.work_view_open_rename_release (pops openEnd/tempName = normal shape; a unique
  real 함체 of the new name -> cables moved there + node deleted, like temp confirm). 임시 함체 path unchanged (V417: other name =
  confirm, same name stays). Status-only save keeps 끝 미정. Check: tools/check_open_rename.py.
- V483 / 261227.09v (user 2026-12-26: 전도면에서 함체4·36C 새로 만들고 3번에서 72C 내역 그대로 접속했는데 후도면 3-4가 비어 있음).
  Cause: 전도면 splice ops (splice_add, splice_batch, splice_range) had no mirror -> splices and the IDs that connect copied into empty
  numbers stayed in before.sqlite3 only. Now App.work_view_link_mirror(view,node) -> (snap, mirror): snap(store) inside the action keeps
  the links at node, mirror (view before only) = workflow.work_view_mirror_new_links -> work_view_mirror_links(source,target,items[,dry]):
  join in after only when both numbers exist, neither is spliced at that node there, IDs agree (both same, or one empty + other = the
  전도면 ID on both); the empty one gets ID + 전도면 내역 + 신호 (field_slot_write) then work_view_raw_link; repeats for chains.
  Old drawings: after_link_fix_plan(before,after) = 기설 cables fully empty in after but with real IDs in before -> their 전도면 splices
  (read-only dry pass for the count; never use conn.backup inside store.action - it hangs). Scene data['after_link_fix'] -> page calls
  op after_link_fix once (fixAfterLinks, after open_pairs/open_end_join). Fixed numbers remembered in workflow_state
  work_view_after_link_fixed (never refilled). 후도면-view splices never go to 전도면. Check: tools/check_after_link_mirror.py.
- V482 / 261227.08v (user: 「4~5번 2코어 멈춤」 -> 「4,5번코어 총 2C 경로끊김」 + 함체 왼쪽/오른쪽 어디서 끊겼는지). node_core_destinations
  core in_cable/end_n (slot where the walk stopped); non-도착 groups keyed per (node,state,in_cable) with end_nums. Page: nrNums
  (runs of 3+ = a~b, else comma list), nrSide(n,cable) = side word from the cable path near the node (|dx|>=|dy| left/right else
  up/down) + point ~58 along it -> g.nr-cut red ✕ circle (labScale'd); pill 「✕ N번코어 총 NC 경로끊김 · 왼쪽 <cable>에서 끊김」,
  width from text bbox; legend 「경로끊김 NC」. check_node_dest.
- V481 / 261227.07v (user 2026-12-26: 후도면 현황에서 코어 눌렀을 때 경로가 도면에 표시되지 않음). Cause: list click traced by core ID
  only (traceRow/blinkCore); 후도면 slots with empty/different 코어ID (new cable joined, not filled) dropped out. Now av rows in
  after view: kpiGoRow(...,noTrace) opens the row, afPathShow(it) draws afPath(it) (rows[].apath cable#n) merged with the ID trace
  (groups for direction, nums union), toast when nothing, afPathFocus moves map if path off screen. Check: check_after_list_path.py.
- V480 / 261227.06v (user: 몇코어도착 이런거 없애줘 — screenshot = cable-route 「3코어 도착」 under end 함체). routeLabels draws only
  ends with stops: red 「미접속 N코어」 (g.route-end data-node, still clickable end pick). Panel end list unchanged. check_node_dest.
- V479 / 261227.05v (user: 함체에서 양쪽케이블 고르고 내가 눌러서 배정하는 방법, 숫자 배정은 남겨). 「🔗 코어 접속」 got mode tabs
  (spT.mode 'click' default, 'range' = V419 number form, kept per session). Click mode: spClickHtml = A/B selects + two core
  columns (spSlots: cores[cid] r.b before / r.a after, 1..size; RN port side from spT.ports) with links from D.splices[target()][node]
  (spLinks): pair with the other column = green 「↔」 + ✕ (splice_del), joined elsewhere = gray locked (no request), pick = yellow.
  A pick + B pick (any order) -> spClickJoin: splice_preview for that one pair, skip_diff/empty ask (window.confirm) then
  splice_batch one pair with allow_diff/temporary. Column scroll kept (spT.scA/scB). Checks: check_splice_batch test_browser_click,
  check_rn_ports clicks the range tab first.
- V478 / 261227.04v (user 2026-12-27: 다른사람이 들어오려면 어디서 승인? 기존 사용자 관리는?). Tk 「사용자 승인 관리」 had no HTML
  entry after V362. share_view.py adds #usBack panel + initUsersButton(btn) (both pages: work #tabUsers, picker #usersBtn, hidden until
  share {op:'admin_users'} says admin; red pending count; refresh 2 min / 20 s open). client.web_share admin_users (non-admin -> {admin:False},
  no server call) / admin_set {user_id,status} -> server set_status (admin rows protected server-side; no buttons on admin rows).
  Check: tools/check_user_admin.py (browser test too).
- V477 / 261227.03v (user 2026-12-27: 끝미정을 중계기나 가입자로 바꾸니 케이블 위에 올라와짐). Scene node poly (pyw, from saved
  n['x'],n['y']) differed from the drawn spot (open-end/build layout, per-view pos). JS subPoly(shape,x,y) (r 32, same as
  subscriber_points) builds triangle/diamond at the drawn x,y; n.poly is only a flag now (also xcap). Check: check_node_type_menu browser.
- V476 / 261227.02v (user: RN에서 P1을 누르면 RN 옆에 어떤 포트를 골랐는지 잘 보이게 — 케이블에 「P1→2번」 말고).
  draw(): .rn-port-tag right of the RN (last in world): rnSelTag() = rnJust(green, done) > rnFix(orange, pick, → N번 when picked)
  > rnFocus(red). Cable label = only 「📍 선택한 케이블」 (hidden while rnJust). rnFocus ring keeps a <title> only. rnJust has node/port/n.
  Check: check_rn_system_import.py.
- V475 / 261227.01v (user: 「3, 10~11번 3코어 도착」 이런거 없애줘, screenshot = node-route pill under an end 함체). nodeRouteLabels
  skips groups with state 도착 / 임시 끝; only red 「✕ … 멈춤」 pills + red circle stay. Cable-route end labels (routeLabels,
  clickable end pick) unchanged. check_node_dest uses .nr-glow for "routes shown" and asserts no 도착 pill.
- V474 / 261226.23v (실시간 작업): lvRows with a plan item filter uses row.via (not hit); clicking a plan chip opens 미작업 (liveSel wait).
  Diary ends with lvPlanHtml / TSV 작업 예정 section (items st plan). Check: tools/check_live_work.py.
- V473 / 261226.22v (실시간 작업): lvLogNow also filters by liveItemF (that place + rows hitting/passing it); chip click keeps the log
  open; side data-lvlog. Reason groups: #lvNoendAll (live_core work), #lvAgainAll (lvConfirm ready again rows). lvListBox resets liveWhy
  when no row has it and shows whyBar on empty lists; liveBody drops a stale liveItemF. lvProg memo per D.livew object (do not mutate
  D.livew rows in place and expect chip counts to change - assign a new object). .lv-alldone hint. RO_JS read-only page test.
- V472 / 261226.21v (실시간 작업): item state 'plan' (작업 예정) = shown (gray dashed lvDrawPlan, chip .plan with cores) but NOT a hit
  (on_nodes/on_cables skip plan, live_work_marks only on); start stays '' until on. live_items_set kind 'key' takes 'node:ID'/'cable:ID'
  ids (#lvPlanGo = all plan -> on, one undo). data-lva="go" -> kpiGoRow (✎ 코어 고치기). Live row click calls listPickClear first (V446).
  lvElapsed >= 1 day -> 'N일째 ⚠'. Diary skips plan-only items. Check: tools/check_live_work.py.
- V471 / 261226.20v (실시간 작업): #lvHelpBtn -> lvHelpOpen (#lvHelp .lvd-wrap, LV_HELP steps); Esc closes any open .lvd-wrap first.
  conn rows: data-lva="fix" / #lvFixAll (liveWhy conn) -> lvAutoFix = edit auto_new {what:'redo_ids'} + recount toast.
  #lvFit -> lvFitOn (bbox of on items). lvSetItem toasts when a started place has no work cores. Check: tools/check_live_work.py.
- V470 / 261226.19v (실시간 작업): live_work_status rows carry via (after-path cable keys + path nodes, max 40); lvActs shows them as
  .lv-vb buttons (data-lvvia -> live_item on) for wait/unhit rows. Enter on a picked live row (livePick, not typing) toggles work
  (lvCore). Side box: lvHereBar progress + data-lvconfhere (lvReadyHere = worked & ready rows hitting the place). Log day filter
  + #lvLogDayDel deletes that day's shown log ids via live_log_del. Check: tools/check_live_work.py.
- V469 / 261226.18v (실시간 작업): 📒 작업 일지 modal #lvDiary (lvDiaryData from log of one day: items start/end/memo, net work/
  confirm/mm per core), 📋 TSV, 🖨 print via body.lv-print + @media print. live_log_delete: deleting the item's current log restores
  the previous state (log entry 'prev', e.g. 작업 끝 -> 작업 중) when an older item log with that state remains, else removes the item.
  check_live_work LiveBridgeTests = real round trip (single-thread http.server + FakeApp edit/scene/trace, playwright clicks).
- V468 / 261226.17v (실시간 작업 보완): lvActs signal ON/OFF (quickSignal, sigSide(cable,'after')); item memo (op live_memo ->
  live_item_memo, items[key].memo, log act 'memo'); rows whyk codes conn/mm/auto/again/noend + 확인필요 reason chips (liveWhy);
  ↑↓ via listStep listKeys 'lr' (livePick); 「작업하는 곳만 진하게」 liveFade (localStorage workview.liveFade) adds .lv-fade to
  cables/nodes not on work items or their cores' apath (nodes matched by data-x/data-y, node <g> has no data-id).
- V467 / 261226.16v (실시간 작업 보완): side box lists the item's cores (lvSideList, □ 작업완료 toggle, id -> blinkCore); map badge
  bigger + 작업완료/전체 (lvProg); live_item op takes ids[] (live_items_set, one undo) via context menu when msel>1 includes the node;
  list search #lvQ (re-render skipped while Hangul is composing); 오늘 summary line (lvToday from log).
- V466 / 261226.15v (실시간 작업 보완, user asked to keep patching until 09:30): no blinking (coordinator: user dislikes blink,
  telecom-row-trace) - work cable = steady orange band + flowing white dash (traceFlow), node ring dashed + traceFlow; no lvBlink.
  Chip = 작업완료/전체 + 지난 시간; side 「이곳 코어 모두 작업완료」 (live_core many keys); 작업 끝 asks when unchecked cores remain;
  📋 copy (rows, log TSV), log date filter, who (workflow.LIVE_WHO set by App per live op = work_view_who); 불통 영향 line (D.rnimp.hit)
  opens sideTab impact. Ctrl+drag cut copy now also in 전도면 (JS sends view 'during'; after success switches to 후도면).
- V465 / 261226.14v (user 2026-12-26: 실시간작업 보기 하나 — 후도면 기준, 함체·케이블·RN을 작업 상태로 돌리기 전엔 작업코어로 안 올라오게,
  작업한 코어 체크 → 최종확인, 내역 안 맞는 코어 체크, 작업 중 확실히 보이게, 언제 작업했는지 기록·삭제; 「작업 전+작업후는 필요없어」;
  현황표 미작업·작업중·작업완료·확인필요·확인완료). planning/live_work.py (bundled >=465 after rn_impact): workflow_state
  'work_view_live' in the 후도면 {items:{'node:ID'|'cable:ID':{st on|done,at,start,log}}, cores:{key:{work,mm,conf:{at,log}}}, log:[...], seq}.
  live_work_status(before,after,afterst) = afterst rows (work_view_after_status now adds bcab/bport/acab/aport) gated by items
  (path cables ∩ items, or cable end nodes/RN ports ∩ items); st wait/doing/worked/check/done. Ops live_item/live_core/live_confirm
  (= work_view_after_confirm_set + log; confirm also sets work)/live_log_del (deleting a log id clears any state whose log is that id,
  conf -> removes after confirm too). All on 'after', light+scene. Page: TABS = 전도면·후도면·실시간 작업 (VIEWS keeps 'during' for
  stage mode); liveW flag with view 'after'; setView/renderDash/renderSide/draw/openCtx are wrapped (keep the literal
  'function setView(v){view=v;stage=null;corePick=null;' — check_esc_step_back greps it). One 작업 중 state: V464 rn_work op and
  rn_impact marks now read/write live items st 'on' (live_work_marks); old 전도면 'rn_impact_work' marks are ignored.
  Checks: check_live_work.py (logic + playwright), check_rn_impact.py (Ctrl+Z view after), check_view_names.py (TABS, 「작업중」 tile ok).
- V464 / 261226.13v (user 2026-12-26: 3차 RN 상위 2차 RN IN이 불통되면 3차도 불통 — 3차에서 2차 연동하거나 2차 IN 코어를 연결해서,
  실시간으로 작업하는 곳을 체크해 영향 가는 곳 확인). New planning/rn_impact.py (bundled >=464): node extra rnUpper={node,core,at}
  (직접 연동 RN / 상위 IN 코어ID), rn_parents (manual beats auto same-core-ID), rn_levels honours manual node (why 「직접 지정」).
  rn_impact(store,cables,nodes) = RN whole 'all' (IN port path/IN core ID hit, RN itself, upper core hit, parent hit — multi level)
  or 'ports' (U_P port core hit); subscribers = U_P ports with core ID (same as map person badge). Work marks = 전도면 workflow_state
  'rn_impact_work' {cables,nodes}; scene rnimp {marks,has_rn,hit,subs}. App: read api rn_impact (marks:true = marked set), edit ops
  rn_upper (before + mirror after) / rn_work; rn_ports value.upper = rn_upper_info. Page: rnUpBox in RN box, impBox in cable/node panel
  (bound from renderSide), 「불통 영향」 tab, map .rn-imp badge (bottom-left), .imp-ring for current selection, .imp-work cable band.
  Customer data stays in drawings only. Check: tools/check_rn_impact.py.
- V463 / 261226.12v (V462 run failed on check_work_view_design string; user 2026-12-26: 끝미정은 기본모양은 함체로, 용도를 바꾸면 거기에 맞게 모양 변경). work_views.py draw(): the
  open-end 「?」 circle (qopen) is gone (qopen=false, xcap open:false too); open-end nodes draw as their type/kind via node_visual
  (hamche ⊗ / RN / sub triangle·diamond·IJP i) with a dashed ring odash='6 5' (same as 임시 함체). Right-click kind change (V427)
  keeps extra openEnd, so the shape follows. check_node_build counts circle[stroke-dasharray="6 5"]; check_node_type_menu test_page.
- V461 / 261226.10v (user: RN 배정용 케이블 클릭 시 어떤 건 주황, 어떤 건 회색 -> 주황 통일). Chosen cable (rnPickCable) line:
  stroke-opacity 1, no dasharray (철거 st.op/dash used to wash it out), node-route glow/flow not drawn on it. Check: check_rn_system_import.py.
- V460 / 261226.09v (user: 추천 2·3 — 배정 끝난 포트 누르면 「IN → 2번」 도면에 다시, 케이블 정보 고치기도 ⚙; 시설정보고치기는 제일 위로).
  rn_ports_info rows get link_at=[cable id, n]; rnPortTrace sets rnJust for joined rows (green label wins over the picker label;
  picking a cable/number or opening a picker clears rnJust). infoBtn = .info-gear for cable too. renderNode: infoForm right after .side-h.
  Checks: check_rn_system_import.py, check_info_button.py, check_hamche_details.py.
- V459 / 261226.08v (V458 run failed on a Korean PASS line; same content) (user: RN 창 정리 — 포트 코어는 위 코어내역 표에서 빼기, 「RN 내부 포트·가입자」 옆 설명 없애기,
  「포트·가입자 보기」 없애기, 시설 정보 고치기 = 오른쪽 위 톱니바퀴 하나; 현황에서 RN 내부 안 이어진 코어 누르면 그 RN 선택 + 코어 선택 → 바로 배분).
  work_view_node_compare drops rows touching 'PORT:<rn>' or with a port core ID (RN only). infoBtn('node') = .info-gear ⚙ absolute
  top-right of .side-h (cable keeps text). rnListBtn removed (rnListShow modal still opens from RN chips). rnPickFromList(it,i):
  select RN, keep kpiPick, load rn_ports, rnFix=<rn>|<port> when the port has a core ID but no link, rnFixShow. Check: check_rn_system_import.py.
- V457 / 261226.06v (user: P1 코어가 임시 1744X112 끝함체에서 멈췄는데 「끝까지 안 이어짐」 — 끝함체면 적을 필요 없음).
  rn_port_path_end no longer treats openEnd (임시) as a stop: a single-cable far node = end (임시 or not), only middle nodes stop.
  Same function feeds RN panel warn, map ⚠ (rnbad), before-status 'rnport'. Check: check_rn_system_import.py.
- V456 / 261226.05v (user: 선택케이블 글씨 제일 위, 고르는 동안 다른 케이블 회색, 선택 케이블 주황; 빈 코어 누르면 IN→2번 간 것을 도면에서).
  draw(): .rn-pick-lab drawn LAST in world (above nodes/boxes); chosen line stroke #ea580c (+4 width), other cables + their labels
  get route-off + .rn-pick-off (grayscale). Label text = 「📍 선택한 케이블 · <port> → N번」 (rnPickNumText) while a number is picked;
  after rn_port_link ok rnJust={cable,text} -> green 「✔ IN → 2번 이음」 until another item is selected or Esc.
  Check: check_rn_system_import.py.
- V455 / 261226.04v (user: 케이블·함체를 눌렀다가 다른 것으로 넘어가면 앞에 것과 연관된 표시는 안 나오고 다음 것만; RN 빨간 테두리 남음).
  JS select(k,id): k!==null and a DIFFERENT kind/id -> clearRowTrace (if any), durBlink off, rnFocus/rnFix/stopPick/fixHi/kpiPick/wcPick
  cleared (the kpi list itself stays open). Same item / empty floor unchanged. Callers that need a trace must set it AFTER select.
  Check: check_rn_system_import.py (another node clears the ring).
  Also (user: 내부포트 지정 때 스크롤바가 밑까지 안 내려감 / 도면 케이블 잘 안 보임 → 「선택한 케이블」 / 고른 코어 노란색):
  CSS .side:has(>.side-h:not(.cable-h)){overflow-y:auto} (node panels used to overflow with no scroll); rnPickCable() -> orange
  .rn-pick-glow + .rn-pick-lab 「📍 선택한 케이블」, never dimmed; chosen number row tr.rn-fix-on td yellow #fde047.
  check_splice_batch literal 'bindSpliceTool(n)' (V453 wrapped binds in a list and its CI failed on the old literal).
- V454 / 261226.03v (V453 run failed check_splice_batch: it greps the page for the literal `bindSpliceTool(n);`, so binds are written ()=>{bindX(n);}) (user: 함체나 RN 누르면 코어 경로 표시되게 + 다른 걸 누르면 앞 데이터 안 남게). Checked: node routes did show for
  함체 and RN on test/branch/ER drawings with the real page + real app routes (scratch bridge). Hardening: renderNode calls
  loadNodeRoute(n) FIRST and wraps every bind* in its own try (async ones .catch) so one failing panel part can't block routes;
  node_dest failure now toasts its reason; nodeClickClear also clears rnFocus (RN red highlight) and corePick. check_node_dest
  fixture got RN1 (cable S, P-6 MDF->B->RN1) and an RN click case.
- V452 / 261226.01v (user: RN 안 이어진 포트에서 케이블 고르면 도면에 표시, 코어 번호 고를 때 그 케이블 코어내역 보고 빈 번호 고르기).
  rn_port_cables nums = [n, core_id, joined_here, detail]. JS rnFixNums = core list table (rows data-rfn, joined rows not pickable),
  rnFixNum[key]={c,n}, 배정 data-rfgo -> edit rn_port_link (confirm when another core ID). rnFixShow: traceSet = chosen cable +
  rnFocus on the RN (on opening the picker and on choosing a cable). Outer box loses max-height while a picker is open.
  Check: check_rn_system_import.py.
- V451 / 261225.08v (user 2026-12-25: 버전표시할 때 V450 부분 필요없음, 이전 양식). User-visible version = APP_VERSION_LABEL only.
  work_views.py checkUpdate tab title `지금 <label> → 새 <latest_label|'버전'>` and update window 새 버전 row latest_label||'있음'
  (no 'V'+number). Integer V<N> stays internal (version.json, file names, updater). Also .github/scripts/kakao_notify.py strips
  '(V<N>)' from the release heading and tools/publish_release.py release_title() names releases 「통신 코어 도면 <label>」 (from the
  notes heading `## <label> (V<N>)`, fallback V<N>). Don't add new 'V'+number texts to the page. Check: check_update_dialog.py.
- V450 / 261225.07v (user: RN 교체하면 가입자까지 다 옮겨져야; 신설로 바꾸니 기설이 없어짐). rn_swap.py rn_swap_subs copies old node
  extra rnSubs (before node, else after) to the new RN by rn_port_norm label, only ports with no subscriber yet; state entry 'subs' lists
  copied labels, unpair/_rn_unsubs removes only those. rn_swap_set with the same new RN = refill (filled + subs merged). rn_swap_info adds
  subs rows (port,to,name,no,addr,ok), row.sub, counts subs/submiss/refill; page #rnswRefill 「↻ 다시 옮기기」, subscriber table in
  rnSwapShow. 「기설이 없어짐」 = a 기설 RN set to 신설 is hidden in 전도면 (role 신설); data kept, back to 기설 restores (tested). JS
  rnToNewOk(x,status) confirms before 기설 RN (exists in 전도면) -> 신설 in info box and context menu. check_rn_swap.py.

- V449 / 261225.06v (user: 전도면현황 크기조절하는데 대각선으로도). .dash-cgrip (#dashCGrip, bottom-right, cursor nwse-resize) in the
  renderDash template next to .dash-grip/.dash-vgrip; drag = setDashW + setDashH together, mouseup saves dash_width+dash_height (prefs +
  localStorage workDashWidth/workDashHeight), dblclick resets both. Edge grips unchanged. Check: tools/check_dash_corner_resize.py (playwright).
- V448 / 261225.05v (user: RN 창 표마다 내역복사; 「케이블 코어와 연결 안 됨」 누르면 케이블(방향·규격) 고르고 코어 번호 배정; 포트 표기
  I_P1=IN, U_P=P (user corrected SP -> P); data still I_P1·U_P1). rn_ports.rn_port_display + rows 'disp' + tsv uses it; JS rnPortName(p,id)
  everywhere ports are shown (M_P/S_P unchanged until the user gives 1차·2차 data: 1차 = IN·MP·SP, 2차 = IN·SP, 3차 = IN·P).
  rn_port_cables adds dir/spec/status. 코어내역 box: #ncCopyTop, #rnCmpCopy; red warn = button data-rnfix -> rnFixHtml row (cable cards
  data-rfc, hidden data-rlc, select data-rln, data-rlb -> existing bindRnLinks/rn_port_link). The always-open join list in the box was
  replaced by this (the 포트·가입자 window keeps rnLinkBox). Checks: check_rn_system_import.py, check_system_import.py.
- V447 / 261225.04v (user: 목록 ↑↓ 키, RN 내부와 케이블에 같은 코어ID면 버튼 없이 바로 연결, 코어내역 상자의 RN 포트 줄 누르면 경로, 도면 고르기 → 도면 목록·마지막 수정시간 한국시간).
  JS listStep/listKeys/listAt: arrows click the next [data-kl]/[data-wc] row; mousedown on #map gives arrows back to keyMove; a changed input keeps its arrows.
  rn_ports.py rn_port_autojoin_edit runs inside work_view_apply (non-light edits, both files, same undo group); skips SAME_ID_AUTO_SKIP / 되돌리기 / 작업정책 labels
  and hand-cut numbers (autoSameNumberExcluded). rnPortTrace: tr[data-rnp]. cloud/client.py korea_time_text: server UTC -> KST for the list and the old window.
  Checks: check_rn_system_import.py, check_drawing_picker.py.
- V446 / 261225.03v (user: 미완료 목록에서 신호확인필요 코어 경로가 보이는 채로 「RN 내부 안 이어짐」을 누르면 앞 경로가 남음; RN만 표시).
  Same day: 하나하나 넘길 때마다 그전 건 안 남게 -> every 현황 list row (data-kl, data-wc) starts with JS listPickClear(): rnFocus, route
  (not the user's 전체 연결 상자 = route.all&&allWant), clearRowTrace, durBlink/corePick/editN off, select(null,null); clearRowTrace bumps
  rowTraceSeq so a late trace answer is dropped. List, filter, scroll and picked row stay. Check: check_rn_system_import.py (UNDONE_JS).
  Also (user: 포트·가입자 보기 내용이 코어내역·현장조사 비교 안에도 같이): rnCmpHtml(n) in cmpHtml tail (every branch, only when the box is open)
  = port table + rnLinkBox; join buttons shared through bindRnLinks(n,root,msg,after) scoped to the window or #rnCmp. The window button stays.
  bindRn re-reads rn_ports when D or view changed (rnInfoAt), so undo / joins / view switch refresh it.
- V445 / 261225.02v (user: 함체 가입자 표시 위치가 다른 표시와 안 맞음). JS only: g.rn-subs at (x+22,y+20), width t.length*8+32, font 11 =
  same column/height as g.rn-bad (x+22,y-44) and mirrored to g.rn-level; bottom = 1 above the name card (y+41). V443 position (x+16,y+14)
  is replaced. Check: check_rn_system_import.py (badge column + name card).
- V444 / 261225.01v (user 2026-12-25: RN이나 함체를 철거로 지정하면 연결된 케이블 전부 철거, 이미 절단인 건 그대로). V441
  rn_remove_cascade now for RN_REMOVE_TYPES=('rn','hamche') (op node_info; 'sub' not). Same rules: only 기설 -> 철거 (절단·신설 kept),
  record in 'rn_remove_cables', restore skips cables whose far end is a 철거 rn/hamche (record moves there). Toast names the node.
  Check: check_rn_remove_cascade.py test_hamche_removed_cascades_too.
- V443 / 261224.47v (user: RN 오른쪽 아래 가입자 수 사람 모양 + 숫자; 1:4의 :4 = 가입자 포트 수; 코어ID 있는 것만; 코어ID 없이 가입자만 = 「사용안함」).
  JS rnSubPorts(n) = n.pids rows whose label is U_P<n> (old P<n>) with a core ID; map badge g.rn-subs at (x+16,y+14) teal with person icon,
  hidden at 0, title lists ports. RN_KIND_LABEL subonly = '사용안함' (was 가입자만) + panel/chip/tsv texts; subscriber details kept; 3차 rule
  (가입자 on a no-core port belongs to IN) unchanged. Checks: check_rn_system_import.py (browser badge + not-used test).
- V442 / 261224.46v (user: RN 내부 안 이어진 코어 누르면 RN 강조 + 어떤 포트인지; RN = 함체 + 내부 하나 더). work_views.py:
  rnport rows (bsig 'rnport', no cable) show 「RN 이름 · 포트」 (rnPortName: I_P1 -> I_P1 (IN)); pressing one = rnFocusSet: still red
  ring + 「포트 · 코어ID」 label (g.rn-focus, NO blink), pans only if off screen, list stays; Esc clears. splice_batch_run accepts
  'PORT:<RN>' as A or B (numbers = port_index order; port core ID copied to an empty cable number; 함체 refuses). JS splice tool:
  RN default B = 「🔌 RN 내부 (포트)」, port selects from api rn_ports rows. Survey/bulk parse: RN column '@@PORT:<RN>' or header
  「RN내부」, values = port label or order number; work_view_bulk_slot_ok for port slots. Check: check_rn_system_import.py, check_rn_ports.py.
- V441 / 261224.45v (user: 케이블-RN-케이블에서 가운데 RN 철거 -> RN 내부·지나는 코어 작업대상, 붙은 케이블 전부 철거). rn_ports.py
  rn_remove_cascade(store,node,old,new) called from op node_info (app pyw) only for type 'rn' (also runs in the mirror drawing):
  -> 철거 = every attached cable with status 기설 -> 철거 (신설·절단 untouched), ids kept in workflow_state 'rn_remove_cables'
  {RN id:[cable ids]}; 철거 -> other = only recorded cables still 철거 back to 기설 (far end a 철거 RN -> record moves to it).
  Work cores come from the existing rule (철거 cable core IDs) + V439 RN port rows. node_info result = dict(node,rnrm) when
  cables changed; JS edit() appends rnrm to the toast. 함체 철거 unchanged. Check: check_rn_remove_cascade.py.
- V440 / 261224.44v (user: 축소하면 흐르는 방향 화살표가 너무 작아 안 보임 + 화살표가 진행 방향으로 쭉쭉 가게). work_views.py
  traceFlow/traceFlowMid -> flowArrows(g,d,L,rev,col,ends): g.flow-arrows (data-len/n/ends/rev) with up to 4 g.flow-rider, each
  SMIL animateMotion (path=d, dur by screen length 1.6-9 s, begin -i*dur/n from document time 0 so redraws keep place,
  rotate auto / auto-reverse + keyPoints reversed) + path.trace-arrow. fitFlowArrows(gA,k) (also from fixLabels on zoom):
  scale(max(1,k*.85)) = same screen size, keyPoints trimmed by the 함체 symbol size at node ends ('ab' whole cable, 'b' half
  from the middle), riders shown 0/1/2/4 by visible screen length (<36/150/380 px). FLOW_ARROW_MAX=240 riders per draw
  (flowArrowBudget reset in draw). No blinking. Check: check_trace_flow.py (rider angle via getCTM, travels, zoom scale).
- V439 / 261224.43v (user: RN 내부 코어 끝까지 안 이어지면 도면 RN·내부에 표시 + 미완료코어에). rn_ports.py rn_port_path_end (follow splices
  from the port; ok = another port / sub / single-cable node / terminal_marked; openEnd or middle node = stop), rn_port_problems; scene node
  rnbad (app pyw, after+before); map g.rn-bad red still badge at x+22,y-44 (N차 badge is left); info counts nolink/stop + row warn; JS rnStop
  chip, warn column. work_view_rn_undone (after work_view_during_status in work_view_data): adds bsig 'rnport' rows (cable '', rn, rnport,
  rnwhy) or tags the existing row (done -> undone, OFF skipped); KSUB_T rnport, klActsBv rnGo -> rnGoPort.

- V438 / 261224.42v (user: RN 안에서 주변 케이블에 직접 잇는 게 제일 나음, 케이블 다시 뽑기 안 함). rn_port_cables nums [[n, core ID, joined
  here]]; JS rnNumOptions (same ID, empty, other ID (confirm -> replace=1), joined = disabled). rn_port_link(replace) overwrites another core ID
  only when asked. Export list removed.

- V437 / 261224.41v (user: RN 내부로 가는 코어가 케이블과 안 이어짐, 코어ID 찾기 경로 없음). rn_ports.py rn_port_autojoin (every RN port
  with core ID not joined -> rn_join_plan join; run at end of work_view_build_run, any file, any order), rn_port_ids (scene node pids for
  search), rn_port_cables (+info.cables), rn_port_link (op rn_port_link in app pyw: write port core ID/detail on an empty number, refuse other
  ID / taken number, connect; one undo). JS rnLinkBox in 포트·가입자 보기 (+📤 cable IDs copy), rnNolink chip opens it, runSearch rnHits +
  rnHitExplain (exact ID only on an RN port -> select RN + toast). User rule (2026-12-24): RN = 함체 + one more side (내부); same joining tools.

- V436 / 261224.40v (user: 표로만들기 탭 없애고 파일 넣으면 오른쪽에 그 화면 + 최대한 심플: 충돌 빨갛게, RN 안 연결·다른 연결 상태 한번에,
  도면에 넣기만). Tab 'build' removed; top button #fileIn 「📂 파일 넣기」 -> openBuild(); importFiles unfolds the side. buildPanel: header+닫기,
  drop zone, 「도면에 넣기」 (only primary) above 함체 이름 (V397 order kept), #bdChkBox = auto read-only check (bdCheck -> api node_build
  with table = work_view_build_preview): red rows (conflict+error, sorted first, skipped on save), 케이블 연결 per column (temp now in
  build columns), RN 안 연결 from rn.list (work_view_build_rn_list: port/core_id/detail/to/sub/state join|open|sub|idle|bad).
  Paste grid in <details id=bdPaste>, records/open ends/jc/undo in <details id=bdMore>. 지우기 and long help removed. Check re-runs on name
  input (600 ms) and grid edits (900 ms) by replacing #bdChkBox only (keeps focus). check_system_import + check_node_build updated.
- V435 / 261224.39v (user: 전도면 현황 보류 자리에 신호없음/해지, 보류는 오른쪽). JS only: statusBody(before) tiles = d:done (bc-boffc) ·
  d:undone · d:off 「신호없음/해지」 (boffc = confirmed or V425-auto both-OFF, bstate stays 'done') · d:hold. kpiCollect before view:
  d:off = bstate done && bsig off; d:done excludes bsig off. Python bstate/bdone unchanged (후도면 targets, 확정 풀기 still work); progress %
  still counts OFF as finished. test_drawing ER guide wording updated. Checks: check_final_confirm, check_errcore (tile order).

- V434 / 261224.38v (user: RN 3차·규격 등은 이름·기설 오른쪽). JS rnHeadChips(n) in the node title row (RN N차, 규격, 전산화번호, 장비ID);
  rnBox keeps only the 「…로 추정」 note, counts and buttons. RN title buttons wrapped in span.rn-btns (rnListBtn + infoBtn, nowrap, margin-left
  auto). V432 failed check_node_panel_buttons (literal title-row string) and was never released; its changes ship in V434 (V433 was taken by another thread).

- V433 / 261224.37v (user: 코어내역 표 — 코어 누르면 보라 칸 테두리 이상, 코어ID·내역 분리, 케이블 칸 제목 너무 김). work_views.py cmpHtml:
  columns 코어ID (td.nc-id) · 코어내역 (td.nc-det) · cables (th.nc-cab = cmpShortName(dir): drop 「임시 」 and (...), last '_' part,
  10 chars; cmpShortNames adds ①② on equal names; title = full dir + cable ID/spec) · 신호 only if any row has one. Selected row
  tr.nc-on = background #f3eefe + left border #7c3aed (no outline). 「현장: …」 text only in the row tooltip. TSV copy unchanged.
  Check: tools/check_node_compare_layout.py (fake names only). check_node_panel_buttons: termBtn only has to come before infoBtn (V432 put rnListBtn between).
- V432 / 261224.36v (user: 「77」 RN, 포트·가입자 보기 → 시설 정보 고치기 왼쪽). work_view_build_run kind rn, not found by name: an RN with the
  same rnId or same I_P1 core ID (exactly one) is the same RN -> renamed to the parsed name, warn shows the old name. JS rnListBtn(n) in the
  node title row before infoBtn (id rnList kept; removed from rnBox).

- V431 / 261224.35v (user 2026-12-24: 1:4 RN이 2차로 표기). Name line 「국사(신)_101_103031_이름_101-2-6_1744X111(1:4)_ID」 has no "RN":
  rn_name_line/rn_parse_name accept RN OR 전산화번호 (RN_CODE_ANY), only the FIRST cell of a row (core rows start with core ID);
  RN_SPEC_IN_TEXT 3rd pattern = code + (1:4); name = last 「텍스트_숫자…」 joined (포항장성101-2-6). rn_guess_spec: only M ports -> 1:M;
  rn_spec_level: m>0, s=0, u=0 (old wrong guess 1-4:0) -> 3. _build_name_eq: same 전산화번호 = same RN. JS fiRnName/fiRnShort same.

- V430 / 261224.34v (user: 전도면에선 내역이 하나로 이어진 것 같은데 내역다름이라고 나옴; 코끼리/고양이처럼 양쪽이 달라야 함).
  bsame normalizes whitespace (' '.join(split())). JS detDiffLine(it) (orange .det-diff box above the bv actions; klActs bv
  branch moved into klActsBv) groups bslots by normalized detail and names cable + number. bsame still compares ALL slots
  (a differing middle number counts; the box shows where). ER practice drawing: diff cases = ' 코끼리' on K-12, ' 고양이'
  on K-23/K-34 (er_test_detail(...,end2)). Check: check_er_test_drawing.py (test_diff_words, test_space_only_is_same).

- V429 / 261224.33v (user: 전도면 완료 + 내역다름 코어는 후도면 불일치정리에 나와야 하는데 안 뜸). Cause: mmrows only from the
  after path (comp1); before a core is moved the after piece is one cable with one value. work_view_after_status now adds a
  pre row (pre=True, targets=after cells of the core: before path cells present in after + comp1) when bstate=='done' and the
  before path IDs/details differ (OFF = offscope, never). v1/v2 from work_view_mm_sides(gb,compb). snap = before values +
  distinct after target values; once 정리완료 it stays out unless the after cells differ again. path_align_many items take
  slots (targets) and align each one's after component; JS go()/bulk send slots for pre rows. Check: check_mm_pick_align.py
  BeforeDoneNotMovedTests (ER practice drawing).
- V428 / 261224.32v (user 2026-12-24: 시스템 RN 엑셀 → RN). rn_ports.py rn_parse_name (T_ prefix off, 전산화번호 \d{4}[A-Z]\d{3,4},
  spec via RN_SPEC_IN_TEXT, trailing _digits = 장비ID), rn_name_line (row with 1-2 cells), rn_port_cells (merged B:C -> base 2, decided per
  sheet in rn_system_block), rn_system_block. work_views: work_view_system_table head = row with 코어ID AND 코어명 (RN 연결선로 header also
  has 코어ID), stops core rows at name/port rows, returns rn; work_view_build_run kind rn (RN-only file = rn_only, no cable columns),
  _build_name_eq (long RN name == short name) for found/temp/접속점 matching, temp node -> type rn + short name; work_view_build_rn ->
  rn_ports_apply + extra rnId/rnCode/rnFull + warns for ports not joined. rn_ports_plan: spec without M/S = 3차 -> M_Pn alias U_Pn,
  subonly 가입자 moved to subs[I_P1].via (port keeps 'to'). Info rows: ref, note; tsv +번호,메모. JS fiRnName/fiRnShort. Real files
  have people's names: tests use made-up data only (check_rn_system_import.py).

- V427 / 261224.31v (user 2026-12-24: 함체로 만든 걸 IJP나 가입자로, 케이블은 철거 등으로 — 마우스 오른쪽 클릭). work_views.py JS openCtx
  (contextmenu on g.node, g.cable and cable label g.lab-c; svg mousedown ignores button 2 on node/cable so no pan): #ctxMenu =
  node: kinds CTX_KINDS (hamche / rn / sub+subscriber|repeater|ijp) + status; cable: status. Status reuses cable_info / node_info
  (same body as the info form) ; kind = new op node_type (app pyw) -> workflow.work_view_set_node_type on view file + mirror.
  Leaving rn/sub (or rn<->sub) deletes that node's ports + PORT: splices (asked first via confirm = work_view_node_type_warning
  over both files); cable-to-cable splices at the node always stay. Locked hamche and RN in an rn_swap pair are refused. No menu when
  !LIVE or shared view-only (#shStrip.on). Check: tools/check_node_type_menu.py.
- V426 / 261224.30v (user: 케이블 정보 고치기 한번 열면 다른 거 열어도 계속 열림). work_views.py: infoOpen was one global flag.
  New infoKey + infoFoldOnSwitch() (called at top of renderSide, infoBtn, infoForm): when sel kind:id (cable/node) differs
  from the last one (incl. no selection), infoOpen=false. Same item re-render keeps it open. Applies to 시설 정보 고치기 too.
  Unsaved typing was already dropped on switch (form re-renders from the new item), so nothing new is lost. Check: tools/check_info_fold.py.
- V425 / 261224.29v (user 2026-12-24: 전도면현황에서 양쪽신호 같고 양쪽코어내역 같으면 알아서 완료). during_status: auto = key not in
  released and bsame and not er and key not in stopb and (ready or offready) -> bstate done, bconf '자동', bauto. stopb = keys with
  row kx (work_view_data: _wv_open_stops(before) = numbers with an ID unjoined at a 2+cable / RN node that is not 끝단, signal
  ignored, so both-OFF ER cores are caught; the 연결 검사 skips OFF). 「확정 풀기」 adds the key to workflow_state
  work_view_auto_released (stays out of auto until 최종확인). Auto writes nothing; V339 후도면 clearing stays on pressed 최종확인 only.
  check_final_confirm runs its button cases with every key released. ER test drawing: 1 and 5 start auto done.
- V424 / 261224.28v (user 2026-12-24: 코어를 클릭하면 해당 케이블의 코어위치로 가서 수정하기 쉽게). work_views.py kpiGoRow(cid,n,t):
  현황 list row ([data-kl], not mm/aoff/no-n) and 작업코어 row ([data-wc], after slot in 후/전+후 when shown, else from slot) ->
  unfold side (setSideOff(false)), select('cable') only if another cable, restore kpiPick/wcPick + .dash-b scroll, editN=n,
  renderCable, scroll row, traceRow (row's own trace id == list id) else blinkCore with origin cable. Returns false when the cable
  is not shown in this view (old blinkCore path). klAct buttons untouched. Check: tools/check_kpi_go_row.py.
- V423 / 261224.27v (user 2026-12-24: ER 코어 = 1·2·3·4 중 가운데에서 멈춘 코어, ON이면 끝까지 가야 함; 경우의 수 테스트 도면).
  work_view_during_status: erb = keys with any 전도면 slot r['ks'] (sys_before = breaks + unfinished real IDs). er = extra|sys|erb.
  er & sig on -> bsig 'brkon' (never ready, label 「이어야 함 (ON·끊김)」, AFTER_SIG_WHY too); er & sig off -> 'off' (one end OFF is
  enough). bbrk = er and bsig!='sys' (now also for work cores). Both-OFF ER cores are not in sys_before (OFF not required) -> no bbrk.
  The two "one end enough / ER OFF confirm -> 완료" parts are the coordinator's proposal, told to the user as such.
  planning/test_drawing.py build_er_test_drawing + ER_TEST_CASES (28: n, kind, sig 함체1, sig far end, diff, first bsig, text);
  HTML 「🧪 신호·ER 연습 (4함체)」 (tabTestEr, api test_drawing {kind:'er'}). 함체1 named 「함체1 (국사)」 so 불일치정리 ① = 함체1.
  다른 표기 sits on K-12 (not the cut K-23) so 내역 다름 survives into 후도면 불일치정리 (8 ON cores).
  Store.connect: an empty number now takes the detail of a then b (was details[0] of a set = random per process).
  klActs: brkon/mix rows show guidance + cfSlots. Check: check_er_test_drawing (verdicts, full route to 100% both views).
- V422 / 261224.26v (user: 함체 창 밑의 선번조사결과입력 버튼 삭제, 끝단함체로 지정 = 시설 정보 고치기 왼쪽, 코어 접속(두 케이블) =
  선번조사결과입력 오른쪽). work_views.py: renderNode no longer renders surveyBtn/termBtn lines; termBtn(n) now = compact title-row
  button (+ ⛳ 끝단함체 pill when n.term), explanation in title, CSS .title-row .term-btn margin-left:auto. cmpActions(n,v) =
  row #svOpen (any view with n.edit.before) · #spOpen (toggles spT.open; spHtml closed = '') · #ncCopy, inside #ncBox when open,
  right after it when folded (toggle re-renders). bindSpOpen(n) split out of bindSpliceTool. Check: tools/check_node_panel_buttons.py.
- V421 / 261224.25v (user: 케이블(시스템상 끊김 있는) 눌렀다가 함체 누르면 함체 정보·함체 경로 안 나옴). Cause: node click
  handler had `if(route&&route.ends.some(e=>e.node===n.id)){routeEnd=n.id;select('cable',route.cable)}` (V201 end pick) ->
  clicking an end/stop 함체 kept the cable panel. Removed (end pick stays in panel list + map end pills). New nodeClickClear()
  before select('node') on map node / name tag click: clears core trace (clearRowTrace, durBlink, kpiPick), routePick/boxSel, editN.
  nodeRouteOn allows route.all (코어연결도 보기) and needs !routePick. Check: check_node_dest (cable route -> end node, broken cable ->
  stop node, core row -> node, picked box -> node, node -> node).
- V420 / 261224.24v (user: 불일치정리에서 1번 내역·2번 내역·제3의 내역 중 골라서 맞추기; 수정했으면 수정했다고 따로 남겨야 앎).
  work_views.py: work_view_mm_sides(g,comp) orders a linear path end to end; ① = office end (away from rn/sub node type, else the
  end named MDF|FDF|OFD|국사), ② = other end, value = first non-empty walking in; mid = other values; known=False + why when it
  branches or no office side (then drawing order). mmrows carry v1/v2/vmid/n1/n2/known/why/edited, slots in path order.
  「내역 수정」 record: workflow_state work_view_detail_edits {slots:{cable#n:{b first value,a,at,who,how}}, log:[...]} written by
  work_view_path_align(...,who=...) (only numbers that changed; first value kept); undone with Ctrl+Z (history covers workflow_state).
  Scene mismatch.edits {before,after} (work_view_edit_marks) + mismatch.elog (after, newest first). Ops: path_align (now records,
  how/n1/n2) and new path_align_many (one apply = one undo, touches mm slots). JS: mmRow (checkbox + ①② lines), mmActsSides,
  mmHeadBar (bulk ①/②/③ + 「✎ 수정 기록」 switch to kpiSel 'a:ed', kept even though no tile), mmPrevBox preview, edRow/edActs,
  slotTags 「✎ 내역 수정」, kSub 'aed'. 정리완료 rule unchanged. Check: tools/check_mm_pick_align.py (incl. playwright).
- V419 / 261224.23v (user: 함체에서 양단케이블 골라서 코어 접속시키는거). Node panel 「🔗 코어 접속 (두 케이블)」 (spliceTool/spHtml/
  bindSpliceTool after termBtn; closed by default = one button, spT state per node+view). A cable a1~a2 <-> B cable b1~b2 (empty B end
  = same count ascending; reverse ranges ok) -> 미리보기 (read route splice_preview -> workflow.splice_batch_preview = same
  splice_batch_run on a :memory: copy) -> 「N개 한 번에 접속」 (edit op splice_batch, one work_view_apply = one Ctrl+Z).
  splice_batch_run never replaces a join: busy (joined elsewhere at the node, partner shown), same, missing, status (해지·끊김),
  empty (both no ID/detail unless temporary), skip_diff (field drawing + different real IDs unless allow_diff, 전도면 only),
  error (Store.connect refused, e.g. 후도면 different IDs). Uses Store.connect (field_slot_connect in field drawings).
  Old spliceForm/bindSplice still unused. Check: tools/check_splice_batch.py (incl. playwright).
- V418 / 261224.22v (user: 코어방향은 내가 클릭한 케이블·함체를 중심으로 퍼져나가게; 코어 하나 클릭 땐 N번 배지가 있으니 연결상자
  안 보여도 됨; 연결상자 클릭 등 다른 경로 표시도 새 방식으로). work_views.py: traceDirs origin = sel cable / rowTrace.cable /
  traceOrigin.cable (blinkCore 3rd arg from 현황 list it.cable, fixGo) or sel node / traceOrigin.node; steps before it run back to
  the path start, after it on to the end, the clicked cable = 'mid' -> traceFlowMid (two sampled half polylines from the middle,
  class trace-flow mid). No origin on the path = old office rule. Shift range: rangeGroups (all traced groups) feed traceDirs
  while rsel. coreOnly() (route && !route.all && routeCore!=null && traceSet.size): routeBoxes/routeLabels skip, route glow off,
  fade = trace rule. Cable click route (not route.all): glow + traceFlow in route.colors from routeFrom() (BFS over
  route.splices from route.cable, clicked = 'mid'). Box pick: routeChain out.from {cable: entry node}; pressed (#f59e0b) and
  partner (#c026d3) and onward (#c026d3) cables = rb-cable-hi glow + traceFlow in that colour. Left: route.all solid band,
  corePick orange selection. Checks: check_trace_flow.py (spread, route, core-only, Esc, box pick), check_work_view_row_trace.
- V417 / 261224.21v (user: 임시 함체를 다른 이름으로 한 번 바꿔 저장하면 알아서 임시 빼기, 같은 이름일 수 있으니 버튼은 남김).
  node_info on a temp node: work_view_temp_renamed(old,name) (typed name != tempName) -> temp_rename + temp_node_confirm (merges
  into an existing real 함체 of that name, no extra prompt, same as the button); same name keeps it 임시 (V402 behaviour).
  check_system_import test_rename_temp_confirms (replaces test_rename_temp_keeps_temp).
- V416 / 261224.20v (user: 함체에 따로 끝단함체로 지정할 수 있는 것 추가). Uses the existing Store.set_node_terminal
  (extra 'terminal', recorded/undoable) = terminal_marked -> cable_terminal, so completion (cable table 연결, 현황 via V405),
  cable_route_overview (V414 함체 routes 도착) already follow it. Added: op node_terminal (view + mirror), scene node
  term flag, node panel termBtn (⛳ 끝단함체로 지정 / 끝단함체 풀기), drawing badge 「끝단」 (.term-badge),
  work_view_stop_points + work_view_breaks 표 rule skip terminal_marked 함체. Same-ID 2-cable breaks still show.
  Check: check_open_end_pass test_hand_marked_end_node.
- V415 / 261224.19v (user: 함체 누르면 코어내역 + 현장조사결과 넣으면 같음·다름·없음을 색으로). work_views.py:
  _node_link_pairs(store,node) = (current, system, surveyed) shared with work_view_node_copy (system = node_system_links
  snapshot, else rebuilt from the survey log). work_view_node_compare(store,node,compare): rows same/diff/field_missing/
  system_missing/none (plain when no survey or 후도면). diff row cells = the field pair holding the system pair's first slot
  (cable order) so it reads 2 -> 3; field_text lists every touching field pair. Read-only route 'node_compare' (App
  work_view_node_compare: 전도면 compares, during/after = 후도면 plain). Page: cmpBox(n) right under midBox in renderNode (V414 removed the side destBox; map route stays),
  chips filter (cmpFilter), row click = cmpTrace (copy of old destTrace), copy tsv, open state localStorage workCmpOpen. Check: tools/check_node_compare.py.
- V414 / 261224.18v (user: 함체 클릭하면 옆에 코어행선지가 아니라 도면상에 어디로 쭉쭉 뻗어가는지). V410 side box (destBox) REMOVED.
  node_core_destinations now also returns per attached cable route {crossed cable: node entered from ('' both ways)}.
  Page: renderNode -> loadNodeRoute(n) (api node_dest) -> nodeRoute {node,view,list(color NR_COLORS per attached cable),by}.
  nodeRouteOn() only while that node is selected in that view and no cable route / core trace / msel>1 / prioPick / corePick /
  drawing tool / 끄기 (nodeRouteOff). draw: nrOn fades other cables (route-off), nodeRouteCable glow, nodeRouteFlow =
  traceFlow(c,g,line,from,color) (traceFlow got a colour arg, default purple). nodeRouteLabels after stopDots: pills
  (g.nr-pill, labScale'd in fixLabels) under each end node 「N번 M코어 도착」/red 「✕ … 멈춤」 (+ blinking red dashed circle)/
  purple 임시 끝, and map legend #nrLegend (top-right, 끄기). Check: tools/check_node_dest.py.
- V413 / 261224.17v (user: 위쪽 메뉴 — 「열린 도면: 현장반영 ⇄」 삭제, 「전체 연결 상자」→「코어연결도 보기」(켜면 「코어연결도 끄기」),
  「📊 엑셀 도형」→「📊 도면을 엑셀로」; 도구 상자를 위쪽 메뉴 줄 위로도 자유롭게). work_views.py: switchKind button stays in the page
  but display:none (function switchKind kept for check_work_views). placeTools(): a moved tool box = .tools.tb-moved
  position:fixed z-index:60; toolsPos still relative to #canvas, clamped to the WINDOW (not the canvas) + window resize re-places,
  so it can go over header.top and always be dragged back. Check: tools/check_top_menu_tools.py (playwright).
- V412 / 261224.16v (user: 코어 경로 깜빡임 대신 다른 안 -> 시안 4장 중 「흐르는 점선 + 화살표」 고름). work_views.py draw():
  traced cable = steady glow path.trace-glow (#a855f7, 26, .22, under the cable) + traceFlow(c,g,line,from) on top: path.trace-flow
  (#7c3aed 6px dash 14 12, @keyframes traceFlow dashoffset -26 in .9s, .rev = reverse, flowPhase() one clock) + 2 notched
  path.trace-arrow at 22%/78%. traceDirs() -> {cable: entry node} from traceResult.groups paths (node walk from shared cable
  ends, not names); path turned to run toward an rn/sub end, else away from a name matching MDF|FDF|OFD|국사, else trace order.
  Direction vs drawn line by geometry (line start nearer the entry node), since c.d is not always a->b. No traceResult
  (duringBlink, range pick, inbox cable sets) = .still dashes, no arrows. trace-blink/traceBlink removed (BLINK_MS stays for
  others). Checks: check_trace_flow.py (new), check_work_view_row_trace.py (flow instead of blink).
- V411 / 261224.15v (user: 158306 5번 시스템상 끊겼는데 완료 + 「임시함체가 끝단이란 건 아니야, 임시든 뭐든 끝단이면 끝단」 +
  「RN의 IN이나 포트에 들어가는 것도 끝단」). REPLACES V401: removed open_end_terminal (openEnd degree<=1) and the virtual
  joins (open_end_attach, work_view_open_end_links) from completion_report, field_slot_audit, mismatch pieces, jb and stop
  points. 임시 함체 = normal 함체: 1 cable = 끝단, 2+ cables unspliced stop = 미접속/시스템상 끊김. V403 real joins stay;
  work_view_breaks lists unjoined same-ID pairs at 임시 함체 as 끊김 (auto joiner = work_view_open_end_join only; same_id
  auto/button skip openEnd nodes so joins stay remembered). Stop points: openEnd no longer skipped; RN = stop when the core is
  not joined to any RN port (port splices tracked as port_at). Real drawing: 19 cores at 임시 1543F573 now 미완료.
- V410 / 261224.14v (user: 함체를 클릭하면 함체에 붙은 케이블들의 코어들이 가는 내역 표시). cable_route_overview.py
  node_core_destinations(store,node) (read-only, field_slot_audit net incl. V401 virtual links): per non-드랍 cable at the node,
  each used number is walked AWAY from the node along splices to where it ends -> state 도착 (cable_terminal / RN port) /
  미접속 / 임시 끝 (임시- ID) / 순환; here = what it is joined to inside this node; groups per (dest,state) with number ranges.
  App work_view_node_dest (read route 'node_dest', before -> 현장반영, during/after -> 후도면). Page: destBox/bindDest in renderNode
  right after midBox (#ndSlot, cache per view|node, localStorage workDestOpen); group click = focusOn, row click = destTrace
  (purple trace, panel stays on the node). Check: tools/check_node_dest.py.
- V409 / 261224.13v (user: 시스템상 끊김 코어에서 한쪽 신호 OFF -> 「한쪽만 OFF」만 뜸, 시스템상 끊김 주석도 유지). work_view_during_status
  before rows: it['bbrk'] = (extra or sys) and bsig!='sys'. JS kSubs(it) = [kSub, 'sys'] when bbrk -> 보기 chip counts/filter
  include it in 시스템상 끊김 too; list row shows an extra red 「시스템상 끊김」 tag. Check: check_open_end_pass (10 tests).
- V408 / 261224.12v (user: 더 하면 좋은 것 1·2 = 끊긴 지점 빨간 점 깜빡임 + 미완료 목록 멈춘 함체별 묶기). work_views.py
  work_view_stop_points(store,slots,breaks,skip_removed) -> {slot:[node ids]}: only for slots already 미완료 by the shared rule
  (전도면 ks or db False; 후도면 da False; 임시- IDs skipped), piece = splices + V401 open-end links; a piece end is a stop
  when the node is type hamche, not openEnd, and has 2+ cables (after store: 철거/절단 cables ignored); work_view_breaks node
  goes first. work_view_stop_map -> D.stops {before,after} keyed by work_view_key (app pyw must pass stops= in the scene dict).
  Page: stopsOf(id) (during view falls back to before), stopDots() after prioMarks in draw = blinking red dot (.stop-dot,
  stopBlink) at the traced core's stops + stopPick (group head click, 15 s). kpiListBox: #klByNode toggle (localStorage
  workKpiByNode) sorts kpiItems by first stop name, .kl-grp heads (data-stopn -> stopGo focus+dot). Check: check_stop_points.py.
- V407 / 261224.11v (user: 케이블에서 코어 볼 때 신호없음 코어는 회색 줄, 신호 있는 코어는 연한 파랑). work_views.py renderCable:
  row class + sgc(r,side) = ' sg-on' / ' sg-off' from sigOf(r,side)[0] (side d in 전+후도면, b/a otherwise); other signals plain.
  CSS tbody tr.sg-on td #e3f2fd, tr.sg-off td #eceef1 + gray text, placed BEFORE hit/boxhit/bad/editing/rsel so selection wins.
  tr.editing now #c7d7fe + 4px blue bar on td.no (was #e8f0ff, too close to ON blue). Check: tools/check_core_row_signal_color.py.
- V406 / 261224.10v (user: 케이블 클릭 -> 빨간 글씨 상자 누름 -> 코어 목록에서 시스템상 끊김 코어 누르면 상자 케이블이 먼저
  도드라져 코어 경로 강조가 잘 안 보임). work_views.py dropBoxPick(): traceRow (core row click) and pickRange (Shift range)
  clear routePick/boxSel, so the orange/magenta box-cable glow and the 30% faded boxes go away and only the purple core path
  stands out. boxRows (yellow rows of the box's numbers) stay so the next core can be picked; Esc 'route' step now also clears
  boxRows. Check: tools/check_core_pick_drops_box.py (red 끊김 box).
- V405 / 261224.09v (user: 케이블 표 연결 「미완료」(158306, 1543F573에서 미접속)인데 전도면 현황 미완료 0). Cause: 현황 rows =
  작업코어 + ks only; ks came from mismatch pieces + work_view_breaks, not from completion. A one-piece real core that stops
  unspliced at a real middle 함체 (user had 확정'd 임시 1543F573 by hand, no file) = completion 미접속 but not ks. Fix:
  work_view_data adds completion entries (complete False, required, causes unconnected/endpoints/split, real ID) to
  sys_before -> ks/kb -> 현황 미완료. 해지 cores are NOT skipped. Check: check_open_end_pass test_unfinished_core_counts_in_status.
- V404 / 261224.08v (user: 오른쪽에 나온 이 부분(작업도면 요약·탭·내용) 안으로 넣을 수도 있게). work_views.py: button #sideFold
  (right edge of main, middle) + \\ key (not while typing) -> setSideOff/toggleSide: body.side-off hides .side and .side-grip
  (display:none only, so unsaved typed input stays), grid column 0, map keeps zoom % and left edge (vb.w/base scaled by width ratio).
  Saved: prefs side_off (0/1, App.work_view_prefs) + localStorage workSideOff. Check: tools/check_side_fold.py (playwright).

- V403 / 261224.07v (user: 양쪽에서 만들다 가운데 함체에서 만났는데 그 함체 기점으로 양쪽 코어가 자동으로 안 이어짐 ->
  자동연결). work_views: work_view_open_end_groups / _join_pairs (openEnd 함체, real ID on exactly 2 cables, both unspliced
  there, not autoSameNumberExcluded) / work_view_open_end_join (store.connect + remember in workflow_state
  work_view_open_end_joined) / work_view_open_end_unjoin (work_view_build_run calls it for the target node first, so the
  node's own 표/파일 wins). Joins run: end of 전도면 edits (work_view_same_id_auto), 「같은 코어ID 끊김 잇기」, and once on
  page open (D.open_joins -> op open_end_join, after V388 open_pairs_join). work_view_breaks now lists openEnd 함체 only for
  3+ cable groups (pick UI). V401 virtual links stay for display. Check: tools/check_open_end_pass.py (8 tests).
- V402 / 261224.06v (user: 함체명 고칠 때 임시라고 붙어 있지 않게). infoForm name field shows n.name without the 「임시 」 prefix
  for temp nodes (+ note). node_info: temp node -> no set_node_details; work_view_temp_rename(store,key,name) sets name
  「임시 Y」 + tempName Y (typed 「임시 …」 stripped). Still temp until 「✔ 확정」. check_system_import test_rename_temp_keeps_temp.
- V401 / 261224.05v (user: 9513762 등 14코어가 「시스템상 끊김」인데 확인해 보니 안 끊김 + 「임시함체든 함체든 끝단에 있는건
  따로 연결이 없어도돼」). Cause (checked on the user's real drawing): every one met only at 「임시 1543F573」 (openEnd, 2 cables,
  no splice data) -> 2 pieces -> sysbrk + completion 미접속. Fix: offmap_links open_end_nodes / open_end_terminal (openEnd
  함체 degree <= 1 = 끝단) / open_end_attach (same real ID on exactly 2 cables there, unspliced -> virtual link, never saved),
  used by completion_report + field_slot_audit; work_views work_view_open_end_links joins pieces + path-end degree (jb) in
  work_view_signal_mismatch and work_view_data. 3+ cables = still broken; confirmed node (no openEnd) = real splices only.
  Check: tools/check_open_end_pass.py. Real drawing: sysbrk 56 slots -> 0, completion false 94 -> 0, nothing else changed.
- V400 / 261224.04v (user: 함체 파일 넣으니 「여기에 놓으면 시스템파일을 불러와요」에서 멈춤 + 지우기·도면에 넣기를 함체 이름 위로).
  Could not reproduce with synthetic drops (sample file loads fine in every view); overlay made self-healing: dragover heartbeat
  (400 ms without dragover -> off), dragleave with no relatedTarget -> off, dragend/blur/keydown/mousedown -> off, drop listener
  in capture phase closes first then toasts 「불러오는 중」 and catches errors. window.fiOverlayOff. work_server
  WORK_SERVER_BIG_ROUTES += 'edit','node_build' (288C system sheets with long 코어명 can pass 64 KB). buildPanel: bdMsg + ed-b
  (지우기/도면에 넣기) moved above the 함체 이름 row. check_system_import browser part checks overlay + order.
- CI split (2026-12-23, user 「ㅇㅇ 해줘」 to splitting release checks): publish.yml job `checks` = matrix shard 1..8
  (windows-latest, fail-fast false), each runs unittest + materialize + `python tools/run_release_checks.py --shard K --of 8`;
  job `publish` (needs: checks) = materialize, build_release, check_cloud_server, publish_release, verify_download.
  NEW CHECKS GO IN tools/release_checks.txt (`command | name | seconds`), NOT as publish.yml steps. Split = longest-first by
  the seconds column (blank = 8 s); every check runs once, a failing check does not stop its shard (all failures listed at
  the end, ::error::FAILED lines). Shard count: RELEASE_SHARDS env + matrix list (test_release_checks keeps them in step).
  Logs: per-shard job, each check inside ::group::.

- V399 / 261224.03v (user: 함체 사이 간격 좁으면 케이블 규격 안 보임, 이질적으로 튀어나오는 건 싫음 + 축소하면 함체 이름이 안 커져서
  안 보임). work_views.py fixLabels: cable pills are no longer hidden the moment they touch something. Obstacles = 함체 symbol
  (35*sn box, analytic), name card (g.lab-n rect), .rm-mark (철거 X/절단 ★, class added), placed pills. A pill that clashes
  runs labSpot(): slide along its own cable (points sampled once per drawn line, labPtsMemo; ~1 try per 8 screen px) at 100%,
  80%, 66% of k, then beside the line (touching, then up to 2 pill heights out); labPlace() = translate+scale transform. Hidden
  only when nothing fits. Roomy pills untouched. Now also applies at <=100% zoom (pills used to sit under 함체 there). Writes
  first, then reads, then moves (no per-label relayout); speed ~ same as before on a 300-함체 grid. Names: one clashing pair
  used to shrink ALL names to 55%; now fold all to 2 lines, shrink only clashing names (min 80%). check_tight_cable_labels.
- V398 / 261224.02v (user: 글상자(연결상자) 글자크기 조절하는 거 필요). Top bar 「연결상자 글자 가− N% 가+」 (#boxFsDn/#boxFsVal/#boxFsUp)
  next to 전체 연결 상자: boxFsPct 60..250 step 10 (boxFsClamp), dblclick % = 100. Saved in localStorage workview.boxFont and
  prefs box_font (work_view_prefs clamps 60..250), loadPrefs restores. routeBoxes place(): w/h ×boxFs(); text font 13×fs, line
  step 17×fs. xcap box gets fs=10×boxFs → xlsx_drawing uses b['fs'] (5..30, default 10). 함체 이름 축소 크기는 다른 작업 (fixLabels).
  Check: tools/check_box_font.py (BOXFS_SHOT=/tmp/x saves -100/-170 screenshots). check_xlsx_drawing 'capture cleared' was flaky
  (timing) on baseline too: now polls up to 3 s.

- V397 / 261224.01v (user: 코어 고칠때 0.1초로). Cable-panel core save no longer awaits: save.onclick patches the row
  (savePending key cable#n -> {patch, old, tok}), opens the next row, queueSave() chains onto saveTail (strict order, noscene,
  __q:1). Row mark saveMark(): 「저장 중…」 / red 「저장 안 됨: reason」 (saveFailed; old values restored; only latest tok clears
  pending; success clears saveFailed). applyScene re-applies pending patches; api() POSTs without __q wait for saveTail while
  savePending is non-empty (other edits, undo, quit keep order). Queue empty + any saved -> sceneSoon() once. beforeunload asks
  while saving. check_lag_cache test_browser_quick_save covers order, timing, refusal.
- V396 / 261223.22v (user lag request; coordinator: aim 1-2 s for core edits, results identical). completion_report can't be made
  incremental safely (shared mutated net state), so the check itself is unchanged; instead: page sends noscene:true on cable-panel
  core saves (save.onclick jobs incl. core_signal). App route wrapper work_view_scene_forget_around sets _work_view_noscene for the
  call; work_view_apply then answers without 'scene'. Page patches the saved row (b/bd, a/ad, sb/sa), opens the next row, then
  sceneSoon(): one api('scene'), newest answer only (sceneSeq), #chkBusy 「검사 중… (저장은 끝났어요)」, sideSnap/sideRestore keep
  typed values+cursor of inputs[data-f] through renderAll. Save answer 0.2-0.45 s on the 60-함체 test drawing; background check
  unchanged (~4-6 s). Other edit paths still answer with the scene. check_lag_cache test_noscene_answer + test_browser_quick_save.
- V395 / 261223.21v (user: 렉이 좀 심하다 렉좀 줄여). Measured on a 60-함체 drawing (288C/144C/72C, ~9k cores): browser render
  fast (0.1-0.3 s); the lag was server-side on the Tk thread. (1) App.refresh() returns early via work_view_skip_refresh() while
  _work_view_main and the Tk window is withdrawn/alpha<=0.05 with no viewable Toplevel (sets _work_view_refresh_stale;
  work_view_unveil repaints). Hidden repaint cost 3-8 s per HTML edit and blocked after every 함체 move flush. (2) work_view_scene
  = cache by work_view_scene_key (live store id/path/kind/data_revision/total_changes + work_view_file_stamp of the other gis/
  before/after files: size+mtime_ns, non-empty -wal, SQLite header counter); body moved to work_view_scene_build; returns a
  shallow copy. Forgotten in work_view_apply/history and by a wrapper on every page route not in WORK_VIEW_READ_ROUTES.
  (3) work_view_stores(keep=True) keeps the other drawing's :memory: copy while its file stamp holds and its total_changes is
  unchanged. FakeApp needs work_view_scene_build/_key/_forget. check_lag_cache.py. Edit still ~5 s on that drawing (both
  completion_reports rebuilt) - next step if still slow: incremental completion or scene parts per side.
- V394 / 261223.20v (user: 같은 번호에 다른 코어ID여도 잇긴 해야 함, 따로 표시). work_view_join_open_pairs no longer skips
  clashes: kept cable keeps its value, both sides saved in workflow_state work_view_join_clash {cable#n: {cable,n,keep,other}}
  (keep/other = {node,name,id,detail}). work_view_join_clashes(store) = still-open ones (number holds one of the two ids).
  work_view_join_clash_pick + app op join_clash_pick (mirror). node_build/open_pairs_join mirrors copy notes
  (work_view_join_clash_copy). Scene jclash (전도면). Page: slotTags 「코어ID 다름」, cable panel jcBox (two pick buttons),
  표로 만들기 tab list #jcList; bindJc.
- V393 / 261223.19v (user 2026-12-23 「응 둘다 해줘」): (1) 후도면 현황: a scope core whose 전도면 bsig is not settled
  (AFTER_SIG_WHY: halfoff, half, chk, sys, mix, hold, undone) is never ready/done -> reasons ['sig',...] + why text first;
  AF_GROUPS 'sig' 「전도면 신호 확인 안 됨」 (no 자동 배치 button), durName('sig'). Only ready/off/exc count as settled.
  check_after_final_confirm.test_unconfirmed_signal_is_undone. (2) work_tally prep = both cables 신설 at ANY node (V381 needed
  node role 신설) — patch from the 작업 코어 수 집계 thread; check_work_tally.

- V392 / 261223.18v (user: 파일로 함체 만들 때 처음 놓이는 자리가 격자와 다름). work_views.py BUILD_GRID=40 (= page GRID):
  _build_free_point snaps x,y to 40 and steps 80 down when crowded; empty drawing start 320,320; 이음 spot snapped. All 표로 만들기
  / file / temp / 끝 미정 nodes land on the grid. check_system_import test_new_nodes_on_grid.
- V391 / 261223.17v (user: 케이블 사용 코어에 % + (ER)·해지 포함 내역 제외 + 신호없음 제외 + 케이블 머리 상자 위치 고정).
  work_views.py usedCount(c,all): used = idOf(r) && no /\(\s*ER\s*\)/i and no /해지/ in the view's 내역 or dbOrig originals
  && sigOf(r,side)[0]!=='off' (blank 신호확인필요 counts). usePct -> "(31.9%)"; "제외: ..." small line + title tip.
  .side>.side-h.cable-h sticky top:0; renderCable sets --cabh = header height; .selcore/.rsel-bar top:var(--cabh);
  scroll-padding-top var(--cabh). check_cable_use_pct.py.
- V390 / 261223.16v (user: 엑셀 도형으로 뺄 때 지금 보고 있는 화면 그대로, 연결상자가 뒤죽박죽). xlsxExport() no longer switches to
  전도면 or fetches 전체 연결 상자: it draws once with xcap in the current view/route state and sends {view,...}. Links carry the screen
  corners (cableShape pts): 3+ points -> freeform path with arrows (not glued), 2 points -> glued straight connector. Leaders = every
  dashed box->cable line the screen draws (from/to). App accepts any view in XLSX_VIEW_NAMES; file name uses the view label
  (전+후도면 -> 전_후도면). check_xlsx_drawing.py updated.

- V389 / 261223.15v (user: 함체 정보에 규격·함체id 입력 칸, 신설은 함체id 필요없음). Store already had extra hamcheSpec/hamcheId
  (hamche_details / set_hamche_details, old Tk fields). Scene node edit[view] now has spec, hid. App op node_info takes optional
  spec (normalize_hamche_spec) and hid; missing key = keep saved value; mirrored to the other drawing like name/status.
  Page infoForm (hamche): 규격 input data-k=hspec, 함체 ID row data-hidrow hidden while status 신설 (+ data-hidnote), 신설 save sends
  no hid (old ID kept). hamcheLine(n) under the node title: 규격 · 함체 ID (신설 = 규격 only). check_hamche_details.py.
- V388 / 261223.14v (user: 같은 케이블ID인데 한쪽은 임시 함체, 한쪽은 끝 미정으로 안 이어짐 — 알아서 연결). work_view_open_pairs(store):
  cable ID (key via _sys_ident) on exactly 2 cables, each one real end + one open end (끝 미정/임시), different real ends.
  work_view_join_open_pairs: keep the bigger cable, fill its empty numbers from the other, re-point the other's splices at its real
  end, move kept open end there, delete other cable + orphan open nodes; same number with different 코어ID (or beyond size) =
  skipped with a text. Runs at the end of work_view_build_run (run['pairs'], counted as 이음) and via app op open_pairs_join
  (states replayed to 후도면). Scene open_pairs count; page joinOpenPairs() once ~0.9 s after load when >0 (errors swallowed).
- V387 / 261223.13v (user: 함체 자료는 시스템 「접속함체 코어연결 정보」 엑셀로 줌 — 필요한 것만 뽑고 다른 것은 무시, 연결선로의
  선로ID 끝단 함체 이름 = 연결 접속점, 앞에 「임시」, 그 함체 들어가서 확정하면 임시 빠짐). work_views.py: work_view_system_table(rows)
  finds the 코어ID header row (not row 1 col A = plain table -> None) and the 선로ID/규격/연결 접속점 header above it; keeps 코어ID,
  코어명 and columns whose header ident is a listed 선로 or has a spec (others dropped), stops at the next ■ row, skips empty rows;
  ends={cable key: 접속점}. work_view_build_run uses it (sys_ends — NOT `ends`, that name is a local lambda later). '새로' column
  with an 접속점: real 함체 of that name -> cable straight to it (+warn); else reuse/create open-end node 「임시 X」 (extra
  openEnd + tempName X). Building a 표 named X with no real X absorbs node tempName X (run confirmed, text 「임시 함체 확정」).
  work_view_temp_node_confirm (old work_view_temp_confirm = 임시코어, different!) renames / merges into real X. App op
  node_temp_confirm (+mirror). Scene node temp=; page renders temp as a normal 함체 with dashed ring (qopen = open && !temp keeps
  the '?' circle for 끝 미정), tempBtn 「✔ 확정 (임시 빼기)」, build panel open list shows 임시 X. fiSystem(rows) -> whole sheet sent
  (system:true); single system file name = part before first '_' (fiSysName). check_system_import.py.
- V386 / 261223.12v (user: 코어내역이 너무 길어서 도면 전체 코어내역을 한 번에 임의로 고치고 싶음 + 원래 긴 내역 보관·반복 글자
  지우기/바꾸기·한 번에 되돌리기 3가지 모두). planning/detail_bulk.py (bundled after xlsx_drawing): detail_bulk_apply(store,changes,
  log_id,who) writes 새 내역 to every slot (cores + ports) with that exact 코어ID via _write_core_identity, keeps the first 원래 내역
  list in workflow_state work_view_detail_orig (dropped when set back to it), logs one entry (work_view_detail_log, 15, slots
  [cable,n,id,old,new]). detail_bulk_undo restores slots still holding new (others skipped), restores orig, marks undone.
  App ops detail_bulk / detail_bulk_undo: target view store + mirror to the other file by 코어ID with the SAME log id.
  work_view_field_compare: field 내역 that is a 짧은 내역 of an ID whose orig contains the system 내역 counts as same.
  Scene D.dbulk {before,after:{orig,log}}. Page tab 'detail' 「코어내역 일괄」 (LIVE): dbRows from D.cores (b/bd or a/ad),
  📋 copy (코어ID·지금 내역·원래 내역·칸 수), paste preview (col A id, col B new; header skipped; unknown IDs listed),
  find/replace preview, dbPending -> edit('detail_bulk'), 기록 ↶ 되돌리기, list filter + 원래대로. coreInfo shows 원래 내역.
  check_detail_bulk.py.
- V385 / 261223.11v (user: 표로 만들기 미리보기는 왜 있어? 체크는 다른 방법으로 할 테니 「도면에 넣기」만, 미리보기 없애도 됨).
  Page only (work_views.py): buildPanel has no preview block/「미리보기」 button; one 「도면에 넣기」 (data-act bdsave) -> buildSave()
  checks name + >=2 rows then edit('node_build') straight away. buildCheck/buildShow removed; A1 paste, single-file import and
  「표로 만들기에서 열기」 only fill the grid (no auto check). fiShow: 「모두 미리보기」 (#fiCheck) removed, only 「모두 도면에 넣기」.
  Problem rows (충돌 = other 코어ID already there, 규격 밖, 3+ 선번…) are still skipped by work_view_build_commit (never overwrite),
  and stay listed under 「넣은 표의 오류·확인」; message says so. 선번조사결과입력 keeps its preview (it replaces links).
  check_node_build / check_file_import browser parts updated.

- V384 / 261223.10v (user: 전도면 자체를 엑셀 형식으로, 연결상자는 글상자+숫자, 상자 잇는 선은 선 생성해서 연결; 「전도면만 일단」).
  planning/xlsx_drawing.py (bundled after work_tally, stdlib zipfile + DrawingML, no openpyxl): drawing_xlsx(data) -> (bytes, summary),
  drawing_xlsx_name(drawing). 1 drawing unit = 1 px = 9525 EMU, columns 64 px (width 9.140625, Calibri styles), rows 20 px,
  twoCellAnchor editAs=absolute. Order: cable custGeom paths + X/star marks, cable pills, box connectors (straightConnector1,
  stCxn/endCxn glued to box sites 0 top 1 left 2 bottom 3 right facing the other box, arrows both ends), 끊김 leaders, boxes
  (txBox, coloured runs), 함체 (ellipse / sub poly) + name cards. Page: #xlsxOut 「📊 엑셀 도형」 (LIVE) -> xlsxExport(): switches to
  전도면, fetches route all if 전체 연결 상자 is off, draws once with xcap capturing (draw cable/node loops + routeBoxes boxes/links/
  leaders), restores route/sel/boxSel, POST xlsx_export {view,name,drawing}. App.work_view_xlsx_export saves into
  work_view_xlsx_folder() (Downloads > Desktop > app/exports) and os.startfile. work_server: WORK_SERVER_BIG_ROUTES ('xlsx_export')
  may send up to 16 MB (others still 64 KB). toast(t,ms) takes an optional duration. check_xlsx_drawing.py.

- V383 / 261223.09v (user: 후도면 함체에서 케이블 우선순위 정할 때 직관적으로 케이블에 숫자 나오게). Page only: prioMarks() at the
  end of draw() — with a 함체 selected and prioOn(n) (autoMarksOn, hamche, >=2 shown cables) each cable gets g.prio-num (data-cable,
  data-rank, data-state saved|draft|auto|wait) beside the 함체 along its own path, off its spec pill (else beside the line), scaled by
  fixLabels like trace-num, pointer-events none. prioOrder(n): draft > saved + rest sorted 메인 then size (same as _auto_prio), also
  used by prioBox/bindPrio. prioPick {node,list,base}: 「🖱 도면에서 차례로 누르기」, cable clicks -> pickPrioCable (draft = list +
  rest, ends at n-1), the svg capture click skips select(null) for .cable while prioPick, Esc (escStep0 'prio') stops picking only.
  #prioUndo drops the draft. check_prio_numbers.py.

- V382 / 261223.08v (user: 확인 필요 「후도면 경로 없음 · 철거 케이블의 코어인데…」 사유가 틀림 — 실제는 전도면 양단 신호 확인 안 됨
  (한쪽 OFF·한쪽 미확인이라 배정 안 됨); + 후도면 현황 불일치정리↔신호없음/해지 자리 바꿈). work_view_issues: broken items get
  head/text from work_view_broken_reason(전도면 sb of every number with that 코어ID + hb wait/part): on+off -> 양단 신호 안맞음,
  on|off + blank -> 양단 신호 확인 안 됨, all blank -> 신호 확인 안 됨, all off -> 신호없음, else 후도면 경로 없음. Page uses
  i.head||'후도면 경로 없음' (issBox, KPI broken list, 차수 wait list). After tiles order: done, undone, off, mm.
  check_broken_signal_reason.py; check_after_final_confirm tile order updated.

- V381 / 261223.07v (user: 신설함체 기준 양단 신설케이블로 연결되는 코어는 준비작업코어로 + 코어수 체크를 후도면에 나오게).
  work_tally: splice at a node with role 신설 where both cables are 신설 = prep (TALLY_PREP), NOT in cores/splices/phases;
  node prep/prep_phases, phase prep, totals prep/prep_splices. A new-new join at a 기설 node stays normal work (my reading).
  Page: tallyChips(n,all) = phase chips + one 「준비작업」 chip key 'node|준비'; tallyNodeDone uses all chips. 후도면 only:
  g.tally-badge left of the node (작업 N · 준비 M, green ✓ when all chips checked, click -> select node) + #dashTally line under
  후도면 현황 (click -> tally tab). Check toggles redraw map + dash. check_work_tally.py.

- V380 / 261223.06v (user: 전도면 신호없음도 양쪽 OFF 확인되면 미완료에서 기다렸다 최종확인 -> 완료; 신호없음 칸 없애고 완료·미완료
  안에서 따로 보기). work_view_during_status: bsig 'off' only when every END number (jb<=1) is OFF, else 'halfoff' (한쪽만 OFF,
  not ready). Confirmed off -> bstate 'done' (bdone; boffc still counts them), bundone = btotal-bdone. 전도면 tiles = d:done,
  d:undone, d:hold (no d:off, no d:exc). kSub gives done/undone off rows chip 'off' (신호없음). After-status still sends bsig off
  to offscope. Checks: check_final_confirm.py (test_off_needs_both_ends, browser chips), check_errcore.py (no off tile).

- V379 / 261223.05v (user: 후도면 경로지정 배치 중 ESC로 취소했는데 취소 안 되고 남아서 오류). Page only: escStep0 cancels corePick
  (「경로 지정해서 배치」 pick mode) right after cutPick, like #rpCancel (keeps the core edit box, re-renders the cable). The 'core'
  step and setView also clear corePick, so map clicks never stay captured by pickRouteCable. check_auto_route_pick + check_esc_step_back.

- V378 / 261223.04v (user: 아니야 다시 원래대로). Reverts V377: #klAct stays above the 현황 list (V376 behavior). Do NOT move the
  현황 detail box under the clicked row again. check_kpi_detail_under.py removed.

- V377 / 261223.03v (user: 현황에서 코어 누르면 코어내역이 코어 위 말고 밑에, 누를 때마다 위치 바뀜). Page only: klPlace(b) moves
  #klAct (현황 kpi-list detail box) right after the clicked [data-kl] row (class kl-under, purple left rule); renderDash re-places it
  under kpiPick. Rows above never shift. check_kpi_detail_under.py.

- V376 / 261223.02v (user: 함체를 눌러서도 나오고, 따로 볼 수 있는 것도). Page only: renderNode adds nodeTallyBox(n) (#ntBox,
  after midBox) from D.tally.nodes: cores, new/swap, phase chips data-ntk (same prefs keys 'node|phase' as the tab via tallySet),
  details list (id, phase, slot a <-> slot b), #ntAll -> sideTab 'tally'. No tally row -> one-line note + button. check_work_tally.py.

- V375 / 261223.01v (user: 총 몇 코어 작업했는지 · 차수별 · 함체별로 체크).
  planning/work_tally.py (bundled after rn_swap): work_tally(nodes,cables,cores,splices,cut,phase,cable_tags). 작업 코어 = 후도면
  splice whose (node, unordered slot pair) is not in 전도면 splices at the same node (both sides 철거/절단 skipped). Core key = splice
  core id, else row a/b, else slot; total dedupes across 함체. Phase = phase.core[core id] > row ph > phase.cable[cable] > cable_tags,
  신설 side first, short name (1차작업 -> 1차), else TALLY_NONE '차수 없음'. plan/placed per phase from cut rows (sig not off/exc).
  work_view_data puts a phase-less tally; App.work_view_scene recomputes with work_view_phase_info(self.store) + cable_phase_tags
  -> scene tally. Page: side tab 'tally' 「작업집계」 (tallyPanel/bindTally, filter tallyF, 📋 copy). 「작업 끝」 checks = keys
  'node|phase' in prefs tally_checks[drawing] (App.work_view_prefs key tally_check {drawing,key,on}). check_work_tally.py.

- V374 / 261222.03v (user: 기설 RN 철거되고 신설 RN 생기면 코어 끝단 처리 -> RN 교체 짝 + 포트 자동 옮김 + RN 교체 미완료 묶음 + 교체 화살표).
  planning/rn_swap.py (bundled after cut_plan): 후도면 workflow_state 'rn_swap' {old RN: {new, at, filled [[new label, core id]]}}.
  rn_swap_set(before,after,old,new) needs old role 철거 (work_view_node_role) and new role 신설 RN in 후도면; rn_swap_fill copies old
  ports with core ID (before store, else after) to the new RN port with the same rn_port_norm (IN=I_P1, MPn=M_Pn, SPn=S_Pn, Pn=U_Pn),
  empty ports only; new RN without core IDs and not kt style gets the old rnSpec via Store.ensure_ports; rn_join_plan 'join' -> connect.
  new='' unpairs and empties filled ports still holding the same ID. rn_swap_move(after,old,core,to) moves to an empty port with its splices.
  rn_swap_info (route rn_swap, read) rows same/moved/none + free ports + choices. work_view_after_status: ga drops ports of paired old RNs,
  termb maps old->new, new RN same-key ports are anchors; not ready + new RN not reached -> reasons ['rn',...] + why, row.rnswap.
  new_cable_auto: run end at a paired old RN (port or terminal) -> new RN + same-norm port, key += '|rn>..'; _auto_place writes empty end
  ports (record 'ports', undo clears). App edit op rn_swap what set|clear|move (work_view_apply 'after', before via auto_new_open_copy
  unless live); rn_ports op/route use 후도면 when the RN is only there. Scene rnswap [{old,new,oldname,newname}]. Page: rnSwapBox/
  bindRnSwap/rnSwapShow (RN panel), during-view g.rn-swap arrow + dashed 신설 RN ring, AF_GROUPS/ACHECK 'rn', durName('rn').
  check_rn_swap.py.

- V373 / 261222.02v (user: 후도면 최종확인 1 한 번에 확정 2 재배정 이유별 묶음+자동 배치로 고치기 3 확정 후 잠금+바뀌면 알림).
  work_view_after_confirm_set(store,keys,on,paths=None): paths {key:["cable#n"]} saved as conf[key].path (re-confirm with a
  different path overwrites). work_view_after_status rows get apath (sorted 후도면 cable slots of comp1, <=400); a confirmation
  with path counts only while set(path)==set(apath) and ready, else again=True + again_why (빠진 칸/새 칸 names, or 전도면과
  달라졌어요); old confirmations without path keep the V354 rule; afterst.again count. App op after_confirm passes payload
  paths. new_cable_auto: auto_after_locked(after) = confirmed keys; plan keeps their records like fixed on redo (locked minus
  redo_ids); auto_new_setting 'redo_ids' (extra ids; app op auto_new what=redo_ids, ids) un-fixes/un-skips those cores and
  plan removes+re-places only them, apply clears redo_ids. Page: afConfirmAll (#afAllTop in summary, #afAll in a:undone),
  afGroupBar groups (again/wait/brk/dest, non-ready only) with data-affix -> afFixGroup (edit redo_ids, then afFixMsg
  re-check counts) and data-afshow (chip filter); kSub puts again before aready; applyScene compares done keys before/after
  -> afUnlocked list (afUnlockBox, toast with afCause = edit label). check_after_lock_bundle.py.
- V372 / 261222.01v (user: 표로 만들기 엑셀은 첫 번째 시트만, 함체 이름 = 파일 이름). Page only: fiXlsx(buf,firstOnly) /
  fiRead(name,buf,firstOnly); importFiles passes firstOnly=true (first non-hidden sheet in workbook order). If the file gives
  one group, its name is ALWAYS fiBase(file.name) (no folder, no extension, 60 chars), even over a 함체-column value. A 함체
  column with several values in the first sheet still splits into several 함체. 현장대조 msFile still reads all sheets.
  check_file_import.py covers it.
- V371 / 261221.05v (user: 작업 후 현장 신호 측정표를 넣으면 후도면 예상 코어와 자동 비교, 다른 코어만 빨간색). Page only:
  side tab 'measure' 「현장대조」 (during/after, after 점검). msParse(sheets): list format = header row (first 10 rows) with
  케이블 column + 번호/선번 column (+ 코어ID, 신호/측정/dBm, 함체 optional); else grid = 표로 만들기 shape (A 코어ID, C.. cable
  headers 'ID/규격', cell = 선번). msSig: ON/OFF, O/X, 있음/없음, dBm > -40 = on. msFind matches 후도면 cables (VISIBLE.after)
  by cable_id / cableName / id (part before '/'). Expected = slot.a + 전도면 signal of that ID (any on = on, all off = off, else
  slot.sa); empty slot = off. bad = 코어ID 다름 / 빈 코어 ID / 신호 없음(예상 ON) / 신호 있음(예상 OFF) / no cable / no number /
  empty value; miss = expected-on slots on measured cables not in the table. msCompare cached per D (recomputes after edits).
  Map: cable label red g.ms-badge 「측정 다름 N」; slotTags red 「측정 다름」. Text saved per drawing via prefs set.measure
  {drawing,text} -> value.measures (<=60000 chars, 50 drawings; page skips save over 50 KB body). Drop file with the tab open
  -> msFile (body.ms-mode overlay). .tabs now flex-wrap (10 tabs). check_field_measure.py.
- V370 / 261221.04v (user: 시스템 파일 = 원래 전도면에 넣던 함체 표와 같음). importFiles(files): many files at once (drop /
  #fiInput multiple); a file giving one unnamed table gets name = file name without extension; all groups -> one modal
  (fiState.file = 파일 N개). importFile(file) kept as a wrapper. check_file_import.py extended.

- V369 / 261221.03v (user: 시스템에서 받은 파일 끌어다 놓으면 함체·케이블·코어 연결 자동). Page only, no server upload
  (work_server body limit 64 KB): fiUnzip (zip central dir) + DecompressionStream('deflate-raw') + DOMParser read xlsx
  (sharedStrings, inlineStr, numbers); csv/tsv/txt via fiCsv (utf-8 fatal else euc-kr; tab/;/, sniff). fiGroups: header =
  first row with 2+ cells; column matching FI_NODE (함체|접속함|시설명|노드, not 케이블) splits rows into enclosures (column
  dropped); else 2+ sheets = one enclosure per sheet (name = sheet name); else one table. importFile: 1 group -> bdGrid
  (+bdName, buildCheck); many -> #bulkModal fiShow (editable names, 모두 미리보기 = api node_build, 모두 도면에 넣기 =
  sequential edit node_build). Document drag/drop (LIVE) with body.fi-over overlay; 표로 만들기 #fiDrop/#fiPick/#fiInput.
  The real system export format is still unknown: asked the user for a sample to add a format-specific mapping.
  check_file_import.py (writes xlsx with zipfile, cp949 csv; groups really node_build -> K-200 joins both).

- V368 / 261221.02v (user: 후도면 자동 배치 + 끊김·충돌·내역 다름·빠진 말단 한 화면 점검). Page only: side tab 'acheck'
  「점검」 first in during/after (badge = total or ✓). acheckGroups() from scene: afterst rows (state!='done') by reasons
  brk 끊김 / dest 빠진 말단 / wait 아직 안 옮김, issues.after 충돌, issues.broken (not already in afterst) -> wait,
  afterst.mmrows (!same) 내역 다름, D.auto.problems (kind!='대기') 못 넣은 코어. acheckPanel/bindAcheck: tiles, lists,
  #acRun = edit auto_new what run, 엑셀 복사. edit(): acPrev=acheckTotal() before applyScene; changed -> acheckToast().
  Tab labels shortened (절단판정, 점검) because 9 tabs wrap. check_after_check.py.

- V367 / 261221.01v (user: 자를 케이블 고르면 지나는 코어마다 절단/코어절체·신호 자동 판정 + 목록). planning/cut_plan.py (bundled
  after rn_ports): cut_plan(cables,cores) groups 전도면 cores on 철거/절단 cables by core ID (no ID -> per slot): sig join
  on>mix>hold>chk>exc, all off = off; judge = 절단절체 (any 절단 cable) / 코어절체 (철거 only) / 그냥 절단 (off) / 예외;
  placed = same ID on a 신설 cable's 후도면 slot. work_view_data -> data['cut'] -> scene cut. App edit op cable_cut
  {cables,status 절단|철거|기설} always via work_view_apply('before') + mirror (신설 skipped/refused). Page: tools button
  #cutBtn (not 후도면) toggles cutPick; cable click hook `if(cutPick&&cutClick(c))return;` cycles 기설->절단->철거->기설;
  Esc ends it; side tab 'cut' 「절단 판정」 cutPanel/bindCut (filters, cable summary, row click = runTrace, 엑셀 복사).
  The older counts.cut/transfer (작업필요코어 report) are unchanged. check_cut_plan.py.

- V366 / 261218.27v (user: 후도면 최종확인 누르면 왜 늦게 반영돼?). Cause: ops after_confirm / after_mm_done used
  work_view_apply(light=True), whose answer had no scene, so the page waited for the next reload. work_view_apply got
  scene=False param; light + scene=True returns scene=work_view_live_scene(). JS afLocal updates 후도면 현황 at once
  before the answer. Check: check_after_final_confirm.py test_confirm_answers_with_scene.

- V365 / 261218.26v (user: RN 입력 = RN 자체 표 + 함체처럼 케이블 잇는 표; RN내부 = 코어의 끝; 1-2-8:4·1-3-8:4 구분; RN 몇차인지 보이게).
  planning/rn_ports.py (bundled after mid_splice): rn_spec_parse generic '1[-M[-S]]:U' or '1:M:S/U' -> ports I_P1, M_P1.., S_P1.., U_P1..
  (Store.ensure_ports honours rnSpec style 'kt'). Table rows 포트|상태|코어ID|코어내역|가입자("이름 / 번호 / 주소"): 사용+ID = use (port gets ID/내역,
  joined to the one free same-ID cable core at this RN), 대기 = idle, 사용 w/o ID·내역 = subonly, label beyond spec = out (not a port, kept in
  extra rnOut), bad label blocks save. extra rnSpec/rnSubs/rnOut/rnInputAt (customer data = drawing only, never repo/tests). Re-entry keeps
  splices of ports whose label survives. App route rn_ports (info+tsv / preview), edit op rn_ports saves to 전도면, mirror to 후도면 only when its
  ports equalled the old 전도면 ports. rn_levels: I_P ID = other RN's M/S/U ID -> parent+1, else rn_spec_level (S stage 1차, M 2차, none 3차);
  scene node rnlv; page badge g.rn-level, RN panel rnBox/bindRn/rnShow/rnListShow. check_rn_ports.py.

- V364 / 261218.25v (user: 기존프로그램은 아예 삭제해줘. 없어도돼 이제). The Tk App stays as the hidden engine
  (store, cloud, scenario logic) but is never shown: page tabs 「기존 프로그램」/「기존 화면」 and the show_app route
  removed (work page, picker), login page 「로그인 창 보기」 removed, start on/off menu gone (work_view_start_enabled
  always True). work_view_show_app/unhide_app map the window see-through (veil, alpha 0) only to carry question
  windows; work_view_watch_hidden withdraws it again once no dialog is open; veil timeout no longer unveils.
  HTML start failure -> messagebox + on_close (no fallback screen). Don't add features that need the Tk window;
  put them in HTML. Tk-only tools (copy/rename/import drawing etc.) are now unreachable. check_html_only.py.
- V363 / 261218.24v (user: 공유·삭제를 새로고침 옆에, 줄 클릭 후 누르기; 줄 클릭으로 바로 들어가지 말고 열기만). drawing_picker.py:
  per-row share/delete buttons removed; header #selShare/#selDel after 새로고침 act on selId (row click = select, li.sel).
  Only [data-open] opens. #selDel disabled for open drawing / default / mine===false; #selShare hidden without state.shares,
  disabled for local rows. check_drawing_delete browser test.
- V362 / 261218.23v (user: 후도면 현황 = 전도면 작업코어와 동일 + 신호없음/해지 칸, 누르면 전도면 케이블·번호·내역만).
  work_view_after_status scope = during rows with bstate set (전도면 작업코어 전부), not only bstate done.
  bsig 'off' (confirmed or not) -> offrows, tile a:off 「신호없음/해지」: 전도면 path slots [cable,n,label,id,detail],
  no buttons, no trace. Others -> 완료/미완료 as V354; row.bdone false -> 「전도면 미완료」 tag. % = done/(total w/o off).
  Check: tools/check_after_final_confirm.py.

- V361 / 261218.22v (user: 확정한 경로가 삭제되면 다시 자동으로 배치, 확정도 풀려야 함). auto_new_plan:
  route_drop = picked routes with a cable missing / not 신설 -> ignored, apply pops them + unfixes. auto_new_apply
  now runs a second pass (_auto_new_apply_once) when the first removed records or dropped routes, so the cores
  are placed again in the same edit (before: they went back to the cut cable until the next edit).
  check_auto_route_pick.test_deleted_route_goes_auto.
- V360 / 261218.21v (user: 처음 도면 켰을때 기본상태는 전도면). work_views page JS: `let view='before';` (no longer
  restored from localStorage workview.mode; setView still writes it, harmless). check_open_before_view.py.
- V359 / 261218.20v (user: 후도면 중접함체 임시코어는 중간중간 끊겨도 허용, 끊김 오류 표시 안 함).
  cable_route_overview / splice_overview skip a free (unspliced) end when its slot is 임시- or its route has only 임시 IDs
  (_overview_temporary_free): no stops box, no red flag, not 미접속. work_view_data: db/da False on a 임시- core -> None
  (no 미완료 in the cable panel). Real IDs unchanged. Tk completion.py untouched. check_temporary_no_break.py.
- V358 / 261218.19v (user: 후도면 재배치 때 기설코어 클릭 -> 케이블 경로 선택 -> 그 경로로 코어 자동, 맘에 안 들면 수정 후 최종확정).
  new_cable_auto state route {casefold core key:[cable ids]}; plan uses _auto_chain (any click order, must link run
  ends, 신설 non-copy only, free numbers) before via; report routed {key:{key,id,cables,path,fixed,src,problem,ends}}.
  auto_new_route_set(before,after,cable,n,cables) finds the run by member/outer slot (or a record path), validates,
  unfixes, redo. records carry idkey; fix/unfix also match idkey. App op auto_route (before = read-only copy).
  HTML: editBox routeTool for any core row in during/after (JS var corePick - routePick is the 연결상자 one);
  map cable clicks add/remove while picking (.route-pick orange), 이 경로로 배치 / 📌 이대로 확정 / 다시 지정 /
  자동 경로로. check_auto_route_pick.py.
- V357 / 261218.18v (user: 함체나 연결상자 키보드로 이동 + 연결상자 배치 때 수평·수직으로 연결된 두 상자 일직선 쉽게, 근처면 보정).
  keydown Arrow* (LIVE, tool select, no Alt) -> keyMove(k,shift): boxes first (boxSel, else routePick; step 5, Shift 25;
  local prefs.route_boxes offset, keyMoveBoxes) else nodes (msel>1 or sel node; step gridOn?40:5, Shift x5, snapV,
  moveLocal in view). keyMoveLater 0.4 s -> keyMoveSave: rbStore per box / ONE node_move|nodes_move (keyMoveView).
  Box drag: boxDrag.targets=boxSnapTargets(group) (other box centres, mate = rbKey(node,other,cable)); boxSnap snaps the
  dragged box centre x/y to a target within 14px (mate) / 8px (others) screen, mate wins; #boxGuide green dashed
  .guide-h/.guide-v while dragging; Alt = no snap. Help rows added. check_key_move_snap.py.

- V356 / 261218.17v (user: 전도면 신호없음은 미완료에 먼저 있다가 최종확인하면 신호없음으로; 보류·신호없음 위치 바꿈; 예외 칸 없애고
  최종 칸 = 완료 미완료 / 신호없음 보류; 현황 밑으로도 늘리기). work_view_during_status: confirmed bsig off -> bstate 'off' (boffc),
  not done; bundone = btotal-bdone-boffc; rate = (bdone+boffc)/btotal. 신호없음 tile (d:off) lists bstate off only (확정 풀기);
  보류 tile = bsig hold. No d:exc tile in 전도면 (confirmed exc still 완료). 현황 card bottom grip #dashVGrip (row-resize) ->
  setDashH, class .dash.tall + --dash-h, saved localStorage workDashHeight + prefs dash_height (pyw prefs whitelist), dblclick reset.
  Checks: check_final_confirm.py (tiles, off flow, drag), check_errcore.py (no exception tile).

- V355 / 261218.16v (user: 가운데 도구 상자 들어서 옮기기 + 최소화). renderTools adds .tb-grip (drag, dblclick = centre)
  and .tb-min (toolsMin -> only grip + 「🧰 도구 ▸」). toolsPos/toolsMin in localStorage workview.toolsPos/toolsMin;
  placeTools clamps inside the canvas, class tb-moved drops the translateX. check_tools_drag (playwright).
- V354 / 261218.15v (user: 후도면 현황 갈아엎기; 총합 = 전도면 완료 코어 중 신호없음 제외; 칸 완료·미완료·불일치정리; 미완료에서
  최종확인; 코어내역 상관없이 연결이 전도면과 같으면 최종확인 대기; 불일치정리는 완료여도 「정리완료」 전엔 남음; 전도면·후도면
  「작업코어 N 신호 ON…」 줄 없애기). work_view_after_status(before,after,during) -> scene afterst (app work_view_scene):
  scope = during rows bstate done and bsig != off. Ready = 후도면 path (largest splice piece from the 전도면 path's live end
  slots, 철거·절단 cables skipped) has the same end 함체 set (_wv_terms: ports + cable ends not spliced) and holds every live
  end slot. Reasons wait/brk/dest (DUR_C names). 후도면 workflow_state work_view_after_confirmed {key:{at}} (op after_confirm,
  light) counts only while ready, else row.again. 불일치 = ids/details differ along that path (blank ID counts);
  work_view_after_mm {done:{key:{at,snap}},slots:[touched by path_align in 후도면/전+후]}; shown if differs now or touched,
  hidden after 정리완료 (op after_mm_done) until it differs with a new snap. JS afterBody/afActs/afSet/amDone, kpi keys
  a:done/a:undone/a:mm, workCoresBox only in 전+후도면. check_after_final_confirm.py (check_after_mismatch_tile browser part retired).
- V353 / 261218.14v (user: 함체마다 코어내역 엑셀로 뽑기 · 코어ID/코어내역/케이블ID/규격…; 전도면은 시스템상 + 선번조사결과 둘 다,
  선번조사결과 = 신호/케이블ID/규격…). work_view_node_copy(store,node,mode system|survey|current) -> TSV (CRLF, header
  「케이블ID/규격」 = cable_id or 방향 함체 + '/' + spec, 드랍 제외). Rows = splice pairs at the node (columns ordered as
  node_cables) + unspliced cores with ID/내역 (survey: with a signal). system = links before 선번조사결과입력: snapshot
  workflow_state 'node_system_links' taken once per node by op node_bulk replace (work_view_node_system_keep), else rebuilt
  by reversing that node's replace log states. survey signal = labels of both numbers joined '/'. App route node_copy
  (read-only; after/during -> current on 후도면). HTML nodeCopyBox/bindNodeCopy in renderNode. check_node_copy.py.
- V352 / 261218.13v (user: 후도면 기설1-함체1-신설2-함체2-기설3, 함체2 중접 = 기설3 선번 중심 + 함체1 연결도 자동으로; 계속 안 됨).
  mid_splice: _mid_roles stashes the 작업전 load in roles['__B__']; _mid_live sets A['_roles']. _mid_route walks the 작업전
  joins from (base,n) along 철거·절단 cables to the 신설 cable's other 함체 and returns the 신설 number joined there in
  작업후 -> 'swap' before the 코어ID rule; same core by route but different IDs -> 'route' = _mid_raw_join (plain splice,
  내역 kept). check_mid_splice.RouteTests.
- V351 / 261218.12v (user: 자동 배분 중 맘에 드는 건 픽스, 안 드는 건 쉽게 옮기기, 경로 다른 건 다시 돌리기,
  함체마다 케이블 우선순위 = 그 순서로 배정). new_cable_auto: record['fixed'] kept through redo
  (auto_new_setting fix/unfix by core id or '*'); state prio {node:[cable ids]} -> _auto_run_node_prio sorts
  runs first + end_info weight 0.1*rank (higher keeps number); state via {casefold id:[nodes]} -> route
  through those nodes (problem when impossible / a cable twice); via resets that core's fixed + skip.
  auto_new_move (op auto_move: cable,n,to,unit,path): swaps core rows (all cores columns) + splices
  (DELETE+INSERT: splices has no PK, undo can't replay an UPDATE there) on this cable or along the
  record's path, unit = whole 12-core unit; touched records get path/add remapped + fixed. Report
  fixed/prio/via. HTML: editBox autoEditTools (고정 / 옮기기 / 경로), node prioBox (▲▼ + 저장), auto tab
  fix-all/unfix-all, slot tag 📌 고정. check_auto_fix_move.py.
- V350 / 261218.11v (user: 선번조사결과입력대로 선번 싹 바꾸기, 내역은 케이블에 그대로 연결만; 내역 달라도 양단 신호 맞으면 완료 +
  「내역다름」 표기, 「코어내역 다름」 -> 「내역다름」). Page sends replace:true (route node_bulk preview + op node_bulk).
  work_view_survey_replace(store,node,parsed): refuses column errors / 확인 rows; deletes every splice at the node touching
  a listed cable (raw DELETE), re-adds 2-선번 rows with work_view_raw_link (no ID/temp change), refuses a slot still linked
  to an unlisted cable; returns results, removed pairs, made. work_view_survey_preview = same on a copy (+removed, block).
  Op logs into the bulk log (replace True) so node_bulk_undo restores the old links. Completion: per-ID bsame (V306/V339)
  already gives ready + 내역다름 after 최종확인. check_node_bulk.test_survey_replace_links_only.
- V349 / 261218.10v (user: lotno 있으면 기본 표시 케이블 규격 옆에 =111= 처럼). draw() cable pill: lotTag=' =LOT='
  when c.lot (scene cable lot), text=(spec||cableName)+lotTag, hover full=cableName+lotTag. check_zoom_labels.
- V348 / 261218.09v (user: 코어번호 표시 옆에 신호표시, on/off만, 없으면 표시 안 함). traceNums adds
  g.trace-sig (data-sig ON/OFF, green #16a34a / gray #64748b) right of the number pill inside g.trace-num
  (first rect/text stay the number). traceNumSig: before view sb, after sa, 전+후 rselSide(c) (same side the
  signal menu edits). check_trace_core_numbers.py.
- V347 / 261218.08v (user: 함체에서 시설안접속 없어도 되고 이 보기에서 연결된 케이블 없어도 됨). renderNode no longer
  renders spliceForm / the connected-cable list (bindSplice/bindList not called there; functions kept). check_node_panel_trim.
- V346 / 261218.07v (user: 보라색 3번 누르면 신호선택창 바로 뜨는 것 안 뜨게). goTraceNum no longer calls
  openSigMenu; it only selects/scrolls to the row. check_trace_core_numbers.py asserts no .sigmenu.
- V345 / 261218.06v (user: 보기 중복 못 고르고 하나씩 누를 때마다 그걸로 필터). kSubBar chips single-select: a chip
  replaces the pick, the same chip again (or 전체) = all. check_final_confirm.
- V344 / 261218.05v (user: 연결상자 열린 상태에서 상자 클릭 -> 케이블 코어내역 띄우고 상자 안 코어 노란색). pickBox sets
  sel to the box's cable WITHOUT select() (route/routePick stay), boxRows = boxNums(key) -> tr.boxhit (#fde68a), scrolls
  to it; cleared by Esc/floor (clearBoxRows) and by select(). check_cable_route_numbers.
- V343 / 261218.04v (user: 전체 연결상자 켠 상태에선 ESC 초기화면이 상자 켜진 상태; 다른 케이블 누르면 그것만, ESC로 다시
  전체 상자; 끈 상태에선 끈 채로). allWant = user turned 전체 연결 상자 on (showAllBoxes sets true, the off toggle false).
  escStep() wraps escStep0(): after one step back, allWant && !route -> showAllBoxes(true) (silent). Route step skips
  route.all when allWant (Esc never turns all boxes off). showRoute same-cable toggle-off and setView also restore.
  check_esc_step_back covers ON and OFF.
- V342 / 261218.03v (user: 123 함체 중접함체인데 오른쪽 기설 기준이 아니라 왼쪽 신설 기준으로 중접 + 반대편 dfsdf 함체 자동
  연결 안 됨). Cause found by simulation (device offline): in 후도면 the 기설 number kept its old 작업전 splice to the
  철거 cable (cores the 자동 배치 skipped, e.g. OFF/mismatch) -> plan said 다른 케이블과 연결됨. mid_splice: _mid_live
  drops links to 철거·절단 roles from A['links'], _mid_clear_stale deletes them before connect/insert. _mid_far_join
  (after each 중접 / range conform, follow 신설 cable): a joined-in-the-중접 신설 number with a real ID not joined at the
  cable's other 함체 -> (a) same ID on another number of that 신설 joined there = move that join, empty the old number
  (records remapped) or (b) one live cable there with that ID, free or stale-joined -> join. check_mid_splice.
- V341 / 261218.02v (user: 양쪽 신호 같게 넣어 완료됐는데 코어에 「한쪽」 남음 -> 없애기). half marks count only path-end
  blanks (splice degree < 2, as V337 최종확인 대기); confirmed core IDs (work_view_confirmed) get no hb/ha/hd.
  check_off_clear.test_blank_middle_and_confirmed_no_half.
- V340 / 261218.01v (user: 미완료 코어 클릭 후 보라색 3번을 누르면 케이블 3번으로 이동해서 바로 신호변경).
  g.trace-num is clickable now (no pointer-events none; mousedown/click stopPropagation; tooltip <title>
  inside the rect so g textContent of the text stays 「N번」). goTraceNum(cid,n): sets sel/editN directly
  (not select(), which clears the trace for another cable), draw+renderSide, scrolls tr[data-row=n] into
  view and opens openSigMenu on its td.sigc. No setView/focus. check_trace_core_numbers.py clicks R's badge.
- V339 / 261217.35v (user: 한쪽 OFF는 확인필요 안 뜸; 양단 OFF로 완료되면 후도면에서 그 코어 경로 전부 지워 빈 코어로).
  work_view_signal_mismatch half: groups with ON or OFF (not both) -> blank = wait, entered = part (text says ON/OFF);
  JS 「한쪽」 badge for on/off. work_view_off_clear(after,before,keys): IDs whose 전도면 signals have OFF and no
  ON/mismatch -> every 후도면 number with that ID cleared (ID·내역·상태·신호) + its splices deleted. op core_confirm
  (on) passes it as mirror on the after side (paired undo). check_off_clear.py.
- V338 / 261217.34v (user: 작업전·작업중·작업후 -> 전도면·후도면·전+후도면, 이 순서; 두 함체 사이 신설1조+철거1조면
  전도면은 철거만 가운데, 후도면은 신설만 가운데). All visible text in planning/*.py, app pyw and tools checks renamed
  (작업전->전도면, 작업후->후도면, 작업중->전+후도면; view keys before/during/after unchanged; publish.yml step names
  left as is). VIEWS order before, after, during (number keys follow VIEWS). applyGeo re-spreads parallel lines over
  the cables shown in the view (geoFor(c,v,pi) override; keeps program geo when count/index unchanged).
  check_view_names (node run of applyGeo). Note: check_work_cores fails locally on V337 baseline too (s:절단 tile).
- V337 / 261217.33v (user: 한쪽 ON + 반대편 확인필요에 ON 넣었는데 기타 미완료; 내역 다르면 완료 + 코어내역다름 남기기).
  Cause: V329 per-number signals leave middle numbers blank, ready needed every slot ON. Rows get jb = splice links
  (작업전); ready = sig on and every END slot (jb<=1) of the ID is ON. sig on but not ready -> bsig 'half' (한쪽만 ON).
  Done list: chip/tag 「코어내역 다름」 (kSub 'diff') for confirmed ready cores with different details. check_final_confirm.
- V336 / 261217.32v (user: 작업후 신설케이블이 실선으로 표시되고 있음). cableStyleRole: final (non-during) 신설
  branch now uses NEW_DASH + butt cap like 작업중 (stage '신설완료' stays solid blue). Legend after = 「신설 (점선)」,
  spec-mode legend always 「신설 굵은 점선」. check_removal_marks.test_new_cable_dashed_after.
- V335 / 261217.31v (user: 작업후에 신설1조+기설1조 함체는 자동 직결인데 반대편 함체 기준으로 직결됨; 그 함체에서 직결 누르면
  기설 기준으로 신설 코어를 옮겨야 하는데 이상함). new_cable_auto: pass_nodes = 함체 with exactly 2 live cables in 작업후
  (no 철거·절단/드랍/loop) + marked 중접함체; end_info weight += 1e6 there unless the node is a user 틀기 함체 -> 신설 takes
  the 기설 number, turn goes to the other end or a 신설-신설 middle (check_main_turn_allocation TurnTests updated).
  splice_range in 작업중·작업후 with a 기설+신설 pair -> mid_conform_range (V332 swap logic for the range, no exclusions).
  check_mid_splice.PassThroughTests.
- V334 / 261217.30v (user: 선번조사결과입력에서 코어ID·코어명 칸 없애고, 케이블ID/규격 대신 그 함체에서 가는 방향 함체,
  열 추가 + 열 끌어서 순서 바꾸기). Page: svDirs (cable id per column, default = 작업전 cables at the node, reset
  when the node changes), svGrid = numbers only (SV_MIN_R 200), header <select data-dir> 「<opposite> 방향 · spec」,
  th.dir draggable (grip) -> svMoveCol, × removes, + 열 adds ''. svTable() sends ['코어ID','코어명','@@<cable id>'...]
  with empty A/B. Server work_view_bulk_parse: '@@' title = exact cable at this node (title/name = 방향 text);
  empty core_id -> only splices. Preview svPrevTable (no ID/name columns). check_node_bulk (unit + browser drag).
- V333 / 261217.29v (user: 작업전 현황 미완료·완료 상태별 보기 어디 갔어?). kSubBar was hidden when the list had only one
  state (keys<2); now shown whenever the list has items. check_final_confirm.
- V332 / 261217.28v (user: 신설케이블-함체-기설케이블 중접함체 = 기설 코어번호대로 중접, 신설은 새 선번구성이라 반대편도
  다시 틀기). mid_splice: _mid_base (기설 vs 신설 role) -> _mid_plan_base: 기설 core X at n, X on 신설 m != n -> 'swap';
  _mid_swap swaps values + every splice of 신설 m/n (far end re-turns) and remaps auto_new records path/add so the
  auto tool keeps them. Swaps repeat in rounds until stable, then plain joins. 신설 real ID not on 기설 with 기설 n empty
  -> skipped. Report adds base/moves; JS shows 「(기설) 번호 기준」. check_mid_splice.test_existing_numbers_lead.
- V331 / 261217.27v (user: 작업중/후 함체설정에서 중접함체 -> 중접 안 되는 코어 빼고 다 중접, 내역 없으면 임시코어).
  planning/mid_splice.py (bundled after new_cable_auto, version >= 331): 후도면 workflow_state project['mid_splice'] =
  {nodes:{nid:{pairs}}, temps:[임시-N made here]}. mid_pairs: saved pair if both still active, else same cable_id pairs,
  else the only 2 cables; 3+ -> need_pick (철거·절단 roles, 드랍, loops excluded). _mid_plan_node skips: joined
  elsewhere here, auto-placed (auto_new records path), cancel/broken, two different real IDs, autoSameNumberExcluded
  (hand 끊기; force=True for set/pair/redo ignores it). Joins via Store.connect(temporary=True). App op 'mid_splice'
  (set/unset/pair/redo, view during/after only) -> work_view_apply('after'); run_auto re-runs mid_apply after the auto
  placement on every non-light 후도면 edit. new_cable_auto: mid temps without signal ON are off_free (taken like OFF).
  Scene data 'mid' (mid_report) -> JS midBox/bindMid in renderNode, .mid-mark badge. check_mid_splice.
- V330 / 261217.26v (user: 다른 PC에서 위 헤더·작업전/중/후 칸이 너무 큼). Cause: V327 #shStrip made .app 5 children while
  .app was grid-template-rows auto auto 1fr auto, so with the share strip shown the 1fr row was the header. .app is now a
  flex column (.app>* flex none, .app>.body flex 1, min-height 0). Never go back to a fixed row count. check_header_layout.
- V329 / 261217.25v (user: 한쪽에서만 ON 했는데 반대쪽까지 ON이 됨 -> 누른 케이블에서만; 반대쪽 잘못 조사해 OFF면 오류로
  잡아야 함). HTML ops core_signal / core_signals always write that number only (field_slot_write / _write_core),
  no path/same-ID propagation and no signal_mix_warning question; mirror writes the same number in the other file.
  Auto placement/moves therefore need every end ON (tests updated). check_signal_opposite.test_on_stays_on_this_cable.
- V328 / 261217.24v (user: 연결상자 클릭 -> 연결된 두 케이블만 강조, 양단 다른 색, 그 코어가 가는 방향의 케이블·상자도;
  전체연결상자에서 작업코어 아닌 연결은 회색). routeChain() (cached on route by routePick+routeCore) walks from the picked
  splice through the partner cable onward; draw() cable loop: with a pick, route-glow off, only chain cables not route-off.
  routeBoxes: pick orange / partner magenta (#c026d3) / onward dashed magenta (.rb-cable-next). All mode: 4th pair flag
  (routeIsWork: cable 철거/절단 or core ID r.b/r.a among 철거·절단 r.b IDs; only when such a cable exists) -> routeRuns splits,
  .rt-gray tspans, .route-gray box + grey border/line/marker. check_cable_route_numbers.
- V327 / 261217.23v (user: 도면 공유 — 서로 추가, 같이 수정, 한 번에 한 명만 진입 + 나머지는 보기만, 누가·언제·무엇을
  고쳤는지 기록, 쓰던 사람이 창 닫으면 다른 사람이 쓰기, 도면 목록에서 별칭). Server: cloud/upgrade_shared_drawings.sql
  (members.nickname, drawing_members, drawing_locks 3-min lease per program session, drawing_edits; actions set_nickname,
  people (nickname + masked email), share/unshare (owner removes anyone, member only self; members can add), shares,
  lock {id,session_id,release,peek} / unlock; save/delete refuse a live lock of another session as 40001 DRAWING_LOCKED
  (-> 충돌 보관 copy); delete owner-only; outsiders still get no_data_found / 42501 DRAWING_NOT_FOUND). verify:
  cloud/verify_shared_drawings.sql (run with stub auth schema on local postgres). Client: CloudController.lock_* +
  acquire/lock_heartbeat (editor 45 s renew, viewer 15 s peek)/take_edit/view_only/edit_block; open of a locked drawing ->
  fetch server copy, view only, capture() skipped; close_after_flush unlocks; UNKNOWN_ACTION or network -> edit as
  before (lock_supported False). save sends session_id + note (cloud_edit_note: history_groups labels since note_since).
  42501 DRAWING_NOT_FOUND on save -> archive_deleted (unshared) instead of access_lost. web_share (direct route 'share',
  page-server thread, session calls only) + take_edit route; edit routes core/edit/switch/history wrapped by
  work_view_edit_guard. planning/share_view.py (CSS/HTML/JS injected into picker + work page). smoke Server answers
  UNKNOWN_ACTION for the new actions. check_shared_drawings.
- V326 / 261217.22v (user: 한쪽 ON, 반대편 아직 입력 안 함인데 양단신호 안맞음으로 뜸 + 반영 느림; 반대편은
  신호확인필요로, 된 쪽/안 된 쪽 알 수 있게). work_view_signal_mismatch: mismatch only ON+OFF (old rule "ON but
  same ID on 2+ pieces" removed; those pieces go to system notes instead). New half={} param: blank cable number
  in an ON core -> ['wait', ON 위치], ON number with blanks -> ['part', 남은 곳]; rows hb/ha/hd. JS sigHalf, sigOf
  shows 'wait' (orange 확인필요, auto outline) before sysbrk; ON + part adds .sg-half 「한쪽」. setSignals updates
  rows at once (reverts on error). core_signals put() uses V313 work_view_signal_opposite too.
  check_signal_states (one_side_on_other_waits, not_joined_is_not_mismatch).
- V325 / 261217.21v (user: 보기 = 처음엔 전체만 ON, 상태 버튼 누르면 그 리스트만). kSubBar: 「전체」 chip first (on when
  nothing picked); state chips start off and pick (kpiOnly per tile+view, several allowed); list = picked states only.
- V324 / 261217.20v (user: 케이블 코어 표 신호 칸을 클릭해서 신호 바꾸기). Signal cells are td.sigc; a plain click (row onclick,
  not Shift) opens #sigMenu (fixed popup, RSEL_SIGS) instead of the edit box; pick -> setSignals(c,rows,signal) = edit op
  core_signals (one row, or rselRows when the row is inside the Shift range). rangeSignal now calls setSignals. Menu closes on
  pick / outside mousedown / Esc (first escStep step) / renderCable. check_core_range_signal (browser part).
- V323 / 261217.19v (user: 코어 경로 표시 중 케이블 클릭 = 케이블 정보만 (코어 정보 중복), 코어 클릭 때도 경로 강조
  + 나머지 흐리게). select(): another cable clears rowTrace/traceResult/traceSet/routeCore (clearRowTrace). draw(): rOff also
  when no route and a core path is shown (traceSet + traceResult/rowTrace/rsel) and the cable is off it. check_core_trace_focus.
- V322 / 261217.18v (user: 시스템상 끊김코어 미완료에, 모든 칸 상태별 보기, 보류에서 사유 적고 예외로, 예외·신호없음도
  미완료에서 최종확인 받고 완료). 작업전 rows = work OR extra (ks); bsig ready/off/exc/hold/mix/sys/chk/undone; bstate done
  only when confirmed and bsig in ready/off/exc, else undone. bcomplete = bdone; tiles hold/exc/off list by bsig (both states).
  klActs before by bsig (cfActs for ready/off/exc/done, exGo everywhere undone except exc). kSubBar on every d: tile
  (before: bsig or s:state for hold/exc/off; during: state or r:reason), hide set per tile+view. check_final_confirm.
- V321 / 261217.17v (user: 절체상자 누르면 어느 케이블인지 표시, 연결선 양쪽 화살표). routeBoxes: picked box + mate ->
  g.route-pick-cable (path.rb-cable-hi glow on c.d, orange leader+dot, g.rb-cable-tag name pill at the anchor), under
  arrows/boxes; box lines get marker-start too (rtArrow / orange rtArrowOn when picked). check_cable_route_numbers.
- V320 / 261217.16v (user: 현황에서 코어 상태에 따라 원하는 상태만 보기). 작업전 d:done/d:undone list: kSubBar chips
  (data-ksub, kSub(it) = cf/exc/off or bsub/hold) toggle hidden states per tile (kpiHide[kpiSel]); 「전체」 resets.
  check_final_confirm browser part.
- V319 / 261217.15v (user: 케이블정보고치기 누르면 제일 위에). renderCable: infoForm('cable') moved right under the
  header split row (above selCoreBar/editBox/table); open scrolls block:'start'. check_info_button (form before table).
- V318 / 261217.14v (user: 작업전 현황-미완료에서 예외도 할 수 있게). klActs before: every undone/hold row (ready ->
  cfActs, chk, hold, mix) also gets the V305 #excNote + #excGo (exception with note). check_final_confirm.
- V317 / 261217.13v (user: 현황 칸 누르면 모든 코어 케이블 깜빡임 -> 코어 하나 눌렀을 때만). Tile/reason chip click no longer
  calls duringBlink(kpiSel); it only clears an old blink. Row click still blinkCore. check_errcore asserts traceSet empty.
- V316 / 261217.12v (user: 코어 클릭 후 축소하면 케이블에 코어 몇번 지나갔는지 안 보임 -> 크게). traceNums g.trace-num gets data-x/y =
  cable pill centre; fixLabels scales it by k like pills; pills of traced cables (data-cid in trace-num set) are never hidden and
  go first. check_zoom_labels (trace badge ~24px when zoomed out).
- V315 / 261217.11v (user: 작업전 미완료는 작업코어 중에서만, 신호없음·예외는 완료에 추가, 보류는 미완료에 추가).
  during rows from 철거·절단 cables get it.work; non-work rows bstate ''. Totals btotal, bcomplete = bdone+boff+bexc,
  bundone = btotal-bcomplete (hold included), bhold/boff/bexc sub-counts. kpiCollect before: d:done = done/off/exc,
  d:undone = undone/hold (hold last). check_final_confirm.
- V314 / 261217.10v (user: 작업전 현황 = 완료 미완료 / 보류 예외 / 신호없음). statusBody(before) tiles in that order;
  m:절단절체·m:코어절체 tiles gone from 작업전. bstate 'hold' for signal errcore (bhold; bundone excludes it).
  check_final_confirm (tile order), check_errcore before list.
- V313 / 261217.09v (user: 한쪽 ON, 신호 없던 반대쪽에 OFF 넣으면 반대쪽도 OFF가 됨 -> 양단신호 안맞음으로; 같은 곳에서
  바꾸는 건 제외). work_view_signal_opposite(store,slot,signal): slot signal blank + new ON/OFF opposite of an
  entered signal on its splice component or same real 코어ID. HTML op core_signal: then only_here writes that
  number only (field_slot_write / _write_core, no propagation, no mix confirm), mirror too; V273 auto shows
  양단신호 안맞음 on both ends. check_signal_opposite.py (fails without the fix).
- V312 / 261217.08v (user: 축소하면 연결상자가 함체 이름 가림 -> 함체 맨 위; 케이블 경로 빛나는 중 미완료 등에서 코어 누르면
  추가로 빛나지 말고 그 코어로 넘어가기). draw(): g.route-boxes inserted before gN (node layer). dropRoute() (clears
  route + draw) at blinkCore, duringBlink, runTrace, fixGo; cable-panel row click keeps the V280 one-core narrowing.
- V311 / 261217.07v (user: 도면고르기에 삭제 없음 + 왜 열기 누르고 작업도면 보기 또 눌러야 함). Picker row 「🗑 삭제」 (not on the
  open drawing / local default telecom_core) -> confirm -> route delete_drawing (pyw work_view_delete_drawing). Cloud:
  CloudController.web_delete = same server 'delete' + cloud_deleted zip + archive_deleted, async; result in
  web_drawings()['delete'] {id,status running/done/failed,error}, page polls it. Refuses open drawing, unknown id, list not
  loaded, base_revision>0 but not in catalog. Never-sent local doc -> archive only. archive_deleted no longer pops the Tk
  「내 도면」 when _work_view_html_start. PC: file (+scenarios/<stem>) moved to backup/deleted_drawings/<stamp>_<stem>.
  Two-click cause: poll waited for !state.busy (cloud sync_now right after activate keeps jobs busy) while render already
  relabelled the row 「작업도면 보기」. Now go as soon as current matches and can_view (busy ignored); row shows 「여는 중…」.
  check_drawing_delete.
- V310 / 261217.06v (user: 함체같은것 여러개 선택하고 동시에 지워지게). Edit op delete_many {ids} (pyw work_view_edit): need_node
  all first (any missing -> nothing deleted), then per node delete its splices + node (cables cascade), ONE work_view_apply step
  (one undo), mirror drops the ids present in the other file. JS deleteMany(): Delete key with msel.size>1 or 「🗑 N개 지우기」 chip
  in tools bar; one confirm with names + cable count; ids not in target() view are left out. check_multi_delete (browser).
- V309 / 261217.05v (user: 축소하면 함체이름·케이블 규격 안 보임 -> 함체도 크게, 케이블은 규격만, 마우스 대면 ID). work_views.py:
  cable pill text = c.spec||cableName (g.lab-c, data short/full); mouseenter on cable line or pill -> labHover shows full.
  fixLabels() (end of draw + applyView via rAF): k = viewBox width / screen width (>=1 only); pills scaled k; node group
  g.lab-node scaled max(1,.7k), its name card g.lab-n scaled k/sn (full size). Name clash -> labName two lines at first _
  + shrink to >=.55k; pills over a node/another pill hidden (display none). check_zoom_labels (browser).
- V308 / 261217.04v (user: 케이블 눌러 연결상자 떠 있는데 빈 곳 누르면 다 꺼짐 -> 안 꺼지게). select(null,...) (floor click)
  no longer clears route; another cable/함체, Esc chain, 경로 끄기 still do. check_cable_route_numbers.
- V307 / 261217.03v (user: 케이블에서 코어 하나 클릭 + Shift+클릭 = 그 경로 싹 다 선택, 신호 한번에). renderCable row click:
  plain click sets rAnchor {cable,n} (+ editN as before); Shift+click on the same cable -> pickRange: rsel {cable,lo,hi},
  editN null, rows class rsel, #rselBar (신호확인필요/ON/OFF/보류) above the table, traceRange unions trace cables of every
  chosen ID into traceSet (cap 144). Button -> edit op core_signals {view,cable,ns,signal} = one undo step, mirror per slot
  (same as core_signal). Side = rselSide (작업중: 작업전 when the cable is in_before). rsel cleared by clearRowTrace / Esc /
  other selection. check_core_range_signal (value + browser).
- V306 / 261217.02v (user: 미완료에 신호확인필요·보류 다 넣고 미완료 안에서 최종확인, 양쪽 신호 ON은 맨 위). 작업전 only:
  during_status(…, confirmed) adds per row bstate (done = both-ON and confirmed / undone / off / exc), bsub (ready = every
  작업전 slot of the ID ON, chk, hold, mix, undone), bslots [[cable,n,detail,sig]], bsame (distinct details <= 1), bconf;
  totals bdone/bundone/bready. Confirmations: workflow_state CONFIRM_KEY on the 작업전 store {key:{at}} via
  work_view_confirm_set + pyw op core_confirm (keys list, on). A confirmation counts only while the core is still
  both-ON (no lock). statusBody(before) tiles: 완료·미완료·절단절체·코어절체·신호없음·예외 (no d:chk/d:hold); kpiCollect
  uses bstate in before and sorts ready first; klActs -> cfActs (최종확인 / 확정 풀기 + slot list). 작업중 unchanged.
  check_final_confirm; check_errcore before-tile list updated.
- V305 / 261217.01v (user: 예외 지정할 때 왜 예외인지 내역). workflow_state EXC_NOTE_KEY on the 작업전 store {core key or
  #cable#n: note}; work_view_exc_note_set + pyw op exc_note (view before). during_status(…, exc_notes) adds it.note/nkey.
  klActs: undone -> #excNote + #excGo (note then core_signal exception), exc -> #excSave. List row shows 「사유: …」.
- V304 / 261216.13v (user: 작업후 현황에 불일치정리 하나 — 현장조사 후 연결은 됐는데 양쪽 코어ID·내역 다른 것, 오류 아님).
  work_view_linked_mismatch_paths(store) = one entry per connected path {slots:[[cable,n,id,detail]],values}; scene
  mismatch.paths (after store, else before). 작업후 dash tile data-kpi="mm" 「불일치 정리 N경로」; list row = IDs joined ≠;
  pick = traceSet of path cables + mmActs (slot values, 「값으로 맞추기」 per value, 직접 입력) -> edit op path_align view after.
  check_after_mismatch_tile (value + browser).
- V303 / 261216.12v (user: 케이블 누르면 그 케이블에서 가는 코어 경로가 더 잘 보이게 효과 크게). Route cables: two-layer
  glow (34px .22 path.route-glow + 20px .55); one-cable / one-core view (not 전체 연결 상자): cables off the route get
  class route-off (opacity .28, labels too). check_cable_route_numbers (glow, route-off in one-core view).
- V302 / 261216.11v (user: 12C 색 순서 틀림 = 청 등 녹 적 황 자 갈 흑 백 회 연청 연등). FIBER tables in work_views.py and
  html_view.py reordered (old 4th~12th were 갈 회 백 적 흑 황 자 분 옥). Index stays (n-1)%12. check_fiber_colors.
- V301 / 261216.10v (user: ESC 누르면 한 칸씩 뒤로 처음 상태로; 코어 눌러 경로 보일 때 ESC = 경로 없이). Cause: a core row click
  focuses the edit box input, so Esc only closed the edit box (path stayed) and the next Esc killed the cable route first.
  escStep() = one state per press: help -> tool -> routePick/boxSel -> core (editN/rowTrace/traceSet/traceResult/routeCore,
  durBlink) -> route -> msel -> sel. Edit box input Esc calls escStep() (stopPropagation). Help row text updated.
  check_esc_step_back (browser); check_cable_route_numbers also clears editN before its Escape.
- V300 / 261216.09v (user: 보류/확인필요에서 OFF 했는데 다시 확인필요로 감). Cause: in 작업중 the issue/kpi signal action wrote
  the 작업후 slot (sa) while status reads 작업전 (sb); a 기설-only core also vanished once unmarked. Fix: sigSide() writes
  작업전 whenever the cable is in_before; row field ks = 시스템상 끊김 reason for any signal; during_status adds non-removed
  ks cores as items (extra): blank chk, off off, on undone 'brk'; 작업후 marks never beat a 작업전 on/off/mismatch.
- V299 / 261216.08v (user screenshot: 연결상자 선이 케이블 그려진 방향과 다르게 그어짐 — it was the one-cable view, which
  still used the V285 crossing-based L). routeBoxes now uses cableShape(A,B,n) in every view (V285 L code is unreachable).
  check_cable_route_numbers: one-cable view has an L line at B.
- V298 / 261216.07v (user: 코어 눌렀을 때 코어 고치기가 위로 나오게). renderCable: editBox(c) now sits right after selCoreBar,
  ABOVE .table-wrap (V285 table-first order kept for 코어 경로/전체 경로/정보 고치기 below). After render the edit box is
  scrollIntoView nearest (scroll-margin-top under the sticky bar). check_core_list_stays asserts bar -> editbox -> table.
- V297 / 261216.06v (user: 확인필요에서 보류 보내면 현황 보류에 안 나옴). Cause: during rows were only 철거·절단 core IDs;
  issue slots (e.g. 기설 끊김) were never rows. during_status now adds every slot whose sb (in_before) or sa is errcore/exception
  (key = core ID or #cable#n) and forces sig; it.side='a' only when marked on 작업후 alone -> klActs edits that side.
- V296 / 261216.05v (user: 케이블과 같은 경로 = 케이블 위가 아니라 원래대로 상자끼리, 케이블이 ㄱ자면 선도 ㄱ자).
  route.all arrows: cableShape(A,B,n) = from box A parallel to A's cable direction at the node (dirOut) to the
  intersection with the line through box B parallel to B's cable, then into B; near-parallel cables -> straight
  or a Z step. (V292 along-the-cable path replaced.) check_cable_route_numbers: K->T at B is an L, no point at the node.
- V295 / 261216.04v (user: 보류로가 아니라 보류): klActs + issBox button label 보류 (value errcore unchanged).
- V294 / 261216.03v (user: 상자도 컨트롤로 다수 선택 가능해서 옮길 수 있게; same feel as V293 nodes). boxSel (keys):
  Ctrl/Meta/Shift+mousedown on g.route-box toggles (adds the picked box too), green dashed ring .route-sel; drag of
  a selected box moves every selected box (group transform) and rbStore()s each; plain click / floor / Esc clears.
  Main rect has class rb-main (boxCenter). check_cable_route_numbers (two boxes at C).
- V293 / 261216.02v (user: 함체 하나 집고 Ctrl 누르고 다른 거 집으면 다수 선택). Node click: shift||ctrl||meta toggles msel
  (toast at >1). svg click capture runs BEFORE the node click and calls select(null,null), so it now seeds msel with the
  previously selected node on a modified node click (old Shift+click lost the first node). Floor click with ctrl/shift keeps
  msel. Help row 「Ctrl+클릭」. Ctrl on a cable still = V258 copy drag (during). check_ctrl_multi_select (browser).
- V292 / 261216.01v (user: 전체연결상자 볼 때 상자끼리 연결선이 케이블과 같은 경로로 + 상자 하나 클릭하면 클릭한 상자와
  반대편 연결 상자를 알아볼 수 있게; Ctrl 다중 선택은 다른 스레드). place() keeps anchor t + geometry G per box;
  in route.all the arrow = box edge -> along own cable (anchor t -> 0) -> node -> along partner cable (0 -> t) -> box.
  Box mouseup without move -> pickBox(key): routePick + mate (arrows pair) get .route-pick orange ring + tag text,
  others opacity .3, toast 「함체 · 케이블 「번호」 ↔ 케이블 「번호」」; floor click / Escape (first) clears it.
- V291 / 261215.21v (user: 작업전 현황 = 완료·미완료·절단절체·코어절체·신호확인필요·신호없음·보류·예외). statusBody(sub,before)
  shared by 작업전/작업중 dash (작업전 adds m:절단절체/m:코어절체; s:철거/s:절단 tiles gone). during_status states:
  done/undone/chk/hold(signal errcore, label 보류)/exc(signal exception, label 예외)/off; total excludes off+exc.
  klActs: pick a row in a d:* list -> buttons (chk: on/off/errcore, hold: on/off, undone: exception/off, exc: on) via
  core_signal before on the cut-cable slot. Issue rows add 보류로. Tk labels errcore=보류. Drop issues for errcore+exception.
- V290 / 261215.20v (user: 작업전 케이블 클릭 때 네모박스를 드래그해서 옮기고 위치 고정 + 전체 코어경로 네모박스 보기,
  그 기준으로 다른 케이블 클릭 때도 같은 위치). Box key = node|cable|other cable (or 끊김). Drag (mousedown on
  g.route-box, LIVE) stores offset from the node in work_view_prefs route_boxes[M.name][key] (route_box /
  route_box_reset setters); routeBoxes places saved boxes first, others search around them. Header 「전체 연결 상자」
  = api route {all:true} -> splice_overview(store) (every cable-cable splice + stops, bad flag per component);
  route.all survives non-cable select and view switch (refetch); 「상자 위치 초기화」. check_cable_route_numbers.
- V289 / 261215.19v (user: 에러코어는 어려워서 「선번조사후 확정필요코어」로; 신호 미확정 -> ON이면 연결 대상, OFF면 신호없음).
  during_status: errcore counts as state 'chk' (err stays 0). Tile d:chk renamed, d:err tile/note removed. SIG_PICK has no
  errcore (stored errcore shown as 확정필요). Issue row actions: 신호 ON / 신호없음(OFF) instead of 에러코어로.
- V288 / 261215.18v (user: 확인필요 코어에서 코어id 누르면 경로 도면에 표시, 코어id·코어명·사유 세 가지만).
  issBox row = 코어ID (button data-ia=trace -> blinkCore, before side -> before else during/after) / 코어명 (cores row bd|ad
  by issSide) / 사유 (kind + text); actions unchanged. issPick marks the row. check_errcore asserts the trace call.
- V287 / 261215.17v (user screenshot: 함체 창 「엑셀표 일괄 입력」 없애고 「선번조사결과입력」 탭으로, 표로 만들기처럼 함체 이름 + 엑셀 칸).
  Side tab 'survey' (LIVE, all views): svName (+ datalist of 작업전 node names) resolves to one node with edit.before
  (same name twice -> ask to click the 함체); grid = generic gHtml/gFill/gRows/bindGrid (표로 만들기 uses them too);
  A1 paste -> svCheck -> api node_bulk {view:'before'} -> bulkModal preview; save/undo = edit node_bulk / node_bulk_undo
  with view:'before' always (field survey = current state). Node panel shows #svOpen button instead of bulkForm
  (bulkForm/bindBulk removed; server ops unchanged). check_node_bulk browser test drives the tab.
- V286 / 261215.16v (user: 완전히 연결 안 된 코어 = 신호 「시스템상 끊김」, 현황에 예외(신호확인필요) 칸; OFF면 신호없음,
  ON이면 작업후 연결 여부로 완료/미완료). work_view_signal_mismatch(system=dict) fills pieces>1 groups with no on/off;
  work_view_data adds work_view_breaks(before) slots (computed once, reused for issues) -> row field kb (only when stored
  signal blank). during_status: sig '' -> state 'chk' (+sys), keys chk/sys; reason 'sig' removed. HTML sigOf shows
  'sysbrk' tag (display only), kpi d:chk. Built on V285 from another thread (pyw route value has stops/bad since V284).
- V285 / 261215.15v (user: 케이블 누르면 코어내역이 항상 제일 위 + 코어연결 상자 선들끼리 안 겹치게, 최대한 직각).
  renderCable order: header, chips, selCoreBar, table (max 62vh), editBox, rowTraceSlot, routePanel, infoForm,
  phaseRow, pasteForm; row click focuses the edit input with preventScroll. routeBoxes arrows: overlap in height ->
  horizontal straight, in width -> vertical straight, else L (2 options, crossN counts crossings with drawn segments
  and other boxes, then length). check_cable_route_numbers (no slanted segment, table before #routeBox).
- V284 / 261215.14v (user: 케이블 누르면 그 케이블 코어들이 가는 경로 모두 표시, 코어가 전부 이어지지 않는 건 빨간색).
  cable_route_overview: bad seeds = seeds with any unspliced stop (same rule as 미접속), splices pairs get a 3rd
  flag (1 = pair belongs to a bad seed), stops [{node,cable,nums}] for each unspliced cable slot, bad = seed numbers.
  JS: routeRuns splits runs on the flag, routeBoxBad, routeLines + tspans: bad items red (.rt-bad), box border red;
  red 「끊김 N」 box (.route-stop) on that cable at that enclosure; routeShow filters stops too; route end labels are
  obstacles. check_cable_route_numbers.py (U cable C->E, K8 and R9 stop).
- V283 / 261215.13v (user: 확인필요 목록보기 누르면 밑에 리스트 + 바로 처리; 코어상태 에러코어 = 임시로 미완료·오류에서 제외,
  최종은 신호없음이어야 마무리; 작업중 현황에 에러코어). Signal value 'errcore' (label 에러코어; Tk SIGNAL_LABELS too).
  work_view_during_status: errcore beats all -> state 'err' (no reasons, not done, in total) + err/finished keys.
  work_view_drop_errcore removes issues whose numbers are all errcore (before sb, after sa, broken sb); after_done skips errcore.
  AUTO_SKIP_SIGNALS + work_view_copy_on treat errcore like OFF. HTML: issOpen/issBox/bindIssBox (dash foot toggle,
  actions go/pick(same_id_pick view before)/keep(core clear others)/sig errcore|off), kpi d:err + errAllOff.
  .dash is a flex column capped above the legend. check_errcore (FakeApp + playwright when present).
- V282 / 261215.12v (user: 69 72 95 왼쪽, 왼쪽 것은 오른쪽으로 (화살표 엇갈림 없이), 55~56 상자는 선 위로, 「외」 쓰지 말고 숫자 다).
  place(c,n,items,partner): side whose normal faces the partner cable's direction at the node (dot>.15), tie -> above
  (or left for vertical); wrong side +600. Cost = wrong + t + 2*offset (stays close to its own cable), first free.
  routeClip(items, 22 or 30 chars, 999 rows) = every number. check_cable_route_numbers (side asserts, no 외).
- V281 / 261215.11v (user screenshot: 코어연결 박스가 너무 복잡 -> 개선). routeBoxes layout: obstacles = shown nodes,
  cable name pills and already placed boxes; candidates along the own cable (fractions .2-.8 of length, both sides,
  7 steps outward) sorted nearest first, first free one wins (else least overlap). routeClip(items,20,2): max 2 lines
  + 「… 외 N」, full list in <title>. Dashed leader + dot from box to its cable point; arrows drawn under boxes.
- V280 / 261215.10v (user: 케이블 클릭 = 케이블에 담긴 모든 코어 경로, 그 안에서 코어 클릭 = 코어 한 개 경로만).
  routeCore = number of the clicked cable set by traceRow when route is that cable (cleared by clearRowTrace and
  a new route). routeShow() walks route.splices from cable#n (both directions) and keeps only those pairs;
  routeBoxes and the orange glow use it. check_cable_route_numbers.py (row 5 -> K:5 / T:5 only).
- V279 / 261215.09v (user sent a paper-drawing screenshot: V278 pills 별로, show it like this). cable_route_overview
  also returns splices [{node,frm,to,pairs}] = every splice (net.links) inside the route components between two
  cables, frm = the cable fewer hops from the clicked cable. JS routeBoxes() replaces routeNums: per splice, a blue
  box beside each cable near that enclosure (along path min(150,L*.35), normal side, more boxes stack outward) with
  that cable's numbers (runs merged, same order on both boxes, wrapped at 26 chars) + a blue arrow (Q curve through
  the node, marker #rtArrow) frm box -> to box. Route cable glow is steady (no blink). check_cable_route_numbers.py.
  Its first run was cancelled by the 15-minute job timeout (all checks had passed, runs now take ~11-15 min):
  publish.yml timeout-minutes raised to 30.
- V278 / 261215.08v (user: 케이블을 눌렀을 때 그 코어들이 어떤 케이블 어떤 코어번호를 타고 가는지 도면에서 한눈에).
  cable_route_overview returns nums {other cable id: [[clicked n, that cable n],...]} from component slots
  (clicked cable excluded); App.work_view_route passes nums. JS: cable line/label click -> autoRoute(c) runs
  showRoute (LIVE, select tool, not dragging); route cables blink (trace-blink); routeNums() puts an orange pill
  「1~4번 → 25~28번, 7번 → 9번 외 N」 under each route cable name (runs that go up together merged; a cable with a
  purple traced 「N번」 pill keeps that instead). select() of anything else drops the route; showRoute uses
  routeSeq (latest click wins). check_cable_route_numbers.py.
- V277 / 261215.07v (user: 절단케이블 옮기니 코어내역 안 옮겨지고 연결도 안 됨; 신호 ON만 보이고 ID 없음).
  Cause: 신설 자동 배치 had already moved the cut cable's cores to another 신설 cable (후도면 numbers empty), so
  the copy got empty rows (+ V274 작업전 signal). work_view_cable_copy_to first calls work_view_copy_take_back:
  undo (_auto_undo_record, restore) every auto record whose 'cleared' holds this cut cable, drop it, save state.
  check_cable_copy_drag.test_auto_placed_cores_come_back_and_move (fails without the fix).
- V276 / 261215.06v (user: 작업중에서도 작업후처럼 코어완료 % + 완료·미완료·신호없음, 미완료 이유별 + 이유 누르면 깜빡이기;
  철거 함체에 기설 케이블이 붙어 있으면 오류 = 미완료). work_view_during_status(nodes,cables,cores) -> data/scene
  'during' {total,done,undone,off,by_reason,reasons,rows}. Work cores = IDs on 철거·절단 (작업전) + cores of 기설 cables
  at a 철거 함체 (reason node, even OFF; empty cable = one row). Signal from 작업전 same ID anywhere (mismatch if stored,
  xb, or ON+OFF; else off > on > blank). OFF -> 신호없음 (not in %). Reasons: sig (blank), mix, wait (ID not on 신설 or
  기설 코어절체/신규배정 slot in 후), brk (placed; xa pieces or da False), dest ('새 경로 미접속'/'가던 끝단' in ra), node.
  JS: during dash body, kpi keys d:done/d:undone/d:off/d:r:<code>, duringBlink sets traceSet to item cables.
  App.work_view_scene passes during. check_during_status.py.
- V275 / 261215.05v (user: 철거 케이블을 당기면 신설로, 노란 별 절단 말고; 내역은 같게). work_view_data: moved
  (옮긴 절단 style) only for copies whose source cable is not 철거 (source status read from the drawings, so older
  copies follow too). 철거 copies are plain 신설 but keep V274 same-number placement + auto_copy_share.
  check_cable_copy_drag.test_removed_cable_copy_is_plain_new.
- V274 / 261215.04v (user: 신호확인필요·ON 코어 자동연결; 옮긴 케이블에 절단 케이블 신호 안 보임; OFF 코어는 작업후에서
  빠지니 자리 내주기; 복제한 절단 케이블은 재배치 말고 그대로 + 내역 공유). new_cable_auto: run moves unless OFF /
  mismatch (own, ends, same ID anywhere in 작업전; ON+OFF = mismatch) (_auto_sig, AUTO_SKIP_SIGNALS). work_view_copy_on
  same rule (no-ID number only when ON); copy takes the 작업전 cut-core signal; work_view_data shows the cut core's
  작업전 signal on older copies with a blank one. 신설 numbers holding a 신호 OFF core are free (off_free); _auto_place
  takes the OFF core + its splices off into cleared/removed so undo restores it. Copies (_auto_copies from
  work_view_cable_copies) are removed from the route graph; _auto_copy_route places a run whose cut cables are all
  copied at the same numbers with item['joins'] (far partner, twin copy at to_node). auto_copy_share syncs copy
  numbers (not auto records) to the 작업전 cut cable's core_id/detail/signal on every auto run ('shared').
  Tests: check_new_cable_auto, check_cable_copy_drag, check_work_views (R cores OFF in the before-edit test).
- V273 / 261215.03v (user: 코어신호상태 = 신호확인필요(기본)·ON·OFF·양단신호 안맞음; 양단 안맞음은 직접 고르거나
  한쪽 ON 다른쪽 OFF / 양쪽 연결 안 됨이면 자동 분류). New stored signal 'mismatch' (SIGNAL_LABELS, CORE_SIGNAL_NAMES,
  core_signal_code '양단신호 안맞음'). work_view_signal_mismatch(store,live_only) = read-only {slot: reason}: groups =
  splice components (ports too) + same real 코어ID (임시 by splice only); ON+OFF -> mismatch; ON and the ID on 2+
  splice pieces -> mismatch; blank neutral; live_only (후도면) skips 철거·절단 cables. work_view_data rows get
  xb/xa/xd. JS SIG_PICK (4 options; old exception/error only shown when already stored), sigOf/sigShow (auto wins,
  dashed .sg-auto, title = reason), edit box ⚠ line. signal_mix_warning text says 양단신호 안맞음.
  check_signal_states.py.
- V272 / 261215.02v (user: 옮긴 절단 4로 끝나는 케이블 코어내역 안 따라옴 -> 신호 ON 아니었음; 최종적으론 신호 ON 코어만 옮겨와야 함).
  work_view_cable_copy_to(store,cable,end,to,before): only cores ON in 작업전 (slot ON or same 코어ID ON
  anywhere in 작업전; before None -> 후도면 signal) are copied, emptied on the cut cable, far-end splices moved,
  rejoined at to_node; OFF cores stay on the cut cable with their joins. Switching ON later -> 신설 자동 배치
  puts it on the moved copy (copy is 신설 data). Copy record gets on=N; result text says N or 「신호 ON 코어가 없어서」.
  App op cable_copy_to opens the 작업전 copy (auto_new_open_copy) when 후도면 is live. check_cable_copy_drag.
- V271 / 261215.01v (user: 12개 단위로 1-12는 1-12 우선, 아니면 13-24, 유니트 통째로 = 접속 쉬움).
  new_cable_auto: runs grouped by _auto_unit_key (end nodes, source cable = outer 기설 or cut at a
  terminal end, unit index); auto_new_unit_pick = unit with most positions free on every path cable
  (own unit wins tie). Unit kept -> no pref (V270 straight/turn rules). Unit moved -> pref number
  u*12+pos on every 신설 cable (unary 1000 in auto_new_numbers). Record/report 'unit'/'units'
  {key,name,a,b,count}; 자동 배치 tab 「12코어 유니트 단위」. check_main_turn_allocation.UnitTests.
- V270 / 261214.12v (user: 후작업 코어 자동배분 = 최대한 직결 + 트는 함체 최소; 기설 함체 같은 선번;
  메인 케이블 지정 먼저, 없으면 용량 큰 순(큰 용량=메인); 양쪽 번호 다르면 사용자가 정한 틀기 함체에서만 틀기).
  new_cable_auto state gets main[] (cable ids), turn[] (node ids), redo. auto_new_setting(store,what,target):
  main/turn toggle + redo; run/reset also redo (re-place every ok record). Runs sorted by _auto_run_prio
  (main flag, size of member/outer cables); 신설 adjacency sorted the same (parallel bigger first).
  auto_new_numbers = DP over the 신설 path: hard end = outer 기설 number, soft = cut number at a terminal end;
  a number change costs 1 at a turn node, 100 elsewhere + tie (sub side / smaller outer cable turns).
  Records + report carry turns [{id,node,a,b,chosen}]; report main, turn, auto_main. HTML: cable 「☆ 메인
  케이블로」(#mainBtn), hamche 「↻ 여기서 틀기」(#turnBtn), map .main-mark/.turn-mark (during/after only),
  자동 배치 tab autoRules(). check_main_turn_allocation.py.
- V269 / 261214.11v (V268 run failed on a Korean print in check_branch_test under the
  Windows console, never released; keep check prints ASCII) (user: 바·사 함체가 끝부분인데 끊김 표시되면 안 됨, 말단은 더 연결 안 해도 됨).
  work_view_breaks: real_cables per node (cables whose both ends exist and are not 끝 미정
  placeholders); the 표 rule (b) skips a 함체 with <2 real cables. Same-ID rule (a) needs 2+
  cables anyway. 분기 예시 끊김 now 3 (차 18, 라 12, 자 8; 아 6 = 말단); texts in test_drawing /
  drawing_picker / work_views say 3. check_breaks_colors, check_branch_test,
  check_cut_takeover.test_end_hamche_is_not_break.
- V267 / 261214.09v (user: 몇번코어 배지를 케이블ID 밑 중간으로). traceNums pill centred at label x,
  below the label (below cableBadge when present), arrow points up. check_trace_core_numbers.py.
- V266 / 261214.08v (user: 케이블 3개가 이어진 곳에 같은 코어를 다 입력했는데 안 이어지고 충돌;
  다 함체 0002/36C/144C 실제는 0002→144C(라)만; user chose 「입력하면 자동으로 잇기」). (V265 slot
  was taken by the 경로 번호 배지 release.) 작업전: work_view_breaks groups now carry same (all
  numbers of the ID at the 함체, joined too), many (3+ cables), linked; work_view_same_id_auto
  runs inside work_view_apply for target before (not light) only - NOT in Store.action (field
  rules/tests keep same IDs apart elsewhere) - and joins only IDs this edit wrote, 2 free cables,
  skipping autoSameNumberExcluded (minus deletion marks), undo/작업정책/삭제/덮어쓰기 labels.
  3+ = pick buttons -> op same_id_pick (work_view_overwrite_links + workflow_state
  work_view_same_id_picked so the leftover cable is not 끊김). op same_id_join = button for old
  drawings (no join on open). 후도면: after_cut_takeover_plan - same real ID on 3+ numbers at a
  hamche with >=1 절단/철거 and exactly 2 live: join live pair, drop their links to the cut ones
  there; in after_auto_changed + once per drawing (AFTER_CUT_TAKEOVER_POLICY, marker only when
  joined) via after_auto_activate and App.work_view_after_takeover_once (work_view_scene). Also
  after_auto_groups replacement skip now counts links at this node only. check_cut_takeover.py.
- V265 / 261214.07v (user: 코어를 누르면 케이블마다 몇번에 배분됐는지 도면에 표시).
  work_view_trace_value adds nums {cable_id:[core numbers]} from the path steps. JS traceNums()
  (called at the end of draw) puts a purple 「N번」 pill (g.trace-num, pointer-events none) right
  of each traced cable's name label when traceResult.nums has it; row click, blinkCore (현황표),
  코어 추적 tab and 불일치 정리함 all reuse traceResult. KPI cable-only click resets traceResult.
  No view/zoom change. check_trace_core_numbers.py (3 views, transform unchanged).
- V264 / 261214.06v (user: 노란 별 옮긴 절단 케이블은 작업전에 있으면 안 됨, 작업중/후에만).
  JS shown() hides movedCut in before (reverts V260's before part); legend item skipped in
  before. check_cable_copy_drag.py asserts absent in before, yellow stars in during/after.
  Also (user: 왼쪽 현황 내역도 당겨서 더 보이게): .dash width var(--dash-w), #dashGrip appended in
  renderDash (document-level capture listeners), setDashW clamp 260..(screen-side-120), prefs
  dash_width (app work_view_prefs accepts it). check_work_cores.py drags/dblclicks it.
- V263 / 261214.05v (user: 현황표 코어 클릭 시 화면 넘어가지 말고 깜빡임만; 작업중 코어 2배 =
  중복 없애기; 전/후 섞이면 다른 색, 동일경로도 다른 색). kpiCollect s:/undone group by core
  ID (slots[], mixed, to, trace basis); kpiNum shows 「N 코어 · M칸」; list tags 같은 경로 N칸
  (#0e7490) / 전→후 (#7c3aed). data-kl / data-wc clicks -> blinkCore(id,basis) (api trace +
  traceSet + draw, no select/setView/focus), clicked row .on. check_work_cores.py.
- V262 / 261214.04v (user: 현황표에서 코어 클릭하면 케이블 경로 깜빡이게). data-kl / data-wc
  handlers call traceRow(c,n) after selecting; .wc-it .t no longer truncated (.d shrinks).
  check_work_cores.py counts /api/trace calls.
- V261 / 261214.03v (user: 코어 누르면 코어경로 탭이 접혀있는 상태가 기본). rowTracePanel
  details#rowTraceBox opens only when var rowTraceOpen (toggle listener in bindRowTrace).
  check_work_view_row_trace.py asserts folded first, then opens; check_core_list_stays sets
  rowTraceOpen=true. Blink keeps its rhythm on redraw: .trace-blink paths get
  animation-delay -(performance.now()%1000)ms (blinkPhase); row trace check compares progress.
- V260 / 261214.02v (user: 절단표시해둔걸 작업 전/후에도 표시). JS movedCut(c) (=!stage &&
  c.moved && role 신설) drives cut style, yellow ★, badge, pill and legend in every view;
  shown() also lists moved copies in 작업전. check_cable_copy_drag.py checks all 3 views.
- V259 / 261214.01v (user: 작업중에서 절단케이블을 옮기면 신설이 아니라 절단케이블로 표시, 원래
  절단과 구분하려고 별표 노란색). work_view_data flags cables whose id is a copy in
  state work_view_cable_copies (after-only) as moved -> scene c.moved. During view: style =
  cut (red solid), rr='절단' for marks/label, stars #facc15, badge 「옮긴 절단 N코어」, side
  pill 「옮긴 절단」, legend item. Data stays 신설 in 후도면 (after paths/auto unaffected).
  The copy keeps the cut cable's cable_id. Only once: work_view_cable_copy_to refuses when
  the state entry's copy cable still exists; scene c.copied blocks the drag in the page.
  check_cable_copy_drag.py.
- V258 / 261213.13v (user: 작업중 절단케이블 한쪽을 컨트롤 클릭해서 땡겨 다른 함체에 붙이면
  연결; 케이블 눌러 끌면 화면 이동 안 되게). svg mousedown on g.cable never pans; Ctrl+drag
  (작업중, 절단·철거) -> startCopyDrag (nearest end, ghost line, ring on node within 46) ->
  edit cable_copy_to {cable,end,to} -> work_view_cable_copy_to (after store): add_cable 신설
  far->to (same spec/lot, auto NEW id), copy core values, move far-end splices to it, join at
  `to` with cables already copied there (state work_view_cable_copies {orig:{node,copy}}),
  empty the cut cable's values in 후도면. Auto placement sees the IDs on 신설 = manual.
  workCoresBox 들어감 = ID on a 신설 cable only. check_cable_copy_drag.py.
- V257 / 261213.12v (user: 함체가 칸에 맞춰 딱딱 움직이게; 현황 카드에 작업코어 전부, 후에는
  신호 있는 코어만 들어가면 됨, 신호없는 코어는 「신호없음」). GRID 40, gridOn default true
  (localStorage workview.grid40 '0' = off); node_add x/y snapped. renderDash appends
  workCoresBox(): distinct 작업전 IDs (r.b) on 철거·절단 cables, on = any r.sb==='on';
  after = first r.a match on 기설/신설 cables; details#wcBox (wcOpen), rows data-wc jump to
  the core row. KPI tiles carry data-kpi (m:method from D.work, s:states, undone, broken,
  r:role) -> kpiSel + kpiListBox() under the tiles (data-kl jump). check_work_cores.py.
- V256 / 261213.11v (user: 시설정보/케이블정보 고치기를 패널 오른쪽 위 버튼으로). infoBtn(kind)
  in the side-h title-row (margin-left:auto), toggles var infoOpen + renderSide; infoForm returns
  '' unless infoOpen, else div#infoBox.infoform.if-open with 닫기 (data-infoclose); bindInfo
  calls bindInfoBtn first and binds #infoBox. check_info_button.py.
- V255 / 261213.10v (V254 was never released: its Actions run was cancelled; V255 carries
  it). User: 「현장선번 덮어쓰기 모드」 (전도면 연결만 다시 덮기, 코어ID·내역 그대로) + 코어 줄
  누르면 도구줄 밑에 코어ID·코어명·신호. work_view_edit splice_add/splice_range with
  overwrite=true (view 'before' only) -> work_view_overwrite_links: disconnect old links of
  both slots, work_view_raw_link (plain INSERT, no ID/temp change), one field log entry
  how='현장 덮어쓰기' raw=True (items like field 'link' entries: link_before/after,
  partner_before); work_view_field_undo uses raw links when entry.raw. Page: owBtn in tools
  (localStorage workview.overwrite, 작업전 only), red note in spliceBox, coreInfo() line
  (#coreInfo in tools, called from renderSide + row click). check_overwrite_links.py.
- V254 / 261213.10v (user: 현장선번조사 후 양쪽 코어내역이 달라도 신설코어 연결은 전도면
  접속 그대로, 내역 맞추기는 나중): new_cable_auto.auto_new_runs follows 작업전 splices
  regardless of core ID (slots on 철거·절단 cables with an ID or a splice); a run is ON if any
  member/outer end slot is ON or its ID is ON anywhere. run: id = first cut-cable ID (else
  outer), idkeys = cut-cable IDs (manual/skip test any), ids = all IDs on the path, mixed.
  Ends sorted with the cable's n1 end first. Plan: an outer end in 후도면 is OK if its ID is
  its own 작업전 ID or a run ID (not only the run ID). Values written = end1 outer row (as
  before); ends keep own 내역 -> work_view_linked_mismatch tags 「연결됨·내역 다름」.
  report['mixed'] -> 자동 배치 tab section (data-aum). Keep manual-wins. check_new_cable_auto.
- V253 / 261213.09v (user: 작업중 철거케이블 X 표시 안 보임 = 하나뿐인 X가 케이블 정보(이름표)에
  가려짐; 작업중 신설 케이블이 실선 -> 점선으로). work_views draw(): removalMarks(c,rr,line)
  measures the drawn path (getTotalLength/getPointAtLength), keeps the 150-spaced marks that
  are clear of the name pill, badge and both facility symbols (34+13), else one mark in each
  free stretch. geo.marks is only a fallback. cableStyleRole during 신설 = dash NEW_DASH
  '18 10', cap 'butt' (line uses st.cap||'round'); legend 「신설 (점선)」/「신설 굵은 점선」.
  check_removal_marks.py.
- V252 / 261213.08v (user: 작업중에서 신설라인을 그리면 알아서 선번배치, 전도면이 바뀌면
  다시 업데이트, 전도면 신호 ON 코어만): planning/new_cable_auto.py (bundled >=252).
  auto_new_runs reads 작업전: ON core IDs (any slot signal 'on') on 철거·절단 cables (role by
  work_view_role of both files) -> runs joined by 작업전 splices, 2 ends (node, cut slot,
  outer slot or None). auto_new_plan (read-only): shortest chain of 신설 cables (after file)
  N1->N2 with a free number (empty ID, no splice), same number as the cut slot first else the
  lowest; skips IDs already on a 신설 cable by hand (manual), outer slot joined elsewhere,
  outer ID different, 철거/missing end node, locked 함체; problems kinds 부족/확인/대기.
  auto_new_apply (inside an action on the 후도면): clears the run's cut slots in 후도면 +
  their splices (recorded), writes the ID on the new numbers, joins outer<->new at the ends
  and new<->new in middle 함체. Records in 후도면 state 'auto_new_cable' {off, records{run
  key: id,path,add,removed,cleared}, skip}. Record 'gone' (cable deleted / not 신설) -> undo
  + restore cut slot from 작업전 values; 'user' (placed number changed) -> forget + skip ID;
  stale (no longer wanted) -> undo + restore. work_view_apply runs it after every non-light
  edit: target after = inside the same action (one Ctrl+Z); target before = in the 후도면
  action together with the mirror (paired undo). op 'auto_new' what on/off/run/reset.
  Scene 'auto' (report: on, placed, manual, slots{cid#n:id}, problems, skip, pending).
  HTML: side tab 「자동 배치」 (autoPanel/bindAuto), slot tag 「자동 배치」 in 작업중·작업후.
  Check: tools/check_new_cable_auto.py.

- V251 / 261213.07v (user: 코어 목록을 # 색 신호 상태 코어ID 코어내역 순으로): renderCable table
  columns are now # · 색 · 신호 · 상태 · 코어ID · 코어내역 · 연결 in all 3 views (연결 kept last).
  신호 = sigTag (during: sa||sb), 상태 = before 분배 tag / stateTag (+method in during), 코어ID cell
  keeps phase tags, slotTags, errors; 코어내역 td.det (during: bd → ad when different). idCell()
  no longer used by the cable table. Check: tools/check_core_list_stays.py (header order).

- V250 / 261213.06v (user picked suggestion 3 + asked where to choose 신호): selCoreBar(c)
  = `#selCore.selcore` (position:sticky top:0 inside the scrolling cable panel) right above
  .table-wrap: 번호·색·코어ID·내역·신호 of editN, 「줄로 가기」(#selCoreGo) and ✕ (#selCoreOff:
  editN=null + clearRowTrace). Edit-box signal <select> already existed (V221) but showed only
  "확인필요"; options now use SIG_LONG (신호 ON (있음) / 신호 OFF (없음) ...), column 124px.
  Badges (sigTag) keep the short SIGNALS labels. Check: tools/check_core_list_stays.py.

- V249 / 261213.05v (user: 케이블에서 코어 클릭하면 코어 목록이 사라짐): the side panel is a
  flex column and .table-wrap had flex:1/min-height:0, so the row-click 「코어 경로」 box +
  edit box squeezed the table to ~0 and renderCable reset its scroll. Now the cable header
  is `.side-h.cable-h[data-cable]`; CSS `.side:has(>.cable-h)` scrolls the whole panel,
  table min-height min(360px,55vh) / max 75vh, #rowTraceBox max-height 28vh. renderCable
  keeps table + panel scrollTop when re-rendering the same cable and scrolls tr.editing
  into view (nearest). Check: tools/check_core_list_stays.py (playwright).

- V248 / 261213.04v (user: 사 함체 위에 공간이 보이는데 막혀서 안 올라감): node positions
  were clamped to >= 40 (JS endNodeDrag Math.max(40,..), server node_move / nodes_move /
  node_add max(40,..)). Now wvCoord (JS) / workflow.work_view_coord (server) only bound
  to +-100000, so negative x/y are kept. Tk render_drawing_canvas scrollregion starts at
  world_x0/world_y0 (min node pos - 200 when < 40, else 0) so the old program still
  reaches them (navigation.py already used min(0,..)). Check: tools/check_free_move.py
  (server + playwright drag); check_work_views expects no 40 clamp.

- V247 / 261213.03v (user: 10함체 분기 예시를 테스트 도면 버튼으로 + 중간 통과 케이블):
  planning/test_drawing.py BRANCH_TEST_TABLES (가~차 tables) + build_branch_test_drawing
  (new main + scenarios/<name>/before.sqlite3, meta before, each table through
  work_view_build_commit = the same code as op node_build incl. 기록/slots, then fixed
  spots BRANCH_TEST_PLACES). Route test_drawing payload {kind:'branch'}; HTML
  #tabTestBranch and picker #testBranch; guide opens the 표로 만들기 tab.
  중간 통과 rule (work_view_build_run): the same cable ID in exactly 2 columns of one
  표 = pass_ in/out (3rd = error). in resolves as before (있음/이음/새로); out = the
  other piece (있음/이음/새로 with in's spec). If the ID already runs A-B elsewhere
  (both ends real, no open end) -> action 나눔: move B end to this node, new cable
  this-B with same ID/spec, cores copied, B's splices re-pointed. work_view_build_pass:
  after the rows, every core with an ID on either piece not used in a 2-선번 row and
  not joined here -> connect n<->n; on 나눔 the copy of a core cut here is cleared.
  work_view_breaks matches table slots also by (cable ID, 번호) (split pieces).
  Single column of an ID that runs elsewhere: warn hints at the two-column form.
  Check: tools/check_branch_test.py (check_node_build: 2 same columns no longer error).

- V246 / 261213.02v (user on 07v: 업데이트확인창이 없어): pressing 「⟳ 업데이트 확인」
  only changed the button color (and needed a second press + browser confirm).
  Now updateNow -> openUpdateDialog: #updDlg window (지금 버전, 새 버전, 바뀌는
  내용, 「지금 업데이트」 -> startUpdate, or 최신 버전이에요 / 확인하지 못했어요 +
  reason, 다시 확인, 닫기); no window.confirm. CSS `.upd-veil>div` (was
  `.upd-veil div`, which boxed every nested div). Check: tools/check_update_dialog.py
  (playwright browser test).

- V245 / 261213.01v (user: 끊긴 코어 보이게 + 업데이트 내용/완료 알림 + 케이블 규격별 색):
  workflow.work_view_breaks(store) -> issues['before'] items kind '끊김'
  ({cable,n,id,node,name,text}): (a) same real core ID unjoined on 2+ cables
  at one enclosure, (b) an arriving unjoined core missing from that node's last
  node_build log 'slots' (node_build log now stores slots). HTML: node badge
  「끊김 N」 (click -> goIssue), 「끊긴 코어」 section in 표로 만들기 tab.
  Cable colors default 'spec' (<=12 red, <=36 blue, <=72 green, <=144 pink,
  <=288 brown; 신설 thicker), legend toggle back to 'role'. Prefs are saved
  server-side (route 'prefs', data/work_view_prefs.json: side_width,
  color_mode, seen_version, update_notes) because the page port changes every
  start so localStorage is lost. Route 'update' check returns notes (GitHub
  latest release body, work_view_release_notes); 'notes' action for current
  label; after an update the page shows 「업데이트 완료」 once (seen_version).
  Check: tools/check_breaks_colors.py.

- V244 / 261212.07v (user: 05를 켜 둔 채 껐다 켜도 05 그대로, 안에서 업데이트하는 법):
  cause = the page was closed and the icon pressed again within the V234 grace
  (20 s), so the still-running old program's page was reopened (V236 reopen);
  the launcher had staged the new version but the user kept seeing the old one.
  Fix 1: work_view_open_record writes 'version'; take_gui_lock (retire=
  work_view_ask_quit = POST /api/quit with the record's token) asks an OLDER
  running program (version lower or missing) to save and end, then waits like
  a closing record (GUI_LOCK_WAIT) and starts the new version; same version still
  reopens its page. Fix 2: HTML header 「⟳ 업데이트 확인」 (#tabUpd, checkUpdate
  4 s after load + every 30 min): route 'update' (App.work_view_update) reads
  root/update_config.json source via telecom_updater.manifest_from_source; action
  now = save, closing record, Popen [pythonw, -c WORK_VIEW_UPDATE_WAITER, pid,
  telecom_start.pyw] (waits for this pid to end, max 150 s, then runs the
  installed launcher; env without TELECOM_*), then work_view_quit. Check:
  tools/check_update_button.py.
- V243 / 261212.06v (user: 표로 만들기 기본 500줄): BD_MIN_R=500. bdFill sizes the
  grid to max(500, last filled row+2, current rows) so a re-render no longer adds 2
  empty rows each time. Check: check_node_build.py browser part (501 tr).
- V242 / 261212.05v (user: 새 도면 만들면 "임시도면 단계라 작업도면으로 볼 수 없어요"로
  안 열림): an empty drawing has no active_scenario meta and no nodes, so
  scenario_kind() said 'gis'. work_view_picker_reason now calls
  App.work_view_empty_to_field first: no nodes (and not busy) -> set_scenario_kind
  ('before') + save_current_snapshot, so a new drawing opens as 현장반영/작업전.
  A gis drawing with data keeps its reason (text points to the picker's
  「현장반영으로 전환」 button; 「기존 프로그램에서 계속」 button removed);
  work_view_switch gis->before with no before.sqlite3 runs copy_gis_to_field in
  the request (no show_app, returns started False, page opens work view).
  Check: tools/check_new_drawing_field.py.
- V241 / 261212.04v (user: 표로 만들기를 탭 대신 엑셀처럼 칸으로, 오른쪽 칸 왼쪽으로
  당기면 넓어지게): buildPanel input = bdGridHtml() grid of <input data-r data-c>
  (bdGrid rows, min 8x6, row 1 bold = 제목); paste with tab/newline is split by
  bulkCells from the focused cell (A1 paste auto-previews); bdRows() trims empty
  edges and is what node_build gets (same table as before). Enter/arrows move.
  Right panel width = CSS var --side-w on .body grid; #sideGrip (in main, right
  edge) drag sets it (340 .. innerWidth-320), saved in localStorage
  'workSideWidth', dblclick resets. Check: check_node_build.py browser part.
- V240 / 261212.03v (user: 함체마다 있는 엑셀표만 넣으면 작업전도면 자동, 함체이름
  입력, 오류 따로): HTML side tab 「표로 만들기」 (sideTab 'build', LIVE, 작업전 only;
  buildPanel/bindBuild in planning/work_views.py). Route 'node_build' (App.
  work_view_node_build): table -> work_view_build_preview on an in-memory copy, always
  + status (work_view_build_status: log newest first, 끝 미정 list, issues of each
  node's last 표). Op node_build (view before only): work_view_build_run = find node
  by exact name (not open end; >1 or RN/가입자 refused) or add_node; per column
  (header split by work_view_bulk_header): cable with same cable_id at node -> 있음;
  else a cable with that id whose one end is an open-end node -> 이음 (new node is
  placed at that spot, move_cable_end, open node deleted when empty); else spec
  needed -> 새로 = add_cable(node, new open-end node, id, spec, 기설). Open end =
  hamche named 「끝 미정」 with extra_json openEnd:true (scene node open=True, drawn
  as dashed ? circle), placed 250 px from the node, angle away from joined nodes.
  Then rows via work_view_bulk_parse(..., cable_map) + work_view_bulk_apply (V238
  rules). Issues: column errors/warns, conflict/error rows, 코어명 다름 warn. Log
  'work_view_build_log' (last 40) keeps states of nodes/cables/cores/ports/
  core_annotations/splices; node_build_undo = work_view_build_replay(strict:
  current must equal new, node x/y ignored; inserts parents first, updates, deletes
  children first; never _restore_row over an existing node/cable = REPLACE would
  cascade). Mirror to the other file = same replay non-strict. Check:
  tools/check_node_build.py (+ browser part).
- V239 / 261212.02v (user: 바탕화면 아이콘 하나로 켜자마자 HTML): the installed
  launcher never self-updates, so the app does it. planning/desktop_shortcut.py:
  on every launcher start (os.name nt, TELECOM_LAUNCHED=1, after the GUI lock in
  run_desktop) desktop_shortcut_background(app_dir(), sys.executable) writes
  telecom_start.pyw (runs telecom_updater.Launcher(ROOT, report=log).run(),
  log start_output.log, Tk messagebox on errors) + telecom_core.ico into the
  program folder and, via DesktopLinks (IShellLinkW/IPersistFile through
  ctypes; WScript.Shell failed on Korean paths under a non-Korean code page,
  PowerShell kept the folder busy), desktop 「통신코어도면.lnk」 ->
  pythonw.exe "<root>\telecom_start.pyw". desktop_shortcut_plan: first time make
  it; a desktop .lnk whose TargetPath is this folder's 실행.bat is rewritten
  instead (one icon); made before + missing = user removed -> leave
  (data/desktop_shortcut.json); ours with other python -> fix; pointing to a
  start file that no longer exists -> fix; another live folder -> leave. HTML
  header 「🖥 바탕화면 아이콘」 (route desktop_icon, force=True). Start flash
  removed: App.__init__ veils (alpha 0) when _work_view_html_start; unveil in
  hide (after withdraw)/unhide/show, WORK_VIEW_VEIL_LIMIT 30 s fallback;
  CloudLogin hides at once (hide_for_web() before the old after(300)). Check:
  tools/check_desktop_shortcut.py (Windows: real desktop .lnk + real start via
  pythonw telecom_start.pyw, no console anywhere).
- V238 / 261212.01v (user: 함체에 코어ID·내역 일괄로, HTML 기준): node side
  panel 「엑셀표 일괄 입력」 (bulkForm/bindBulk in planning/work_views.py, LIVE
  + node editable). Table: A 코어ID, B 코어명, C.. header 「케이블ID/규격」
  (work_view_bulk_header splits spec; resolve_node_cable finds the cable;
  info headers 회선번호 etc. skipped), rows = 선번. Route 'node_bulk'
  (App.work_view_node_bulk) = preview on an in-memory copy
  (work_view_bulk_preview: rows change/same/conflict/error, per-slot
  before/after, totals) + this node's log; no table = log only. Paste auto
  previews into #bulkModal (blue changed cells, red conflict rows, orange
  error rows). Op node_bulk: work_view_bulk_apply, each row in a nested
  store.action savepoint (error/conflict row unchanged): conflict = slot has a
  real ID different from input; write ID (empty/임시 slots, update_core
  propagates), connect(temporary=True) for 2 선번, then 내역. Group states
  (splices/cores/ports/core_annotations, first old/last new) saved in
  workflow_state key 'work_view_bulk_log' (last 20). Op node_bulk_undo
  (work_view_bulk_undo) refuses if any state's current row != new, else
  restores. Mirror to the other file follows core_paste rule. Check:
  tools/check_node_bulk.py (+ browser part).
- V237 / 261211.01v (user picked 제안 1 「불일치 정리함」): page side tab 'fix'
  (LIVE + D.field.source; count = fieldTotals().u). Route 'field_inbox' =
  App.work_view_field_inbox -> workflow.work_view_field_inbox(before, ref,
  names, shown): every non-같음 end of every facility (work_view_field_compare
  every=True returns {nid: rows}), sorted unchecked first; {items,total,left,
  done,source,log(newest 300),log_total}. Settle buttons reuse ops field_check /
  field_fix (detail/link/manual). Both ops now log to workflow_state
  'work_view_field_log' (FIELD_LOG_LIMIT 2000): {id,time,who,what
  check|uncheck|detail|link|manual,how,items[{node,key,cable,n,name,
  core_before/after,link_before/after,partner_before,marks_before{l,t}}]}.
  who = cloud profile email else '이 PC (USERNAME)' (App.work_view_who).
  op field_undo {id}: work_view_field_undo checks every item still has its
  after value/link (else ValueError, nothing changes), restores values (작업후
  follows when equal), relinks old partners, restores marks, sets undone.
  Dash foot button 「정리함」 opens the tab; d>0 and u==0 shows 「✓ 전도면 확정
  완료」. Jump (fixGo) switches to 작업전, focuses the node, traces the core
  (purple). renderFieldList kept but no longer linked. Check:
  tools/check_field_inbox.py (+browser part via node playwright).
- V236 / 261210.01v (user: 껐다가 바로 다시 켜도 오류 없이): the installed
  launcher still refuses while telecom_app.lock is held, so run_desktop now takes
  telecom_app.lock only briefly: take_gui_lock holds telecom_gui.lock for the
  program's life, then telecom_app.lock is released. A second start passes the
  launcher; if telecom_gui.lock is busy: record data/work_view_open.json has a
  url and GET /api/ping?t= (server thread, no UI) answers -> open that page;
  record {'closing':True} (work_view_quit / auto-quit / CloudLogin.close when not
  approved) -> wait up to GUI_LOCK_WAIT=120 s then start normally; otherwise
  GUI_LOCK_SHORT=15 s then a messagebox. Every busy exit calls
  mark_launch_ready first (no launcher rollback while the other program lives).
  Any GET/POST bumps server.last_request; page_gone counts it (reopened page
  keeps the program). Programs before V236 hold telecom_app.lock (old path kept).
  Checks: check_page_close_exit.py, check_desktop_launch.py (Windows gate now
  expects app lock free, gui lock held, second start rc 0).
- V235 / 261209.03v (user: 작업중에서 철거케이블이 점선인데 작업전이랑 모양이
  같아야): planning/work_views.py cableStyle during branch now returns the
  작업전 style for 철거 (#424242 solid) and 절단 (#d32f2f solid); X marks are
  #111 in every view (철거대기 stays #64748b); label pill is the filled one
  (open only for stage 철거대기); legend 작업중 = 기설 / 철거 × / 절단 ★ / 신설.
  철거 facility dashed ring in 작업중 (rem) left as is (user asked cables only).
  Check: tools/check_during_removal_style.py.
- V234 / 261209.02v (user: 한번 켰다 끄면 "이미 실행 중"): cause = with HTML
  as the main screen Tk is withdrawn; closing the browser left the hidden GUI
  copy alive holding telecom_app.lock, so the installed launcher (cannot be
  updated) raised UpdateError on the next 실행.bat. Fix (app side only):
  WorkViewServer GET /api/live?t=<token> = SSE stream each page keeps open
  (work page LIVE, drawing picker, login page; EventSource). Server counts
  live/ever_live/idle_since; page_gone(grace, never). App pump (every 10th)
  -> work_view_watch_page_gone: hidden + _work_view_main + no dialogs + not
  saving + page_gone(WORK_VIEW_PAGE_GRACE=20, WORK_VIEW_PAGE_NEVER=300) ->
  work_view_quit() once (_work_view_auto_quit). Tk X with page gone ->
  on_close instead of hide. CloudLogin.web_pump closes the hidden login
  window when its page is gone (not approved, not busy). Check:
  tools/check_page_close_exit.py (raw-socket SSE + fake self). A user with an
  already stuck hidden process must end it once (restart / Task Manager).
- V233 / 261209.01v (user: 케이블에서 코어 누르면 경로 표시할 때 깜빡이게): the
  purple trace glow path in draw() (traceSet, 22px) has class 'trace-blink';
  CSS @keyframes traceBlink pulses stroke-opacity .85<->.12 and width 26<->18
  every 1 s (infinite). Covers row-click trace and the 코어 추적 tab (same
  traceSet). draw() rebuilds the path so the animation restarts; that is fine.
  Check: tools/check_work_view_row_trace.py (static marks + browser samples
  computed strokeOpacity over time).
- V232 / 261203.06v (user: EXE가 같이 뜸, HTML에서 도면 고르기): cause = cloud
  CloudController opened 「내 도면」 (Toplevel) at 200 ms, so work_view_hide_app
  kept Tk visible. App._work_view_html_start (AUTO_HTML and start enabled) is
  set first in __init__; then CloudController.projects_id=None (no dialog;
  finish_close skips None timers) and local StartupProjectDialog is skipped.
  auto_open_work_view always starts the server and hides Tk. Server route
  'page' = work_view_page: work view, or planning/drawing_picker.py page when
  work_view_picker_reason() (cloud without current / 임시도면 / scene
  ValueError). GET /?t=..&pick=1 -> 'picker' route. POST drawings
  {refresh} (cloud: CloudController.web_drawings, catalog fetched via jobs,
  cached 30 s; local: data/telecom_core.sqlite3 + data/projects/*.sqlite3 +
  open store, id = resolved path), open_drawing {id} (cloud web_open ->
  open_drawing; local switch_project via after), new_drawing {name}. Page
  polls drawings until current matches, then reloads /. Work page tab
  #tabPick. Copy/rename/delete/import still in Tk. check_drawing_picker.py.
- V231 / 261203.05v (user: 케이블에서 코어를 클릭하면 경로가 나와야 하는데 안
  나옴): not a regression - the HTML cable panel never traced; row click only
  opened the edit box (path only from the 코어 추적 tab). Now in LIVE the row
  click ALSO calls traceRow(c,n) -> api('trace') (existing work_view_trace):
  id = idOf(r) per view; in 작업중 (no stage) r.a with view 'during', else r.b
  with view 'before'. Result kept in rowTrace (seq guarded), sets
  traceSet/traceResult -> purple glow (now 22px, .6) and a 「코어 경로」 box in
  #rowTraceSlot (refreshRowTrace updates ONLY that slot so a half-typed edit
  box is never re-rendered). Steps data-rtc jump to the cable. Cleared by
  경로 끄기, Esc, setView to another view, trace tab 지우기/runTrace. Check:
  tools/check_work_view_row_trace.py (browser part via node playwright, skips
  if missing).

- V230 / 261203.04v (user: 함체 등 고급스럽게; picked 「C 굵은 링 배지형」,
  then "RN·가입자 음영 빼고 함체처럼 깔끔하게"): look-only change in
  planning/work_views.py. Nodes: white halo r+7 + soft shadow, status ring
  (circle_x 7px, others 5px) with the SAME node_visual fill/outline, X 11px; the
  shared #nodeGloss gradient (svg <defs>, outside #world) is used ONLY on 함체
  (circle_x), never on RN/가입자. Name = white card under the symbol (ny=y+41,
  status colour top bar n.border, name_fill/name_ink kept: locked = yellow).
  신설 role badge sits above (y-58); route-end labels moved to y+72. Cable label
  = pill filled with ROLE_C (dashed white outline pill for 철거/절단/철거대기 in
  작업중), lines get a white casing. Keep meaning colours/marks unchanged;
  design changes need before/after previews + user OK before release.
  Check: tools/check_work_view_design.py.

- V229 / 261203.03v (user: 테스트할 도면 하나 만들어 줘): planning/test_drawing.py
  (bundled >=229 after login_view). build_test_drawing(Store, folder, name)
  writes ONLY new files: folder/<name>.sqlite3 (= 현장반영 copy, active
  before) + folder/scenarios/<name>/{gis,before}.sqlite3; refuses an existing
  name. gis = system data written raw (_write_core + splices); before =
  field_slot_copy(gis) then real Store edits (update_core/connect/disconnect in
  field slot mode) so 시스템≠ tags come from the program's own compare. No
  after.sqlite3: the first 작업중 edit makes it (work_view_ensure_after).
  Case/step texts: TEST_DRAWING_CASES / TEST_DRAWING_STEPS (keep check counts in
  sync). App.work_view_test_drawing (route 'test_drawing'): {check:name} ->
  {open}; else saves, builds in app_dir()/data/test_drawings, local -> copies to
  data/projects + app_dir()/scenarios/<name>; then after(50) switch_project
  (cloud = import_external = new server drawing). Refuses while cloud
  jobs.busy/switching. Page: #tabTest in #appTabs -> makeTestDrawing (confirm,
  polls check, location.reload) and showTestGuide() from localStorage
  workview.testguide in the #help overlay. check_test_drawing.py.

- VERSION LABEL RULE (user, 2026-11-21; format changed 2026-11-22): the
  shown version is APP_VERSION_LABEL = "YYMMDD.NNv" (e.g. 261122.08v; before
  V226 it was "YY.MM.DD.NN") (KST date of the release + the number of
  that day starting at 01; next day restarts at 01). Set it in the pyw next to
  APP_UPDATE_NUMBER (= version.json integer). APP_TITLE shows the label, not
  "V<N>"; HTML meta.version = APP_VERSION_LABEL. The integer N still names
  workflow_v<N>.py, the ZIP, tag v<N> and the installed updater's messages
  (launcher is not updated by the ZIP). RELEASE_NOTES heading: "## <label> (V<N>)".
  Before bumping, look at RELEASE_NOTES to find today's last NN.

- V228 / 261203.02v (user: EXE 창이 뜨지 않게, 필요할 때 탭으로): hide =
  withdraw (not iconify), both App (work_view_hide_app) and CloudLogin
  (hide_for_web). App._work_view_main=True after auto-open; WM_DELETE_WINDOW ->
  on_window_close: while main+server alive it only hides again; real quit =
  page 「프로그램 종료」 (#tabQuit -> api quit -> work_view_quit -> after(80)
  on_close, after(4000) shows the window if still alive) or file menu
  「프로그램 종료 (HTML 화면 포함)」 (file menu now has a separator: skip
  separators when reading labels). Server pump every 10th tick calls
  work_view_watch_hidden: a NEW Toplevel child while hidden -> show window.
  Page address record: work_view_open_file() = (_CLOUD_ROOT_HOME or
  app_dir())/data/work_view_open.json {url,pid}, written by auto-open and by
  CloudLogin.start_web, cleared at App start (AUTO_HTML) and on_close.
  run_desktop: telecom_app.lock busy -> work_view_reopen_running() opens that
  URL + mark_launch_ready() instead of the 이미 실행 중 error.

- V227 / 261203.01v (user: 열면 HTML만, 원래 프로그램은 탭으로): after
  auto_open_work_view succeeds, App.work_view_hide_app() ICONIFIES the Tk
  window (taskbar, so it can still be closed; never withdraw) unless a child
  Toplevel is visible (work_view_open_dialogs) -> stays normal. gis stage /
  open failure -> work_view_unhide_app. work_view_show_app clears
  _work_view_hidden. Page: #appTabs row at the top of header.top (LIVE only):
  「작업도면 HTML」(on) | 「기존 프로그램」 -> api show_app (old #showApp button
  kept hidden, same handler). CloudLogin: after start_web succeeds,
  after(300, hide_for_web) iconifies the login window; 「로그인 창 보기」 brings
  it back. Local GUI checks for iconify need a WM: xvfb-run sh -c "openbox &
  ...". Removing Tk still waits for the user's explicit confirmation.

- V226 / 261122.08v (V225 never released alone; shipped here): label format
  YYMMDD.NNv. work_view_linked_mismatch(store) -> {cable#n: variants} for
  spliced paths whose numbers carry different 코어ID/내역 (scene mismatch
  {before,after}); op path_align (view, cable, n, id, detail) writes one
  identity on store.component(slot). work_view_cable_compare(field, ref) ->
  (tags {id: 현장 신규|경로 다름}, missing system cables) in scene field.cables
  / field.missing. Page: stageCheck/renderStageCheck (#stageChk in the stage
  bar): now = after issues + mismatch on slots of this phase, left = earlier
  phases incl. broken cores of earlier-phase removed cables.

- V225 / 26.11.22.08: 시스템 vs 현장 at cable ends. System = workflow
  field_reference(현장반영) with source GIS, else the gis file snapshot
  (App.work_view_field_reference). work_view_field_compare(field, ref[, node])
  -> per node rows {key cable#n, state 같음/내역 다름/연결 다름/연결·내역 다름,
  sys/fld {id,detail,link}, checked, how, tsig, lsig}; without node ->
  {nodes:{id:{d,u}}, slots:{key:{t,c}}}. Records in workflow_state key
  work_view_field_end_checks: '#core'[key] (내역, both ends) + [node][key]
  (연결), each {sig,how,time}; a value change breaks the sig -> 다름 again.
  ops field_check (현장값), field_fix what=detail|link|manual (writes 현장반영,
  then records 시스템값/직접 입력; 작업후 follows when equal). Route 'compare'.
  op temp_confirm: every slot with that 임시 ID -> real ID in both files
  (work_view_temp_confirm, log key work_view_temp_confirmed); asks first
  ({ok:false,confirm}) when the real ID already exists. Scene field
  {source,nodes,slots,temp}. Page: slotTags in core tables, fieldForm in the
  facility panel, map badge 「시스템≠ n」, renderFieldList + tempLog.

- V224 / 26.11.22.07: page-only 차수 단계 보기. #stages bar (stageList from
  D.phase.names up to the last used phase: 「n 중」,「n 후」, then 철거 (최종)).
  stage={i,m:'during'|'after'} or {final:true}; underlying view = during
  (final = after) so edits still go to 후도면. stageRole(c): 기설 always;
  신설 hidden before its phase, '신설' during, '신설완료' after; 철거/절단 '기설'
  before, role during, '철거대기' after, hidden only at final. cablePhase =
  own phase, else earliest core phase, else last phase. idOf uses slotDone
  (core phase first). setView clears stage; [ ] keys step.

- V223 / 26.11.22.06 ONE DRAWING: work_view_apply(view,label,action,light,
  mirror=None). After the view's file (before -> 현장반영, during/after ->
  후도면) commits, mirror(other_store, other_side, result, store) runs in its
  own store.action in the other file; raise workflow.WorkViewSkip when there
  is nothing to change there; a ValueError there only adds a note (the view's
  edit stays). Pairs {(side, history group): (other side, group)} make
  work_view_history undo/redo both files while the other file's next step is
  that group. Shared ops: cable_info, node_info, node_lock, all_lock, delete;
  node_add in 작업전 and cable_add 기설/철거/절단 copy rows (work_view_copy_rows,
  same id, ports/cores); 신설 cable -> 작업후 only; core edit / paste / signal
  follow only when the other slot was equal (work_view_slot_same), so
  코어절체 slots stay separate. Positions and splices stay per view.
  work_view_ensure_after makes after.sqlite3 (prepare_after + save +
  after_identity_copy) on the first non-작업정책 edit aimed at 작업후. The page
  copies edit.before to edit.after while has_after is false.
  USER RULE: 철거 cables stay shown through all phase steps until a final
  철거 step (field removes everything at once at the end).

- V222 / 26.11.22.05: route 'route' (App.work_view_route, read-only like
  work_view_trace) -> cable_route_overview(view store, cable) -> {cable,
  colors, ends[{node,name,arrive,stop,cores[{n,id,detail,state,end}]}],
  summary, count}. JS: route/routeEnd, glow by colors, end labels under the
  facilities (routeLabels at the end of draw()), routePanel in the cable side,
  Esc / view change clears it. LIVE only.

- V221 / 26.11.22.04: op core_signal (view before/after, cable, n, signal
  key '', on, off, exception, error): empty number -> set_empty_core_signal,
  else update_core with the new signal (CableDialog.apply_core rules). When
  the view's drawing is the open one and signal_mix_warning has text and no
  confirm flag, it returns {ok:false, confirm:text}; the page asks and resends
  confirm:true. Scene core rows carry sb/sa; editBox has a signal select.

- V220 / 26.11.22.03: 작업차수 filter in the HTML page (works read-only too):
  #phasebar chips from c.phases (short names) of shown cables; phaseF
  (localStorage workview.phase) dims other cables and facilities not on a
  phase cable; side phaseList + copy (rows whose r.ph has the phase).

- V219 / 26.11.22.02: msel (Set) multi-select in the HTML page: Shift+drag
  band on empty space (LIVE, select tool), Shift+click toggles; dragging a
  member moves the group (nodeDrag.group) -> op nodes_move items[{node,x,y}]
  (light; whole request refused if any locked hamche; during -> layout in one
  write_state). Grid snap: gridOn (localStorage workview.grid), GRID=20,
  snapV() at drop, pattern background, key G.

- V218 / 26.11.22.01: HTML shortcuts match the program: Alt+1/2/3/` tools
  (use e.code Digit1.. so IME/layout don't matter), Esc, Delete, Ctrl+F,
  Ctrl+S (toast), F1/? help overlay, Ctrl+Z/Y -> route 'history'
  (App.work_view_history: view's drawing like work_view_apply, flushes pending
  moves first, returns scene). Bare 1/2/3 switch views; modified keys never do.
  Deleting a facility from 후도면 keeps it in the scene if 현장반영 has it.

- V217 / 26.11.21.03: HTML facility moves without delay. JS moveLocal()
  updates pos (same fallbacks as work_view_positions) and recomputes cable geo
  with a port of parallel_cable_path / cable_path_point / even points (ends in
  sorted-id order like the scene; scene cables carry pi=[index,count]); then
  sendMove() posts node_move light:true on a serial chain (reload waits while
  movesPending). work_view_apply(light=True) returns no scene and schedules
  work_view_flush (1.2 s debounce: one Tk refresh, one save_current_drawing,
  one cloud sync); non-light edits and on_close flush first.

- V216 / 26.11.21.02: Google 로그인 HTML page (planning/login_view.py, bundled
  >=216 after work_server). CloudLogin (cloud/client.py) starts it only when
  namespace AUTO_HTML_ON_START and login_view_enabled(root home data/
  work_view_start.json; App.set_work_view_start also writes the root copy).
  WorkViewServer(direct=('page','status')): direct routes run on the server
  thread, so the status still answers after the login window is destroyed.
  Buttons call the window's own login()/check() (same PKCE, approval, saved
  login). namespace['LOGIN_WEB'] = shared state dict; on approval the window
  stops pumping (actions refused, status kept) and App.auto_open_work_view
  hands the 작업도면 URL via login_page_handoff (page does location.replace;
  new tab after 8 s if not taken) or login_page_message (gis / disabled /
  error). check_login_view.py.

- V215 / 26.11.21.01 (one drawing + view options, step 1): facility
  positions per view. 작업전 = 현장반영 node x,y, 작업후 = 후도면 node x,y,
  작업중 = own layout in common workflow state 'work_view_layout'.during
  {node id:[x,y]} (copied on switch like phases, so written to the LIVE store
  with label '작업정책: 작업중 배치'); unset -> 작업전 position
  (work_view_positions). Scene nodes carry pos{before,during,after}+moved,
  cables geo{view:{d,mid,lab,marks}}; JS applyGeo() at draw(). node_move
  refuses locked hamche; reset:true removes the during placement. Next steps
  agreed with the user: merge 현장반영+후도면 into one drawing (backup first),
  then phase timeline views (작업전 → 1차 중 → 1차 후 = 2차 전 → … → 최종).

- V214 (HTML migration step 6): 작업차수 / 함체 잠금 / 도면 전환 in the
  HTML 작업도면. Phase state is common to 현장반영·후도면 and copied on every
  switch, so ops cable_phase / core_phase / phase_add always write the LIVE
  store (view mapped to scenario_kind) with labels starting '작업정책:' (not
  blocked by the 전도면 edit lock). scene.phase = work_view_phase_info(live)
  {names, cable{id:own phase (this drawing's scope)}, core{core_id:own}};
  phase_add = work_view_phase_add (same dict as PhaseDialog). node_lock /
  all_lock go through work_view_apply(view) (Store.set_node_locked /
  set_all_enclosures_locked); scene.locks {before,after}; node edit[side].locked.
  Route 'switch' (App.work_view_switch): shows the Tk window and runs
  load_scenario(kind) via after(50) so its dialogs appear there; the page
  reloads on focus. JS: phaseRow/bindPhaseRow, editBox #edPhase, newPhase
  (prompt), toggleAllLock (#allLock in tools), switchKind (#switchKind).
  After an awaited edit the side panel re-renders: never read .value from a
  select captured before the await.

- V213 (HTML migration step 5): side panel tabs 확인 필요 / 작업 목록 / 코어
  추적. scene.work = work_view_work_rows(App.work_report()) (id, method,
  result, done, error, excluded, note, route; max 3000). Route trace ->
  App.work_view_trace(view,id): Store.trace_core_paths on the view's store
  (live, or the other saved file copied into :memory:; no 후도면 yet while
  현장반영 is open -> the live store) -> work_view_trace_value (groups/paths
  steps frm,to,cable,n,cable_id,status; issues; complete; cables) + basis
  (trace_basis). JS: sideTab, workPanel/bindWork (filters, copy), tracePanel/
  bindTrace/runTrace, traceSet purple glow in draw().

- V212 (HTML migration step 4: HTML 작업도면 is the main screen, Tk stays as
  sub screen and server host): module global AUTO_HTML_ON_START=False, set
  True only in the pyw's `if __name__ == "__main__"` block (checks/smoke use
  runpy with other run_names, so they never open a browser). App.__init__
  schedules auto_open_work_view (once; skips 임시도면 with a status message;
  errors -> status only, no popup) when work_view_start_enabled()
  (app_dir()/data/work_view_start.json open_on_start, default True). File
  menu checkbutton 「시작할 때 HTML 작업도면 열기」 (work_view_start_var ->
  set_work_view_start). Server route show_app -> work_view_show_app (deiconify,
  lift, brief topmost). HTML: 「기존 화면」 button, quiet reload on window focus
  when not editing. Tk window is NOT iconified (startup dialogs must stay
  visible). Removing Tk waits for the user's explicit confirmation.

- V211 (HTML migration step 3): work_view_edit ops splice_add (Store.connect,
  temporary flag; both cables must touch the node and the numbers exist),
  splice_del (Store.disconnect, False -> ValueError), splice_range
  (Store.full_splice start/end -> 'N개 직결 · 건너뜀 ...'), core_paste (lines
  [[id,detail],...] from start, max 1000, per-line ValueError collected inside
  the outer action via nested savepoints; none saved -> ValueError).
  work_view_splices(store) -> scene.splices {before,after}{node:[c1,n1,c2,n2,
  id]}. JS spliceForm/bindSplice in the node panel, pasteForm/bindPaste in the
  cable panel (side select from editSides).

- V210 (HTML migration step 2: cable/facility editing in the 작업도면 page):
  App.work_view_apply(view,label,action) is the single write path (view
  before -> 현장반영, during/after -> 후도면; live store saved, other file backed
  up once + type(store)(path); store.action(label) so undo works; sqlite
  errors -> ValueError). work_view_edit(payload op=cable_info|cable_add|
  node_add|node_move|node_info|delete) uses resize_cable, set_cable_status
  (auto NEW id rules), cable_id UPDATE, set_cable_lot_no, add_cable, add_node
  (+ set_node_status 신설 outside 작업전), update_node_pos (min 40),
  set_node_details/set_node_status, delete = same SQL as App.delete_selected.
  Route 'edit' on WorkViewServer. Scene: cables/nodes carry edit={before,
  after} raw values (rows from work_view_data 'rows'); meta.statuses/sizes
  (STATUS_VALUES, CABLE_SIZE_CHOICES). JS: floating #tools (select/move, +함체
  +RN +가입자 via prompt, +케이블 two clicks -> renderNewCable), infoForm/
  bindInfo per cable/node with confirm() for shrink/delete, edit(op,...) ->
  api('edit'). check_work_views.test_cable_and_facility_edits.

- V209 (user: move the whole app to HTML step by step; keep the Tk program
  and HTML usable together until the user confirms, then remove Tk): first
  editable step. planning/work_server.py (bundled after work_views, # BEGIN
  TELECOM WORK SERVER): WorkViewServer(routes) = ThreadingHTTPServer on
  127.0.0.1:0, random token (page: ?t=, API: X-Telecom-Token header), Host
  must be 127.0.0.1/localhost:<port>, OPTIONS 405, body <= 64 KiB. Routes run
  on the Tk thread: run_ui() queues, App pumps every 60 ms (self.after).
  ValueError -> {ok:false,error}. App.work_view_server_start/open_work_view
  (opens server.url()), work_view_live_scene, work_view_edit_core(view
  before|after, cable, n, id, detail): uses Store.update_core with the old
  status1/status2/signal. The open drawing is edited live then
  save_current_drawing(silent); the other scenario file is backed up once
  per session (scenario_folder()/backup/<kind>_before_html_edit_*) and
  edited through type(store)(path) (history kept in that file), then cloud
  sync. on_close closes the server. Template: LIVE mode (meta.live/token),
  rows clickable -> editBox (작업전 / 작업후 inputs per editSides), Enter saves
  and moves to the next number, 「새로 고침」 refetches /api/scene. Cables carry
  in_before/in_after. check_work_views.py covers server + edits.

- V208 (user: one work drawing holding 기설/철거/신설 with 작업전/작업중/작업후
  views instead of three drawings; each core slot keeps a separate 작업전 and
  작업후 assignment so renumbering an existing cable is 코어절체, not an error;
  apply the existing core rules; HTML; separate version): planning/
  work_views.py (bundled after html_view, # BEGIN TELECOM WORK VIEWS).
  작업전 = before.sqlite3 (현장반영), 작업후 = after.sqlite3 (후도면), joined
  by cable id / core number (after is a copy of before so ids match). The
  open drawing is used live; the other saved file is copied into a
  Store(':memory:') via sqlite backup (never written). work_view_role(b,a)
  (절단 > 철거 > deleted-in-after=철거 > only-in-after/신설=신설 > 기설),
  work_view_state(role,b,a) (유지/코어절체/해제/신규배정/신설/철거/절단),
  work_view_data(before,after,work) rows n,b,bd,a,ad,s,m(method from work
  rows),db/rb (before completion_report), da/ra (after), eb/ea
  (error_core_summary slots), ph. work_view_issues: per view only (중복 within
  one cable + existing 오류코어) plus 'broken' = IDs on 철거/절단 cables found
  on no 작업후-visible cable. No 후도면 yet: 작업후 uses the 현장반영
  assignment (has_after False). 임시도면 is refused. App.work_view_stores/
  work_view_scene (parallel_cable_path over the union so 철거 and 신설 run
  side by side)/work_view_text/open_work_view -> app_dir()/print/
  도면_작업도면_전중후.html. Entry: header 「작업도면 전·중·후」
  (work_view_button), file menu and tool catalog id work_view.
  check_work_views.py. check_html_view now compares meta version with
  APP_TITLE instead of '207'.

- V207 (user: move screens to HTML step by step; first a read-only HTML view
  of the real drawing using the approved main-screen mockup, logic stays in
  Python): planning/html_view.py (bundled last, # BEGIN TELECOM HTML VIEW)
  html_view_cores(store,work,report) (core rows + method from work rows'
  source_slots/current_slots + done/reason from completion_report by_slot),
  html_view_dashboard(store,work) (work_core_list_report + drawing progress
  + error_core_summary), html_view_document(scene,meta) (one offline HTML,
  JSON in <script type=application/json> with < > & escaped; template has no
  external URLs). App.html_view_scene() mirrors drawing_svg() geometry
  (parallel_cable_path, cable_size_color, star/x marks, label/hamche layouts,
  node_visual, badges) as data; App.open_html_view() writes
  app_dir()/print/도면_HTML화면.html and webbrowser.open. Entry points: header
  button 「HTML 화면」 (html_view_button), file menu and drawing tool catalog
  id html_view. Read-only: never writes the drawing. check_html_view.py.
  Mockup: /mnt/project-files/previews/html-시안/ (project files, not repo).

- V206 (user: work phase 차수 on cables and cores; cable phase marks all its
  cores, single cores can differ, a core's phase shows along its whole path):
  reuses state(store)['phases'] (PhaseDialog data). planning/work_phase.py:
  set_cable_phase(store,cable_ids,name|'') keeps one phase per cable per
  scenario (cable refs with scope=active_scenario); set_core_phase(store,ids,
  name|'') puts IDs in phase['cores'] and in excluded_cores of other phases
  whose cable-derived set contains them ('' clears own + exclusions so the
  cable phase applies again). phase_names (workflow baseline) now returns a
  core's explicit phases first (core beats cable), else cable-derived ones.
  cable_phase_tags(store) (cached by total_changes) = cable's own phase +
  phases of its cores; App.cable_label_layout appends [1차·2차]
  (work_phase_short strips 작업). Cable right-click cascade 「작업차수 (케이블
  전체 코어)」 -> App.apply_context_phase; CableDialog edit panel button
  「작업차수 지정…」 (row 14, side panel so the tree height is unchanged) and
  status_menu entry 0 -> build_phase_menu (selected cores / whole cable /
  PhaseDialog). Blank-ID slots get no phase (by design of phase_id_set).
  check_work_phase.py.

- V205 (user picked draft A: cables sharing the same two enclosures were
  bowed quadratic curves with staggered labels): app parallel_cable_path(x1,
  y1,x2,y2,index,count,scale) is the single geometry source. count==1 keeps
  the old 3-point straight form (6 coords, smooth). count>=2 gives straight
  parallel polylines spaced PARALLEL_CABLE_GAP=26*scale; when |offset| >
  PARALLEL_CABLE_END=18*scale the ends taper into the node (4 points,
  taper 65*scale). Canvas lines use smooth=cable_path_smooth(path) (Tk
  smoothing would bend the parallel run). Marks use cable_path_even_points /
  removal_mark_path_points; SVG uses cable_path_svg; highlight core labels
  use cable_path_point on canvas coords (no longer require 6 coords).
  cable_label_layout: outer cables (first/last) put the label outside the
  bundle along the perpendicular; inner ones on their own line at staggered
  t (.35-.65). core_layout_map.py / after_routes.py keep their own curves.
  check_parallel_cables.py.

- V204 (user: 신설 cables should not turn yellow for missing LOT/ID; cable
  dialog 상태/규격 as two vertical columns of click buttons): app
  cable_missing_fields() returns () when cable['status']=='신설' (rows without
  status are still checked). CableDialog uses cable_choice_columns(): tk.Button
  toggles (takefocus=0, selected = CHOICE_ON blue) for STATUS_VALUES (left) and
  CABLE_SIZE_CHOICES + 기타 (right; 기타 entry = other_size_var -> size_var).
  refresh_lock_state disables these buttons when locked (set_controls_locked
  only handles ttk). Create dialog 800x560 (vertical columns). Edit dialog
  keeps 1240x840 and uses compact=True (same buttons, 상태 2 per row, 규격 4
  per row) so the core table keeps its height: the first V204 push with
  vertical columns in the edit dialog failed check_signal_batch on Windows
  (tree too short, bbox empty).
  check_cable_choice_buttons.py (UI part runs on win32 or TELECOM_CHECK_UI=1).

- V203 (user: click two cables and see the cores both carry, with each
  cable's number): planning/cable_common_cores.py cable_common_cores(store,
  a,b) (read-only) matches non-empty core IDs (strip+casefold, 임시-N only
  with the same N) and returns one row per number pair (a_number/b_number +
  details). App.click: Ctrl+click on a cable in select mode calls
  open_common_cores(); it only acts when exactly two cables are selected
  (A = the other one, B = the one just clicked) and reuses one
  CommonCoresDialog (show(a,b), A·B 바꾸기, 목록 복사 Excel). Cable right-click
  menu with two cables adds 「두 케이블 겹치는 코어 보기…」. Plain click overview
  (V199) is unchanged. check_cable_common_cores.py.

- V202 (user: dashboard 35 vs 작업필요코어(전체) 40/49): dashboard work mode
  now uses completion.work_core_list_report(store,app.work_report()) = the
  exact CoreCheckDialog 'work' rows (all). Disposition-excluded rows and,
  outside 후도면, rows whose completion entry is not required (OFF etc.) go
  to 연결검사 제외; 후도면 uses each work row's complete flag. The work list
  count line adds 「구분없음(-) N」 when rows are neither 절단절체 nor 코어절체.
  The store-only work_core_report (V200) stays but no longer drives the UI;
  the reference window line was removed. check_work_core_status.py.

- V201 (user: clicking 「N코어 도착」 should list which cores arrived):
  cable_route_overview ends[i]['cores'] (number of the clicked cable, core_id,
  detail, signal, state 도착/미접속, end = net.title of the arriving slot via
  _overview_end_title). End labels carry tag cable_overview_end; App.click
  on it opens OverviewEndCoresDialog (read-only, 목록 복사) and keeps the
  overview; double_click there does nothing. check_cable_route_overview.py.

- V200 (user: the drawing's 도면현황 should become 작업코어현황 = all cores
  connected to 절단/철거 cables and 철거 함체/RN): completion.work_core_report(
  store,kind) picks slots on 절단/철거 cables, on cables touching a 철거 node,
  and 철거 RN ports, and dedupes their completion_report by_slot entries
  (required -> total/done, else excluded). App dashboard defaults to
  dashboard_mode 'work' (refresh_work_core_metrics); header button
  toggle_dashboard_mode / set_dashboard_mode('drawing') restores the old
  필수 코어 view. GUI checks that assert the old rate (completion,
  core_trace, disconnected, desktop_design, field_slots,
  existing_field_basis) set
  app.dashboard_mode='drawing'. Reference window adds one 작업코어 line.
  Run check_work_core_status.py.

- V199 (user: clicking a cable should show where all its cores go; picking
  one core in the cable window keeps the one-core path; only show how many
  cores arrive at each end): planning/cable_route_overview.py
  cable_route_overview(store,cable_id) (read-only, field_slot_audit): each
  used slot of the cable + same real/임시 ID pieces; counts per node from
  comp['ends'] (arrive) and comp['free'] (미접속, exempt non-OFF skipped).
  App.show_cable_overview on a plain select-mode cable click (owner
  'cable_overview', state _cable_overview, recomputed in
  refresh_connection_highlight on data change); node/empty/modifier clicks
  call clear_cable_overview; start_highlight_blink resets it. End labels are
  drawn as core_path_port items, no per-core cable labels. Run
  check_cable_route_overview.py.

- V198 (user: 코어내역 복사 should write the core's overall signal, ON if
  the same core is ON elsewhere): completion.core_copy_signal_label(store,row)
  reads core_id_overview counts for the row's ID (임시 too): any ON -> ON,
  one entered signal -> it, else the row's own. Used by copy_details in both
  CableDialog and _LegacyCableDialog. Copy output only, nothing saved. Run
  check_copy_overall_signal.py.

- V197 (user choice after V196 under-counted: 절단 cable ON core is complete
  only when both ends are spliced at the enclosure or are 끝단):
  after_cut_terminal_notes: for a finished after entry, each retired slot
  with its own signal ON (not OFF/exempt) on a 절단 cable whose end is
  neither spliced (stored links) nor cable_terminal(net.degree) → note
  「CABLE N번(절단): NODE에서 미접속」 (cause unconnected). The V193 end
  facility rule stays for pieces not joined to the route (V195). A core
  moved fully off the cut cable needs that old slot set OFF. 철거 cables
  only get the end facility rule. check_cut_terminal_route.py updated.

- V196 (user: 임시코어134 connected by hand at 1744W562 still showed 3
  colors, 미배정코어 3, 배정필요 2, 연결대기 2): temporary_auto_changed now
  also takes 임시 IDs from splices events (a hand connect joins the rest),
  and after_auto_groups keeps 임시 ends on 절단 cables (철거 cables/
  facilities still never). Policy key temporary_auto_join_v194 reruns the
  open-time join once. Run check_temporary_split_incomplete.py.
- V195 (user: after V193 many ON cores on 절단 cable 54303403 (5,6,7,10,12)
  turned 미완료코어): after_cut_terminal_notes now skips a retired slot that
  is in the saved-splice component (stored_net.links) of the finished
  route's active_slots, and retired slots whose own signal is not ON. Only a
  separate dangling cut piece triggers the note. check_cut_terminal_route.py
  test_cut_piece_spliced_to_route (끝단-marked enclosures).

- V194 (user: 후도면 3062483833 62/111/10번 in three colors, W643#2
  「배정필요 2 · 연결대기 2개」 after deleting 111번 in the cable and assigning
  it again): exclude_deleted_core_from_auto marks the deleted slot and its
  splice partners autoSameNumberExcluded; after_auto_exclusions relaxes them
  only via history (lost after reopen/import/100 groups). Now
  set_auto_splice_exclusions(deleted=True) also records the new keys in
  extra_json 「autoSameNumberDeleted」 (explicit exclude removes the mark,
  marks ⊆ excluded). after_reassign_exclusion_keys/after_reassign_release
  (after_autoconnect.py): giving an empty number an ID releases its own key
  and its free same-ID partners at its cable ends that carry the deleted
  mark; locked facilities untouched. Used by Store.update_core (old ID empty,
  after only) and IncrementalCoreAllocator.exclusion_changes. Its node
  snapshot check now sorts expected rows like plan_snapshot. Legacy drawings
  without the mark need one manual 「자동연결 보류 확인」. Run
  check_reassign_rejoin.py.

- V193 (user: 후도면 54447717(절단) 9번 · 9220085 not assigned yet but
  「9 · 연결완료」 and 118/118): Network(active_only) drops cut cables, so the
  live remainder of the ID could be a complete route that no longer reaches
  the MDF. completion.after_cut_terminal_notes: for a complete, non-exception
  after entry, every retired (절단/철거) cable slot of the ID (not OFF/exempt,
  not in active_slots) whose cable end is a sub or terminal_marked node,
  unspliced there, and not among the live route ends → note 「... 새 경로
  미접속」 (cause unconnected), entry incomplete, route_by_slot notes
  replaced. Plain degree-1 enclosures are not end facilities here. Run
  check_cut_terminal_route.py.

- V192 (user: copy only the selected rows' numbers, no 방향 name, pasted as
  1,2,3,4): node_pair_numbers_text(rows); NodePairSummaryDialog tree is
  selectmode extended, 「선택 행 숫자 복사 (1,2,3)」 and Ctrl+C = copy_numbers
  (one line per row). Note: Excel may read e.g. 1,234 as a number.

- V191 (user on V190 V2: name each direction once, one line per direction,
  and use the enclosure on that side instead of the cable ID): labels =
  store.opposite_name (duplicates get (N번선)); node_pair_grid per_row 0
  (default) = no split; the dialog's 「한 줄 개수」 spinbox is gone.
  check_node_pair_summary.py updated.

- V190 (user: 함체 코어내역 V2 like their Excel capture - connected cable
  pairs as two lines, 6 numbers per line, easy copy into Excel): module
  functions node_pair_groups(store,node) (splices at the node grouped by
  cable pair in node_cables order, PORT first for rn/sub; label = cable ID
  or opposite name), node_pair_grid(groups,per_row,swapped,sort_bottom)
  (top line sorted unless sort_bottom; blank line between blocks) and
  node_pair_tsv. NodePairSummaryDialog is view only (swap/sort are dialog
  state, nothing saved). Buttons: NodeDialog 「함체 코어내역 V2」 and
  NodeSummaryDialog 「V2 보기 (두 줄 쌍)」. Run check_node_pair_summary.py.

- V189 (user: 함체 직결 only part of the numbers, e.g. 1~30 or 6~30):
  NodeDialog 「번호 범위 직결」 (full_splice_range → ask_splice_range →
  SpliceRangeDialog start/end + 「빈 번호도 임시코어로 직결」). Store.
  range_splice_plan(node,left,right,start,end,include_empty) returns
  (targets, skipped): skips numbers spliced at this node (이미 직결됨 /
  다른 번호와 연결), cancel/broken (해지·끊김), empty if not included.
  Store.full_splice gained start/end/include_empty (same 'full_splice'
  run_bulk method, one undo step). Different real IDs stay connect()
  errors. Run check_range_splice.py.

- V188 (user: in the 여러 케이블 비교 panel, NEW3 16번 is used by another core
  (3060512707) and they want this core on 16 like the other cables):
  IncrementalCoreAllocator.release_other_preview/release_other empty one
  gray 사용 중 number (reason 기존 접속 사용 중 or 기존 코어ID·내역·신호·상태
  사용 중) on a cable where this core has no saved number yet: blank
  PLAN_FIELDS, delete splices touching it (one undo step, backup
  before_core_release_*). Refused: cable already in existing, drawing/node
  lock, fixed/reserved, already empty. unassign shares _clear_slot.
  ManualAllocationActions.offer_release (choose_slot, after offer_unassign)
  asks yes/no; yes drafts the number (orange), no = inspection only. Checks
  that click used numbers with a global askyesno=True must patch it False.
  Run check_release_other_number.py.

- V187 (user: NEW1 81번 looks split because only part of the route is drawn;
  wants it not counted as an error but still checked if one side is wrong):
  planning/offmap_links.py (bundled last). Marks live in workflow_state
  project['offmap_links'] (a/na/b/nb/core_id/memo; write_state = one undo
  step), after drawings only. offmap_evaluate re-checks every pass (same
  non-empty ID, live cable at the marked node, not OFF/error/cut, not
  spliced there; both spliced = unused). completion_report attaches ok
  marks as virtual Network.links (net and stored_net) and adds
  「도면 밖 연결 불일치」 (cause 'offmap') to problem marks;
  Store.cable_core_warning_summary does the same with its own adjacency.
  No splice rows are written. CableDialog button, 코어 도구 「도면 밖 연결
  목록」, dashed map hint. Run check_offmap_links.py.

- V186 (user: 임시코어46 ON on two cables but 확인필요 on NEW8/8 still showed
  「같은 코어ID 경로가 2개로 끊어짐 / 끝단 조건 미충족」): V182 auto join needed
  ON on both ends. temporary_auto_pairs now requires the 임시 ID to be ON
  somewhere (temporary_live_ids); each end only must not be OFF/error/
  exception or marked 끊김/오류/해지/예외. Policy key bumped to
  temporary_auto_join_v186 so saved drawings join once more on open. Run
  check_temporary_split_incomplete.py.

- V185 (V183/V184 Windows gate check_field_work_endpoints failed):
  cable_core_warning_summary must never call core_completion_brief (it calls
  completed_temporary_slots → cable_core_warning_summary → RecursionError).
  The cut-cable count reads completion['by_slot'] directly (required, not
  complete, not off, not a completed 임시 slot).

- V184 (user: wants to press 자동배정 core by core; their order is the
  priority; they pick enclosures where cores may turn; elsewhere keep the
  same number): planning/core_auto_assign.py, bundled before
  manual_allocation. MapCoreAllocationPanel gets 「자동배정」 and 「틀어도 되는
  함체」 (CoreAutoAssignActions mixin). Allowed enclosures are per drawing in
  after_plan['turn_nodes'] (turn_nodes/save_turn_nodes, one undo step).
  core_auto_route: clicked active cables, else the confirmed route, else
  AfterRoutePlanner.recommend; cut/removed cables never take part.
  core_auto_numbers is a chain DP: fewest turns at not-allowed enclosures,
  then fewest turns, then low numbers; existing and user-drafted numbers are
  fixed. A forced turn asks yes/no first. The plan becomes the normal orange
  draft and saves only through apply()/ManualAllocationReview. Branches and
  loops are refused; RN ports stay manual. Run check_core_auto_assign.py.

- V183 (user chose: also show 미완료코어 on 절단/철거 cables in 후도면, e.g.
  NEW10 drawn there as 절단): cable_core_warning_summary adds, for after
  drawings, every slot of a CUT_CABLE_STATUSES cable whose
  core_completion_brief is 미완료 (not error_slots/exempt) to incomplete, skips
  the end_indices filter for those cables, and adds matching
  _incomplete_entries for the double-click list. Completion rate unchanged.
  V181's after_cut_cable_note (switch to 신설) was removed.
  check_completion test_cut_core3 now expects index 3 in incomplete_indices.
  Run check_after_cut_cable_note.py.

- V182 (user: same 임시코어 ID still shown as separate colored pieces and
  미배정코어 after V180; must link by itself): 임시 IDs are now an exception
  to the field "never auto-splice" rule (user request 2026-11-02).
  temporary_auto_pairs (field_same_id_join.py) = field_same_id_pairs with
  respect_exclusions=True limited to equal 임시 IDs. Store.action end calls
  temporary_auto_changed (IDs from this group's cores/ports/cables events;
  skips labels in TEMPORARY_AUTO_SKIP and while _temporary_auto_running).
  temporary_auto_activate runs with after_auto_activate (open, scenario
  switch, initialize): once per drawing (meta temporary_auto_join_v181,
  survives undo), backup, one undo step 「같은 임시코어 자동 이어 연결」.
  Checks that need split 임시 pieces set store._temporary_auto_running=True
  while building them. Run check_temporary_split_incomplete.py.
- V181 (user: a cable newly drawn in 후도면 (NEW10, 36C) shows [미완료코어]
  rows in its window but no 미완료/미배정 badge on the map): its status was
  절단. In after drawings Network(active_only) drops 절단/철거 cables, so an
  ID that also lives on active cables keeps only active_slots and the cut
  cable gets no badge (intended display limit, V103). completion.
  after_cut_cable_note(store,cable_key) explains this and says to switch to
  신설; CableDialog.refresh_completion_reason appends it for 미완료/연결 오류.
  Counting rules unchanged. Run check_after_cut_cable_note.py.

- V180 (user: 임시코어 assigned on every cable still counted 미완료코어 N):
  cause = the 임시 pieces have no splice at the meeting enclosures (구간 1..4).
  field audit components carry temp_ids; pieces of one 임시 ID (no real ID)
  get temporary_split_note (no 'split' cause, stays 미완료 not 오류). After
  completion_report appends the same note when after_temporary_join_pairs
  finds a join. same_id_join_mode = field | after; field_same_id_pairs joins
  single-임시 pieces in field drawings and uses after_auto_pairs with
  temporary_ids in after drawings (only 임시 pairs; global after auto-join
  still ignores 임시). used is per (enclosure, number) and joins are
  union-found so a chain of pieces joins in one pass without loops.
  Right-click, 한꺼번에 잇기, connection hint and offer_same_id_join work in
  both modes. Double-clicking a 미배정/미완료코어 badge (tag incomplete_badge)
  opens IncompleteCoresDialog for that cable. Run
  check_temporary_split_incomplete.py.

- V179 (user: a real core 1231444 renamed to 임시코어123 ended up with a
  different auto 임시 number; typing 임시코어N must use exactly N):
  normalize_core_id_input accepts 임시코어N / 임시 코어 N / 임시N / 임시-N
  (rn_identity_value too). apply_core_identity_changes no longer refuses a
  real → 임시- rename in non-field drawings; update_core (real_to_temp)
  renames the connected component carrying the old real ID to the typed
  임시 ID (another real ID in the component is still refused). Field
  drawings keep per-number edits. Store.temporary_identity_conflicts lists a
  typed 임시 ID already on numbers outside the edited route;
  confirm_temporary_identity asks once (identity tab apply, route review,
  NodeSummary core edit). Never call next_temp_core_id for a typed ID. Run
  check_temporary_typed_id.py.

- V178 (user: a 확인필요-signal 임시코어 passes one enclosure and stops; other
  enclosures must not count its free end as NOT OK; hide NOT OK 0 badges):
  completion.temporary_signal_unconfirmed(row) = 임시- ID, signal not ON, not
  예외. FieldSurvey.report skips such free slots in its 미조사 pending list and
  field_slot_enrich never re-adds them as missing, so field_local_summary
  (badge), field_local_slots (cable panes) and the survey window agree. Real
  IDs and ON 임시 cores still report NOT OK. node_badge_rows shows NOT OK only
  when not_ok>0. Run check_temporary_not_ok.py.

- V177 (user: already-drawn same-ID pieces shown in several colors — are
  they bundled automatically? No → whole-drawing join): 코어·검사 도구
  「같은 코어ID 한꺼번에 잇기」 → open_same_id_join → SameIdJoinDialog
  (field_same_id_join.py). field_same_id_join_rows lists every
  field_same_id_pairs meeting (respect_exclusions=False); rows blocked by an
  explicit disconnect are listed but not pre-selected; blocked reasons in the
  lower list. Apply: stale revision guard, askyesno, backup, one undo group
  「같은 코어ID 한꺼번에 잇기」. Still never automatic. Run
  check_field_same_id_join.py.

- V176 (user: in a field drawing an orange new-cable piece and the purple
  1차 route carry the same real core ID 3061838318 but stayed two routes
  (신호 미입력 / ON) and 오류코어): cause = no splice at the meeting enclosure
  (split cause). planning/field_same_id_join.py: field_same_id_pairs (field
  audit free ends, real IDs only, exactly 2 ends on different cables, no
  ON/OFF clash, locks, after_auto_exclusions unless explicit) →
  field_same_id_join_apply (field_slot_connect, inside caller's action).
  The store never rewires on its own (field policy, check_core_trace);
  offer_same_id_join asks after 케이블 창 적용 (apply_identity_changes) and
  FieldRouteIdentityDialog; node right-click 「같은 코어ID 끝 이어 연결」
  (App.join_same_id_ends). core_connection_highlight marks those boundaries
  same_id=True (kind unchanged) or appends the block reason.
  field_route_identity_preview allows an existing same-ID piece only when it
  meets the route at a free end (field_route_meets). Run
  check_field_same_id_join.py.

- V175 (user: 도면에서 코어배정 on a core marked 예외 완료 only warned
  '예외 완료 처리된 코어입니다…' with no way forward): ManualCoreAllocator.load
  raises ExceptionCompleteCore (ValueError, carries core_id/store/app).
  open_allowing_excluded (cable window, map, RN) asks once 「예외를 해제하고
  바로 배정할까요?」; yes → release_exception_core (Store.set_cores_exception
  False for that ID, one undo step, app.refresh) → parent
  after_exception_release() hook (CableDialog reloads) → retry; an excluded
  core after release still gets the V146 question. No → nothing changes.
  Run check_exception_release_allocation.py.

- V174 (user: 임시코어78 assigned via 도면에서 코어배정 still showed as
  separate 구간 pieces with 연결 후보 boxes): after_auto_groups/
  after_auto_pairs take temporary_ids; only named 임시- IDs become join
  candidates (cut/removed cables never). IncrementalCoreAllocator.preview
  passes its own 임시 ID and touches every slot of it, so free same-ID ends
  at a facility join, including pieces saved earlier; a save with no new
  number is allowed when it adds a join. A temporary join may meet at most
  one real ID. Global after auto-join still ignores 임시 IDs. Run
  check_temporary_allocation_join.py.

- V173 (user: the popup after 「선택번호배정 저장」 should be a short
  저장하시겠습니까? 네/아니오; Enter or Space = 네): ManualAllocationReview
  (manual_allocation.py, used by the cable-window and map allocation apply)
  is now a small dialog: 네 (yes_button, focused) / 아니오 (no_button) and a
  「자세히 ▾」 toggle that shows the old review_text on demand. <Return>,
  <KP_Enter>, <space> on the dialog and every button call confirm (so Space
  never answers 아니오); Esc = 아니오. result/confirm()/destroy() unchanged
  for the allocation checks. Run check_save_confirm.py.

- V172 (user: a 임시코어 path split by a rebuilt middle cable must show both
  pieces, like equal real IDs): same_temporary_components (field_slots.py,
  index cached in the audit as temp_by_id) adds every audit route carrying a
  임시- ID found on the clicked routes. core_connection_highlight and
  field_core_trace use it (real IDs then expand one level from all those
  routes). Display only; no splice is added. Run
  check_temporary_split_route.py and check_connection_highlight.py.

- V171 (user: press a cable near an enclosure and drag that end onto another
  facility): App.click on a cable (select mode, no Ctrl/Shift) calls
  begin_cable_end_drag (nearest end to the press point); drag_cable_end draws
  an orange dashed canvas line tagged cable_end_drag after 8px; drop →
  end_cable_end_drag → target node → finish_cable_end_move (same V170
  confirm + Store.move_cable_end). Empty drop cancels; no movement = plain
  click. set_mode clears the drag. Run check_cable_end_move.py.

- V170 (user: re-attach a cable to another enclosure without losing its core
  내역): cable right-click cascade 「케이블 끝 옮기기 (코어내역 유지)」 (one entry
  per end, App._cable_end_menu) → App.start_cable_end_move sets
  cable_end_move=(cable, old node, store, generation); the next node click in
  App.click calls finish_cable_end_move (askyesno with splice/core counts).
  set_mode clears cable_end_move (Esc). Store.cable_end_move_preview/
  move_cable_end (one "케이블 끝 옮기기 (코어내역 유지)" undo group) delete only
  splices of that cable at the old node and UPDATE n1id/n2id; cores rows are
  untouched; lock triggers still refuse locked enclosures. Run
  check_cable_end_move.py.

- V169 (user: clicking any row in 코어확인/작업목록, e.g. 예외코어, must blink
  its path on the drawing): CoreCheckDialog binds <ButtonRelease-1> on a row
  to click_route (forget_route_choice + queue_route), and the category
  combobox forgets the route choice before reload. The _route_choice guard
  now only stops programmatic reselects from taking the map. Run
  check_core_exception_lists.py (Windows UI part loops every category).

- V168 (user: 함체 코어내역 signal column = one value per core; ON but not
  connected = yellow row): node_summary_rows uses core_signal_summary_label
  (connection_highlight.py) over core_id_overview of every ID in the row
  (empty numbers use their own signal): ON / OFF / 확인필요 / 섞임 (ON / OFF).
  Rows with summary ON and a 배정필요 state get tag core_issue (#fff176, same
  as V167 cable window). Run check_signal_mix.py and check_node_summary.py.

- V167 (user: a core that is both 미완료 and 오류 must count once, as 오류;
  let me mark partly-drawn cores as 예외 with signal ON kept; yellow rows in
  the cable window for 오류/미완료): field mode skips comp['error'] paths in
  incomplete entries, cable incomplete counts and field_incomplete_entries;
  legacy mode skips slots of marked/after same-ID/invalid errors.
  Store.error_core_slots (cached), set_cores_exception (one "예외코어 지정
  변경" undo group; adds/removes the 예외코어 label per core ID, keeps other
  labels, memo, signal, splices), core_id_slots. ConnectionListDialog button
  「예외로 빼기 (신호 유지)」 (mark_exception, askyesno), CoreCheckDialog
  「예외로 빼기」/「예외 해제」. core_analysis "exception" now reflects the
  saved 예외코어 status so the 예외코어 category lists them. CableDialog
  core_tag → 'core_issue' (#fff176 background) for 오류/미완료, never for
  예외; status_annotation shows [오류코어] instead of [미완료코어] for error
  slots. Run check_core_exception_lists.py.

- V166 (user: help with 신호 섞임 and keep OFF on empty numbers):
  route legend rows of a mixed segment carry cable_signals; short labels get
  " ON"/" OFF" (not 미입력) and route_cable_signal_fills colors the canvas
  label box. CoreCheckDialog category 신호섞임 uses signal_mixed_cores (IDs
  with 2+ entered kinds; 미입력 neutral). signal_mix_warning + app
  confirm_signal_mix ask (askyesno) before cable-editor single/batch and
  node right-click signal edits that would mix a connected path (same ID
  follows in plain non-after drawings, temp IDs follow). Store
  set_empty_core_signal writes only the signal of an empty number (no temp
  ID, no splice deletion); set_cores_signal uses it; lists show it via
  core_row_signal_text/core_signal_tag. 미입력 counts are never shown in
  signal text. Run check_signal_mix.py and check_signal_batch.py.

- V165 (user: ON 1 + 미입력 7 must read as ON, not 섞임): route_signal_state
  treats unknown (blank/확인필요) as neutral. One entered kind → that state plus
  " · 미입력 N"; 섞임 only when two entered kinds differ (e.g. ON and OFF).
  Run check_route_legend.py.

- V164 (user: mark cables I have fully checked with my own border colour,
  gray/red/blue, togglable in 보기설정): cables.extra_json checkMark in
  CABLE_CHECK_MARKS (gray/red/blue); cable_check_mark() reads it,
  Store.set_cables_check_mark (one "케이블 확인 표시" undo group, '' clears).
  Cable right-click menu cascade 「확인 표시 (테두리색)」. Canvas rim tag
  cable_check_mark is drawn under (wider than) the yellow cable_missing_info
  rim; SVG too. Display option cable_check_mark (default on). The enclosure
  lock UPDATE trigger on cables compares extra_json with $.checkMark removed,
  so marking works on locked cables while LOT etc. stay locked. Run
  check_cable_check_mark.py (unit + Windows UI).

- V163 (user: changing core signals one by one in the cable editor is slow):
  the 코어 상태·신호 tree is selectmode=extended. remember_status_cell skips its
  own selection_set on Shift/Ctrl+Button-1 so Treeview range/toggle works;
  Ctrl+A selects all. apply_core with several rows calls
  Store.set_cores_signal (one "코어 신호 일괄수정" undo group, each number via
  update_core so V161 temporary path propagation still applies; empty or
  same-signal numbers skipped, refused numbers reported). Single-row actions
  (copy, swap, move, delete, trace) use the first selected row. Run
  check_signal_batch.py (unit + Windows UI).

- V162 (user: the 코어 경로 안내 popup must say whether the clicked core has a
  signal, has none, or is not entered yet): compact_route_display adds
  signal/signal_text/signal_color to each segment legend row via
  route_signal_state (connection_highlight.py) from the saved slot signals
  (blank/확인필요 = 신호 미입력; different signals = 신호 섞임 with counts).
  render_route_legend shows it as a colored Label in grid column 2 (name moved
  to column 3). Read-only. Run check_route_legend.py (unit + Windows UI).

- V161 (user: ID, name AND signal of a connected 임시코어 must follow from any
  one edit, without the route sheet): signal edits on a temporary slot also
  write the signal to temporary_route_targets (propagate_temporary_signal in
  field_slots.py) from update_core (field + after drawings),
  set_core_signal(slot) and field_signal_at_node. Real IDs and unconnected
  same-ID slots stay. Tests that need per-slot conflicting temporary signals
  must seed with field_slot_write, not update_core.

- V160 (user: renaming a connected 임시코어 at one end changed only that
  segment): update_core normalizes 임시코어N input to 임시-N. In field-slot
  drawings an ID/name edit of a temporary slot also writes ID/name (blank name
  keeps old) to every slot of store.component() that still holds a 임시- ID
  (temporary_route_targets/propagate_temporary_identity in field_slots.py);
  real IDs, statuses, signals and unconnected same-ID slots stay. Locked nodes
  on the path refuse the edit. Plain drawings: temp→real also covers spliced
  temporary slots with other temp IDs. Run check_temporary_route_rename.py.

- V159 (user: cable editor 신호 dropdown raised 'str' has no 'bindtags'):
  the global <Map> handler in install_monitor_dialogs receives Tcl-only
  windows (ttk Combobox popdown) as a plain name string. Ignore any
  event.widget that is not a tk.Misc before touching bindtags/Toplevel.
  check_combobox_dropdown.py posts a readonly Combobox under the monitor.

- V158 ships unpublished V156/V157: the highlight gate died printing Korean
  to the non-UTF-8 Windows console. Keep check PASS/::error:: output ASCII.

- V156 (user: on a shared 11·19번 cable you can't tell which core continues
  where): overlap_junctions() in connection_highlight.py turns each saved
  splice at an end enclosure of an overlap cable into one line
  "far쪽 N번 → far쪽 M번" (cable name added only for parallel cables; RN
  ports by label). Read-only, no inferred pairs; free ends stay boundaries.
  Model key 'junctions' (main + reference_slot_highlight); canvas tag
  core_path_junction, item_to_node opens the enclosure. Run
  check_connection_highlight.py (unit + Windows UI) and full release gates.

- V155 ships the unreleased V154 facility details (V154 failed its gate and
  was never published). Canvas drop with a drag_anchor but no B1-Motion
  (pending_drag is None) is a plain click: clear the anchor and return without
  grid snapping or a 시설 이동 history row. Real drags still snap and record once.
  check_facility_display.py asserts click nonmutation plus one drag + undo.

- V154 facility labels default to name/symbol only. Selection reveals saved
  hamche spec/ID or RN rnSpec/ID/computer number; missing fields say 미입력.
  No inferred ports/specs or internal UUIDs. Independent compact_v154 preference
  migration resets only facility always-show flags; explicit Apply persists them.
  Main/reference selection expands and raises mapped facility items, last click
  first; SVG remains preference-driven. Keep badges, drafts and data intact.
  Run check_facility_display.py, cable display and full Windows release gates.

- V153 supersedes V152 legacy preference retention: absent compact_v153 policy
  in display_options resets only cable_id/cable_lot on read (no disk write).
  Explicit settings Apply saves the policy so subsequent choices persist.
  Selected cable geometry is raised before facilities, selected labels last;
  the latest clicked selected cable wins. Never reorder parallel curve geometry
  or mutate drawing/history. Main/reference share rendering. Run the extended
  check_cable_display.py and full Windows publication/launcher verification.

- V152 cable ID/LOT display defaults are false; explicit saved preferences remain.
  Only canvas selection expands label details, not SVG/print or saved options.
  Missing cleaned ID or blank/null LOT has a steady yellow outer rim; keep
  normal status strokes, new-cable dashes, hit targets and route blinking.
  The independent cable_missing_info preference applies to canvas/reference/SVG.
  Reads/selection never mutate drawing/history. Run check_cable_display.py and
  the full Windows release and installed-launcher download verification.

- V151 renames user-facing GIS stage labels to 임시도면; retain gis keys,
  snapshot paths and source=GIS compatibility. survey_status.py owns manual
  field-only hamche/RN 조사완료 metadata in node extra_json. Never infer from
  topology, survey rows or completion. Preserve locks, stale guards, backups,
  atomic undo and drafts. Canvas/SVG badges have their own persistent display
  preference; hiding cannot clear status. Run check_survey_status.py and full
  Windows publication/installed-launcher verification.

- V150 (user: switching must feel like a browser link): show() copies the
  visible page's exact wm geometry (no V139 max-size growth), runs pause()
  state work first, deiconifies + paints the new page (page.update()) and only
  then withdraws the old page. close() shows the preceding page in place
  before destroying the active one. navigation_quiet() sets DWM
  DWMWA_TRANSITIONS_FORCEDISABLED on mapped pages (Windows only). Pages are
  transient to the App (never to a page of the history; '' for independent
  reference groups or a withdrawn App). check_window_close.py asserts the new
  page maps with the old page's geometry and Back keeps it.

- V149 (user report: closing looked like two windows): close_window never
  re-shows hidden pages; askyesno/askyesnocancel are scoped during the close
  and reveal a hidden page in place only when it asks its own question.
  navigation_link withdraws a not-yet-mapped new page (_navigation_held) so
  it appears only when show() puts it in the current page's place; the
  navigation_register wrapper deiconifies held pages that do not join a
  history (skip/transaction/prompt). Deferred registration returns 'deferred'.
  check_window_close.py asserts no simultaneous editor+diagram map and no
  editor flash on X.

- V148 (user request): the window-manager X and Ctrl+W (WM_DELETE_WINDOW)
  of any navigation page call WindowNavigation.close_window: every page in
  that history closes (Tk children before parents), Back/Alt+Left stays the
  only way to the previous page. add() saves each page's own protocol in
  _navigation_window_close and runs it per page (hidden pages are shown first).
  navigation_unsaved() probes pending_edits/header_changed/RN drafts/allocation
  drafts; if any, one askyesno('창 닫기') default No; No keeps all pages, Yes
  answers the pages' own discard questions (askyesno True, askyesnocancel
  False, scoped to this history). A page that cancels stops the close.
  page.destroy()/in-page close buttons still return to the previous page.
  Run check_window_close.py plus navigation/allocation gates.

- V147 unassign: IncrementalCoreAllocator.unassign(slot) clears PLAN_FIELDS of
  one saved (existing) number of the open core and deletes only splices touching
  it, inside store.action('코어 배정취소') with a backup and snapshot checks.
  Refused for the source slot, unsaved numbers, drawing lock and locked
  owner/splice nodes. UI: ManualAllocationActions.offer_unassign (click on a
  dark-blue cell in sheet/matrix, or right-click in the matrix) asks askyesno,
  keeps columns and still-valid drafts after reload. Gate:
  tools/check_unassign_allocation.py.
  Route legend name height now uses route_legend_lines (measured char-wrap
  with tkfont) instead of len//chars, which cut wide Korean names.

- V146 excluded-core allocation: ManualCoreAllocator.load raises
  ExcludedAllocationCore (a ValueError, .reason = completion excluded_reason)
  instead of a hard block when the core is not an after target. Callers open
  windows through open_allowing_excluded(parent,title,factory), which asks
  askyesno once and retries with allow_excluded=True. route_context() adds a
  one-off entry for that core only inside the allocator (also used by apply's
  route decision), so completion counts / AfterRoutePlanner entries are
  unchanged. Gate: tools/check_excluded_allocation.py.

- V145 close cleanup: App.on_close stops the map highlight, destroys open
  Toplevels before the root (their <Destroy> cleanups still find the canvas),
  then cancel_pending_jobs(root) cancels every after/after_idle job.
  report_callback_exception logs but does not pop up stale_widget_error()
  (any TclError while _app_closing, or "invalid command name" for a widget
  that no longer exists / an after-script). Real errors still show a box.
  Gate: tools/check_close_cleanup.py.

- V144 route legend core ID (readonly Entry) and core name (disabled Text,
  char-wrapped with enough height to show it all) are selectable: click focuses,
  drag selects, Ctrl+C/<<Copy>> copies the selection, right-click copies the
  selection or whole value. Use route_legend_text(view) to read legend text.

- V143 route legend rows show only a steady color swatch, core ID and the full
  core name (legend name_text, wrapped, never cut) plus a red fault note. No
  cable/segment list and no swatch blinking (cables still blink). Supersedes
  the V133/V134 legend detail text; model cable_text stays for callers.

- V142 (user request): allocation core cells use allocation_cell_kind() +
  ALLOCATION_CELL_COLORS in the matrix, single-cable sheet and ledger tags:
  empty/selectable sky blue #bae6fd, used gray #d1d5db, empty-but-blocked white
  with muted text, existing solid blue, draft solid orange (white text). Matrix
  cells carry a 'cell:<kind>' tag. Keep these distinct from header state colors.

- V141 (user request): never show internal cable keys ("C"+hex) as a cable
  name. cable_display_id(cable) (after_plan.py) returns the entered cable_id or
  「케이블ID 없음」; used by plan_number_label, the allocation cable_title/map
  labels, after-plan map labels and after_routes lists/maps. after_plan
  cable_label keeps its explicit [id] suffix. Run check_allocation_matrix.py.

- V140 (user request) colors each 「여러 케이블 비교」 column header by
  allocation state via allocation_column_state(): saved (blue band, 「배정 N번」),
  draft (orange, 「배정안 N번 (저장 전)」), unassigned (red, 「미배정」); RN port
  columns use the port label. A summary line (matrix_summary, 「배정 x / 미배정 y」
  plus unassigned column numbers) sits above the headers (HEADER_H 126). Map
  labels use the same text and unassigned compared cables blink red
  (ALLOCATION_STATE_COLORS). Order start is a thick blue outline, not a fill.
  Display only; no allocation or write rules changed. Run check_allocation_matrix.py.

- V139 extends V138 navigation to pages whose parent is the main App: they
  join one app-level history (app._navigation_main) so only one detail page is
  visible, at the previous page position (size = max of previous and own size)
  and transient to the App. Nested pages still join their parent's history,
  which is now that same shared history. Excluded: _stage_independent windows
  (reference drawings keep their own history), transactional confirmation/
  progress dialogs and simpledialog prompts (they stay over the asking page).
  A hidden page re-shown by deiconify() becomes the current history page.
  Windows opened in one event cycle keep creation order (newest current);
  closing the current page shows the previous one at its clamped position.
  Run check_main_navigation.py, check_window_navigation.py and the full gates.

- V138 detail navigation keeps one visible live editor per history; opening
  a nested editing/viewing page preserves its parent drafts and geometry.
  Back/Forward and Alt+Left/Right navigate retained widgets without saving.
  Destroy removes dead history entries and returns to a retained valid page;
  closing a parent with hidden descendants requires confirmation. Do not
  resurrect windows across Store/generation changes or app shutdown. Preserve
  transaction confirmation/progress dialogs and their existing modal lifecycle.
  Allocation navigation suspends main-map routing while the source editor is
  shown and revalidates the draft when returning. Keep independent top-level
  drawing/reference windows. Run check_window_navigation.py, existing window/
  draft/allocation gates and the full Windows publication/launcher verification.

- V137 uses a modeless allocation Toplevel at the source editor position/size;
  no panel is packed into the main drawing. Return restores the selected core
  and editor at the moved allocation position. Cable/RN/incomplete-list entry
  points retain drafts, grabs and source-change cleanup. Multiple cable/RN
  columns show vertical physical capacity, fixed headers, filters, used/locked
  and common-free indications. Order is display-only facility adjacency from
  a chosen start, with fork/disconnected groups and matching map ordinals.
  Removal/reset cannot delete saved ends; only removed unsaved choices vanish.
  Preserve reviewed incremental writes, actual completion and grouped undo.
  Ctrl+W closes only the focused popup via its WM_DELETE_WINDOW protocol,
  on key release before Entry/Text bindings; honor modal grabs and cancellation.
  Run check_allocation_matrix.py and the full Windows publication/launcher gates.

- V136 IncompleteCoresDialog (ConnectionListDialog incomplete mode) has a
  「도면에서 코어배정」 button that opens MapCoreAllocationPanel with the list as
  the editor (withdraw on open, reload/reselect on return). Source order: chosen
  「이동할 위치」 member, entry slot, other member slots; first one the allocator
  accepts. After-drawing only; reuse an open panel for the same source and ask
  before replacing another draft. Test with check_incomplete_allocation.py.

- V135 drops the 「배정」 prefix from the RN port route label: show only
  "RN이름 · 포트" (user request). Keep everything else from V134.

- V134 route views also mark the RN internal port where a traced core is
  assigned: compact_route_display returns port_labels {node_id: text/color/ports}
  from saved PORT slots only (never inferred splitter links), drawn at the RN
  with tag core_path_port (item_to_node -> RN) and listed in the legend as
  "RN이름 포트". Read-only; test with check_route_legend.py.

- V133 CoreCheckDialog single-click traces the selected row on the main map
  (owner=dialog, after_idle, real slot for ID-less temporary rows); double-click
  still opens TraceDialog. A list reload must not reclaim the map from another
  owner; close/clear stops only its own highlight. Map/reference route labels
  show only cable core numbers (model short_labels); core IDs, cables/numbers,
  faults and overlaps go to the fixed top-right legend whose swatches blink with
  the cable timer. Keep model labels (full text) for existing callers and
  highlight_core_labels unchanged. Test with check_route_legend.py.

- V132 main-map incremental allocation uses RNIncrementalCoreAllocator to expose
  physical RN internal ports as both saved source and empty destination. RN map
  clicks show labelled IN/MP/SP/P capacity; the RN identity editor has an after-only
  allocation button, rejects unsaved drafts and resumes safely on return.
  Preserve legacy whole-route allocation. Reuse reviewed/sealed incremental
  previews, unique compatible free local splices, locks/fixed/used capacity,
  selected-only exclusion handling, backups, atomic rollback and grouped undo.
  Port writes must validate all port metadata/labels and unselected rows as well
  as cable rows. Never overwrite an occupied port or invent internal splitter
  connections. Test RN SP5 -> cable 5 -> other RN IN, cable-origin port allocation,
  partial/reopen/history, read-only previews, stale/tamper/failure and native
  map clicks/review cancel/apply/editor return with check_rn_allocation.py.
  Finish the full Windows publication and installed-launcher download gates.

- V131 valid_endpoint_pair accepts two real RN internal-port endpoints at
  distinct facility IDs, including SP5 -> cable 5 -> IN. Apply consistently in
  Network.inspect and legacy cable/work diagnostics; field physical audit already
  accepts this. Preserve actual-splice, distinct-facility, ID, branch and signal
  checks. RN-to-RN is not an exemption for missing or conflicting connections.

- V131 RN identity-table selection traces its saved physical PORT slot through
  the existing core_connection_highlight/main-canvas renderer. Same-ID islands
  remain separate context groups; never trace unsaved text or infer splices.
  Preserve identity drafts on selection, external refresh and undo. Only the
  current highlight owner may refresh/clear; cancel idle jobs on destruction,
  blank selection, missing ports and generation changes. Keep timer blinking
  and number labels identical to cable selection. Test native clicks, actual
  timer states, disconnect/undo, competing owners and cleanup.
- After-only RN assignment badges are hidden once the IN-labelled port has one
  valid local cable splice. Other unused ports must not keep that badge alive.
  This is display-only: retain raw assignment needs, cable/port diagnostics,
  completion, duplicate-ID warnings, existing topology and all other stages.
  Duplicate/invalid IN splices cannot qualify. Run check_rn_path.py and the full
  Windows release suite and installed-launcher download gate.

- V130 supersedes V129 legacy RN real-ID replacement refusal and mandatory ID
  for name entry. The explicit RN editor may change its local port ID/name in
  GIS, old/new field and after drawings, including name-only preassignment.
  Preserve blank-cell keep semantics, other slot values, existing splices,
  locks, stale checks, backups and atomic undo. Never propagate a local rename.
  Double-click selects the corresponding ID/name entry. Run existing RN editor
  tests with real-ID replacement and name-only edits in every stage and actual
  Windows successive save/reopen/history, plus the full release workflow.

- V129 planning/rn_identity.py adds RN-local port ID/name drafts, available even
  without cables. Save explicitly, preserve blank cells, stable physical indices
  through sorting/paste (including blank row offsets), signals, existing splices,
  other slots and snapshots. Retain existing after-only unique-ID auto joining;
  GIS/field save never joins or propagates. Reject stale revision/generation,
  locked drawings and legacy conflicting real-ID replacement. Back up and save
  the batch atomically with one undo group; failed save keeps all input. Reuse
  the modeless editor without dropping drafts and confirm closing dirty input.
  Run check_rn_identity.py native button/paste/compact/save/cancel/history and
  end-to-end preassignment gates, then the full Windows release workflow.

- V128 explicitly allows RN cable endpoints only when rn_terminal_v128 is set
  by the user through 말단으로 처리 in NodeDialog or NodePropertiesDialog.
  This supersedes V59 for opt-in RNs; dormant legacy terminal flags remain inert.
  terminal_marked/cable_terminal drive completion, trace, needs and field scope.
  Keep all existing port/splice data and real identity/signal diagnostics; an
  endpoint flag cannot connect/disconnect slots or automatically join marked RNs.
  Untoggle, undo, reopen and per-drawing scenario boundaries must be preserved.
  Run check_rn_terminal.py with real Windows checkbox/properties/cancel/history
  checks, the existing locks/RN and auto-join gates, and the full release workflow.

- V127 adds an explicit cable-sheet connected-route identity review in field slot
  mode. Existing local 수정하기 and all other slot APIs remain local. Follow valid
  saved splices including RN ports, never equal IDs or GIS links. Apply only edited
  ID/name columns; preserve per-slot signal/status, numbering, topology and source
  snapshots. Refuse conflicting real identities, disconnected duplicate new IDs,
  inconsistent multirow requests, invalid/duplicate splices and remote locks.
  Review every location, revalidate scope/revision/generation and sheet drafts,
  back up and commit atomically with annotation/temporary-phase transport and one
  undo group. Cancel/failure preserves inputs including cable header drafts.
  Canonical helpers/UI live in planning/field_slots.py; run
  check_field_route_identity.py including native review/cancel/compact apply,
  then full Windows publication and installed-launcher download verification.

- V126 신설 cables use long dashes (- - -), never dots. Windows Tk maps a
  two-value dash to PS_DOT unless dash[0] > 4*line width, so always compute the
  dash from the drawn width (new_cable_dash in the app, layout_line_dash in
  planning/core_layout.py), including selection glow and blink width changes
  in apply_highlight_visuals. SVG uses "16 8". Other dashed guides (leaders,
  box selection) are unchanged. Display only; no drawing data changes. Run
  check_new_cable_dash.py plus the full release verification.

- V125 My Drawings has a named, default-No deletion confirmation. Deletion covers
  one entire owned drawing (all stages), never another account or an individual
  stage. Keep source payloads on the server with deleted_at tombstones; list/load
  hide them, save rejects them before idempotent acknowledgement, and catalog
  propagates tombstones to other PCs. Delete uses the save advisory lock and CAS;
  retries are idempotent, including never-uploaded local IDs. Existing list/save
  clients keep their protocol and cannot recreate a deleted ID.
  Client archives current/cached SQLite snapshots and pending uploads before
  removing only its index entry. Keep original local files, close the active
  drawing into an empty selection state, guard live editors and busy operations,
  and recover interrupted index/outbox transitions. Never silently re-upload
  tombstones as conflict copies. Run check_drawing_delete.py including native
  buttons/screenshot, the cloud/copy gates, transactional synthetic SQL permission
  tests, and full Windows publication. Server upgrade is additive, applies no
  real drawing deletions, and preserves existing Google/approval/owner checks.

- V124 drawing-mode facility number boxes and their display leaders never
  blink. A cable-to-cable pair uses blue for equal numbers, red for unequal
  numbers on both sides. Classify per local pair, never by core ID or a remote
  partner. RN port names and unpaired numbers stay blue. Selection/target rims
  are separate and cannot replace the number colors. Only physical cable
  strokes use the V123 timer. Keep selection and editing intact.
  Box direction headings name the cable's opposite endpoint facility; RN
  internal connections say RN internal port. Resolve from actual endpoint IDs,
  including reversed cable orientation, and update on facility renames. Retain
  physical cable IDs for hit testing, sorting, editing and cable labels.
  Hide a number box when at most one physical cable meets its facility and no
  valid local splice exists. Keep every facility symbol, cable, underlying slot,
  diagnostic and saved offset. Actual RN internal-port splices always remain
  visible; an RN type or unused port alone is insufficient. Multi-cable unpaired
  ledgers remain visible. Live disconnect/undo must hide/restore the box without
  losing its position or changing drawing data. Run the native stationary-box,
  cable-pulse and RN visibility gates plus the complete release verification.

- V123 groups every facility's splice and unpaired cable sections in one movable
  drawing box. Its display leader starts at the exact facility anchor; do not
  attach splice-box leaders to nearby cable points or invent physical edges.
  Header/background drag changes only local per-drawing *.core-layout.json
  offsets relative to the facility, retaining all other boxes, source geometry,
  splices, drafts and history. Preserve positions through sorting, live edits,
  preview, undo and reopen; reset positions is a display-only action.
- Open the whole-core drawing fitted to the settled full canvas with the edit
  pane collapsed, including very spread-out drawings below the old 8% limit.
  A number click opens editing and marks the clicked facility. Pulse actual
  cable strokes/numbers orange for same-ID context, purple for the selected
  physical component, and teal for an edit target. Shared cables alternate
  applicable colors and restore base styles between 330-ms pulses. Never join
  disconnected matching IDs or repaint the entire scene on a timer tick.
  Stop timers on clear/Escape, failed search, invalidated drawing and close;
  keep main/reference highlights independent. Run the real native drag, persisted
  reopen, first-open fit, observed pulse colors and cleanup gates in
  check_core_layout_map.py plus the full existing release/launcher verification.

- V122 opens the live whole-core layout in drawing mode by default. Canonical
  planning/core_layout_map.py paints facility symbols, saved cable geometry and
  selectable actual splice pairs using one uniform coordinate transform. Keep
  facility positions intact; annotation placement cannot invent physical edges.
  Reference-cable ascending/descending order is a presentation operation only;
  reorder paired endpoints together, include disconnected groups and mark any
  multiple reference numbers rather than picking an arbitrary branch identity.
  Preserve the modeless live Store watcher, world viewport, selection, pending
  input and reviewed preview/apply/undo safeguards. The separate view and its
  collapsible edit area must work on another monitor. Run check_core_layout_map.py
  and the existing core-layout Windows gate, inspect native screenshots and
  complete the full automatic release/installed-launcher verification.

- V121 reference cable details include the main cable dialog's upper-right
  completion/signal panel. Use core_completion_brief, core_id_signal_summary
  and core_completion_locations with the pinned reference Store and selected
  physical slot. Same-ID signal totals span only that saved stage, including
  disconnected positions; physical route highlighting remains slot-based.
  Keep the panel and its readonly reason button visible on narrow windows;
  selection, sorting and Ctrl+F update it without touching main edits or another
  reference stage. Empty selection clears old values. Run the native Windows
  check_reference_core_status.py gate and full automatic release verification.

- Treat a missing and zero-byte snapshot WAL as the same watch token. SQLite
  read-only opening can create the latter without a data change; do not close
  reference details on first read. Nonempty WAL and checkpoint changes still
  invalidate the saved snapshot normally.
- V120 reference detail row selection, local Ctrl+F and show-on-drawing trace the
  selected physical slots in their pinned reference Store. reference_slot_highlight
  follows valid Network splice edges, preserving neutral and mismatched-ID transit;
  clicked slots never expand via disconnected matching IDs. Whole-ID drawing
  search explicitly starts every matching slot. Never infer or persist identities.
- Reference detail core IDs are prominent in the visible column order, with full
  identity in the selection summary and main temporary-ID aliases searchable.
  Preserve actual raw ID values for projection and copying. Highlight labels show
  core IDs plus physical numbers through the main canvas label/halo renderer.
- Reference blink timers/labels are viewer-local and owned by the latest active
  detail or search. Closing/deselecting an older owner cannot clear a newer route.
  Clear timers on Escape, missing search, snapshot replacement and window close;
  retain table focus and independent main/other-stage viewports. Run real mouse
  and keyboard regression check_reference_core_trace.py and full Windows release.

- V119 supersedes V118's single automatic previous-stage window: explicit GIS,
  field and after viewers can coexist, pinned to their chosen saved stage across
  main-stage changes. Never launch another App or share editable Store/dialogs.
  Keep independent viewports/search/details and read-only private snapshots;
  close descendant details before replacing their Store or switching projects.
- Stage identity is visible on all drawing/detail windows: GIS blue, field green,
  after orange, leading title prefix plus a stage/role band (편집 중 / 참고용).
  Keep status/signal colors intact. Position memory is partitioned by stage and
  role and remains constrained to the current owner's monitor for new details;
  independent drawing windows may remember their selected monitor. Preserve
  legacy settings and synthetic negative-coordinate/native-owner checks.
- Main and reference drawing dashboards belong at the canvas upper-left,
  including after a map-allocation panel closes. Reference drawings occupy the
  full canvas without a permanent lower ledger; modeless facility/cable details
  open by double-click and support local search, physical-route lookup and copy.
  Scope reference keyboard events so save/undo/delete never reach main editing.
- V119 changes ship through the already authorized automatic update channel,
  without a separate downloadable desktop package. Run the multi-window native
  Windows gate, inspect its synthetic screenshots and finish the full workflow
  and exact release/manifest/installed-launcher verification before reporting it.

- User preference (2026-09-19): requested changes ship through automatic updates
  only. Do not prepare or deliver a separate installer/downloadable desktop ZIP
  unless the user explicitly asks for a file. Existing authorized public release
  payload, GitHub publication and Windows validation continue as usual.
- V118 planning/reference_drawing.py owns the singleton modeless reference
  window: before -> saved GIS, after -> saved field, GIS -> explanatory empty
  view. Never switch the working drawing or fall back to another stage merely
  to display a reference. Read source SQLite in mode=ro, clone privately before
  Store migrations, then set query_only. Keep main/snapshot/history unchanged.
  Share only App.render_drawing_canvas and label painting, not App.refresh or
  live editable detail dialogs. Scope reference save/undo/find/Escape shortcuts.
  Preserve other modal grabs, unsaved drafts and the reused window's monitor
  position. New windows retain V105 owner-monitor centering. Watch current store
  identity, phase and source stamp; clear unavailable/old-project data. Optional
  selection following uses exact persistent node/cable IDs and defaults off.
  Cancel watchers and close/remove temporary copies on exit. Run the real
  Windows check_reference_drawing.py navigation/editability/source-isolation
  gate, inspect its synthetic screenshot, and finish the full release workflow.

- V117 current-stage removal lives in planning/stage_delete.py. Only remove the
  active stage and its snapshot, then restore the saved previous stage verbatim
  (after -> before -> gis -> empty gis). Preserve unrelated stage snapshots.
  Review exact working/snapshot state and generation; refuse missing/corrupt
  predecessors, current locks, busy saves/sync and open data editors. Back up
  working plus snapshots before mutation and roll back failures. Local dedicated
  stage undo restores unsaved work/history and the removed snapshot only while
  the post-deletion state is unchanged, including across restart. Do not merge
  deleted-stage workflow state into the previous drawing or bypass input drafts.
  Run check_stage_delete.py including real Windows buttons/cancel/restore and
  cloud-bundle membership; preserve the V48 three-file release contract.

This repository is the user's Windows telecom app and its automatic release pipeline.
The user requested that requested app changes include GitHub publication, so users do
not have to upload release files themselves. Follow the current conversation's scope
and authorization when delivering changes. Do not send messages to other people.
On 2026-09-14 the user explicitly approved publishing V77 source and updater files
to the public repository POOH5182/telecom-core-updates and said to continue doing so
for future requested app changes ("응 앞으로도 해줘"). This includes the existing
Windows verification and automatic-release workflow. Keep publication scoped to
application source, tests and updater packages; customer drawings and credentials
remain excluded.
On 2026-09-15, in direct response to publishing V78 source and updater files to
that same public repository, the user reaffirmed: "응 앞으로도 똑같이 올려줘
나한테 동의 더이상 안받아도돼". This is standing authorization for the source,
tests and release payload of V78 and subsequent user-requested versions at
POOH5182/telecom-core-updates. Do not ask the user to reapprove this same scope.
After V87 publication was blocked by automatic approval review, the assistant
explicitly asked to publish V87 source and update files to the existing public
repository POOH5182/telecom-core-updates. The user replied on 2026-09-15:
"응 쭉 게시해줘 나한테 승인 이제 안받아도돼". This reaffirms ongoing public
publication of requested app changes through the existing main release workflow.
On 2026-09-16, after the assistant explicitly asked to publish V96 source, tests
and updater files to this public repository and run Windows verification and
automatic release, the user replied: "응 배포해 나한테 안물어봐도돼". Continue
that authorized scope for requested program updates without asking again.

- Run `python tools/materialize_release.py` after downloading this repository to
  reconstruct `app/`. The complete source is transported in `release_payload/` as
  small base64 chunks of the same verified ZIP delivered to users.
  This transport is not encryption.
- Application source is in generated `app/`. Keep `version.json`, the imported workflow module,
  and the displayed version consistent. Bump the integer version for each changed app.
- Preserve `TELECOM_APP_HOME`, the launcher's instance locks and readiness notification.
- V48-installed launchers accept exactly three release files: `telecom_core_app.pyw`,
  `workflow_v<version>.py`, and `version.json`. Keep launcher_min at 1 only if compatible.
- `tools/telecom_updater.py` is the installed launcher's compatibility reference; changes
  here do not update a user's installed launcher. Never silently require a new launcher.
- Never commit customer drawings, SQLite data, project settings, credentials or backups.
- After editing, run `python tools/build_release.py --prepare` to update the payload.
  Do not re-materialize before preparing or local source edits will be replaced.
- Update `RELEASE_NOTES.md`, validate affected behavior, and commit the complete release
  source atomically. On `main`, the workflow validates and publishes the release.
- Verify the workflow's terminal result, both uploaded assets, and the latest manifest
  before claiming publication. Do not overwrite already published version contents.
- No personal access token is needed: the Actions workflow uses its scoped GITHUB_TOKEN.
- V50 cloud source lives in `cloud/client.py` and is bundled into the workflow module
  by `build_release.py --prepare`. Do not edit the appended copy independently.
- Keep the verified Google identity, server-side approval and owner checks in
  `cloud/schema.sql`. Admin emails belong only in the private database whitelist.
  Never commit OAuth secrets, privileged Supabase keys, tokens or account caches.
- Sync uses revision comparison, persistent outbox operation IDs and conflict copies.
  Always preserve unsent local edits before applying a remote drawing, including
  after restart. Bundles include working, before/after snapshots and undo history.
- `cloud-login` runs the Windows gates without publishing. Validate callback setup
  and the first real Google login before claiming end-to-end login works.
- The fixed client URL is
  `https://github.com/POOH5182/telecom-core-updates/releases/latest/download/latest.json`.
- V52 planning source lives in `planning/after_plan.py`, bundled before the cloud
  client. Regenerate both with `build_release.py --prepare`. Planning state belongs
  in `workflow_state.project.after_plan` for scenario/cloud/undo preservation.
- Renumbering is an explicit, stale-guarded, backed-up permutation. Preserve core
  annotations, RN ports, splice identities and survey/exception slot references.
  The history label `케이블 코어순서 교환` suppresses identity-annotation transport.
  Run `tools/check_after_plan.py` including its Windows UI gate before publishing.
- V53 identity-sheet blank cells preserve existing values in both the clipboard
  editor and Store.apply_core_identity_changes. Explicit deletion stays separate.
  Retain empty row offsets and never turn a missing ID into splice deletion.
- History checkpoint restores use the existing 100-group undo/redo journal with
  a revision guard, pre-restore backup and one all-or-nothing transaction. Do not
  create a new edit branch for cursor movement. Run tools/check_edit_history.py.
- V58 field investigation source lives in planning/field_survey.py, bundled before
  the after planner. GIS uses gis.sqlite3; before.sqlite3 remains the field baseline
  for after planning. Bundle/import/export all three snapshots plus working.sqlite3.
  Comparing observations never rewires. Preserve unknown rows, local splice scope,
  real-ID conflict refusal, fingerprint invalidation, atomic undo and pre-apply backup.
  Run tools/check_field_survey.py including its Windows stage/click gate.
- V59 RN endpoints require a real internal-port splice. The legacy RN terminal
  flag never ends a dangling cable. Field checks exclude terminal enclosures and
  include RN cable/internal-port observations. Run tools/check_locks_rn.py.
- Cable-wide automatic locks derive from both enclosure endpoints. A single locked
  enclosure still protects its splices, core identities and numbering. Preserve
  read-only selection/copy and migrate the named SQLite lock triggers on open.
- V60 field Excel A1 pastes merge cable columns and preserve unmentioned rows.
  Comparison stays read-only. The explicit save action adds only compatible new
  connections or missing metadata; differences stay pending for manual correction.
  Preserve manual issue flags, backups, per-row conflict rollback and grouped undo.
  Run tools/check_field_sheet.py including its Windows cell/clipboard gate.
- V60 directional route review and Ctrl+F sources are planning/connection_routes.py
  and planning/navigation.py, bundled before field_survey. Follow actual slot splices,
  separate common facilities/cables from shared cores, and never mutate on preview.
  Search uses user-facing IDs and preserves all disconnected core components.
  Run tools/check_routes_find.py including its Windows keyboard/navigation gate.
- V61 completion source lives in planning/completion.py and is bundled before
  connection_routes. Use completion_report for drawing, incomplete-list, field
  eligibility and phase connection counts. Count each core ID once; an ID-less
  signal/expected-cancellation slot is its own incomplete target. Before excludes
  exception/broken and temporary without ON; after excludes cancelled and temporary
  without ON. After expected cancellation is required. Apply exclusions first.
- Shared annotation/signal edits repaint existing cable, enclosure, summary and
  all-core rows through App.refresh, including undo/redo. Do not rebuild ID/name
  drafts or clear their edit history during repaint. Cancelled rows stay grey even
  when incomplete or also marked error. Run tools/check_completion.py including
  its Windows dialog/draft-preservation gate before publishing.
- V62 comparison source is planning/field_compare.py, bundled after field_survey.
  Freeze GIS evidence in workflow_state.field_gis_baseline; never refresh it from
  a changed survey/current drawing. GIS recopy explicitly resets the baseline.
  Comparison-only saving writes observations/acknowledgements without rewiring.
  Preserve notes, correction logs and displaced identities through re-paste,
  history, file reopen and cloud bundles. Missing real identities remain pending
  completion targets until explicitly reallocated or reviewed as a GIS error.
- Only the explicit field-resolution action may replace real identities on
  selected physical components. Preview the full changed scope, back up, guard
  revision/generation and apply the entire group atomically. Ordinary imports
  retain real-ID conflict refusal. The history label `현장 비교 선택 수정`
  suppresses annotation transport so one old ID's labels cannot leak to another.
  Never bypass enclosure locks or edit unrelated components merely by equal ID.
  Run tools/check_field_compare.py including its Windows compare/edit gate.
- V63 display sorting lives in planning/table_sort.py, bundled before completion.
  Use SortableTreeview for drawing tables. Heading clicks cycle ascending,
  descending and original insertion order; sort by moving stable item IDs only.
  Never map a sorted row back to source data with Treeview.index. TableDialog's
  row_indices map preserves this relationship for completion-route selection.
  Keep inline editors anchored to their physical row IDs; commit on heading clicks
  without reloading drafts. Background repaint must not commit an open editor.
  Pin spreadsheet title row 1. Multirow identity paste and Excel-grid paste restore
  default order and retain physical row offsets, blanks and original source data.
  Clipboard/export headings use heading_text to exclude sort arrows from cable IDs.
  Run tools/check_table_sort.py including its Windows click/edit/paste/trace gate.
- V64 completeness tables use completion_check_groups to show each exact nonempty
  core ID once, preserving every diagnostic/location in _check_items. Anonymous
  slot/facility issues stay separate. Highest severity drives group filtering;
  full reasons, source-location navigation and grouped CSV must remain available.
  Do not suppress raw Store diagnostics or change completion/handoff policy.
- V65 reviewed field-editor automatic defaults use field_auto_identity: match
  real core IDs only, including actual outward routes and supplied survey IDs.
  Different or blank names never block identity matching. An explicit survey
  name is the proposed name; without one, preserve each affected slot's name.
  Show name differences and the naming policy in the reviewed editor. Explicit
  manual name assignment clears preserve_names and is previewed on the route.
  Known conflicting state/signal requires review; blank values must not erase
  known values. Manual reviewed correction remains available. Run completion,
  field comparison and Windows smoke gates before publishing.
- V66 after step 1 lives in planning/after_routes.py, bundled after after_plan.
  List mandatory after cores once per ID using completion policy, retaining
  missing before identities and anonymous signal/expected-cancellation slots.
  Match core IDs only. Keep actual connected components intact; search active
  cables for a simple facility path covering every component. Minimize added
  cable segment count (no measured length exists). Never call a limited or
  partial search result a minimum; ambiguous ends require explicit selection.
- Cable route decisions, NOK evidence and manual drafts are stored in
  workflow_state.project.after_plan.route_step. This step must never assign
  core numbers, rewire splices, mutate existing identities or change baseline
  drawings. Keep stale guards, grouped history and cloud bundle preservation.
  Recheck confirmed routes after graph/topology changes, not name/layout-only
  changes. OK confirms the full ordered route; partial drafts never count done.
  Step 2 allocation is deliberately unspecified. Run tools/check_after_routes.py
  including its Windows list/map/NOK/draft/OK/reopen/CSV gate before publishing.

- V67 field-first topology import lives in planning/field_overlay.py, bundled
  after field_compare. The primary field survey action and Ctrl+S use its
  preview/backup/atomic commit. Partial input preserves all unmentioned pairs;
  only conflicting splices at the selected facility may change. Differing real
  IDs never block this explicit topology overlay and are never rewritten by it.
  Register blank newly observed slots as temporary cores, preserving existing
  names, state, signal and real IDs. Do not propagate identities to remote slots.
- Local OK/NOT OK belongs in each field_surveys record, keyed by connection with
  evidence/topology/core-ID fingerprints. Never store it as a shared annotation.
  GIS match is automatic OK only with matching current allocation and core IDs;
  names are ignored. Missing/different evidence is NOT OK until manual review.
  Manual OK requires locally coherent actual splices and IDs and becomes stale
  after relevant changes. Preserve GIS snapshots and overlay before/after logs.
- Overlay-enabled field completion uses local checks plus existing required-core
  exclusions. Node endpoint columns and right-click decisions must remain local;
  counts have an independent field_checks view toggle for canvas and SVG. Keep
  terminal-enclosure exclusion and RN internal-port rules. Legacy additive APIs
  remain for compatibility, but the user-facing field-save action uses overlay.
  Run check_field_overlay.py including Windows UI, and the existing field,
  completion, sorting and release gates before publication.

- V68 open_detail_dialog allows only one enclosure (hamche) NodeDialog at a
  time. Same-item opens reuse the live editor; another enclosure closes the
  previous editor through close_for_switch before constructing the new one.
  Honor dirty-header and field-sheet save/cancel choices, retain remembered
  popup position, and cancel old route-highlight timers. Cable/RN/subscriber
  editors retain their existing behavior. Run the Windows smoke gate's actual
  double-click, duplicate-open, save/cancel and popup-position checks.

- V69 supersedes V67's forced field topology rule. The primary field save and
  Ctrl+S persist observations/comparisons without removing or replacing existing
  GIS/current splices or identities. Only a pair with no local splice and blank
  IDs in both the frozen GIS reference and current drawing may be added as one
  temporary core. Partial re-pastes preserve unmentioned evidence and edits.
- Show unapplied observed connections as 현장 선번 미반영 / NOT OK, with a filter,
  count and GIS/field/current evidence. Related retained connections cannot stay
  OK while a conflicting observation is pending. Reviewed connection/identity
  correction is separate; a matching actual connection can then be marked OK.
  Keep the GIS difference and saved before/after evidence after manual completion.
  New imports never revert earlier manual corrections or rewrite old saved data.
- Retain backup, atomic history, stale/lock checks, and displaced-slot automatic
  splice exclusions during explicit correction. Run check_field_overlay.py and
  check_field_compare.py, including Windows save/pending-filter/correction/OK
  gates, before publishing.

- V70 automatically marks an observed new temporary pair OK when the frozen GIS
  has no touching splice or assigned ID and the current pair is uniquely spliced
  with one matching temporary ID. The local mode is 현장 신규 자동 OK. This read-only
  rule also covers previously saved V67–V69 temporary pairs; retain their IDs,
  evidence, history and original GIS differences without a destructive migration.
- Auto OK never overrides explicit manual NOT OK, conflicting supplied IDs,
  missing/duplicate actual splices, known GIS allocations or a pending conflicting
  observation. Keep all V69 mismatch deferral and local-only status behavior.
  Show the automatic result in the field save preview, endpoint columns and counts.
  Run field overlay/comparison, completion and Windows release gates.

- V71 renders dashboard mandatory-core counts as separate labels. Only the
  incomplete label is red (#c62828) when total minus done is positive; zero uses
  the existing metric color. Keep the stage completion policy and other colors.
  The title is work_progress_text and the percentage is work_progress_rate.

- V72 new field drawings store meta.field_identity_policy=cable_slots_v72.
  planning/field_slots.py owns this workflow, bundled after after_routes. The
  mode is per drawing, only active in before, and never inferred from version.
  Existing V71 field drawings retain their earlier behavior. New GIS derivatives
  preserve original slots/metadata/locks and frozen GIS evidence but initialize
  without splices, survey entries or the previous drawing's undo journal.
- In this mode field input writes local topology despite different real IDs.
  Never propagate identities, names or signal through ordinary connections or
  slot edits; disable automatic ID/number splicing. Blank observed slots become
  neutral temporary cores. Preserve unmentioned field observations/connections.
- Audit actual components including neutral temporary IDs. Known signals must
  agree; unknown is neutral. Real IDs, names or ON signal create mandatory targets,
  without legacy annotation exemptions. Required paths need distinct valid ends,
  coherent IDs/signals, and explicit fingerprinted final ID/name confirmation.
  Pending unconnected GIS placements must not prevent reviewing the actual path,
  but continue to prevent 100% until allocated or explicitly cleaned up.
- Slot moves swap ID/name only by default, optionally state/signal; never change
  splices. Finalization assigns the confirmed ID/name within the reviewed actual
  component only. Cleanup may clear matching-ID unconnected waiting identities,
  preserving state/signal. Never clear a different ID, a linked or observed slot,
  an independently complete path, or ON signal. Show every affected slot before
  commit; protect locks, revision/generation, backups, atomic history and GIS.
- _windowsFieldSlotsV72 preserves independent per-slot state/signal, the policy
  and frozen reference through legacy JSON whose global ID maps cannot represent
  those differences. Scenario switching preserves slot moves and confirmations.
- Run check_field_slots.py with its real Windows copy/Excel/move/confirm/JSON/
  phase gate. legacy_field_fixture.py prepares already-saved V71 snapshots for
  the older Windows compatibility gates; it never changes production behavior.


- V73 explicit GIS-to-field recopy works from GIS, before or after using the
  saved GIS snapshot. If GIS is absent outside the GIS stage, refuse without
  changing anything; never promote the current field drawing to GIS implicitly.
- Save the active drawing and archive the previous field snapshot before creating
  the cleared derivative. Activate that snapshot even when before is already
  active, without a second dirty-save or same-phase short circuit. Preserve the
  existing normal switch save/cancel flow through activate_scenario_snapshot.
- Verify zero splices and empty field observations before reporting success.
  Show actual connection counts in the scenario manager and completion notice.
  Keep original per-slot GIS identities/signals, lock rules and automatic-splice
  suppression; original GIS and after snapshots remain independent.
- check_field_slots.py covers the real Windows recopy button from legacy field,
  repeated same-phase recopy, GIS recopy, cancellation, fresh backup contents,
  stale detail closure, empty endpoint columns and save/reopen persistence.


- V74 optimizes field reads without changing completion, local OK/NOT OK, GIS
  evidence or saved final-confirmation signatures. Use sorted component roots,
  Network.splice_index and precomputed degrees instead of repeated full scans.
  Index free slots by node and diagnostic entries by cable. Only recompute a
  stored confirmation fingerprint when a matching slot set has a confirmation.
- field_read_state and field_display_rows are read-only views keyed by revision,
  connection change count and view generation. Never return their shared state
  from editing APIs: field_records and FieldSurvey drafts retain private copies.
  Badges, both endpoint columns and local summaries reuse one report per node;
  explicit unsaved records must still receive their own correct report.
- NodeDialog must not build a global trace without a selected core. Preserve
  selected-core route highlighting and stale-window cleanup. Reapply lock/terminal
  controls when state changes, without walking every widget on each focus event.
- Run check_field_performance.py --check, including Windows enclosure/pane and
  selection gates, as well as the existing field, completion, lock and Windows
  gates. Its benchmark command compares large synthetic drawings; timings are
  diagnostic only. Do not publish customer drawings or benchmark fixture DBs.

- V75 supersedes V72's mandatory final-confirmation requirement in the new
  cable-slot field mode. ID/signal consistency is auto OK independently of
  end-to-end completion. Temporary IDs are neutral; one known on/off/exception
  signal may mix with unknown. V78 also treats all-unknown signals as neutral. Real ID or
  signal conflicts, invalid graphs and explicit review holds remain blocking.
  Complete also requires distinct valid ends and no split/structural errors.
- Signals and states belong to physical cable numbers. Identity moves and
  field-mode cable swaps exchange only ID/name; never move signal or splices.
  Cable signal edits affect one slot. Enclosure signal edits affect only that
  slot and its one immediate peer at that node, atomically and honoring locks.
  Never broadcast a field signal by core ID, including whole-ID rename forms.
- planning/core_trace.py traces physical components via the cached field audit.
  Follow differing real IDs and neutral slots, report each actual ID and mismatch
  location, and stop at missing splices. Slot selection shows only its component;
  ID search shows every disconnected matching component separately. Show the
  active stage and saved-connection basis; do not reset legacy drawings.
- Field incomplete lists show one actual component per row with a separate
  cable/number/ID/signal ledger and full selected names. Include OK-but-incomplete
  paths. Final ID/name confirmation and cleanup remain explicit optional actions.
- Run check_core_trace.py including its Windows selection, trace, paired signal,
  incomplete ledger and auto-completion gate, plus field, lock, history,
  completion and performance gates before publication. Preserve V74 caching.

- V76 local GIS selection and reviewed legacy separation live in planning/field_gis.py.
  New field copies remain empty. GIS selection applies only that node's frozen
  reference pairs through the existing slot overlay without propagating ID/signal.
  A journaled selection signature guards uncheck: restore only the pre-selection
  local pairs/record, and never overwrite subsequent manual evidence. Back up,
  preview removals, and retain stale/lock guards and one grouped undo.
- Legacy connection separation is explicit and previewed. Preserve facilities
  with any survey/review evidence, non-GIS pairs, and user-selected keep nodes.
  Only unreviewed GIS-equal candidate pairs may be removed. Journal conversion in
  workflow_state.field_connection_policy_v76 so undo restores the previous mode.
  Export converted slot identities with the existing lossless JSON pack.
- Display groups use independent hamche_assignment, cable_unassigned,
  cable_incomplete and cable_temporary booleans, default true for old settings.
  Filter shared node/cable label layout so canvas, SVG and print stay consistent;
  display options never alter diagnostics or completion.
- One header padlock toggles all enclosure edit locks with existing Store APIs in
  one transaction. Preserve per-node locks, automatic two-end cable locks, copy,
  undo/reopen and draft contents. Mixed states toggle to all locked.
- Run tools/check_field_gis.py including its Windows checkbox/trace/completion,
  grouped-display and lock/copy gates, plus the existing field and release gates.

- V77 node_summary_rows in the application groups equal real IDs for display.
  Keep every actual splice and unconnected slot visible in the connection state;
  grouping must never create topology or change trace/completion. Empty/temporary
  identities do not merge unrelated rows; conflicting actual pairs stay visible.
  Cable cells use plain numbers; internal port names remain meaningful labels.
- Summary editing binds to an explicit physical location, including after sorting,
  regrouping and undo. Preserve unsaved fields across shared repaint. Field signals
  follow the existing immediate-peer rule in one action, never the displayed group.
  Run tools/check_node_summary.py including its Windows edit/copy/draft/lock gate.

- V78 treats a route containing only unknown/empty signals as signal-consistent,
  including existing field drawings. Do not create signal_pending blockers or
  require an on/off/exception value just to reach OK or complete. Keep known-signal
  conflicts, bad IDs/graphs, manual holds and distinct valid ends as separate gates.
  Classification must not rewrite signals, topology, GIS evidence or annotations.
  Run check_core_trace.py including unknown-only completion, partial-route/hold/RN
  negatives, persisted-value checks and Windows survey/cable/summary/progress/undo.

- V79 routes user-facing cable editing through open_detail_dialog, keeping one
  live cable editor alongside the enclosure editor. Reuse the same cable window
  without reloading drafts; switching cables closes the previous editor only
  after explicit discard if unsaved header, identity-sheet or signal inputs exist.
  Switching must not save data. Cancellation keeps the previous target/selection;
  issue navigation may focus a core only if the requested cable actually opened.
  Keep position memory, trace timer cleanup and locked-copy behavior. Cable
  creation is a separate modal form. Run the Windows single-cable smoke gate.

- V79 cable badges use temporary_complete, labelled 연결완료임시코어. Count
  completed actual paths without any real ID and with temporary slots only at
  their end cable sections (RN requires its internal port); never repeat in
  transit or show incomplete/mixed-real-ID routes. Unknown-only remains neutral.
  Keep raw temporary diagnostics and mandatory completion policy unchanged.
  Reuse cable_temporary visibility for compatibility across canvas/SVG/print.
  Run core-trace/completion and Windows endpoint-label/visibility gates.

- V79 core_completion_brief reports short saved-state reasons for the selected
  physical slot in the upper-right cable editor. Follow active-tab selection and
  shared repaint/undo, clear stale reasons on complete/empty rows, and never
  rebuild or commit identity drafts to update this read-only reason panel.

- V80 planning/node_diagram.py draws only node-local saved splice rows, grouped
  by physical cable pair. Paired numeric grids share order and cell dimensions;
  never infer edges from equal IDs, GIS reference or incomplete survey evidence.
  Keep RN port labels, invalid-record notices, original directions and full pairs
  through zoom, selected-group view, TSV copy and SVG output. Diagram reads cannot
  create ports, save drafts, change topology/history or bypass lock restrictions.
  The read-only diagram itself stays available while locked. Reuse its window and
  close it on scenario/generation changes; refresh when saved data changes.
- completed_temporary_slots/core_status_text provide per-slot derived status in
  cable/enclosure/summary/core tables without persisting a shared annotation.
  Match V79 complete-temporary criteria across the full component; canvas counts
  remain at end cables. Recompute after edits/undo; keep mandatory counts unchanged.
- core_conflict_markers adds physical core number and real ID labels on cables
  when a selected component has conflicting IDs or duplicated placed-ID paths.
  Duplicate highlighting includes those other components but never draws new
  edges between them. Keep neutral temporary slots neutral, RN evidence, owner
  cleanup and refresh-on-fix. No new identity editing or correction action.
- Run tools/check_node_diagram.py including Windows button/reuse/zoom/locked copy/
  SVG/status repaint/conflict label/clear-on-fix/stale-view gates, plus existing
  field/completion/performance/Windows release gates before publishing.

- V81 follows the user's OFF allocation exemption. Explicit OFF slots do not
  create enclosure assignment needs, cable unassigned counts or an unsurveyed
  missing-allocation error. OFF-only paths are excluded from mandatory targets;
  isolated OFF copies of a real ID must not block a live required path of that ID.
  This supersedes earlier required-ID/name/expected rules for OFF. Unknown remains
  neutral and keeps the existing ID/name requirement; changing signal/undo/reopen
  must recompute the policy without rewriting metadata, GIS evidence or splices.
- Preserve actual connected identity/signal conflicts, marked errors, malformed
  graphs and explicit survey/review holds even on excluded OFF paths. Exemption
  never creates a physical endpoint or completed temporary route. Surface
  OFF · 배정 제외 in the selected cable reason and unconnected enclosure summary.
  Run check_off_assignment.py including Windows cable/summary/canvas/undo repaint,
  updated completion/field/after-route/summary gates and the full release pipeline.


- V82 planning/connection_highlight.py derives numbered colors from actual saved
  components. A selected physical component expands same-real-ID components for
  display context, including unplaced rows. Store.trace_core_paths(slot=...) still
  returns only its physical component. Never splice by equal ID or temporary token.
- Keep each component color through temporary/mismatching rows and blink pulses.
  On shared physical cables draw parallel colored bands with separate number/ID
  labels. Error borders/text must not overwrite segment colors. Main map and path
  diagrams use the same segment model. Clear on selection/scenario change; recompute
  from original physical seed slots after saved edits and undo.
- Free-end callouts show enclosure, segment, cable, number and ID. Offer only
  compatible distinct-component/different-owner free pairs; multiple candidates
  require explicit choice. Never suggest occupied/malformed/held/conflicting or OFF
  ends as simple joins. RN requires its port; valid ends and OFF-only missing
  allocations are not warning callouts. Double-click uses normal enclosure editor.
- Run check_connection_highlight.py including Windows core click/colors/pulse,
  callout target/open/read preservation, merge/undo, parallel bands, zoom and stale
  cleanup, and existing node diagram/core trace/OFF/field/performance/release gates.


- V83 supersedes V82's constant colors/width-only pulse and parallel map bands.
  Actual 330-ms timer ticks alternate all highlighted cable strokes between
  highlight color/width/halo and original base color/width with hidden halo.
  Never leave a permanent overlay that hides the blink or moves cable geometry.
- Shared physical cables use OVERLAP_COLOR and a readable overlap/core-number label,
  also in the detail diagram. Count distinct physical cable slots, not duplicated
  selections, RN port rows or merely crossing lines. Include a component that
  returns over a different core in the same cable. Preserve component grouping,
  gap hints, errors, OFF policy and no-write behavior.
- check_connection_highlight.py must observe real Windows timer callbacks and
  rendered colors/halo visibility for both overlap and ordinary cables, including
  repaint/zoom/selection and clear/stale cleanup. A boolean or width-only assertion
  is insufficient. Run the existing full Windows release pipeline before publishing.


- V84 launch_windowless_copy in the application uses CREATE_NO_WINDOW for the
  GUI child only when started by the installed launcher. The bootstrap returns
  after the GUI owns telecom_app.lock and publishes the existing readiness token.
  The unchanged launcher/BAT can then exit; never hide/kill a shared user console.
  Direct/frozen/non-Windows starts retain their path. No installer replacement.
- Pending-update readiness markers belong to the old launcher: never delete or
  replace their token. Normal starts use a private marker removed by the parent.
  Never return failure or trigger rollback while a started GUI process still
  lives. Before spawn failure may fall back to foreground startup. Preserve logs,
  startup error dialogs, GUI lifetime lock and failure-before-readiness rollback.
- Explicit core identity swap previews two physical cable slots and exchanges only
  core_id/detail, including real and temporary values. Do not move splices, signal,
  state or propagate values to other slots. Suppress identity annotation transport,
  preserve GIS evidence, back up, stale/lock guard and journal in one transaction.
  Existing full renumbering API remains separate. The primary cable view and ID
  tab expose the new action; preserve header/signal drafts and block pending ID
  drafts without discarding them.
- Run check_desktop_launch.py with real Windows CMD/GUI/old-launcher processes,
  normal/pending/failure starts, duplicate blocking and cleanup; run
  check_core_identity_swap.py with real 28/29 data, atomic undo, locks/stale/failure,
  legacy metadata preservation and Windows button/draft/preview/cancel/undo gates.
  Keep the full existing Windows release pipeline.

- V84 manual exception status supersedes earlier exception exclusions: count as
  completed in all stages, show 완료, and omit from exception/incomplete/allocation
  buckets. Keep the stored label available for removal. Signal exception and local
  assignment exemptions remain distinct. Undo/reopen must recalculate normally.
- Preserve raw physical component completeness and faults separately from accepted
  disposition; never invent splices/endpoints or a completed temporary route. A
  different unaccepted real ID sharing the component must remain actionable.
  Run check_exception_completion.py including Windows cable/enclosure/filter/undo.
- The installed V71 launcher has an existing Windows backup-path separator bug
  (snapshot returns backslashes, restore validates forward slashes). The V84
  failure gate normalizes only its test snapshot reference to isolate readiness
  and rollback timing; normal/update/duplicate gates use the unmodified launcher.
  Do not claim that this application-only update repairs that launcher defect.

- V85 CloudController.copy_drawing adds an independently identified local/cloud
  drawing without switching the active original. Validate/copy working + GIS +
  before + after snapshots with history, splices, locks and metadata intact.
  Names never determine paths. Register only after all independent files exist.
- Prefer current/local unsent content; fetch a newer remote source only if the
  inactive cache matches its last synced digest, or no cache exists. Validate
  loaded ID/hash/bundle and retain the existing authenticated owner-only RPC.
  No server schema or permission changes are needed.
- Persist copy_pending operation IDs so an interrupted outbox write can resume;
  retain normal CAS/lost-ACK handling. Retry pending copies even with no active
  drawing. Cancellation/failed validation must not switch or replace the original.
  Run check_drawing_copy.py including Windows list button, cancellation, selection
  and independent open, plus the cloud and full Windows release gates.

- V86 hamche_temporary_exempt filters temporary IDs only from hamche allocation
  needs/counts/choice menus/waiting groups/summary states. Use it consistently in
  field and legacy stages. Real ID edits and undo/reopen must restore normal
  classification. Preserve raw topology, mandatory completion, cable diagnostics
  and RN internal-port obligations. Run check_temporary_assignment.py including
  Windows live badge/menu/summary/SVG/undo checks and the full release pipeline.

- V87 follows the user correction: OFF and non-ON broken slots are excluded
  from mandatory total/done/incomplete counts, not accepted as completed.
  Explicit exception status still counts complete and takes precedence.
  ON+broken remains required in every stage. Excluded slots create no allocation
  or incomplete work items; preserve actual connected ID/signal/graph errors
  and manual review holds. No inferred splices, ports or completed temporary paths.
  Recompute annotations/signals/undo/reopen. Run check_disconnected_completion.py
  with live UI criteria, the existing completion/OFF/exception gates and the full
  Windows release pipeline before publication.


- V88 supersedes V72–87 empty-splice initialization and the blanket requirement
  for survey evidence before checking existing field connections. New GIS-to-field
  copies retain actual saved splices with identities, ports, annotations and locks,
  while starting with empty survey/review history. Freeze the original GIS reference.
- Existing field drawings use their current saved splices without seeding, replacing
  or resetting them on open, checks or stage changes. Missing survey evidence alone
  never makes an otherwise valid saved pair NOT OK. Preserve manual holds and real
  identity/signal/topology/RN failures. All-unknown signals remain neutral.
- Later supplied field evidence rechecks mandatory completion, including on legacy
  drawings. Unapplied/mismatched observed pairs block affected paths; normal partial
  application preserves unmentioned rows and other facilities. Preserve undo/reopen,
  locked initialization, explicit recopy backup and V87 exclusion/exception policy.
- Run check_existing_field_basis.py with actual Windows copy, no-survey stage gate,
  dashboard, compare-only/save/apply, undo and reload, plus the existing full Windows
  release pipeline. legacy_field_fixture.existing_empty_slot_field models already
  saved V72–87 empty drawings; it must never become an application migration.
- V88 read_metadata phase comparison also treats blank/unknown signals as neutral.
  Keep actual conflicting known signals blocked, and never rewrite physical slot
  signals merely while checking or switching identical snapshots.


- V89 desktop presentation lives in planning/desktop_theme.py, bundled in the
  same three-file update. Initialize styles per Tk interpreter before widgets.
  Preserve semantic row tags (ON, error, cancelled, incomplete) and read/copy while
  locked. Theme/resize/selection must not write drawing state or clear editor drafts.
- FlowToolbar wraps native controls at smaller widths without losing commands or
  shortcuts. Progress detail disclosure retains exact completion policy text and
  uses the same completion_report. The all-lock control and five stages stay visible.
- Run check_desktop_design.py on Windows with narrow/normal sizes and existing full
  release gates. desktop-preview.yml runs only synthetic, non-publishing visual
  previews on design-preview; emitted screenshots must contain no customer data.

- V90 implements after step 2 in planning/auto_allocation.py. Bundle after the
  desktop theme. AfterAllocator targets mandatory after-route entries, including
  missing before identities after physical cable deletion, never the narrower
  legacy transfer-work list. Retain V87 exclusions and exception completion.
- Preview is read-only: protect retained existing numbers, locked/fixed/occupied
  exempt slots, RN ports and explicit NOK/manual drafts. Existing components are
  indivisible. Defaults rebuild only new cable numbers; configurable fill-gaps,
  reservations, per-keyword ranges and priorities belong in after_plan.allocation.
  Match numbers per cable before soft same-number optimization. No global routing
  optimality claim: capacity and ambiguous endpoints may require manual decisions.
- Applying a reviewed proposal may create new slot identities and local splices
  and explicitly remove conflicting retired-cable splices in the after drawing.
  Preserve source metadata through complete permutations, survey/exception slot
  references, annotations and RN ports. Do not invent RN internal ports or edit
  baseline snapshots. Keep generation/revision/proposal guards, pre-apply backup,
  physical end-to-end validation and one atomic undo group. Use the existing
  permutation history label to suppress identity annotation transport.
- All mandatory targets remain visible, including deferred identities absent
  from the current drawing. Never claim whole completion from a partial accepted
  batch; use actual completion plus the missing-before target set. Preview shows
  locations/counts/reasons and every change; settings edits invalidate application.
- Run check_auto_allocation.py including real Windows tab/buttons, narrow layout,
  apply/undo, and after-plan/after-route/completion/full release gates. The
  design-preview branch also runs this gate without publication.


- V91 after-route components follow actual active splice links from every exact-ID
  seed. Keep malformed/mismatched components in both the count and map/ledger;
  block their recommendation with specific evidence rather than hiding them.
  Existing component numbers/colors and physical core numbers stay visible while
  added connector cables are orange. Retired slots remain excluded with a notice.
- With no trustworthy default endpoints and two or more components, search all
  component boundary endpoint pairs under one shared bound. Require every
  component, minimize added cables, deduplicate reverse endpoints, and refuse to
  call bounded/ambiguous results a minimum. Equal-cost different endpoint pairs
  require explicit choice. Never allocate or change physical state in step 1.
- Recommendation button failures display a reason. Endpoint controls wrap at
  narrow widths and prioritize component boundaries; selecting the first of two
  missing endpoints must not prematurely save an invalid draft. Run the expanded
  check_after_routes.py Windows search/both-islands/button/no-route/narrow-layout
  gates, auto-allocation/after-plan regression checks, and the full release gate.

- V92 manual allocation lives in planning/manual_allocation.py, bundled after
  auto_allocation. CableDialog opens it for one selected after-stage physical
  core. Map/grid clicks build only a draft; existing component numbers remain
  fixed. Used, reserved and locked slots cannot be overwritten. Inspecting an
  occupied slot shows its actual connected components without changing it.
- Reviewed application assigns exact selected blank numbers and necessary local
  splices, preserving RN ports, other identities and baseline drawings. Retain
  stale/sealed proposal checks, backup, final physical validation, atomic undo
  and route decision persistence. Popup Ctrl+Z/Y uses saved drawing history and
  invalidates the draft. Keep source-editor input and highlight ownership safe.
- After local assignment/waiting badges derive from completion_report's active
  topology and endpoint degree, never historical retired splice counts. Complete
  paths must not show assignment warnings; other incomplete components remain
  incomplete. Retired partners cannot count as live connections. Preserve explicit
  endpoint policy, RN internal ports and all before/field behavior. Run
  check_manual_allocation.py and check_after_assignment.py including Windows
  real pointer, reviewed apply, key undo, map repaint and narrow-window gates.

- V93 planning/after_identity.py materializes a complete physical field component's
  unique real ID and unique nonempty real-ID name into every member cable/port in
  a newly created after snapshot. Temporary names do not choose the real name.
  Do not merge disconnected components, guess ambiguous real names, or normalize
  field/GIS source files. Build a fresh staged derivative before installing its
  inherited triggers and locks; preserve all signals, status, numbering, splices,
  annotations, policy and source history, and replace the target only on success.
- Both initial after creation and explicit scenario-manager regeneration use the
  same copy function. Existing after drawings are not changed merely on opening.
  The explicit reviewed sync uses the creation baseline when available, matching
  original physical slot and cable endpoint IDs, even when an intervening cable
  has been deleted. Never recreate deleted geometry, fill unconnected empty
  capacity, overwrite another real identity/nonempty edited name, or ignore locks.
  Preserve annotations via field_slot_write, pre-apply backups, source/current
  stale guards and one atomic undo group. Run check_after_identity.py including
  actual Windows initial transition, repair button/review/undo and regeneration,
  plus existing field, after routes/allocation and full Windows release gates.

- V94 save receipts distinguish committed local snapshots from cloud acknowledgement.
  Keep persistent operation IDs through timeout/lost ACK/restart; only matching ID,
  checksum and expected next revision acknowledge a queued request. Capture edits
  made during upload before completion. Cancel receipt timers when dialogs close.
- The cloud save RPC returns metadata directly without serializing the payload;
  only telecom_call has a 20-second timeout. Retain all existing auth/owner/CAS
  checks. cloud/verify_save.sql tests maximum synthetic payload and rolls back.
- After Network treats a neutral RN internal port as belonging to its one actual
  connected real-ID cable for read-only classification. Do not invent splices,
  rewrite port IDs, hide real-ID/signal/branch faults or ignore unused real-ID
  ports. Completion and cable diagnostics share this effective port identity.
- Field identity repair is on the always-visible utility toolbar. Run
  check_save_status.py and expanded check_after_assignment.py on Windows along
  with existing cloud, after-identity, allocation and full release gates.

- V95 MapCoreAllocationPanel shares manual allocation actions/engine with the
  existing separate window. CableDialog's 도면에서 코어배정 action preserves its
  selected core, refuses dirty input, and withdraws/restores that editor. Keep
  the main canvas viewport and show compact all-number capacity below it.
- Main-map cable clicks inspect capacity; occupied number clicks trace actual
  splices without assignment. Only chosen blank numbers enter the reviewed route.
  Node dragging/Delete cannot mutate geometry in allocation mode. Preserve
  locked/reserved/occupied numbers, full route validation, backup and atomic undo.
- Cancel timers/bindings and restore the dashboard/editor on exit. Source switches
  must destroy the panel before replacing Store and never reopen an obsolete editor.
  Run check_map_allocation.py on Windows with real map/144-number clicks, dirty
  source guard, occupied inspection, review cancel/apply, undo, narrow layout and
  source replacement, plus the existing manual/full release gates.

- V95 after_autoconnect.py enables same-real-ID automatic joining when activating
  an after drawing. At each physical facility exactly two eligible owners must
  be free. Preserve metadata, names, signals and numbers; do not infer RN ports,
  merge ambiguities, close loops or replace occupied/retired splices. Honor locks
  and explicit disconnect exclusions. Field/GIS behavior remains unchanged.
- Existing waits get one backed-up migration. Its policy marker survives undo;
  reopening cannot redo an undone join. Subsequent relevant edits add joins inside
  the same transaction/history group, after all changes are available. Reads stay
  pure. ON with unknown/empty signals remains complete on a valid full route.
  Run check_after_autoconnect.py including its Windows repaint/undo/redo gate.

- V96 explicitly separates work cut/removal markers from connection completion,
  per the user's direction. After completion accepts the saved physical route
  through marked cables/facilities, including neutral RN ports, without rewriting
  data. Keep actual faults, distinct endpoint rules and all required islands.
  A replaced detached historical record must not defeat a valid current route.
- V96 manual UI uses IncrementalCoreAllocator. The user explicitly wants one
  cable/number saved at a time: do not require a complete/simple end-to-end route
  to save a selected empty number, or record a full route decision as confirmed.
  Read stored physical allocations independently of work markers. Only compatible
  unique free same-ID pairs touching the newly assigned slots may be joined;
  preserve every occupied splice, other identity, signal, RN port, lock and fixed
  reservation. Ambiguous/occupied neighbors leave the assignment saved and the
  actual connection incomplete. Existing whole-route/automatic replacement APIs
  retain their reviewed replacement policy; incremental UI never replaces splices.
- Preview remains read-only and sealed; recheck freshness and permissions, back
  up, and write the selected numbers plus reviewed local pairs in one undo group.
  The action already performs its reviewed joins, so skip a second generic auto
  join pass for that exact action. Partial save/reopen/continue/undo/rollback and
  all unrelated data preservation must pass check_manual_allocation.py.
- Physical emptiness and allocation permission are separate in capacity displays.
  Keep visible empty/used labels, ID/detail/signal ledger and filters mapped to
  actual physical numbers, including scrolled 144C rows. Run Windows main-map and
  separate-window incremental save gates, cut/removed/RN completion/reopen gates,
  existing auto/replacement/field tests and the full publication workflow.

- V97 core_id_signal_summary shows saved signals across the current drawing for
  the exact nonempty core ID, including disconnected slots and work-marked cable
  and port positions. Unknown/blank is neutral: ON plus unknown displays ON;
  multiple known signal types display their conflict rather than hiding it.
  Empty IDs stay local and never combine unrelated anonymous capacity.
- The CableDialog connection panel displays aggregate signal, per-type counts
  and selected-slot signal in both tabs. It is read-only: never propagate signal,
  alter completion policy or commit identity drafts from this display. Cache only
  within the current Store revision/generation and invalidate on writes/history.
  Run check_completion.py's ID/port/blank/conflict/edit/history/reopen tests and
  Windows tab/draft/sort/narrow-layout gate plus the full release workflow.

- V97 explicit temporary-to-temporary joins unify temporary identities in the
  resulting physical splice component using the left/source selected ID. This
  is the user's requested exception to field slot identity independence; real
  identities and each slot's detail, status and signal must remain intact.
  Follow actual splices through real-ID legs and RN ports, never same-ID matching
  alone. Do not rewrite unrelated disconnected slots or migrate on opening.
- Preserve temporary annotations/memos and phase membership on the surviving
  ID, retaining old references when disconnected slots still use the old ID.
  Join, identity changes and reference transport share one transaction and undo
  group. Any remote lock failure must roll everything back. An explicitly
  reselected existing pair can normalize its temporary route without a new edge.
  Run check_temporary_merge.py including the Windows field/after connection
  button, undo/redo repaint gate and the full publication workflow.

- V98 after same-ID automatic joins use stored physical cables, independent of
  cut/removal work marks and remote signal/state classifications. Exactly two
  eligible owners may join; preserve locks, occupied slots, actual real-ID
  conflicts, loop/branch guards and explicit disconnects. A new backed-up policy
  activation repairs existing after drawings once; its marker survives undo.
- Same-ID candidates at one facility numbering three or more produce read-only
  node/cable/error-list diagnostics; never pick two arbitrarily or overwrite
  statuses. Existing pairs remain intact. Recheck both old/new affected nodes
  on deletion/movement. Preserve wholly detached replaced historical records.
  Deletion-origin same-number exclusions may be relaxed only when recorded
  history positively identifies them; unknown/manual exclusions remain protected.
- In after drawings, same-ID OFF plus unknown/blank resolves to OFF for allocation
  and completion eligibility, consistent with the whole-ID signal display. Any
  other known signal prevents this inference. Explicit local OFF stays exempt
  even when another slot is ON. Do not rewrite saved signal values or apply this
  new aggregation policy to GIS/field drawings. Keep actual conflict diagnostics.
- Local assignment must recognize a saved join through marked cables even when
  a distant leg remains incomplete. Run expanded check_after_autoconnect.py and
  check_off_assignment.py with Windows duplicate badges/OFF display/history,
  existing after assignment/manual allocation/completion gates and full release.

- V99 explicit NodeDialog selection calls reconnect_selected: remove only old
  splices at that facility touching the two chosen slots, keep far-end splices
  and displaced metadata, exclude displaced local slots from automatic refill,
  and apply in one backed-up undo group. Ordinary Store.connect and incremental
  allocation continue refusing occupied slots. Preserve locks and ID conflicts.
- Network keeps physically present blank referenced slots and reports exact
  node/cable/number invalid-reference reasons. After activation repairs only
  impossible references (missing targets/wrong physical location), never valid
  occupied pairs or arbitrary branches. Back up once, retain the undo-surviving
  policy marker and manual exclusions. Read-only diagnostics explain blocked
  joins. Run check_connection_repair.py including Windows selected-peer/undo
  coverage, existing field/after allocation gates and the full release workflow.

- V100 adds a separate after-only core move action; the user chose this to avoid
  confusing it with identity-only exchange. Move all five core fields and every
  splice touching the chosen source number to empty capacity on the same cable.
  Empty the source, preserve remote slots/ports, and remap occupant-specific
  disconnect/assignment exclusions. Keep fixed reservations and field evidence.
- Refuse used/connected/locked/reserved destinations, protect pending ID/signal
  drafts, show both endpoint changes, revalidate the full preview, back up and
  commit in one history group. A partial route must remain partial. Suppress the
  generic after auto-join pass for explicit core moves and identity-only swaps.
  Keep the existing identity-only operation in every stage. Run the expanded
  check_core_identity_swap.py including Windows both-tab move, enclosure peers,
  route highlight, cancel/drafts and undo/redo gates plus the full release suite.

- V101 CoreCheckDialog uses current-drawing exact-ID signal aggregation in every
  list/filter/export. Any ON wins; conflicting known signals remain in the note.
  Include disconnected/work-marked slots and RN ports, keep anonymous slots local,
  and use source evidence only when that ID is absent from the current drawing.
- Its explicit name action updates detail only at all current same-ID positions.
  Preserve identities, signals, topology, annotations and frozen snapshots. Protect
  locks, stale scope, typed drafts, sorted/raw temporary-ID selection, atomic backup
  and one-step undo. Name edits suppress the generic after auto-join hook. Refresh
  clean saved-name cells across open windows without overwriting dirty editors.
  Run check_core_worklist.py including Windows source override, filters, global
  name/RN repaint, drafts/stale/locks/history and CSV/print, plus the full pipeline.

- V102 distinguishes physical fixed reservations from old disconnect/assignment
  exclusions. An explicit incremental allocation to an empty, unconnected number
  supersedes only that selected number's exclusions. Preview exact node changes,
  remove its keys in memory before predicting local joins, seal/revalidate, and
  commit exclusions/identity/splices together with backup and atomic undo.
- Keep peer/unselected exclusions, node extras, baseline drawings, true fixed slots,
  occupied numbers and all locks protected. Never sweep exclusions on open, during
  reads or in automatic batch allocation. This narrows V96's exclusion preservation
  only for empty numbers directly chosen by the user. Whole-route replacement keeps
  its prior refusal. Show blocked empty capacity as grey reservation/lock with its
  actual reason; never hide the suffix or color it as freely assignable.
- Run expanded check_manual_allocation.py and check_map_allocation.py (Windows
  scrolled 144C number 74, old exclusions, real reservation 68, review/cancel,
  atomic apply/history and editor return), existing allocation/connection gates
  and the full release workflow before publication.

- V102 same-ID candidate grouping must use effective deletion exclusions before
  filtering detached work-marked slots; applying them only during pair validation
  loses restored slots too early. The v102 activation repairs existing eligible
  pairs once with backup and an undo-surviving marker. Keep explicit disconnects,
  unknown legacy exclusions, occupied/locked/ambiguous pairs and remote metadata.
  Run check_after_autoconnect.py's marked 74-to-70 differing-name/unknown-signal
  edit and v99 upgrade/reopen/history tests and Windows enclosure peer repaint.

- V103 CableDialog's status column derives pending/error markers from the same
  core_completion_brief as the connection panel, never from drawing-badge indices
  that omit cut/removed cables. Keep existing annotations and exemption/accepted
  completion rules; this read-only display must not change topology or progress.
  Whole-cable clipboard export must use the same cell text. Refresh on connection,
  disconnect, undo and redo without discarding header or identity-sheet drafts.
- Run check_completion.py including the split 99/3 path with a marked 36C cable,
  empty/OFF/cancel/exception negatives and Windows actual row-3 marker, panel,
  sort/copy, completion/disconnect/history and draft preservation gates. Keep the
  complete Windows release suite and public updater verification.

- V104 work classification is owned by planning/core_worklist.py. Use field
  before.sqlite3 as the after work-method basis: any cut cable wins, otherwise
  removed cable/facility or changed numbers/peers/routes/RN ports is core transfer.
  Preserve field/accepted work targets even when after cables are deleted/retyped.
- Compare canonical physical footprints, including neutral transit in one-real-ID
  components. Handoff ID filling, names/signals, drawing positions and reversed
  storage of an identical splice must not create transfers. Preserve missing
  work targets; classify existing IDs only, not brand-new services as transfers.
- CoreCheckDialog defaults to all work including completed rows; its remaining
  connection filter stays separate. All categories/exports use the same field
  methods, and WorkRequiredDialog shares supplemental transfer targets. Keep
  connection completion policy, source snapshots, drafts and saved exclusions/
  endpoint approvals unchanged. Reads must not write, join, save or add history.
  Run check_work_classification.py's field-to-after retention, cut priority,
  existing-number/peer/route/port changes, neutral negatives, history/reopen and
  real Windows list/filter/draft/export gates plus the full release workflow.

- V105 user explicitly supersedes old saved popup positions: newly opened dialogs
  center on their owner's current monitor work area. planning/popup_monitor.py
  owns native handle/monitor geometry, negative coordinates, plain Tk mapping and
  a scoped same-thread native messagebox activation hook. Keep native results,
  focus/grabs, child ownership and tooltip placement. Never move the main window.
  Ignore historical popup coordinates without deleting user settings. Existing
  reused windows stay usable and movable; only new opens are centered.
- V105 planning/save_dialog.py owns one confirmation/progress/completion window.
  Explicit save starts only after confirmation; Space/Enter fire on key release
  and repeat keys cannot close completion. Block X/Esc and duplicate save while
  active, retain success until acknowledged, and keep failures visible with retry.
  Local snapshots and active cloud acknowledgement must both finish for success;
  failed cloud writes must not claim success. Keep idempotent queued requests,
  actual-current-drawing receipts, conflict copies, previous grabs and all timer
  cleanup. Cancellation before confirmation writes nothing. Silent internal saves
  retain the existing no-dialog flow and drafts are never silently committed.
- Run check_save_status.py's actual Windows confirmation/cancel/held upload/keys/
  retry/disk failure/local-only/silent gates, check_popup_monitor.py including
  synthetic three-monitor negative coordinates and real native/Tk centering, the
  updated owner-centered smoke checks, and the complete release workflow. Do not
  claim validation on three physical displays from the single-display CI runner.

- V106 work-list eligibility is a read-only projection in core_worklist.py:
  keep real nonempty IDs regardless of signal, and temporary IDs only when any
  current same-ID cable or RN port is ON. Blank IDs never qualify through names,
  status or signal alone. For missing after allocations, use field ON evidence
  (including remote segments/ports), retaining real-ID missing work targets.
  Filter Workflow.report rows and its pending counts together so lists, progress,
  exports and totals agree. Do not rewrite captured/accepted evidence, decisions,
  signatures, raw diagnostics, completion policy or physical connections.
  Run check_work_eligibility.py (legacy evidence, missing allocations, any-ON,
  undo/reopen, real Windows field/after lists, CSV and counts), classification and
  work-list gates plus the complete Windows publishing workflow.

- V107 Ctrl+F from the main drawing/facility windows uses a modeless
  DrawingFindDialog. Closing X/button/Escape or clearing results cancels only
  that search's owned highlight timer/labels; never leave an orphaned blink or
  clear a newer editor's route. Preserve existing modal grabs without taking or
  restoring a search grab. Main-canvas panning remains available during search.
- Ctrl+F from CableDialog descendants instead opens its reusable CableCoreFindBar
  in navigation.py. Search the active tab's displayed IDs (including unsaved ID
  drafts and temporary aliases), prefer exact matches, and navigate stable row
  IDs through sorting. Preserve pending header/identity/signal inputs, locking,
  context, existing editor lifecycle and SQLite data. Searching cannot save.
  Cancel debounce/focus timers on close; Space in the search entry is literal.
  Run check_routes_find.py's Windows real shortcuts, panning, close/no-match
  cleanup, competing owner/grab, 144C scroll, duplicates/sort, drafts and locked
  cable tests, plus existing route/connection gates and the full release pipeline.
- V107 CoreWorklistCopy reads displayed cells and stable Treeview row IDs only.
  Ctrl+C stays scoped to the results table, preserving normal Entry copy and
  unsaved name drafts. Whole-list TSV follows current filter/sort, uses plain
  heading_text labels and CSV quoting for embedded tabs/newlines. Keep copy
  usable while locked. Work classification remains field-to-after comparison.
  Run check_core_worklist.py's clipboard, context menu, narrow layout, draft,
  lock and nonmutation checks with the complete release workflow.

- V108 user explicitly limits transfer work to the current field drawing and
  after drawing. Workflow.source never captures active GIS. Its saved baseline
  is before.sqlite3 only; missing field data must not fall back to GIS/history.
  Historical accepted items acknowledge field changes but never add targets.
  Missing after allocations still come from the current field route index.
- Tag newly captured/accepted work and explicit dispositions with source_kind
  before. Untagged/GIS captures cannot drive change notifications or review
  tokens. Retain legacy decisions only when their signature matches current
  field evidence (or a proven field acceptance); new field decisions keep stale
  guards. Preserve stored history, drawings, topology, exclusions and approvals.
- Work-related labels say 현장반영 도면 explicitly. Keep GIS reference/survey,
  copying, mandatory-completion and connection policies unchanged. Run
  check_work_basis.py including its actual Windows work list/progress/counter/
  clipboard/CSV/print gate, existing work tests and full publication workflow.


- V109 temporary work eligibility supersedes V106 whole-ID ON: use physical
  field components with ON on a terminal cable slot (including RN end cables).
  Interior ON, disconnected same-token rows and isolated RN-port ON cannot
  supply the evidence. After signals never add/remove a field obligation.
- Match field endpoints by retained physical cable/number and endpoint IDs;
  allow a unique same-token number move only within that cable when the old
  slot is empty. Never guess by a cable name or endpoint node alone. Coalesce
  field halves only through actual after splices, retaining all source evidence.
  Missing/ambiguous positions and same-end number collisions remain unresolved.
- Physical temporary work rows use stable field endpoint keys for decisions;
  current temporary labels cannot resurrect old planner/work-list targets.
  Read-only inspection permits neutral temporary labels while retaining real-ID,
  signal, branch, endpoint and RN-port checks. It never rewrites a stored ID,
  signal or splice. Work-list signal/exports use field evidence; ordinary raw
  completion and general signal views retain their existing policies.
- Run check_field_work_endpoints.py including Windows one-row completion,
  remaining filter, counters, copy/CSV/print and undo, the updated eligibility
  and after-route gates, existing work/allocation tests and full release workflow.

- V110 handles only work rows whose after route is absent: explicit broken,
  exception and cancel statuses display 끊김, 예외 처리 and 해지 instead of 누락.
  Broken/cancel leave the connection denominator; exception follows accepted
  completion while physical_complete stays false. Keep reason rows in all-work
  lists/exports, excluding them from remaining-work filters and allocation demand.
  Signal exception and cancel_expected are not explicit status dispositions.
- Preserve last-allocation removal statuses (including an empty cleared status)
  in workflow_state.missing_work_status_v110 within the existing outer action
  transaction/history group. Undo/redo must restore this ledger atomically; do
  not let history pruning erase the only retained disposition. Read-only legacy
  recovery uses active-branch deletion records, excluding inherited field groups;
  current after status/clear takes priority over field fallback. Never recover
  targets from old GIS/accepted work lists or write during report generation.
- Keep explicit work decisions and stale guards, partial-route diagnostics,
  field-endpoint temporary eligibility and raw physical completion unchanged.
  Missing temporary records may follow retained field endpoint positions after
  a temporary ID change. The existing 연결 필요 restore action can override a
  handled missing status without inventing a physical connection.
- Run check_missing_work_status.py including last-annotation deletion, legacy
  recovery, clear-state negatives, history pruning/reopen, temporary ID changes,
  undo/redo and actual Windows lists, filters, totals, clipboard/CSV/print; run
  the existing work/planning/connection gates and full release workflow.

- V111 planning/drawing_tools.py owns custom top-toolbar preferences. The gear
  button is a separate, always-visible right-packed sibling of FlowToolbar;
  it must stay at the right edge through wrapping and an empty selection. Draw
  its native icon without relying on an installed emoji font. Keep existing
  stages, save/lock controls and lower utility/advanced tools accessible.
- App.drawing_tool_catalog exposes stable action IDs with callbacks to existing
  commands/current Store. Checkboxes and ordering remain a private editor draft
  until Apply. Cancel/Escape/X and reset-then-cancel cannot save or change the
  live toolbar. Preserve mode, selection, topology, history and editor drafts.
- Save only local/account data/drawing_tools.json using atomic replacement,
  separate from SQLite/scenario/cloud drawing bundles. Preserve explicit empty
  choices, drop stale/duplicate IDs, and append new catalog actions unchecked.
  A failed preference write must retain the old file and live toolbar. Keep
  live mode styles, error counts and advanced-tools toggle text in sync.
- Run check_drawing_tools.py's Windows actual gear/check/reorder/apply/cancel,
  defaults/all/empty/narrow layouts, action callbacks, unsaved cable inputs,
  disk failure and restart/project persistence checks; inspect its synthetic
  screenshots and run the existing complete Windows release workflow.

- V112 supersedes V111's fixed lower utility toolbar: show only the configured
  drawing toolbar and right-edge gear, with no duplicate row, separator or gap
  before the canvas. Keep saved V111 action IDs, selection and order unchanged.
  Utility actions stay selectable through the catalog; the file menu belongs to
  App so rebuilding/removing its optional button cannot destroy the menu. The
  optional advanced panel opens only through its selected action or explicit API.
- Adapt existing identity/save/desktop gates to the selected toolbar actions.
  Check exact toolbar-to-canvas adjacency, empty/all/restarted layouts and the
  existing complete Windows suite; inspect the synthetic single-toolbar image.

- V113 CoreWorklistCopy owns read-only rectangle/row/column selection on the
  existing work-list SortableTreeview. Copy displayed values in current visible
  order using stable item IDs and quoted TSV; only whole-list copy adds headings.
  Keep native editor selection separate when a name draft exists. Range gestures
  must never retarget Apply, overwrite an Entry draft or write drawing/history.
- Clear range state before rebuilding reused row IDs and before sorting; preserve
  normal heading sorting in cell/row mode and native separator resizing. Scope
  Ctrl+C/A to the table, retain Entry shortcuts, and cancel paint/scroll timers on
  destruction. Test actual highlighted-cell mouse events, range/reverse/Shift,
  whole rows/columns, scroll edges, quotes/tabs/newlines, filters, locked data and
  narrow layout in check_worklist_range.py, plus the full Windows release gates.

- V114 planning/core_layout.py owns the modeless, live whole-drawing physical
  number map. Include every valid saved splice, anonymous connected slot and
  disconnected same-ID component; diagnose invalid endpoints without inventing
  edges. Use drawing-relative facility cards and exact positional pair lists.
  Keep all numbers visible when highlighting source and occupied target paths.
- Same-cable reviewed move/exchange preserves all five core fields, both-end
  splice partners and occupant exclusion keys. Retain fixed-slot/ID reservations,
  baseline drawings, locks, stale/generation guards, pre-commit backup, one undo
  group and transaction rollback. The label 후도면 선번 연결도 변경 suppresses
  automatic same-ID reconnection. Projection never writes data or history.
- Refresh via App.refresh and a cancelled-on-close watcher. External edits
  invalidate previews while retaining target input and viewport. Preserve cable
  header drafts; refuse a move while identity/signal drafts for that cable exist.
  Keep Entry shortcuts, modeless access and toolbar preference defaults intact.
- Run check_core_layout.py's actual Windows click/preview/cancel/apply, two-path
  exchange, shared views, drafts, polling, undo/redo, lock, resize, temporary-ID
  search and cleanup gate, inspect the synthetic screenshot, then complete the
  existing Windows suite and public release/manifest/launcher verification.

- V115 reserves the core-layout bottom action controls and notice before packing
  the scrollable ledger. Assert both horizontal and vertical client containment,
  mapped controls and actual compact-window Apply clicks; inspecting only x
  bounds misses buttons packed below the visible screen. Preview table selection
  and colors follow the projected source/target, without retargeting the sealed
  edit. Inspect full and compact synthetic screenshots before reporting delivery.

- V116 AfterPlanDialog checks the stage in __new__, before allocating a Tk
  widget. A blocked constructor returns None; never return early from __init__
  and leak a widget lacking _w to a Tcl button callback. Show the existing
  creation/switch guidance without creating a scenario or touching field data.
- Run check_after_workbench_entry.py's real Tcl conversion and Windows repeated
  mainloop/button gates for all three entry points, no after snapshot, drafts,
  unchanged history, explicit after creation and a saved-after/current-field
  case. Keep normal after-workbench and full Windows release gates intact.
