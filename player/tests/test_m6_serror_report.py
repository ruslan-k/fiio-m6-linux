"""Keep secondary PC=0 and syscall dumps from replacing the earliest syndrome."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    'm6_serror_report', Path(__file__).resolve().parents[2] / 'scripts/m6_serror_report.py')
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SErrorReportTests(unittest.TestCase):
    def test_earliest_syndrome_not_last_process_or_null_pc(self):
        first = (b'<2>[   27.737232]  [0:        getprop: 2175] '
                 b'Bad mode in Error handler detected, code 0xbf000000\n')
        second = (b'<2>[   27.805080]  [1:       iptables: 2178] '
                  b'Bad mode in Error handler detected, code 0xbf000000\n')
        later = (b'<2>[   27.805399]  [1:       iptables: 2178] '
                 b'Bad mode in Synchronous Abort handler detected, code 0x86000005\n')
        report = MODULE.classify(later + second + first + first)
        self.assertEqual(len(report['events']), 3)
        self.assertEqual(report['earliest_recorded_exception']['process'], 'getprop')
        self.assertEqual(report['events'][0]['exception_class'], '0x2f')
        self.assertEqual(report['events'][0]['classification'], 'SError')
        self.assertEqual(report['events'][2]['exception_class'], '0x21')
        self.assertEqual({e['cpu'] for e in report['events'][:2]}, {0, 1})

    def test_syscall_register_dump_is_not_an_exception_or_panic(self):
        report = MODULE.classify(b'syscall 403\nx0: 00000000\nPC=0 LR=0\n')
        self.assertEqual(report['events'], [])
        self.assertIsNone(report['earliest_recorded_exception'])
        self.assertEqual(report['panic_lines'], [])


if __name__ == '__main__':
    unittest.main()
