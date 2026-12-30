"""Select one USB transport, verified against the locally distributed APK."""
import hashlib,re,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parent
def select():
    def adb(*args):
        return sp.check_output([root/'platform-tools/adb',*args],timeout=2,stderr=sp.DEVNULL,text=True).strip()
    try:
        serial=adb('-d','get-serialno')
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',serial):return
        path=adb('-s',serial,'shell','pm','path','io.deckglass.external').removeprefix('package:')
        if not re.fullmatch(r'/data/app/[a-zA-Z0-9_.~+/=-]+/base[.]apk',path):return
        digest=adb('-s',serial,'shell','sha256sum',path).split()
        if digest and digest[0]==hashlib.sha256((root/'DeckGlass-1.5.apk').read_bytes()).hexdigest():
            return serial
    except (OSError,sp.SubprocessError):pass

def profile(serial):
    def shell(*args):
        return sp.check_output([root/'platform-tools/adb','-s',serial,'shell',*args],timeout=1.5,text=True)
    try:
        match=re.search(r'(?:Physical size|Override size):\s*(\d+)x(\d+)',shell('wm','size'))
        if match:
            w,h=sorted(map(int,match.groups()),reverse=True)
            if 600<=h<=w<=8192:
                scale=min(1,2960/w,1848/h)
                line=next((l for l in shell('dumpsys','display').splitlines() if 'supportedModes' in l),'')
                rates=[float(x) for x in re.findall(r'\b(?:fps|refreshRate)[= ]+([0-9.]+)',line)]
                hz=min(120,round(max(rates or [60])))
                return int(w*scale)//2*2,int(h*scale)//2*2,max(60,hz)
    except (ValueError,OSError,sp.SubprocessError):pass
    return 1920,1200,60
