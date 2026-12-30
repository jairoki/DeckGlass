"""Switch only a verified KDE virtual screen session, with an independent recovery timer."""
import os,json,time,sys,subprocess as sp
from pathlib import Path
state=Path(os.environ.get('XDG_RUNTIME_DIR','/run/user/'+str(os.getuid())))/'deckglass-display.json'
def outputs():
    return {o['name']:o for o in json.loads(sp.check_output(['kscreen-doctor','-j'],timeout=3))['outputs']}
def apply(args):
    sp.run(['kscreen-doctor',*args],timeout=3,check=True)
def restore():
    if not state.exists():return
    data=json.loads(state.read_text())
    screens=outputs()
    args=[]
    for name,item in data.items():
        if name in screens:
            args.extend(['output.'+name+'.enable','output.'+name+'.position.%d,%d'%(item['pos']['x'],item['pos']['y']),'output.'+name+'.priority.'+str(item['priority'])])
    try:
        apply(args)
    finally:
        if not outputs().get('eDP-1',{}).get('enabled'):
            apply(['output.eDP-1.enable','output.eDP-1.position.0,0'])
    if outputs().get('eDP-1',{}).get('enabled'):
        state.unlink(missing_ok=True)
        print('Restored internal screen',flush=True)
def guard():
    while state.exists():
        try:
            if time.time()-state.stat().st_mtime>6:
                restore()
        except Exception as e:print(e,flush=True)
        time.sleep(1)
def toggle(enable):
    if not enable:
        restore()
        return
    if state.exists():
        state.touch(exist_ok=True)
        return
    screens=outputs()
    active={k:v for k,v in screens.items() if v['enabled']}
    names=[k for k in active if k.startswith('Virtual-virtual-xdp-kde-')]
    if len(active)==1 and len(names)==1 and 'eDP-1' in screens:
        # KWin can remember the last tablet-only layout across portal sessions.
        active['eDP-1']={'pos':{'x':0,'y':0},'priority':1}
    if len(active)!=2 or len(names)!=1 or 'eDP-1' not in active or active[names[0]].get('replicationSource'):raise RuntimeError('Independent virtual display required')
    name=names[0]
    state.write_text(json.dumps({k:{'pos':v['pos'],'priority':v['priority']} for k,v in active.items()}))
    try:
        sp.run(['systemd-run','--user','--collect','--quiet','--setenv=WAYLAND_DISPLAY='+os.getenv('WAYLAND_DISPLAY','wayland-0'),sys.executable,str(Path(__file__).resolve())],check=True,timeout=2)
        apply(['output.'+name+'.position.0,0','output.'+name+'.priority.1','output.eDP-1.disable'])
        current=outputs()
        if not current[name]['enabled'] or current.get('eDP-1',{}).get('enabled'):raise RuntimeError('Screen switch failed')
        print('Tablet only',flush=True)
    except Exception:
        restore()
        raise
if __name__=='__main__':guard()
