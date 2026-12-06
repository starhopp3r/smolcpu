"""Synthetic waveforms test the release endpoint; none are pad measurements."""
import unittest
from measure import released


class ReleaseTest(unittest.TestCase):
    def test_signed_last_entry(self):
        # (seconds, PAD volts, terminal amps). First dip is followed by a rebound
        # of opposite sign; the final +0.33 mA crossing is at 3.5 ns, PAD=0.9 V.
        for sign in (1, -1):
            samples = [(t*1e-9, v, i*sign*1e-3) for t, v, i in
                       [(0, 0.2, -3), (1, 0.3, -2), (2, 0.5, 0),
                        (3, 0.8, 0.66), (4, 1.0, 0), (12, 2.0, 0)]]
            t, v = released(samples, 0.5e-9)
            self.assertAlmostEqual(t*1e9, 3.5)
            self.assertAlmostEqual(v, 0.9)

    def test_voltage_return_without_current_release(self):
        with self.assertRaises(ValueError):
            released([(0, 0, -.003), (5e-9, 2, -.003), (20e-9, 3.3, -.003)], 1e-9)

    def test_missing_transition(self):
        with self.assertRaises(ValueError):
            released([(0, 0, 0), (5e-9, 2, 0), (20e-9, 3.3, 0)], 1e-9)


if __name__ == '__main__':
    unittest.main()
