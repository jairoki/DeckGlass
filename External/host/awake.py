import os
from gi.repository import Gio,GLib
fd=None
cookie=None
bus=None
name='org.freedesktop.ScreenSaver'
path='/org/freedesktop/ScreenSaver'
def hold():
    global fd,cookie,bus
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        cookie=bus.call_sync(name,path,name,'Inhibit',GLib.Variant('(ss)',('DeckGlass','USB display connected')),None,0,1700,None).unpack()[0]
        print('Steam idle inhibited',flush=True)
    except Exception as e:print('screensaver',e,flush=True)
    try:
        sysbus=Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
        value,fds=sysbus.call_with_unix_fd_list_sync('org.freedesktop.login1','/org/freedesktop/login1','org.freedesktop.login1.Manager','Inhibit',GLib.Variant('(ssss)',('idle:sleep','DeckGlass','USB display connected','block')),None,0,1700,None,None)
        fd=fds.get(value.unpack()[0])
        print('Sleep inhibited',flush=True)
    except Exception as e:print('sleep',e,flush=True)
def release():
    global fd,cookie
    if fd is not None:
        os.close(fd)
        fd=None
    if cookie is not None:
        try:bus.call_sync(name,path,name,'UnInhibit',GLib.Variant('(u)',(cookie,)),None,0,1000,None)
        except Exception:pass
        cookie=None
