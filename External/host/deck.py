import tablets,presets,verify, signal, bridge, http.server, json, os, secrets, shutil, subprocess as sp, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ADB = str(ROOT/'platform-tools'/'adb')

PAGE=b''
TOKEN = '/' + secrets.token_urlsafe(22)

def adb(*args):
    return sp.check_output([ADB,'-s',os.environ['DECKGLASS_SERIAL'],*args],timeout=12,text=True).strip()

import sys
game='game' in sys.argv[1:]
def capture():
    if game:
        nodes=json.loads(sp.check_output(['pw-dump'],timeout=6))
        for n in nodes:
            p=n.get('info',{}).get('props',{})
            if p.get('media.class')=='Video/Source' and 'gamescope' in str(p).lower():
                return pipeline(['pipewiresrc','path='+str(n['id']),'do-timestamp=true'],())
        raise RuntimeError('Waiting for Gamescope video source')
    from portal import monitor
    node,fd=monitor()
    verify.configure(node)
    fds=(fd,)
    source=['pipewiresrc',f'fd={fd}',f'path={node}','do-timestamp=true']
    return pipeline(source,fds)

def pipeline(source,fds):
    return ['gst-launch-1.0','-e','-q',*source,'!','queue','leaky=downstream',
            'max-size-buffers=1','!','videorate','max-rate=120','drop-only=true','!',
            'videoconvert','n-threads=4','!','queue','max-size-buffers=1','leaky=downstream','!',
            'video/x-raw,format=I420','!','jpegenc','quality=87','!','fdsink','fd=1','sync=false'],fds

def frames(stream):
    buf = bytearray()
    while data := stream.read1(65536):
        buf.extend(data)
        while (end := buf.find(b'\xff\xd9')) >= 0:
            start = buf.find(b'\xff\xd8')
            if 0 <= start < end:
                yield bytes(buf[start:end+2])
            del buf[:end+2]
        if len(buf)>16000000:
            raise ValueError('Invalid JPEG stream')

class Viewer(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        if not presets.request(self,TOKEN+'/',game and 'external' in sys.argv):self.send_error(404)
    def do_GET(self):
        path=self.path.removeprefix(TOKEN+'/')
        if not self.path.startswith(TOKEN+'/'): return self.send_error(404)
        if path=='control':return bridge.control(self)
        if path=='pcm':return bridge.audio(self)
        if path.startswith('ack/') and path[4:].isdigit() and len(path)<26:
            delay=(time.monotonic_ns()-int(path[4:]))/1e6
            print('ack_ms %.2f'%delay,flush=True)
            self.send_response(204)
            self.end_headers()
            return
        if path not in ('','live','live/0','live/1','live/2'): return self.send_error(404)
        live=bool(path)
        if path.startswith('live/'):
            self.server.quality=[65,87,94][int(path[-1])]
            print('quality',self.server.quality,flush=True)
        self.send_response(200)
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Type','multipart/x-mixed-replace; boundary=deck' if live else 'text/html; charset=utf-8')
        self.end_headers()
        if not live:
            return self.wfile.write(PAGE)
        self.connection.settimeout(2)
        seq = 0
        try:
            while True:
                with self.server.cv:
                    self.server.cv.wait_for(lambda:self.server.seq!=seq,2)
                    if not self.server.seq: continue
                    seq,frame = self.server.seq,self.server.frame
                    stamp = getattr(self.server,"stamp",time.monotonic_ns())
                self.wfile.write(b'--deck\r\nContent-Type: image/jpeg\r\nX-Time: %d\r\nContent-Length: %d\r\n\r\n'%(stamp,len(frame))+frame+b'\r\n')
        except OSError: pass

def run():
    try:
        state=adb('shell','dumpsys','usb') if (ROOT/'charge.enabled').exists() else ''
        port_state=state.partition('id=port0')[2].partition('role_combinations=')[0]
        if 'power_role=source' in port_state and 'data_role=device' in port_state and 'can_change_power_role=true' in state:
            adb('shell','dumpsys','usb','set-port-roles','port0','sink','device')
            time.sleep(2)
    except sp.SubprocessError:
        print('USB power request unavailable',flush=True)
    cmd,fds = capture()
    bridge.virtual=not game
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Viewer) as server:
        server.cv = threading.Condition()
        server.panel=tablets.profile(os.environ['DECKGLASS_SERIAL'])
        server.seq = 0
        threading.Thread(target=server.serve_forever,daemon=True).start()
        port = server.server_port
        remote = "tcp:"+str(port)
        adb('reverse','--no-rebind',remote,'tcp:'+str(server.server_port))
        try:
            server.quality=87
            opened=False
            while True:
                q=server.quality
                args=['python3',str(ROOT/'encode.py')]+['video/x-raw,format=I420' if x=='video/x-raw,format=I420' else 'quality=87' if x.startswith('quality=') else x for x in cmd[3:]]
                with sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,pass_fds=fds) as proc:
                    try:
                        def pump():
                            for frame in frames(proc.stdout):
                                with server.cv:
                                    if not server.seq:print("First frame",presets.dimensions(frame),flush=True)
                                    server.frame=frame
                                    server.stamp=time.monotonic_ns()
                                    server.seq+=1
                                    server.cv.notify_all()
                        worker=threading.Thread(target=pump,daemon=True)
                        worker.start()
                        if not opened:
                            with server.cv:
                                if not server.cv.wait_for(lambda:server.seq,12):
                                    raise RuntimeError('No frames')
                            url=f'http://127.0.0.1:{port}{TOKEN}/'
                            adb('shell','am','start','-n','io.deckglass.external/.Monitor','--es','stream',url,'--es','sizes',presets.labels(server.panel),'--es','preset',presets.read(),'--es','mode','gameExternal' if 'external' in sys.argv else 'game' if game else 'external')
                            opened=True

                        check=time.monotonic()
                        while worker.is_alive():
                            if q!=server.quality:
                                q=server.quality
                                proc.stdin.write(str(q).encode()+bytes([10]))
                                proc.stdin.flush()
                            time.sleep(.15)
                            if time.monotonic()-check>3:
                                if game and 'external' in sys.argv:
                                    import session
                                    if not session.flag.exists():return
                                if adb('get-state')!='device':return
                                check=time.monotonic()
                        return
                    finally:
                        if proc.poll() is None:
                            proc.send_signal(signal.SIGINT)
                            try:proc.wait(3)
                            except sp.TimeoutExpired:proc.terminate()
                        worker.join(3)
        finally:

            bridge.reset()
            server.shutdown()
            try: adb('reverse','--remove',remote)
            except sp.SubprocessError: pass

if __name__=='__main__':
    import signal
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    try: run()
    except KeyboardInterrupt: pass