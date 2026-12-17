"""Offline tests. Run with /usr/bin/python3 -I test_lab.py from this directory."""
import contextlib, importlib.util, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('lab', Path(__file__).resolve().with_name('labcheck.py'))
lab=importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)
class LabTests(unittest.TestCase):
    def test_private_only(self):
        for addr in ['192.168.10.1','10.1.2.1','172.31.1.1']:
            self.assertTrue(lab.allowed_gateway(addr))
        for addr in [None,'','172.32.0.1','203.0.113.1','127.0.0.1','::1','example.invalid']:
            self.assertFalse(lab.allowed_gateway(addr))
    def test_gateway_off(self):
        with patch.object(lab,'call') as call:
            self.assertEqual(lab.ping_local('203.0.113.2'),dict(status='skipped'))
            call.assert_not_called()
    def test_missing_route(self):
        with patch.object(lab,'call',return_value=''):
            self.assertEqual(lab.route(),(None,None))
    def test_ambiguous_route(self):
        with patch.object(lab,'call',return_value='[{"dev":"one"},{"dev":"two"}]'):
            self.assertEqual(lab.route(),(None,None))
    def test_missing_links(self):
        with tempfile.TemporaryDirectory() as t,patch.object(lab,'route',return_value=(None,None)):
            r=lab.sample('health',fs=Path(t)); self.assertTrue(r['observations'])
    def test_gateway_result(self):
        with patch.object(lab,'call',return_value='10 packets transmitted, 9 received, 10% packet loss\nrtt min/avg/max/mdev = 1.0/2.5/4.0/0.1 ms'):
            r=lab.ping_local('192.168.1.1')
            self.assertEqual((r['mean_ms'],r['loss_pct']),(2.5,10.0))
    def test_offline_comparison(self):
        with tempfile.TemporaryDirectory() as t,patch.object(lab,'route',return_value=('eth0','192.168.1.1')),patch.object(lab,'call') as call:
            dev=Path(t)/'eth0'; (dev/'statistics').mkdir(parents=True)
            for n,v in [('duplex','full'),('operstate','up'),('speed','1000'),('statistics/rx_errors','20'),('statistics/tx_errors','1')]:
                (dev/n).write_text(v)
            a=lab.sample('baseline',fs=Path(t))
            self.assertNotIn('192.168',json.dumps(a));call.assert_not_called()
            (dev/'speed').write_text('100');(dev/'duplex').write_text('half')
            (dev/'statistics/rx_errors').write_text('25');(dev/'statistics/tx_errors').write_text('0')
            b=lab.sample('switch',fs=Path(t))
            self.assertIn('check half duplex',b['observations'])
            buf=io.StringIO()
            with contextlib.redirect_stdout(buf):lab.compare(a,b)
            for result in ['1000 -> 100','rx_errors 5','tx_errors counter reset']:
                self.assertIn(result,buf.getvalue())
if __name__=='__main__': unittest.main()
