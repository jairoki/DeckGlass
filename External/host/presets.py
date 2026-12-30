"""Game display preferences. Only change DRM mode at the next session start."""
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
        if w>=x and h>=y and abs(w/h-1.6)<.01:return x,y
        scale=min(1,x/w,y/h)
        return int(w*scale)//2*2,int(h*scale)//2*2
    sizes={'speed':size(1600,1000),'quality':size(1920,1200),
           'sharp':size(2240,1400),'ultra':size(2560,1600)}
    return list(dict.fromkeys(f'{x}x{y}@{hz}' for x,y in [sizes[value],*sizes.values()]))
def request(handler,token):
    prefix=token+'profile/'
    if not handler.path.startswith(prefix):return False
    value=handler.path[len(prefix):]
    if value not in ('speed','quality','sharp','ultra'):
        handler.send_error(400)
        return True
    try:save(value)
    except OSError:
        handler.send_error(500)
        return True
    handler.send_response(204)
    handler.end_headers()
    return True
