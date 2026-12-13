"""Desktop application commands. Hosts supply native dialogs and an image surface."""
from pathlib import Path
import os
from karafx.project import Project
from karafx.session import Bridge
from karafx.layout import fonts
from .preview import ROOT, Preview, duration, FPS

PRESETS={'summer':'夏風','stardust':'星屑','space':'余白','fade':'淡入淡出','rise':'逐字上浮','slide':'侧滑',
         'zoom':'缩放入场','spin':'旋转入场','blur':'失焦渐显','pulse':'重音弹跳','tint':'演唱变色',
         'glow':'柔光','sweep':'渐进填充','drift':'随风退场'}
MODES={'syllable':'按 K 音节','character':'逐字均分','line':'整行'}
MEDIA='*.mp4 *.flv *.mkv *.webm *.avi *.mov *.m4v *.mp3 *.wav *.m4a *.flac'
EXTENSIONS={s[1:] for s in MEDIA.split()}
def first_font():
    return next((s for s in ['Microsoft YaHei','MS Mincho','SimSun','Arial'] if s.casefold() in fonts()),'')


class Editor:
    def __init__(self,host):
        self.host=host
        self.preview=Preview()
        self.media=None
        self.bridge=None
        self.path=None
        self.width,self.height=1360,832
        self.nav=0
        self.redraw=True
        self.muted=False
        self.loop=False
        self.original=False
        self.video_length=0
        self.timeline='line'
        self.filter='all'
        self.msg=''
        self.widgets=[]
        self.anchor=1
        self.last_rev=-1
        self.pending_drag=None
        self.sample()

    @property
    def id(self):
        return self.p.selected[-1]

    @property
    def row(self):
        return self.p.rows[self.id-1]

    @property
    def current(self):
        return self.p.settings[self.id]

    def sample(self):
        name=ROOT/'examples/sea.ass'
        p=Project(name.read_bytes().decode('utf8'),'潮汐通信.ass')
        if 'ms mincho' not in fonts():
            p.change({i:{'font':first_font()} for i in (1,3,5)})
        p.change({3:{'preset':'stardust'},5:{'preset':'space'}})
        p.undo_stack.clear()
        p.at=2250
        media=next((f for f in (ROOT/'examples/sea.mp4',ROOT/'output/sea.mp4') if f.exists()),None)
        if media:
            p.media_name=media.name
        p._clean=p.settings.copy()
        p._clean_media=p.media_name
        self.load(p,None,media)
        self.msg='内置示例   ·   双击歌词试听当前句，Ctrl / Shift 可多选'

    def load(self,p,path,media=None):
        self.disconnect()
        self.p=p
        self.features=None
        self.last_pending=None
        self.path=path
        self.media=media
        self.video_length=duration(media) if media else 0
        self.anchor=self.id
        self.filter='all'
        self.original=False
        self.nav=0
        self.loop=False
        self.last_rev=p.revision
        self.preview.last=None
        self.msg=('请重新关联视频  '+p.media_name) if p.media_name and not media else '已打开 '+p.name
        if p.info['warnings']:
            self.msg+='   ·   '+p.info['warnings'][0]
        self.focus()
        self.refresh()

    def can_close(self):
        return not self.p.dirty or self.host.confirm('关闭当前工程','有未保存的修改。确定放弃修改并继续吗？')

    def open(self,path=None):
        if not path:
            path=self.host.open('打开 ASS 或工程','*.kfxproj *.ass')
        if not path or not self.can_close():
            return
        path=Path(path).resolve()
        if path.suffix.lower()=='.kfxproj':
            p=Project.load(path)
            self.load(p,path)
        else:
            p=Project(path.read_bytes().decode('utf8'),path.name)
            self.load(p,None)
        self.missing_prompt()

    def missing_prompt(self):
        missing={r['id'] for r in self.p.rows if self.p.settings[r['id']].enabled and
                 (self.p.settings[r['id']].font or r['font']).casefold() not in fonts()}
        if not missing:
            return
        proposed=first_font()
        if not proposed:
            return
        lines=', '.join(sorted({self.p.rows[i-1]['font'] for i in missing}))
        if self.host.confirm('缺少字体',f'{len(missing)} 行的字体不可用。\n{lines}\n\n是否仅在新生成的特效行中改用 {proposed}？\n选择否会保留这些原行，可稍后指定字体。'):
            self.edit({'font':proposed},'替代字体',sorted(missing))

    def attach(self,path=None):
        if not path:
            path=self.host.open('载入本地视频',MEDIA)
        if not path:
            return
        path=Path(path).resolve(strict=True)
        if path.suffix.lower() not in EXTENSIONS:
            raise ValueError('不支持该媒体格式')
        with self.p.lock:
            self.features=None
            if self.bridge:
                self.bridge.features=None
                if self.bridge.pending:
                    self.bridge.resolve(self.bridge.pending,'expired')
        self.media=path
        self.video_length=duration(self.media)
        self.p.media_name=path.name
        self.msg='已载入 '+path.name
        self.refresh()

    def save(self,as_new=False):
        target=None if as_new else self.path
        if not target:
            target=self.host.save('保存工程',Path(self.p.name).stem+'.kfxproj','.kfxproj')
        if target:
            self.p.save(target)
            self.path=Path(target)
            self.msg='已保存 '+self.path.name
            self.redraw=True

    def export(self,kind='full'):
        r=self.p.compile(kind)
        if kind!='restore' and not r.processed:
            raise ValueError('没有可生成行。请检查字体、分组和启用状态。\n'+'\n'.join(r.warnings[:6]))
        if kind=='clipboard':
            self.host.clipboard(r.text)
            self.msg=f'已复制 {r.events} 条事件，请确认目标 ASS 中有相应样式'
        else:
            name=Path(self.p.name).stem+'-'+kind+'.ass'
            out=self.host.save('另存字幕',name,'.ass')
            if not out:
                return
            out=Path(out)
            if out.suffix.lower()!='.ass' or out.exists():
                raise ValueError('请另选新的 .ass 文件名，不覆盖任何已有文件')
            with out.open('xb') as f:
                f.write(r.text.encode())
            self.msg='已导出 '+out.name+('' if kind=='restore' else f'   ·   {r.processed} 行 / {r.events} 事件')
        if r.warnings:
            self.host.info('导出提示','\n'.join(r.warnings[:12]))
        self.redraw=True

    def disconnect(self):
        if self.bridge:
            self.bridge.close()
            self.bridge=None
            self.msg='AI 会话已断开'
        self.redraw=True

    def connect(self):
        if self.bridge:
            self.disconnect()
            return
        if not self.host.confirm('共享当前工程','允许本机外部 MCP 客户端读取当前字幕与配置？\n客户端可能将内容发送至其配置的模型。未授权的素材请勿共享。'):
            return
        if hasattr(self.host,'permissions'):
            options=self.host.permissions()
            if options is None:
                return
            level,share=options
        else:
            level=4 if self.host.confirm('编辑权限','允许修改未锁定行的参数？\n选择否仅允许读取和试算。可随时断开。') else 2
            share=False
        path=self.host.save('创建本地会话凭证（请勿分享）','editing.kfxsession','.kfxsession')
        if not path:
            return
        if Path(path).exists() or Path(path).suffix.lower()!='.kfxsession':
            raise ValueError('请另选未占用的 .kfxsession 文件名')
        self.bridge=Bridge(self.p,path,level=level,share=share)
        if share:
            self.bridge.features=self.features
        self.msg=f'AI 会话 · L{level}'
        cmd=f'"{Path(os.sys.executable)}" -m karafx.mcp --session "{path}"'
        self.host.clipboard(cmd)
        self.host.info('已复制 MCP 启动命令',cmd+'\n\n在本机 MCP 客户端使用以上命令。关闭当前会话后失效。')
        self.redraw=True

    def edit(self,patch,label='调整参数',ids=None):
        n=self.p.change({i:patch for i in (ids or self.p.selected)},label)
        self.msg=f'{label}   ·   {n} 行已修改' if n else '参数未变化或选区已锁定'
        self.refresh()

    def edit_font(self):
        name=self.host.text('替代字体','输入本机字体家族名称，留空恢复原样式。',self.current.font or first_font())
        if name is not None:
            self.edit({'font':name.strip()},'编辑字体')

    def edit_layer(self):
        value=self.host.text('ASS 图层偏移','整组特效上移的 ASS 图层数，0 到 9999',str(self.current.layer))
        if value is not None:
            self.edit({'layer':int(value)},'图层偏移')

    def edit_color(self):
        value=self.host.color(self.current.accent)
        if value:
            self.edit({'accent':value.upper()},'强调色')

    def layer(self,z):
        changes={}
        hide=z not in self.current.hidden
        for i in self.p.selected:
            h=set(self.p.settings[i].hidden)
            h.add(z) if hide else h.discard(z)
            changes[i]={'hidden':list(h)}
        self.p.change(changes,'切换图层')
        self.refresh()

    def history(self,redo=False):
        if self.p.history(redo):
            self.msg=self.p.last_action
            self.refresh()

    @property
    def filtered(self):
        return [r['id'] for r in self.p.rows if self.filter=='all' or
                self.filter=='k' and r['karaoke'] or self.filter=='plain' and not r['karaoke']]

    def set_filter(self,f):
        self.filter=f
        self.nav=0
        if self.filtered and self.id not in self.filtered:
            self.choose(self.filtered[0])
        self.redraw=True

    def choose(self,i,ctrl=False,shift=False):
        ids=[i]
        if ctrl:
            ids=self.p.selected.copy()
            if i in ids:
                if len(ids)>1:
                    ids.remove(i)
            else:
                ids.append(i)
        if shift:
            ids=[k for k in self.filtered if min(i,self.anchor)<=k<=max(i,self.anchor)]
            if i<self.anchor:
                ids.reverse()
        else:
            self.anchor=i
        self.p.select(ids)
        self.focus()
        self.seek(self.row['start']+min(240,max(0,(self.row['end']-self.row['start'])//3)))
        self.msg=self.row['problem'] or f'选中 {len(ids)} 行   ·   {self.row["style"]}'

    def focus(self):
        if self.id in self.filtered:
            k=self.filtered.index(self.id)
            self.nav=max(0,min(self.nav,k))
            if k>=self.nav+self.visible:
                self.nav=k-self.visible+1

    @property
    def visible(self):
        return max(1,(self.height-340)//61)

    def group(self,same):
        ids=[r['id'] for r in self.p.rows if r['style']==self.row['style']] if same else self.filtered
        if ids:
            if self.id in ids:
                ids.remove(self.id)
                ids.append(self.id)
            self.p.select(ids)
            self.msg=f'选中 {len(ids)} 行   ·   修改参数将应用至整个选区'
            self.redraw=True

    def step(self,d):
        ids=self.filtered
        if ids:
            self.choose(ids[min(len(ids)-1,max(0,(ids.index(self.id) if self.id in ids else 0)+d))])

    @property
    def length(self):
        return max(self.video_length,max(r['end'] for r in self.p.rows)+500)

    @property
    def span(self):
        if self.timeline=='all':
            return 0,self.length
        return max(0,self.row['start']-180),max(self.row['start']+1000,self.row['end']+180)

    def seek(self,ms):
        self.p.at=max(0,min(self.length,int(ms)))
        self.refresh()

    def refresh(self,play=False):
        self.last_rev=self.p.revision
        self.redraw=True
        stop=None
        if play:
            stop=self.row['end'] if self.loop else min(self.length,self.p.at+30000)
            if self.video_length:
                stop=min(stop,self.video_length)
            if self.p.at>=stop:
                self.p.at=self.row['start'] if self.loop else 0
                stop=self.row['end'] if self.loop else min(self.video_length or self.length,30000)
        self.preview.request(self.p,self.media,(960,540),self.p.at,stop,self.muted,self.original,0 if play else .09)

    def play(self,single=False):
        if self.loop and (self.row['end']<=self.row['start'] or self.video_length and self.row['start']>=self.video_length):
            self.preview.stop()
            self.msg='无法循环：行时轴无效或晚于视频结束'
            self.redraw=True
            return
        if self.preview.playing and not single:
            self.preview.stop()
            self.redraw=True
            return
        if single:
            self.loop=True
        if single or self.loop and not self.row['start']<=self.p.at<self.row['end']:
            self.p.at=self.row['start']
        self.refresh(True)

    def toggle(self,name):
        setattr(self,name,not getattr(self,name))
        self.refresh(self.preview.playing)

    def tick(self):
        with self.p.lock:
            pending=self.bridge.pending if self.bridge else None
            if pending and pending['revision']!=self.p.revision:
                self.bridge.resolve(pending,'expired')
                pending=None
            if pending is not self.last_pending:
                self.last_pending=pending
                self.redraw=True
                if pending:
                    self.msg='外部 AI 已提交方案，点击「待审核」查看'
        if self.last_rev!=self.p.revision:
            self.msg=self.p.last_action
            self.refresh()
        old=self.preview.error
        frame,ms,done=self.preview.tick()
        if ms is not None:
            self.p.at=ms
            if self.preview.playing and not self.loop and len(self.p.selected)==1 and not (self.row['start']<=ms<self.row['end']):
                nxt=next((r for r in self.p.rows if r['style']==self.row['style'] and r['start']<=ms<r['end']),None)
                if nxt:
                    self.p.select([nxt['id']])
                    self.focus()
        if frame or done or old!=self.preview.error:
            self.redraw=True
        if done and self.loop:
            self.play(True)
        elif done and self.preview.end<min(self.length,self.video_length or self.length) and self.p.at>=self.preview.end-130:
            self.p.at=self.preview.end
            self.refresh(True)
        if self.redraw:
            from .surface import draw
            self.redraw=False
            return draw(self)

    def click(self,x,y,ctrl=False,shift=False,double=False):
        for bounds,key,fn in reversed(self.widgets):
            a,b,r,d=bounds
            if a<=x<=r and b<=y<=d:
                if key=='row':
                    self.choose(fn,ctrl,shift)
                    if double:
                        self.play(True)
                elif key in ('time','gain'):
                    self.pending_drag=(key,a,r)
                    self.drag(x)
                else:
                    fn()
                self.redraw=True
                return

    def drag(self,x,release=False):
        if self.pending_drag:
            what,a,b=self.pending_drag
            fraction=min(1,max(0,(x-a)/(b-a)))
            if what=='time':
                start,end=self.span
                self.seek(start+fraction*(end-start))
            else:
                self.tmp_gain=round(fraction*200)/100
                self.redraw=True
                if release:
                    self.edit({'strength':self.tmp_gain},'动效强度')
            if release:
                self.pending_drag=None

    def wheel(self,delta):
        self.nav=max(0,min(len(self.filtered)-self.visible,self.nav+delta))
        self.redraw=True

    def key(self,key):
        keys={'space':self.play,'left':lambda:self.seek(self.p.at-1000/FPS),
              'right':lambda:self.seek(self.p.at+1000/FPS),'up':lambda:self.step(-1),
              'down':lambda:self.step(1),'ctrl+z':self.history,'ctrl+y':lambda:self.history(True),
              'ctrl+shift+z':lambda:self.history(True),'ctrl+s':self.save,
              'ctrl+shift+s':lambda:self.save(True),'ctrl+o':self.open,'ctrl+e':self.export,
              'ctrl+a':lambda:self.group(False),'l':lambda:self.toggle('loop')}
        if key in keys:
            keys[key]()

    def close(self):
        self.disconnect()
        self.preview.close()
