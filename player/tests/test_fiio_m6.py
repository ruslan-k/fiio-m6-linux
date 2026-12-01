#!/usr/bin/env python3
"""Board/architecture and pixel tests; no Makefile bootstrap or devices."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class M6BoardTest(unittest.TestCase):
    def make_board(self, board):
        prefix = (ROOT/'Makefile').read_text().split('# Dependency directory names', 1)[0]
        text = prefix + '\n.PHONY: inspect\ninspect:\n\t@printf "%s\\n" "$(CROSS_CC)" "$(TARGET_CPU_FLAGS)" "$(TARGET_PROCESSOR)" "$(TARGET_BIN)"\n'
        return subprocess.run(['make','-s','-f','-','inspect','BOARD='+board], input=text,
                              cwd=ROOT, capture_output=True, text=True)

    def test_arm_target_does_not_inherit_mips_flags(self):
        r = self.make_board('fiio_m6')
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(lines[0], 'arm-buildroot-linux-musleabihf-gcc')
        self.assertIn('-mcpu=cortex-a53', lines[1])
        self.assertNotIn('mips', lines[1])
        self.assertEqual(lines[2], 'arm')
        self.assertEqual(lines[3], 'compas_player_target_fiio_m6')

    def test_existing_mips_boards_keep_their_abi(self):
        for board in ('r1','r3proii','r3ii_2025','tempotec_v1'):
            with self.subTest(board=board):
                r = self.make_board(board)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn('mipsel-linux-musl-gcc', r.stdout)
                self.assertIn('-march=mips32r2', r.stdout)
                self.assertIn('\nmipsel\n', r.stdout)

    def test_board_dimensions_and_no_hiby_hardware(self):
        program = '#include "src/core/system/runtime/board_config.h"\n#include <stdio.h>\nint main(void) { printf("%d %d %d", BOARD_SCREEN_WIDTH, BOARD_SCREEN_HEIGHT, BOARD_R1_HARDWARE); }\n'
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='m6-board-') as d:
            src=pathlib.Path(d)/'test.c'; binary=pathlib.Path(d)/'test';src.write_text(program)
            subprocess.run(['cc','-DBOARD_FIIO_M6','-I',str(ROOT),str(src),'-o',str(binary)],check=True)
            self.assertEqual(subprocess.check_output([str(binary)],text=True),'480 800 0')

    def test_arm_evdev_wire_is_legacy_16_bytes(self):
        compiler = os.environ.get('M6_CC', 'arm-buildroot-linux-musleabihf-gcc')
        code = '#include <linux/input.h>\n_Static_assert(sizeof(struct input_event)==16,"M6 kernel input_event wire is 16 bytes");\n'
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='m6-evdev-') as d:
            r = subprocess.run([compiler,'-I',str(ROOT/'boards/fiio_m6/include'),'-x','c','-c','-','-o',str(pathlib.Path(d)/'probe.o')],input=code,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)

    def test_libc_internal_clocks_do_not_pull_time64_syscalls(self):
        compiler = os.environ.get('M6_CC', 'arm-buildroot-linux-musleabihf-gcc')
        linker_line = next(line for line in (ROOT/'Makefile').read_text().splitlines()
                           if line.startswith('TARGET_LDFLAGS += -Wl,--wrap=__clock_gettime64'))
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='m6-clock-') as d:
            binary = pathlib.Path(d)/'clock-check'
            cmd = [compiler, '-static', '-std=c11', '-ffunction-sections', '-fdata-sections',
                   '-DBOARD_FIIO_M6', '-I', str(ROOT), '-I', str(ROOT/'lvgl'),
                   str(ROOT/'tests/m6_clock_check.c'),
                   str(ROOT/'src/hardware/display/m6_decon.c'),
                   '-Wl,--gc-sections', *linker_line.split('+=', 1)[1].split(),
                   '-o', str(binary)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-4000:])
            nm = compiler.removesuffix('gcc') + 'nm'
            symbols = {line.split()[-1] for line in subprocess.check_output([nm, str(binary)], text=True).splitlines() if line.split()}
            self.assertNotIn('__clock_gettime', symbols,
                             'musl time()/clock()/timedwait still pull syscall 403 despite the public wrappers')
            self.assertIn('__wrap___clock_gettime', symbols)
            self.assertIn('clock_gettime', symbols,
                          'retain musl\'s real public time32-to-time64 conversion stub')
            self.assertNotIn('__wrap_clock_gettime', symbols,
                             'the public 8-byte time32 ABI must not be redirected to a 16-byte writer')

    def test_benchmark_is_opt_in_and_uses_lvgl_animation(self):
        source = (ROOT/'src/hardware/display/m6_decon.c').read_text()
        main = (ROOT/'src/app/main.c').read_text()
        self.assertTrue('m6_decon_benchmark_start' in source,
                        'missing opt-in LVGL widget benchmark through the real DECON driver')
        self.assertTrue('getenv("COMPAS_M6_BENCH")' in source)
        self.assertTrue('lv_anim_start(' in source)
        self.assertTrue('m6_decon_benchmark_start(disp)' in main)
        self.assertTrue('M6_FRAME seq=%u ns=%llu' in source,
                        'FPS must use timestamps of successful real presents, not timer callbacks')
        self.assertTrue('retired=%u failed=%d' in source,
                        'benchmark must account for every outstanding retire-fence at shutdown')

    def test_supervisor_exit_stops_payload_before_recovery(self):
        script = (ROOT/'scripts/device/m6-color-run.sh').read_text()
        exit_trap = next(line for line in script.splitlines() if line.strip().startswith('trap ') and line.endswith(' EXIT'))
        self.assertTrue('watchdog "$run" 0' in exit_trap,
                        'EXIT must reuse the verified PID-checked stop-before-recover path, not restart SF over a live payload')

    def test_m6_does_not_probe_or_mount_hiby_mmc_device(self):
        sd = (ROOT/'src/ui/library/browse/gui_library_sd.c').read_text()
        main = (ROOT/'src/app/main.c').read_text()
        base = sd.split('static bool sd_card_base_device_present(void) {', 1)[1].split('\nstatic void sd_card_read_cid', 1)[0]
        mount = main.split('void mount_sd_card_if_needed(void) {', 1)[1].split('\n/* A software-triggered reboot', 1)[0]
        settle = main.split('static void settle_sd_mount_during_splash(void) {', 1)[1].split('\n/* With debug logging', 1)[0]
        code = '#include <stdbool.h>\n' + 'static bool sd_card_base_device_present(void) {' + base
        code += '\nvoid mount_sd_card_if_needed(void) {' + mount
        code += '\nstatic void settle_sd_mount_during_splash(void) {' + settle
        code += '\nint main(void) { mount_sd_card_if_needed(); settle_sd_mount_during_splash(); return sd_card_base_device_present(); }\n'
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='m6-no-sd-') as d:
            binary = pathlib.Path(d)/'probe'
            p = subprocess.run(['cc', '-Werror', '-DBOARD_FIIO_M6', '-x', 'c', '-', '-o', str(binary)],
                               input=code, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-4000:])
            self.assertEqual(subprocess.run([str(binary)]).returncode, 0)
        worker = sd.split('static bool sd_format_card_worker(void) {', 1)[1].split('\n#else', 1)[0]
        self.assertLess(worker.index('if (!sd_card_base_device_present())'), worker.index('subprocess_run(umount_argv'))

    def test_m6_sleep_preserves_decon_and_zeros_backlight(self):
        source = (ROOT/'src/hardware/indicators/backlight.c').read_text()
        body = source.split('static bool write_fb_blank(bool blank) {', 1)[1].split('\nstatic void apply_requested_brightness', 1)[0]
        code = '''#include <stdbool.h>
#include <stdio.h>
#include <fcntl.h>
#include <linux/fb.h>
#define SYSFS_FB_BLANK "/nonexistent-m6-test-blank"
#define open(...) (-1)
#define close(...) 0
#define ioctl(...) (-1)
static bool fb_blank_known, fb_blanked, fail_write;
static int writes;
static bool backlight_write_percent(int percent, bool lit) {
 if(percent || lit) return false;
 writes++; return !fail_write;
}
static bool write_fb_blank(bool blank) {'''+body+'''
int main(void) {
 if(!write_fb_blank(true) || !fb_blanked || writes!=1) return 1;
 if(!write_fb_blank(true) || writes!=1) return 2;
 if(!write_fb_blank(false) || fb_blanked || writes!=1) return 3;
 fail_write=true;
 if(write_fb_blank(true) || fb_blanked || writes!=2) return 4;
 fail_write=false;
 if(!write_fb_blank(true) || !fb_blanked || writes!=3) return 5;
 return 0;
}
'''
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='m6-blank-') as d:
            binary = pathlib.Path(d)/'probe'
            p = subprocess.run(['cc', '-Werror', '-DBOARD_FIIO_M6', '-x', 'c', '-', '-o', str(binary)],
                               input=code, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-4000:])
            self.assertEqual(subprocess.run([str(binary)]).returncode, 0)

    def test_pixels_and_dirty_union(self):
        header=ROOT/'src/hardware/display/m6_pixels.h'
        self.assertTrue(header.is_file(), 'native DECON pixel conversion is not implemented')
        code='''#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "src/hardware/display/m6_pixels.h"
int main(void) {
 uint8_t p[4];
 m6_rgb565_rgba(0xf800,p); assert(!memcmp(p,(uint8_t[]){255,0,0,255},4));
 m6_rgb565_rgba(0x07e0,p); assert(!memcmp(p,(uint8_t[]){0,255,0,255},4));
 m6_rgb565_rgba(0x001f,p); assert(!memcmp(p,(uint8_t[]){0,0,255,255},4));
 m6_rgb565_rgba(0xffff,p); assert(!memcmp(p,(uint8_t[]){255,255,255,255},4));
 struct m6_dirty d={.x2=-1};
 m6_dirty_add(&d,10,20,30,40); assert(d.x1==10 && d.y1==20 && d.x2==30 && d.y2==40);
 m6_dirty_add(&d,5,35,25,60); assert(d.x1==5 && d.y1==20 && d.x2==30 && d.y2==60);
 return 0;
}
'''
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='m6-pixels-') as d:
            src=pathlib.Path(d)/'test.c';binary=pathlib.Path(d)/'test';src.write_text(code)
            subprocess.run(['cc','-Wall','-Wextra','-Werror','-I',str(ROOT),str(src),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True)

if __name__=='__main__': unittest.main(verbosity=2)
