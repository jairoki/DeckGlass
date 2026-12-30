#!/usr/bin/env python3
"""DeckGlass user installer for SteamOS. No root or system partition changes."""
import sys,subprocess as sp,os,shutil,hashlib,tempfile,zipfile,time
from pathlib import Path
src=Path(__file__).resolve().parent
home=Path.home()
root=home/'.local/share/deckglass'
units=home/'.config/systemd/user'
service=units/'deckglass-external.service'
hook=units/'gamescope-session.service.d/90-deckglass.conf'
config=home/'.config/deckglass'
legacy=home/'DeckGlass'
apk='DeckGlass-1.5.apk'
cli=len(sys.argv)>1 or not shutil.which('kdialog') or not os.getenv('DISPLAY') and not os.getenv('WAYLAND_DISPLAY')
def run(*args,timeout=30,check=True):
    r=sp.run(args,timeout=timeout,text=True,capture_output=True)
    if check and r.returncode:raise RuntimeError(str(args[0])+' — '+(r.stderr or r.stdout or '실행 실패')[-500:])
    return r.stdout.strip()
def note(msg,error=False):
    print(msg,flush=True)
    if not cli:sp.run(['kdialog','--title','DeckGlass 1.5','--error' if error else '--msgbox',msg])
def ask(msg):
    if cli:return input(msg+' [y/N] ').strip().lower()=='y'
    return sp.call(['kdialog','--title','DeckGlass 1.5','--yesno',msg])==0
def menu(msg,items):
    if cli:
        print(msg)
        for key,text in items:print(key,'·',text)
        return input('선택 > ').strip()
    return run('kdialog','--title','DeckGlass 1.5','--menu',msg,*[x for pair in items for x in pair],check=False,timeout=None)
def system(*args,check=True):return run('systemctl','--user',*args,check=check,timeout=45)
def active(name):return system('is-active',name,check=False)=='active'
def verify():
    for line in (src/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split('  ',1)
        if hashlib.sha256((src/name).read_bytes()).hexdigest()!=digest:raise ValueError('파일 검사 실패 — '+name)
def check_tools():
    required=['systemctl','systemd-run','gst-inspect-1.0','gst-launch-1.0','pactl','parec','pw-dump','kscreen-doctor','steamosctl','gamescopectl','gamescope']
    missing=[t for t in required if not shutil.which(t)]
    if missing:raise RuntimeError('도구를 찾지 못했어 — '+', '.join(missing))
    for plugin in ['pipewiresrc','jpegenc','videoconvert','videorate','fdsink','queue']:
        run('gst-inspect-1.0',plugin)
    run('/usr/bin/python3','-c','import evdev,gi; gi.require_version("Gst","1.0"); from gi.repository import Gst,Gio,GLib')
    binary=Path('/usr/bin/gamescope').read_bytes()
    if not all(x in binary for x in [b'drm_ignore_internal_connectors',b'using saved mode %dx%d@%d of the virtual screen',b'Virtual screen']):
        raise RuntimeError('현재 Gamescope가 가상 외부 화면을 지원하지 않아. SteamOS를 업데이트하고 다시 실행해 줘.')
def prepare_adb(stage):
    tools=stage/'platform-tools'
    tools.mkdir()
    adb=tools/'adb'
    for f in [root/'platform-tools/adb',legacy/'platform-tools/adb',Path('/usr/bin/adb')]:
        if f.is_file() and os.access(f,os.X_OK):
            if f==Path('/usr/bin/adb'):adb.symlink_to(f)
            else:
                shutil.copy2(f,adb)
                if (f.parent/'adb.bin').exists():
                    shutil.copy2(f.parent/'adb.bin',tools/'adb.bin')
                    for lib in f.parent.glob('libfmt.so*'):
                        shutil.copy2(lib,tools/lib.name,follow_symlinks=False)
            break
    else:
        if not ask('Google Android SDK Platform Tools 약관을 확인하고 동의하면 Linux용 ADB를 다운로드해. 계속할까?\nhttps://developer.android.com/tools/releases/platform-tools'):raise SystemExit(0)
        print('Google에서 ADB 다운로드 중…',flush=True)
        archive=stage/'tools.zip'
        run('curl','-fsSL','--proto','=https','--proto-redir','=https','--retry','2','https://dl.google.com/android/repository/platform-tools-latest-linux.zip','-o',archive,timeout=240)
        with zipfile.ZipFile(archive) as z:adb.write_bytes(z.read('platform-tools/adb'))
        archive.unlink()
        adb.chmod(0o700)
    run(adb,'version')
    return adb
def install_app(adb,package):
    print('안드로이드 기기 한 대를 USB로 연결하고 안드로이드 기기에서 디버깅을 허용해 줘. 최대 120초 동안 기다릴게.',flush=True)
    run(adb,'start-server')
    run(adb,'-d','wait-for-device',timeout=120)
    serial=run(adb,'-d','get-serialno')
    def call(*args):return run(adb,'-s',serial,*args,timeout=90)
    if int(call('shell','getprop','ro.build.version.sdk'))<33:raise ValueError('Android 13 이상이 필요해.')
    print('연결된 기기 — '+call('shell','getprop','ro.product.model'),flush=True)
    if 'Success' not in call('install','-r',package):raise RuntimeError('APK 설치를 확인할 수 없어.')
    path=call('shell','pm','path','io.deckglass.external').removeprefix('package:')
    if not path.startswith('/data/app/') or not path.endswith('/base.apk') or not all(c.isalnum() or c in '/.~_+=-' for c in path):raise ValueError('설치 경로 확인 실패')
    if call('shell','sha256sum',path).split()[0]!=hashlib.sha256(package.read_bytes()).hexdigest():raise ValueError('앱 버전이 달라.')
def choose(mode):
    if mode not in ('speed','quality','sharp','ultra'):raise ValueError('모드를 다시 선택해 줘.')
    config.mkdir(parents=True,exist_ok=True)
    (config/'game-mode').write_text(mode+'\n')
def backup(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for f in (service,hook,config/'game-mode',home/'.config/gamescope/modes.cfg',home/'.config/gamescope/edid.bin.modes'):
        if f.is_file():shutil.copy2(f,folder/f.name)
def restore(folder,f):
    if (folder/f.name).exists():shutil.copy2(folder/f.name,f)
    else:f.unlink(missing_ok=True)
def install(mode):
    verify()
    check_tools()
    if active('gamescope-session'):raise RuntimeError('게임을 저장하고 데스크톱 모드에서 실행해 줘.')
    if root.is_symlink() or (root.exists() and not (root/'.managed').exists()):raise RuntimeError('설치 경로에 다른 파일이 있어. 폴더를 보존했어.')
    for f in (hook,service):
        if f.is_symlink() or f.exists() and 'deckglass' not in f.read_text().lower():raise RuntimeError('기존 설정과 충돌해 — '+str(f))
    if active('deckglass.service'):raise RuntimeError('기존 DeckGlass 복제 서비스를 먼저 중지해 줘.')
    root.parent.mkdir(parents=True,exist_ok=True)
    units.mkdir(parents=True,exist_ok=True)
    hook.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        folder=Path(tmp)
        stage=folder/'app'
        stage.mkdir()
        for line in (src/'SHA256SUMS').read_text().splitlines():
            name=line.split('  ',1)[1]
            if name.startswith('host/'):shutil.copy2(src/name,stage/Path(name).name)
        shutil.copy2(src/apk,stage/apk)
        (stage/'.managed').touch()
        (stage/'game.enabled').touch()
        if (legacy/'gs-backup').exists():
            (stage/'legacy-vkms').touch()
            (stage/'charge.enabled').touch()
        for token in (root/'.screen-restore',legacy/'.screen-restore'):
            if token.exists():
                shutil.copy2(token,stage/'.screen-restore')
                break
        if (root/'last-modes').exists():shutil.copy2(root/'last-modes',stage/'last-modes')
        adb=prepare_adb(stage)
        backup(folder/'previous')
        if (root/'original').is_dir():shutil.copytree(root/'original',stage/'original')
        else:backup(stage/'original')
        old=active(service.name)
        enabled=system('is-enabled',service.name,check=False)=='enabled'
        if old:system('stop',service.name)
        moved=False
        try:
            install_app(adb,stage/apk)
            if root.exists():root.rename(folder/'old')
            stage.rename(root)
            moved=True
            choose(mode)
            shutil.copy2(root/service.name,service)
            shutil.copy2(root/hook.name,hook)
            system('daemon-reload')
            system('enable','--now',service.name)
            if not active(service.name):raise RuntimeError('자동 연결 서비스를 시작하지 못했어.')
        except BaseException:
            if moved:
                system('disable','--now',service.name,check=False)
                root.rename(stage)
            if (folder/'old').exists() and not root.exists():(folder/'old').rename(root)
            for f in (service,hook,config/'game-mode'):restore(folder/'previous',f)
            system('daemon-reload',check=False)
            if enabled:system('enable',service.name,check=False)
            if old:system('start',service.name,check=False)
            raise
    note('설치 완료 ♪\nKDE 공유 창에서는 가상 화면을 선택해 줘. 게임을 저장하고 USB를 연결한 채 게임 모드로 돌아가면 선택한 모드가 적용돼.')
def remove():
    if root.is_symlink() or not (root/'.managed').is_file():raise RuntimeError('이 설치 프로그램이 관리하는 버전을 찾지 못했어.')
    if active('gamescope-session'):raise RuntimeError('데스크톱 모드에서 제거해 줘.')
    if not ask('스팀덱의 DeckGlass 1.5와 자동 실행 설정을 제거할까? 안드로이드 기기 앱은 남아 있어.'):return
    system('disable','--now',service.name)
    for f in (service,hook):
        if f.exists() and f.read_bytes()==(root/f.name).read_bytes():f.unlink()
    restore(root/'original',config/'game-mode')
    # Preserve other monitors and user settings changed since installation.
    modes=home/'.config/gamescope/modes.cfg'
    if modes.is_file():
        saved=root/'original/modes.cfg'
        old=saved.read_text().splitlines() if saved.exists() else []
        lines=[x for x in modes.read_text().splitlines() if not x.startswith('Virtual screen:')]
        lines.extend(x for x in old if x.startswith('Virtual screen:'))
        modes.write_text(''.join(x+'\n' for x in lines))
    cache=home/'.config/gamescope/edid.bin.modes'
    if cache.exists() and (root/'last-modes').is_file() and cache.read_bytes()==(root/'last-modes').read_bytes():restore(root/'original',cache)
    system('daemon-reload')
    shutil.rmtree(root)
    note('스팀덱 자동 실행 제거 완료 ♪ 안드로이드 기기의 설정 → 애플리케이션에서 DeckGlass를 삭제할 수 있어.')
def main():
    os.umask(0o077)
    action=sys.argv[1] if len(sys.argv)>1 else menu('DeckGlass 1.5  ·  USB 가상 모니터',[('install','설치 또는 업데이트'),('tablet','다른 안드로이드 기기에 앱 설치'),('mode','다음 게임 모드 선택'),('check','호환성 검사'),('remove','스팀덱에서 제거')])
    if not action:return
    if action=='check':
        verify()
        check_tools()
        note('패키지와 필수 도구 확인 완료 ♪ USB 연결과 실제 출력은 설치 후 확인해 줘.')
    elif action=='remove':remove()
    elif action=='tablet':
        if not (root/'.managed').exists():raise RuntimeError('스팀덱에 먼저 설치해 줘.')
        install_app(root/'platform-tools/adb',root/apk)
        note('안드로이드 기기 앱 설치 완료 ♪')
    elif action in ('install','mode'):
        mode=sys.argv[2] if len(sys.argv)>2 else menu('USB를 연결한 채 다음 게임 모드 진입 시 적용돼.',[('speed','1  고프레임  ·  1600 × 998'),('quality','2  균형  ·  1920 × 1200'),('sharp','3  선명  ·  2240 × 1400'),('ultra','4  초고화질  ·  2560 × 1600')])
        if not mode:return
        if mode not in ('speed','quality','sharp','ultra'):raise ValueError('speed / quality / sharp / ultra를 선택해 줘.')
        if action=='install':
            if not cli and not ask('USB 디버깅을 승인한 안드로이드 기기 한 대를 연결해 줘. 앱 설치 후 같은 APK가 있는 승인 기기에 화면을 자동 공유하고 게임 모드에서 내장 화면을 꺼. 설치할까?'):return
            install(mode)
        else:
            choose(mode)
            note('저장 완료 ♪ 다음 게임 모드 진입 시 적용돼.')
    else:raise ValueError('install / tablet / mode / check / remove')
if __name__=='__main__':
    try:main()
    except Exception as e:
        note('작업을 완료하지 못했어.\n'+str(e),True)
        sys.exit(1)
