import os,time,subprocess as sp,secrets,http.server,threading
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
adb_path=str(root/'platform-tools'/'adb')
import tablets,presets
serial=None
def call(*args):
    return sp.check_output([adb_path,'-s',serial,*args],timeout=10,text=True).strip()
def connected():
    try:return sp.check_output([adb_path,'-d','get-serialno'],stderr=sp.DEVNULL,timeout=4,text=True).strip()==serial and call('get-state')=='device'
    except sp.SubprocessError:return False
def active(service):
    return sp.run(['systemctl','--user','is-active','--quiet',service]).returncode==0
def gate(game=False):
    token='/'+secrets.token_urlsafe(22)+'/'
    mirror=threading.Event()
    switch=threading.Event()
    class Gate(http.server.BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_POST(self):
            if presets.request(self,token):return
            if game and self.path==token+'mirror':mirror.set()
            elif self.path!=token:return self.send_error(404)
            self.send_response(204)
            self.end_headers()
            switch.set()
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Gate) as srv:
        port='tcp:'+str(srv.server_port)
        call('reverse','--no-rebind',port,port)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:
            call('shell','am','start','-n','io.deckglass.external/.Monitor','--es','sizes',presets.labels(tablets.profile(serial)),'--es','preset',presets.read(),'--es','gate','http://127.0.0.1:'+str(srv.server_port)+token,'--es','mode','game' if game else 'desktop')
            while not switch.wait(1):
                if not connected() or active('plasma-kwin_wayland'):return
            if connected() and mirror.is_set():
                if active('gamescope-session'):sp.run(['python3','-u','deck.py','game'])
            elif connected():
                sp.run(['steamosctl','switch-to-desktop-mode','plasma.desktop'],check=True,timeout=15)
                for i in range(45):
                    if active('plasma-kwin_wayland'):break
                    time.sleep(1)
        finally:
            srv.shutdown()
            try:call('reverse','--remove',port)
            except sp.SubprocessError:pass
def launch():
    if active('plasma-kwin_wayland'):
        env=os.environ.copy()
        for line in sp.check_output(['systemctl','--user','show-environment'],text=True).splitlines():
            k,_,v=line.partition('=')
            if k in ('DISPLAY','WAYLAND_DISPLAY','XAUTHORITY','XDG_SESSION_TYPE','XDG_CURRENT_DESKTOP'):env[k]=v
        if not env.get('WAYLAND_DISPLAY'):return
        # VKMS left by the optional driver test can intercept KDE windows.
        if (root/'legacy-vkms').exists() and Path('/sys/class/drm/card1-Virtual-1').exists() and Path('/sys/class/drm/card0-eDP-1/enabled').read_text().strip()=='enabled':
            sp.run(['kscreen-doctor','output.Virtual-1.disable'],env=env,timeout=4)
        result=sp.run(['python3','-u','deck.py'],env=env)
        if result.returncode==42:
            while connected() and active('plasma-kwin_wayland'):time.sleep(2)
    elif active('gamescope-session'):
        import session
        if session.flag.exists() and session.external():
            sp.run(['python3','-u','deck.py','game','external'])
        else:gate(True)
    elif active('plasma-kwin_x11'):
        gate()
while True:
    try:
        serial=tablets.select()
        if serial:
            os.environ['DECKGLASS_SERIAL']=serial
            launch()
    except Exception as e:print('Connection:',type(e).__name__,flush=True)
    time.sleep(2)
