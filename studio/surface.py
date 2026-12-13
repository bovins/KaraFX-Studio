"""DPI-independent shared desktop work surface."""
import functools
from PIL import Image, ImageDraw, ImageFont
from .editor import MODES,PRESETS
from .preview import COVER
from karafx.layout import fonts

BG='#101116'
PANEL='#1b1c23'
LINE='#32333e'
SOFT='#292b35'
MUTED='#9d9fae'
FG='#eeeef5'
ACC='#bbabff'
TEAL='#82d9ca'
RED='#ff899a'
DARK='#181528'

@functools.lru_cache(maxsize=64)
def font(size,bold=False):
    for name in ('msyhbd.ttc' if bold else 'msyh.ttc','simhei.ttf','arial.ttf'):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            pass
    return ImageFont.load_default()


@functools.lru_cache(maxsize=4)
def cover(w,h):
    return Image.open(COVER).convert('RGB').resize((w,h),Image.Resampling.LANCZOS)


def tm(ms):
    n=round(ms/10)
    return f'{n//6000:02}:{n//100%60:02}.{n%100:02}'


def draw(e):
    w,h=e.width,e.height
    L=min(348,max(244,round(w*.223)))
    R=w-min(310,max(260,round(w*.212)))
    B=h-209
    img=Image.new('RGB',(w,h),BG)
    g=ImageDraw.Draw(img)
    e.widgets.clear()
    def rect(x,y,r,d,fill=PANEL,rad=0,outline=None):
        if r>x and d>y:
            g.rounded_rectangle((int(x),int(y),int(r),int(d)),rad,fill,outline)
    def text(x,y,s,size=13,c=FG,anchor='lm',bold=False,limit=0):
        s=str(s)
        f=font(size,bold)
        if limit and f.getlength(s)>limit:
            s=s[:max(1,int(limit/size*1.9))]
            while s and f.getlength(s+'…')>limit:
                s=s[:-1]
            s+='…'
        g.text((int(x),int(y)),s,fill=c,font=f,anchor=anchor)
    def zone(x,y,r,d,fn,kind=''):
        e.widgets.append(((x,y,r,d),kind,fn))
    def button(x,y,width,label,fn,active=False,primary=False,ht=30,size=12,plain=False):
        fill=ACC if primary else '#3b3357' if active else PANEL if plain else SOFT
        rect(x,y,x+width,y+ht,fill,6, None if plain or primary else '#695994' if active else '#3a3b48')
        text(x+width/2,y+ht/2,label,size,DARK if primary else ACC if active else FG,'mm',primary)
        zone(x,y,x+width,y+ht,fn)
    def section(x,y,label):
        text(x,y,label,13,FG,bold=True)
    # Global command strip.
    rect(0,0,w,57)
    rect(17,13,48,44,ACC,9)
    for i,v in enumerate([5,13,21,9,4]):
        rect(23+i*4,29-v/2,25+i*4,29+v/2,DARK,1)
    text(59,27,'KaraFX',18,FG,bold=True)
    text(133,28,'Studio',16,'#c3bfcd')
    text(196,30,'0.5',11,ACC)
    arrange = hasattr(e.host,'arrange')
    text(240,29,('●  ' if e.p.dirty else '')+(e.path.name if e.path else e.p.name),13,TEAL if e.p.dirty else MUTED,limit=w-880-(90 if arrange else 0))
    x=w-617
    if arrange:
        button(x-90,13,82,'待审核' if e.last_pending else '智能编排',e.host.arrange,bool(e.last_pending))
    for label,fn,width in [('打开',e.open,62),('载入视频',e.attach,78),('保存',e.save,58),('另存',lambda:e.save(True),54),
                           ('撤销',e.history,54),('重做',lambda:e.history(True),54),
                           ('断开 AI' if e.bridge else 'AI 连接',e.connect,74),('导出 ASS',e.export,101)]:
        button(x,13,width,label,fn,fn==e.connect and bool(e.bridge),label=='导出 ASS')
        x+=width+8
    rect(0,58,L,B)
    rect(R,58,w,B)
    rect(L+1,58,R-1,99)
    section(16,80,'歌词')
    text(57,81,str(len(e.p.rows)),12,ACC)
    button(L-149,67,68,'同样式',lambda:e.group(True),ht=26)
    button(L-74,67,58,'全选',lambda:e.group(False),ht=26)
    for j,(k,title) in enumerate([('all','全部'),('k','K 轴'),('plain','无 K')]):
        sw=(L-40)/3
        button(12+j*(sw+7),102,sw,title,lambda k=k:e.set_filter(k),e.filter==k,ht=27)
    ids=e.filtered
    for j,i in enumerate(ids[e.nav:e.nav+e.visible]):
        r=e.p.rows[i-1]
        st=e.p.settings[i]
        y=140+61*j
        if i in e.p.selected:
            rect(7,y,L-7,y+58,'#322e48',6)
            rect(7,y+5,10,y+52,ACC,1)
        text(18,y+16,f'{i:02}    '+tm(r['start']),11,ACC if i in e.p.selected else MUTED)
        text(L-18,y+16,('锁  ' if st.locked else '')+r['style'],11,TEAL if st.enabled else MUTED,'rm',limit=L-150)
        text(18,y+39,r['text'],14,FG if st.enabled else '#b5b5c2',limit=L-93)
        text(L-18,y+40,(PRESETS.get(st.preset,'')+(f'   +{len(st.tracks)}' if st.tracks else '')) if st.enabled else '保留',11,ACC if st.enabled else MUTED,'rm',limit=60)
        zone(7,y,L-7,y+58,i,'row')
    if len(ids)>e.visible:
        track=e.visible*61
        rect(L-4,140+track*e.nav/len(ids),L-2,140+track*(e.nav+e.visible)/len(ids),MUTED)
    text(16,B-15,f'选中 {len(e.p.selected)} 行    ·    Ctrl / Shift 多选',11,MUTED)
    # Frame and transport.
    text(L+16,79,'画面监看',13,FG,bold=True)
    text(L+84,80,'libass   /   24 fps' if e.preview.ff else '静音草稿 · 无 FFmpeg',11,TEAL if e.preview.ff else RED)
    button(R-150,66,62,'原稿',lambda:e.toggle('original') if not e.original else None,e.original,ht=26)
    button(R-81,66,66,'特效',lambda:e.toggle('original') if e.original else None,not e.original,ht=26)
    vw=min(R-L-24,int((B-177)*16/9))
    vh=int(vw*9/16)
    vx=(L+R-vw)//2
    vy=100+(B-169-vh)//2
    frame=e.preview.last
    if frame is None:
        img.paste(cover(vw,vh),(vx,vy))
    else:
        img.paste(frame.resize((vw,vh),Image.Resampling.BILINEAR),(vx,vy))
    if e.preview.pending:
        rect(vx+10,vy+9,vx+95,vy+35,'#1c1d2c',6)
        text(vx+52,vy+22,'正在合成',11,ACC,'mm')
    text((L+R)/2,B-63,('简化节奏预览，视频合成需 FFmpeg' if not e.preview.ff else e.media.name if e.media else '静态底图')+'    ·    '+str(e.p.info['width'])+' × '+str(e.p.info['height']),11,MUTED,'mm',limit=R-L-36)
    rect(L+1,B-49,R-1,B)
    text(L+16,B-24,tm(e.p.at),14,ACC)
    mid=(L+R)/2
    button(mid-120,B-40,57,'上一句',lambda:e.step(-1))
    button(mid-55,B-40,52,'暂停' if e.preview.playing else '播放',e.play,primary=True)
    button(mid+5,B-40,57,'下一句',lambda:e.step(1))
    button(mid+70,B-40,52,'循环',lambda:e.toggle('loop'),e.loop)
    button(R-63,B-40,50,'静音',lambda:e.toggle('muted'),e.muted)
    # Inspector.
    x=R+16
    rw=w-x-16
    s=e.current
    section(x,80,'特效检查器')
    button(w-146,66,62,'已锁定' if s.locked else '锁定',lambda:e.edit({'locked':not s.locked},'切换锁定'),s.locked,ht=26)
    button(w-78,66,62,'已启用' if s.enabled else '启用',lambda:e.edit({'enabled':not s.enabled},'切换特效'),s.enabled,ht=26)
    compact=B<620
    card_h=43 if compact else 60
    for j,(k,sub,cc) in enumerate([('summer','SUMMER','#214f66'),('stardust','STARDUST','#493973'),('space','SPACE','#4a4545')]):
        z=x+j*(rw+8)/3
        end=z+(rw-16)/3
        rect(z,106,end,106+card_h,cc,6,ACC if k==s.preset else None)
        text((z+end)/2,106+card_h*.39,PRESETS[k],15,FG,'mm',True)
        text((z+end)/2,106+card_h*.78,sub,9,'#deddee','mm')
        zone(z,106,end,106+card_h,lambda k=k:e.edit({'preset':k,'enabled':True},'应用 '+PRESETS[k]))
    y=116+card_h
    button(x,y,rw,'特效库    /    '+PRESETS.get(s.preset,s.preset)+'      +',
           lambda:e.host.menu([(title,lambda k=k,title=title:e.edit({'preset':k,'enabled':True},title)) for k,title in PRESETS.items()]))
    y+=41
    text(x,y+10,'动效强度',12)
    gain=e.tmp_gain if e.pending_drag and e.pending_drag[0]=='gain' else s.strength
    text(w-16,y+10,f'{gain:.0%}',12,ACC,'rm')
    rect(x,y+29,x+rw,y+33,LINE,2)
    tip=x+rw*gain/2
    rect(x,y+29,tip,y+33,ACC,2)
    g.ellipse((tip-6,y+25,tip+6,y+37),fill=ACC)
    zone(x,y+17,x+rw,y+44,None,'gain')
    y+=47
    text(x,y+14,'强调色',12)
    rect(w-125,y,w-16,y+28,SOFT,6)
    rect(w-116,y+6,w-99,y+22,s.accent,3)
    text(w-89,y+14,s.accent,11)
    zone(w-125,y,w-16,y+28,e.edit_color)
    y+=35
    for j,(k,name) in enumerate(MODES.items()):
        sw=(rw-12)/3
        button(x+j*(sw+6),y,sw,name,lambda k=k:e.edit({'mode':k},'分组模式'),k==s.mode,ht=27,size=11)
    y+=37
    face=s.font or e.row['font']
    missing=face.casefold() not in fonts()
    text(x,y+9,'替代字体' if s.font else '源字体',12)
    text(w-16,y+9,'缺失 · 点击替换' if missing else '点击修改',11,RED if missing else MUTED,'rm')
    rect(x,y+24,x+rw,y+51,SOFT,5)
    text(x+9,y+37,face,12,RED if missing else FG,limit=rw-16)
    zone(x,y,x+rw,y+52,e.edit_font)
    y+=62
    section(x,y+12,'图层')
    button(w-119,y,103,'偏移   +'+str(s.layer),e.edit_layer,ht=26)
    y+=32
    for j,(k,name) in enumerate([(4,'星光粒子'),(3,'演唱扫光'),(2,'演唱辉光'),(0,'底层柔光')]):
        active=k not in s.hidden
        exists=k in {'summer':(3,2,0),'stardust':(4,2),'glow':(2,),'sweep':(3,)}.get(s.preset,())
        a=x+(j%2)*(rw+6)/2
        b=y+j//2*31
        button(a,b,(rw-6)/2,('●  ' if active and exists else '○  ')+name if exists else '－  '+name,
               (lambda k=k:e.layer(k)) if exists else (lambda:None),active and exists,ht=26,size=11)
    if B>y+93:
        text(x,y+79,'主文字固定显示  ·  仅改变当前选区',11,MUTED,limit=rw)
    if B>y+149:
        rect(x,y+101,w-16,y+102,LINE)
        text(x,y+124,'工程统计',12,FG,bold=True)
        text(w-16,y+124,f'{sum(v.enabled for v in e.p.settings.values())} / {len(e.p.rows)} 行启用',11,TEAL,'rm')
    if B>y+182:
        text(x,y+153,'时轴提示',12,FG)
        text(w-16,y+153,str(len(e.p.info['warnings']))+' 条',11,RED if e.p.info['warnings'] else MUTED,'rm')
        zone(x,y+139,w-16,y+168,lambda:e.host.info('时轴提示','\\n'.join(e.p.info['warnings'][:16]) or '未发现 K 时长异常'))
    # Timed tracks.
    rect(0,B+1,w,h-28)
    section(17,B+23,'时间轴')
    text(85,B+24,f'第 {e.id:02} 行    {tm(e.row["start"])} — {tm(e.row["end"])}',12,MUTED)
    button(323,B+10,66,'当前句',lambda:setattr(e,'timeline','line'),e.timeline=='line',ht=26)
    if hasattr(e.host,'motion'):
        button(457,B+10,120,'◆   动画图层   '+str(len(s.tracks)),e.host.motion,bool(s.tracks),ht=26)
    if hasattr(e.host,'optics'):
        button(584,B+10,116,'粒子与光效',e.host.optics,s.optics.active,ht=26)
    button(396,B+10,50,'全曲',lambda:setattr(e,'timeline','all'),e.timeline=='all',ht=26)
    button(w-333,B+10,98,'仅特效 ASS',lambda:e.export('effects'),ht=26)
    button(w-227,B+10,98,'复制事件行',lambda:e.export('clipboard'),ht=26)
    button(w-121,B+10,105,'恢复源稿',lambda:e.export('restore'),ht=26)
    a,b=e.span
    tx=lambda at:110+(w-134)*(at-a)/max(1,b-a)
    for j in range(10):
        at=a+(b-a)*j/10
        px=tx(at)
        rect(px,B+62,px+1,h-36,LINE)
        text(px+3,B+52,tm(at),10,MUTED)
    def track(lo,hi,top,ht,cc,label):
        x0=max(110,tx(lo))
        x1=min(w-24,tx(hi))-2
        if x1-x0<1:
            return
        rect(x0,top,x1,top+ht,cc,4)
        if x1-x0>25:
            text(x0+7,top+ht/2,label,12,FG,limit=x1-x0-11)
    for r in e.p.rows:
        if r['style']!=e.row['style'] or r['start']>=b or r['end']<=a:
            continue
        st=e.p.settings[r['id']]
        track(r['start'],r['end'],B+66,26,'#484063',r['text'])
        for u in r['units']:
            d=u['end']-u['start']
            label=u['text']+(f'    {d} ms' if tx(u['end'])-tx(u['start'])>98 else '')
            track(u['start'],u['end'],B+96,41,'#8064bc' if u['start']<=e.p.at<u['end'] else '#39325b',label)
        track(r['start'],r['end'],B+141,25,'#234e55' if st.enabled else SOFT,(PRESETS.get(st.preset,'')+(f'   +{len(st.tracks)}' if st.tracks else '')) if st.enabled else '保留')
    for j,txt in enumerate(['歌词','K 音节','效果']):
        text(18,B+(79,116,154)[j],txt,12,MUTED)
    if a<=e.p.at<=b:
        px=tx(e.p.at)
        rect(px,B+57,px+2,h-37,RED)
        g.polygon([(px-5,B+47),(px+6,B+47),(px+6,B+55),(px,B+62),(px-5,B+55)],fill=RED)
    zone(110,B+42,w-24,B+170,None,'time')
    rect(0,h-27,w,h,'#15161c')
    msg=e.preview.error or e.msg
    text(16,h-14,msg,11,RED if e.preview.error else TEAL,limit=w-340)
    text(w-16,h-14,'Space  播放     L  循环     Ctrl+S  保存     Ctrl+E  导出',11,MUTED,'rm')
    return img
