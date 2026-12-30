"""One session only. Never suppress the panel without a registered tablet and a recovery job."""
import ctypes as ct, os, sys, subprocess as sp, time, secrets
from pathlib import Path
root=Path(__file__).resolve().parent
run=Path(os.environ['XDG_RUNTIME_DIR'])
flag=run/'deckglass-session.env'
beat=run/'deckglass-video'
env=dict(os.environ,WAYLAND_DISPLAY='gamescope-0',GAMESCOPE_WAYLAND_DISPLAY='gamescope-0')
panel=Path('/sys/class/drm/card0-eDP-1')

def ctl(*args):
    return sp.check_output(['gamescopectl',*args],env=env,timeout=2,text=True,stderr=sp.STDOUT)
def external():
    return 'Current Screen Type: External' in ctl('backend_info')
def recover():
    ctl('drm_ignore_internal_connectors','0')
    time.sleep(.25)
    ctl('backend_set_dirty')
    time.sleep(1)
    return not external() and (panel/'enabled').read_text().strip()=='enabled'
def guard(token):
    try:panel_off()
    except Exception as e:print('Panel preparation:',e,flush=True)
    finally:(run/('dg-ready-'+token)).touch()
    started=time.monotonic()
    while flag.exists() and token in flag.read_text():
        time.sleep(1)
        if time.monotonic()-started<4:continue
        if time.monotonic()-started>15 and sp.run(['systemctl','--user','is-active','--quiet','gamescope-session']).returncode:
            break
        try:
            if not external():
                flag.unlink(missing_ok=True)
                break
            if beat.exists():
                if time.time()-beat.stat().st_mtime<6:continue
            elif time.monotonic()-started<32:continue
            if recover():
                print('Internal screen restored',flush=True)
                flag.unlink(missing_ok=True)
                break
        except (OSError,sp.SubprocessError):pass

def panel_off():
    # Only disable the CRTC attached to eDP-1, before Gamescope claims DRM.
    drm=ct.CDLL('libdrm.so.2',use_errno=True)
    fd=os.open('/dev/dri/card0',os.O_RDWR)
    try:
        if drm.drmIsMaster(fd)!=1:
            print('No DRM master before session',flush=True)
            return
        for kind,ident in [('Connector',int((panel/'connector_id').read_text())),('Encoder',None)]:
            get=getattr(drm,'drmModeGet'+kind)
            get.restype=ct.POINTER(ct.c_uint32)
            ptr=get(fd,ident if ident else encoder)
            if not ptr:return
            if kind=='Connector':encoder=ptr[1]
            else:crtc=ptr[2]
            getattr(drm,'drmModeFree'+kind)(ptr)
            if not encoder:return
        if crtc:
            result=drm.drmModeSetCrtc(fd,crtc,0,0,0,None,0,None)
            print('DeckGlass eDP disable',result,ct.get_errno(),flush=True)
    finally:
        if drm.drmIsMaster(fd)==1:drm.drmDropMaster(fd)
        # Keep an open non-master descriptor during handoff to prevent fbcon restore.
        print('eDP after handoff', (panel/'enabled').read_text(),flush=True)

def prepare():
    flag.unlink(missing_ok=True)
    beat.unlink(missing_ok=True)
    if not panel.exists() or any(p.read_text().strip()=='connected' for p in panel.parent.glob('card0-DP-*/status')):return
    if not (root/'game.enabled').exists():return
    # Fail open to the original display on unsupported SteamOS builds.
    binary=Path('/usr/bin/gamescope').read_bytes()
    if not all(t in binary for t in (b'drm_ignore_internal_connectors',b'using saved mode %dx%d@%d of the virtual screen',b'Virtual screen')):return
    import tablets
    serial=tablets.select()
    if not serial:return
    w,h,hz=tablets.profile(serial)
    cfg=Path.home()/'.config/gamescope'
    cfg.mkdir(exist_ok=True,parents=True)
    modes=cfg/'modes.cfg'
    lines=[l for l in modes.read_text().splitlines() if not l.startswith('Virtual screen:')] if modes.exists() else []
    import presets
    choices=presets.choices(w,h,hz,presets.read())
    modes.write_text('\n'.join(lines+['Virtual screen:'+choices[0]])+'\n')
    (cfg/'edid.bin.modes').write_text('\n'.join(choices)+'\n')
    (root/'last-modes').write_bytes((cfg/'edid.bin.modes').read_bytes())
    token=secrets.token_hex(12)
    flag.write_text('# '+token+'\ngamescope_drm_ignore_internal_connectors=true\n')
    try:
        sp.run(['systemd-run','--user','--quiet','--collect',sys.executable,str(Path(__file__).resolve()),token],timeout=1,check=True)
    except Exception:
        flag.unlink(missing_ok=True)
        raise
    ready=run/('dg-ready-'+token)
    for _ in range(100):
        if ready.exists():break
        time.sleep(.015)
    if not ready.exists():flag.unlink(missing_ok=True)
    ready.unlink(missing_ok=True)

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:guard(sys.argv[1])
