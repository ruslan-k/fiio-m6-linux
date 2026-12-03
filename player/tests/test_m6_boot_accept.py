"""Startup acceptance: private namespace fixtures, no real reboot or devices."""
from pathlib import Path

import re
import subprocess
import tempfile
import unittest

PLAYER = Path(__file__).resolve().parents[1]
BOOT = PLAYER / 'boards/fiio_m6/boot'


class BootAcceptTests(unittest.TestCase):
    def test_shell_guard_accepts_shared_state_and_preserves_legacy_marker(self):
        source = (BOOT / 'm6-boot-guard.sh').read_text()
        self.assertEqual(source.count('sleep 120'), 1)
        self.assertEqual(source.count('/sbin/reboot'), 1)
        with tempfile.TemporaryDirectory(prefix='m6-accept-') as temp:
            root = Path(temp)
            for state, legacy, accepted in [('1', False, True), ('0', False, False),
                                            (None, False, False), ('1junk', False, False),
                                            (None, True, True)]:
                with self.subTest(state=state, legacy=legacy):
                    control, marker = root / 'control', root / 'legacy'
                    control.unlink(missing_ok=True)
                    marker.unlink(missing_ok=True)
                    if state is not None:
                        control.write_text(state)
                    if legacy:
                        marker.touch()
                    script = source.replace('sleep 120', ':').replace('/sbin/reboot', '/usr/bin/false')
                    script = script.replace('/etc/m6-boot-accepted', str(control))
                    script = script.replace('/run/m6-boot-accepted', str(marker))
                    script = script.replace('/dev/console', str(root / 'console'))
                    result = subprocess.run(['/bin/sh', '-eu', '-c', script], timeout=3)
                    self.assertEqual(result.returncode, 0 if accepted else 1)

    def test_launcher_requires_real_executable_zero_caps_and_no_new_privs(self):
        source = PLAYER / 'scripts/device/m6_chroot.c'
        self.assertTrue('static int sandbox_ready(' in source.read_text(), 'missing readiness check')
        with tempfile.TemporaryDirectory(prefix='m6-ready-') as temp:
            root = Path(temp)
            wrapper, binary = root / 'ready.c', root / 'ready'
            wrapper.write_text('#define main launcher_main\n#include "' + str(source) + '"\n'
                '#undef main\nstatic int legacy_status;'
                'FILE *__real_fopen(const char *,const char *);'
                'FILE *__wrap_fopen(const char *p,const char *m){'
                'static char old_status[]="CapInh:\\t0000000000000000\\nCapPrm:\\t0000000000000000\\n'
                'CapEff:\\t0000000000000000\\nCapBnd:\\t0000000000000000\\nSeccomp:\\t0\\n";'
                'if(legacy_status&&strstr(p,"/status"))return fmemopen(old_status,sizeof(old_status)-1,"r");'
                'return __real_fopen(p,m);}'
                'int main(void){struct stat expected,wrong;'
                'int boot=open("/etc/m6-boot-accepted",O_CREAT|O_RDWR,0600);'
                'if(boot<0||write(boot,"0",1)!=1||close(boot))return 12;'
                'pid_t child=fork();if(child<0)return 13;if(!child){char *a[]={"launch",NULL};_exit(launcher_main(1,a));}'
                'int status;if(waitpid(child,&status,0)!=child||!WIFEXITED(status)||WEXITSTATUS(status)!=1)return 14;'
                'boot=open("/etc/m6-boot-accepted",O_RDONLY);char zero;'
                'if(boot<0||read(boot,&zero,1)!=1||zero!=48||close(boot)||unlink("/etc/m6-boot-accepted"))return 15;'
                'if(stat("/proc/self/exe",&expected)||stat("/bin/sh",&wrong))return 2;'
                'if(sandbox_ready(getpid(),&expected))return 3;'
                'for(int c=0;c<64;c++)if(prctl(PR_CAPBSET_DROP,c)<0&&errno!=EINVAL)return 4;'
                'struct __user_cap_header_struct h={.version=_LINUX_CAPABILITY_VERSION_3,.pid=0};'
                'struct __user_cap_data_struct caps[2]={{0},{0}};'
                'if(syscall(SYS_capset,&h,caps)||prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0))return 5;'
                'if(!sandbox_ready(getpid(),&expected)||sandbox_ready(getpid(),&wrong))return 6;'
                'legacy_status=1;if(!sandbox_ready(getpid(),&expected))return 16;legacy_status=0;'
                'if(open_boot_accept()!=-1)return 7;'
                'int f=open("/etc/m6-boot-accepted",O_CREAT|O_WRONLY,0600);'
                'if(f<0||write(f,"0",1)!=1||close(f))return 8;'
                'f=open_boot_accept();if(f<0||pwrite(f,"1",1,0)!=1||close(f))return 9;'
                'if(chmod("/etc/m6-boot-accepted",0666))return 10;'
                'open_boot_accept();return 11;}\n')
            subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(wrapper),
                            '-Wl,--wrap=fopen', '-o', str(binary)], check=True)
            libraries = set()
            for path in [binary, Path('/bin/sh').resolve()]:
                libraries.update(re.findall(r'(/[^\s()]+)', subprocess.check_output(['ldd', str(path)], text=True)))
            cmd = ['bwrap', '--unshare-all', '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SETPCAP',
                   '--cap-add', 'CAP_SYS_ADMIN',
                   '--proc', '/proc', '--dir', '/etc', '--ro-bind', '/bin/sh', '/bin/sh',
                   '--ro-bind', '/bin/sh', '/data/local/br/opt/compas/compas_player_target_fiio_m6',
                   '--ro-bind', str(binary), '/ready']
            for lib in sorted(libraries):
                cmd += ['--ro-bind', lib, lib]
            result = subprocess.run(cmd + ['--', '/ready'], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('M6_SANDBOX_CHILD=', result.stderr)
            self.assertIn('private dev:', result.stderr)
            self.assertIn('boot acceptance file', result.stderr)


if __name__ == '__main__':
    unittest.main()
