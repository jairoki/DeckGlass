"""Per-connection controls. Only accept normalized single-contact events."""
from pathlib import Path
import awake,display
virtual=False
import subprocess as sp, threading, time, os

lock=threading.RLock()
owner=None
light=None
saved=None
sink=None
module=None
touch=None
down=False
tracking=0

def pa(*args):
    return sp.check_output(['pactl',*args],env=dict(os.environ,LC_ALL='C'),timeout=3,text=True).strip()

def dark(enable):
    if virtual:return display.toggle(enable)

def move(src,dst):
    ids={row.split()[0] for row in pa('list','short','sinks').splitlines() if row.split()[1]==src}
    for row in pa('list','short','sink-inputs').splitlines():
        fields=row.split()
        if fields[1] in ids:
            try:pa('move-sink-input',fields[0],dst)
            except sp.SubprocessError:pass

muted={}
def speakers(on):
    if on:
        for row in pa('list','short','sinks').splitlines():
            name=row.split()[1]
            if '__Speaker__' not in name:continue
            is_muted=pa('get-sink-mute',name).endswith('yes')
            muted.setdefault(name,is_muted)
            if not is_muted:pa('set-sink-mute',name,'1')
    else:
        for name,previous in list(muted.items()):
            try:pa('set-sink-mute',name,'1' if previous else '0')
            except sp.SubprocessError:continue
            del muted[name]

def sound(enable):
    if enable:speakers(True)
    try:route(enable)
    finally:
        if not enable:speakers(False)

def route(enable):
    global sink,module
    if enable and module is None:
        sink=pa('get-default-sink')
        module=pa('load-module','module-null-sink','sink_name=DeckGlassUSB','rate=48000','channels=2','sink_properties=device.description=DeckGlass')
        pa('set-default-sink','DeckGlassUSB')
        move(sink,'DeckGlassUSB')
    elif not enable and module is not None:
        try:
            if pa('get-default-sink')=='DeckGlassUSB':pa('set-default-sink',sink)
            move('DeckGlassUSB',sink)
        finally:
            pa('unload-module',module)
            module=None

def device(enable):
    global touch,down
    if enable and touch is None:
        from evdev import UInput,AbsInfo,ecodes as e
        def axis(code,m=32767):return (code,AbsInfo(0,0,m,0,0,100 if m==32767 else 0))
        touch=UInput({e.EV_KEY:[e.BTN_TOUCH],e.EV_ABS:[axis(e.ABS_X),axis(e.ABS_Y),axis(e.ABS_MT_SLOT,1),axis(e.ABS_MT_TRACKING_ID,65535),axis(e.ABS_MT_POSITION_X),axis(e.ABS_MT_POSITION_Y)]},name='DeckGlass Touch',input_props=[e.INPUT_PROP_DIRECT])
    elif not enable and touch:
        if down:event('U',0,0)
        touch.close()
        touch=None

def event(kind,x,y):
    global down,tracking
    if not touch or not (0<=x<=32767 and 0<=y<=32767):return
    from evdev import ecodes as e
    if kind=='D' and down:event('U',0,0)
    if kind!='D' and not down:return
    def absolute(c,v):touch.write(e.EV_ABS,c,v)
    if kind!='M':touch.write(e.EV_KEY,e.BTN_TOUCH,int(kind=='D'))
    absolute(e.ABS_MT_SLOT,0)
    if kind=='D':
        tracking=tracking%65000+1
        absolute(e.ABS_MT_TRACKING_ID,tracking)
        down=True
    if kind=='U':
        absolute(e.ABS_MT_TRACKING_ID,-1)
        down=False
    else:
        for c in (e.ABS_X,e.ABS_MT_POSITION_X):absolute(c,x)
        for c in (e.ABS_Y,e.ABS_MT_POSITION_Y):absolute(c,y)
    touch.syn()

def reset():
    global owner
    with lock:
        owner=None
        awake.release()
        for f in (dark,device,sound):
            try:f(False)
            except Exception as err:print('restore',f.__name__,err,flush=True)

def control(h):
    global owner
    previous=None
    h.connection.settimeout(3)
    with lock:
        reset()
        owner=h
        awake.hold()
    try:
        while True:
            line=h.rfile.readline(64)
            if not line:return
            with lock:
                if owner is not h:return
                parts=line.decode().split()
                if parts==['DESKTOP'] and not virtual:
                    reset()
                    sp.Popen(['steamosctl','switch-to-desktop-mode','plasma.desktop'])
                    return
                if parts==['BIGPICTURE']:
                    if virtual and display.state.exists():
                        sp.Popen(['/usr/bin/steam','steam://open/bigpicture'],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                    continue
                if parts==['SUSPEND']:
                    reset()
                    sp.Popen(['systemctl','suspend'])
                    return
                if len(parts)==4 and parts[0]=='S':
                    dark(parts[1]=='1')
                    device(parts[2]=='1')
                    if not virtual:
                        import session
                        if session.flag.exists():session.beat.touch()
                    if parts[3]!=previous:
                        sound(parts[3]=='1')
                        previous=parts[3]
                    h.wfile.write(b'OK\n')
                elif len(parts)==3 and parts[0] in ('D','M','U'):
                    event(parts[0],int(parts[1]),int(parts[2]))
    except (OSError,ValueError):pass
    finally:
        with lock:
            if owner is h:reset()

def audio(h):
    with lock:
        if module is None:return h.send_error(409)
        session=owner
    h.connection.settimeout(2)
    h.send_response(200)
    h.send_header('Content-Type','application/octet-stream')
    h.end_headers()
    with sp.Popen(['parec','--raw','--device=DeckGlassUSB.monitor','--rate=48000','--channels=2','--format=s16le','--latency-msec=20','--process-time-msec=5'],stdout=sp.PIPE) as p:
        try:
            while session is owner and module is not None:
                data=p.stdout.read1(4096)
                if not data:break
                h.wfile.write(data)
        except OSError:pass
        finally:p.terminate()
