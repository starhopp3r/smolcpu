"""Synthetic release tests and a missing-endpoint control, not pad evidence."""
import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from measure import Missing, release_delay, released

BAND = .00033


class ReleaseTest(unittest.TestCase):
    def test_signed_last_entry(self):
        for sign in (1, -1):
            samples = [(t*1e-9, v, i*sign*1e-3) for t, v, i in
                       [(0, .2, -3), (1, .3, -2), (2, .5, 0),
                        (3, .8, .66), (4, 1., 0), (12, 2., 0)]]
            t, v, level = released(samples, .5e-9, BAND)
            self.assertAlmostEqual(t*1e9, 3.5)
            self.assertAlmostEqual(v, .9)
            self.assertEqual(level, sign*BAND)

    def test_signed_reversal_cross_check(self):
        # Across zero |sampled I| would yield 3.333 ps; signed interpolation gives 2 ps.
        for sign, key in ((1, 'release_pos'), (-1, 'release_neg')):
            samples = [(0, 0, sign*.000660), (5e-12, .25, -sign*.000165), (10e-9, 2, 0)]
            ns, v, _ = release_delay(samples, 0, f'{key} = 2e-12', BAND)
            self.assertAlmostEqual(ns*1000, 2)
            self.assertAlmostEqual(v, .1)

    def test_voltage_return_without_current_release(self):
        with self.assertRaises(Missing):
            released([(0, 0, -.003), (5e-9, 2, -.003), (20e-9, 3.3, -.003)], 1e-9, BAND)

    def test_missing_transition(self):
        with self.assertRaises(Missing):
            released([(0, 0, 0), (5e-9, 2, 0), (20e-9, 3.3, 0)], 1e-9, BAND)

    def test_short_observation(self):
        with self.assertRaisesRegex(Missing, 'less than 5 ns'):
            released([(0, 0, -.003), (1e-9, 1, -.003), (2e-9, 2, 0), (5e-9, 3, 0)], .5e-9, BAND)

    def test_same_current_trajectory_differs_by_band(self):
        samples = [(0, 0, -.0006), (10e-9, 1, 0), (20e-9, 2, 0)]
        for band, ns in ((.000297, 5.05), (.000363, 3.95)):
            t, pad, boundary = released(samples, 0, band)
            self.assertAlmostEqual(t*1e9, ns)
            self.assertAlmostEqual(pad, ns/10)
            self.assertEqual(boundary, -band)

    def test_missing_release_json_not_empty_or_shadowed(self):
        # Charge-consistent synthetic A=0 that turns on but never releases. OE pulse is valid.
        here = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=here) as scratch:
            path = Path(scratch)
            clamp = lambda x: max(0, min(1, x))
            with gzip.open(path/'wave.txt.gz', 'wt') as stream:
                print('time v(oe) v(a) v(bias) v(pad) i(vsense) v(y)', file=stream)
                for j in range(18001):
                    ns = j/100
                    oe = 3.00 * (clamp((ns-20)/.625) - clamp((ns-60.625)/.625))
                    pad = 2.97 - 2.93*clamp((ns-22)/2)
                    # C * dV/dt over ramp; half-weight at its two corners.
                    ic = -.01465 * (1 if 2200 < j < 2400 else .5 if j in (2200, 2400) else 0)
                    print(ns*1e-9, oe, 0, 2.97, pad, ic+(pad-2.97)/1000, 3.00 if pad>1.485 else 0,
                          file=stream)
            delay = (22 + 2*1.485/2.93 - 20.3125)*1e-9
            (path/'ngspice.log').write_text(f'No. of Data Rows : 18001\nenable50 = {delay}\n')
            (path/'wave.txt').write_text('unverified decoy; must not be used')
            cli = subprocess.run([sys.executable, str(here/'measure.py'), str(path), '0', '10', '3.00', '2.97'],
                                 capture_output=True, text=True)
            self.assertNotEqual(cli.returncode, 0)
            result = json.loads(cli.stdout)
            self.assertEqual(result['status'], 'missing')
            self.assertIsNone(result['release_ns'])
            self.assertIn('release', result['missing'])
            self.assertIn('return50', result['missing'])
            self.assertAlmostEqual(result['enable_ns'], delay*1e9)


if __name__ == '__main__':
    unittest.main()
