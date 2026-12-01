"""Exercise the preload probe with real native shared libraries."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import unittest


class HalLoadProbeTest(unittest.TestCase):
    def test_load_symbol_and_failure_paths_without_starting_hal(self):
        source = Path(__file__).with_name("hal-load-probe.c")
        self.assertTrue(source.is_file(), "HAL load probe source is missing")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, declaration, expected in (
                ("valid", "int HMI = 1;", 0),
                ("missing-symbol", "int other_symbol = 1;", 11),
                ("missing-library", None, 10),
                ("blocked-constructor", "#include <unistd.h>\nint HMI = 1;\n"
                 "__attribute__((constructor)) static void block(void) { sleep(30); }",
                 -signal.SIGALRM),
            ):
                with self.subTest(name=name):
                    target = root / (name + ".so")
                    if declaration is not None:
                        fixture = root / (name + ".c")
                        fixture.write_text(declaration)
                        subprocess.run(
                            ["cc", "-shared", "-fPIC", str(fixture), "-o", str(target)],
                            check=True, capture_output=True,
                        )
                    probe = root / (name + "-probe.so")
                    subprocess.run(
                        ["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                         "-DHAL_PATH=" + json.dumps(str(target)), str(source),
                         "-ldl", "-o", str(probe)],
                        check=True, capture_output=True,
                    )
                    try:
                        result = subprocess.run(
                            ["/usr/bin/true"], env={**os.environ, "LD_PRELOAD": str(probe)},
                            capture_output=True, text=True, timeout=8,
                        )
                    except subprocess.TimeoutExpired:
                        self.fail("Probe failed to bound a blocking ELF constructor")
                    self.assertEqual(result.returncode, expected, result.stderr)
                    if expected == 0:
                        self.assertEqual(result.stdout, "M6_BT_HAL_HMI_OK_CALLBACKS_NOT_CALLED\n")
                        self.assertEqual(result.stderr, "")
                    elif expected > 0:
                        self.assertIn("M6_BT_HAL_", result.stderr)
                        self.assertEqual(result.stdout, "")
                    else:
                        self.assertEqual(result.stdout, "")
                        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
