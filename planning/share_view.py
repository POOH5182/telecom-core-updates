"""V327: 공유 도면 (shared drawings) — the pieces both HTML pages use.

- 「👥 공유」 창: 주인 · 함께 쓰는 사람 (빼기 / 나가기) · 사람 추가 (별칭으로 고르기) ·
  고친 기록 (누가 · 언제 · 무엇을).
- 내 별칭 (도면 목록): the name other people see when they share.
- 작업도면 띠: while someone else edits, this PC is 보기 전용; when that person
  closes the program the strip offers 「✏ 편집 시작」.

The page must define api(name, body) -> JSON, esc(text) and toast/say.
Routes: share {op: state|info|people|add|remove|nickname|seen}, take_edit.
"""

SHARE_CSS = r'''
.sh-back{position:fixed;inset:0;background:rgba(15,23,42,.45);display:none;align-items:flex-start;justify-content:center;z-index:9000;padding-top:6vh}
.sh-back.on{display:flex}
.sh-box{background:#fff;color:#0f172a;border-radius:14px;box-shadow:0 20px 50px rgba(15,23,42,.35);width:min(640px,94vw);max-height:84vh;display:flex;flex-direction:column;font-size:13px}
.sh-box h3{margin:0;padding:14px 18px;border-bottom:1px solid #e5eaf2;font-size:15px;display:flex;gap:8px;align-items:center}
.sh-box h3 small{color:#64748b;font-weight:500;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sh-box h3 .x{margin-left:auto;border:none;background:none;font-size:18px;cursor:pointer;color:#64748b}
.sh-body{padding:12px 18px;overflow:auto}
.sh-sec{margin:4px 0 14px}.sh-sec b.t{display:block;font-size:12px;color:#475569;margin-bottom:6px}
.sh-row{display:flex;align-items:center;gap:8px;padding:6px 8px;border:1px solid #eef2f7;border-radius:8px;margin-bottom:4px}
.sh-row .n{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sh-tag{font-size:10.5px;font-weight:700;border-radius:999px;padding:1px 8px;background:#e0ecff;color:#1e40af}
.sh-tag.own{background:#fef3c7;color:#92400e}.sh-tag.lock{background:#fee2e2;color:#991b1b}
.sh-btn{border:1px solid #dbe3ee;background:#fff;border-radius:7px;padding:5px 10px;font:inherit;font-size:12px;cursor:pointer}
.sh-btn:hover{background:#f1f5fb}.sh-btn.p{background:#2563eb;border-color:#2563eb;color:#fff}.sh-btn.r{color:#b91c1c;border-color:#f3c4c4}
.sh-btn:disabled{opacity:.5;cursor:default}
.sh-add{display:flex;gap:6px}.sh-add select{flex:1;border:1px solid #dbe3ee;border-radius:7px;padding:6px 8px;font:inherit}
.sh-log{width:100%;border-collapse:collapse;font-size:12px}
.sh-log td{border-bottom:1px solid #f1f5f9;padding:5px 6px;vertical-align:top}
.sh-log td.w{white-space:nowrap;color:#64748b}.sh-log td.p{white-space:nowrap;font-weight:600}
.sh-note{color:#64748b;font-size:11.5px;line-height:1.6;padding:10px 18px;border-top:1px solid #e5eaf2;background:#fafcff;border-radius:0 0 14px 14px}
.sh-msg{min-height:18px;color:#334155;margin-top:6px}.sh-msg.bad{color:#b91c1c;font-weight:600}
.sh-strip{display:none;align-items:center;gap:10px;background:#fff4e5;border-bottom:1px solid #f3c98b;color:#7a4300;padding:6px 16px;font-size:12.5px;font-weight:600}
.sh-strip.on{display:flex}.sh-strip.free{background:#e8f7ee;border-color:#9fd8b4;color:#14532d}
.sh-strip button{margin-left:6px;background:#16a34a;color:#fff;border:none;border-radius:7px;padding:5px 14px;font:inherit;font-weight:700;cursor:pointer}.sh-strip button:hover{background:#15803d}.sh-strip button:disabled{opacity:.6}
.sh-nick{display:flex;gap:8px;align-items:center;background:#fff;border:1px solid #dbe3ee;border-radius:12px;padding:10px 14px;margin-bottom:14px}
.sh-nick input{flex:0 1 220px;border:1px solid #dbe3ee;border-radius:7px;padding:6px 9px;font:inherit}
.sh-nick small{color:#64748b}
'''

SHARE_HTML = r'''
<div class="sh-back" id="shBack"><div class="sh-box" role="dialog" aria-modal="true">
<h3>👥 도면 공유 <small id="shName"></small><button class="x" id="shClose" title="닫기">✕</button></h3>
<div class="sh-body" id="shBody">불러오는 중…</div>
<div class="sh-note">주인과 공유받은 사람 모두 다른 사람을 추가할 수 있어요 (관리자 승인을 받은 사람만). 한 번에 한 명만 고칠 수 있고, 그동안 다른 사람은 보기만 돼요. 고치던 사람이 프로그램을 닫으면 바로 다른 사람이 쓸 수 있어요 (프로그램이 갑자기 꺼졌으면 3분 뒤).</div>
</div></div>
'''

SHARE_JS = r'''
const shareApi=(op,b)=>api('share',Object.assign({op},b||{}));
const shWhen=t=>{if(!t)return'';const d=new Date(t);if(isNaN(d))return String(t).slice(0,16).replace('T',' ');const p=n=>String(n).padStart(2,'0');return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`};
let shId=null,shName='',shPeople=null;
function shMsg(t,bad){const m=document.getElementById('shMsg');if(m){m.textContent=t||'';m.className='sh-msg'+(bad?' bad':'')}}
async function openSharePanel(id,name){
  shId=id;shName=name||'';document.getElementById('shName').textContent=shName?'「'+shName+'」':'';
  document.getElementById('shBack').classList.add('on');document.getElementById('shBody').innerHTML='불러오는 중…';
  await shLoad();
}
function closeSharePanel(){document.getElementById('shBack').classList.remove('on');shId=null;if(typeof onShareClosed==='function')onShareClosed()}
async function shLoad(){
  const body=document.getElementById('shBody');
  let info,people;
  try{const r=await shareApi('info',{id:shId});if(!r.ok){body.innerHTML=`<div class="sh-msg bad">${esc(r.error||'불러오지 못했어요')}</div>`;return}info=r.value||{}}
  catch(e){body.innerHTML='<div class="sh-msg bad">프로그램과 연결이 끊겼어요</div>';return}
  if(!info.saved){body.innerHTML='<div class="sh-msg">이 도면은 아직 서버에 저장되지 않았어요. 잠시 뒤 다시 열어 주세요.</div>';return}
  try{if(!shPeople){const r=await shareApi('people');shPeople=r.ok?(r.value||[]):[]}}catch(e){shPeople=[]}
  people=shPeople;
  const inIds=new Set((info.members||[]).map(m=>m.user_id));
  const left=people.filter(p=>!inIds.has(p.user_id)&&p.nickname!==undefined);
  let h=`<div class="sh-sec"><b class="t">지금 쓰는 사람</b>${info.lock_email?`<div class="sh-row"><span class="n">✏ ${esc(info.lock_email)}</span><span class="sh-tag lock">${info.lock_mine?'나 (이 PC)':'사용 중'}</span></div>`:'<div class="sh-row"><span class="n" style="color:#64748b">아무도 안 쓰고 있어요</span></div>'}</div>`;
  h+=`<div class="sh-sec"><b class="t">함께 쓰는 사람</b><div class="sh-row"><span class="n">${esc(info.owner_email||'')}</span><span class="sh-tag own">주인</span>${info.mine?'<span class="sh-tag">나</span>':''}</div>`;
  h+=(info.members||[]).map(m=>`<div class="sh-row"><span class="n">${esc(m.email)}</span>${m.me?'<span class="sh-tag">나</span>':''}<span style="color:#94a3b8;font-size:11px">${esc(shWhen(m.added_at))} 추가</span>${m.me?`<button class="sh-btn r" data-rm="${esc(m.user_id)}" data-me="1">나가기</button>`:(info.mine?`<button class="sh-btn r" data-rm="${esc(m.user_id)}">빼기</button>`:'')}</div>`).join('');
  if(!(info.members||[]).length)h+='<div style="color:#64748b;font-size:12px;padding:2px 4px">아직 아무와도 공유하지 않았어요.</div>';
  h+=`</div><div class="sh-sec"><b class="t">사람 추가 (별칭으로 고르기)</b><div class="sh-add"><select id="shPick"><option value="">— 사람 고르기 (${left.length}명) —</option>${left.map(p=>`<option value="${esc(p.user_id)}">${esc(p.nickname||'(별칭 없음)')} · ${esc(p.hint||'')}</option>`).join('')}</select><button class="sh-btn p" id="shAdd">추가</button></div><div class="sh-msg" id="shMsg"></div>${people.length?'':'<div style="color:#64748b;font-size:12px">승인된 다른 사용자가 아직 없어요. 상대가 먼저 Google로 로그인하고 관리자 승인을 받아야 해요.</div>'}</div>`;
  const log=info.edits||[];
  h+=`<div class="sh-sec"><b class="t">고친 기록 (누가 · 언제 · 무엇을) · 최근 ${log.length}건</b>${log.length?`<table class="sh-log">${log.map(e=>`<tr><td class="w">${esc(shWhen(e.at))}</td><td class="p">${esc(e.email)}</td><td>${e.kind==='share'?'👥 ':''}${esc(e.note||(e.kind==='save'?'저장':''))}${e.kind==='save'&&e.revision?` <span style="color:#94a3b8">· 버전 ${esc(e.revision)}</span>`:''}</td></tr>`).join('')}</table>`:'<div style="color:#64748b;font-size:12px">아직 기록이 없어요. 이제부터 저장할 때마다 남아요.</div>'}</div>`;
  const body2=document.getElementById('shBody');body2.innerHTML=h;
  const add=document.getElementById('shAdd');
  add.onclick=async()=>{const uid=document.getElementById('shPick').value;if(!uid){shMsg('추가할 사람을 고르세요.',true);return}
    add.disabled=true;shMsg('추가하는 중…');
    try{const r=await shareApi('add',{id:shId,user_id:uid});if(!r.ok){shMsg(r.error||'추가하지 못했어요',true);add.disabled=false;return}}catch(e){shMsg('프로그램과 연결이 끊겼어요',true);add.disabled=false;return}
    await shLoad();shMsg('추가했어요. 상대의 도면 목록에 바로 보여요.')};
  body2.querySelectorAll('[data-rm]').forEach(b=>b.onclick=async()=>{const me=!!b.dataset.me;
    if(!confirm(me?'이 도면 공유에서 나갈까요?\n내 도면 목록에서 사라져요 (이 PC의 작업은 삭제 보관함에 보관돼요).':'이 사람을 공유에서 뺄까요?\n그 사람의 도면 목록에서 사라져요.'))return;
    b.disabled=true;try{const r=await shareApi('remove',{id:shId,user_id:b.dataset.rm});if(!r.ok){shMsg(r.error||'빼지 못했어요',true);b.disabled=false;return}}catch(e){shMsg('프로그램과 연결이 끊겼어요',true);b.disabled=false;return}
    if(me){closeSharePanel();return}await shLoad();shMsg('뺐어요.')});
}
document.getElementById('shClose').onclick=closeSharePanel;
document.getElementById('shBack').onclick=e=>{if(e.target.id==='shBack')closeSharePanel()};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&shId)closeSharePanel()});
'''


def share_view_inject(page):
    """Put the share pieces into a page that has __SHARE_CSS__, __SHARE_HTML__, __SHARE_JS__."""
    return page.replace('__SHARE_CSS__', SHARE_CSS).replace('__SHARE_HTML__', SHARE_HTML).replace('__SHARE_JS__', SHARE_JS)
