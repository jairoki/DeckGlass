import hashlib, unittest
from unittest.mock import patch
import tablets

class Selection(unittest.TestCase):
    def run_device(self, serial, size, fps, valid=True):
        digest=hashlib.sha256(b"apk").hexdigest() if valid else 'invalid'
        replies=[serial,'package:/data/app/~~random/app-xyz==/base.apk',digest+'  /data/app/base.apk','Physical size: '+size,'supportedModes [{fps='+str(fps)+'}]']
        with patch.object(tablets.sp,'check_output',side_effect=replies),patch.object(tablets.Path,'read_bytes',return_value=b'apk'):
            selected=tablets.select()
            return selected,tablets.profile(selected) if selected else None
    def test_different_tablets(self):
        for serial,size,hz,expected in [('First','1848x2960',120,(2960,1848,120)),('Second','1600x2560',90,(2560,1600,90)),('Third','1200x1920',60,(1920,1200,60))]:
            self.assertEqual(self.run_device(serial,size,hz),(serial,expected))
    def test_wrong_apk(self):
        self.assertEqual(self.run_device('Other','1600x2560',120,False),(None,None))
    def test_ambiguous_usb(self):
        with patch.object(tablets.sp,'check_output',side_effect=tablets.sp.CalledProcessError(1,'adb')):
            self.assertIsNone(tablets.select())
if __name__=='__main__':unittest.main()
