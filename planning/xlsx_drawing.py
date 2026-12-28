"""V384: 전도면을 엑셀 도형으로 내보내기. V389: 지금 보고 있는 화면 그대로 (보기·보이는 상자·꺾인 선).

User (2026-12-23): 전도면 자체를 엑셀 형식으로. 연결상자는 글상자로 바꿔서 숫자를 넣고,
그걸 연결하는 선은 선(연결선)으로 만들어 이어 주기. 엑셀 파일 그대로.

The HTML page sends what it draws (함체, 케이블, 케이블 이름표, 철거·절단 표시, 전체 연결 상자,
상자끼리 잇는 선) in drawing units; this module writes a real .xlsx (standard library only:
zipfile + DrawingML) where every 함체·이름표·상자 is an Excel shape / text box and every
box-to-box line is an Excel connector glued to both boxes (stCxn/endCxn), so moving a box in
Excel keeps the line attached."""
import math as _xd_math
import re as _xd_re
import zipfile as _xd_zip
from datetime import datetime as _xd_dt
from io import BytesIO as _xd_BytesIO
from xml.sax.saxutils import escape as _xd_escape

XLSX_EMU=9525                     # 1 drawing unit = 1 screen pixel at 100 %
XLSX_COL_PX=64                    # column width 9.140625 (Calibri 11) = 64 px
XLSX_ROW_PX=20                    # row height 15 pt = 20 px
XLSX_MARGIN=60                    # empty pixels left / above the drawing
XLSX_TOP=40                       # room for the title row
XLSX_MAX_SHAPES=20000


def _xd_hex(value,default='000000'):
    text=str(value or '').strip().lstrip('#')
    if _xd_re.fullmatch(r'[0-9a-fA-F]{6}',text):return text.upper()
    if _xd_re.fullmatch(r'[0-9a-fA-F]{3}',text):return ''.join(ch*2 for ch in text).upper()
    m=_xd_re.fullmatch(r'\s*rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+).*',str(value or ''))
    if m:return ''.join(f'{max(0,min(255,int(v))):02X}' for v in m.groups())
    return default


def _xd_paint(value):
    """V577: SVG paint -> colour or None (none / transparent / url(#…) = no paint)."""
    text=str(value or '').strip().lower()
    if not text or text in ('none','transparent') or text.startswith('url('):return None
    return value


def _xd_num(value,default=0.0):
    try:
        out=float(value)
        return out if _xd_math.isfinite(out) else default
    except (TypeError,ValueError):return default


def _xd_text(value,limit=400):
    text=str(value if value is not None else '')
    text=_xd_re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',text)
    return _xd_escape(text[:limit],{'"':'&quot;',"'":'&apos;'})


class _XdSheet:
    """Collects DrawingML anchors; coordinates are drawing units shifted by (dx, dy)."""
    def __init__(self,dx,dy):
        self.dx=dx;self.dy=dy;self.next_id=2;self.parts=[];self.count=0

    def emu(self,x,y):
        return int(round((x+self.dx)*XLSX_EMU)),int(round((y+self.dy)*XLSX_EMU))

    @staticmethod
    def cell(emu,size_px):
        size=size_px*XLSX_EMU;index=max(0,int(emu//size));return index,int(emu-index*size)

    def anchor(self,x,y,cx,cy,body):
        col,colo=self.cell(x,XLSX_COL_PX);row,rowo=self.cell(y,XLSX_ROW_PX)
        col2,colo2=self.cell(x+cx,XLSX_COL_PX);row2,rowo2=self.cell(y+cy,XLSX_ROW_PX)
        self.parts.append(
            '<xdr:twoCellAnchor editAs="absolute">'
            f'<xdr:from><xdr:col>{col}</xdr:col><xdr:colOff>{colo}</xdr:colOff><xdr:row>{row}</xdr:row><xdr:rowOff>{rowo}</xdr:rowOff></xdr:from>'
            f'<xdr:to><xdr:col>{col2}</xdr:col><xdr:colOff>{colo2}</xdr:colOff><xdr:row>{row2}</xdr:row><xdr:rowOff>{rowo2}</xdr:rowOff></xdr:to>'
            f'{body}<xdr:clientData/></xdr:twoCellAnchor>')
        self.count+=1

    def new_id(self):
        value=self.next_id;self.next_id+=1;return value

    @staticmethod
    def line_xml(color,width,dash=False,head=None,tail=None,cap=None):
        color=_xd_paint(color)
        if not color:return '<a:ln><a:noFill/></a:ln>'
        out=f'<a:ln w="{int(max(0.25,width)*XLSX_EMU)}"'+(f' cap="{cap}"' if cap else '')+f'><a:solidFill><a:srgbClr val="{_xd_hex(color)}"/></a:solidFill>'
        if dash:out+=f'<a:prstDash val="{dash if isinstance(dash,str) else "dash"}"/>'
        out+='<a:round/>'
        if head:out+=f'<a:headEnd type="{head}" w="med" len="med"/>'
        if tail:out+=f'<a:tailEnd type="{tail}" w="med" len="med"/>'
        return out+'</a:ln>'

    @staticmethod
    def runs_xml(runs,size,bold=True,default='000000'):
        out=''
        for text,color in runs:
            if text=='':continue
            out+=(f'<a:r><a:rPr lang="ko-KR" altLang="en-US" sz="{int(size*100)}" b="{1 if bold else 0}"><a:solidFill><a:srgbClr val="{_xd_hex(color,default)}"/></a:solidFill>'
                  '<a:latin typeface="맑은 고딕"/><a:ea typeface="맑은 고딕"/></a:rPr>'
                  f'<a:t>{_xd_text(text)}</a:t></a:r>')
        return out

    def shape(self,name,x,y,w,h,geom='rect',fill=None,line=None,line_w=1.0,dash=False,paras=None,size=10,
              bold=True,text_box=False,adj=None,custom=None,head=None,tail=None):
        """Box shape. paras = [[(text, color), ...], ...] one list per line."""
        sid=self.new_id();ex,ey=self.emu(x,y);cx=max(1,int(round(w*XLSX_EMU)));cy=max(1,int(round(h*XLSX_EMU)))
        if custom:geo=custom
        else:geo=f'<a:prstGeom prst="{geom}"><a:avLst>'+(f'<a:gd name="adj" fmla="val {int(adj)}"/>' if adj is not None else '')+'</a:avLst></a:prstGeom>'
        fill=_xd_paint(fill)
        fill_xml=f'<a:solidFill><a:srgbClr val="{_xd_hex(fill)}"/></a:solidFill>' if fill else '<a:noFill/>'
        body=(f'<xdr:sp macro="" textlink=""><xdr:nvSpPr><xdr:cNvPr id="{sid}" name="{_xd_text(name,80)} {sid}"/>'
              +('<xdr:cNvSpPr txBox="1"/>' if text_box else '<xdr:cNvSpPr/>')+'</xdr:nvSpPr>'
              +f'<xdr:spPr><a:xfrm><a:off x="{ex}" y="{ey}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>{geo}{fill_xml}'
              f'{self.line_xml(line,line_w,dash,head,tail)}</xdr:spPr>')
        if paras:
            body+=('<xdr:txBody><a:bodyPr vertOverflow="overflow" horzOverflow="overflow" wrap="none" lIns="19050" tIns="0" rIns="19050" bIns="0" rtlCol="0" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
                   +''.join(f'<a:p><a:pPr algn="ctr"/>{self.runs_xml(p,size,bold)}<a:endParaRPr lang="ko-KR" altLang="en-US" sz="{int(size*100)}"/></a:p>' for p in paras)
                   +'</xdr:txBody>')
        body+='</xdr:sp>'
        self.anchor(ex,ey,cx,cy,body);return sid

    def path(self,name,points,color,width,dash=False,closed=False,fill=None,head=None,tail=None):
        """Free-form polyline (cables, X marks, polygons)."""
        pts=[(_xd_num(p[0]),_xd_num(p[1])) for p in points if isinstance(p,(list,tuple)) and len(p)>=2]
        if len(pts)<2:return None
        x0=min(p[0] for p in pts);y0=min(p[1] for p in pts);x1=max(p[0] for p in pts);y1=max(p[1] for p in pts)
        w=max(x1-x0,1.0);h=max(y1-y0,1.0);W=max(1,int(round(w*XLSX_EMU)));H=max(1,int(round(h*XLSX_EMU)))
        def pt(p):return f'<a:pt x="{int(round((p[0]-x0)*XLSX_EMU))}" y="{int(round((p[1]-y0)*XLSX_EMU))}"/>'
        cmds=f'<a:moveTo>{pt(pts[0])}</a:moveTo>'+''.join(f'<a:lnTo>{pt(p)}</a:lnTo>' for p in pts[1:])+('<a:close/>' if closed else '')
        custom=('<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/>'
                f'<a:pathLst><a:path w="{W}" h="{H}"'+('' if fill else ' fill="none"')+f'>{cmds}</a:path></a:pathLst></a:custGeom>')
        return self.shape(name,x0,y0,w,h,fill=fill,line=color,line_w=width,dash=dash,custom=custom,head=head,tail=tail)

    def connector(self,name,p1,p2,color,width,start=None,end=None,dash=False,head=None,tail=None):
        """Straight connector glued to shapes: start/end = (shape id, site idx)."""
        cid=self.new_id();x1,y1=self.emu(*p1);x2,y2=self.emu(*p2)
        ox,oy=min(x1,x2),min(y1,y2);cx,cy=abs(x2-x1),abs(y2-y1)
        flip=(' flipH="1"' if x2<x1 else '')+(' flipV="1"' if y2<y1 else '')
        glue=''
        if start:glue+=f'<a:stCxn id="{start[0]}" idx="{start[1]}"/>'
        if end:glue+=f'<a:endCxn id="{end[0]}" idx="{end[1]}"/>'
        body=(f'<xdr:cxnSp macro=""><xdr:nvCxnSpPr><xdr:cNvPr id="{cid}" name="{_xd_text(name,80)} {cid}"/>'
              f'<xdr:cNvCxnSpPr>{glue}</xdr:cNvCxnSpPr></xdr:nvCxnSpPr>'
              f'<xdr:spPr><a:xfrm{flip}><a:off x="{ox}" y="{oy}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
              f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>{self.line_xml(color,width,dash,head,tail)}</xdr:spPr></xdr:cxnSp>')
        self.anchor(ox,oy,max(cx,1),max(cy,1),body);return cid


def _xd_box_side(box,tx,ty):
    """Rectangle connection site facing (tx, ty): 0 top, 1 left, 2 bottom, 3 right, with its point."""
    x,y,w,h=box['x'],box['y'],box['w'],box['h'];dx=tx-x;dy=ty-y
    if abs(dx)*h>=abs(dy)*w:
        return (3,(x+w/2,y)) if dx>=0 else (1,(x-w/2,y))
    return (2,(x,y+h/2)) if dy>=0 else (0,(x,y-h/2))


def _xd_bounds(data):
    xs=[];ys=[]
    def rect(p):
        if isinstance(p,dict):
            x=_xd_num(p.get('x'));y=_xd_num(p.get('y'));xs.extend([x,x+_xd_num(p.get('w'))]);ys.extend([y,y+_xd_num(p.get('h'))])
    for n in data.get('nodes') or []:
        if not isinstance(n,dict):continue
        x=_xd_num(n.get('x'));y=_xd_num(n.get('y'));k=max(1.0,_xd_num(n.get('sc'),1));nw=max(60,_xd_num(n.get('nw'),60))
        xs+=[x-40*k,x+40*k,x-nw/2-10,x+nw/2+10];ys+=[y-40*k,y+70]
        rect(n.get('card'));[rect(p) for p in n.get('badges') or []]
    for c in data.get('cables') or []:
        if not isinstance(c,dict):continue
        for p in c.get('pts') or []:
            if isinstance(p,(list,tuple)) and len(p)>=2:xs.append(_xd_num(p[0]));ys.append(_xd_num(p[1]))
        [rect(p) for p in c.get('pills') or []]
    for b in data.get('boxes') or []:
        if not isinstance(b,dict):continue
        x=_xd_num(b.get('x'));y=_xd_num(b.get('y'));w=_xd_num(b.get('w'));h=_xd_num(b.get('h'))
        xs+=[x-w/2,x+w/2];ys+=[y-h/2,y+h/2]
    [rect(p) for p in data.get('pills') or []]
    if not xs:return 0.0,0.0
    return min(xs),min(ys)


def _xd_round_adj(rx,w,h):
    """roundRect corner (0..50000) from an SVG rx."""
    m=min(_xd_num(w,1),_xd_num(h,1))
    return int(max(0,min(50000,_xd_num(rx)/max(m,1)*100000)))


def _xd_pill(sh,name,p):
    """V577: a screen pill (rounded rect + text) at its drawn place and size; px font -> pt."""
    w=_xd_num(p.get('w'));h=_xd_num(p.get('h'))
    if w<1 or h<1:return None
    sw=_xd_num(p.get('sw'))
    return sh.shape(name,_xd_num(p.get('x')),_xd_num(p.get('y')),w,h,geom='roundRect',adj=_xd_round_adj(p.get('rx'),w,h),
                    fill=p.get('fill') or None,line=(p.get('stroke') or None) if sw>0 else None,line_w=sw,dash=bool(p.get('dash')),
                    paras=[[(str(p.get('text') or ''),p.get('ink') or '#ffffff')]],size=max(1.0,_xd_num(p.get('fs'),11)*0.75),text_box=True)


def drawing_xlsx(data,now=None):
    """Build the .xlsx bytes. Returns (bytes, summary dict)."""
    if not isinstance(data,dict):raise ValueError('내보낼 도면 내용이 없습니다.')
    nodes=[n for n in (data.get('nodes') or []) if isinstance(n,dict)]
    cables=[c for c in (data.get('cables') or []) if isinstance(c,dict)]
    boxes=[b for b in (data.get('boxes') or []) if isinstance(b,dict)]
    links=[l for l in (data.get('links') or []) if isinstance(l,dict)]
    leaders=[l for l in (data.get('leaders') or []) if isinstance(l,dict)]
    if not nodes and not cables:raise ValueError('도면에 함체·케이블이 없습니다.')
    if len(nodes)+len(cables)*3+len(boxes)+len(links)>XLSX_MAX_SHAPES:raise ValueError('도형이 너무 많아 엑셀로 만들 수 없습니다.')
    minx,miny=_xd_bounds(data)
    sh=_XdSheet(XLSX_MARGIN-minx,XLSX_MARGIN+XLSX_TOP-miny)
    # 1) cables (lines), then 철거 X / 절단 별
    for c in cables:
        pts=c.get('pts') or []
        sh.path('케이블 '+str(c.get('name') or ''),pts,c.get('color') or '#334155',_xd_num(c.get('w'),4),dash=bool(c.get('dash')))
        for m in c.get('marks') or []:
            if isinstance(m,dict):
                # V577: the mark as the screen drew it (rmFit spot, size at this zoom, its own colours)
                mx,my=_xd_num(m.get('x')),_xd_num(m.get('y'));f=max(0.2,_xd_num(m.get('s'),1));ink=m.get('ink') or '#111111'
                if m.get('kind')=='x':
                    d=10*f
                    for a,b in (((mx-d,my-d),(mx+d,my+d)),((mx-d,my+d),(mx+d,my-d))):sh.path('철거 테두리',[a,b],'#ffffff',10*f)
                    for a,b in (((mx-d,my-d),(mx+d,my+d)),((mx-d,my+d),(mx+d,my-d))):sh.path('철거',[a,b],ink,4.6*f)
                else:
                    star=[(mx+_xd_math.cos(-_xd_math.pi/2+k*_xd_math.pi/5)*(15*f if k%2==0 else 6.4*f),
                           my+_xd_math.sin(-_xd_math.pi/2+k*_xd_math.pi/5)*(15*f if k%2==0 else 6.4*f)) for k in range(10)]
                    sh.path('절단',star,m.get('edge') or '#111111',1.6*f,closed=True,fill=ink)
                continue
            if not isinstance(m,(list,tuple)) or len(m)<2:continue
            mx,my=_xd_num(m[0]),_xd_num(m[1])
            if c.get('mark')=='star':
                sh.shape('절단',mx-12,my-12,24,24,geom='star5',fill=c.get('mark_fill') or '#ff1744',line='#111111',line_w=1.5)
            elif c.get('mark')=='x':
                sh.path('철거',[(mx-9,my-9),(mx+9,my+9)],c.get('mark_fill') or '#111111',3)
                sh.path('철거',[(mx-9,my+9),(mx+9,my-9)],c.get('mark_fill') or '#111111',3)
    # 2) cable name pills
    for c in cables:
        if isinstance(c.get('pills'),list):
            # V577: pills exactly as on screen (spec colour, size at this zoom, slid along the cable or hidden)
            for p in c['pills']:
                if isinstance(p,dict):_xd_pill(sh,'케이블 이름',p)
            continue
        lab=c.get('lab')
        if not isinstance(lab,(list,tuple)) or len(lab)<2 or not str(c.get('label') or ''):continue
        text=str(c.get('label'));w=max(40.0,len(text)*7.6+16);x,y=_xd_num(lab[0]),_xd_num(lab[1])
        sh.shape('케이블 이름',x-w/2,y-11,w,22,geom='roundRect',adj=50000,fill=c.get('label_fill') or '#475569',line='#ffffff',line_w=1.5,
                 paras=[[(text,'#ffffff')]],size=8.5)
    # 3) 함체 (symbol + name card on top)
    for n in nodes:
        x=_xd_num(n.get('x'));y=_xd_num(n.get('y'));name=str(n.get('name') or '')
        fill=n.get('fill') or '#ffffff';line=n.get('line') or '#1565c0'
        # V577: screen size of the symbol (zoomed out = 70% of the zoom), dashed ring for 임시·끝 미정·철거
        k=max(0.2,_xd_num(n.get('sc'),1)) if 'sc' in n else 1.0;dash=bool(n.get('dash'))
        sym_pt=_xd_num(n.get('sym_fs'),0)*0.75*k if n.get('sym_fs') else 12*k
        sym=[[(str(n.get('text')),n.get('text_fill') or '#ffffff')]] if str(n.get('text') or '') else None
        poly=n.get('poly')
        if n.get('open'):
            sh.shape('끝 미정',x-20*k,y-20*k,40*k,40*k,geom='ellipse',fill='#ffffff',line='#94a3b8',line_w=3*k,dash=True,paras=[[('?','#64748b')]],size=13*k)
        elif isinstance(poly,list) and len(poly)>=3:
            pp=[(x+(_xd_num(q[0])-x)*k,y+(_xd_num(q[1])-y)*k) for q in poly if isinstance(q,(list,tuple)) and len(q)>=2]
            if 'sc' in n:sh.path('함체 테두리',pp,'#ffffff',14*k,closed=True,fill='#ffffff')
            sh.path('함체 '+name,pp,line,(4.5 if 'sc' in n else 4)*k,dash='sysDash' if dash else False,closed=True,fill=fill)
            if sym:sh.shape('함체 글자',x-20*k,y-12*k,40*k,24*k,paras=sym,size=sym_pt)
        else:
            r=_xd_num(n.get('r'),28)*k
            if 'sc' in n:sh.shape('함체 테두리',x-r-7*k,y-r-7*k,2*r+14*k,2*r+14*k,geom='ellipse',fill='#ffffff')
            sh.shape('함체 '+name,x-r,y-r,2*r,2*r,geom='ellipse',fill=fill,line=line,line_w=_xd_num(n.get('ring'),5)*k,dash='sysDash' if dash else False,paras=sym,size=sym_pt)
            if n.get('cross'):
                d=11*k;sh.path('함체 X',[(x-d,y-d),(x+d,y+d)],line,4.5*k);sh.path('함체 X',[(x-d,y+d),(x+d,y-d)],line,4.5*k)
        card=n.get('card')
        if isinstance(card,dict) and name:
            # V577: the name card as drawn (measured width, size at this zoom, one or two lines, top bar, 철거 tag)
            cx=_xd_num(card.get('x'));cy=_xd_num(card.get('y'));cw=max(4.0,_xd_num(card.get('w'),60));ch=max(4.0,_xd_num(card.get('h'),26))
            fs=_xd_num(card.get('fs'),15)*0.75;tag=card.get('tag') if isinstance(card.get('tag'),dict) else None;tw=_xd_num(tag.get('w')) if tag else 0
            lines=[str(t) for t in (card.get('lines') or [name]) if str(t)] or [name]
            sh.shape('함체 이름',cx,cy,cw,ch,geom='roundRect',adj=_xd_round_adj(card.get('rx'),cw,ch),fill=card.get('fill') or '#ffffff',
                     line=card.get('stroke') or '#d5dde8',line_w=max(0.5,_xd_num(card.get('s'),1)))
            sh.shape('함체 이름',cx+tw,cy,cw-tw,ch,paras=[[(t,card.get('ink') or '#222222')] for t in lines],size=fs,text_box=True)
            bh=_xd_num(card.get('bar_h'),4)
            if bh>0:sh.shape('함체 이름 줄',cx,cy,cw,bh,fill=card.get('bar') or '#1565c0')
            if tag:
                s0=_xd_num(card.get('s'),1)
                sh.shape('철거',cx+5*s0,cy+ch/2-9*s0,tw-10*s0,18*s0,geom='roundRect',adj=33000,fill=tag.get('fill') or '#0f172a',
                         paras=[[(str(tag.get('text') or '철거'),'#ffffff')]],size=11*0.75*s0)
        elif name:
            lw=max(60.0,min(230.0,len(name)*13+22))
            sh.shape('함체 이름',x-lw/2,y+41,lw,26,geom='roundRect',adj=20000,fill=n.get('name_fill') or '#ffffff',line=n.get('border') or '#1565c0',line_w=1.2,
                     paras=[[(name,n.get('name_ink') or '#222222')]],size=9.5,text_box=True)
        for p in n.get('badges') or []:
            if isinstance(p,dict):_xd_pill(sh,'함체 표시',p)
    for p in data.get('pills') or []:
        if isinstance(p,dict):_xd_pill(sh,'경로 표시',p)
    # 4) 접속 보기 boxes on top (V550: the page puts them above everything); box-to-box connectors need the box ids: draw boxes first in a list, connectors after (Excel keeps glue by id)
    box_ids={};box_geo={}
    box_xml_start=len(sh.parts)
    for b in boxes:
        x=_xd_num(b.get('x'));y=_xd_num(b.get('y'));w=max(8.0,_xd_num(b.get('w'),30));h=max(8.0,_xd_num(b.get('h'),20))
        paras=[]
        for line in b.get('lines') or []:
            if isinstance(line,list):paras.append([(str(r[0]),r[1] if len(r)>1 else '#1d4ed8') for r in line if isinstance(r,(list,tuple)) and r])
        sid=sh.shape('연결상자',x-w/2,y-h/2,w,h,fill=b.get('fill') or '#ffffff',line=b.get('stroke') or '#1d4ed8',
                     line_w=_xd_num(b.get('sw'),1.4),paras=paras or [[('','#1d4ed8')]],size=max(5.0,min(400.0,_xd_num(b.get('fs'),10))),text_box=True)
        key=str(b.get('key') or sid);box_ids[key]=sid;box_geo[key]=dict(x=x,y=y,w=w,h=h)
    box_parts=sh.parts[box_xml_start:];del sh.parts[box_xml_start:]
    # connectors go under the boxes (same as the page)
    made_links=0
    for l in links:
        a=str(l.get('a') or '');b=str(l.get('b') or '')
        if a not in box_ids or b not in box_ids:continue
        A=box_geo[a];B=box_geo[b];color=l.get('color') or '#1d4ed8'
        pts=[(_xd_num(p[0]),_xd_num(p[1])) for p in (l.get('pts') or []) if isinstance(p,(list,tuple)) and len(p)>=2]
        if len(pts)>=3:
            # V389 (user: 보고 있는 화면 그대로): the same bent line as on screen (ㄱ자), arrows at both ends
            sh.path('연결선',pts,color,1.6,head='triangle',tail='triangle')
        else:
            sa,pa=_xd_box_side(A,B['x'],B['y']);sb,pb=_xd_box_side(B,A['x'],A['y'])
            if len(pts)==2:pa,pb=pts[0],pts[1]
            sh.connector('연결선',pa,pb,color,1.6,start=(box_ids[a],sa),end=(box_ids[b],sb),head='triangle',tail='triangle')
        made_links+=1
    for l in leaders:
        k=str(l.get('box') or '');to=l.get('to')
        if k not in box_ids or not isinstance(to,(list,tuple)) or len(to)<2:continue
        tx,ty=_xd_num(to[0]),_xd_num(to[1]);s,p=_xd_box_side(box_geo[k],tx,ty)
        fr=l.get('from')
        if isinstance(fr,(list,tuple)) and len(fr)>=2:p=(_xd_num(fr[0]),_xd_num(fr[1]))
        sh.connector('상자 표시선',p,(tx,ty),l.get('color') or '#dc2626',1.2,start=(box_ids[k],s),dash=True,tail='oval')
    sh.parts.extend(box_parts)
    summary=dict(nodes=len(nodes),cables=len(cables),boxes=len(boxes),links=made_links,shapes=sh.count)
    title=str(data.get('title') or '도면')
    stamp=(now or _xd_dt.now()).strftime('%Y-%m-%d %H:%M')
    zoom=int(max(10,min(400,round(100/max(0.25,_xd_num(data.get('zoom'),1))))))
    return _xd_package(title,f'{title} · {stamp} · 함체 {len(nodes)} · 케이블 {len(cables)} · 연결상자 {len(boxes)} · 연결선 {made_links}',sh,zoom),summary


def _xd_package(sheet_title,caption,sh,zoom=85):
    sheet_name=_xd_re.sub(r'[\[\]\*\?/\\:]','_',sheet_title)[:31] or '전도면'
    ns_main='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    ns_r='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    ns_pr='http://schemas.openxmlformats.org/package/2006/relationships'
    files={}
    files['[Content_Types].xml']=('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>'
        '</Types>')
    files['_rels/.rels']=(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{ns_pr}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    files['xl/workbook.xml']=(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="{ns_main}" xmlns:r="{ns_r}">'
        f'<bookViews><workbookView/></bookViews><sheets><sheet name="{_xd_text(sheet_name,31)}" sheetId="1" r:id="rId1"/></sheets></workbook>')
    files['xl/_rels/workbook.xml.rels']=(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{ns_pr}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
    files['xl/styles.xml']=(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="{ns_main}">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font><font><b/><sz val="12"/><name val="Calibri"/><family val="2"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    files['xl/worksheets/sheet1.xml']=(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="{ns_main}" xmlns:r="{ns_r}">'
        f'<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView workbookViewId="0" showGridLines="0" zoomScale="{zoom}" zoomScaleNormal="{zoom}"/></sheetViews>'
        '<sheetFormatPr defaultRowHeight="15" customHeight="1"/>'
        '<cols><col min="1" max="16384" width="9.140625" customWidth="1"/></cols>'
        f'<sheetData><row r="1"><c r="A1" t="inlineStr" s="1"><is><t>{_xd_text(caption)}</t></is></c></row></sheetData>'
        '<pageMargins left="0.3" right="0.3" top="0.3" bottom="0.3" header="0.2" footer="0.2"/>'
        '<pageSetup paperSize="9" orientation="landscape" fitToWidth="1" fitToHeight="1"/><drawing r:id="rId1"/></worksheet>')
    files['xl/worksheets/_rels/sheet1.xml.rels']=(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{ns_pr}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/></Relationships>')
    files['xl/drawings/drawing1.xml']=('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        +''.join(sh.parts)+'</xdr:wsDr>')
    buf=_xd_BytesIO()
    with _xd_zip.ZipFile(buf,'w',_xd_zip.ZIP_DEFLATED) as z:
        for name in ('[Content_Types].xml','_rels/.rels','xl/workbook.xml','xl/_rels/workbook.xml.rels','xl/styles.xml',
                     'xl/worksheets/sheet1.xml','xl/worksheets/_rels/sheet1.xml.rels','xl/drawings/drawing1.xml'):
            z.writestr(name,files[name].encode('utf-8'))
    return buf.getvalue()


XLSX_VIEW_NAMES={'before':'전도면','after':'후도면','during':'전+후도면'}


def drawing_xlsx_name(drawing,now=None,view='before'):
    base=_xd_re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',str(drawing or '').strip())[:60].strip(' .') or '도면'
    label=XLSX_VIEW_NAMES.get(view,'전도면').replace('+','_')
    return f'{base}_{label}_{(now or _xd_dt.now()).strftime("%y%m%d_%H%M%S")}.xlsx'
