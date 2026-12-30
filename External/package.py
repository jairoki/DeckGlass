from pathlib import Path
import zipfile,hashlib,shutil
src=Path(__file__).resolve().parent
root=src.parent
out=root/'DeckGlass-1.5'
out.mkdir(exist_ok=True)
(out/'host').mkdir(exist_ok=True)
files=[src/'release'/'setup.py',src/'release'/'Start.sh',root/'DeckGlass-1.5.apk']
files.extend(src/'host'/x for x in 'awake.py bridge.py deck.py display.py encode.py portal.py presets.py session.py tablets.py verify.py watch.py deckglass-external.service 90-deckglass.conf'.split())
if (src/'release/Guide.html').exists():files.append(src/'release/Guide.html')
items=[]
for f in files:
    dst=out/('host' if f.parent.name=='host' else '')/f.name
    data=f.read_bytes()
    if f.suffix!='.apk':data=data.replace(b'\r\n',b'\n')
    dst.write_bytes(data)
    items.append(dst)
manifest=out/'SHA256SUMS'
manifest.write_bytes(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(out).as_posix()+'\n' for f in items).encode())
items.append(manifest)
with zipfile.ZipFile(root/'DeckGlass-1.5.zip','w') as z:
    for f in items:
        info=zipfile.ZipInfo.from_file(f,f.relative_to(root).as_posix())
        info.create_system=3
        info.external_attr=(0o100755 if f.name=='Start.sh' else 0o100644)<<16
        z.writestr(info,f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(root/'DeckGlass-1.5.zip') as z:
    assert z.testzip() is None
    print(len(z.namelist()),'files')
