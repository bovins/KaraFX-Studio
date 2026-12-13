"""Bounded background decoding and subtitle compositing. No server or streaming URLs."""
import os
import queue
from karafx.arrange import binary
import subprocess as sp
import tempfile
import threading
import time
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
COVER = ROOT/'studio/twilight.jpg'
FPS=24
FLAGS = getattr(sp,'CREATE_NO_WINDOW',0)


def duration(file):
    ff=binary('ffprobe')
    if not ff:
        return 0
    try:
        value=sp.check_output([ff,'-v','error','-protocol_whitelist','file','-show_entries','format=duration',
                               '-of','csv=p=0',str(file)],creationflags=FLAGS,timeout=6,stderr=sp.DEVNULL)
        return round(float(value.strip())*1000)
    except (ValueError,sp.SubprocessError,OSError):
        return 0


def silence():
    if os.name=='nt':
        import winsound
        try:
            winsound.PlaySound(None,0)
        except RuntimeError:
            pass


class Preview:
    def __init__(self):
        self.temp=tempfile.TemporaryDirectory(prefix='kfx-video-',ignore_cleanup_errors=True)
        self.generation=0
        self.workers=[]
        self.threads=[]
        self.playing=False
        self.clock=None
        self.job=None
        self.last=None
        self.error=''
        self.pending=False
        self.frames=queue.Queue(5)
        self.ff=binary('ffmpeg')
        self.audible=False

    def stop(self):
        self.generation+=1
        if self.audible:
            silence()
            self.audible=False
        self.playing=False
        self.clock=None
        self.pending=False
        self.job=None
        for p in tuple(self.workers):
            if p.poll() is None:
                try:
                    p.terminate()
                except OSError:
                    pass
        self.frames=queue.Queue(5)

    def request(self,project,media,size,start,end=None,muted=False,original=False,delay=.09):
        self.stop()
        self.error=''
        self.playing=end is not None
        self.start=int(start)
        self.end=int(end or start+50)
        self.pending=True
        self.job=(time.monotonic()+delay,(self.generation,project,media,size,self.start,
                  self.end,self.playing,muted,original,self.frames))

    def _put(self,gen,q,value):
        while gen==self.generation:
            try:
                q.put(value,timeout=.08)
                return
            except queue.Full:
                pass

    def _worker(self,gen,project,media,size,start,end,play,muted,original,q):
        tmp=Path(self.temp.name)
        sub=tmp/f'{gen}.ass'
        audio=tmp/f'{gen}.wav'
        proc=None
        try:
            if not self.ff:
                from .draft import draft
                for n in range(max(1,round((end-start)*FPS/1000)) if play else 1):
                    if gen!=self.generation:
                        return
                    self._put(gen,q,(n,draft(project,start+round(n*1000/FPS),size,original),None))
                self._put(gen,q,('end',None,None))
                return
            doc=project.source if original else project.compile().text
            if gen!=self.generation:
                return
            sub.write_bytes(doc.encode())
            width,height=size
            length=max(.05,(end-start)/1000)
            common=[self.ff,'-v','error','-nostdin','-protocol_whitelist','file']
            if media and media.suffix.lower() not in ('.mp3','.wav','.m4a','.flac'):
                inp=common+['-ss',str(start/1000),'-i',str(media)]
            else:
                inp=common+['-loop','1','-framerate',str(FPS),'-i',str(COVER)]
            if play and media and not muted and os.name=='nt':
                cmd=common+['-ss',str(start/1000),'-i',str(media),'-t',str(length),'-vn','-ac','2','-ar','44100','-c:a','pcm_s16le',audio.name]
                with sp.Popen(cmd,cwd=tmp,stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=FLAGS) as p:
                    self.workers.append(p)
                    try:
                        p.wait(timeout=18)
                    except sp.TimeoutExpired:
                        p.kill()
                    finally:
                        self.workers.remove(p)
            if gen!=self.generation:
                return
            vf=(f'fps={FPS},settb=1/1000,setpts=PTS-STARTPTS+{start},'
                f'scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,'
                f'ass={sub.name},pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black')
            total=max(1,round(length*FPS)) if play else 1
            cmd=inp+['-an','-sn','-vf',vf,'-frames:v',str(total),'-fps_mode','passthrough',
                     '-pix_fmt','rgb24','-f','rawvideo','pipe:1']
            proc=sp.Popen(cmd,cwd=tmp,stdout=sp.PIPE,stderr=sp.DEVNULL,creationflags=FLAGS)
            self.workers.append(proc)
            for n in range(total):
                if gen!=self.generation:
                    break
                raw=proc.stdout.read(width*height*3)
                if len(raw)!=width*height*3:
                    if not n:
                        raise ValueError('当前帧解码失败，请检查时间、视频与 libass 滤镜')
                    break
                im=Image.frombytes('RGB',size,raw)
                self._put(gen,q,(n,im,audio if n==0 and audio.exists() else None))
            self._put(gen,q,('end',None,None))
        except Exception as ex:
            self._put(gen,q,('error',str(ex),None))
        finally:
            if proc:
                if proc.poll() is None:
                    proc.terminate()
                proc.stdout.close()
                proc.wait()
                self.workers.remove(proc)
            sub.unlink(missing_ok=True)

    def tick(self):
        """Called on GUI thread. Returns (updated frame, position, ended)."""
        if self.job and time.monotonic()>=self.job[0]:
            args=self.job[1]
            self.job=None
            for old in Path(self.temp.name).glob('*.wav'):
                try:
                    old.unlink()
                except OSError:
                    pass
            self.threads = [t for t in self.threads if t.is_alive()]
            decoder = threading.Thread(target=self._worker,args=args,daemon=True)
            self.threads.append(decoder)
            decoder.start()
        now=time.monotonic()
        im,at=None,None
        while not self.frames.empty():
            if self.clock is not None and self.next_time>now:
                break
            n,frame,audio=self.frames.get_nowait()
            self.pending=False
            if isinstance(n,str):
                if n=='error':
                    self.error=frame
                done=self.playing and n=='end'
                self.playing=False
                if self.audible:
                    silence()
                    self.audible=False
                return im,at,done
            if self.clock is None:
                if audio:
                    import winsound
                    try:
                        winsound.PlaySound(str(audio),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
                        self.audible=True
                    except (RuntimeError,OSError):
                        self.error='无可用音频，已继续画面预览'
                self.clock=time.monotonic()
            self.next_time=self.clock+(n+1)/FPS
            im,at=frame,self.start+round(n*1000/FPS)
            self.last=frame
        return im,at,False

    def close(self):
        self.stop()
        # Each decoder owns its .ass until its subprocess has closed the file.
        def cleanup():
            for thread in self.threads:
                thread.join()
            self.temp.cleanup()
        if any(t.is_alive() for t in self.threads):
            threading.Thread(target=cleanup,daemon=False).start()
        else:
            cleanup()
