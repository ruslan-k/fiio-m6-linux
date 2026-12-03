"""Domain-level test of the p28 selector decision logic.

musl's static ARM start-up reads the TLS register through CP15 (`mrc p15, 0, r,
c13, c0, 3`), which Unicorn does not implement, so a static ARM binary cannot
reach main under emulation. The shipped binary stays as built; the rules that
decide the boot path are compiled natively from the same source file, so the
test cannot drift from what the device runs.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'boards/fiio_m6/boot/m6-p28-selector.c'

HARNESS = r"""
#include <stdio.h>

int opted_in(char **envp);
int strip_opt_in(char **envp, char **out, int size);

static void show(const char *label, char **envp) {
    char *out[8];
    int n = strip_opt_in(envp, out, 8);
    printf("%s ok=%d n=%d first=%s\n", label, opted_in(envp), n,
           n > 0 ? out[0] : "NULL");
}

int main(void) {
    char *none[] = {"A=1", NULL};
    char *one[] = {"A=1", "m6_linux=1", "B=2", NULL};
    char *dup[] = {"m6_linux=1", "m6_linux=1", NULL};
    char *near[] = {"m6_linux=10", "xm6_linux=1", "m6_linux=", NULL};
    char *empty[] = {NULL};
    show("none", none);
    show("one", one);
    show("dup", dup);
    show("near", near);
    show("empty", empty);
    return 0;
}
"""


class SelectorRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        (tmp / 'harness.c').write_text(HARNESS)
        # The selector's helpers are non-static so this harness can link them.
        cls.build = subprocess.run(
            ['cc', '-O2', '-DSELECTOR_RULES_ONLY', '-o', str(tmp / 'harness'),
             '-x', 'c', str(tmp / 'harness.c'), '-x', 'c', str(SOURCE)],
            capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_harness(self):
        self.assertEqual(self.build.returncode, 0, self.build.stderr)
        out = subprocess.run([str(Path(self.tmp.name) / 'harness')],
                             capture_output=True, text=True, check=True)
        return dict(line.split(' ', 1) for line in out.stdout.strip().splitlines())

    def test_opt_in_requires_exactly_one_exact_match(self):
        lines = self.run_harness()
        self.assertIn('ok=0', lines['none'])
        self.assertIn('ok=1', lines['one'])
        self.assertIn('ok=0', lines['dup'])
        self.assertIn('ok=0', lines['near'])
        self.assertIn('ok=0', lines['empty'])

    def test_handoff_drops_the_flag_and_keeps_the_rest(self):
        lines = self.run_harness()
        self.assertIn('n=2', lines['one'])
        self.assertIn('first=A=1', lines['one'])
        self.assertIn('n=0', lines['dup'])  # both copies dropped: no retry loop


if __name__ == '__main__':
    unittest.main()
