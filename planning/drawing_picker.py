"""V232: 도면 고르기 (HTML).

The program starts with only the HTML screen. When no drawing is open yet (cloud
login: the 「내 도면」 window used to pop up), or the open drawing cannot be shown
as a 작업도면 (임시도면 stage), the page server answers with this list instead.
The 작업도면 page links here with 「📂 도면 목록」 (/?t=..&pick=1).

Routes used: drawings (list + which one is open), open_drawing {id},
new_drawing {name}, delete_drawing {id} (V311), rename_drawing {id,name} (V607), test_drawing, switch {kind:'before'}, quit. (V364: show_app removed with the old program.)
"""


DRAWING_PICKER_HTML = r'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>도면 목록 · 통신 코어 도면</title>
<style>
:root{--navy:#0f1b2e;--navy-2:#16243d;--line:#dbe3ee;--ink:#0f172a;--ink-2:#334155;--ink-3:#64748b;--accent:#2563eb;--bg:#f3f6fa;--font:"Malgun Gothic","Apple SD Gothic Neo",system-ui,sans-serif}
*{box-sizing:border-box}html,body{margin:0;min-height:100%}
body{font-family:var(--font);background:var(--bg);color:var(--ink);font-size:13.5px}
button,input{font:inherit;color:inherit}button{cursor:pointer}
.tabs{display:flex;gap:4px;align-items:flex-end;padding:6px 16px 0;background:#0b1424;border-bottom:1px solid #1d2f4f}
.tab{background:transparent;border:1px solid transparent;border-bottom:none;color:#9fb2d3;border-radius:8px 8px 0 0;padding:6px 16px 7px;font-size:12.5px;font-weight:600}
.tab:hover{background:#16243d;color:#fff}.tab.on{background:var(--navy);border-color:#2f4a74;color:#fff;cursor:default}
.tab.quit{margin-left:auto;align-self:center;border:1px solid #5b2a2a;border-radius:6px;padding:4px 12px;margin-bottom:5px;color:#fecaca}
.tab.quit:hover{background:#7f1d1d;color:#fff}
header{background:var(--navy);color:#fff;padding:16px 24px;display:flex;align-items:center;gap:14px}
header b{font-size:18px;display:block}header small{color:#8ea3c4;font-size:11.5px}
main{max-width:920px;margin:22px auto;padding:0 16px}
.note{background:#fff7e6;border:1px solid #f3d19c;color:#7a4b00;border-radius:10px;padding:10px 14px;margin-bottom:14px;display:none;line-height:1.6}
.note button{margin-left:6px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 1px 2px rgba(15,23,42,.05);overflow:hidden}
.card h2{font-size:15px;margin:0;padding:14px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px}
.card h2 small{font-weight:500;color:var(--ink-3);font-size:12px}
.card h2 .r{margin-left:auto;display:flex;gap:6px}
.btn{border:1px solid var(--line);background:#fff;border-radius:7px;padding:7px 12px;font-size:12.5px}
.btn:hover{background:#f1f5fb}.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.primary:hover{background:#1d4ed8}
.btn.del{color:#b91c1c;border-color:#f3c4c4;background:#fff}.btn.del:hover{background:#fef2f2;border-color:#ef9a9a}
.delgap{width:62px}.btn:disabled{opacity:.5;cursor:default}
.search{padding:10px 16px;border-bottom:1px solid var(--line)}
.search input{width:100%;border:1px solid var(--line);border-radius:7px;padding:8px 10px}
ul{list-style:none;margin:0;padding:0;max-height:56vh;overflow:auto}
li{display:grid;grid-template-columns:1fr auto auto auto;gap:12px;align-items:center;padding:11px 16px;border-bottom:1px solid #eef2f7}
li:hover{background:#f7faff}
li .nm{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
li .meta{color:var(--ink-3);font-size:11.5px;white-space:nowrap}
.badge{display:inline-block;font-size:10.5px;font-weight:700;border-radius:999px;padding:2px 8px;margin-left:6px;vertical-align:1px}
.badge.open{background:#dcfce7;color:#166534}.badge.last{background:#e0ecff;color:#1e40af}.badge.local{background:#fef3c7;color:#92400e}
.empty{padding:28px 16px;color:var(--ink-3);text-align:center}
.new{display:flex;gap:8px;padding:12px 16px;border-top:1px solid var(--line);background:#fafcff}
.new input{flex:1;border:1px solid var(--line);border-radius:7px;padding:8px 10px}
.msg{margin:12px 2px;color:var(--ink-2);min-height:20px}.msg.bad{color:#b91c1c;font-weight:600}
.foot{color:var(--ink-3);font-size:11.5px;margin:14px 2px;line-height:1.6}
.badge.share{background:#ede9fe;color:#5b21b6}.badge.owner{background:#f1f5f9;color:#334155}.badge.lock{background:#fee2e2;color:#991b1b}
.btn.sh{color:#5b21b6;border-color:#d8ccfb}.btn.sh:hover{background:#f5f3ff}
li{grid-template-columns:1fr auto auto;cursor:pointer}
/* V364: click a row = select it; 공유·삭제 act on the selected row (buttons next to 새로고침). */
li.sel{background:#e8f0ff;box-shadow:inset 3px 0 0 var(--accent)}li.sel:hover{background:#e1ebff}
.hsep{width:1px;background:var(--line);margin:2px 4px}
__SHARE_CSS__
</style></head><body>
<nav class="tabs"><button class="tab on">📂 도면 목록</button><button class="tab quit" id="tabQuit">⏻ 프로그램 종료</button></nav>
<header><svg width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="#9cc0ff" stroke-width="1.8"><circle cx="7" cy="7" r="4"/><circle cx="23" cy="7" r="4"/><circle cx="7" cy="23" r="4"/><circle cx="23" cy="23" r="4"/><path d="M11 7h8M7 11v8M23 11v8M11 23h8"/></svg>
<div><b>도면 목록</b><small id="sub"></small></div></header>
<main>
<div class="note" id="note"></div>
<div class="sh-nick" id="nickBox" style="display:none"><b>내 별칭</b><input id="nick" maxlength="30" placeholder="예: 오렌지 · 김대리"><button class="btn" id="nickSave">저장</button><small id="nickNote">도면을 공유할 때 다른 사람에게 이 이름으로 보여요.</small></div>
<section class="card">
<h2>내 도면 <small id="count"></small><span class="r"><button class="btn" id="refresh">새로고침</button><button class="btn sh" id="selShare" disabled title="도면 줄을 먼저 누르세요">👥 공유</button><button class="btn sh" id="usersBtn" style="display:none" title="Google로 로그인한 사람 승인 · 차단 (관리자만)">👥 사용자 관리</button><button class="btn" id="selRen" disabled title="도면 줄을 먼저 누르세요">✏ 이름 바꾸기</button><button class="btn del" id="selDel" disabled title="도면 줄을 먼저 누르세요">🗑 삭제</button><span class="hsep"></span><button class="btn" id="test" title="여러 경우가 담긴 연습용 새 도면을 만들어 엽니다">🧪 테스트 도면</button><button class="btn" id="testBranch" title="함체 10개 · 3분기·4분기 · 중간 통과 · 고리 · 끊긴 코어 3개 예시 도면을 새로 만들어 엽니다">🧪 분기 예시 (10함체)</button></span></h2>
<div class="search"><input id="q" placeholder="도면 이름 찾기"></div>
<ul id="list"><li class="empty">목록 불러오는 중…</li></ul>
<div class="new"><input id="newName" maxlength="120" placeholder="새 도면 이름"><button class="btn" id="newBtn">새 도면 만들기</button></div>
</section>
<div class="msg" id="msg"></div>
<div class="foot">도면 줄을 누르면 그 도면이 골라지고, 「열기」를 눌러야 작업도면으로 들어가요. 줄을 고른 뒤 위쪽 「👥 공유」·「✏ 이름 바꾸기」(F2)·「🗑 삭제」를 누르면 그 도면에 적용돼요 (지금 열린 도면은 다른 도면을 먼저 연 뒤에 지워요). 지운 도면은 이 PC의 삭제 보관함에 보관돼요. 「👥 공유」로 다른 사람과 같이 쓸 수 있어요 (한 번에 한 명만 고치고, 그동안 다른 사람은 보기만).</div>
</main>
__SHARE_HTML__
<script id="meta" type="application/json">__META__</script>
<script>
const M=JSON.parse(document.getElementById('meta').textContent);
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let rows=[],state={},waiting=null,busy=false;
async function api(name,body){
  const opt={method:'POST',headers:{'X-Telecom-Token':M.token,'Content-Type':'application/json'},body:JSON.stringify(body||{})};
  const r=await fetch('/api/'+name,opt);return r.json();
}
function say(t,bad){const m=$('msg');m.textContent=t||'';m.className='msg'+(bad?' bad':'')}
__SHARE_JS__
function onShareClosed(){api('drawings',{refresh:true}).then(load).catch(()=>{})}
let nickShown=false;
function showNick(){if(!state.shares){$('nickBox').style.display='none';return}$('nickBox').style.display='flex';if(!nickShown){$('nick').value=state.nickname||'';nickShown=true}}
$('nickSave').onclick=async()=>{const v=$('nick').value.trim();$('nickSave').disabled=true;
  try{const r=await shareApi('nickname',{nickname:v});if(!r.ok){say(r.error||'저장하지 못했어요',true)}else{state.nickname=r.value.nickname;$('nick').value=r.value.nickname;say(r.value.nickname?`별칭을 「${r.value.nickname}」(으)로 저장했어요.`:'별칭을 지웠어요. 다른 사람에게는 이메일로 보여요.')}}
  catch(e){say('프로그램과 연결이 끊겼어요',true)}$('nickSave').disabled=false};
$('nick').onkeydown=e=>{if(e.key==='Enter')$('nickSave').click()};
/* V234: while this tab is open the program stays on. */
try{if(window.EventSource)new EventSource('/api/live?t='+encodeURIComponent(M.token))}catch(e){};
function workPage(){location.href='/?t='+encodeURIComponent(M.token)}
$('sub').textContent=(M.email?M.email+' · ':'')+(M.version||'');
if(M.reason){const n=$('note');n.style.display='block';n.innerHTML=esc(M.reason)+(M.gis?'<br><button class="btn primary" id="toBefore">현장반영으로 전환</button>':'');
  if(M.gis){$('toBefore').onclick=async()=>{if(!confirm('지금 도면을 현장반영(전도면)으로 전환할까요?\n임시도면 원본은 그대로 보관돼요.'))return;const r=await api('switch',{kind:'before'});say(r.ok?'전환했어요. 작업도면을 열어요…':(r.error||'전환하지 못했어요'),!r.ok);if(r.ok){if(r.started===false){setTimeout(workPage,300);return}waiting={name:state.current_name,kind:'before'};poll()}}}}
/* V311: one click opens; while it opens the button says so (no 2nd 「작업도면 보기」 click). */
function openBtn(r){
  if(waiting&&(waiting.id===r.id||(!waiting.id&&r.id===state.current)))return `<button class="btn primary" disabled>여는 중…</button>`;
  return `<button class="btn primary" data-open="${esc(r.id)}"${busy?' disabled':''}>${r.id===state.current&&state.can_view?'작업도면 보기':'열기'}</button>`;
}
let selId=null;
function selRow(){return rows.find(r=>r.id===selId)||null}
function canDel(r){return !!r&&r.id!==state.current&&!r.default&&r.mine!==false}
/* V607 도면 이름 바꾸기: 주인만 · PC 저장 방식은 열린 도면·기본 도면 빼고 */
function canRen(r){return !!r&&r.mine!==false&&!r.default&&!(state.pc&&r.id===state.current)}
function syncSel(){
  const r=selRow();if(!r)selId=null;
  const sh=$('selShare'),de=$('selDel'),rn=$('selRen');
  rn.disabled=!canRen(r)||busy;rn.title=!r?'도면 줄을 먼저 누르세요':(r.mine===false?'다른 사람 도면은 이름을 바꿀 수 없어요':(r.default?'기본 도면은 이름을 바꿀 수 없어요':(state.pc&&r.id===state.current?'지금 열린 도면은 다른 도면을 먼저 연 뒤에 바꿔요':`「${r.name}」 도면 이름을 바꿔요 (F2)`)));
  sh.style.display=state.shares?'':'none';
  sh.disabled=!r||!!r.local||busy;sh.title=!r?'도면 줄을 먼저 누르세요':(r.local?'PC에만 있는 도면은 서버에 올라간 뒤 공유할 수 있어요':`「${r.name}」 도면을 다른 사람과 같이 써요 · 고친 기록 보기`);
  de.disabled=!canDel(r)||busy;de.title=!r?'도면 줄을 먼저 누르세요':(r.id===state.current?'지금 열린 도면은 다른 도면을 먼저 연 뒤에 지워요':(r.default?'기본 도면은 지울 수 없어요':(r.mine===false?'다른 사람 도면은 지울 수 없어요':`「${r.name}」 도면을 지웁니다 (삭제 보관함에 보관)`)));
}
function render(){
  const q=$('q').value.trim().toLowerCase();const list=rows.filter(r=>!q||String(r.name).toLowerCase().includes(q));
  $('count').textContent=rows.length?`${rows.length}개`+(state.loading?' · 서버 목록 확인 중…':''):(state.loading?'서버 목록 확인 중…':'');
  if(!list.length){$('list').innerHTML=`<li class="empty">${rows.length?'찾는 도면이 없어요':(state.loading?'목록 불러오는 중…':'도면이 없어요. 아래에서 새 도면을 만들거나 🧪 테스트 도면을 눌러 보세요.')}</li>`;return}
  $('list').innerHTML=list.map(r=>`<li data-id="${esc(r.id)}"${r.id===selId?' class="sel"':''}><div class="nm">${esc(r.name)}${r.id===state.current?'<span class="badge open">지금 열림</span>':''}${r.id===state.last&&r.id!==state.current?'<span class="badge last">마지막으로 쓴 도면</span>':''}${r.local?'<span class="badge local">PC 저장 · 동기화 대기</span>':''}${r.owner?`<span class="badge owner">「${esc(r.owner)}」님 도면</span>`:(r.shared?'<span class="badge share">👥 공유 중</span>':'')}${r.lock?`<span class="badge lock">✏ 「${esc(r.lock)}」님 사용 중 · 열면 보기만</span>`:''}</div><div class="meta">${[r.updated?'마지막 수정 '+esc(r.updated):'',r.revision!=null&&r.revision!==''?'버전 '+esc(r.revision):''].filter(Boolean).join(' · ')}</div>${openBtn(r)}</li>`).join('');
  syncSel();
}
async function load(){
  try{const r=await api('drawings',{});if(!r.ok){say(r.error||'목록을 불러오지 못했어요',true);return}
    state=r.value;rows=state.rows||[];if(state.error)say(state.error,true);render();showNick();
    if(state.loading&&!waiting)setTimeout(load,1200);
  }catch(e){say('프로그램과 연결이 끊겼어요. 프로그램을 다시 실행하세요.',true)}
}
async function poll(){
  try{const r=await api('drawings',{});if(r.ok){state=r.value;rows=state.rows||rows;render();
      if(waiting&&!state.switching&&(state.can_view||!state.busy)&&((waiting.id&&state.current===waiting.id)||(waiting.name&&state.current_name===waiting.name)||(waiting.kind&&state.kind===waiting.kind))){
        if(state.can_view){say('열었어요. 작업도면으로 넘어가요…');setTimeout(workPage,300);return}
        say(state.reason||'이 도면은 아직 작업도면으로 볼 수 없어요.',true);waiting=null;busy=false;render();return}
      if(waiting&&state.refused&&state.refused.id===waiting.id&&!state.refused.notice){say(state.refused.text,true);waiting=null;busy=false;render();shareApi('seen').catch(()=>{});return}
      if(state.error&&waiting){say(state.error,true)}}
  }catch(e){}
  if(waiting)setTimeout(poll,700);
}
async function openIt(id){
  if(busy)return;if(id===state.current&&state.can_view){workPage();return}
  busy=true;waiting={id};render();say('도면을 여는 중… (서버에서 받는 데 몇 초 걸릴 수 있어요)');
  try{const r=await api('open_drawing',{id});if(!r.ok){say(r.error||'열지 못했어요',true);busy=false;waiting=null;render();return}
    waiting={id:r.id||id};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false;waiting=null;render()}
}
async function deleteIt(id){
  if(busy)return;const row=rows.find(r=>r.id===id);if(!row)return;
  if(!confirm(`「${row.name}」 도면을 지울까요?\n\n목록에서 사라지고, 같은 계정의 다른 PC 목록에서도 사라져요.\n전도면·후도면·전+후도면를 포함한 도면 전체가 대상이에요.\n이 PC의 작업 내용은 삭제 보관함에 보관돼요.`))return;
  busy=true;render();say(`「${row.name}」 도면을 지우는 중…`);
  try{const r=await api('delete_drawing',{id});
    if(!r.ok){say(r.error||'지우지 못했어요',true);busy=false;render();return}
    if(r.deleted){busy=false;rows=rows.filter(x=>x.id!==id);render();say(`「${row.name}」 도면을 지웠어요.`);load();return}
    waitDelete(id,row.name)}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false;render()}
}
async function renameIt(id){
  if(busy)return;const row=rows.find(r=>r.id===id);if(!row)return;
  const typed=prompt(`「${row.name}」 도면의 새 이름을 입력하세요. (최대 120자)`,row.name);if(typed==null)return;
  const name=typed.replace(/\s+/g,' ').trim();if(!name){say('새 도면 이름을 입력하세요.',true);return}
  if(name.length>120){say('도면 이름은 120자까지 쓸 수 있어요.',true);return}
  if(name===row.name){say('이름이 그대로예요.');return}
  if(rows.some(r=>r.id!==id&&r.name===name)&&!confirm(`같은 이름 「${name}」 도면이 이미 있어요. 그래도 이 이름으로 바꿀까요?`))return;
  busy=true;render();say(`「${row.name}」 → 「${name}」 이름 바꾸는 중…`);
  try{const r=await api('rename_drawing',{id,name});
    if(!r.ok){say(r.error||'이름을 바꾸지 못했어요',true);busy=false;render();return}
    if(r.done){busy=false;rows.forEach(x=>{if(x.id===id){x.name=r.name;if(r.id)x.id=r.id}});if(r.id&&selId===id)selId=r.id;render();say(`「${r.old||row.name}」 → 「${r.name}」 이름을 바꿨어요.`+(r.test?' (테스트 프로그램이라 이 PC에서만 바뀌어요)':''));load();return}
    waitRename(id,row.name,name)}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false;render()}
}
async function waitRename(id,old,name){
  try{const r=await api('drawings',{});if(r.ok){const d=r.value.rename;
      if(d&&d.id===id&&d.status==='done'){state=r.value;rows=state.rows||rows;busy=false;render();say(`「${old}」 → 「${name}」 이름을 바꿨어요.`);return}
      if(d&&d.id===id&&d.status==='failed'){state=r.value;rows=state.rows||rows;busy=false;render();say(d.error||'이름을 바꾸지 못했어요',true);return}}
  }catch(e){}
  setTimeout(()=>waitRename(id,old,name),700);
}
async function waitDelete(id,name){
  try{const r=await api('drawings',{});if(r.ok){const d=r.value.delete;
      if(d&&d.id===id&&d.status==='done'){state=r.value;rows=(state.rows||[]).filter(x=>x.id!==id);busy=false;render();say(`「${name}」 도면을 지웠어요.`);return}
      if(d&&d.id===id&&d.status==='failed'){state=r.value;rows=state.rows||rows;busy=false;render();say(d.error||'지우지 못했어요',true);return}}
  }catch(e){}
  setTimeout(()=>waitDelete(id,name),700);
}
/* V364: only 「열기」 opens; a row click just selects it. */
$('list').onclick=e=>{const li=e.target.closest('li[data-id]');if(li){selId=li.dataset.id;$('list').querySelectorAll('li.sel').forEach(x=>x.classList.remove('sel'));li.classList.add('sel');syncSel()}
  if(e.target.closest('button[disabled]'))return;const b=e.target.closest('[data-open]');if(b)openIt(b.dataset.open)};
initUsersButton($('usersBtn'));
$('selShare').onclick=()=>{const r=selRow();if(r&&!r.local)openSharePanel(r.id,r.name)};
$('selDel').onclick=()=>{const r=selRow();if(canDel(r))deleteIt(r.id)};
$('selRen').onclick=()=>{const r=selRow();if(canRen(r))renameIt(r.id)};
document.addEventListener('keydown',e=>{if(e.key==='F2'&&!/INPUT|TEXTAREA/.test((e.target||{}).tagName||'')){const r=selRow();if(canRen(r)){e.preventDefault();renameIt(r.id)}}});
$('q').oninput=render;$('refresh').onclick=async()=>{try{await api('drawings',{refresh:true})}catch(e){}load()};
$('newBtn').onclick=async()=>{const name=$('newName').value.trim();if(!name){say('새 도면 이름을 입력하세요.',true);$('newName').focus();return}
  if(busy)return;busy=true;say('새 도면을 만드는 중…');
  try{const r=await api('new_drawing',{name});if(!r.ok){say(r.error||'만들지 못했어요',true);busy=false;return}waiting={id:r.id,name:r.id?null:name};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}};
$('newName').onkeydown=e=>{if(e.key==='Enter')$('newBtn').click()};
$('test').onclick=async()=>{if(busy)return;if(!confirm('연습용 테스트 도면을 새로 만들어 열까요?\n지금 도면은 저장되고 목록에 그대로 남아요.'))return;busy=true;say('테스트 도면을 만드는 중…');
  try{const r=await api('test_drawing',{});if(!r.ok){say(r.error||'만들지 못했어요',true);busy=false;return}waiting={name:r.name};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}};
$('testBranch').onclick=async()=>{if(busy)return;if(!confirm('함체 10개 분기 예시 도면(3분기·4분기·중간 통과·고리·끊긴 코어 3개)을 새로 만들어 열까요?\n지금 도면은 저장되고 목록에 그대로 남아요.'))return;busy=true;say('분기 예시 도면을 만드는 중…');
  try{const r=await api('test_drawing',{kind:'branch'});if(!r.ok){say(r.error||'만들지 못했어요',true);busy=false;return}
    try{localStorage.setItem('workview.testguide',JSON.stringify({name:r.name,kind:r.kind,cases:r.cases,steps:r.steps}))}catch(e){}
    waiting={name:r.name};poll()}catch(e){say('프로그램과 연결이 끊겼어요',true);busy=false}};
$('tabQuit').onclick=async()=>{if(!confirm('프로그램을 종료할까요?\n도면은 저장되고 프로그램이 닫혀요.'))return;
  try{const r=await api('quit',{});if(!r.ok){say(r.error||'종료하지 못했어요',true);return}}catch(e){say('프로그램과 연결이 끊겼어요',true);return}
  document.body.innerHTML='<div style="display:grid;place-items:center;height:100vh;font-size:15px;color:#334155;text-align:center;line-height:1.7"><div><b style="font-size:18px">프로그램을 종료하고 있어요</b><br>서버 저장이 끝나면 닫혀요. 이 탭은 닫아도 돼요.</div></div>'};
load();
</script></body></html>'''


def drawing_picker_document(meta):
    """meta: {token, version, email, reason, gis}. Text values are escaped by the page."""
    data = html_view_json(dict(meta)).replace('</', '<\\/')
    return share_view_inject(DRAWING_PICKER_HTML).replace('__META__', data)
