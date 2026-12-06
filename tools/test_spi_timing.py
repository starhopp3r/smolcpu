"""Offline regression checks for the SPI report parser; no STA invocation."""
import unittest
from pathlib import Path
from tools.spi_timing import analyze, receive_pin

REPORTS = Path(__file__).resolve().parents[1] / 'docs/spi-timing'


class TimingReports(unittest.TestCase):
    def test_baseline_reproduces_independent_recovery_number(self):
        text = (REPORTS/'e22bc76/max_ss_125C_3v00.rpt').read_text()
        self.assertAlmostEqual(analyze(text, 1)['ram_to_flash_min_ns'], 98.14217)
        self.assertAlmostEqual(analyze(text, 2)['ram_to_flash_min_ns'], 198.14217)

    def test_final_nine_views_have_required_paths(self):
        paths = list((REPORTS/'recovery-075640').glob('*.rpt'))
        self.assertEqual(len(paths), 9)
        budgets = [analyze(p.read_text(), 2) for p in paths]
        self.assertAlmostEqual(min(b['ram_to_flash_min_ns'] for b in budgets), 198.24313)
        self.assertTrue(all(b['gate_setup_ns'] > 0 and b['gate_hold_ns'] > 0 for b in budgets))

    def test_missing_path_or_sta_error_is_not_passing(self):
        text = (REPORTS/'e22bc76/max_ss_125C_3v00.rpt').read_text()
        for bad in [text+'\nError: broken probe\n', text.replace('=== gate ===', '=== missing ==='),
                    text.replace('clock spi_sck (fall edge)', 'clock WRONG (fall edge)')]:
            with self.assertRaises(AssertionError):
                analyze(bad, 1)

    def test_discover_endpoint_not_numeric_instance_assumption(self):
        netlist = r'gf180mcu_fd_sc_mcu7t5v0__dffnq_2 changed_name (.D(x), .CLKN(c), .Q(\instruction[0] ));'
        self.assertEqual(receive_pin(netlist, 'instruction[0]'), 'changed_name/D')
        with self.assertRaises(AssertionError):
            receive_pin(netlist, 'ram_rx[0]')


if __name__ == '__main__':
    unittest.main()
