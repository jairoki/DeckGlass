from gi.repository import Gio, GLib
bus = Gio.bus_get_sync(Gio.BusType.SESSION,None)
name = 'org.freedesktop.portal.Desktop'
path = '/org/freedesktop/portal/desktop'
iface = 'org.freedesktop.portal.ScreenCast'

def request(method, sig, *args, **opts):
    import secrets
    token = 'dg'+secrets.token_hex(8)
    opts['handle_token'] = GLib.Variant('s',token)
    handle = path+'/request/'+bus.get_unique_name()[1:].replace('.','_')+'/'+token
    loop = GLib.MainLoop()
    reply = []
    def done(bus,sender,obj,interface,signal,params):
        reply.extend(params.unpack())
        loop.quit()
    sub = bus.signal_subscribe(name,'org.freedesktop.portal.Request','Response',handle,None,0,done)
    timer = GLib.timeout_add_seconds(600,loop.quit)
    try:
        bus.call_sync(name,path,iface,method,GLib.Variant('('+sig+'a{sv})',(*args,opts)),None,0,-1,None)
        loop.run()
    finally:
        bus.signal_unsubscribe(sub)
        if reply: GLib.source_remove(timer)
    if not reply or reply[0]: raise SystemExit(42)
    return reply[1]

def monitor():
    import secrets
    session = request('CreateSession','',session_handle_token=GLib.Variant('s','dg'+secrets.token_hex(8)))['session_handle']
    import os,tempfile
    from pathlib import Path
    token_file=Path(__file__).resolve().parent/'.screen-restore'
    def get(key):
        return bus.call_sync(name,path,'org.freedesktop.DBus.Properties','Get',GLib.Variant('(ss)',(iface,key)),None,0,3000,None).unpack()[0]
    options={'types':GLib.Variant('u',4 & get('AvailableSourceTypes')),'cursor_mode':GLib.Variant('u',2)}
    if get('version')>=4:
        options['persist_mode']=GLib.Variant('u',2)
        if token_file.exists():
            options['restore_token']=GLib.Variant('s',token_file.read_text().strip())
    request('SelectSources','o',session,**options)
    answer=request('Start','os',session,'')
    node=answer['streams'][0][0]
    if answer.get('restore_token'):
        with tempfile.NamedTemporaryFile(dir=token_file.parent,mode='w',delete=False) as tmp:
            tmp.write(answer['restore_token'])
        os.replace(tmp.name,token_file)
        print('Saved screen approval',flush=True)
    elif 'restore_token' in options:
        token_file.unlink(missing_ok=True)
    result,fds = bus.call_with_unix_fd_list_sync(name,path,iface,'OpenPipeWireRemote',GLib.Variant('(oa{sv})',(session,{})),None,0,-1,None,None)
    return node,fds.get(result.unpack()[0])
