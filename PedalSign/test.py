import unittest,tempfile,os
from unittest.mock import patch
import pedal as p
from pathlib import Path
src=Path(__file__).resolve().parent
class Test(unittest.TestCase):
 def setUp(self):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
    p.ROOT=Path(t.name);p.CLI=p.ROOT/'cli';p.STATE=p.ROOT/'state.json'
    p.CLI.write_text('test')
    sha=p.digest(p.CLI)
    (p.ROOT/(sha+'.ipa')).write_text('test')
    p.write(dict(device='phone',cli=sha,sha=sha,last=100))
    for k in ('notify','devices','sp.run','time.time'):
        m=patch('pedal.'+k);setattr(self,k.split('.')[-1],m.start());self.addCleanup(m.stop)
    self.devices.return_value=['phone'];self.time.return_value=86500;self.run.return_value.returncode=0
 @unittest.skipUnless((src/"BikeOS-Connect-unsigned.ipa").is_file(), "IPA tested during packaging")
 def test_ipa(self):
    self.assertEqual(p.info(src/'BikeOS-Connect-unsigned.ipa'),('com.bogdan0206.bikeosconnect','2.1.0'))
 def test_day(self):
    self.time.return_value=86499;p.refresh();self.run.assert_not_called()
    self.time.return_value=86500;p.refresh();p.refresh();self.run.assert_called_once()
    self.assertEqual(p.read()['last'],86500)
    self.assertEqual(self.run.call_args.kwargs['stdin'],p.sp.DEVNULL)
 def test_other(self):
    self.devices.return_value=['wrong'];p.refresh();self.run.assert_not_called()
    self.devices.return_value=['phone'];p.refresh();self.run.assert_called_once()
 def test_failure(self):
    self.run.return_value.returncode=2
    with self.assertRaises(SystemExit):p.refresh()
    p.refresh();self.run.assert_called_once();self.assertTrue(p.read()['blocked'])
    self.run.return_value.returncode=0;p.refresh(True);self.assertFalse(p.read()['blocked'])
 def test_tamper(self):
    (p.ROOT/(p.read()['sha']+'.ipa')).write_bytes(b'changed')
    p.refresh();self.run.assert_not_called();self.assertTrue(p.read()['blocked'])
 def test_busy(self):
    guard=p.lock()
    with self.assertRaises(SystemExit):p.refresh()
    guard.close()
if __name__=='__main__':unittest.main()
