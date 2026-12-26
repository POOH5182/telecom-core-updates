"""V199: one click on a cable shows where all of its cores go.

Read-only. Every used number of the clicked cable is followed along its saved
splices (plus the same-ID pieces the one-core highlight also shows). Only the
route ends are counted: at each end facility, how many of this cable's cores
arrive there. Ends that stop at an enclosure without a splice are counted
separately as 미접속. No per-core details are drawn; V201: clicking an end
label lists which numbers of the clicked cable arrive there (ends[i]['cores']).
"""

CABLE_OVERVIEW_ROUTE_COLOR='#ff7a00'
CABLE_OVERVIEW_SELF_COLOR='#7c3aed'
CABLE_OVERVIEW_ARRIVE_COLOR='#1565c0'
CABLE_OVERVIEW_STOP_COLOR='#c62828'


def _overview_end_title(net,part,nid,fallback):
    """Which cable number (or RN port) of the route ends at this facility."""
    for slot in part['slots']:
        if slot[0]=='PORT:'+nid:return net.title(slot)
        cable=net.cables.get(slot[0])
        if cable and nid in (cable.get('n1id'),cable.get('n2id')) and not any(n==nid for n,_ in net.links.get(slot,())):
            return net.title(slot)
    return str(fallback)


def _overview_temporary_free(audit,part,slot):
    """V359 (user: 임시코어는 중간중간 끊겨도 되는 코어): a 임시코어 end that stops without a
    splice is not 끊김 / 미접속 (no red box, no red number, not counted)."""
    row=audit['rows'].get(slot) or {}
    if str(row.get('core_id') or '').strip().startswith('임시-'):return True
    return bool(part.get('temp_ids')) and not part.get('real_ids')


def cable_route_overview(store,cable_id):
    audit=field_slot_audit(store);net=audit['net'];cable_id=str(cable_id)
    seeds=sorted(s for s in audit['by_slot'] if s[0]==cable_id)
    arrive=defaultdict(dict);stop=defaultdict(dict);cables={cable_id}
    # V278: which number of every route cable each clicked-cable number rides on
    # (other cable id -> sorted [clicked number, that cable's number] pairs).
    pairs=defaultdict(set)
    # V279 (user drawing): every splice on the route, per enclosure, between two cables
    # -> (node, cable x, cable y) -> {(x number, y number)}; drawn as number boxes + arrow.
    joins=defaultdict(lambda:defaultdict(set))
    # V284 (user: 코어가 전부 이어지지 않는 건 빨간색): seeds that stop somewhere unspliced, and where
    bad_seeds=set();stops=defaultdict(set)
    for seed in seeds:
        comp=audit['by_slot'][seed];comps={comp['key']:comp}
        # Same pieces the one-core highlight shows: equal 임시 IDs and real IDs.
        comps.update(same_temporary_components(audit,[comp]))
        for cid in comp['real_ids']:
            for other in audit['by_id'].get(cid,()):comps[other['key']]=other
        for part in comps.values():
            cables.update(s[0] for s in part['slots'] if s[0] in net.cables)
            for slot in part['slots']:
                for nid,other in net.links.get(slot,()):
                    if slot[0] in net.cables and other[0] in net.cables and slot[0]!=other[0]:
                        x,y=(slot,other) if str(slot[0])<str(other[0]) else (other,slot)
                        try:joins[(nid,x[0],y[0])][(int(x[1]),int(y[1]))].add(seed)
                        except (TypeError,ValueError):pass
                if slot[0]==cable_id or slot[0] not in net.cables:continue
                try:pairs[slot[0]].add((int(seed[1]),int(slot[1])))
                except (TypeError,ValueError):continue
            for nid,title in part['ends']:arrive[nid].setdefault(seed,_overview_end_title(net,part,nid,title))
            for nid,slot in part['free']:
                row=audit['rows'].get(slot)
                if core_connection_exempt(row) and not core_signal_off(row):continue
                if _overview_temporary_free(audit,part,slot):continue
                stop[nid].setdefault(seed,net.title(slot))
                bad_seeds.add(seed)
                if slot[0] in net.cables:
                    try:stops[(nid,slot[0])].add((int(slot[1]),seed))
                    except (TypeError,ValueError):pass
    def name(nid):return str((net.nodes.get(nid) or {}).get('name') or nid)
    ends=[]
    for nid in sorted(set(arrive)|set(stop),key=lambda n:(name(n),n)):
        if nid not in net.nodes:continue
        come=len(arrive.get(nid,()));left=len(stop.get(nid,()))
        parts=[f'{come}코어 도착'] if come else []
        if left:parts.append(f'미접속 {left}코어')
        cores=[]
        for state,found in (('도착',arrive.get(nid,{})),('미접속',stop.get(nid,{}))):
            for seed,where in sorted(found.items()):
                row=audit['rows'].get(seed) or {}
                cores.append(dict(number=int(seed[1]),core_id=str(row.get('core_id') or '').strip(),detail=str(row.get('detail') or '').strip(),
                                  signal=str(row.get('signal') or ''),state=state,end=str(where)))
        ends.append(dict(node_id=nid,name=name(nid),arrive=come,stop=left,cores=cores,
                         color=CABLE_OVERVIEW_STOP_COLOR if left and not come else CABLE_OVERVIEW_ARRIVE_COLOR,
                         fill='#fff1f2' if left and not come else '#eef6ff',
                         text=name(nid)+'\n'+' · '.join(parts)))
    colors={c:CABLE_OVERVIEW_ROUTE_COLOR for c in cables}
    colors[cable_id]=CABLE_OVERVIEW_SELF_COLOR
    cable=net.cables.get(cable_id) or {}
    label=str(cable.get('cable_id') or cable.get('spec') or '케이블')
    if seeds:
        summary=f'{label} · 사용 코어 {len(seeds)}개 경로 표시 · 말단 {sum(1 for e in ends if e["arrive"])}곳'
        stopped=sum(1 for e in ends if e['stop'])
        if stopped:summary+=f' · 미접속 {stopped}곳'
        summary+=' · 케이블 창에서 코어를 고르면 그 코어만 표시'
    else:summary=f'{label} · 사용 중인 코어가 없습니다'
    nums={str(c):[list(x) for x in sorted(v)] for c,v in pairs.items() if c in cables}
    # Arrows point away from the clicked cable (cable hops counted over the route joins).
    hop={cable_id:0};todo=[cable_id];adj=defaultdict(set)
    for _,x,y in joins:adj[x].add(y);adj[y].add(x)
    while todo:
        c=todo.pop(0)
        for o in adj[c]:
            if o not in hop:hop[o]=hop[c]+1;todo.append(o)
    splices=[]
    for (nid,x,y),found in sorted(joins.items(),key=lambda kv:(str(kv[0][0]),str(kv[0][1]),str(kv[0][2]))):
        rows=sorted((a,b,1 if seeds_of&bad_seeds else 0) for (a,b),seeds_of in found.items())
        if hop.get(y,99)<hop.get(x,99):x,y=y,x;rows=sorted((b,a,f) for a,b,f in rows)
        splices.append(dict(node=str(nid),frm=str(x),to=str(y),pairs=[list(v) for v in rows]))
    stop_list=[dict(node=str(nid),cable=str(cab),nums=sorted({n for n,_ in v})) for (nid,cab),v in sorted(stops.items(),key=lambda kv:(str(kv[0][0]),str(kv[0][1])))]
    bad_list=sorted(int(s[1]) for s in bad_seeds)
    return dict(cable_id=cable_id,seed_count=len(seeds),colors=colors,ends=ends,summary=summary,nums=nums,splices=splices,stops=stop_list,bad=bad_list)


def splice_overview(store):
    """V290 (user: 전체적인 코어경로 네모박스를 볼 수 있게): every splice between two cables in the
    drawing, per enclosure, in the same shape as cable_route_overview's splices/stops, so the page
    can show all number boxes at once (and the user can place them; positions are kept per box)."""
    audit=field_slot_audit(store);net=audit['net']
    comps={};bad=set()
    for comp in audit['by_slot'].values():comps[comp['key']]=comp
    stops=defaultdict(set)
    for comp in comps.values():
        for nid,slot in comp['free']:
            row=audit['rows'].get(slot)
            if core_connection_exempt(row) and not core_signal_off(row):continue
            if _overview_temporary_free(audit,comp,slot):continue
            bad.add(comp['key'])
            if slot[0] in net.cables:
                try:stops[(nid,slot[0])].add(int(slot[1]))
                except (TypeError,ValueError):pass
    joins=defaultdict(dict)
    for comp in comps.values():
        flag=1 if comp['key'] in bad else 0
        for slot in comp['slots']:
            for nid,other in net.links.get(slot,()):
                if slot[0] in net.cables and other[0] in net.cables and slot[0]!=other[0]:
                    x,y=(slot,other) if str(slot[0])<str(other[0]) else (other,slot)
                    try:joins[(nid,x[0],y[0])][(int(x[1]),int(y[1]))]=flag
                    except (TypeError,ValueError):pass
    splices=[dict(node=str(nid),frm=str(x),to=str(y),pairs=[[a,b,f] for (a,b),f in sorted(found.items())])
             for (nid,x,y),found in sorted(joins.items(),key=lambda kv:(str(kv[0][0]),str(kv[0][1]),str(kv[0][2])))]
    # V487 (user: 코어연결도 보기 때 RN 내부에서 나가는 코어도, 포트 상자는 RN 옆에서 시작): RN 포트 ↔ 케이블 연결 =
    # frm 'PORT:<RN id>' (번호 = 포트 순서), names = {순서: 포트 라벨}
    ports=defaultdict(dict);names=defaultdict(dict)
    for r in store.conn.execute("SELECT * FROM splices WHERE cable1_id LIKE 'PORT:%' OR cable2_id LIKE 'PORT:%'"):
        nid=str(r['node_id']);own='PORT:'+nid
        if str(r['cable1_id'])==own:pi,o=r['core1_index'],(str(r['cable2_id']),r['core2_index'])
        elif str(r['cable2_id'])==own:pi,o=r['core2_index'],(str(r['cable1_id']),r['core1_index'])
        else:continue
        if o[0] not in net.cables:continue
        try:pi=int(pi);on=int(o[1])
        except (TypeError,ValueError):continue
        comp=audit['by_slot'].get((o[0],on)) or audit['by_slot'].get((o[0],str(on)))
        ports[(nid,o[0])][(pi,on)]=1 if comp and comp['key'] in bad else 0
    for (nid,cab) in ports:
        if nid in names:continue
        for q in store.conn.execute('SELECT port_index,label FROM ports WHERE node_id=?',(nid,)):names[nid][str(q['port_index'])]=str(q['label'] or '')
    splices+=[dict(node=nid,frm='PORT:'+nid,to=cab,port=True,names=names.get(nid,{}),pairs=[[a,b,f] for (a,b),f in sorted(found.items())])
              for (nid,cab),found in sorted(ports.items())]
    stop_list=[dict(node=str(nid),cable=str(cab),nums=sorted(v)) for (nid,cab),v in sorted(stops.items(),key=lambda kv:(str(kv[0][0]),str(kv[0][1])))]
    return dict(splices=splices,stops=stop_list,count=len(splices))


def _number_ranges(nums):
    """[1,2,3,5,7,8] -> '1~3, 5, 7~8'."""
    nums=sorted(set(nums));out=[];i=0
    while i<len(nums):
        j=i
        while j+1<len(nums) and nums[j+1]==nums[j]+1:j+=1
        out.append(str(nums[i]) if i==j else f'{nums[i]}~{nums[j]}');i=j+1
    return ', '.join(out)


def node_core_destinations(store,node_id):
    """V410 (user: 함체를 클릭하면 함체에 붙은 케이블들의 코어들이 가는 내역 표시). Read-only.
    For every cable at the clicked enclosure (드랍 left out), every used number of that cable is
    followed AWAY from the enclosure, along saved splices (and the V401 끝단 virtual links the rest
    of the program uses), to where it ends. Per core: what it is joined to inside this enclosure
    (here) and the facility it reaches (dest) with 도착 (route end) / 미접속 (stops unspliced at a
    middle enclosure; 임시코어 = 임시 끝, not an error, V359). Cores are also grouped per destination.
    V413: route = {cable crossed: node it is entered from ('' when crossed both ways)} so the page can
    draw every attached cable's routes on the drawing (one colour per cable, flow away from the node)."""
    audit=field_slot_audit(store);net=audit['net'];node_id=str(node_id)
    if node_id not in net.nodes:raise ValueError('이 함체는 이 보기의 도면에 없어요.')
    def name(nid):return str((net.nodes.get(nid) or {}).get('name') or nid)
    def other_end(cable,nid):
        a,b=str(cable['n1id']),str(cable['n2id'])
        return b if a==nid else a
    def is_temp(slot):
        cid=str((audit['rows'].get(slot) or {}).get('core_id') or '').strip()
        return cid.startswith('임시-')
    result=[];total=0
    mine=[cid for cid,c in net.cables.items() if node_id in (str(c['n1id']),str(c['n2id'])) and str(c.get('spec') or '').strip()!='드랍']
    for cid in sorted(mine,key=lambda c:(name(other_end(net.cables[c],node_id)),str(net.cables[c].get('cable_id') or ''),str(c))):
        cable=net.cables[cid];far=other_end(cable,node_id)
        seeds=sorted(s for s in audit['by_slot'] if s[0]==cid)
        cores=[];groups={};route={}
        for seed in seeds:
            row=audit['rows'].get(seed) or {}
            here=[net.title(o) for n,o in net.links.get(seed,()) if str(n)==node_id]
            cur=seed;at=far;hops=1;seen={(seed,far)};state='도착';end_title='';steps=[(cid,node_id)];end_slot=seed
            while True:
                nxt=[o for n,o in net.links.get(cur,()) if str(n)==at]
                if not nxt:
                    node=net.nodes.get(at)
                    if node and cable_terminal(node,net.degree[at]):state='도착'
                    elif is_temp(cur):state='임시 끝'
                    else:state='미접속'
                    end_title=net.title(cur);end_slot=cur;break
                o=nxt[0]
                if o[0] not in net.cables:state='도착';end_title=net.title(o);end_slot=cur;break
                at2=other_end(net.cables[o[0]],at)
                if (o,at2) in seen or hops>400:state='순환';end_title=net.title(o);end_slot=cur;break
                seen.add((o,at2));steps.append((o[0],at));cur=o;at=at2;hops+=1
            core=dict(n=int(seed[1]),id=str(row.get('core_id') or '').strip(),detail=str(row.get('detail') or '').strip(),
                      signal=str(row.get('signal') or ''),here=here,dest=str(at),dest_name=name(at),state=state,end=end_title,hops=hops)
            cores.append(core)
            for x,frm in steps:
                if route.get(x,frm)!=frm:route[x]=''
                else:route[x]=frm
            # V481 (user: 경로끊김은 함체 왼쪽에서 끊긴 건지 오른쪽인지): a stop group is per incoming cable, with that cable's numbers
            core['in_cable']=str(end_slot[0]);core['end_n']=int(end_slot[1])
            gk=(str(at),state,'' if state=='도착' else core['in_cable'])
            g=groups.setdefault(gk,dict(node=str(at),name=name(at),state=state,nums=[],in_cable=gk[2],end_nums=[]))
            g['nums'].append(core['n']);g['end_nums'].append(core['end_n'])
        total+=len(cores)
        gl=sorted(groups.values(),key=lambda g:(g['state']!='도착',-len(g['nums']),g['name']))
        for g in gl:g['count']=len(g['nums']);g['text']=_number_ranges(g['nums'])
        result.append(dict(cable=str(cid),label=str(cable.get('cable_id') or cable.get('spec') or '케이블'),spec=str(cable.get('spec') or ''),
                           far=far,far_name=name(far),used=len(cores),groups=gl,cores=cores,
                           route={str(k):str(v) for k,v in route.items()}))
    return dict(node=node_id,name=name(node_id),cables=result,total=total)
