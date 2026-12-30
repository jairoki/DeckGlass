import sys,tempfile,unittest,zipfile,hashlib,runpy
from pathlib import Path
from unittest.mock import patch,Mock
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/'host'))
import presets

class Release(unittest.TestCase):
 def test_android_panels(self):
    for w,h,hz in [(2400,1080,120),(1920,1080,60),(2208,1768,90),(1280,800,60),(2560,1600,120)]:
        labels=presets.labels((w,h,hz)).split('_')
        self.assertEqual(len(set(labels)),4)
        for size in labels:
            x,y=map(int,size.split('x'))
            self.assertTrue(x<=w and y<=h and x%2==y%2==0)
            self.assertLess(abs(x/y-w/h),.012)
            self.assertIn(size+'@'+str(hz),presets.choices(w,h,hz,'sharp'))
 def test_profiles(self):
    with tempfile.TemporaryDirectory() as tmp,patch.object(presets,'path',Path(tmp)/'mode'):
        for mode,res in zip(('speed','quality','sharp','ultra'),('1600x998','1920x1200','2240x1400','2560x1600')):
            client=Mock(path='/token/profile/'+mode)
            self.assertTrue(presets.request(client,'/token/'))
            client.send_response.assert_called_once_with(204)
            self.assertEqual(presets.read(),mode)
            self.assertEqual(presets.choices(2960,1848,120,mode)[0],res+'@120')
        self.assertFalse(presets.request(Mock(path='/other/profile/speed'),'/token/'))
        with self.assertRaises(ValueError):presets.save('bad')
        for pair in ((1920,1200),(1280,800),(2400,1600)):
            for m in presets.choices(*pair,60,'ultra'):
                w,h=map(int,m.split('@')[0].split('x'))
                self.assertTrue(w<=pair[0] and h<=pair[1] and m.endswith('@60'))
 def test_private_files_and_archive(self):
    with zipfile.ZipFile(base.parent/'DeckGlass-1.5.zip') as z:
        self.assertIsNone(z.testzip())
        self.assertEqual(len(z.namelist()),18)
        for n in z.namelist():
            self.assertNotIn('..',n)
            self.assertFalse(n.endswith(('.p12','.bin','.pyc','.log','/tablet','/.screen-restore')))
        self.assertTrue(z.getinfo('DeckGlass-1.5/Start.sh').external_attr>>16 & 64)
 def test_install_update_remove_with_simulated_system(self):
    with tempfile.TemporaryDirectory() as tmp,patch.object(Path,'home',return_value=Path(tmp)):
        setup=runpy.run_path(str(base.parent/'DeckGlass-1.5/setup.py'))
        env=setup['main'].__globals__
        state=set()
        def fake(*args,**kwargs):
            if args[0]=='enable':state.add(args[-1])
            if args[0] in ('stop','disable'):state.discard(args[-1])
        env.update(system=fake,active=lambda n:n in state,ask=lambda _:True,prepare_adb=lambda x:None,check_tools=lambda:None,install_app=lambda *args:None,note=lambda *args:None)
        setup['install']('speed')
        self.assertTrue(setup['hook'].exists())
        setup['install']('quality')
        self.assertEqual((setup['config']/'game-mode').read_text().strip(),'quality')
        setup['remove']()
        self.assertFalse(setup['root'].exists() or setup['service'].exists() or setup['hook'].exists())
if __name__=='__main__':unittest.main()
