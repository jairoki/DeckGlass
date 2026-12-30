"""Game display preferences. Switch live only in a registered external game session."""
import os,tempfile
from pathlib import Path
path=Path.home()/'.config'/'deckglass'/'game-mode'
def read():
    try:
        value=path.read_text().strip()
        return value if value in ('speed','quality','sharp','ultra') else 'speed'
    except FileNotFoundError:return 'speed'
def save(value):
    if value not in ('speed','quality','sharp','ultra'):raise ValueError(value)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as temp:
        temp.write(value+'\n')
    os.replace(temp.name,path)
def choices(w,h,hz,value):
    def size(x,y):
        # Native 16:10 panels differ by a few rows. Keep the tested fast timing.
        if (w,h)==(2960,1848) and x==1600:return 1600,998
        if w>=2560 and h>=1600 and abs(w/h-1.6)<.01:return x,y
        scale=min(1,2560/w,1600/h)*x/2560
        return int(w*scale)//2*2,int(h*scale)//2*2
    sizes={'speed':size(1600,1000),'quality':size(1920,1200),
           'sharp':size(2240,1400),'ultra':size(2560,1600)}
    return list(dict.fromkeys(f'{x}x{y}@{hz}' for x,y in [sizes[value],*sizes.values()]))
def request(handler,token,live=False):
    prefix=token+'profile/'
    if not handler.path.startswith(prefix):return False
    value=handler.path[len(prefix):]
    if value not in ('speed','quality','sharp','ultra'):
        handler.send_error(400)
        return True
    if live:
        with lock:
            try:
                switch(handler.server,value)
            except Exception as e:
                print("Live switch failed",type(e).__name__,flush=True)
                handler.send_error(503)
                return True
        handler.send_response(200)
        handler.end_headers()
        return True
    try:save(value)
    except OSError:
        handler.send_error(500)
        return True
    handler.send_response(204)
    handler.end_headers()
    return True

import threading, subprocess as sp, time, struct
lock=threading.Lock()

def dimensions(frame):
    i=frame.find(b'\xff\xc0')
    if i<0 or len(frame)<i+9:return None
    h,w=struct.unpack_from('>HH',frame,i+5)
    return f'{w}x{h}'

def switch(server,value):
    import session,tablets
    if not session.flag.exists() or not session.external():raise RuntimeError()
    cfg=Path.home()/'.config/gamescope'
    modes=cfg/'modes.cfg'
    old=modes.read_text()
    target=choices(*server.panel,value)[0]
    if target not in (cfg/'edid.bin.modes').read_text().splitlines():raise ValueError()
    if not any(l.startswith('Virtual screen:') for l in old.splitlines()):raise ValueError()
    def apply(data):
        with tempfile.NamedTemporaryFile(dir=cfg,mode='w',delete=False) as f:f.write(data)
        os.replace(f.name,modes)
        sp.run(['xprop','-display',':0','-root','-f','GAMESCOPE_DISPLAY_MODE_NUDGE','32c','-set','GAMESCOPE_DISPLAY_MODE_NUDGE','1'],check=True,timeout=1)
    try:
        apply('\n'.join('Virtual screen:'+target if l.startswith('Virtual screen:') else l for l in old.splitlines())+'\n')
        with server.cv:
            seq=server.seq
            if not server.cv.wait_for(lambda:server.seq>seq and dimensions(server.frame)==target.split('@')[0],3):raise TimeoutError()
        save(value)
        print('Verified stream',target,flush=True)
    except Exception:
        apply(old)
        raise

def labels(panel):
    return '_'.join(choices(*panel,key)[0].split('@')[0] for key in ('speed','quality','sharp','ultra'))
