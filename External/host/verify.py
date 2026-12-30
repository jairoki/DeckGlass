from pathlib import Path
import subprocess as sp, json,time
import display
def configure(node):
    for _ in range(12):
        nodes=json.loads(sp.check_output(['pw-dump'],timeout=4))
        media=next((n.get('info',{}).get('props',{}).get('media.name','') for n in nodes if n['id']==node),'')
        if media:break
        time.sleep(.2)
    name=media.removeprefix('kwin-screencast-')
    if not name.startswith('Virtual-virtual-xdp-kde-'):
        raise RuntimeError('Refusing internal screen: '+name)
    for _ in range(15):
        o=display.outputs().get(name)
        if o and o['enabled']:break
        time.sleep(.2)
    if not o or not o['enabled']:raise RuntimeError('No virtual screen')
    if o['replicationSource']:
        display.apply(['output.'+name+'.mirror.none'])
        time.sleep(.5)
        o=display.outputs()[name]
    if o['replicationSource']:raise RuntimeError('Still mirrored')
    import os,tablets
    w,h,hz=tablets.profile(os.environ['DECKGLASS_SERIAL'])
    def modes(o):
        return [m for m in o['modes'] if m['size']==dict(width=w,height=h) and abs(m['refreshRate']-hz)<1]
    matches=modes(o)
    if not matches:
        display.apply(['output.'+name+f'.addCustomMode.{w}.{h}.{hz*1000}.reduced'])
        time.sleep(.4)
        o=display.outputs()[name]
        matches=modes(o)
    if matches and str(o['currentModeId'])!=str(matches[0]['id']):
        display.apply(['output.'+name+'.mode.'+str(matches[0]['id'])])
        time.sleep(.6)
    o=display.outputs()[name]
    print('Independent output',name,o['size'],o['currentModeId'],flush=True)
